from __future__ import annotations

import os
import queue
import re
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


LOGIN_PROMPT_HINTS = ["按回车继续", "手动登录", "完成验证"]
WAIT_CLOSE_HINT = "浏览器保持打开，检查完成后回终端按回车关闭"
PROGRESS_RE = re.compile(r"补抓详情\s+(\d+)\s*/\s*(\d+)")


@dataclass
class CrawlerTaskState:
    status: str = "idle"  # idle|starting|waiting_login|running|waiting_close|stopping|success|failed|stopped
    pid: Optional[int] = None
    started_at: Optional[float] = None
    ended_at: Optional[float] = None
    exit_code: Optional[int] = None
    progress_current: int = 0
    progress_total: int = 0
    message: str = ""
    command: list[str] = field(default_factory=list)
    logs: deque[str] = field(default_factory=lambda: deque(maxlen=600))

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "pid": self.pid,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "exit_code": self.exit_code,
            "progress_current": self.progress_current,
            "progress_total": self.progress_total,
            "message": self.message,
            "command": self.command,
        }


class CrawlerTaskManager:
    def __init__(self, workdir: str | Path):
        self.workdir = str(workdir)
        self._lock = threading.RLock()
        self._proc: Optional[subprocess.Popen] = None
        self._state = CrawlerTaskState()
        self._log_queue: "queue.Queue[str]" = queue.Queue()
        self._reader_threads: list[threading.Thread] = []
        self._watcher_thread: Optional[threading.Thread] = None

    def _append_log(self, line: str) -> None:
        line = line.rstrip("\r\n")
        if not line:
            return
        with self._lock:
            # Playwright/Node can emit EPIPE noise if the process is force-stopped while pipes are closing.
            if self._state.status in {"stopping", "stopped"} and (
                "EPIPE: broken pipe" in line
                or "Unhandled 'error' event" in line
                or "node:events:" in line
            ):
                self._state.message = "任务停止中（忽略 Playwright 管道关闭日志）"
                return
            self._state.logs.append(line)
            self._state.message = line
            if WAIT_CLOSE_HINT in line:
                self._state.status = "waiting_close"
            elif any(hint in line for hint in LOGIN_PROMPT_HINTS):
                if self._state.status in {"starting", "running"}:
                    self._state.status = "waiting_login"
            m = PROGRESS_RE.search(line)
            if m:
                self._state.progress_current = int(m.group(1))
                self._state.progress_total = int(m.group(2))
                self._state.status = "running"
            if "[WARN] 详情页触发安全验证" in line:
                self._state.message = "详情页触发安全验证，任务已主动停止后续抓取"

    def _read_stream(self, stream, prefix: str = "") -> None:
        try:
            for raw in iter(stream.readline, ""):
                line = raw.strip("\n")
                self._append_log(f"{prefix}{line}" if prefix else line)
        except Exception as exc:  # pragma: no cover
            self._append_log(f"[ERR] log reader failed: {exc}")
        finally:
            try:
                stream.close()
            except Exception:
                pass

    def _watch_process(self) -> None:
        proc = self._proc
        if proc is None:
            return
        code = proc.wait()
        with self._lock:
            self._state.exit_code = code
            self._state.ended_at = time.time()
            if self._state.status == "stopping":
                self._state.status = "stopped"
            elif code == 0:
                self._state.status = "success"
            else:
                self._state.status = "failed"
            self._state.pid = None
        with self._lock:
            self._proc = None

    def start_backfill(
        self,
        *,
        platform: str,
        city: str,
        backfill_input: str,
        output: str,
        raw_output: str,
        backfill_limit: int,
        detail_delay_ms: int,
        detail_delay_jitter_ms: int,
        keep_browser_open: bool = True,
        headful: bool = True,
        only_empty_detail: bool = True,
    ) -> dict[str, Any]:
        with self._lock:
            if self._proc and self._proc.poll() is None:
                raise RuntimeError("A crawler task is already running")

            cmd = [
                sys.executable,
                "-m",
                "src.job_crawler.cli",
                "--adapter",
                "playwright",
                "--platform",
                platform,
                "--city",
                city,
                "--backfill-input",
                backfill_input,
                "--backfill-limit",
                str(backfill_limit),
                "--detail-delay-ms",
                str(detail_delay_ms),
                "--detail-delay-jitter-ms",
                str(detail_delay_jitter_ms),
                "--output",
                output,
            ]
            if raw_output:
                cmd.extend(["--raw-output", raw_output])
            if headful:
                cmd.append("--headful")
            if keep_browser_open:
                cmd.append("--keep-browser-open")
            if only_empty_detail:
                cmd.append("--only-empty-detail")

            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            proc = subprocess.Popen(
                cmd,
                cwd=self.workdir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )

            self._proc = proc
            self._state = CrawlerTaskState(
                status="starting",
                pid=proc.pid,
                started_at=time.time(),
                command=cmd,
            )
            self._append_log(f"[TASK] started pid={proc.pid}")

            self._reader_threads = [
                threading.Thread(target=self._read_stream, args=(proc.stdout, ""), daemon=True),
                threading.Thread(target=self._read_stream, args=(proc.stderr, "[STDERR] "), daemon=True),
            ]
            for t in self._reader_threads:
                t.start()

            self._watcher_thread = threading.Thread(target=self._watch_process, daemon=True)
            self._watcher_thread.start()

            return self.get_status()

    def send_continue(self) -> dict[str, Any]:
        with self._lock:
            proc = self._proc
            if not proc or proc.poll() is not None or not proc.stdin:
                raise RuntimeError("No active crawler task")
            proc.stdin.write("\n")
            proc.stdin.flush()
            if self._state.status in {"waiting_login", "waiting_close"}:
                self._state.status = "running"
            self._append_log("[TASK] sent newline to crawler process")
            return self.get_status()

    def stop(self, timeout_sec: float = 5.0) -> dict[str, Any]:
        with self._lock:
            proc = self._proc
            if not proc or proc.poll() is not None:
                return self.get_status()
            current_status = self._state.status

        # If crawler is waiting for a final "press Enter to close browser", prefer graceful exit.
        if current_status == "waiting_close":
            try:
                self._append_log("[TASK] task is waiting_close, sending newline for graceful shutdown")
                self.send_continue()
                deadline = time.time() + timeout_sec
                while time.time() < deadline:
                    with self._lock:
                        if self._proc is None or self._proc.poll() is not None:
                            return self.get_status()
                    time.sleep(0.15)
            except Exception:
                pass

        with self._lock:
            proc = self._proc
            if not proc or proc.poll() is not None:
                return self.get_status()
            self._state.status = "stopping"
            self._append_log("[TASK] stopping crawler process...")
            proc.terminate()

        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            with self._lock:
                if self._proc is None or self._proc.poll() is not None:
                    return self.get_status()
            time.sleep(0.15)

        with self._lock:
            proc = self._proc
            if proc and proc.poll() is None:
                self._append_log("[TASK] terminate timeout, killing process")
                proc.kill()
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            status = self._state.to_dict()
            status["is_running"] = bool(self._proc and self._proc.poll() is None)
            if status["progress_total"] > 0:
                status["progress_rate"] = round(status["progress_current"] / status["progress_total"], 4)
            else:
                status["progress_rate"] = 0.0
            return status

    def get_logs(self, tail: int = 200) -> dict[str, Any]:
        with self._lock:
            logs = list(self._state.logs)[-max(1, min(1000, tail)) :]
            return {
                "status": self._state.status,
                "logs": logs,
            }
