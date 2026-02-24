# Codex 任务清单

> 这个文件包含当前需要 Codex 完成的任务。
> 完成后请在 `CODEX_CHANGELOG.md` 中记录改动。

---

## ✅ 已完成任务：阶段1 - 风控优化

已完成所有代码修改，详见 CODEX_CHANGELOG.md 中的记录。

---

## ✅ 已完成任务：阶段2 - MySQL 数据层

已完成所有代码修改，详见 CODEX_CHANGELOG.md 中的记录。
Claude Code 审查通过，所有问题已修复。

---

## 🔴 当前任务：阶段3 - 多平台扩展

### 任务概述
完成《代码优化指南.md》中"阶段3：多平台扩展"的所有代码修改，主要目标：
- 支持 BOSS 直聘平台
- 支持猎聘平台
- 复用现有的 PlaywrightSiteAdapter（Cookie持久化、反检测、行为模拟）
- 3个平台轮流采集，降低单平台风控风险

### 核心思路
项目已经有了配置驱动的架构，只需为新平台添加选择器配置，无需重写爬虫逻辑。

### 需要创建的文件
1. `src/job_crawler/adapters/platforms/__init__.py`
2. `src/job_crawler/adapters/platforms/boss.py`（BOSS 直聘配置）
3. `src/job_crawler/adapters/platforms/liepin.py`（猎聘配置）

### 需要修改的文件
1. `src/job_crawler/adapters/playwright_site.py`（注册新平台配置）

---

## 📝 阶段3 详细任务清单

### ⚠️ 重要提示：选择器调试说明

**在开始编写代码前，请注意：**

阶段3的难点**不在代码逻辑，而在选择器调试**。每个平台的 HTML 结构不同，需要：

1. **手动打开平台页面**，使用浏览器开发者工具检查元素
2. **找到正确的 CSS 选择器**（职位列表、标题、公司、薪资等）
3. **测试选择器是否有效**（可能需要多次尝试）

**建议：**
- 你可以先参考《代码优化指南.md》第 976-1038 行的示例选择器
- 但这些选择器可能已过时（平台会更新页面），需要用户实际测试后调整
- **先完成代码结构，选择器可以后续慢慢调试**

---

### 任务 3.1：创建 platforms 包

**创建文件：** `src/job_crawler/adapters/platforms/__init__.py`

**文件内容：**
```python
from .boss import BOSS_CONFIG
from .liepin import LIEPIN_CONFIG

__all__ = ['BOSS_CONFIG', 'LIEPIN_CONFIG']
```

**作用：** 方便导入平台配置

---

### 任务 3.2：创建 BOSS 直聘配置

**创建文件：** `src/job_crawler/adapters/platforms/boss.py`

**文件内容：** 参考《代码优化指南.md》第 976-1008 行

**核心代码：**
```python
from ..playwright_site import SiteConfig, SiteSelectors, DetailSelectors

BOSS_CONFIG = SiteConfig(
    base_search_url="https://www.zhipin.com",
    search_url_template="https://www.zhipin.com/web/geek/job?query={keyword}&city={city}&page={page}",

    list_selectors=SiteSelectors(
        list_item="li.job-card-wrapper",
        title=".job-title",
        company=".company-name a",
        link="a.job-card-left",
        salary=".salary",
        tags=".tag-list .tag-item",
    ),

    detail_selectors=DetailSelectors(
        responsibilities=".job-sec-text",
        requirements=".text-description",
        company_industry=".sider-company p",
        company_size=".sider-company p",
        education=".job-primary .tag-list",
        experience=".job-primary .tag-list",
    ),

    next_page_selector=".options-pages a.next",
    wait_selector="li.job-card-wrapper",
)
```

**注意：**
- 以上选择器仅供参考，可能需要调整
- 建议打开 https://www.zhipin.com 手动检查选择器
- 可以先创建文件，选择器留空或使用占位符，后续测试时再填写

---

### 任务 3.3：创建猎聘配置

**创建文件：** `src/job_crawler/adapters/platforms/liepin.py`

**文件内容：** 参考《代码优化指南.md》第 1013-1038 行

**核心代码：**
```python
from ..playwright_site import SiteConfig, SiteSelectors, DetailSelectors

LIEPIN_CONFIG = SiteConfig(
    base_search_url="https://www.liepin.com",
    search_url_template="https://www.liepin.com/zhaopin/?key={keyword}&dq={city}&curPage={page}",

    list_selectors=SiteSelectors(
        list_item=".job-list-box .job-card-box",
        title=".job-card-left .job-name",
        company=".company-name a",
        link=".job-card-left a",
        salary=".job-card-left .job-info .salary",
    ),

    detail_selectors=DetailSelectors(
        responsibilities=".job-detail-section .content",
        requirements=".job-detail-section .content",
        company_industry=".company-info",
        company_size=".company-info",
    ),

    wait_selector=".job-list-box .job-card-box",
)
```

**注意：**
- 同样，选择器可能需要调整
- 猎聘的 HTML 结构可能与 BOSS 和智联完全不同
- 建议打开 https://www.liepin.com 手动检查

---

### 任务 3.4：注册新平台到主适配器

**修改文件：** `src/job_crawler/adapters/playwright_site.py`

#### 步骤 1：添加导入

在文件顶部（约第 10 行后）添加：

```python
# 导入平台配置（如果不存在则跳过）
try:
    from .platforms.boss import BOSS_CONFIG
    from .platforms.liepin import LIEPIN_CONFIG
except ImportError:
    BOSS_CONFIG = None
    LIEPIN_CONFIG = None
```

**注意：** 使用 `try-except` 是为了向下兼容，如果 platforms 模块不存在也不会报错。

#### 步骤 2：修改 SITE_CONFIGS 字典

**定位：** 找到 `SITE_CONFIGS` 字典（约第 53-96 行），这是智联的配置：

```python
SITE_CONFIGS: dict[str, SiteConfig] = {
    "zhilian": SiteConfig(
        base_search_url="https://www.zhaopin.com",
        # ... 智联的配置
    ),
}
```

**在智联配置之后，添加 BOSS 和猎聘：**

```python
SITE_CONFIGS: dict[str, SiteConfig] = {
    "zhilian": SiteConfig(
        base_search_url="https://www.zhaopin.com",
        # ... 智联的配置（保持不变）
    ),

    # ===== 新增：BOSS 直聘 =====
    "boss": BOSS_CONFIG if BOSS_CONFIG else SiteConfig(
        base_search_url="https://www.zhipin.com",
        search_url_template="https://www.zhipin.com/web/geek/job?query={keyword}&city={city}&page={page}",
        list_selectors=SiteSelectors(
            list_item="li.job-card-wrapper",
            title=".job-title",
            company=".company-name a",
            link="a.job-card-left",
            salary=".salary",
        ),
        wait_selector="li.job-card-wrapper",
    ),

    # ===== 新增：猎聘 =====
    "liepin": LIEPIN_CONFIG if LIEPIN_CONFIG else SiteConfig(
        base_search_url="https://www.liepin.com",
        search_url_template="https://www.liepin.com/zhaopin/?key={keyword}&dq={city}&curPage={page}",
        list_selectors=SiteSelectors(
            list_item=".job-list-box .job-card-box",
            title=".job-card-left .job-name",
            company=".company-name a",
            link=".job-card-left a",
            salary=".job-card-left .job-info .salary",
        ),
        wait_selector=".job-list-box .job-card-box",
    ),
}
```

**逻辑说明：**
- 优先使用 `platforms/boss.py` 中的配置（如果存在）
- 如果不存在（`BOSS_CONFIG = None`），则使用内联的默认配置
- 这样即使不创建 `platforms/` 目录，代码也能运行（向下兼容）

---

## ✅ 阶段3 完成标准

完成以上所有修改后，请检查：

### 1. 文件创建清单
- [ ] `src/job_crawler/adapters/platforms/__init__.py` 已创建
- [ ] `src/job_crawler/adapters/platforms/boss.py` 已创建
- [ ] `src/job_crawler/adapters/platforms/liepin.py` 已创建

### 2. 文件修改清单
- [ ] `src/job_crawler/adapters/playwright_site.py` 已添加导入
- [ ] `src/job_crawler/adapters/playwright_site.py` SITE_CONFIGS 字典已添加 boss 和 liepin

### 3. 代码语法检查
- [ ] 没有语法错误
- [ ] 导入语句正确
- [ ] SITE_CONFIGS 字典格式正确（逗号、括号匹配）

### 4. 功能验证（需要用户手动测试）

**测试 BOSS 采集：**
```bash
python -m src.job_crawler.cli ^
  --adapter playwright ^
  --platform boss ^
  --city 成都 ^
  --keywords "AI产品经理" ^
  --max-pages 1 ^
  --headful ^
  --output data/test_boss.csv
```

**测试猎聘采集：**
```bash
python -m src.job_crawler.cli ^
  --adapter playwright ^
  --platform liepin ^
  --city 成都 ^
  --keywords "AI产品经理" ^
  --max-pages 1 ^
  --headful ^
  --output data/test_liepin.csv
```

**验证数据库：**
```sql
-- 查看3个平台的数据分布
SELECT platform, COUNT(*)
FROM job_crawler.jobs
GROUP BY platform;
```

---

## 📋 阶段3 完成后的报告模板

请在 `CODEX_CHANGELOG.md` 中记录以下内容：

```markdown
## [阶段3] 多平台扩展 - YYYY-MM-DD HH:MM

### 创建文件
- src/job_crawler/adapters/platforms/__init__.py
- src/job_crawler/adapters/platforms/boss.py
- src/job_crawler/adapters/platforms/liepin.py

### 修改文件
- src/job_crawler/adapters/playwright_site.py

### 主要改动
1. 创建 platforms 包：集中管理多平台配置
2. BOSS 配置：添加 BOSS 直聘的 URL 模板和选择器
3. 猎聘配置：添加猎聘的 URL 模板和选择器
4. 注册平台：在 SITE_CONFIGS 字典中添加 boss 和 liepin
5. 向下兼容：使用 try-except + 内联默认配置

### 遇到的问题
[如果有问题，在这里描述]

### 待 Claude Code 审查
- [ ] 文件结构正确性
- [ ] 平台配置完整性
- [ ] 选择器有效性（需要用户实际测试）

### 特别说明
选择器可能需要用户根据平台实际 HTML 结构调整，建议：
1. 先测试 BOSS：打开页面，用开发者工具检查选择器
2. 再测试猎聘：同样检查选择器
3. 如果采集失败，调试 HTML 并更新选择器
```

---

## 🚀 Codex 开始执行提示

请严格按照《代码优化指南.md》中阶段3的代码示例进行创建和修改。

**重要提示：**
1. **选择器可能需要调整**：提供的选择器仅供参考，实际平台 HTML 可能已变化
2. **先完成结构，再调试选择器**：可以先创建文件框架，选择器留空或使用占位符
3. **向下兼容设计**：使用 try-except 导入，确保即使不创建 platforms 也能运行
4. **注意导入路径**：`from ..playwright_site import SiteConfig`（两个点，向上一级）
5. 完成后在 `CODEX_CHANGELOG.md` 中记录改动

祝顺利！ 🎉

---

---

## 📝 阶段2 详细任务清单

### 任务 2.1：创建数据库初始化 SQL

**创建文件：** `src/job_crawler/storage/init_db.sql`

**文件内容：** 参考《代码优化指南.md》第 449-557 行，创建完整的建表语句。

**关键表：**
- `jobs`：职位表（核心表）
- `crawl_history`：采集历史表
- `platform_accounts`：平台账号表
- `daily_stats`：每日统计表

**注意：**
- 使用 `utf8mb4` 字符集
- 添加必要的索引（job_link 唯一索引、平台索引、城市索引等）
- 薪资字段包含原始文本和解析后的最低/最高值

---

### 任务 2.2：创建 SQLAlchemy ORM 模型

**创建文件：** `src/job_crawler/storage/models.py`

**文件内容：** 参考《代码优化指南.md》第 587-665 行

**关键模型：**
1. `Job` 类：映射 jobs 表
2. `CrawlHistory` 类：映射 crawl_history 表

**字段对应：**
- 基础信息：platform, title, company_name, city
- 薪资：salary, salary_min, salary_max, salary_months
- 要求：experience_requirement, education_requirement
- 正文：responsibilities_text, requirements_text
- 分类：is_ai_related, is_b2b_or_platform, ai_direction
- 元数据：crawled_at, updated_at, is_detail_fetched

---

### 任务 2.3：创建数据库操作类

**创建文件：** `src/job_crawler/storage/database.py`

**文件内容：** 参考《代码优化指南.md》第 673-859 行

**关键方法：**
1. `__init__(db_url)`：初始化数据库连接
2. `init_tables()`：创建所有表
3. `save_job(record, normalized)`：保存单条职位（带去重）
4. `save_jobs_batch(records, normalized_rows)`：批量保存
5. `get_jobs_without_detail()`：获取未抓详情的职位
6. `log_crawl()`：记录采集历史
7. `get_stats()`：获取统计数据
8. `_parse_salary(text)`：解析薪资范围

**特殊逻辑：**
- 根据 job_link 去重
- 如果已存在但未抓详情，则更新详情字段
- 薪资解析支持 "20-30K" 和 "2-3万" 格式

---

### 任务 2.4：创建 storage 包的初始化文件

**创建文件：** `src/job_crawler/storage/__init__.py`

**文件内容：**
```python
from .database import Database
from .models import Job, CrawlHistory

__all__ = ['Database', 'Job', 'CrawlHistory']
```

---

### 任务 2.5：更新依赖文件

**修改文件：** `requirements.txt`

**在文件末尾添加：**
```
sqlalchemy>=2.0.0
pymysql>=1.1.0
```

---

### 任务 2.6：集成到 CLI（导入和参数）

**修改文件：** `src/job_crawler/cli.py`

#### 步骤 1：添加导入

在文件顶部（约第 11 行后）添加：
```python
from .storage.database import Database
```

#### 步骤 2：添加 CLI 参数

在 `build_parser()` 函数中，`--raw-output` 参数后（约第 31 行后）添加：
```python
parser.add_argument("--db-url", default="",
                    help="MySQL连接字符串，格式: mysql+pymysql://user:pass@host:port/dbname")
parser.add_argument("--save-to-db", action="store_true",
                    help="保存到MySQL数据库（同时保留CSV导出）")
```

---

### 任务 2.7：集成到 CLI（普通采集模式）

**修改文件：** `src/job_crawler/cli.py`

**定位：** 找到 `main()` 函数中的这段代码（约第 228-232 行）：

```python
records = adapter.crawl(context)
if not records:
    print("[WARN] 未采集到数据。请检查关键词、平台选择器或登录状态。")
    return 1
```

**在这段代码之后、`records, dup_count = _dedupe_records(records)` 之前，插入：**

```python
records = adapter.crawl(context)
if not records:
    print("[WARN] 未采集到数据。请检查关键词、平台选择器或登录状态。")
    return 1

# ===== 新增：保存到数据库（可选） =====
if args.save_to_db:
    from .normalize import normalize_jobs
    db_url = args.db_url or "mysql+pymysql://root:your_password@localhost:3306/job_crawler"
    db = Database(db_url)
    db.init_tables()
    rows = normalize_jobs(records)
    stats = db.save_jobs_batch(records, rows)
    print(f"[INFO] 数据库保存: 新增 {stats['new']} 条, 跳过 {stats['skipped']} 条")
# ===== 数据库保存结束 =====

records, dup_count = _dedupe_records(records)
```

**注意：**
- 不要删除原有的去重逻辑
- 数据库保存是可选的（通过 `--save-to-db` 参数控制）
- 默认数据库连接使用 `localhost:3306`，可通过 `--db-url` 自定义

---

### 任务 2.8：集成到 CLI（补抓详情模式）

**修改文件：** `src/job_crawler/cli.py`

**定位：** 找到补抓模式中的这段代码（约第 216-222 行）：

```python
adapter.enrich_records(context, selected)
rows = _sync_backfilled_rows(existing_df, records)
normalized_path = export_normalized_csv(rows, args.output)
print(f"[OK] 详情补抓后CSV已生成: {normalized_path}")
detail_rows = [r for r in rows if _row_has_detail(r)]
detail_only_path = export_normalized_csv(detail_rows, _detail_only_output_path(args.output))
print(f"[OK] 仅详情行CSV已生成: {detail_only_path}（{len(detail_rows)}/{len(rows)}）")
```

**在 `rows = _sync_backfilled_rows(existing_df, records)` 之后、`normalized_path = export_normalized_csv...` 之前，插入：**

```python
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
```

---

## ✅ 阶段2 完成标准

完成以上所有修改后，请检查：

### 1. 文件创建清单
- [ ] `src/job_crawler/storage/__init__.py` 已创建
- [ ] `src/job_crawler/storage/init_db.sql` 已创建
- [ ] `src/job_crawler/storage/models.py` 已创建
- [ ] `src/job_crawler/storage/database.py` 已创建

### 2. 文件修改清单
- [ ] `requirements.txt` 已添加 sqlalchemy 和 pymysql
- [ ] `src/job_crawler/cli.py` 已添加导入
- [ ] `src/job_crawler/cli.py` 已添加 --db-url 和 --save-to-db 参数
- [ ] `src/job_crawler/cli.py` 普通采集模式已集成数据库保存
- [ ] `src/job_crawler/cli.py` 补抓模式已集成数据库保存

### 3. 代码语法检查
- [ ] 没有语法错误
- [ ] 缩进正确
- [ ] 所有导入语句正确
- [ ] SQL 语句格式正确

### 4. 功能验证（需要用户手动测试）
用户需要先初始化数据库：
```bash
# 安装新依赖
pip install -r requirements.txt

# 初始化数据库（需要 MySQL 已安装并运行）
mysql -u root -p < src/job_crawler/storage/init_db.sql
```

然后测试命令：
```bash
python -m src.job_crawler.cli ^
  --adapter playwright ^
  --platform zhilian ^
  --city 成都 ^
  --keywords "AI产品经理" ^
  --max-pages 1 ^
  --headful ^
  --save-to-db ^
  --db-url "mysql+pymysql://root:your_password@localhost:3306/job_crawler" ^
  --output data/test_stage2.csv
```

---

## 📋 阶段2 完成后的报告模板

请在 `CODEX_CHANGELOG.md` 中记录以下内容：

```markdown
## [阶段2] MySQL 数据层 - YYYY-MM-DD HH:MM

### 创建文件
- src/job_crawler/storage/__init__.py
- src/job_crawler/storage/init_db.sql
- src/job_crawler/storage/models.py
- src/job_crawler/storage/database.py

### 修改文件
- requirements.txt
- src/job_crawler/cli.py

### 主要改动
1. 数据库设计：创建 jobs、crawl_history、platform_accounts、daily_stats 四张表
2. ORM 模型：使用 SQLAlchemy 创建 Job 和 CrawlHistory 模型
3. 数据库操作：实现保存、去重、更新、查询、统计等功能
4. CLI 集成：添加 --save-to-db 和 --db-url 参数
5. 薪资解析：支持 "20-30K" 和 "2-3万" 格式自动解析为最低/最高值
6. 向下兼容：保留 CSV 导出功能，数据库保存为可选

### 遇到的问题
[如果有问题，在这里描述]

### 待 Claude Code 审查
- [ ] 数据库设计合理性
- [ ] ORM 模型完整性
- [ ] 数据库操作正确性
- [ ] CLI 集成无冲突
```

---

## 🚀 Codex 开始执行提示

请严格按照《代码优化指南.md》中阶段2的代码示例进行创建和修改。

**重要提示：**
1. 创建文件时注意目录结构（需要先创建 `src/job_crawler/storage/` 目录）
2. SQL 文件使用 UTF-8 编码保存
3. `cli.py` 修改时注意不要破坏现有逻辑
4. 数据库连接字符串中的密码需要用户后续自己修改
5. 完成后在 `CODEX_CHANGELOG.md` 中记录改动

祝顺利！ 🎉

---

---

## 📝 阶段1 详细任务清单（已完成）

### 任务 1.1：Cookie 持久化

**文件：** `src/job_crawler/adapters/playwright_site.py`

#### 步骤 1：添加导入
在文件顶部（约第 6 行后）添加：
```python
from pathlib import Path
```

#### 步骤 2：修改 crawl 方法的浏览器启动逻辑

**定位：** 找到 `def crawl(self, context: CrawlContext)` 方法中的这段代码（约第 134-137 行）：
```python
with sync_playwright() as p:
    browser = p.chromium.launch(headless=not context.headful)
    page = browser.new_page()
    detail_page = browser.new_page() if context.fetch_detail else None
```

**替换为：**
```python
with sync_playwright() as p:
    # 使用持久化上下文保存登录状态
    user_data_dir = Path.home() / ".crawler_sessions" / context.platform
    user_data_dir.mkdir(parents=True, exist_ok=True)

    browser_context = p.chromium.launch_persistent_context(
        user_data_dir=str(user_data_dir),
        headless=not context.headful,

        # 关键：屏蔽自动化特征
        args=[
            '--disable-blink-features=AutomationControlled',
        ],

        # 环境配置
        viewport={'width': 1920, 'height': 1080},
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        locale='zh-CN',
        timezone_id='Asia/Shanghai',
    )

    # 注入反检测脚本
    browser_context.add_init_script("""
        // 隐藏 webdriver 属性
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });

        // 伪装 Chrome 插件
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5]
        });

        // 伪装语言
        Object.defineProperty(navigator, 'languages', {
            get: () => ['zh-CN', 'zh', 'en-US', 'en']
        });

        // 伪装 platform
        Object.defineProperty(navigator, 'platform', {
            get: () => 'Win32'
        });
    """)

    page = browser_context.pages[0] if browser_context.pages else browser_context.new_page()
    detail_page = browser_context.new_page() if context.fetch_detail else None
```

#### 步骤 3：替换所有 browser.close()

在 `crawl` 方法中，找到所有 `browser.close()` 并替换为 `browser_context.close()`

**大约在这些位置：**
- 第 158 行
- 第 199 行
- 第 238 行

#### 步骤 4：修改 enrich_records 方法

**定位：** 找到 `def enrich_records(self, context: CrawlContext, records: list[JobRecord])` 方法中的浏览器启动代码（约第 249-252 行）：

```python
with sync_playwright() as p:
    browser = p.chromium.launch(headless=not context.headful)
    page = browser.new_page()
    detail_page = browser.new_page()
```

**替换为：**
```python
with sync_playwright() as p:
    user_data_dir = Path.home() / ".crawler_sessions" / context.platform
    user_data_dir.mkdir(parents=True, exist_ok=True)

    browser_context = p.chromium.launch_persistent_context(
        user_data_dir=str(user_data_dir),
        headless=not context.headful,
        args=['--disable-blink-features=AutomationControlled'],
        viewport={'width': 1920, 'height': 1080},
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        locale='zh-CN',
        timezone_id='Asia/Shanghai',
    )

    browser_context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en-US', 'en']});
    """)

    page = browser_context.pages[0] if browser_context.pages else browser_context.new_page()
    detail_page = browser_context.new_page()
```

同样，将 `enrich_records` 方法中的 `browser.close()` 改为 `browser_context.close()`（约第 301 行）

---

### 任务 1.2：行为模拟（模拟真实用户）

**文件：** `src/job_crawler/adapters/playwright_site.py`

**定位：** 找到 `_fetch_detail` 方法（约第 398 行开始）

在这个方法中，找到这段代码：
```python
if _looks_like_verification_page(page):
    data["_verification_blocked"] = "1"
    return data

ds = cfg.detail_selectors
```

**在 `if _looks_like_verification_page...` 之后、`ds = cfg.detail_selectors` 之前，插入以下代码：**

```python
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
        steps=random.randint(5, 15)  # 分多步移动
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
                steps=random.randint(3, 8)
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
```

---

### 任务 1.3：增强验证页检测

**文件：** `src/job_crawler/adapters/playwright_site.py`

#### 步骤 1：扩展验证关键词

**定位：** 找到 `_looks_like_verification_page` 函数中的 `signals` 列表（约第 115-122 行）：

```python
signals = [
    "security verification",
    "验证连接安全性",
    "请勾选下方复选框",
    "edgeone",
    "腾讯云",
]
```

**替换为：**
```python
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
```

#### 步骤 2：添加 URL 检测

**定位：** 在 `_looks_like_verification_page` 函数的开头（约第 105 行），在 `try: title = ...` 之前添加：

```python
def _looks_like_verification_page(page) -> bool:
    # 检查 URL 是否包含验证页特征
    try:
        url = page.url.lower()
        if any(keyword in url for keyword in ["verify", "captcha", "security", "challenge"]):
            return True
    except Exception:
        pass

    # 原有的检测逻辑
    try:
        title = (page.title() or "").lower()
    # ... 后续代码保持不变
```

---

### 任务 1.4：优化延时策略

**文件：** `src/job_crawler/cli.py`

**定位：** 找到 `build_parser` 函数中的这两行（约第 24-25 行）：

```python
parser.add_argument("--detail-delay-ms", type=int, default=1200, help="详情页抓取间隔（毫秒）")
parser.add_argument("--detail-delay-jitter-ms", type=int, default=800, help="详情页抓取随机抖动（毫秒）")
```

**替换为：**
```python
parser.add_argument("--detail-delay-ms", type=int, default=2500, help="详情页抓取间隔（毫秒）")
parser.add_argument("--detail-delay-jitter-ms", type=int, default=2500, help="详情页抓取随机抖动（毫秒）")
```

---

### 任务 1.5：随机跳过职位

**文件：** `src/job_crawler/adapters/playwright_site.py`

**定位：** 找到 `enrich_records` 方法中的循环（约第 260-264 行）：

```python
for i, record in enumerate(records, start=1):
    if not record.job_link:
        continue
    print(f"[INFO] 补抓详情 {i}/{len(records)}: {record.title} | {record.company_name}")
    self._sleep_detail_delay(detail_page, context)
```

**替换为：**
```python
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
```

---

## ✅ 完成标准

完成以上所有修改后，请检查：

1. **文件修改清单：**
   - [ ] `src/job_crawler/adapters/playwright_site.py` 已修改
   - [ ] `src/job_crawler/cli.py` 已修改

2. **关键改动确认：**
   - [ ] 添加了 `from pathlib import Path` 导入
   - [ ] `crawl` 方法使用了 `launch_persistent_context`
   - [ ] `enrich_records` 方法使用了 `launch_persistent_context`
   - [ ] 所有 `browser.close()` 改为 `browser_context.close()`
   - [ ] `_fetch_detail` 方法添加了行为模拟代码
   - [ ] 验证页检测关键词已扩展
   - [ ] 添加了 URL 检测逻辑
   - [ ] `cli.py` 中延时参数改为 2500
   - [ ] `enrich_records` 循环中添加了随机跳过和长休息

3. **代码语法检查：**
   - [ ] 没有语法错误
   - [ ] 缩进正确
   - [ ] 所有括号、引号匹配

---

## 📋 完成后的报告模板

请在 `CODEX_CHANGELOG.md` 中记录以下内容：

```markdown
## [阶段1] 风控优化 - YYYY-MM-DD

### 修改文件
- src/job_crawler/adapters/playwright_site.py
- src/job_crawler/cli.py

### 主要改动
1. Cookie 持久化：使用 launch_persistent_context
2. 反检测：注入脚本屏蔽 navigator.webdriver
3. 行为模拟：添加滚动、鼠标移动、随机停留
4. 验证检测：扩展关键词 + URL 检测
5. 延时优化：默认延时改为 2500-5000ms
6. 随机跳过：10%概率跳过职位 + 每10条长休息

### 遇到的问题
[如果有问题，在这里描述]

### 待 Claude Code 审查
- [ ] 代码完整性
- [ ] 功能正确性
- [ ] 潜在问题
```

---

## 🚀 开始执行

请按照上述任务清单完成所有修改。

**重要提示：**
- 严格按照代码示例修改
- 注意保留原有代码的其他部分
- 修改完成后在 `CODEX_CHANGELOG.md` 中记录
- 告知用户让 Claude Code 审查

祝顺利！ 🎉
