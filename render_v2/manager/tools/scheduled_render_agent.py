"""Worker V2 companion: submit due groups with a scoped Worker-key lease.

This process deliberately imports only Manager V2 source. It never imports
Worker runtime packages, launches Unreal, or loads the Manager credential.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import signal
import sys
from threading import Event, Thread

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherConnection
from portable_pipe_tools.render_farm.schedule_executor import execute_schedule_run, ScheduleInterrupted


def registered_projects(settings_path: Path) -> tuple[Path, list[str]]:
    settings = json.loads(settings_path.read_text(encoding="utf-8-sig"))
    root = Path(str(settings.get("dropbox_root") or "")).expanduser().resolve(strict=True)
    if not str(settings.get("dropbox_root") or "").strip() or not root.is_dir():
        raise ValueError("Scheduled rendering needs the Worker's configured Dropbox root.")
    projects = []
    for item in settings.get("registered_projects", []):
        if not isinstance(item, dict):
            continue
        project = str(item.get("project_id") or "").strip()
        if not project or project in (".", "..") or any(c in project for c in "/\\:\0"):
            continue
        try:
            farm = Path(str(item.get("render_farm_root") or "")).resolve(strict=True)
            uproject = Path(str(item.get("local_uproject") or ""))
            expected = (root / project / "RenderFarm").resolve(strict=True)
            if (farm != expected or not farm.is_dir() or not farm.is_relative_to(root)
                    or not uproject.is_absolute() or uproject.suffix.lower() != ".uproject"
                    or not isinstance(json.loads(uproject.read_text(encoding="utf-8-sig")), dict)):
                continue
        except (OSError, ValueError):
            continue
        projects.append(project)
    return root, projects


def run_agent(dispatcher, *, settings_path: Path, worker_id: str, stop: Event,
              poll_seconds: float = 30, progress=print, activity=lambda _: None) -> None:
    progress("Scheduled rendering companion started (Pacific time, automatic PST/PDT).")
    while not stop.is_set():
        delay = poll_seconds
        try:
            root, projects = registered_projects(settings_path)
            if projects:
                response = dispatcher.claim_schedule_run(worker_id, projects)
                run = response.get("run")
                if response.get("run_available") and isinstance(run, dict):
                    activity(True)
                    try:
                        execute_schedule_run(dispatcher, run, worker_id=worker_id,
                            repository_root=root, projects=projects, stopped=stop.is_set, progress=progress)
                    finally:
                        activity(False)
            else:
                progress("Scheduled rendering waiting: no registered local Dropbox projects are available.")
                delay = max(120, delay)
        except ScheduleInterrupted as error:
            progress(str(error))
        except Exception as error:
            progress(f"Scheduled rendering warning: {type(error).__name__}: {error}")
            delay = max(120, delay)
        stop.wait(delay)
    progress("Scheduled rendering companion stopped; unsubmitted work remains resumable.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", required=True, type=Path)
    parser.add_argument("--worker-id", required=True)
    parser.add_argument("--worker-connection", required=True, type=Path)
    parser.add_argument("--watch-stdin", action="store_true",
                        help="Stop when the parent sends a line or its pipe closes")
    args = parser.parse_args(argv)
    # Explicit worker-only file: inherited Manager configuration is never read.
    settings = json.loads(args.worker_connection.read_text(encoding="utf-8-sig"))
    dispatcher = DispatcherClient(DispatcherConnection(settings["api_url"], "worker", settings["worker_token"]))
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    if args.watch_stdin:
        def parent_watch():
            sys.stdin.readline()
            stop.set()
        Thread(target=parent_watch, name="schedule-parent-watch", daemon=True).start()
    run_agent(dispatcher, settings_path=args.settings, worker_id=args.worker_id,
              stop=stop, progress=lambda message: print(message, flush=True),
              activity=lambda active: print("::schedule-companion-active::" if active
                                             else "::schedule-companion-idle::", flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
