from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .crawler_task_manager import CrawlerTaskManager
from .dashboard_service import build_summary, get_filter_options, get_jobs_page


BASE_DIR = Path(__file__).resolve().parents[2]
WEB_DIR = BASE_DIR / "web_dashboard"
task_manager = CrawlerTaskManager(BASE_DIR)

app = FastAPI(title="JD Dashboard", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if WEB_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIR)), name="assets")


class StartBackfillRequest(BaseModel):
    platform: str = "zhilian"
    city: str = "成都"
    backfill_input: str = "data/jobs_zhilian.csv"
    output: str = "data/jobs_zhilian_detail.csv"
    raw_output: str = "data/jobs_zhilian_detail_raw.csv"
    backfill_limit: int = 5
    detail_delay_ms: int = 4000
    detail_delay_jitter_ms: int = 4000
    keep_browser_open: bool = True
    headful: bool = True
    only_empty_detail: bool = True


@app.get("/api/summary")
def api_summary(file: Optional[str] = Query(default=None)):
    try:
        return build_summary(file)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/jobs")
def api_jobs(
    file: Optional[str] = Query(default=None),
    q: str = Query(default=""),
    city: str = Query(default=""),
    ai_only: bool = Query(default=False),
    b2b_only: bool = Query(default=False),
    has_detail: str = Query(default="", pattern="^(|yes|no)$"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
):
    try:
        return get_jobs_page(
            file,
            q=q,
            city=city,
            ai_only=ai_only,
            b2b_only=b2b_only,
            has_detail=has_detail,
            offset=offset,
            limit=limit,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/filters")
def api_filters(file: Optional[str] = Query(default=None)):
    try:
        return get_filter_options(file)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/crawler/start")
def api_crawler_start(payload: StartBackfillRequest):
    try:
        return task_manager.start_backfill(
            platform=payload.platform,
            city=payload.city,
            backfill_input=payload.backfill_input,
            output=payload.output,
            raw_output=payload.raw_output,
            backfill_limit=payload.backfill_limit,
            detail_delay_ms=payload.detail_delay_ms,
            detail_delay_jitter_ms=payload.detail_delay_jitter_ms,
            keep_browser_open=payload.keep_browser_open,
            headful=payload.headful,
            only_empty_detail=payload.only_empty_detail,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/crawler/continue")
def api_crawler_continue():
    try:
        return task_manager.send_continue()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/crawler/stop")
def api_crawler_stop():
    try:
        return task_manager.stop()
    except Exception as exc:  # pragma: no cover
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/crawler/status")
def api_crawler_status():
    return task_manager.get_status()


@app.get("/api/crawler/logs")
def api_crawler_logs(tail: int = Query(default=200, ge=1, le=1000)):
    return task_manager.get_logs(tail=tail)


@app.get("/")
def index():
    index_file = WEB_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Dashboard frontend not found")
    return FileResponse(index_file)
