# 项目交接说明（给 Claude Code）

## 1. 项目目标（当前阶段）

用户目标不是做商用爬虫，而是做一个“求职决策工具”：

- 采集成都及相关城市的 `AI产品经理 / 智能化产品经理 / 数据产品经理（偏B端/平台）` 招聘信息
- 结构化导出为模板字段（已对齐 `JD采样表格模板.md`）
- 在本地页面查看数据与统计
- 后续基于样本做岗位要求分析（真实门槛、匹配度、简历方向）

当前重点是：**稳定低频采样 + 本地可视化 + 后续分析准备**。

## 2. 当前完成情况（最新）

### 2.1 采集与结构化（已可用）

已完成：

- Python CLI 采集框架（MVP）
  - `src/job_crawler/cli.py`
  - `src/job_crawler/models.py`
  - `src/job_crawler/normalize.py`
  - `src/job_crawler/exporters.py`
- 适配器
  - `MockAdapter`（流程验证）
  - `PlaywrightSiteAdapter`（当前主要跑智联）
- 智联列表页采集（可跑）
- 智联详情补抓（`--backfill-input`）
- 登录态持久化（Playwright persistent context）
- 断点续跑（优先从已有输出继续）
- 风控检测与主动停止（避免持续撞验证）
- 去重（导出前去重）
- 详情文本拆分增强（职责/要求）
- 自动导出“仅详情行”文件（用于查看/分析）

### 2.2 页面可视化（已可用）

已完成本地 Dashboard（前端 + FastAPI）：

- 统计卡片（总岗位、已补详情、成都岗位、AI相关、B端/平台等）
- 分布统计（城市/经验/学历/AI方向/职位名称Top）
- 明细表格（按模板字段顺序）
- 行点击查看职责/任职要求原文
- 页面端任务控制（方案A：启动 CLI 子进程）
  - 开始补抓
  - 继续（向子进程 stdin 发回车）
  - 停止任务
  - 状态 / 进度 / 日志
- 任务完成后自动刷新看板数据

### 2.3 当前数据状态（用户本地）

已存在/常见文件：

- `data/jobs_zhilian.csv`（列表页采样，约 120 条）
- `data/jobs_zhilian_detail.csv`（全量表，部分行有详情）
- `data/jobs_zhilian_detail_raw.csv`（原始结构）
- `data/jobs_zhilian_detail_only.csv`（仅详情行，若本轮任务导出成功会生成）

实际进展（最近一次观察）：

- 总记录约 `120`
- 已补详情约 `19`
- 剩余未补详情约 `101`

## 3. 关键架构与文件说明（请优先读）

### 3.1 `src/job_crawler/adapters/playwright_site.py`

这是采集核心文件（智联/BOSS等 Playwright 适配器）。

关键功能：

- `crawl(context)`：列表采集（可选详情）
- `enrich_records(context, records)`：按已有记录补抓详情
- `_fetch_detail(...)`：详情抓取 + 验证页识别
- `_post_process_detail_text(...)` / `_split_jd_blocks(...)`：职责/要求拆分
- 登录态持久化（`launch_persistent_context`）

已做增强：

- 验证页检测（title/body + URL 特征）
- 风控触发时停止后续抓取
- 详情延时 + 抖动
- 详情页用独立页面对象，避免覆盖列表页

### 3.2 `src/job_crawler/cli.py`

这是采集主入口。

支持两种主模式：

- 普通采集（列表/详情）
- 详情补抓模式（`--backfill-input`）

关键特性：

- 断点续跑：若输出文件存在，则优先从输出文件继续
- 去重（导出前）
- 自动导出 `*_only.csv`（仅保留有详情的记录）
- 保留用户手填列（如 `你的初判（A/B/C）`、`备注`）的兼容逻辑

### 3.3 `src/job_crawler/dashboard_service.py`

Dashboard 数据服务层（读 CSV -> 返回统计与分页结果）。

功能：

- 读取 CSV（默认 `data/jobs_zhilian_detail_only.csv`）
- 文件不存在时回退到全量 CSV（`*.csv`）
- 生成 summary/distributions
- 分页与筛选（城市、AI、B端平台、关键词、是否有详情）

注意：

- 已修复 `/api/jobs` 返回 `NaN` 导致 FastAPI 500（统一转空值）

### 3.4 `src/job_crawler/dashboard_app.py`

FastAPI 应用（本地看板 + API）。

接口：

- `GET /api/summary`
- `GET /api/jobs`
- `GET /api/filters`
- `POST /api/crawler/start`
- `POST /api/crawler/continue`
- `POST /api/crawler/stop`
- `GET /api/crawler/status`
- `GET /api/crawler/logs`
- `GET /`（页面）

### 3.5 `src/job_crawler/crawler_task_manager.py`

页面端任务控制核心（方案A）。

实现方式：

- 用 `subprocess.Popen(...)` 启动 `python -m src.job_crawler.cli ...`
- `stdin=PIPE`，通过 `/api/crawler/continue` 给 CLI 的 `input()` 发回车
- 后台线程读取 stdout/stderr 日志
- 从日志解析进度（如 `补抓详情 x/y`）

当前状态机（按钮逻辑依赖它）：

- `idle`
- `starting`
- `waiting_login`
- `running`
- `waiting_close`（任务结束但 `--keep-browser-open` 时等待回车关闭浏览器）
- `stopping`
- `success`
- `failed`
- `stopped`

已做优化：

- 在 `waiting_close` 状态点击停止时，优先发送回车做优雅退出，尽量避免 Playwright Node `EPIPE` 噪音
- 停止过程中屏蔽部分 EPIPE 日志噪音

### 3.6 前端页面文件

- `web_dashboard/index.html`
- `web_dashboard/styles.css`
- `web_dashboard/app.js`

前端功能：

- 看板展示
- 表格/详情抽屉
- 页面端爬虫任务控制（开始/继续/停止）
- 日志窗口
- 任务成功后自动刷新数据

## 4. 当前已知问题 / 风险 / 限制

### 4.1 智联详情页风控强（最核心）

表现：

- 详情页容易触发 `Security Verification`
- 有时一轮补抓第 1 条就触发验证

结论：

- 这是平台风控限制，不是主代码链路崩溃
- 当前策略应是低频分批，不追求全自动高并发

### 4.2 任务控制仍是“方案A”（基于 CLI + stdin）

现状：

- 可用，改动小，适合当前阶段
- 但存在 CLI 中多个 `input()` 语义靠日志推断的问题

风险：

- 任务状态识别依赖日志关键词，可能受日志文案变化影响

### 4.3 文本拆分仍有少量未拆开

当前拆分已明显改善，但仍有少量：

- `任职需求` / `岗位需求` 等变体未完全覆盖
- 或 JD 文案结构非常自由

### 4.4 数据质量与代表性仍在积累中

当前详情样本数还不够高（约 19 条），用于最终结论还偏少。

建议：

- 先积累到 `30-50` 条详情样本做第一版分析

## 5. 已修复过的重要问题（避免重复排查）

- Python 3.9 与 `playwright` 新版本依赖兼容问题（已锁定 `playwright<1.50.0`）
- `dataclass(slots=True)` 在 Python 3.9 不兼容（已去掉）
- `mock` 模式不应强依赖 playwright（已延迟导入）
- `薪资月数` 错把 `3-5年` 识别成 `35`（已修复，仅从薪资字段提取）
- `/api/jobs` 因 `NaN` 触发 FastAPI 500（已修复）
- FastAPI 在 Python 3.9 下 `str | None` 类型注解报错（已改 `Optional[str]`）
- 页面默认读取 `*_only.csv` 时文件不存在导致加载失败（已加回退到全量 CSV）

## 6. 建议 Claude Code 优先关注 / 可继续改进的点

### A. 采样稳定性策略（优先，非必改代码）

当前最现实方向不是继续猛改爬虫，而是做“稳定低频采样策略”：

- 每轮 3-5 条详情
- 高延时/随机抖动
- 连续触发风控后暂停
- 优先补抓高价值岗位（成都 + AI + B端/平台）

可以帮助用户制定“采样运营方案”，而不是一味技术对抗。

### B. Dashboard 分析能力（很值得继续做）

目前页面是“统计 + 明细查看”，下一步建议做真正的分析输出：

- 成都岗位要求 Top（技能/要求项）
- AI/B端/平台岗位比例
- 数据能力/技术背景/行业经验要求占比
- 用户画像匹配岗位池（基于筛选规则）

可做为：

- 新 API：`/api/analysis/...`
- 页面新板块：结论卡、Top 要求列表、匹配度视图

### C. 页面交互细节优化（次优先级）

- 状态名称中文化（`waiting_close` -> `等待关闭确认`）
- `waiting_close` 时继续按钮文案动态改为“确认关闭并结束任务”
- 增加 `仅详情/全量` 数据文件切换开关
- 增加手动刷新统计与任务状态的节流/轮询策略优化

### D. 详情拆分规则再增强（可做）

继续覆盖更多变体：

- `任职需求`
- `职位职责`
- `岗位说明`
- 英文/混合写法

### E. 多平台扩展（中期）

如果用户决定继续采样，可扩展：

- BOSS 直聘
- 猎聘

但当前不建议过早陷入多平台反爬复杂度。

## 7. 当前建议的后续规划（给 Claude Code 的方案方向）

### 阶段1（短期）：稳定积累样本

目标：

- 通过页面端任务控制，分批补抓详情
- 将详情样本从 ~19 提升到 `30-50`

建议策略（给用户）：

- 每轮 `5` 条
- `detail_delay_ms/jitter_ms` 提高到 `4000-6000`
- 触发验证即停，隔一段时间再跑

### 阶段2（并行）：开始做第一版岗位要求分析

目标：

- 不等全量详情，先输出一版“成都 AI/B端/平台 岗位要求画像”

建议产出：

- Top 要求
- 门槛项 vs 加分项
- 匹配用户背景（B端/平台项目经理 + 技术背景 + 电网行业）的岗位类型

### 阶段3（中期）：扩展与完善

- 多平台采样（如需要）
- XLSX 导出（更方便离线查看）
- 本地存储（SQLite / DuckDB）
- 更强去重与增量采集

## 8. 本地运行 / 复现命令（最新）

### 8.1 安装依赖

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

### 8.2 Mock 流程验证

```bash
python -m src.job_crawler.cli --adapter mock --output data/jobs_mock.csv
```

### 8.3 智联列表采集（不抓详情）

```bash
python -m src.job_crawler.cli --adapter playwright --platform zhilian --city 成都 --keywords "AI产品经理,智能化产品经理,数据产品经理" --max-pages 2 --headful --debug-html-dir data\debug_html --output data/jobs_zhilian.csv
```

### 8.4 详情补抓（命令行）

```bash
python -m src.job_crawler.cli --adapter playwright --platform zhilian --city 成都 --backfill-input data/jobs_zhilian.csv --only-empty-detail --backfill-limit 5 --headful --detail-delay-ms 4000 --detail-delay-jitter-ms 4000 --keep-browser-open --output data/jobs_zhilian_detail.csv --raw-output data/jobs_zhilian_detail_raw.csv
```

### 8.5 启动本地看板（含页面端任务控制）

```bash
uvicorn src.job_crawler.dashboard_app:app --reload --port 8008
```

浏览器：

```text
http://127.0.0.1:8008
```

## 9. 给 Claude Code 的协作重点（请直接看这些）

1. `src/job_crawler/crawler_task_manager.py`
   - 状态机与按钮语义一致性
   - 日志解析鲁棒性
   - stop/continue 的边界条件

2. `src/job_crawler/dashboard_app.py`
   - API 错误处理
   - 页面任务控制接口设计是否还需扩展（如 reset / clear logs）

3. `src/job_crawler/dashboard_service.py`
   - 分析接口扩展空间
   - 数据质量/空值/编码兼容性

4. `web_dashboard/app.js`
   - UI 交互细节与状态映射
   - 轮询与自动刷新逻辑
   - 用户体验优化（状态中文、按钮文案）

## 10. 额外说明（重要）

- 用户当前最关心的是“稳定采样是否还能改进，以及如何持续积累数据”，不是继续无限堆爬虫技巧。
- 当前最现实路径是：**低频分批 + 页面端可视化控制 + 先做分析结论**。
- 若平台风控持续强，不必强求全量，优先保证“足够代表性的样本”用于求职决策。

