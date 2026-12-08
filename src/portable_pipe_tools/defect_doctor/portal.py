"""HTTPS client for the portal's user-scoped Doctor chat API."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from threading import Event
from uuid import UUID
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .storage import Message, Store


DEFAULT_PORTAL_URL = "https://team.defect.studio"
TOKEN_PATTERN = re.compile(r"ddt_[A-Za-z0-9_-]{43}\Z")
MAX_RESPONSE_BYTES = 1024 * 1024


class PortalError(ConnectionError):
    pass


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
    connected = True

    def __init__(self, portal_url: str, token: str, data_dir: Path):
        self.portal_url = validate_portal_url(portal_url)
        if not TOKEN_PATTERN.fullmatch(token):
            raise ValueError("The desktop key is not valid.")
        self.token = token
        self.map_path = Path(data_dir) / f"portal-chats-{hashlib.sha256(token.encode()).hexdigest()[:16]}.json"
        self.opener = build_opener(_NoRedirect)

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            self.portal_url + "/doctor/api/" + path,
            data=body, method=method,
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json",
                     **({"Content-Type": "application/json"} if body is not None else {})},
        )
        try:
            with self.opener.open(request, timeout=12) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            if exc.code == 401:
                raise PortalError("Desktop sign-in expired. Create a new key in the portal.") from None
            try:
                error = json.loads(exc.read(4096)).get("error")
            except (ValueError, AttributeError, UnicodeError):
                error = None
            raise PortalError(error if isinstance(error, str) and error else f"Doctor portal returned HTTP {exc.code}.") from None
        except (URLError, TimeoutError, OSError) as exc:
            if method == "POST" and path.endswith("/messages/"):
                raise PortalError("The connection dropped while sending. Check this chat in the portal before trying again.") from exc
            raise PortalError("Could not reach the Doctor portal. Check your connection.") from exc
        if len(raw) > MAX_RESPONSE_BYTES:
            raise PortalError("The Doctor portal returned too much data.")
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError):
            raise PortalError("The Doctor portal returned an invalid response.") from None
        if not isinstance(result, dict):
            raise PortalError("The Doctor portal returned an invalid response.")
        return result

    def status(self) -> dict:
        return self._request("GET", "status/")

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

    def reply(self, messages: tuple[Message, ...], cancel: Event):
        if cancel.is_set() or not messages or messages[-1].role != "user":
            return
        first_id = messages[0].id
        mapping = self._chat_map()
        chat_id = mapping.get(first_id)
        if not chat_id:
            if len(messages) != 1:
                raise PortalError("This is an older local conversation. Start a new session to chat with Doctor online.")
            chat = self._request("POST", "chats/", {}).get("chat")
            try:
                chat_id = str(UUID(chat["id"]))
            except (TypeError, ValueError, KeyError):
                raise PortalError("The Doctor portal returned an invalid chat ID.") from None
            mapping[first_id] = chat_id
            try:
                Store._write(self.map_path, mapping)
            except OSError as exc:
                raise PortalError("Could not save the portal chat link. Your message was not sent.") from exc
        if cancel.is_set():
            return
        try:
            chat_id = str(UUID(chat_id))
        except (TypeError, ValueError):
            raise PortalError("The local portal chat link is invalid.") from None
        if len(messages) > 1:
            remote_chat = self._request("GET", f"chats/{chat_id}/").get("chat")
            remote_messages = remote_chat.get("messages") if isinstance(remote_chat, dict) else None
            if not isinstance(remote_messages, list):
                raise PortalError("The Doctor portal returned an invalid conversation.")
            remote_user_turns = sum(isinstance(row, dict) and row.get("role") == "user" for row in remote_messages)
            local_previous_turns = sum(message.role == "user" for message in messages[:-1])
            if remote_user_turns != local_previous_turns:
                raise PortalError("This local chat differs from the portal. Check the website before sending another message.")
        latest = messages[-1]
        result = self._request("POST", f"chats/{chat_id}/messages/", {
            "message": latest.content, "request_id": latest.id,
        })
        while not cancel.is_set():
            chat = result.get("chat")
            if not isinstance(chat, dict):
                raise PortalError("The Doctor portal returned an invalid chat.")
            status = chat.get("status")
            if status == "idle":
                rows = chat.get("messages", [])
                if not isinstance(rows, list):
                    raise PortalError("The Doctor portal returned an invalid conversation.")
                last_user = max((i for i, row in enumerate(rows) if isinstance(row, dict) and row.get("role") == "user"), default=-1)
                replies = [row.get("content") for row in rows[last_user + 1:] if isinstance(row, dict) and row.get("role") == "assistant"]
                if replies and isinstance(replies[-1], str):
                    yield replies[-1]
                    return
                raise PortalError("Doctor finished without a reply. Check this chat in the portal.")
            if status == "failed":
                raise PortalError("Doctor could not complete the reply. Check this chat in the portal.")
            if status in {"unknown", "waiting_for_approval"}:
                raise PortalError("Doctor needs attention in the portal. Open this chat there before trying again.")
            if status != "running":
                raise PortalError("The Doctor portal returned an unknown chat status.")
            if cancel.wait(1):
                return
            result = self._request("GET", f"chats/{chat_id}/")
