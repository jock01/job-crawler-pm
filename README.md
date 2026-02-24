# 招聘岗位采集与结构化（AI产品经理方向）

这个项目用于采集招聘平台职位信息，并按 `JD采样表格模板.md` 的字段输出为 CSV，方便后续做岗位要求分析。

## 当前版本能力（MVP）

- 统一职位数据模型（原始字段 + 结构化字段）
- 规则化字段补全（AI相关、B端/平台、数据能力、技术背景等）
- 导出为 CSV（列名与模板一致）
- `mock` 适配器（用内置示例数据验证流程）
- `Playwright` 适配器骨架（支持手动登录后抓取，需按站点调整选择器）

## 安装

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
```

## 快速开始（先验证流程）

```bash
python -m src.job_crawler.cli --adapter mock --output data/jobs_mock.csv
```

输出文件会包含与你的采样模板一致的关键列。

## Playwright 采集（半自动，推荐）

适用于 BOSS/智联/猎聘这类需要登录的平台。

示例（以通用站点配置运行）：

```bash
python -m src.job_crawler.cli ^
  --adapter playwright ^
  --platform zhilian ^
  --keywords "AI产品经理,大模型产品经理,智能化产品经理,数据产品经理" ^
  --city 成都 ^
  --output data/jobs_boss.csv ^
  --max-pages 5 ^
  --headful ^
  --fetch-detail ^
  --detail-delay-ms 1500 ^
  --detail-delay-jitter-ms 1000 ^
  --debug-html-dir data/debug_html
```

说明：

- 首次运行会打开浏览器，你需要手动登录。
- 由于各平台 DOM 结构变化频繁，`src/job_crawler/adapters/playwright_site.py` 中的选择器需要按页面实际情况调整。
- 默认不抓详情页（速度更快，适合大规模采样）；需要更完整字段时加 `--fetch-detail`。
- 建议详情抓取加上适度延时（`--detail-delay-ms` / `--detail-delay-jitter-ms`）降低触发风控概率。
- 如需观察程序结束时页面状态，可加 `--keep-browser-open`，程序会等待你回车后再关闭浏览器。
- 建议先抓 `1-2` 页验证字段，再扩大采样量。

## 从已有CSV补抓详情（推荐，降低风控）

当你已经有列表页导出的 CSV（例如 `data/jobs_zhilian.csv`）时，可以直接按 `岗位链接` 补抓详情正文，而不用重跑搜索列表。

```bash
python -m src.job_crawler.cli ^
  --adapter playwright ^
  --platform zhilian ^
  --city 成都 ^
  --backfill-input data/jobs_zhilian.csv ^
  --only-empty-detail ^
  --backfill-limit 30 ^
  --headful ^
  --detail-delay-ms 1800 ^
  --detail-delay-jitter-ms 1200 ^
  --keep-browser-open ^
  --output data/jobs_zhilian_backfilled.csv
```

说明：

- `--only-empty-detail`：只补抓职责/要求为空的记录，避免重复访问详情页。
- `--backfill-limit`：建议先用 `20-30` 条测试，确认稳定后再扩大。
- `--keep-browser-open`：任务完成后保留浏览器，方便你确认是否触发验证页。

## 输出字段（与模板对齐）

核心字段包括：

- 平台、搜索关键词、职位名称、公司名称、城市、薪资、经验要求、学历要求
- 公司行业、公司规模、岗位链接
- 是否B端/平台、是否AI相关、AI方向
- 是否要求数据能力、是否要求技术背景、是否要求行业经验
- 岗位职责原文、任职要求原文
- 你的初判（默认空）

## 建议迭代路线

1. 先用 `mock` 验证流程
2. 调整一个平台的选择器并跑通 `50-100` 条
3. 扩展第二个平台
4. 增加去重（标题+公司+描述 hash）
5. 增加本地库（SQLite/DuckDB）做增量采集

## 本地可视化看板（前端 + 本地 API）

用于直观看岗位统计、筛选明细、查看职责/要求原文（默认读取 `data/jobs_zhilian_detail.csv`）。

### 启动方式

```bash
uvicorn src.job_crawler.dashboard_app:app --reload --port 8008
```

浏览器打开：

```text
http://127.0.0.1:8008
```

### 看板功能（当前版本）

- 统计卡片：总岗位、已补详情、成都岗位、AI相关、B端/平台等
- 图表列表：城市/经验/学历/AI方向/职位名称 Top
- 详情补抓进度条
- 明细表格（按模板字段列顺序展示）
- 点击行查看职责/任职要求原文
- 筛选：城市、AI相关、B端平台、是否有详情、关键词搜索
