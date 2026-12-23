import base64
import io
import json
import sys
import threading
import time
import tkinter as tk
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from portable_pipe_tools.defect_doctor.app import DoctorApp
from portable_pipe_tools.defect_doctor.portal import DEFAULT_PORTAL_URL, PortalAgent, PortalError
from portable_pipe_tools.defect_doctor.storage import Store
from portable_pipe_tools.defect_doctor.window_help import (
    MAX_AGE, MAX_JPEG, Review, Shot, Snapshot, Window, WindowError,
)

TOKEN = "ddt_" + "q"*43


class Demo:
    window = Window(123, 100, 99, "Private local window", "Fixture")
    control = 51

    def __init__(self):
        self.calls = []
        self.image = Image.new("RGB", (720, 400), "#202438")
        draw = ImageDraw.Draw(self.image)
        draw.rectangle((420, 210, 600, 260), fill="#336d40")
        draw.text((445, 228), "Diagnostics", fill="white")
        self.sent = []
        self.hold = None

    def windows(self):
        return [self.window]

    def capture(self, window):
        assert window == self.window
        self.calls.append("preview")
        return Shot(self.window, (100, 50), self.image.copy())

    def target(self, shot, point):
        return self.control

    def perform(self, shot, point, target, action):
        self.calls.append((point, target, action))

    def window_help(self, payload):
        self.sent.append(payload)
        if self.hold:
            self.hold.wait(timeout=4)
        return self.reply(payload)

    def reply(self, payload):
        action, x, y = ("click", 510, 235) if payload["suggest"] else ("none", 0, 0)
        return dict(request_id=payload["request_id"], advice="Open Diagnostics.", action=action, x=x, y=y)


def begin(allow=True):
    demo = Demo()
    review = Review(Snapshot.from_shot(demo.capture(demo.window)))
    payload = review.submit("Where are the diagnostics?", allow_suggestion=allow)
    return demo, review, payload


def test_only_reviewed_image_and_question_sent():
    demo, review, payload = begin()
    assert set(payload) == {"image", "goal", "request_id", "suggest"}
    assert demo.window.title not in json.dumps(payload)
    assert "Private local" not in repr(review.snapshot)
    assert base64.b64decode(payload["image"]) == review.snapshot.jpeg
    with pytest.raises(WindowError):
        review.submit("again", allow_suggestion=True)
    with pytest.raises(WindowError):
        review.approve()
    assert review.receive(demo.reply(payload), demo).point == (510, 235)
    assert demo.calls == ["preview"]
    shot = demo.capture(review.approve())
    review.finish(shot, demo)
    assert demo.calls == ["preview", "preview", ((510, 235), 51, "click")]
    with pytest.raises(WindowError):
        review.finish(shot, demo)


def test_image_size_and_mapping():
    demo = Demo()
    demo.image = demo.image.resize((2880, 1600))
    review = Review(Snapshot.from_shot(demo.capture(demo.window)))
    assert review.snapshot.size == (1440, 800)
    assert len(review.snapshot.jpeg) <= MAX_JPEG
    payload = review.submit("question", allow_suggestion=True)
    review.receive(dict(demo.reply(payload), x=1439, y=799), demo)
    review.finish(demo.capture(review.approve()), demo)
    assert demo.calls[-1][0] == (2879, 1599)


@pytest.mark.parametrize("invalid", [
    {"action": "type"}, {"action": "run"}, {"x": False}, {"x": 720}, {"y": -1},
    {"action": "none"}, {"advice": ""}, {"advice": "\u202erun"}, {"action": ["click"]},
    {"advice": "x"*501}, {"request_id": "stale"}, {"script": "arbitrary"}, {"x": 2.5},
])
def test_invalid_proposals_never_execute(invalid):
    demo, review, payload = begin()
    with pytest.raises(WindowError):
        review.receive(dict(demo.reply(payload), **invalid), demo)
    with pytest.raises(WindowError):
        review.approve()
    assert demo.calls == ["preview"]


@pytest.mark.parametrize("stage", ["sent", "received", "checking"])
def test_stop_invalidates_pending_work(stage):
    demo, review, payload = begin()
    if stage != "sent":
        review.receive(demo.reply(payload), demo)
    if stage == "checking":
        review.approve()
    review.stop()
    with pytest.raises(WindowError):
        review.receive(demo.reply(payload), demo)
    with pytest.raises(WindowError):
        review.approve()
    with pytest.raises(WindowError):
        review.finish(review.snapshot.shot, demo)
    assert demo.calls == ["preview"]


@pytest.mark.parametrize("change", ["moved", "pixels", "pid", "resized", "recipient", "expired"])
def test_stale_proposal_is_rejected(change):
    demo, review, payload = begin()
    review.receive(demo.reply(payload), demo)
    current = demo.capture(review.approve())
    if change == "moved":
        current = replace(current, origin=(0, 0))
    elif change == "pixels":
        current.pixels.putpixel((500, 240), (0, 0, 0))
    elif change == "pid":
        current = replace(current, window=replace(demo.window, process=1))
    elif change == "resized":
        current = replace(current, pixels=current.pixels.resize((721, 400)))
    elif change == "recipient":
        demo.control += 1
    else:
        review.snapshot = replace(review.snapshot, created=time.monotonic() - MAX_AGE - 1)
    with pytest.raises(WindowError):
        review.finish(current, demo)
    assert demo.calls == ["preview", "preview"]


def test_view_only_never_approves():
    demo, review, payload = begin(False)
    with pytest.raises(WindowError):
        review.receive(dict(demo.reply(payload), action="click"), demo)
    with pytest.raises(WindowError):
        review.approve()


def test_portal_window_post_only_goes_to_team_portal(tmp_path):
    other = PortalAgent("https://example.com", TOKEN, tmp_path)
    other.connected = True
    agent = PortalAgent(DEFAULT_PORTAL_URL, TOKEN, tmp_path)
    for target in (agent, other):
        with pytest.raises(PortalError):
            target.window_help({})
    requests = []

    class Opener:
        def open(self, request, timeout):
            requests.append(request)
            return io.BytesIO(b'{"action":"none"}')

    agent.connected = True
    agent.opener = Opener()
    assert agent.window_help({"goal": "demo"}) == {"action": "none"}
    assert len(requests) == 1
    assert requests[0].get_method() == "POST"
    assert requests[0].full_url == DEFAULT_PORTAL_URL + "/doctor/api/window-help/"
    assert requests[0].get_header("Authorization") == "Bearer " + TOKEN


def pump(root, condition, timeout=3):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        root.update()
        time.sleep(.01)
    root.update()
    assert condition()


@pytest.fixture
def gui(tmp_path, monkeypatch):
    if sys.platform != "win32":
        pytest.skip("Windows Tk integration")
    from portable_pipe_tools.defect_doctor import win32_window
    root = tk.Tk()
    root.attributes("-alpha", 0)
    root.geometry("940x660+0+0")
    errors = []
    root.report_callback_exception = lambda kind, value, trace: errors.append(value)
    app = DoctorApp(root, Store(tmp_path))
    demo = Demo()
    monkeypatch.setattr(win32_window, "WindowsDriver", lambda: demo)
    agent = PortalAgent(DEFAULT_PORTAL_URL, TOKEN, tmp_path)
    monkeypatch.setattr(agent, "window_help", demo.window_help)
    app.agent = agent
    app.session.portal_profile = agent.profile
    app._connected(agent, {"connected": True})
    assert str(app.access_button.cget("state")) == "disabled"
    app._connected(agent, {"connected": True, "window_help": True})
    root.update()
    app.access_button.invoke()
    dlg = app.window_help
    dlg.dialog.attributes("-alpha", 0)
    root.update()
    yield root, app, dlg, demo
    if demo.hold:
        demo.hold.set()
    if not app.closed:
        app.close()
    assert not errors


def preview(gui, allow=False):
    root, app, dlg, demo = gui
    assert not demo.calls and not demo.sent
    assert not dlg.allow.get()
    dlg.combo.current(0)
    dlg._selected()
    dlg.goal.insert(0, "Open diagnostics")
    dlg.preview_button.invoke()
    pump(root, lambda: dlg.review is not None)
    assert demo.calls == ["preview"] and not demo.sent
    if allow:
        dlg.check.invoke()
    dlg.send_button.invoke()


def test_reuse_last_question_only_when_requested(gui, monkeypatch):
    root, app, dlg, demo = gui
    dlg.stop()
    app.session.add("user", "Show project status")
    app.session.add("assistant", "Please share the project window.")
    app.access_button.invoke()
    dlg = app.window_help
    root.update()
    assert dlg.goal.get() == "" and dlg.reuse.winfo_ismapped()
    dlg.reuse.invoke()
    assert dlg.goal.get() == "Show project status" and not demo.calls and not demo.sent
    dlg.stop()


def test_dialog_advice_and_no_chat_history(gui):
    root, app, dlg, demo = gui
    preview(gui)
    pump(root, lambda: dlg.review is None)
    assert demo.calls == ["preview"] and len(demo.sent) == 1
    assert not demo.sent[0]["suggest"] and not dlg.approve_button.winfo_ismapped()
    assert "Diagnostics" in dlg.details.cget("text")
    dlg.stop_button.invoke()
    assert not app.window_help and not app.session.messages
    assert all(b"diagnostics" not in p.read_bytes().lower() for p in app.store.directory.rglob("*.json"))


@pytest.mark.parametrize("approve", [True, False])
def test_dialog_asks_again_before_input(gui, approve):
    root, app, dlg, demo = gui
    preview(gui, allow=True)
    pump(root, lambda: dlg.marker is not None)
    assert demo.calls == ["preview"] and dlg.approve_button.winfo_ismapped()
    left, top, width, height = dlg.display_rect
    assert dlg.canvas.bind("<Motion>") and dlg.canvas.bind("<Leave>")
    dlg._magnify(SimpleNamespace(x=left + int(510 * width / 720), y=top + int(235 * height / 400)))
    assert dlg.lens and dlg.canvas.find_withtag("lens")
    dlg._hide_lens()
    assert not dlg.lens and not dlg.canvas.find_withtag("lens")
    if approve:
        pump(root, lambda: dlg.unlock is None)
        dlg.approve_button.invoke()
        pump(root, lambda: dlg.review is None)
        assert demo.calls == ["preview", "preview", ((510, 235), 51, "click")]
    else:
        dlg.reject_button.invoke()
        assert demo.calls == ["preview"]
    assert dlg.marker is None and not dlg.allow.get()
    assert str(dlg.send_button.cget("state")) == "disabled"
    assert len(demo.sent) == 1


def test_expiry_removes_review_and_keeps_next_action_off(gui):
    root, app, dlg, demo = gui
    preview(gui, allow=True)
    pump(root, lambda: dlg.marker is not None)
    dlg.dialog.after_cancel(dlg.timer)
    dlg._expire()
    dlg.approve_button.invoke()
    assert dlg.review is None and dlg.image is None and dlg.lens is None
    assert not dlg.allow.get() and not dlg.approve_button.winfo_ismapped()
    assert demo.calls == ["preview"]


@pytest.mark.parametrize("width,height,display", [(680, 570, 2.0), (810, 620, 1.5), (1160, 800, 1.25)])
def test_controls_and_marker_stay_visible_when_scaled(gui, width, height, display):
    root, app, dlg, demo = gui
    dlg.zoom = display
    dlg.dialog.geometry(f"{width}x{height}+0+0")
    root.update()
    preview(gui, allow=True)
    pump(root, lambda: dlg.marker is not None)
    dlg.details.configure(text="Check the connection. " * 22)
    root.update()
    assert dlg.canvas.winfo_height() >= 110
    assert dlg.canvas.find_withtag("target")
    for button in (dlg.stop_button, dlg.approve_button, dlg.reject_button):
        assert button.winfo_viewable()
        assert button.winfo_rooty() + button.winfo_height() <= dlg.dialog.winfo_rooty() + height
        assert button.winfo_rootx() + button.winfo_width() <= dlg.dialog.winfo_rootx() + width


def test_stop_before_reply(gui):
    root, app, dlg, demo = gui
    demo.hold = threading.Event()
    preview(gui, allow=True)
    pump(root, lambda: len(demo.sent) == 1)
    dlg.stop_button.invoke()
    demo.hold.set()
    time.sleep(.08)
    root.update()
    assert not app.window_help and demo.calls == ["preview"]


def test_stop_while_rechecking(gui):
    root, app, dlg, demo = gui
    preview(gui, allow=True)
    pump(root, lambda: dlg.marker is not None and dlg.unlock is None)
    dlg.approve_button.invoke()
    dlg.stop()
    time.sleep(.08)
    root.update()
    assert not app.window_help and all(s == "preview" for s in demo.calls)
