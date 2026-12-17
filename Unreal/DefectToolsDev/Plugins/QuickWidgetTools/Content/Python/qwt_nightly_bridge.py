"""Send non-secret gather data over a private pipe to Unreal's bundled Python."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time


def _read(stream, events):
    try:
        for line in stream:
            events.put(line)
    finally:
        events.put(None)


def _consume(process, request, progress, stopped):
    events = queue.Queue()
    threading.Thread(target=_read, args=(process.stdout, events), daemon=True).start()
    process.stdin.write((json.dumps(request, allow_nan=False) + "\n").encode("ascii"))
    process.stdin.flush()
    deadline = time.monotonic() + 120
    while True:
        if stopped.is_set() and not process.stdin.closed:
            process.stdin.close()  # The child finishes the current shot before stopping.
            deadline = time.monotonic() + 900
        if time.monotonic() > deadline:
            raise RuntimeError("Ftrack timed out. Preview again to check for partial changes.")
        try:
            line = events.get(timeout=0.2)
        except queue.Empty:
            continue
        if line is None:
            raise RuntimeError("Nightly worker stopped. Check the plugin installation and preview again.")
        event = json.loads(line)
        if event["kind"] == "progress":
            if not stopped.is_set():
                deadline = time.monotonic() + 900
            progress(event["current"], event["total"], event["label"])
        elif event["kind"] == "result":
            return event["result"]
        elif event["kind"] == "error":
            raise RuntimeError(event["message"])
        else:
            raise RuntimeError("Unexpected Nightly worker response. Please preview again.")


def run(executable, request, progress, stopped):
    if request.get("action") not in ("preview", "publish", "preview_dailies", "dailies"):
        raise ValueError("Unknown Nightly operation.")
    if stopped.is_set():
        return dict(ok=False, cancelled=True, summary="Cancelled.", details=[])
    worker = Path(__file__).resolve().with_name("qwt_nightly_worker.py")
    if not worker.is_file():
        raise RuntimeError("Nightly worker is missing. Update Quick Widget Tools.")
    try:
        with subprocess.Popen(
            [str(executable), "-I", "-B", "-S", "-u", str(worker)],
            cwd=str(worker.parent), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={k: v for k, v in os.environ.items() if not k.upper().startswith("FTRACK_")
                 and k.upper() != "SSLKEYLOGFILE"},
        ) as process:
            try:
                return _consume(process, request, progress, stopped)
            finally:
                if not process.stdin.closed:
                    process.stdin.close()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
    except (OSError, ValueError, KeyError, TypeError):
        raise RuntimeError("Cannot communicate with the Nightly worker. Preview again to check the gather.") from None

