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
    initial_scaling = root.tk.call("tk", "scaling")
    root.attributes("-alpha", 0)
    root.geometry("940x660+0+0")
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(value)
    app = DoctorApp(root, Store(tmp_path / "profile"))
    sent = []
    agent = PortalAgent(DEFAULT_PORTAL_URL, "ddt_" + "q"*43, tmp_path)

    def ask(messages, cancel, data):
        assert messages[-1].id.replace("-", "") == data["request_id"]
        sent.append(data)
        return {"request_id": data["request_id"], "advice": "Check the project connection."}

    monkeypatch.setattr(agent, "review_in_chat", ask)
    app.agent = agent
    app.session.portal_profile = agent.profile
    app._connected(agent, {"connected": True, "window_help": True})
    root.update()
    try:
        yield app, sent
    finally:
        if not app.closed:
            root.tk.call("tk", "scaling", initial_scaling)
            app.close()
        assert not errors


def start(app):
    app._connected(app.agent, {"connected": True, "window_help": True, "file_help": True})
    app.root.update()
    assert app.file_button.cget("state") == "normal"
    app.file_button.invoke()
    dlg = app.file_dialog
    assert dlg.frame.winfo_toplevel() == app.root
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
    assert app.root.grab_current() is None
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
    pump(app.root, lambda: not app.busy and not app.file_dialog)
    assert len(sent) == 1 and sent[0]["text"] == "sync failed"
    assert sent[0]["goal"] == "Why did Anchorpoint stop?"
    assert "project connection" in app.transcript.get("1.0", "end")
    assert app.session.messages[-2].content == "Why did Anchorpoint stop?"
    assert len(app.session.messages) == 3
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
    pump(app.root, lambda: not app.busy and not app.file_dialog)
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

    def pending(messages, cancel, data):
        sent.append(data)
        hold.wait(3)
        return {"request_id": data["request_id"], "advice": "late reply"}

    monkeypatch.setattr(app.agent, "review_in_chat", pending)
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
        assert app.file_dialog is None and app.busy
        app._enter()
        app.stop_reply()
    finally:
        hold.set()
    app.root.update()
    pump(app.root, lambda: not app.busy)
    assert len(sent) == 1 and not app.file_dialog
    assert app.session.pending_id and all(m.role != "assistant" for m in app.session.messages)


@pytest.mark.parametrize("scale, width, height", [(1.0, 660, 530), (1.5, 800, 580), (2, 720, 555)])
def test_read_and_send_controls_fit_small_displays(client, tmp_path, monkeypatch, scale, width, height):
    app, sent = client
    app.root.tk.call("tk", "scaling", scale * 96 / 72)
    log = tmp_path / "new.log"
    log.write_text("no error")
    monkeypatch.setattr("tkinter.filedialog.askdirectory", lambda **kw: str(tmp_path))
    dlg = start(app)
    app.root.geometry(f"{max(940, width + 261)}x{max(660,height)}+0+0")
    app.root.update()

    def fits(*widgets):
        app.root.update()
        for item in widgets:
            assert item.winfo_viewable(), item
            assert item.winfo_width() >= item.winfo_reqwidth() - 2, item
            assert item.winfo_height() >= item.winfo_reqheight() - 2, item
            assert item.winfo_rooty() + item.winfo_height() <= dlg.frame.winfo_rooty() + dlg.frame.winfo_height(), item
            assert item.winfo_rootx() + item.winfo_width() <= dlg.frame.winfo_rootx() + dlg.frame.winfo_width(), item

    fits(dlg.ap_button, dlg.folder_button, dlg.files_button, *dlg.locations, dlg.stop_button)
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
    pump(app.root, lambda: not app.busy and not app.file_dialog)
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


def test_direct_log_review_in_chat_no_extra_click_no_replay(anchor_client):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Get my Anchorpoint logs")
    assert app.action_button.cget("text") == "Review log"
    assert "OpenAI" in app.hint.cget("text")
    assert not (reads or sent or chat)
    app._enter()
    app._enter()
    assert app.busy and app.file_dialog is None
    assert "Get my Anchorpoint logs" in app.transcript.get("1.0", "end")
    pump(app.root, lambda: not app.busy and not app.file_dialog)
    assert reads == [path] and len(sent) == 1 and not chat
    assert sent[0]["text"] == "Sync failed synthetic marker"
    assert "Anchorpoint" in sent[0]["goal"] and str(path.parent) not in str(sent)
    assert not app.session.draft and not app.composer.get("1.0", "end-1c")
    assert [m.content for m in app.session.messages] == ["Get my Anchorpoint logs", "Check the project connection."]
    assert "Check the project" in app.transcript.get("1.0", "end-1c")
    assert not app.session.pending_id and app.composer.cget("state") == "normal"
    restored = app.store.load(app.session.id)
    assert restored.messages == app.session.messages and "synthetic marker" not in str(restored)
    assert not any(isinstance(w, tk.Toplevel) for w in app.root.winfo_children())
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
    dlg = app.file_prompt
    assert app.file_dialog is None and dlg is not None and not (reads or sent)
    assert "OpenAI" in dlg.disclosure.cget("text")
    assert "ap.log" in dlg.disclosure.cget("text")
    assert dlg.allow_button.winfo_toplevel() == app.root and not app.root.grab_current()
    if allow:
        pump(app.root, lambda: dlg.allow_button.cget("state") == "normal")
        assert not (reads or sent)
        dlg.allow_button.invoke()
        pump(app.root, lambda: not app.busy and not app.file_dialog)
        assert len(sent) == 1 and reads == [path]
        assert app.file_prompt is None
        assert "Check the project" in app.transcript.get("1.0", "end")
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
    app.file_prompt.decline_button.invoke()
    type_message(app, "get the logs")
    assert app.action_button.cget("text") == "Review log"
    app.submit()
    pump(app.root, lambda: len(sent) == 1 and not app.busy)
    assert reads == [path] and len(chat) == 1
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
    app.file_prompt.decline_button.invoke()
    assert len(chat) == 2


def test_missing_log_falls_back_without_directory_listing(anchor_client, monkeypatch):
    app, sent, path, reads, chat = anchor_client
    path.unlink()
    monkeypatch.setattr(file_access, "list_folder", lambda *_: pytest.fail("scanned"))
    type_message(app, "Check the Anchorpoint logs")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert not app.file_dialog and app.file_prompt is not None
    assert "Nothing was sent" in app.file_prompt.disclosure.cget("text")
    app.file_prompt.choose_button.invoke()
    app.root.update()
    assert app.file_dialog.files_button.winfo_viewable()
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
    app.stop_reply()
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
    app.file_prompt.decline_button.invoke()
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
    app.root.geometry("940x660+0+0")
    type_message(app, "Anchorpoint keeps crashing")
    app.submit()
    pump(app.root, lambda: not app.busy)
    dlg = app.file_prompt
    app.root.update()
    for item in [dlg.disclosure, dlg.allow_button, dlg.decline_button, app.action_button]:
        assert item.winfo_viewable()
        assert item.winfo_width() >= item.winfo_reqwidth() - 2
        assert item.winfo_height() >= item.winfo_reqheight() - 2
    dlg.decline_button.invoke()
    assert not (sent or reads)


def test_service_failure_does_not_retry(anchor_client, monkeypatch):
    from portable_pipe_tools.defect_doctor.portal import PortalError
    app, sent, path, reads, chat = anchor_client

    def fail(messages, cancel, payload):
        sent.append(payload)
        raise PortalError("simulated", kind="offline")

    monkeypatch.setattr(app.agent, "review_in_chat", fail)
    type_message(app, "Get Anchorpoint logs")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert app.file_dialog is None and not app.session.pending_id
    assert "retried" in app.status.get()
    assert not app.session.messages
    assert len(sent) == 1 and reads == [path]


def test_no_second_window_for_any_log_action(anchor_client, monkeypatch):
    app, sent, path, reads, chat = anchor_client

    def unexpected(*args, **kwargs):
        pytest.fail("File review must not create a secondary window or invoke a picker")

    monkeypatch.setattr(tk, "Toplevel", unexpected)
    monkeypatch.setattr("tkinter.filedialog.askopenfilenames", unexpected)
    monkeypatch.setattr("tkinter.filedialog.askdirectory", unexpected)
    type_message(app, "Get my Anchorpoint logs")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert len(sent) == 1 and reads == [path]
    type_message(app, "How do I verify the connection?")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert app.file_prompt and "How do I verify" in app.transcript.get("1.0", "end")
    assert app.composer.winfo_viewable() and app.transcript.winfo_viewable()
    app._escape()
    assert app.file_prompt is None
    app.file_button.invoke()
    app.root.update()
    assert app.file_dialog.frame.winfo_viewable()
    app._escape()
    assert app.file_dialog is None and reads == [path] and len(sent) == 1


def test_nonmodal_prompt_keeps_draft_and_typed_direct_request_is_consent(anchor_client):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Anchorpoint keeps crashing")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert app.file_prompt and not app.file_dialog
    type_message(app, "Get the logs")
    app._enter()
    pump(app.root, lambda: not app.busy)
    assert reads == [path] and len(sent) == 1 and not app.file_prompt
    assert not app.session.draft
    assert app.session.messages[-2].content == "Get the logs"


def test_button_approval_preserves_unfinished_draft_and_focus(anchor_client):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Anchorpoint won't sync")
    app.submit()
    pump(app.root, lambda: app.file_prompt and app.file_prompt.unlock is None)
    type_message(app, "I also wanted to ask about ")
    app.file_prompt.allow_button.invoke()
    pump(app.root, lambda: not app.busy)
    assert app.composer.get("1.0", "end-1c") == app.session.draft == "I also wanted to ask about "
    assert app.session.messages[-1].content == "Check the project connection."
    assert not app.file_prompt and len(sent) == 1
    app.file_button.invoke()
    app.file_dialog.ap_button.invoke()
    pump(app.root, lambda: app.file_dialog.review is not None and not app.file_dialog.unlock)
    app.file_dialog.send_button.invoke()
    pump(app.root, lambda: not app.busy)
    assert app.composer.get("1.0", "end-1c") == app.session.draft == "I also wanted to ask about "
    assert app.session.messages[-1].content == "Check the project connection."
    assert not app.file_dialog and len(sent) == 2


def test_dismiss_suggestion_by_replying_or_changing_session(anchor_client, monkeypatch):
    app, sent, path, reads, chat = anchor_client
    type_message(app, "Anchorpoint won't sync")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert app.file_prompt
    app.new_session()
    assert app.file_prompt is None
    type_message(app, "Anchorpoint keeps crashing")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert app.file_prompt
    monkeypatch.setattr(app.agent, "reply", lambda *a, **kw: ["Let's check your network."])
    type_message(app, "No thanks. What else can I try?")
    app.submit()
    pump(app.root, lambda: not app.busy)
    assert not (sent or reads or app.file_prompt or app.file_dialog)
    assert "network" in app.transcript.get("1.0", "end")


def test_file_review_lost_reply_recovers_without_file_resend(anchor_client, monkeypatch):
    from portable_pipe_tools.defect_doctor.portal import PortalError
    app, sent, path, reads, chat = anchor_client

    def lost(messages, cancel, data):
        sent.append(data)
        raise PortalError("No response", delivery="unknown")

    def recovered(messages, cancel, **kwargs):
        assert kwargs["check_only"] is True
        assert messages[-1].id == app.session.pending_id
        return ["Try reconnecting to your project."]

    monkeypatch.setattr(app.agent, "review_in_chat", lost)
    monkeypatch.setattr(app.agent, "reply", recovered)
    type_message(app, "Get Anchorpoint logs")
    app.submit()
    pump(app.root, lambda: not app.busy)
    app.session = app.store.load(app.session.id)
    assert app.session.pending_review and app.session.pending_id
    app._connected(app.agent, {"connected": True, "file_help": True})
    pump(app.root, lambda: not app.busy)
    assert not app.session.pending_review and not app.session.pending_id
    assert len(sent) == 1 and reads == [path]
    assert "Try reconnecting" in app.transcript.get("1.0", "end")
    assert "synthetic marker" not in str(app.store.load(app.session.id))


@pytest.mark.parametrize("scale", [1, 1.5, 2.0])
def test_consent_and_latest_message_visible_together(anchor_client, monkeypatch, scale):
    app, sent, path, reads, chat = anchor_client
    app.root.tk.call("tk", "scaling", scale * 96 / 72)
    # Exercise this independent of the host display, including a long reply.
    def proposal(*a, **kw):
        yield "We can check the cause. " * 20 + "\n\nMay I check your Anchorpoint log?"
    monkeypatch.setattr(app.agent, "reply", proposal)
    type_message(app, "Anchorpoint won't sync")
    app.submit()
    pump(app.root, lambda: not app.busy)
    app.root.update()
    assert app.file_prompt and app.transcript.winfo_viewable()
    for widget in (app.file_prompt.allow_button, app.file_prompt.decline_button, app.action_button,
                   app.composer, app.file_prompt.disclosure):
        assert widget.winfo_viewable()
        assert widget.winfo_height() >= widget.winfo_reqheight() - 2
        assert widget.winfo_rooty() + widget.winfo_height() <= app.root.winfo_rooty() + app.root.winfo_height()
    assert app.transcript.dlineinfo("end-3c") is not None
    assert not (reads or sent)


@pytest.mark.parametrize("dismiss", ["escape", "decline", "allow"])
def test_permission_does_not_leave_empty_space_after_decision(anchor_client, dismiss):
    app, sent, path, reads, chat = anchor_client
    room = app.content.winfo_height()
    type_message(app, "Anchorpoint keeps crashing")
    app.submit()
    pump(app.root, lambda: app.file_prompt and not app.file_prompt.unlock)
    assert app.content.winfo_height() < room
    if dismiss == "escape":
        app._escape()
    elif dismiss == "allow":
        app.file_prompt.allow_button.invoke()
    else:
        app.file_prompt.decline_button.invoke()
    pump(app.root, lambda: not app.busy and not app.file_prompt)
    assert not app.prompt_host.winfo_ismapped()
    assert app.content.winfo_height() >= room - 15
    assert len(reads) == len(sent) == int(dismiss == "allow")


def test_prompt_stays_readable_with_large_text(tmp_path, monkeypatch):
    root = tk.Tk()
    root.attributes("-alpha", 0)
    scale = root.tk.call("tk", "scaling")
    root.tk.call("tk", "scaling", 2 * 96 / 72)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    app = DoctorApp(root, Store(tmp_path / "large"))
    root.geometry("940x660+0+0")
    agent = PortalAgent(DEFAULT_PORTAL_URL, "ddt_" + "q"*43, tmp_path)
    app.agent = agent
    app.session.portal_profile = agent.profile
    monkeypatch.setattr(agent, "reply", lambda *a, **kw: ["May I check your Anchorpoint log?"])
    try:
        app._connected(agent, {"connected": True, "file_help": True})
        type_message(app, "Anchorpoint keeps crashing")
        app.submit()
        pump(root, lambda: not app.busy)
        root.update()
        for control in (app.file_prompt.decline_button, app.file_prompt.allow_button, app.composer,
                        app.action_button, app.file_prompt.disclosure, app.transcript):
            assert control.winfo_viewable(), control
            assert control.winfo_height() >= min(50, control.winfo_reqheight()) - 2, control
            assert control.winfo_rooty() + control.winfo_height() <= root.winfo_rooty() + root.winfo_height()
        assert app.transcript.dlineinfo("end-3c")
    finally:
        root.tk.call("tk", "scaling", scale)
        app.close()
