from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .adapters import MockAdapter
from .exporters import export_normalized_csv, export_raw_csv
from .models import CrawlContext, JobRecord
from .normalize import normalize_jobs
from .storage.database import Database


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="招聘岗位采集与结构化导出")
    parser.add_argument("--adapter", choices=["mock", "playwright"], default="mock")
    parser.add_argument("--platform", default="mock", help="平台标识：mock/boss/zhilian")
    parser.add_argument("--keywords", default="AI产品经理", help="逗号分隔关键词")
    parser.add_argument("--city", default="成都")
    parser.add_argument("--max-pages", type=int, default=2)
    parser.add_argument("--headful", action="store_true", help="使用有界面浏览器")
    parser.add_argument("--fetch-detail", action="store_true", help="抓取职位详情页（更慢，但字段更全）")
    parser.add_argument("--debug-html-dir", default="", help="无结果时保存页面HTML用于调试选择器")
    parser.add_argument("--detail-delay-ms", type=int, default=2500, help="详情页抓取间隔（毫秒）")
    parser.add_argument("--detail-delay-jitter-ms", type=int, default=2500, help="详情页抓取随机抖动（毫秒）")
    parser.add_argument("--keep-browser-open", action="store_true", help="任务结束后保留浏览器，便于检查页面状态")
    parser.add_argument("--backfill-input", default="", help="从现有CSV按岗位链接补抓详情（优先用于已生成的模板CSV）")
    parser.add_argument("--backfill-limit", type=int, default=0, help="补抓条数上限（0表示不限制）")
    parser.add_argument("--only-empty-detail", action="store_true", help="仅补抓职责/要求为空的记录（推荐）")
    parser.add_argument("--output", default="data/jobs_normalized.csv", help="输出标准化CSV")
    parser.add_argument("--raw-output", default="", help="可选：输出原始CSV")
    parser.add_argument("--db-url", default="",
                    help="MySQL连接字符串，格式: mysql+pymysql://user:pass@host:port/dbname")
    parser.add_argument("--save-to-db", action="store_true",
                    help="保存到MySQL数据库（同时保留CSV导出）")
    return parser


def create_adapter(name: str):
    if name == "mock":
        return MockAdapter()
    if name == "playwright":
        from .adapters.playwright_site import PlaywrightSiteAdapter

        return PlaywrightSiteAdapter()
    raise ValueError(f"Unsupported adapter: {name}")


def _get_cell(row: pd.Series, candidates: list[str]) -> str:
    for key in candidates:
        if key in row.index:
            value = row.get(key, "")
            if pd.isna(value):
                return ""
            return str(value)
    return ""


def load_records_from_csv(path: str) -> tuple[list[JobRecord], pd.DataFrame]:
    df = pd.read_csv(path, encoding="utf-8-sig")
    records: list[JobRecord] = []
    for _, row in df.iterrows():
        records.append(
            JobRecord(
                platform=_get_cell(row, ["平台", "platform"]) or "zhilian",
                search_keyword=_get_cell(row, ["搜索关键词", "search_keyword"]),
                title=_get_cell(row, ["职位名称", "title"]),
                company_name=_get_cell(row, ["公司名称", "company_name"]),
                city=_get_cell(row, ["城市", "city"]),
                salary=_get_cell(row, ["薪资", "salary"]),
                salary_months=_get_cell(row, ["薪资月数", "salary_months"]),
                experience_requirement=_get_cell(row, ["经验要求", "experience_requirement"]),
                education_requirement=_get_cell(row, ["学历要求", "education_requirement"]),
                company_industry=_get_cell(row, ["公司行业", "company_industry"]),
                company_size=_get_cell(row, ["公司规模", "company_size"]),
                job_link=_get_cell(row, ["岗位链接", "job_link"]),
                responsibilities_text=_get_cell(row, ["岗位职责原文", "responsibilities_text"]),
                requirements_text=_get_cell(row, ["任职要求原文", "requirements_text"]),
                raw_text=_get_cell(row, ["raw_text"]),
            )
        )
    return records, df


def _select_backfill_records(
    records: list[JobRecord],
    only_empty_detail: bool,
    limit: int,
) -> tuple[list[JobRecord], set[str]]:
    selected: list[JobRecord] = []
    selected_links: set[str] = set()
    for record in records:
        if not record.job_link:
            continue
        if only_empty_detail and (record.responsibilities_text.strip() or record.requirements_text.strip()):
            continue
        selected.append(record)
        selected_links.add(record.job_link)
        if limit and len(selected) >= limit:
            break
    return selected, selected_links


def _record_has_detail(record: JobRecord) -> bool:
    return bool(record.responsibilities_text.strip() or record.requirements_text.strip())


def _record_dedupe_key(record: JobRecord) -> tuple[str, str, str, str, str]:
    return (
        (record.job_link or "").strip(),
        (record.platform or "").strip().lower(),
        (record.title or "").strip().lower(),
        (record.company_name or "").strip().lower(),
        (record.city or "").strip().lower(),
    )


def _dedupe_records(records: list[JobRecord]) -> tuple[list[JobRecord], int]:
    seen: set[tuple[str, str, str, str, str]] = set()
    unique: list[JobRecord] = []
    dup_count = 0
    for record in records:
        key = _record_dedupe_key(record)
        # Prefer job_link; fallback composite key if link is empty.
        if key in seen:
            dup_count += 1
            continue
        seen.add(key)
        unique.append(record)
    return unique, dup_count


def _sync_backfilled_rows(df: pd.DataFrame, records: list[JobRecord]):
    # 使用记录列表作为最终数据源；这里主要兼容未来保留用户手填列。
    if "你的初判（A/B/C）" in df.columns or "备注" in df.columns:
        key_to_manual: dict[tuple[str, str], tuple[str, str]] = {}
        for _, row in df.iterrows():
            key = (_get_cell(row, ["岗位链接", "job_link"]), _get_cell(row, ["职位名称", "title"]))
            key_to_manual[key] = (
                _get_cell(row, ["你的初判（A/B/C）"]),
                _get_cell(row, ["备注"]),
            )
        normalized = normalize_jobs(records)
        for row, record in zip(normalized, records):
            key = (record.job_link, record.title)
            manual = key_to_manual.get(key)
            if manual:
                row.candidate_fit_grade = manual[0]
                row.notes = manual[1]
        return normalized
    return normalize_jobs(records)


def _row_has_detail(row) -> bool:
    return bool((row.responsibilities_text or "").strip() or (row.requirements_text or "").strip())


def _detail_only_output_path(output_path: str) -> str:
    p = Path(output_path)
    return str(p.with_name(f"{p.stem}_only{p.suffix}"))


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    keywords = [item.strip() for item in args.keywords.split(",") if item.strip()]
    context = CrawlContext(
        platform=args.platform,
        city=args.city,
        keywords=keywords,
        max_pages=args.max_pages,
        headful=args.headful,
        fetch_detail=args.fetch_detail,
        debug_html_dir=args.debug_html_dir,
        detail_delay_ms=args.detail_delay_ms,
        detail_delay_jitter_ms=args.detail_delay_jitter_ms,
        keep_browser_open=args.keep_browser_open,
    )

    adapter = create_adapter(args.adapter)

    if args.backfill_input:
        if args.adapter != "playwright":
            print("[WARN] --backfill-input 目前仅支持 --adapter playwright")
            return 1
        source_path = args.backfill_input
        output_path = Path(args.output)
        if output_path.exists():
            source_path = str(output_path)
            print(f"[INFO] 从已有输出继续补抓（断点续跑）: {source_path}")

        records, existing_df = load_records_from_csv(source_path)
        if source_path != args.backfill_input:
            input_records, _ = load_records_from_csv(args.backfill_input)
            existing_links = {r.job_link for r in records if r.job_link}
            append_count = 0
            for record in input_records:
                if record.job_link and record.job_link in existing_links:
                    continue
                records.append(record)
                if record.job_link:
                    existing_links.add(record.job_link)
                append_count += 1
            if append_count:
                print(f"[INFO] 从输入CSV补齐缺失记录: {append_count} 条")

        records, dup_count = _dedupe_records(records)
        if dup_count:
            print(f"[INFO] 已去重重复记录: {dup_count} 条")

        selected, _selected_links = _select_backfill_records(records, args.only_empty_detail, args.backfill_limit)
        if not selected:
            completed_count = sum(1 for r in records if _record_has_detail(r))
            print(f"[WARN] 没有需要补抓详情的记录。已完成详情: {completed_count}/{len(records)}")
            return 1
        completed_before = sum(1 for r in records if _record_has_detail(r))
        print(f"[INFO] 待补抓详情记录数: {len(selected)} / 总记录数: {len(records)}（已完成: {completed_before}）")
        # 只对筛选出的对象补抓，records 中对应对象会同步更新（同一对象引用）。
        adapter.enrich_records(context, selected)
        rows = _sync_backfilled_rows(existing_df, records)

        # ===== 新增：保存到数据库（补抓模式） =====
        if args.save_to_db:
            db_url = args.db_url or "mysql+pymysql://root:your_password@localhost:3306/job_crawler"
            db = Database(db_url)
            stats = db.save_jobs_batch(records, rows)
            print(f"[INFO] 数据库保存: 新增 {stats['new']} 条, 跳过 {stats['skipped']} 条")
        # ===== 数据库保存结束 =====
        normalized_path = export_normalized_csv(rows, args.output)
        print(f"[OK] 详情补抓后CSV已生成: {normalized_path}")
        detail_rows = [r for r in rows if _row_has_detail(r)]
        detail_only_path = export_normalized_csv(detail_rows, _detail_only_output_path(args.output))
        print(f"[OK] 仅详情行CSV已生成: {detail_only_path}（{len(detail_rows)}/{len(rows)}）")
        if args.raw_output:
            raw_path = export_raw_csv(records, args.raw_output)
            print(f"[OK] 原始CSV已生成: {raw_path}")
        return 0

    records = adapter.crawl(context)
    if not records:
        print("[WARN] 未采集到数据。请检查关键词、平台选择器或登录状态。")
        return 1

    # 先去重，避免重复数据
    records, dup_count = _dedupe_records(records)
    if dup_count:
        print(f"[INFO] 已去重重复记录: {dup_count} 条")

    # 归一化处理（只计算一次）
    rows = normalize_jobs(records)

    # ===== 新增：保存到数据库（可选） =====
    if args.save_to_db:
        db_url = args.db_url or "mysql+pymysql://root:your_password@localhost:3306/job_crawler"
        db = Database(db_url)
        db.init_tables()
        stats = db.save_jobs_batch(records, rows)
        print(f"[INFO] 数据库保存: 新增 {stats['new']} 条, 跳过 {stats['skipped']} 条")
    # ===== 数据库保存结束 =====
    normalized_path = export_normalized_csv(rows, args.output)
    print(f"[OK] 标准化CSV已生成: {normalized_path}")
    detail_rows = [r for r in rows if _row_has_detail(r)]
    detail_only_path = export_normalized_csv(detail_rows, _detail_only_output_path(args.output))
    print(f"[OK] 仅详情行CSV已生成: {detail_only_path}（{len(detail_rows)}/{len(rows)}）")

    if args.raw_output:
        raw_path = export_raw_csv(records, args.raw_output)
        print(f"[OK] 原始CSV已生成: {raw_path}")

    print(f"[INFO] 记录数: {len(records)}")
    print(f"[INFO] 平台: {args.platform} | 城市: {args.city} | 关键词数: {len(keywords)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
