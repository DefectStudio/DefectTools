"""Own the separate Manager-source schedule companion while listening is active."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread
from typing import Callable


class ScheduledRenderAgent:
    def __init__(self, settings_path: Path, worker_id: str, *, progress: Callable[[str], None],
                 worker_root: Path | None = None):
        self.settings_path, self.worker_id, self.progress = Path(settings_path), worker_id, progress
        self.worker_root = worker_root or Path(__file__).resolve().parents[3]
        self.process: subprocess.Popen | None = None
        self._busy = Event()

    @property
    def is_busy(self) -> bool:
        return self._busy.is_set()

    def start(self) -> None:
        if self.process is not None and self.process.poll() is None:
            raise RuntimeError("The previous scheduling companion is still stopping. Retry Start Worker shortly.")
        manager = self.worker_root.parent / "manager"
        helper = manager / "tools" / "scheduled_render_agent.py"
        connection = self.worker_root / "worker_company_connection.json"
        if not helper.is_file() or not (manager / "src" / "portable_pipe_tools").is_dir():
            raise FileNotFoundError("Scheduled rendering companion is missing. Update the complete Defect Tools checkout, including render_v2/manager.")
        if not connection.is_file():
            raise FileNotFoundError("Scheduled rendering needs worker_company_connection.json in the Worker checkout.")
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(manager / "src")
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        environment["PYTHONUNBUFFERED"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8"
        # Do not pass a Manager token inherited from another launcher.
        for key in tuple(environment):
            if "MANAGER" in key.upper() and "TOKEN" in key.upper():
                environment.pop(key, None)
        self.process = subprocess.Popen(
            [sys.executable, str(helper), "--settings", str(self.settings_path),
             "--worker-id", self.worker_id, "--worker-connection", str(connection), "--watch-stdin"],
            cwd=manager, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            close_fds=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._busy.clear()
        process = self.process
        def read_output():
            assert process.stdout is not None
            for line in process.stdout:
                if line.strip() == "::schedule-companion-active::":
                    if self.process is process:
                        self._busy.set()
                    continue
                if line.strip() == "::schedule-companion-idle::":
                    if self.process is process:
                        self._busy.clear()
                    continue
                self.progress("[Schedule] " + line.rstrip())
            code = process.wait()
            if self.process is process:
                self._busy.clear()
            if code:
                self.progress(f"[Schedule] Companion exited with code {code}; scheduled submissions are unavailable until Worker restart.")
        Thread(target=read_output, name="schedule-output", daemon=True).start()

    def stop(self, *, wait: bool = False) -> None:
        process = self.process
        if process is None or process.poll() is not None:
            return
        if process.stdin is not None:
            try:
                process.stdin.write("stop\n")
                process.stdin.flush()
                process.stdin.close()
            except (OSError, ValueError):
                pass
        def finish():
            try:
                process.wait(timeout=50)
            except subprocess.TimeoutExpired:
                # D1 has the immutable plans and stable request IDs, including
                # any accepted transaction whose response was interrupted.
                try:
                    process.terminate()
                except OSError:
                    pass  # It may have exited just as the timeout elapsed.
                self.progress("[Schedule] Companion did not stop promptly; its durable run can resume on another Worker.")
        if wait:
            finish()
        else:
            Thread(target=finish, name="schedule-stop", daemon=True).start()
