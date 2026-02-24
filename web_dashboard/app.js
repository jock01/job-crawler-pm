const state = {
  file: "data/jobs_zhilian_detail_only.csv",
  filters: { q: "", city: "", ai_only: false, b2b_only: false, has_detail: "" },
  paging: { offset: 0, limit: 30, total: 0 },
  columns: [],
  fieldMap: {},
  rows: [],
  summary: null,
  distributions: {},
  crawler: {
    status: "idle",
    progress_current: 0,
    progress_total: 0,
    progress_rate: 0,
    message: "",
    is_running: false,
    logs: [],
    lastSeenEndToken: "",
  },
};

const els = {
  fileInput: document.getElementById("fileInput"),
  reloadBtn: document.getElementById("reloadBtn"),
  filePath: document.getElementById("filePath"),
  summaryCards: document.getElementById("summaryCards"),
  chartGrid: document.getElementById("chartGrid"),
  keywordBars: document.getElementById("keywordBars"),
  progressText: document.getElementById("progressText"),
  progressRate: document.getElementById("progressRate"),
  progressFill: document.getElementById("progressFill"),
  qInput: document.getElementById("qInput"),
  citySelect: document.getElementById("citySelect"),
  detailSelect: document.getElementById("detailSelect"),
  aiOnly: document.getElementById("aiOnly"),
  b2bOnly: document.getElementById("b2bOnly"),
  applyBtn: document.getElementById("applyBtn"),
  resetBtn: document.getElementById("resetBtn"),
  jobsTable: document.getElementById("jobsTable"),
  prevBtn: document.getElementById("prevBtn"),
  nextBtn: document.getElementById("nextBtn"),
  pageInfo: document.getElementById("pageInfo"),
  drawer: document.getElementById("drawer"),
  drawerTitle: document.getElementById("drawerTitle"),
  drawerMeta: document.getElementById("drawerMeta"),
  drawerResp: document.getElementById("drawerResp"),
  drawerReq: document.getElementById("drawerReq"),
  drawerLink: document.getElementById("drawerLink"),
  closeDrawer: document.getElementById("closeDrawer"),
  toast: document.getElementById("toast"),
  crawlerStatusBadge: document.getElementById("crawlerStatusBadge"),
  crawlerPlatform: document.getElementById("crawlerPlatform"),
  crawlerCity: document.getElementById("crawlerCity"),
  crawlerBackfillInput: document.getElementById("crawlerBackfillInput"),
  crawlerOutput: document.getElementById("crawlerOutput"),
  crawlerRawOutput: document.getElementById("crawlerRawOutput"),
  crawlerLimit: document.getElementById("crawlerLimit"),
  crawlerDelay: document.getElementById("crawlerDelay"),
  crawlerJitter: document.getElementById("crawlerJitter"),
  crawlerHeadful: document.getElementById("crawlerHeadful"),
  crawlerKeepOpen: document.getElementById("crawlerKeepOpen"),
  crawlerOnlyEmpty: document.getElementById("crawlerOnlyEmpty"),
  startCrawlerBtn: document.getElementById("startCrawlerBtn"),
  continueCrawlerBtn: document.getElementById("continueCrawlerBtn"),
  stopCrawlerBtn: document.getElementById("stopCrawlerBtn"),
  refreshCrawlerBtn: document.getElementById("refreshCrawlerBtn"),
  crawlerMeta: document.getElementById("crawlerMeta"),
  crawlerProgressText: document.getElementById("crawlerProgressText"),
  crawlerProgressRate: document.getElementById("crawlerProgressRate"),
  crawlerProgressFill: document.getElementById("crawlerProgressFill"),
  crawlerLogs: document.getElementById("crawlerLogs"),
};

let crawlerPollTimer = null;

function qs(params) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v === "" || v === null || v === undefined) return;
    sp.set(k, String(v));
  });
  return sp.toString();
}

async function fetchJson(url, options = undefined) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.add("show");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => els.toast.classList.remove("show"), 2000);
}

function formatPct(v) {
  return `${(Number(v || 0) * 100).toFixed(1)}%`;
}

function normalizeValue(v) {
  if (v === null || v === undefined) return "";
  return String(v);
}

function renderCards(summary) {
  const cards = [
    ["总岗位数", summary.total_rows],
    ["已补详情", summary.detail_completed_rows, `剩余 ${summary.detail_remaining_rows}`],
    ["成都岗位", summary.chengdu_rows],
    ["AI相关", summary.ai_related_rows],
    ["B端/平台", summary.b2b_platform_rows],
    ["数据能力要求", summary.data_skill_rows, `明确要求 ${summary.data_skill_strict_rows}`],
    ["技术背景要求", summary.tech_bg_rows, `明确要求 ${summary.tech_bg_strict_rows}`],
    ["详情完成率", formatPct(summary.detail_completion_rate)],
  ];
  els.summaryCards.innerHTML = cards
    .map(
      ([label, value, sub]) => `
    <div class="card">
      <div class="label">${label}</div>
      <div class="value">${value}</div>
      <div class="sub">${sub || ""}</div>
    </div>`
    )
    .join("");

  els.progressText.textContent = `${summary.detail_completed_rows} / ${summary.total_rows}`;
  els.progressRate.textContent = formatPct(summary.detail_completion_rate);
  els.progressFill.style.width = `${Math.max(0, Math.min(100, Number(summary.detail_completion_rate || 0) * 100))}%`;
}

function renderBars(container, items, alt = false) {
  const list = Array.isArray(items) ? items : [];
  const max = Math.max(1, ...list.map((i) => i.count || 0));
  container.innerHTML = list
    .map(
      (item) => `
    <div class="bar-row">
      <div class="name" title="${item.label}">${item.label}</div>
      <div class="count">${item.count}</div>
      <div class="bar-track"><div class="bar-fill ${alt ? "alt" : ""}" style="width:${((item.count || 0) / max) * 100}%"></div></div>
    </div>`
    )
    .join("");
}

function renderChartGrid(distributions) {
  const order = ["城市分布", "经验要求分布", "学历要求分布", "AI方向分布", "职位名称Top", "岗位关键词分布"];
  const html = order
    .filter((name) => distributions[name])
    .map((name) => {
      const list = (distributions[name] || []).slice(0, 8);
      const max = Math.max(1, ...list.map((a) => a.count || 0));
      return `
      <div class="chart-card">
        <div class="chart-title">${name}</div>
        <div class="list-bars">
          ${list
            .map(
              (x) => `
            <div class="bar-row">
              <div class="name" title="${x.label}">${x.label}</div>
              <div class="count">${x.count}</div>
              <div class="bar-track"><div class="bar-fill" style="width:${((x.count || 0) / max) * 100}%"></div></div>
            </div>`
            )
            .join("")}
        </div>
      </div>`;
    })
    .join("");
  els.chartGrid.innerHTML = html || `<div class="muted">暂无统计数据</div>`;
  renderBars(els.keywordBars, (distributions["常见能力关键词"] || []).slice(0, 10), true);
}

function renderTable() {
  const columns = state.columns || [];
  const f = state.fieldMap || {};
  const actionTh = "<th>查看</th>";
  const head = `<thead><tr>${actionTh}${columns.map((c) => `<th>${c}</th>`).join("")}</tr></thead>`;

  const rowsHtml = (state.rows || [])
    .map((row, idx) => {
      const hasDetail =
        normalizeValue(row[f.responsibilities]).trim() || normalizeValue(row[f.requirements]).trim() ? "yes" : "no";
      const tds = columns
        .map((col) => {
          const value = normalizeValue(row[col]);
          if (col === f.is_ai || col === f.is_b2b) {
            return `<td><span class="tag ${value === "是" ? "" : "no"}">${value || "-"}</span></td>`;
          }
          return `<td><div class="cell-clamp" title="${value.replace(/"/g, "&quot;")}">${value}</div></td>`;
        })
        .join("");
      return `<tr data-idx="${idx}" data-has-detail="${hasDetail}">
        <td><button class="ghost view-btn">详情</button></td>
        ${tds}
      </tr>`;
    })
    .join("");

  els.jobsTable.innerHTML = head + `<tbody>${rowsHtml}</tbody>`;
  els.jobsTable.querySelectorAll(".view-btn").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      const tr = e.target.closest("tr");
      const row = state.rows[Number(tr.dataset.idx)];
      openDrawer(row);
    });
  });
}

function openDrawer(row) {
  const f = state.fieldMap;
  els.drawerTitle.textContent = normalizeValue(row[f.title]) || "岗位详情";
  els.drawerMeta.textContent = `${normalizeValue(row[f.company])} | ${normalizeValue(row[f.city])} | ${normalizeValue(row[f.salary])}`;
  els.drawerResp.textContent = normalizeValue(row[f.responsibilities]) || "（暂无）";
  els.drawerReq.textContent = normalizeValue(row[f.requirements]) || "（暂无）";
  const link = normalizeValue(row[f.link]);
  els.drawerLink.textContent = link || "（无）";
  els.drawerLink.href = link || "#";
  els.drawer.classList.add("open");
}

function closeDrawer() {
  els.drawer.classList.remove("open");
}

function currentQueryParams() {
  return {
    file: state.file,
    q: state.filters.q,
    city: state.filters.city,
    ai_only: state.filters.ai_only,
    b2b_only: state.filters.b2b_only,
    has_detail: state.filters.has_detail,
    offset: state.paging.offset,
    limit: state.paging.limit,
  };
}

async function loadSummaryAndFilters() {
  const [summaryData, filterData] = await Promise.all([
    fetchJson(`/api/summary?${qs({ file: state.file })}`),
    fetchJson(`/api/filters?${qs({ file: state.file })}`),
  ]);

  state.summary = summaryData.summary;
  state.distributions = summaryData.distributions;
  state.columns = summaryData.columns;
  state.fieldMap = summaryData.field_map;

  els.filePath.textContent = `数据文件：${summaryData.summary.file_path}`;
  renderCards(summaryData.summary);
  renderChartGrid(summaryData.distributions);

  const currentCity = els.citySelect.value;
  els.citySelect.innerHTML =
    `<option value="">全部</option>` + (filterData.cities || []).map((c) => `<option value="${c}">${c}</option>`).join("");
  if ([...els.citySelect.options].some((o) => o.value === currentCity)) {
    els.citySelect.value = currentCity;
  }
}

async function loadJobs() {
  const data = await fetchJson(`/api/jobs?${qs(currentQueryParams())}`);
  state.rows = data.records || [];
  state.columns = data.columns || state.columns;
  state.fieldMap = data.field_map || state.fieldMap;
  state.paging.total = data.total || 0;
  const pageNo = Math.floor(state.paging.offset / state.paging.limit) + 1;
  const pageTotal = Math.max(1, Math.ceil(state.paging.total / state.paging.limit));
  els.pageInfo.textContent = `第 ${pageNo} / ${pageTotal} 页（共 ${state.paging.total} 条）`;
  els.prevBtn.disabled = state.paging.offset <= 0;
  els.nextBtn.disabled = state.paging.offset + state.paging.limit >= state.paging.total;
  renderTable();
}

async function reloadAll(resetPage = true) {
  try {
    if (resetPage) state.paging.offset = 0;
    await loadSummaryAndFilters();
    await loadJobs();
  } catch (err) {
    console.error(err);
    showToast(`加载失败：${err.message || err}`);
  }
}

function getCrawlerPayload() {
  return {
    platform: els.crawlerPlatform.value,
    city: els.crawlerCity.value.trim() || "成都",
    backfill_input: els.crawlerBackfillInput.value.trim() || "data/jobs_zhilian.csv",
    output: els.crawlerOutput.value.trim() || "data/jobs_zhilian_detail.csv",
    raw_output: els.crawlerRawOutput.value.trim() || "",
    backfill_limit: Number(els.crawlerLimit.value || 5),
    detail_delay_ms: Number(els.crawlerDelay.value || 4000),
    detail_delay_jitter_ms: Number(els.crawlerJitter.value || 4000),
    keep_browser_open: !!els.crawlerKeepOpen.checked,
    headful: !!els.crawlerHeadful.checked,
    only_empty_detail: !!els.crawlerOnlyEmpty.checked,
  };
}

function renderCrawlerStatus(status) {
  state.crawler = { ...state.crawler, ...(status || {}) };
  const s = state.crawler.status || "idle";
  els.crawlerStatusBadge.textContent = s;
  els.crawlerStatusBadge.className = `status-badge ${s}`;
  const cur = Number(state.crawler.progress_current || 0);
  const total = Number(state.crawler.progress_total || 0);
  const rate = Number(state.crawler.progress_rate || 0);
  els.crawlerProgressText.textContent = total > 0 ? `${cur} / ${total}` : "0 / 0";
  els.crawlerProgressRate.textContent = total > 0 ? formatPct(rate) : "0%";
  els.crawlerProgressFill.style.width = `${Math.max(0, Math.min(100, rate * 100))}%`;

  const meta = [];
  if (state.crawler.pid) meta.push(`PID ${state.crawler.pid}`);
  if (state.crawler.exit_code !== null && state.crawler.exit_code !== undefined) meta.push(`exit=${state.crawler.exit_code}`);
  if (state.crawler.message) meta.push(state.crawler.message);
  els.crawlerMeta.textContent = meta.join(" | ");

  // Button state machine:
  // idle/success/failed/stopped -> only start
  // starting -> none (wait for logs/state)
  // waiting_login -> only continue
  // running -> only stop
  // waiting_close -> continue (confirm close) and stop both allowed
  // stopping -> none
  const canStart = ["idle", "success", "failed", "stopped"].includes(s);
  const canContinue = ["waiting_login", "waiting_close"].includes(s);
  const canStop = ["running", "waiting_close"].includes(s);
  els.startCrawlerBtn.disabled = !canStart;
  els.continueCrawlerBtn.disabled = !canContinue;
  els.stopCrawlerBtn.disabled = !canStop;
}

function renderCrawlerLogs(logs) {
  state.crawler.logs = logs || [];
  els.crawlerLogs.textContent = state.crawler.logs.join("\n");
  els.crawlerLogs.scrollTop = els.crawlerLogs.scrollHeight;
}

async function refreshCrawlerStatusAndLogs() {
  try {
    const [status, logs] = await Promise.all([fetchJson("/api/crawler/status"), fetchJson("/api/crawler/logs?tail=200")]);
    const prevStatus = state.crawler.status;
    renderCrawlerStatus(status);
    renderCrawlerLogs(logs.logs || []);

    if (["success", "failed", "stopped"].includes(state.crawler.status) && prevStatus !== state.crawler.status) {
      if (state.crawler.status === "success") {
        // Use crawler output as dashboard source and refresh table/stats automatically.
        const payload = getCrawlerPayload();
        state.file = payload.output;
        els.fileInput.value = payload.output;
        await reloadAll(false);
        showToast("补抓任务完成，数据已刷新");
      } else if (state.crawler.status === "failed") {
        showToast("补抓任务失败，请查看日志");
      } else {
        showToast("任务已停止");
      }
    }
  } catch (err) {
    console.error(err);
  }
}

function startCrawlerPolling() {
  stopCrawlerPolling();
  refreshCrawlerStatusAndLogs();
  crawlerPollTimer = setInterval(refreshCrawlerStatusAndLogs, 1500);
}

function stopCrawlerPolling() {
  if (crawlerPollTimer) {
    clearInterval(crawlerPollTimer);
    crawlerPollTimer = null;
  }
}

async function startCrawlerTask() {
  try {
    const payload = getCrawlerPayload();
    await fetchJson("/api/crawler/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    renderCrawlerStatus({ status: "starting", message: "任务已启动，等待日志..." });
    showToast("补抓任务已启动");
    startCrawlerPolling();
  } catch (err) {
    showToast(`启动失败：${err.message || err}`);
  }
}

async function continueCrawlerTask() {
  try {
    await fetchJson("/api/crawler/continue", { method: "POST" });
    showToast("已发送继续信号（回车）");
    refreshCrawlerStatusAndLogs();
  } catch (err) {
    showToast(`继续失败：${err.message || err}`);
  }
}

async function stopCrawlerTask() {
  try {
    await fetchJson("/api/crawler/stop", { method: "POST" });
    showToast("已请求停止任务");
    refreshCrawlerStatusAndLogs();
  } catch (err) {
    showToast(`停止失败：${err.message || err}`);
  }
}

function bindEvents() {
  els.reloadBtn.addEventListener("click", () => {
    state.file = els.fileInput.value.trim() || state.file;
    reloadAll(true);
  });
  els.applyBtn.addEventListener("click", () => {
    state.filters = {
      q: els.qInput.value.trim(),
      city: els.citySelect.value,
      ai_only: els.aiOnly.checked,
      b2b_only: els.b2bOnly.checked,
      has_detail: els.detailSelect.value,
    };
    reloadAll(true);
  });
  els.resetBtn.addEventListener("click", () => {
    els.qInput.value = "";
    els.citySelect.value = "";
    els.aiOnly.checked = false;
    els.b2bOnly.checked = false;
    els.detailSelect.value = "";
    state.filters = { q: "", city: "", ai_only: false, b2b_only: false, has_detail: "" };
    reloadAll(true);
  });
  els.prevBtn.addEventListener("click", () => {
    state.paging.offset = Math.max(0, state.paging.offset - state.paging.limit);
    loadJobs().catch((err) => showToast(err.message || String(err)));
  });
  els.nextBtn.addEventListener("click", () => {
    state.paging.offset += state.paging.limit;
    loadJobs().catch((err) => showToast(err.message || String(err)));
  });
  els.closeDrawer.addEventListener("click", closeDrawer);
  els.drawer.addEventListener("click", (e) => {
    if (e.target === els.drawer) closeDrawer();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });

  els.startCrawlerBtn.addEventListener("click", startCrawlerTask);
  els.continueCrawlerBtn.addEventListener("click", continueCrawlerTask);
  els.stopCrawlerBtn.addEventListener("click", stopCrawlerTask);
  els.refreshCrawlerBtn.addEventListener("click", refreshCrawlerStatusAndLogs);
}

bindEvents();
reloadAll(true);
startCrawlerPolling();
