import io
import json
import sys
from threading import Event
from uuid import uuid4

import pytest

from portable_pipe_tools.defect_doctor.credentials import load_connection, save_connection
from portable_pipe_tools.defect_doctor.portal import PortalAgent, PortalError, validate_portal_url
from portable_pipe_tools.defect_doctor.storage import Message


TOKEN = "ddt_" + "A" * 43
CHAT_ID = "3b8b72f0-1c95-44f3-881e-bbc9624a6960"


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class FakeOpener:
    def __init__(self):
        self.requests = []
        self.rows = []

    def open(self, request, timeout):
        self.requests.append(request)
        assert timeout <= 12
        assert request.get_header("Authorization") == f"Bearer {TOKEN}"
        path = request.full_url.removeprefix("https://team.defect.studio/doctor/api/")
        if path == "status/":
            body = {"configured": True, "connected": True}
        elif path == "chats/":
            body = {"chat": {"id": CHAT_ID}}
        elif path == f"chats/{CHAT_ID}/messages/":
            turn = json.loads(request.data)
            self.rows.extend([{"role": "user", "content": turn["message"], "request_id": turn["request_id"]},
                              {"role": "assistant", "content": "Try checking the log."}])
            body = {"chat": {"status": "running", "messages": []}}
        elif path == f"chats/{CHAT_ID}/":
            body = {"chat": {"status": "idle", "messages": self.rows}}
        else:
            raise AssertionError(path)
        return Response(json.dumps(body).encode())


def test_portal_reply_creates_one_remote_chat_and_reuses_it(tmp_path):
    agent = PortalAgent("https://team.defect.studio", TOKEN, tmp_path)
    fake = FakeOpener()
    agent.opener = fake
    first = Message("user", "Help", id=str(uuid4()))
    assert list(agent.reply((first,), Event())) == ["Try checking the log."]
    sent = next(request for request in fake.requests if request.full_url.endswith("/messages/"))
    assert json.loads(sent.data) == {"message": "Help", "request_id": first.id}
    assert agent.has_chat(first.id)

    reopened = PortalAgent("https://team.defect.studio", TOKEN, tmp_path)
    reopened.opener = fake
    fake.requests.clear()
    second = Message("user", "Another question", id=str(uuid4()))
    assert list(reopened.reply((first, Message("assistant", "Try checking the log."), second), Event()))
    assert not any(request.full_url.endswith("/api/chats/") for request in fake.requests)


def test_old_local_history_is_not_uploaded(tmp_path):
    agent = PortalAgent("https://team.defect.studio", TOKEN, tmp_path)
    agent.opener = FakeOpener()
    with pytest.raises(PortalError, match="older local conversation"):
        list(agent.reply((Message("user", "Old private note"), Message("user", "New message")), Event()))
    assert not agent.opener.requests


def test_missing_prior_portal_turn_blocks_followup(tmp_path):
    agent = PortalAgent("https://team.defect.studio", TOKEN, tmp_path)
    first = Message("user", "First", id=str(uuid4()))
    (tmp_path / agent.map_path.name).write_text(json.dumps({first.id: CHAT_ID}), encoding="utf-8")

    class EmptyRemoteChat(FakeOpener):
        def open(self, request, timeout):
            if request.full_url.endswith(f"/chats/{CHAT_ID}/"):
                self.requests.append(request)
                return Response(b'{"chat":{"messages":[]}}')
            return super().open(request, timeout)

    agent.opener = EmptyRemoteChat()
    with pytest.raises(PortalError, match="differs from the portal"):
        list(agent.reply((first, Message("user", "Follow-up")), Event()))
    assert not any(request.full_url.endswith("/messages/") for request in agent.opener.requests)


def test_cancel_before_send_does_not_submit_message(tmp_path):
    agent = PortalAgent("https://team.defect.studio", TOKEN, tmp_path)
    agent.opener = FakeOpener()
    cancel = Event()
    cancel.set()
    assert list(agent.reply((Message("user", "Help"),), cancel)) == []
    assert not any(request.full_url.endswith("/messages/") for request in agent.opener.requests)


@pytest.mark.parametrize("url", ["http://example.com", "https://user:pass@example.com", "https://example.com/doctor/", "https://example.com?q=1"])
def test_portal_url_rejects_unsafe_forms(url):
    with pytest.raises(ValueError):
        validate_portal_url(url)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows DPAPI")
def test_desktop_key_is_encrypted_for_current_windows_user(tmp_path):
    save_connection(tmp_path, "https://team.defect.studio", TOKEN)
    assert TOKEN.encode() not in (tmp_path / "portal-connection.bin").read_bytes()
    assert load_connection(tmp_path) == ("https://team.defect.studio", TOKEN)


@pytest.mark.parametrize("enabled", [True, False])
def test_doctor_chat_describes_only_available_file_review(tmp_path, enabled):
    class Capability(FakeOpener):
        def open(self, request, timeout):
            if request.full_url.endswith("/status/"):
                assert request.get_header("X-doctor-file-review") == "1"
                assert not request.get_header("X-doctor-anchorpoint-logs")
                return Response(json.dumps({"connected": True, "file_help": enabled}).encode())
            return super().open(request, timeout)

    agent = PortalAgent("https://team.defect.studio", TOKEN, tmp_path)
    agent.opener = Capability()
    agent.status()
    first = Message("user", "Anchorpoint cannot sync", id=str(uuid4()))
    list(agent.reply((first,), Event()))
    request = next(item for item in agent.opener.requests if item.full_url.endswith("/messages/"))
    assert (request.get_header("X-doctor-file-review") == "1") is enabled
    assert (request.get_header("X-doctor-anchorpoint-logs") == "1") is enabled
    assert set(json.loads(request.data)) == {"message", "request_id"}
