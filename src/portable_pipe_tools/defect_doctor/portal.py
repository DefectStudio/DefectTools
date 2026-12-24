"""HTTPS client for the portal's user-scoped Doctor chat API."""

from __future__ import annotations

import hashlib
import json
import re
from http.client import HTTPException
from pathlib import Path
from threading import Event
from uuid import UUID
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__
from .storage import Message, Store


DEFAULT_PORTAL_URL = "https://team.defect.studio"
TOKEN_PATTERN = re.compile(r"ddt_[A-Za-z0-9_-]{43}\Z")
MAX_RESPONSE_BYTES = 1024 * 1024


class PortalError(ConnectionError):
    """Whether a turn reached the portal is independent of service availability."""

    def __init__(self, message: str, *, kind="request", delivery="unsent"):
        super().__init__(message)
        self.kind = kind
        self.delivery = delivery


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def validate_portal_url(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Use an HTTPS portal address.")
    parsed = urlsplit(value.strip())
    try:
        parsed.port
    except ValueError:
        raise ValueError("Use a valid portal port.") from None
    loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if (parsed.scheme != "https" and not (parsed.scheme == "http" and loopback)) or not parsed.hostname:
        raise ValueError("Use an HTTPS portal address.")
    if parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("Enter the portal address without a path, account, or query.")
    return value.strip().rstrip("/")


class PortalAgent:
    name = "Doctor"
    connected = False

    def __init__(self, portal_url: str, token: str, data_dir: Path):
        self.portal_url = validate_portal_url(portal_url)
        if not TOKEN_PATTERN.fullmatch(token):
            raise ValueError("The desktop key is not valid.")
        self.token = token
        self.profile = hashlib.sha256(token.encode()).hexdigest()[:16]
        self.map_path = Path(data_dir) / f"portal-chats-{self.profile}.json"
        self.opener = build_opener(_NoRedirect)
        self.file_review_available = False

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        sending = method == "POST" and path.endswith("/messages/")
        reviewing = method == "POST" and path.startswith("chats/") and path.endswith("/file-help/")
        unresolved = "unknown" if sending or reviewing else "unsent"
        file_capability = self.portal_url == DEFAULT_PORTAL_URL and (
            path == "status/" or (sending and self.file_review_available)
        )
        request = Request(
            self.portal_url + "/doctor/api/" + path,
            data=body, method=method,
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json",
                     "User-Agent": f"DefectDoctor/{__version__}",
                     **({"X-Doctor-File-Review": "1"} if file_capability else {}),
                     **({"X-Doctor-Anchorpoint-Logs": "1", "X-Doctor-Chat-Review": "1"}
                        if sending and file_capability else {}),
                     **({"Content-Type": "application/json"} if body is not None else {})},
        )
        try:
            timeout = 28 if reviewing or path in ("window-help/", "file-help/") else 12
            with self.opener.open(request, timeout=timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            with exc:
                try:
                    details = json.loads(exc.read(4096))
                except (ValueError, OSError, HTTPException):
                    details = {}
                if not isinstance(details, dict):
                    details = {}
                if exc.code in (401, 403):
                    # The edge proxy can reject a request before the portal sees the key.
                    # Only the portal's desktop auth response invalidates saved credentials.
                    if details.get("code") == "desktop_auth_required":
                        raise PortalError("Sign in again with a new desktop key.", kind="auth") from None
                    raise PortalError(f"Portal access was blocked (HTTP {exc.code}). Check your network and retry.",
                                      kind="offline", delivery="unsent") from None
                error = details.get("error")
                kind = "offline" if exc.code >= 500 else "request"
                rejected = exc.code in (400, 404, 405, 413, 422, 429) or details.get("code") in (
                    "not_connected", "request_pending", "invalid_message", "invalid_request", "quota_exceeded",
                )
                raise PortalError(error[:300] if isinstance(error, str) and error else
                                  f"Doctor portal returned HTTP {exc.code}.", kind=kind,
                                  delivery="unsent" if rejected else unresolved) from None
        except (URLError, TimeoutError, OSError, HTTPException) as exc:
            raise PortalError("Could not reach the Doctor portal.", kind="offline", delivery=unresolved) from exc
        if len(raw) > MAX_RESPONSE_BYTES:
            raise PortalError("This chat is too large to load. Open it in the portal.", delivery=unresolved)
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError):
            raise PortalError("The Doctor portal returned an invalid response.", delivery=unresolved) from None
        if not isinstance(result, dict):
            raise PortalError("The Doctor portal returned an invalid response.", delivery=unresolved)
        return result

    def status(self) -> dict:
        self.file_review_available = False
        value = self._request("GET", "status/")
        if type(value.get("connected")) is not bool:
            raise PortalError("The portal did not confirm Doctor’s status.", kind="offline")
        self.file_review_available = value["connected"] and value.get("file_help") is True
        return value

    def window_help(self, payload: dict) -> dict:
        if not self.connected or self.portal_url != DEFAULT_PORTAL_URL:
            raise PortalError("Connect to Doctor through the team portal first.")
        return self._request("POST", "window-help/", payload)

    def file_help(self, payload: dict) -> dict:
        if not self.connected or self.portal_url != DEFAULT_PORTAL_URL:
            raise PortalError("Connect to Doctor through the team portal first.")
        return self._request("POST", "file-help/", payload)

    def review_in_chat(self, messages: tuple[Message, ...], cancel: Event, payload: dict) -> dict:
        """Send evidence exactly once. Recovery only fetches the ordinary chat."""
        if not (self.connected and self.file_review_available and self.portal_url == DEFAULT_PORTAL_URL):
            raise PortalError("Connect to Doctor through the team portal first.")
        latest = messages[-1]
        if latest.role != "user" or payload["request_id"] != UUID(latest.id).hex:
            raise PortalError("Review does not match this message.")
        if cancel.is_set():
            raise PortalError("Review cancelled before sending.")
        chat_id = self._lookup(messages[0].id)
        if not chat_id:
            if len(messages) != 1:
                raise PortalError("Start a new conversation before reviewing a file.")
            chat_id = self._create(latest.id)
        prior = next((message.id for message in reversed(messages[:-1]) if message.role == "user"), "")
        if cancel.is_set():
            raise PortalError("Review cancelled before sending.")
        return self._request("POST", f"chats/{chat_id}/file-help/",
                             dict(payload, message=latest.content, after_id=prior))

    def _chat_map(self) -> dict[str, str]:
        try:
            value = json.loads(self.map_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            raise PortalError("The local portal chat map could not be read.") from None
        if not isinstance(value, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
            raise PortalError("The local portal chat map is invalid.")
        return value

    def has_chat(self, first_message_id: str) -> bool:
        return first_message_id in self._chat_map()

    def _lookup(self, first_id: str) -> str | None:
        chat_id = self._chat_map().get(first_id)
        if chat_id is None:
            return None
        try:
            return str(UUID(chat_id))
        except (TypeError, ValueError):
            raise PortalError("The local portal chat link is invalid.") from None

    def _create(self, first_id: str) -> str:
        mapping = self._chat_map()
        chat = self._request("POST", "chats/", {}).get("chat")
        try:
            chat_id = str(UUID(chat["id"]))
        except (TypeError, ValueError, KeyError, AttributeError):
            raise PortalError("The Doctor portal returned an invalid chat ID.") from None
        mapping[first_id] = chat_id
        try:
            Store._write(self.map_path, mapping)
        except OSError as exc:
            raise PortalError("Could not save the portal chat link. Your message was not sent.") from exc
        return chat_id

    @staticmethod
    def _rows(chat):
        rows = chat.get("messages") if isinstance(chat, dict) else None
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise PortalError("The Doctor portal returned an invalid conversation.")
        return rows

    @staticmethod
    def _position(rows, request_id):
        return next((i for i, row in enumerate(rows)
                     if row.get("role") == "user" and row.get("request_id") == request_id), None)

    def _follow(self, chat_id, chat, latest, cancel):
        # Never re-submit from this loop, including after a timeout or a restart.
        while not cancel.is_set():
            if not isinstance(chat, dict):
                raise PortalError("Check this conversation in the portal.", delivery="unknown")
            status = chat.get("status")
            rows = self._rows(chat)
            index = self._position(rows, latest.id)
            if index is not None:
                if rows[index].get("content") != latest.content:
                    raise PortalError("This message differs from the portal. Open the original chat.", delivery="unknown")
                for row in rows[index + 1:]:
                    if row.get("role") == "user":
                        raise PortalError("A newer turn is in the portal. Check the chat there.", delivery="accepted")
                    if row.get("role") == "assistant" and isinstance(row.get("content"), str):
                        return row["content"]
            if status == "failed":
                raise PortalError("Doctor could not complete the reply. Check this chat in the portal.",
                                  delivery="accepted")
            if status in {"unknown", "waiting_for_approval"}:
                raise PortalError("Doctor needs attention. Open this chat in the portal.", delivery="unknown")
            if status != "running":
                raise PortalError("Could not match a reply to this message. Check the portal.", delivery="unknown")
            if cancel.wait(1):
                break
            chat = self._request("GET", f"chats/{chat_id}/").get("chat")
        return None

    def reply(self, messages: tuple[Message, ...], cancel: Event, *, check_only=False):
        if not messages or messages[-1].role != "user":
            return
        latest, first_id = messages[-1], messages[0].id
        if cancel.is_set():
            return
        try:
            chat_id = self._lookup(first_id)
        except PortalError as exc:
            if check_only:
                exc.delivery = "unknown"
            raise
        if not chat_id:
            if len(messages) != 1:
                raise PortalError("This is an older local conversation. Start a new session to chat with Doctor online.")
            if check_only:
                raise PortalError("The message was not submitted. Review your draft and send when ready.")
            chat_id = self._create(first_id)
        else:
            try:
                chat = self._request("GET", f"chats/{chat_id}/").get("chat")
                rows = self._rows(chat)
            except PortalError as exc:
                if check_only:
                    exc.delivery = "unknown"
                raise
            if self._position(rows, latest.id) is not None:
                try:
                    value = self._follow(chat_id, chat, latest, cancel)
                except PortalError as exc:
                    if exc.delivery == "unsent":
                        exc.delivery = "unknown"
                    raise
                if value is not None:
                    yield value
                return
            prior = [(m.id, m.content) for m in messages[:-1] if m.role == "user"]
            actual = [(row.get("request_id"), row.get("content")) for row in rows if row.get("role") == "user"]
            if actual != prior:
                raise PortalError("This local chat differs from the portal. Check the website before sending another message.",
                                  delivery="unknown" if check_only else "unsent")
            if check_only:
                raise PortalError("The portal has no record of this send. Review your draft before retrying.")
            if chat.get("pending") or chat.get("status") in {"running", "waiting_for_approval", "unknown"}:
                raise PortalError("Finish the current request in the portal before sending again.")
        if cancel.is_set():
            return
        result = self._request("POST", f"chats/{chat_id}/messages/", {
            "message": latest.content, "request_id": latest.id,
        })
        try:
            value = self._follow(chat_id, result.get("chat"), latest, cancel)
        except PortalError as exc:
            if exc.delivery == "unsent":
                exc.delivery = "unknown"
            raise
        if value is not None:
            yield value
