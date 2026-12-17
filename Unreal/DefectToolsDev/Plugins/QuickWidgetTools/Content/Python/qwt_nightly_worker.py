"""Private child process for Rendering Tool. No Unreal imports, editor thread calls or CLI secrets."""
import contextlib
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import zipfile

HERE = Path(__file__).resolve().parent
SDK_HASH = "7ecbf44ab5005a32a5127b91708a9852164be0d466f91f146e4bdbc723439a3b"


@contextlib.contextmanager
def connection(config, show):
    """Use only the active project's verified, per-user QWT connection."""
    import qwt_ftrack_client as client
    import qwt_ftrack_store as store
    data = store.load(config, show)
    if not data:
        raise ValueError("Open Quick Widget Tools > Publish > Initialize and use Test & Save first.")
    identity = client.verify(data["username"], data["api_key"], show)
    if identity["project_id"] != data["project_id"]:
        raise ValueError("The saved ftrack project has changed. Initialize the connection again.")
    sdk = HERE / "qwt_nightly_sdk.zip"
    if not sdk.is_file() or hashlib.sha256(sdk.read_bytes()).hexdigest() != SDK_HASH:
        raise ValueError("The Nightly Python library is missing or damaged. Reinstall Quick Widget Tools.")
    # Never modify the editor's Python environment or import a machine-wide ftrack installation.
    with tempfile.TemporaryDirectory(prefix="qwt-nightly-sdk-") as folder:
        with zipfile.ZipFile(sdk) as bundle:
            bundle.extractall(folder)
        sys.path.insert(0, folder)
        try:
            import ftrack_api
            session = ftrack_api.Session(
                server_url=client.SITE, api_user=data["username"], api_key=data["api_key"],
                plugin_paths=[], auto_connect_event_hub=False, schema_cache_path=False, timeout=90,
            )
            try:
                if session.server_url.rstrip("/") != client.SITE or session.api_user != data["username"]:
                    raise ValueError("The account or studio changed. Please initialize Publish again.")
                yield session, identity["project_id"]
            finally:
                session.close()
        finally:
            sys.path.remove(folder)


def _clean(message):
    # SDK/storage errors can contain authenticated URLs. Only relay safe, bounded messages.
    message = str(message)
    if re.search(r"(?i)(api[-_ ]?key|password|bearer|token|signature|https?://\S+\?)", message):
        return "Ftrack could not complete this step. Check Publish > Initialize and your permissions."
    return message[:2400]


def _watch_cancel(stopped):
    try:
        os.read(sys.stdin.fileno(), 1)
    finally:
        stopped.set()


def main():
    # stdout is reserved for JSON. Suppress third-party diagnostics and credentials in inherited settings.
    wire, sys.stdout = sys.stdout, sys.stderr
    logging.disable(logging.CRITICAL)
    for key in list(os.environ):
        if key.startswith("FTRACK_") or key.upper() in {
            "SSLKEYLOGFILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "HTTP_PROXY",
            "HTTPS_PROXY", "ALL_PROXY", "NETRC",
        }:
            os.environ.pop(key, None)
    os.environ["NO_PROXY"] = "*"
    sys.path.insert(0, str(HERE))
    import qwt_ftrack_client as client
    import qwt_ftrack_store as store
    import qwt_nightly_backend as backend

    def send(kind, **kwargs):
        wire.write(json.dumps(dict(kind=kind, **kwargs), allow_nan=False, ensure_ascii=True) + "\n")
        wire.flush()

    def progress(current, total, label):
        send("progress", current=current, total=total, label=_clean(label))

    try:
        request = json.loads(sys.stdin.buffer.readline())
        if request.get("action") not in ("preview", "publish", "preview_dailies", "dailies"):
            raise ValueError("Unknown Nightly operation.")
        if request["action"] in ("publish", "dailies") and not request.get("token"):
            raise ValueError("Confirm the preview before saving changes.")
        stopped = threading.Event()
        threading.Thread(target=_watch_cancel, args=(stopped,), daemon=True).start()
        progress(0, 0, "Checking the saved ftrack account")
        with connection(request.pop("config"), request["show"]) as (session, project_id):
            request["project_id"] = project_id
            if request["action"] in ("preview_dailies", "dailies"):
                import qwt_nightly_dailies
                operation = qwt_nightly_dailies.execute
            else:
                operation = backend.execute
            result = operation(session, request, progress, stopped.is_set)
            result["summary"] = _clean(result["summary"])
            result["details"] = [_clean(line) for line in result.get("details", [])]
        send("result", result=result)
    except (store.StorageError, client.VerificationError, ValueError, RuntimeError, FileNotFoundError) as exc:
        send("error", message=_clean(exc))
    except Exception as exc:
        send("error", message="Nightly could not complete the ftrack operation ({}). Check access and preview again.".format(type(exc).__name__))


if __name__ == "__main__":
    main()


