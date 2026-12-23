"""End-to-end checks of consent and cancellation in the real Tk dialog."""

import sys
import threading
import time
import tkinter as tk

import pytest

from portable_pipe_tools.defect_doctor import file_access
from portable_pipe_tools.defect_doctor.app import DoctorApp
from portable_pipe_tools.defect_doctor.portal import DEFAULT_PORTAL_URL, PortalAgent
from portable_pipe_tools.defect_doctor.storage import Store


pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows Tk integration")


def pump(root, condition, timeout=4):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        root.update()
        time.sleep(.01)
    root.update()
    assert condition()


@pytest.fixture
def client(tmp_path, monkeypatch):
    root = tk.Tk()
    root.attributes("-alpha", 0)
    root.geometry("940x660+0+0")
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(value)
    app = DoctorApp(root, Store(tmp_path / "profile"))
    sent = []
    agent = PortalAgent(DEFAULT_PORTAL_URL, "ddt_" + "q"*43, tmp_path)

    def ask(data):
        sent.append(data)
        return {"request_id": data["request_id"], "advice": "Check the project connection."}

    monkeypatch.setattr(agent, "file_help", ask)
    app.agent = agent
    app.session.portal_profile = agent.profile
    app._connected(agent, {"connected": True, "window_help": True})
    root.update()
    try:
        yield app, sent
    finally:
        if not app.closed:
            app.close()
        assert not errors


def start(app):
    app._connected(app.agent, {"connected": True, "window_help": True, "file_help": True})
    app.root.update()
    assert app.file_button.cget("state") == "normal"
    app.file_button.invoke()
    dlg = app.file_dialog
    dlg.dialog.attributes("-alpha", 0)
    app.root.update()
    assert app.access_button.cget("state") == "disabled"
    return dlg


def test_open_does_not_touch_local_files_or_send_messages(client, monkeypatch):
    app, sent = client
    assert app.file_button.cget("state") == "disabled"
    reads = []
    monkeypatch.setattr(file_access, "list_folder", lambda p: reads.append(p))
    monkeypatch.setattr(file_access, "preview_files", lambda p: reads.extend(p))
    app.session.add("user", "I can't sync with Anchorpoint.")
    app.session.add("assistant", r"Where is Anchorpoint installed? Try C:\Invented")
    dlg = start(app)
    assert "Anchorpoint" in dlg.heading.cget("text")
    assert dlg.dialog.grab_current() == dlg.dialog
    assert not reads and not sent
    dlg.stop_button.invoke()
    app.root.update()
    assert not app.file_dialog and not reads and not sent
    assert app.access_button.cget("state") == "normal"


def test_user_navigates_to_logs_and_approves_edited_excerpt(client, tmp_path, monkeypatch):
    app, sent = client
    app.session.add("user", "Why did Anchorpoint stop?")
    install = tmp_path / "Anchorpoint"
    logs = install / "Logs"
    logs.mkdir(parents=True)
    (install / "config.ini").write_text("untouched")
    (logs / "recent.log").write_text("warning\npassword=hide-me\nsync failed")
    reads = []
    preview = file_access.preview_files

    def track(paths):
        reads.extend(paths)
        return preview(paths)

    monkeypatch.setattr(file_access, "preview_files", track)
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **kwargs: str(install))
    dlg = start(app)
    dlg.folder_button.invoke()
    pump(app.root, lambda: len(dlg.folders) == 1)
    assert not reads and not sent
    dlg.tree.selection_set("0")
    app.root.update()
    dlg.open_button.invoke()
    pump(app.root, lambda: len(dlg.folders) == 2)
    assert not reads and not sent
    dlg.tree.selection_set("0")
    app.root.update()
    dlg.open_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert not sent and reads == [logs / "recent.log"]
    assert "hide-me" not in dlg.text.get("1.0", "end")
    assert "sync failed" in dlg.text.get("1.0", "end")
    assert "Why did" not in dlg.goal.get()
    dlg.use_last.invoke()
    assert dlg.goal.get() == "Why did Anchorpoint stop?"
    dlg.text.delete("1.0", "end")
    dlg.text.insert("1.0", "sync failed")
    pump(app.root, lambda: dlg.unlock is None)
    dlg.send_button.invoke()
    pump(app.root, lambda: dlg.state.cget("text") == "Review complete")
    assert len(sent) == 1 and sent[0]["text"] == "sync failed"
    assert sent[0]["goal"] == "Why did Anchorpoint stop?"
    assert "project connection" in dlg.text.get("1.0", "end")
    assert dlg.text.cget("state") == "disabled"
    assert len(app.session.messages) == 1
    dlg.stop()
    app.root.update()
    assert all(b"sync failed" not in path.read_bytes() for path in (tmp_path / "profile").rglob("*.json"))


def test_anchorpoint_shortcuts_and_names_are_separate_from_content(client, tmp_path, monkeypatch):
    app, sent = client
    data = tmp_path / "Anchorpoint Software" / "Anchorpoint"
    data.mkdir(parents=True)
    (data / "client.log").write_text("private log")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    calls = []
    monkeypatch.setattr(file_access, "preview_files", lambda paths: calls.append(paths))
    dlg = start(app)
    assert not dlg.folders
    dlg.locations[1].invoke()
    pump(app.root, lambda: bool(dlg.folders))
    assert dlg.folders[0].path == data
    dlg.names_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert dlg.text.get("1.0", "end-1c") == "client.log"
    dlg.send_button.invoke()
    assert not sent and dlg.unlock is not None
    dlg.back.invoke()
    app.root.update()
    assert len(dlg.folders) == 1 and not calls and not sent
    dlg.names_button.invoke()
    pump(app.root, lambda: dlg.review is not None and dlg.unlock is None)
    dlg.send_button.invoke()
    pump(app.root, lambda: dlg.state.cget("text") == "Review complete")
    assert sent[0]["text"] == "client.log" and sent[0]["kind"] == "listing"
    assert not calls and "Anchorpoint" in sent[0]["goal"]


def test_stop_during_read_and_cancelled_picker(client, tmp_path, monkeypatch):
    app, sent = client
    log = tmp_path / "client.log"
    log.write_text("example")
    hold, started = threading.Event(), threading.Event()
    preview = file_access.preview_files

    def blocked(paths):
        started.set()
        hold.wait(3)
        return preview(paths)

    monkeypatch.setattr(file_access, "preview_files", blocked)
    dlg = start(app)
    monkeypatch.setattr("tkinter.filedialog.askopenfilenames", lambda **kwargs: ())
    dlg.files_button.invoke()
    assert not started.is_set() and not sent
    monkeypatch.setattr("tkinter.filedialog.askopenfilenames", lambda **kwargs: (str(log),))
    dlg.files_button.invoke()
    try:
        pump(app.root, started.is_set)
        dlg.stop()
    finally:
        hold.set()
    app.root.update()
    assert not sent and not app.file_dialog


def test_no_automatic_resend_or_late_answer_after_stop(client, tmp_path, monkeypatch):
    app, sent = client
    log = tmp_path / "recent.log"
    log.write_text("visible text")
    hold = threading.Event()

    def pending(data):
        sent.append(data)
        hold.wait(3)
        return {"request_id": data["request_id"], "advice": "late reply"}

    monkeypatch.setattr(app.agent, "file_help", pending)
    monkeypatch.setattr("tkinter.filedialog.askopenfilenames", lambda **kwargs: (str(log),))
    dlg = start(app)
    dlg.files_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    pump(app.root, lambda: dlg.unlock is None)
    dlg.text.insert("end", "\npassword=private")
    dlg.send_button.invoke()
    assert not sent and "sensitive" in dlg.warning.cget("text")
    assert "OpenAI" in dlg.notice.cget("text")
    dlg.text.delete("2.0", "end")
    dlg.send_button.invoke()
    try:
        pump(app.root, lambda: len(sent) == 1)
        dlg.send_button.invoke()
        assert dlg.text.cget("state") == "disabled"
        dlg.stop()
    finally:
        hold.set()
    app.root.update()
    assert len(sent) == 1 and not app.session.messages and not app.file_dialog


@pytest.mark.parametrize("scale, width, height", [(1.0, 660, 530), (1.5, 800, 580), (2, 720, 555)])
def test_read_and_send_controls_fit_small_displays(client, tmp_path, monkeypatch, scale, width, height):
    app, sent = client
    app.root.tk.call("tk", "scaling", scale * 96 / 72)
    log = tmp_path / "new.log"
    log.write_text("no error")
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **kw: str(tmp_path))
    dlg = start(app)
    dlg.dialog.geometry(f"{width}x{height}+0+0")
    app.root.update()

    def fits(*widgets):
        app.root.update()
        for item in widgets:
            assert item.winfo_viewable(), item
            assert item.winfo_width() >= item.winfo_reqwidth() - 2, item
            assert item.winfo_height() >= item.winfo_reqheight() - 2, item
            assert item.winfo_rooty() + item.winfo_height() <= dlg.dialog.winfo_rooty() + height, item
            assert item.winfo_rootx() + item.winfo_width() <= dlg.dialog.winfo_rootx() + width, item

    fits(dlg.folder_button, dlg.files_button, *dlg.locations, dlg.stop_button)
    dlg.folder_button.invoke()
    pump(app.root, lambda: bool(dlg.folders))
    fits(dlg.open_button, dlg.names_button, dlg.up_button)
    assert dlg.tree.winfo_height() >= 100
    dlg.tree.selection_set("0")
    app.root.update()
    dlg.open_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    fits(dlg.back, dlg.send_button, dlg.stop_button, dlg.use_last)
    assert dlg.text.winfo_height() >= 95
    assert dlg.notice.winfo_height() >= dlg.notice.winfo_reqheight() - 2


def test_local_source_labels_never_enter_the_payload(client, tmp_path, monkeypatch):
    app, sent = client
    paths = [tmp_path / f"private-project-{i}.log" for i in range(3)]
    for i, item in enumerate(paths):
        item.write_text(f"warning {i}")
    monkeypatch.setattr("tkinter.filedialog.askopenfilenames", lambda **kw: tuple(map(str, paths)))
    app.session.add("user", "-----BEGIN PRIVATE KEY-----")
    dlg = start(app)
    dlg.files_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert all(path.name in dlg.sources.cget("text") for path in paths)
    before = dlg.goal.get()
    dlg.use_last.invoke()
    assert "private key" in dlg.warning.cget("text") and dlg.goal.get() == before
    pump(app.root, lambda: dlg.unlock is None)
    dlg.send_button.invoke()
    pump(app.root, lambda: dlg.state.cget("text") == "Review complete")
    assert len(sent) == 1
    assert all(path.name not in str(sent) for path in paths)
    assert all(f"warning {i}" in sent[0]["text"] for i in range(3))


def test_latest_log_shortcut_is_opt_in_and_selected_names_are_scoped(client, tmp_path, monkeypatch):
    import os

    app, sent = client
    home = tmp_path / "logs"
    home.mkdir()
    newest, older = home / "sample.log", home / "archived.log.1"
    newest.write_text("recent failure")
    older.write_text("older messages")
    os.utime(older, (1_600_000_000, 1_600_000_000))
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **kw: str(home))
    dlg = start(app)
    dlg.folder_button.invoke()
    pump(app.root, lambda: bool(dlg.folders))
    assert not sent and not dlg.review
    assert "sample.log" in dlg.latest_label.cget("text")
    dlg.latest_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert not sent and dlg.text.get("1.0", "end-1c") == "recent failure"
    dlg.back.invoke()
    app.root.update()
    dlg.tree.selection_set("1")
    app.root.update()
    dlg.names_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert not sent and dlg.text.get("1.0", "end-1c") == "archived.log.1"


def test_keyboard_selection_and_double_click_never_open_new_data(client, tmp_path, monkeypatch):
    app, sent = client
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "recent.log").write_text("test")
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **kw: str(logs))
    dlg = start(app)
    dlg.folder_button.invoke()
    pump(app.root, lambda: bool(dlg.folders))
    dlg.tree.selection_set("0")
    app.root.update()
    dlg.open_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert not sent
    dlg.send_button.invoke()
    assert not sent and dlg.send_button.cget("state") == "disabled"
    dlg.stop()
    app.root.update()
    assert not sent


def test_retry_keeps_the_portal_disclosure_on_screen(client, tmp_path, monkeypatch):
    app, sent = client
    log = tmp_path / "new.log"
    log.write_text("sample")
    monkeypatch.setattr("tkinter.filedialog.askopenfilenames", lambda **kw: (str(log),))
    dlg = start(app)
    dlg.files_button.invoke()
    pump(app.root, lambda: dlg.review is not None and dlg.unlock is None)
    dlg.text.delete("1.0", "end")
    dlg.send_button.invoke()
    assert not sent and "OpenAI" in dlg.notice.cget("text")
    assert "12,000" in dlg.warning.cget("text")
    dlg.stop_button.invoke()
    assert not app.file_dialog


def test_unavailable_folder_falls_back_to_picker(client, tmp_path, monkeypatch):
    app, sent = client
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "unavailable"))
    dlg = start(app)
    dlg.locations[0].invoke()
    pump(app.root, lambda: dlg.cancel is None)
    assert not sent and not dlg.folders
    assert "unavailable" in dlg.notice.cget("text")
    assert dlg.files_button.winfo_viewable()


@pytest.fixture
def anchor_client(client, tmp_path, monkeypatch):
    app, sent = client
    monkeypatch.setenv("APPDATA", str(tmp_path))
    path = tmp_path / "Anchorpoint Software" / "Anchorpoint" / "logs" / "ap.log"
    path.parent.mkdir(parents=True)
    path.write_text("Authorization: Bearer artificial\nSync failed synthetic marker\n")
    reads, chat = [], []
    original = file_access.preview_files

    def track(paths):
        reads.extend(paths)
        assert tuple(paths) == (path,)
        return original(paths)

    def reply(messages, cancel, **kwargs):
        chat.append(messages[-1].content)
        yield "I can use the latest errors. May I check your Anchorpoint log?"

    monkeypatch.setattr(file_access, "preview_files", track)
    monkeypatch.setattr(app.agent, "reply", reply)
    app._connected(app.agent, {"connected": True, "window_help": True, "file_help": True})
    return app, sent, path, reads, chat


def type_message(app, message):
    app.composer.insert("1.0", message)
    app.root.update()


def test_direct_log_review_no_extra_click_no_chat_no_replay(anchor_client):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Get my Anchorpoint logs")
    assert app.action_button.cget("text") == "Review log"
    assert "OpenAI" in app.hint.cget("text")
    assert not (reads or sent or chat)
    app._enter()
    app._enter()
    dlg = app.file_dialog
    pump(app.root, lambda: dlg.state.cget("text") == "Review complete")
    assert reads == [path] and len(sent) == 1 and not chat
    assert sent[0]["text"] == "Sync failed synthetic marker"
    assert "Anchorpoint" in sent[0]["goal"] and str(path.parent) not in str(sent)
    assert not app.session.messages and not app.session.draft
    assert not app.composer.get("1.0", "end-1c")
    assert "Check the project" in dlg.text.get("1.0", "end-1c")
    dlg.stop()
    app._show_session()
    app._connected(app.agent, {"connected": True, "file_help": True})
    app.root.update()
    assert reads == [path] and len(sent) == 1 and app.file_dialog is None


@pytest.mark.parametrize("allow", [False, True])
def test_doctor_suggestion_waits_for_local_consent(anchor_client, allow):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Anchorpoint won't sync")
    app.submit()
    pump(app.root, lambda: not app.busy)
    dlg = app.file_dialog
    assert dlg is not None and not (reads or sent)
    assert "OpenAI" in dlg.disclosure.cget("text")
    assert "ap.log" in dlg.log_path.cget("text")
    if allow:
        pump(app.root, lambda: dlg.allow_button.cget("state") == "normal")
        assert not (reads or sent)
        dlg.allow_button.invoke()
        pump(app.root, lambda: dlg.state.cget("text") == "Review complete")
        assert len(sent) == 1 and reads == [path]
        dlg.stop()
    else:
        dlg.decline_button.invoke()
        assert app.file_dialog is None and not (reads or sent)
    assert chat == ["Anchorpoint won't sync"]
    app._show_session()
    app.root.update()
    assert not app.file_dialog and len(sent) == int(allow)
    assert all("synthetic marker" not in msg.content for msg in app.session.messages)


def test_fresh_context_only_for_follow_up(anchor_client):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Anchorpoint keeps crashing")
    app.submit()
    pump(app.root, lambda: not app.busy)
    app.file_dialog.stop()
    type_message(app, "get the logs")
    assert app.action_button.cget("text") == "Review log"
    app.submit()
    pump(app.root, lambda: len(sent) == 1)
    assert reads == [path] and len(chat) == 1
    app.file_dialog.stop()
    app._show_session()
    type_message(app, "get the logs")
    assert app.action_button.cget("text") == "Send"


def test_pending_and_assistant_text_cannot_authorize(anchor_client):
    app, sent, path, reads, chat = anchor_client
    app.session.pending_id = app.session.add("user", "Get my Anchorpoint logs").id
    app._start_reply(check_only=True)
    pump(app.root, lambda: not app.busy)
    assert not (reads or sent or app.file_dialog)
    type_message(app, "How do I get the Anchorpoint logs?")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert not (reads or sent)
    app.file_dialog.stop()
    assert len(chat) == 2


def test_missing_log_falls_back_without_directory_listing(anchor_client, monkeypatch):
    app, sent, path, reads, chat = anchor_client
    path.unlink()
    monkeypatch.setattr(file_access, "list_folder", lambda *_: pytest.fail("scanned"))
    type_message(app, "Check the Anchorpoint logs")
    app.submit()
    dlg = app.file_dialog
    pump(app.root, lambda: hasattr(dlg, "folder_button"))
    assert "Nothing was sent" in dlg.notice.cget("text")
    assert dlg.files_button.winfo_viewable()
    assert reads == [path] and not sent and not chat


def test_close_before_local_read_finishes_prevents_send(anchor_client, monkeypatch):
    app, sent, path, reads, chat = anchor_client
    started, release, finished = threading.Event(), threading.Event(), threading.Event()

    def waiting(paths):
        started.set()
        release.wait(2)
        finished.set()
        return file_access.Preview("excerpt", "synthetic", 1, False)

    monkeypatch.setattr(file_access, "preview_files", waiting)
    type_message(app, "Please read my Anchorpoint log")
    app.submit()
    pump(app.root, started.is_set)
    app.file_dialog.stop()
    release.set()
    pump(app.root, finished.is_set)
    assert not sent and app.file_dialog is None


def test_disabled_file_review_blocks_direct_read(anchor_client):
    app, sent, path, reads, chat = anchor_client
    app.files_available = False
    type_message(app, "Get my Anchorpoint logs")
    app.submit()
    app.root.update()
    assert not (reads or sent or chat or app.file_dialog)
    assert "unavailable" in app.status.get().lower()


def test_follow_up_context_expires_and_does_not_change_a_draft(anchor_client, monkeypatch):
    from portable_pipe_tools.defect_doctor import app as ui
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Anchorpoint keeps crashing")
    app.submit()
    pump(app.root, lambda: not app.busy)
    app.file_dialog.stop()
    now = time.monotonic()
    monkeypatch.setattr(ui, "monotonic", lambda: now + 601)
    type_message(app, "get the logs")
    assert app.action_button.cget("text") == "Send"
    assert not (sent or reads)


def test_preview_shortcut_never_sends_without_manual_approval(anchor_client):
    app, sent, path, reads, chat = anchor_client
    dlg = start(app)
    dlg.ap_button.invoke()
    pump(app.root, lambda: dlg.review is not None)
    assert reads == [path] and not (sent or chat)
    assert "synthetic marker" in dlg.text.get("1.0", "end-1c")
    assert "artificial" not in dlg.text.get("1.0", "end-1c")
    dlg.back.invoke()
    assert dlg.review is None and not sent


def test_doctor_prompt_can_be_declined_at_small_sizes(anchor_client):
    app, sent, path, reads, chat = anchor_client
    app.open_file_help(log_mode="ask")
    dlg = app.file_dialog
    dlg.scale = 2
    dlg.dialog.geometry("660x530+0+0")
    app.root.update()
    for item in [dlg.disclosure, dlg.log_path, dlg.allow_button, dlg.decline_button]:
        assert item.winfo_viewable()
        assert item.winfo_width() >= item.winfo_reqwidth() - 2
        assert item.winfo_height() >= item.winfo_reqheight() - 2
    dlg.decline_button.invoke()
    assert not (sent or reads)


def test_service_failure_does_not_retry(anchor_client, monkeypatch):
    from portable_pipe_tools.defect_doctor.portal import PortalError
    app, sent, path, reads, chat = anchor_client

    def fail(payload):
        sent.append(payload)
        raise PortalError("simulated", kind="offline")

    monkeypatch.setattr(app.agent, "file_help", fail)
    type_message(app, "Get Anchorpoint logs")
    app.submit()
    dlg = app.file_dialog
    pump(app.root, lambda: hasattr(dlg, "folder_button"))
    assert "retried" in dlg.notice.cget("text")
    assert len(sent) == 1 and reads == [path]
    dlg._read_anchorpoint()
    assert len(sent) == 1 and reads == [path]
