"""End-to-end native checks interact only with a disposable, known child process."""

import json
import subprocess
import sys
import time
from contextlib import contextmanager

import pytest

from portable_pipe_tools.defect_doctor.window_help import Review, Snapshot, WindowError

pytestmark = pytest.mark.skipif(sys.platform != "win32" or getattr(sys, "frozen", False),
                                reason="Windows source integration test")


_FIXTURE = r"""
import ctypes as c
from ctypes import wintypes as w
import sys, json, os

c.windll.shcore.SetProcessDpiAwareness(1)
user, kernel, gdi = c.windll.user32, c.windll.kernel32, c.windll.gdi32
WNDPROC = c.WINFUNCTYPE(w.LPARAM, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
make = user.CreateWindowExW
make.restype = w.HWND
make.argtypes = (w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int,
                 c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p)
user.CallWindowProcW.argtypes = (c.c_void_p, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
user.CallWindowProcW.restype = w.LPARAM
user.SetWindowLongPtrW.argtypes = (w.HWND, c.c_int, WNDPROC)
user.SetWindowLongPtrW.restype = c.c_void_p
kernel.GetModuleHandleW.restype = w.HINSTANCE
module = kernel.GetModuleHandleW(None)
root = make(0,"Static","Doctor synthetic control test",0x00ca0000, 56,56,520,350,0,0,module,None)
label = make(0,"Static","Project settings",0x50000000,26,32,280,36,root,12,module,None)
button = make(0,"Button","Connect",0x50000000,300,165,140,60,root,13,module,None)
@WNDPROC
def events(hwnd,msg,wp,lp):
    if msg == 0x111 and wp == 13:
        user.SetWindowTextW(label, "Connected")
        user.UpdateWindow(label)
        print(json.dumps(["clicked",13]),flush=True)
    if msg == 0x20a:
        print(json.dumps(["wheel", c.c_short(wp >> 16).value]),flush=True)
    if msg in (0x10,0x113):
        user.PostQuitMessage(0)
        return 0
    return user.CallWindowProcW(old,hwnd,msg,wp,lp)
old = user.SetWindowLongPtrW(root,-4,events)
user.ShowWindow(root,4)
user.UpdateWindow(root)
bounds=w.RECT()
user.GetClientRect(root,c.byref(bounds))
user.SetTimer(root,1,12000,None)
print(json.dumps([os.getpid(),bounds.right,bounds.bottom]),flush=True)
m=w.MSG()
while user.GetMessageW(c.byref(m),0,0,0)>0:
    user.TranslateMessage(c.byref(m))
    user.DispatchMessageW(c.byref(m))
"""


@contextmanager
def sample_process(code):
    from portable_pipe_tools.defect_doctor.win32_window import WindowsDriver
    python = getattr(sys, "_base_executable", sys.executable)
    proc = subprocess.Popen([python, "-B", "-c", code], stdout=subprocess.PIPE, text=True)
    try:
        pid, width, height = json.loads(proc.stdout.readline())
        driver = WindowsDriver()
        window, = (win for win in driver.windows() if win.process == pid and win.title == "Doctor synthetic control test")
        assert pid == proc.pid
        time.sleep(.2)  # Let the fixture paint its native child windows.
        yield driver, window, proc, width, height
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=4)
        proc.stdout.close()


@pytest.fixture()
def native():
    with sample_process(_FIXTURE) as (driver, window, proc, width, height):
        shot = driver.capture(window)
        sx, sy = shot.pixels.width / width, shot.pixels.height / height
        assert max(shot.pixels.crop((300, 165, 440, 225)).convert("L").getextrema()) > 100
        yield driver, shot, proc, sx, sy


def prepared(native, action):
    driver, shot, proc, sx, sy = native
    review = Review(Snapshot.from_shot(shot))
    payload = review.submit("Connect", allow_suggestion=True)
    review.receive(dict(request_id=payload["request_id"], advice="Test action", action=action,
                        x=round(370 * sx), y=round(195 * sy)), driver)
    return review


def test_native_click_and_stale_window(native):
    driver, shot, proc, sx, sy = native
    stale = prepared(native, "click")
    review = prepared(native, "click")
    review.finish(driver.capture(review.approve()), driver)
    assert json.loads(proc.stdout.readline()) == ["clicked", 13]
    time.sleep(.08)
    with pytest.raises(WindowError, match="changed"):
        stale.finish(driver.capture(stale.approve()), driver)


@pytest.mark.parametrize("action,delta", [("scroll_down", -120), ("scroll_up", 120)])
def test_native_scroll(native, action, delta):
    driver, shot, proc, sx, sy = native
    review = prepared(native, action)
    review.finish(driver.capture(review.approve()), driver)
    name, amount = json.loads(proc.stdout.readline())
    assert (name, amount) == ("wheel", delta)


def test_another_window_covering_target_is_never_captured_or_clicked(native):
    driver, shot, proc, _, _ = native
    data = Snapshot.from_shot(shot).jpeg
    alternate = _FIXTURE.replace('"Connect"', '"Cancel"').replace('"Project settings"', '"Overlay fixture"')
    with sample_process(alternate) as (_, overlay, *_):
        other = Snapshot.from_shot(driver.capture(overlay)).jpeg
        assert other != data
        assert Snapshot.from_shot(driver.capture(shot.window)).jpeg == data
        review = prepared(native, "click")
        review.finish(driver.capture(review.approve()), driver)
        assert json.loads(proc.stdout.readline()) == ["clicked", 13]
        assert Snapshot.from_shot(driver.capture(overlay)).jpeg == other


def test_reject_capture_protected_and_closed_windows():
    protected = _FIXTURE.replace("user.ShowWindow(root,4)",
                                 "user.ShowWindow(root,4)\nassert user.SetWindowDisplayAffinity(root,0x11)")
    with sample_process(protected) as (driver, window, *_):
        with pytest.raises(WindowError):
            driver.capture(window)
    with pytest.raises(WindowError):
        driver.capture(window)
