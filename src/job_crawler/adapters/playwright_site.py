from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote
import re
import random

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from ..models import CrawlContext, JobRecord
from .base import BaseAdapter


@dataclass
class SiteSelectors:
    list_item: str
    title: str
    company: str
    link: str
    salary: str | None = None
    tags: str | None = None


@dataclass
class DetailSelectors:
    responsibilities: str | None = None
    requirements: str | None = None
    company_industry: str | None = None
    company_size: str | None = None
    education: str | None = None
    experience: str | None = None
    city: str | None = None


@dataclass
class SiteConfig:
    base_search_url: str
    search_url_template: str
    list_selectors: SiteSelectors
    detail_selectors: DetailSelectors = field(default_factory=DetailSelectors)
    next_page_selector: str | None = None
    wait_selector: str | None = None

    def build_search_url(self, keyword: str, city: str, page: int) -> str:
        return self.search_url_template.format(
            keyword=quote(keyword),
            city=quote(city),
            page=page,
        )


SITE_CONFIGS: dict[str, SiteConfig] = {
    # 说明：以下选择器是“占位/起步配置”，需要结合页面实际结构调整。
    "boss": SiteConfig(
        base_search_url="https://www.zhipin.com",
        search_url_template="https://www.zhipin.com/web/geek/job?query={keyword}&city={city}&page={page}",
        list_selectors=SiteSelectors(
            list_item="li.job-card-wrapper",
            title=".job-title",
            company=".company-name",
            link="a",
            salary=".salary",
            tags=".job-info",
        ),
        detail_selectors=DetailSelectors(
            responsibilities=".job-sec-text",
            requirements=".job-sec-text",
            company_industry=".company-tag-list",
            company_size=".company-tag-list",
        ),
        next_page_selector=".options-pages .next",
        wait_selector="li.job-card-wrapper",
    ),
    "zhilian": SiteConfig(
        base_search_url="https://sou.zhaopin.com",
        search_url_template="https://sou.zhaopin.com/?kw={keyword}&jl={city}&p={page}",
        list_selectors=SiteSelectors(
            list_item=".joblist-box__item, .joblist-box__item-unlogin, .contentpile__content__wrapper",
            title=".jobinfo__name, .positionlist__job-name, span.contentpile__content__wrapper__item__info__box__jobname__title, a",
            company=".companyinfo__name, .company-name__title, a.contentpile__content__wrapper__item__info__box__cname__title, .company-name",
            link="a",
            salary=".jobinfo__salary, p.contentpile__content__wrapper__item__info__box__job__saray, .salary",
        ),
        detail_selectors=DetailSelectors(
            responsibilities=".describtion__detail-content, .jobdetail-box .describtion",
            requirements=".requirement__info, .job-requirement",
            company_industry=".company__info li",
            company_size=".company__info li",
        ),
        next_page_selector=".soupager a[title='下一页'], .pagination a[title='下一页']",
        wait_selector=".joblist-box__item, .joblist-box__item-unlogin, .contentpile__content__wrapper",
    ),
}


def _safe_text(locator) -> str:
    try:
        text = locator.first.inner_text(timeout=1500)
        return " ".join(text.split())
    except Exception:
        return ""


def _looks_like_verification_page(page) -> bool:
    try:
        url = (page.url or "").lower()
        if any(keyword in url for keyword in ("verify", "captcha", "security", "challenge")):
            return True
    except Exception:
        pass
    try:
        title = (page.title() or "").lower()
    except Exception:
        title = ""
    try:
        body = page.locator("body").inner_text(timeout=1000)
        body = " ".join(body.split()).lower()
    except Exception:
        body = ""
    signals = [
        "security verification",
        "验证连接安全性",
        "请勾选下方复选框",
        "edgeone",
        "腾讯云",
        "安全验证",
        "滑块验证",
        "安全检查",
        "人机验证",
        "请完成验证",
        "访问验证",
        "请拖动滑块",
        "请点击",
        "行为验证",
    ]
    haystack = f"{title} {body}"
    return any(sig.lower() in haystack for sig in signals)


class PlaywrightSiteAdapter(BaseAdapter):
    @staticmethod
    def _session_dir(platform: str) -> Path:
        path = Path.home() / ".crawler_sessions" / platform
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _launch_context(self, p, context: CrawlContext):
        browser_context = p.chromium.launch_persistent_context(
            user_data_dir=str(self._session_dir(context.platform)),
            headless=not context.headful,
            args=[
                "--disable-blink-features=AutomationControlled",
            ],
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
        )
        browser_context.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            Object.defineProperty(navigator, 'languages', {
                get: () => ['zh-CN', 'zh', 'en-US', 'en']
            });
            Object.defineProperty(navigator, 'platform', {
                get: () => 'Win32'
            });
            """
        )
        return browser_context

    def crawl(self, context: CrawlContext) -> list[JobRecord]:
        if context.platform not in SITE_CONFIGS:
            raise ValueError(f"Unsupported platform config: {context.platform}")

        cfg = SITE_CONFIGS[context.platform]
        records: list[JobRecord] = []

        with sync_playwright() as p:
            browser_context = self._launch_context(p, context)
            page = browser_context.pages[0] if browser_context.pages else browser_context.new_page()
            detail_page = browser_context.new_page() if context.fetch_detail else None

            # 先打开站点首页，留给用户登录/验证。
            page.goto(cfg.base_search_url, wait_until="domcontentloaded")
            print(f"[INFO] 请在浏览器中手动登录并完成验证，然后回到终端按回车继续：{cfg.base_search_url}")
            input()
            if _looks_like_verification_page(page):
                print("[WARN] 当前仍停留在验证页面，请完成验证后再继续运行。")

            for keyword in context.keywords:
                for page_no in range(1, context.max_pages + 1):
                    search_url = cfg.build_search_url(keyword=keyword, city=context.city, page=page_no)
                    print(f"[INFO] 抓取 {context.platform} | 关键词={keyword} | 第{page_no}页")
                    try:
                        page.goto(search_url, wait_until="domcontentloaded", timeout=30_000)
                        if _looks_like_verification_page(page):
                            print(f"[WARN] 列表页触发安全验证，停止当前任务以避免频繁重试：{search_url}")
                            self._maybe_dump_html(page, context, keyword, page_no)
                            if context.keep_browser_open:
                                print("[INFO] 浏览器保持打开，检查完成后回终端按回车关闭。")
                                input()
                            browser_context.close()
                            return records
                        if cfg.wait_selector:
                            page.wait_for_selector(cfg.wait_selector, timeout=10_000)
                        self._prepare_list_page(page, context.platform)
                    except PlaywrightTimeoutError:
                        print(f"[WARN] 页面加载超时，跳过: {search_url}")
                        continue

                    items = page.locator(cfg.list_selectors.list_item)
                    count = items.count()
                    if count == 0:
                        print(f"[WARN] 未找到职位卡片，可能需要调整选择器或页面被拦截: {search_url}")
                        self._maybe_dump_html(page, context, keyword, page_no)
                        continue

                    for idx in range(count):
                        item = items.nth(idx)
                        title = _safe_text(item.locator(cfg.list_selectors.title))
                        company = _safe_text(item.locator(cfg.list_selectors.company))
                        salary = _safe_text(item.locator(cfg.list_selectors.salary)) if cfg.list_selectors.salary else ""
                        list_meta = self._extract_list_metadata(item, context.platform)

                        link_locator = item.locator(cfg.list_selectors.link)
                        link = ""
                        try:
                            href = link_locator.first.get_attribute("href", timeout=1000)
                            if href:
                                link = href if href.startswith("http") else f"{cfg.base_search_url}{href}"
                        except Exception:
                            pass

                        detail_data = {}
                        if context.fetch_detail and link and detail_page is not None:
                            self._sleep_detail_delay(detail_page, context)
                            detail_data = self._fetch_detail(detail_page, link, cfg)
                            if detail_data.get("_verification_blocked") == "1":
                                print(f"[WARN] 详情页触发安全验证，已停止后续详情抓取以降低风控风险。link={link}")
                                if context.keep_browser_open:
                                    print("[INFO] 浏览器保持打开，检查完成后回终端按回车关闭。")
                                    input()
                                browser_context.close()
                                return records
                        combined_text = " ".join(
                            [
                                title,
                                company,
                                salary,
                                list_meta.get("city", ""),
                                list_meta.get("experience_requirement", ""),
                                list_meta.get("education_requirement", ""),
                                detail_data.get("responsibilities_text", ""),
                                detail_data.get("requirements_text", ""),
                            ]
                        ).strip()

                        records.append(
                            JobRecord(
                                platform=context.platform,
                                search_keyword=keyword,
                                title=title,
                                company_name=company,
                                city=detail_data.get("city") or list_meta.get("city") or context.city,
                                salary=salary,
                                salary_months=self._extract_salary_months(salary),
                                experience_requirement=detail_data.get("experience_requirement") or list_meta.get("experience_requirement", ""),
                                education_requirement=detail_data.get("education_requirement") or list_meta.get("education_requirement", ""),
                                company_industry=detail_data.get("company_industry") or list_meta.get("company_industry", ""),
                                company_size=detail_data.get("company_size") or list_meta.get("company_size", ""),
                                job_link=link,
                                responsibilities_text=detail_data.get("responsibilities_text", ""),
                                requirements_text=detail_data.get("requirements_text", ""),
                                raw_text=combined_text,
                                raw_payload={"list_index": idx, "page_no": page_no},
                            )
                        )

            if context.keep_browser_open:
                print("[INFO] 任务完成。浏览器保持打开，检查完成后回终端按回车关闭。")
                input()
            browser_context.close()
        return records

    def enrich_records(self, context: CrawlContext, records: list[JobRecord]) -> list[JobRecord]:
        if context.platform not in SITE_CONFIGS:
            raise ValueError(f"Unsupported platform config: {context.platform}")

        cfg = SITE_CONFIGS[context.platform]
        if not records:
            return records

        with sync_playwright() as p:
            browser_context = self._launch_context(p, context)
            page = browser_context.pages[0] if browser_context.pages else browser_context.new_page()
            detail_page = browser_context.new_page()

            page.goto(cfg.base_search_url, wait_until="domcontentloaded")
            print(f"[INFO] 请在浏览器中手动登录并完成验证，然后回到终端按回车继续：{cfg.base_search_url}")
            input()
            if _looks_like_verification_page(page):
                print("[WARN] 当前仍停留在验证页面，请先完成验证。")

            for i, record in enumerate(records, start=1):
                if not record.job_link:
                    continue

                # 10% 概率随机跳过（模拟用户不感兴趣）
                if random.random() < 0.1:
                    print(f"[INFO] 随机跳过 {i}/{len(records)}: {record.title}")
                    continue

                print(f"[INFO] 补抓详情 {i}/{len(records)}: {record.title} | {record.company_name}")

                # 每抓取10条，长休息8-15秒
                if i > 1 and (i - 1) % 10 == 0:
                    long_rest = random.randint(8000, 15000)
                    print(f"[INFO] 已抓取 {i-1} 条，休息 {long_rest/1000:.1f} 秒...")
                    detail_page.wait_for_timeout(long_rest)

                self._sleep_detail_delay(detail_page, context)
                detail = self._fetch_detail(detail_page, record.job_link, cfg)
                if detail.get("_verification_blocked") == "1":
                    print("[WARN] 详情页触发安全验证，已停止后续补抓以降低风控风险。")
                    break

                if detail.get("responsibilities_text"):
                    record.responsibilities_text = detail["responsibilities_text"]
                if detail.get("requirements_text"):
                    record.requirements_text = detail["requirements_text"]
                if detail.get("company_industry") and not record.company_industry:
                    record.company_industry = detail["company_industry"]
                if detail.get("company_size") and not record.company_size:
                    record.company_size = detail["company_size"]
                if detail.get("education_requirement") and not record.education_requirement:
                    record.education_requirement = detail["education_requirement"]
                if detail.get("experience_requirement") and not record.experience_requirement:
                    record.experience_requirement = detail["experience_requirement"]
                if detail.get("city") and record.city in ("", "成都"):
                    record.city = detail["city"]

                record.raw_text = " ".join(
                    part for part in [
                        record.title,
                        record.company_name,
                        record.salary,
                        record.city,
                        record.experience_requirement,
                        record.education_requirement,
                        record.responsibilities_text,
                        record.requirements_text,
                    ] if part
                )

            if context.keep_browser_open:
                print("[INFO] 补抓任务结束。浏览器保持打开，检查完成后回终端按回车关闭。")
                input()
            browser_context.close()

        return records

    def _sleep_detail_delay(self, page, context: CrawlContext) -> None:
        base = max(0, int(context.detail_delay_ms))
        jitter = max(0, int(context.detail_delay_jitter_ms))
        wait_ms = base + (random.randint(0, jitter) if jitter else 0)
        if wait_ms > 0:
            try:
                page.wait_for_timeout(wait_ms)
            except Exception:
                pass

    def _prepare_list_page(self, page, platform: str) -> None:
        # 智联列表常见懒加载，滚动几次提高抓取稳定性
        if platform == "zhilian":
            for _ in range(3):
                try:
                    page.mouse.wheel(0, 1800)
                    page.wait_for_timeout(500)
                except Exception:
                    break

    def _extract_list_metadata(self, item, platform: str) -> dict[str, str]:
        if platform == "zhilian":
            return self._extract_zhilian_list_metadata(item)
        return {}

    def _extract_zhilian_list_metadata(self, item) -> dict[str, str]:
        data: dict[str, str] = {}
        meta_texts: list[str] = []
        selectors = [
            ".jobinfo__other-info-item",
            ".jobinfo__meta span",
            ".contentpile__content__wrapper__item__info__box__job__requirements__item",
            ".contentpile__content__wrapper__item__info__box__job__requirements span",
        ]
        for selector in selectors:
            try:
                loc = item.locator(selector)
                count = min(loc.count(), 6)
                for i in range(count):
                    txt = _safe_text(loc.nth(i))
                    if txt and txt not in meta_texts:
                        meta_texts.append(txt)
            except Exception:
                continue

        # 常见格式：成都 / 3-5年 / 本科
        for txt in meta_texts:
            if self._looks_like_city(txt) and not data.get("city"):
                data["city"] = txt
            if self._looks_like_experience(txt) and not data.get("experience_requirement"):
                data["experience_requirement"] = txt
            if self._looks_like_education(txt) and not data.get("education_requirement"):
                data["education_requirement"] = txt

        # 尝试从卡片中提取公司信息标签（行业/规模），如果页面有的话
        tag_selectors = [
            ".companyinfo__tag span",
            ".company-tag span",
            ".contentpile__content__wrapper__item__info__box__cname__attr span",
        ]
        company_tags: list[str] = []
        for selector in tag_selectors:
            try:
                loc = item.locator(selector)
                count = min(loc.count(), 6)
                for i in range(count):
                    txt = _safe_text(loc.nth(i))
                    if txt and txt not in company_tags:
                        company_tags.append(txt)
            except Exception:
                continue

        if company_tags:
            joined = " / ".join(company_tags)
            data["company_industry"] = joined
            data["company_size"] = joined
        return data

    def _maybe_dump_html(self, page, context: CrawlContext, keyword: str, page_no: int) -> None:
        if not context.debug_html_dir:
            return
        try:
            from pathlib import Path

            out_dir = Path(context.debug_html_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            safe_keyword = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", keyword)
            file_path = out_dir / f"{context.platform}_{safe_keyword}_p{page_no}.html"
            file_path.write_text(page.content(), encoding="utf-8")
            print(f"[DEBUG] 已保存HTML: {file_path}")
        except Exception as exc:
            print(f"[WARN] 保存HTML失败: {exc}")

    def _fetch_detail(self, page, link: str, cfg: SiteConfig) -> dict[str, str]:
        if not link:
            return {}
        data: dict[str, str] = {}
        try:
            page.goto(link, wait_until="domcontentloaded", timeout=20_000)
        except Exception:
            return data
        if _looks_like_verification_page(page):
            data["_verification_blocked"] = "1"
            return data

        # ===== 新增：模拟真实用户行为 =====
        try:
            # 1. 等待页面稳定（模拟阅读标题）
            page.wait_for_timeout(random.randint(800, 1500))

            # 2. 鼠标移动到页面中间
            page.mouse.move(
                random.randint(400, 1200),
                random.randint(200, 600),
                steps=random.randint(5, 15),
            )

            # 3. 模拟滚动阅读（分3-5次滚动）
            scroll_times = random.randint(3, 5)
            for _ in range(scroll_times):
                scroll_distance = random.randint(300, 800)
                page.mouse.wheel(0, scroll_distance)
                page.wait_for_timeout(random.randint(800, 2000))

                # 滚动时偶尔移动鼠标
                if random.random() < 0.4:
                    page.mouse.move(
                        random.randint(300, 1500),
                        random.randint(200, 800),
                        steps=random.randint(3, 8),
                    )

            # 4. 30% 概率仔细阅读（停留更久）
            if random.random() < 0.3:
                page.wait_for_timeout(random.randint(4000, 8000))

            # 5. 20% 概率滚回顶部（重新查看）
            if random.random() < 0.2:
                page.mouse.wheel(0, -random.randint(400, 800))
                page.wait_for_timeout(random.randint(600, 1200))
        except Exception:
            pass
        # ===== 行为模拟结束 =====

        ds = cfg.detail_selectors
        if ds.responsibilities:
            data["responsibilities_text"] = _safe_text(page.locator(ds.responsibilities))
        if ds.requirements:
            data["requirements_text"] = _safe_text(page.locator(ds.requirements))
        if ds.company_industry:
            data["company_industry"] = _safe_text(page.locator(ds.company_industry))
        if ds.company_size:
            data["company_size"] = _safe_text(page.locator(ds.company_size))
        if ds.education:
            data["education_requirement"] = _safe_text(page.locator(ds.education))
        if ds.experience:
            data["experience_requirement"] = _safe_text(page.locator(ds.experience))
        if ds.city:
            data["city"] = _safe_text(page.locator(ds.city))
        self._post_process_detail_text(data)
        return data

    def _post_process_detail_text(self, data: dict[str, str]) -> None:
        # 智联很多详情页正文是一个大段文本，职责/要求未拆分；这里做一次规则拆分。
        resp = (data.get("responsibilities_text") or "").strip()
        req = (data.get("requirements_text") or "").strip()
        if resp and not req:
            split_resp, split_req = self._split_jd_blocks(resp)
            data["responsibilities_text"] = split_resp
            data["requirements_text"] = split_req
        elif resp and req and resp == req:
            split_resp, split_req = self._split_jd_blocks(resp)
            data["responsibilities_text"] = split_resp
            data["requirements_text"] = split_req

    @staticmethod
    def _split_jd_blocks(text: str) -> tuple[str, str]:
        normalized = " ".join((text or "").split())
        if not normalized:
            return "", ""

        patterns = [
            r"任职要求[：:]*",
            r"岗位要求[：:]*",
            r"职位要求[：:]*",
            r"岗位需求[：:]*",
            r"任职资格[：:]*",
            r"任职条件[：:]*",
            r"我们希望你[：:]*",
            r"你需要具备[：:]*",
            r"应聘要求[：:]*",
            r"岗位职责[：:]*.*?任职要求[：:]*",  # allow combined title patterns to still split by 任职要求
        ]
        for pattern in patterns:
            match = re.search(pattern, normalized)
            if match and match.start() > 0:
                return normalized[: match.start()].strip(), normalized[match.start() :].strip()

        # Fallback: for very long unsplittable text, split by sentence midpoint.
        if len(normalized) > 500:
            parts = [p for p in re.split(r"[。；;]", normalized) if p.strip()]
            if len(parts) >= 4:
                mid = len(parts) // 2
                left = "。".join(parts[:mid]).strip()
                right = "。".join(parts[mid:]).strip()
                if left and right:
                    return left + ("。" if not left.endswith("。") else ""), right + ("。" if not right.endswith("。") else "")
        return normalized, ""

    @staticmethod
    def _extract_salary_months(salary: str) -> str:
        if not salary:
            return ""
        text = salary.lower()
        # 常见格式：20-30k·14薪 / 1-1.5万x13薪 / 8000-12000元*16薪
        match = re.search(r"[·x\*]\s*(\d{1,2})\s*薪", text)
        if match:
            return match.group(1)
        # 兼容少量写法：14薪（无分隔符）
        match = re.search(r"(\d{1,2})\s*薪", text)
        if match:
            return match.group(1)
        return ""

    @staticmethod
    def _looks_like_experience(text: str) -> bool:
        lower = text.lower()
        return bool(re.search(r"\d+\s*-\s*\d+\s*年", lower) or re.search(r"\d+\s*年", lower) or "经验不限" in lower)

    @staticmethod
    def _looks_like_education(text: str) -> bool:
        return any(k in text for k in ["本科", "大专", "硕士", "博士", "学历不限", "中专"])

    @staticmethod
    def _looks_like_city(text: str) -> bool:
        if len(text) > 12:
            return False
        city_hints = ["成都", "北京", "上海", "深圳", "杭州", "广州", "武汉", "西安", "重庆", "苏州", "南京"]
        return any(c in text for c in city_hints) or ("-" in text and any(ch in text for ch in "市区县"))
