"""Run each batch in the current Windows user's configured ftrack MCP session."""

import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time


_SITE = "https://defect.ftrackapp.com"
_START_TIMEOUT = 120
_IDLE_TIMEOUT = 900
_CANCEL_TIMEOUT = 900
_HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _installation():
    root = Path.home() / ".codex" / "integrations" / "ftrack-mcp"
    for path in ("start.ps1", "upstream/server.py", ".venv/Scripts/python.exe"):
        if not (root / path).is_file():
            raise RuntimeError(f"Missing {path} in your Codex ftrack MCP installation ({root}).")
    return root


def _check_config(root):
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib
    try:
        with (root.parents[1] / "config.toml").open("rb") as config:
            entry = tomllib.load(config)["mcp_servers"]["ftrack"]
        args = entry["args"]
        launcher = Path(args[args.index("-File") + 1])
    except (OSError, KeyError, IndexError, ValueError, TypeError, AttributeError):
        raise RuntimeError("Configure your Codex ftrack MCP before publishing.") from None
    if not entry.get("enabled", True) or launcher != root / "start.ps1":
        raise RuntimeError("Enable your local Defect ftrack MCP in Codex before publishing.")


def _safe_message(exc):
    message = str(exc)
    key = os.getenv("FTRACK_API_KEY")
    if key:
        message = message.replace(key, "[redacted]")
    if re.search(r"(?i)(api[_ -]?key|password|bearer|token|signature|https?://\S+\?)", message):
        return "ftrack reported an error. Check the MCP connection and permissions."
    return message[:1000]


def _profile(root):
    # Extract only the expected literals. Launching start.ps1 here would open
    # a second stdio command loop instead of giving this worker its session.
    script = (root / "start.ps1").read_text(encoding="utf-8-sig")

    def setting(name):
        values = re.findall(
            rf"""(?im)^[ \t]*\${re.escape(name)}\s*=\s*['"]([^'"\r\n]+)['"]\s*(?:#.*)?$""",
            script,
        )
        if len(values) != 1:
            raise RuntimeError(f"Could not verify {name} in your ftrack MCP launcher.")
        return values[0]

    if setting("env:FTRACK_SERVER").rstrip("/").lower() != _SITE:
        raise RuntimeError("Your ftrack MCP must point to defect.ftrackapp.com.")
    cache = Path(setting("cacheRoot"))
    if not cache.is_absolute() or cache.drive.startswith("\\\\") or not (cache / "credentials.xml").is_file():
        raise RuntimeError("Missing local ftrack MCP credentials. Reconnect the MCP as your Windows user.")
    return cache


def _load_credentials(cache):
    # Only the isolated worker receives the account through a private pipe.
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0"
    env = dict(os.environ, PSModulePath=str(ps / "Modules"),
               SHOTGATHER_CREDENTIAL_PATH=str(cache / "credentials.xml"))
    command = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$cred = Import-Clixml -LiteralPath $env:SHOTGATHER_CREDENTIAL_PATH
if ($cred -isnot [System.Management.Automation.PSCredential]) {exit 1}
@{user=$cred.UserName; key=$cred.GetNetworkCredential().Password} | ConvertTo-Json -Compress
"""
    try:
        result = subprocess.run(
            [str(ps / "powershell.exe"), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", command],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=30, check=True, creationflags=_HIDDEN,
        )
        data = json.loads(result.stdout)
        if not data["user"] or not data["key"]:
            raise ValueError
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        raise RuntimeError("Cannot unlock the ftrack MCP credentials for this Windows user.") from None
    os.environ.update(FTRACK_SERVER=_SITE, FTRACK_API_USER=data["user"], FTRACK_API_KEY=data["key"])


def _connect(root):
    _check_config(root)
    cache = _profile(root)
    work = cache.parent / "ShotGather" / "ftrack"
    for key, folder in (
        ("TEMP", "temp"), ("TMP", "temp"), ("TMPDIR", "temp"),
        ("XDG_CACHE_HOME", "cache"), ("FASTMCP_HOME", "fastmcp"),
        ("FTRACK_API_SCHEMA_CACHE_PATH", "schema"),
    ):
        path = work / folder
        path.mkdir(parents=True, exist_ok=True)
        os.environ[key] = str(path)
    _load_credentials(cache)
    sys.path.insert(0, str(root / "upstream"))
    import server

    session = server.session()
    if session.server_url.rstrip("/").lower() != _SITE or session.api_user != os.environ["FTRACK_API_USER"]:
        session.close()
        raise RuntimeError("Your MCP connected to an unexpected ftrack site or account.")
    os.environ.pop("FTRACK_API_KEY", None)
    return session


def _read_events(stream, events):
    try:
        for line in stream:
            events.put(line)
    finally:
        events.put(None)


def _consume(process, request, progress, cancel):
    events = queue.Queue()
    threading.Thread(target=_read_events, args=(process.stdout, events), daemon=True).start()
    process.stdin.write((json.dumps(request, allow_nan=False) + "\n").encode("ascii"))
    process.stdin.flush()
    deadline = time.monotonic() + _START_TIMEOUT
    cancelling = False
    while True:
        if not cancelling and cancel():
            cancelling = True
            deadline = time.monotonic() + _CANCEL_TIMEOUT
            process.stdin.close()  # Finish the current shot before stopping.
        if time.monotonic() >= deadline:
            raise RuntimeError("Timed out waiting for ftrack. Preview again to check for partial uploads.")
        try:
            line = events.get(timeout=0.2)
        except queue.Empty:
            continue
        if line is None:
            raise RuntimeError("The ftrack MCP worker exited unexpectedly. Preview before retrying.")
        try:
            event = json.loads(line)
        except (UnicodeError, ValueError):
            raise RuntimeError("The ftrack MCP worker sent invalid data.") from None
        if not isinstance(event, dict):
            raise RuntimeError("Invalid response from the ftrack MCP worker.")
        if event.get("type") == "progress":
            if not cancelling:
                deadline = time.monotonic() + _IDLE_TIMEOUT
            progress(event["current"], event["total"], event["label"])
        elif event.get("type") == "error":
            raise RuntimeError(event["message"])
        elif event.get("type") == "result" and isinstance(event.get("result"), dict):
            return event["result"]
        else:
            raise RuntimeError("Unexpected response from the ftrack MCP worker.")


def run(request, progress, cancel):
    if request.get("action") not in {"preview", "publish", "preview_dailies", "dailies"}:
        raise ValueError("Unknown ftrack action.")
    if cancel():
        raise RuntimeError("Cancelled before connecting to ftrack.")
    root = _installation()
    progress(0, 0, "Connecting to your ftrack MCP…")
    try:
        with subprocess.Popen(
            [str(root / ".venv/Scripts/python.exe"), "-I", "-B", "-u", str(Path(__file__).resolve())],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=_HIDDEN, cwd=str(root),
        ) as process:
            try:
                return _consume(process, request, progress, cancel)
            finally:
                process.stdin.close()
                if process.poll() is None:
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
    except OSError:
        raise RuntimeError("Cannot communicate with the ftrack MCP. Check its installation.") from None


def _watch_cancel(fd, stopped):
    try:
        os.read(fd, 1)
    finally:
        stopped.set()


def _worker(root):
    wire, sys.stdout = sys.stdout, sys.stderr

    def send(**event):
        wire.write(json.dumps(event, allow_nan=False) + "\n")
        wire.flush()

    def progress(current, total, label):
        send(type="progress", current=current, total=total, label=label)

    stopped = threading.Event()
    session = None
    try:
        request = json.loads(sys.stdin.buffer.readline())
        threading.Thread(target=_watch_cancel, args=(sys.stdin.fileno(), stopped), daemon=True).start()
        session = _connect(root)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from shotgather.ftrack_backend import execute

        result = execute(session, request, progress, stopped.is_set)
        result["details"] = [_safe_message(line) for line in result["details"]]
        send(type="result", result=result)
    except ImportError as exc:
        send(type="error", message=f"Missing ftrack MCP dependency ({exc.name}). Check the MCP install.")
    except (RuntimeError, ValueError) as exc:
        send(type="error", message=_safe_message(exc))
    except Exception as exc:
        send(type="error", message=f"ftrack MCP error ({type(exc).__name__}). Check connection and permissions.")
    finally:
        if session is not None:
            session.close()


if __name__ == "__main__":
    _worker(_installation())
