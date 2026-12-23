"""Failure and recovery checks for the Windows client. All traffic stays in memory."""
import io
import json
import threading
import time
import tkinter as tk
from urllib.error import HTTPError, URLError
from uuid import uuid4

import pytest

from portable_pipe_tools.defect_doctor import __version__
from portable_pipe_tools.defect_doctor.app import DoctorApp
from portable_pipe_tools.defect_doctor.portal import PortalAgent, PortalError
from portable_pipe_tools.defect_doctor.storage import Store


class Portal:
    def __init__(self):
        self.status = True
        self.chat_id = str(uuid4())
        self.rows = []
        self.posts = []
        self.outage = ""
        self.unreachable = False
        self.opened = 0

    def open(self, request, timeout):
        assert threading.current_thread() is not threading.main_thread()
        self.opened += 1
        assert request.get_header("User-agent") == f"DefectDoctor/{__version__}"
        if self.unreachable:
            raise URLError("offline")
        if self.status == "revoked":
            raise HTTPError(request.full_url, 401, "revoked", {},
                            io.BytesIO(b'{"code":"desktop_auth_required"}'))
        if self.status == "blocked":
            raise HTTPError(request.full_url, 403, "blocked", {}, io.BytesIO(b'{"type":"edge-denied"}'))
        if self.status == "proxy":
            raise HTTPError(request.full_url, 401, "proxy", {}, io.BytesIO(b"<html>Sign in</html>"))
        if request.full_url.endswith("status/"):
            return io.BytesIO(json.dumps({"connected": self.status}).encode())
        if request.full_url.endswith("messages/"):
            payload = json.loads(request.data)
            self.posts.append(payload)
            if self.outage == "reject":
                raise HTTPError(request.full_url, 503, "down", {}, io.BytesIO(b'{"code":"not_connected"}'))
            if self.outage == "lost":
                raise URLError("dropped before submission")
            self.rows.append({"role": "user", "request_id": payload["request_id"], "content": payload["message"]})
            self.rows.append({"role": "assistant", "content": "Reply to " + payload["message"]})
            if self.outage == "accepted":
                raise URLError("dropped after submission")
        return io.BytesIO(json.dumps({"chat": {"id": self.chat_id, "status": "idle", "messages": self.rows}}).encode())


def pump(app, until=None):
    stop = time.monotonic() + 5
    until = until or (lambda: not app.busy and not app.checking)
    while not until() and time.monotonic() < stop:
        app.root.update()
        time.sleep(.01)
    assert until()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    service = Portal()
    windows = []
    errors = []
    monkeypatch.setattr("tkinter.messagebox.showerror", lambda *a, **kw: errors.append(a))
    monkeypatch.setattr("portable_pipe_tools.defect_doctor.app.delete_connection", lambda *_: None)
    monkeypatch.setattr("portable_pipe_tools.defect_doctor.app.save_connection", lambda *_: None)

    def start(*, local=False):
        root = tk.Tk()
        root.withdraw()
        root.report_callback_exception = lambda _k, value, _tb: errors.append(value)
        agent = PortalAgent("https://team.defect.studio", "ddt_" + "Z" * 43, tmp_path)
        agent.opener = service
        app = DoctorApp(root, Store(tmp_path), agent=None if local else agent)
        windows.append(app)
        return app

    yield service, start
    for window in reversed(windows):
        if not window.closed:
            window.close()
    assert not errors


def send(app, content):
    app.composer.insert("1.0", content)
    app.submit()
    pump(app)


@pytest.mark.parametrize("state", [False, "revoked", "blocked", "proxy", None])
def test_startup_checks_and_disables_send_when_unavailable(desk, state):
    server, start = desk
    server.status = state
    app = start()
    assert app.checking and not app.agent.connected
    assert app.action_button.cget("text") != "Send"
    pump(app)
    assert not app.agent.connected
    assert app.action_button.cget("text") == "Save draft"
    assert str(app.status_label.cget("textvariable")) == str(app.status)
    send(app, "keep this draft")
    assert app.store.load(app.session.id).draft == "keep this draft"
    assert not server.posts
    if state == "revoked":
        assert app.connection_button.cget("text") == "Sign in again"
        assert app.recheck_timer is None
    else:
        assert app.recheck_timer is not None
        server.status = True
        app.retry_button.invoke()
        pump(app)
        assert app.action_button.cget("text") == "Send" and not server.posts


def test_blocked_request_keeps_key_and_draft(desk, monkeypatch):
    deleted = []
    monkeypatch.setattr("portable_pipe_tools.defect_doctor.app.delete_connection", deleted.append)
    server, start = desk
    app = start()
    pump(app)
    send(app, "first")
    server.status = "blocked"
    send(app, "second")
    assert not deleted and not app.sign_in_needed and not app.agent.connected
    assert app.session.draft == "second" and not app.session.pending_id
    assert len(server.posts) == 1
    server.status = True
    app.retry_button.invoke()
    pump(app)
    assert app.agent.connected and len(server.posts) == 1
    app.submit()
    pump(app)
    assert len(server.posts) == 2
    assert app.session.messages[-1].content == "Reply to second"


@pytest.mark.parametrize("with_history", [False, True])
def test_rejected_turn_stays_editable_and_same_chat_recovers(desk, with_history):
    server, start = desk
    app = start()
    pump(app)
    if with_history:
        send(app, "first")
    prior = len(app.session.messages)
    chat = app.session.id
    server.outage = "reject"
    send(app, "keep me")
    stored = app.store.load(chat)
    assert stored.draft == "keep me" and not stored.pending_id
    assert len(stored.messages) == prior
    assert app.composer.get("1.0", "end-1c") == "keep me"
    assert not app.agent.connected
    last_id = server.posts[-1]["request_id"]
    assert stored.retry_id == last_id
    app.close()
    server.outage = ""
    app = start()
    pump(app)
    assert app.session.id == chat and app.agent.connected
    assert len(server.posts) == 1 + with_history
    app.submit()
    pump(app)
    assert server.posts[-1]["request_id"] == last_id
    assert app.session.messages[-1].content == "Reply to keep me"
    assert len(app.session.messages) == prior + 2
    assert not app.session.draft and not app.session.pending_id


@pytest.mark.parametrize("outage", ["accepted", "lost"])
def test_lost_post_is_only_queried_on_restart_and_never_blindly_replayed(desk, outage):
    server, start = desk
    app = start()
    pump(app)
    server.outage = outage
    send(app, "retry safely")
    assert app.session.pending_id == server.posts[0]["request_id"]
    app.close()
    server.outage = ""
    app = start()
    pump(app)
    assert len(server.posts) == 1
    assert not app.session.pending_id
    if outage == "accepted":
        assert app.session.messages[-1].content == "Reply to retry safely"
        assert not app.session.draft
    else:
        assert not app.session.messages
        assert app.session.draft == "retry safely"
        app.submit()
        pump(app)
        assert server.posts[0] == server.posts[1] and len(server.rows) == 2


def test_offline_draft_is_not_carried_into_paired_chat(desk):
    server, start = desk
    app = start(local=True)
    app.composer.insert("1.0", "private note")
    original = app.session.id
    agent = PortalAgent("https://team.defect.studio", "ddt_" + "Y" * 43, app.store.directory)
    agent.opener = server
    app._check_connection(agent)
    pump(app)
    assert app.session.id != original and not app.session.draft
    assert app.store.load(original).draft == "private note"
    assert not server.posts
    app.select_session(next(s for s in app.sessions if s.id == original))
    assert app.action_button.cget("text") == "New session"
    app.submit()
    assert not server.posts


def test_revoked_during_send_retains_draft_and_disables_send(desk):
    service, start = desk
    app = start()
    pump(app)
    service.status = "revoked"
    send(app, "never lose this")
    assert app.sign_in_needed
    assert app.session.draft == "never lose this" and not app.session.messages
    assert app.connection_button.cget("text") == "Sign in again"
    assert not service.posts


def test_generic_http_503_cannot_be_assumed_rejected(tmp_path, monkeypatch):
    agent = PortalAgent("https://team.defect.studio", "ddt_" + "X" * 43, tmp_path)

    def refuse(request, timeout):
        raise HTTPError(request.full_url, 503, "gateway", {}, io.BytesIO(b"unavailable"))
    monkeypatch.setattr(agent.opener, "open", refuse)
    with pytest.raises(PortalError) as e:
        agent._request("POST", "chats/id/messages/", {})
    assert e.value.delivery == "unknown"
