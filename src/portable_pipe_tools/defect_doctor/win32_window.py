"""Window-only Windows backend. No desktop capture, hooks, global input or clipboard."""

from __future__ import annotations

import ctypes as c
import os
import struct
import threading
from contextlib import contextmanager
from ctypes import wintypes as w

from PIL import Image

from .window_help import ACTIONS, Shot, Window, WindowError


user = c.WinDLL("user32", use_last_error=True)
gdi = c.WinDLL("gdi32", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
dwm = c.WinDLL("dwmapi", use_last_error=True)
HWND, UINT, DWORD, BOOL, PTR = w.HWND, w.UINT, w.DWORD, w.BOOL, c.c_void_p
enum_callback = c.WINFUNCTYPE(BOOL, HWND, w.LPARAM)


def _bind(dll, name, result, *args):
    func = getattr(dll, name)
    func.argtypes, func.restype = args, result
    return func


_enum = _bind(user, "EnumWindows", BOOL, enum_callback, w.LPARAM)
_thread = _bind(user, "GetWindowThreadProcessId", DWORD, HWND, c.POINTER(DWORD))
_title = _bind(user, "GetWindowTextW", c.c_int, HWND, w.LPWSTR, c.c_int)
_class = _bind(user, "GetClassNameW", c.c_int, HWND, w.LPWSTR, c.c_int)
_visible = _bind(user, "IsWindowVisible", BOOL, HWND)
_enabled = _bind(user, "IsWindowEnabled", BOOL, HWND)
_minimized = _bind(user, "IsIconic", BOOL, HWND)
_ancestor = _bind(user, "GetAncestor", HWND, HWND, UINT)
_child = _bind(user, "ChildWindowFromPointEx", HWND, HWND, w.POINT, UINT)
_rect = _bind(user, "GetClientRect", BOOL, HWND, c.POINTER(w.RECT))
_to_screen = _bind(user, "ClientToScreen", BOOL, HWND, c.POINTER(w.POINT))
_to_client = _bind(user, "ScreenToClient", BOOL, HWND, c.POINTER(w.POINT))
_dpi = _bind(user, "SetThreadDpiAwarenessContext", PTR, PTR)
_attributes = _bind(dwm, "DwmGetWindowAttribute", w.LONG, HWND, DWORD, PTR, DWORD)
_affinity = _bind(user, "GetWindowDisplayAffinity", BOOL, HWND, c.POINTER(DWORD))
_capture = _bind(user, "PrintWindow", BOOL, HWND, w.HDC, UINT)
_dc = _bind(gdi, "CreateCompatibleDC", w.HDC, w.HDC)
_dib = _bind(gdi, "CreateDIBSection", w.HBITMAP, w.HDC, PTR, UINT, c.POINTER(PTR), w.HANDLE, DWORD)
_select = _bind(gdi, "SelectObject", w.HGDIOBJ, w.HDC, w.HGDIOBJ)
_flush = _bind(gdi, "GdiFlush", BOOL)
_delete_object = _bind(gdi, "DeleteObject", BOOL, w.HGDIOBJ)
_delete_dc = _bind(gdi, "DeleteDC", BOOL, w.HDC)
_send = _bind(user, "SendMessageTimeoutW", w.LPARAM, HWND, UINT, w.WPARAM, w.LPARAM,
              UINT, UINT, c.POINTER(c.c_size_t))
_key_state = _bind(user, "GetAsyncKeyState", c.c_short, c.c_int)
_open = _bind(kernel, "OpenProcess", w.HANDLE, DWORD, BOOL, DWORD)
_query = _bind(kernel, "QueryFullProcessImageNameW", BOOL, w.HANDLE, DWORD, w.LPWSTR, c.POINTER(DWORD))
_close = _bind(kernel, "CloseHandle", BOOL, w.HANDLE)

# Exclude the shell, consoles, credential prompts and our own controls.
_SKIP_CLASSES = {
    "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "ConsoleWindowClass",
    "CASCADIA_HOSTING_WINDOW_CLASS", "Credential Dialog Xaml Host", "Windows.UI.Core.CoreWindow",
}
_SKIP_EXES = {
    "cmd.exe", "conhost.exe", "windowsterminal.exe", "powershell.exe", "pwsh.exe",
    "powershell_ise.exe", "consent.exe", "credentialuibroker.exe", "logonui.exe",
    "taskmgr.exe", "regedit.exe", "defectdoctor.exe",
}
_CAPTURING = threading.Lock()
_CHANGED = "The selected window is unavailable or changed. Select it again."
_UNSUPPORTED = "Windows could not preview this app. Try another window or use chat."


@contextmanager
def _physical_pixels():
    old = _dpi(-4)  # Per-monitor aware v2, scoped to this call, including on mixed-DPI desktops.
    if not old:
        raise WindowError(_UNSUPPORTED)
    try:
        yield
    finally:
        _dpi(old)


def _identity(hwnd):
    pid, buf = DWORD(), c.create_unicode_buffer(256)
    thread = _thread(hwnd, c.byref(pid))
    if not thread or not pid.value or not _class(hwnd, buf, len(buf)):
        raise WindowError(_CHANGED)
    return pid.value, thread, buf.value


def _window(hwnd):
    if not hwnd or not _visible(hwnd) or _minimized(hwnd) or _ancestor(hwnd, 2) != hwnd:
        raise WindowError(_CHANGED)
    pid, tid, kind = _identity(hwnd)
    if pid == os.getpid() or kind in _SKIP_CLASSES:
        raise WindowError(_CHANGED)
    cloaked = DWORD()
    if _attributes(hwnd, 14, c.byref(cloaked), c.sizeof(cloaked)) == 0 and cloaked.value:
        raise WindowError(_CHANGED)
    title = c.create_unicode_buffer(1025)
    if not _title(hwnd, title, len(title)) or not title.value.strip():
        raise WindowError(_CHANGED)
    return Window(hwnd, pid, tid, title.value, kind)


def _verify(window):
    if _window(window.handle) != window:
        raise WindowError(_CHANGED)
    affinity = DWORD()
    if _affinity(window.handle, c.byref(affinity)) and affinity.value:
        raise WindowError("This app restricts screenshots. Choose another window or use chat.")
    # Query only the selected window's process, without inspecting any folders.
    handle = _open(0x1000, False, window.process)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        raise WindowError(_CHANGED)
    try:
        path = c.create_unicode_buffer(32768)
        if not _query(handle, 0, path, c.byref(DWORD(len(path)))):
            raise WindowError(_CHANGED)
        if os.path.basename(path.value).lower() in _SKIP_EXES:
            raise WindowError("Choose an application window instead of a system or console window.")
    finally:
        _close(handle)
    origin, bounds = w.POINT(), w.RECT()
    if not _to_screen(window.handle, c.byref(origin)) or not _rect(window.handle, c.byref(bounds)):
        raise WindowError(_CHANGED)
    return (origin.x, origin.y), (bounds.right, bounds.bottom)


def _render(hwnd, size):
    width, height = size
    if min(size) < 48 or max(size) > 8192 or width * height > 12_000_000:
        raise WindowError("Resize this window to a smaller desktop size and try again.")
    dc, bmp, previous = _dc(None), None, None
    if not dc:
        raise WindowError(_UNSUPPORTED)
    try:
        info = struct.pack("<IiiHH6I", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = PTR()
        bmp = _dib(dc, info, 0, c.byref(bits), None, 0)
        if not bmp or not bits:
            raise WindowError(_UNSUPPORTED)
        previous = _select(dc, bmp)
        c.memset(bits, 0, width * height * 4)
        # PW_CLIENTONLY | PW_RENDERFULLCONTENT. Never fall back to screen coordinates.
        if not previous or not _capture(hwnd, dc, 3):
            raise WindowError(_UNSUPPORTED)
        _flush()
        image = Image.frombytes("RGB", size, c.string_at(bits, width * height * 4), "raw", "BGRX")
        if all(low == high for low, high in image.getextrema()):
            raise WindowError(_UNSUPPORTED)
        return image
    finally:
        if previous:
            _select(dc, previous)
        if bmp:
            _delete_object(bmp)
        _delete_dc(dc)


def _recipient(shot, point):
    top = shot.window
    if (_verify(top) != (shot.origin, shot.pixels.size) or not _enabled(top.handle)
            or not all(0 <= p < d for p, d in zip(point, shot.pixels.size))):
        raise WindowError(_CHANGED)
    screen = tuple(a + b for a, b in zip(shot.origin, point))
    hwnd = top.handle
    for _ in range(32):
        location = w.POINT(*screen)
        if not _to_client(hwnd, c.byref(location)):
            raise WindowError(_CHANGED)
        child = _child(hwnd, location, 1 | 4)  # Skip invisible or transparent children.
        if child == hwnd:
            break
        if not child or not _enabled(child):
            raise WindowError(_CHANGED)
        hwnd = child
    else:
        raise WindowError(_CHANGED)
    pid, tid, kind = _identity(hwnd)
    if pid != top.process or _ancestor(hwnd, 2) != top.handle or kind in _SKIP_CLASSES:
        raise WindowError(_CHANGED)
    return hwnd, pid, tid, kind, (location.x, location.y), screen


def _message(hwnd, message, flags, coords):
    x, y = coords
    if not (-32768 <= x <= 32767 and -32768 <= y <= 32767):
        raise WindowError(_CHANGED)
    packed = (x & 0xffff) | ((y & 0xffff) << 16)
    # SMTO_BLOCK | SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT. Never retry uncertain input.
    if not _send(hwnd, message, flags, packed, 1 | 2 | 32, 250, c.byref(c.c_size_t())):
        raise WindowError("Windows could not confirm the action. Check the app before trying again.")


class WindowsDriver:
    @staticmethod
    def windows():
        found = []

        @enum_callback
        def visit(hwnd, _):
            try:
                found.append(_window(hwnd))
            except WindowError:
                pass
            return True

        if not _enum(visit, 0):
            raise WindowError("Could not list open windows.")
        return found

    @staticmethod
    def capture(window):
        # PrintWindow is synchronous. Do not queue captures behind a hung window.
        if not _CAPTURING.acquire(blocking=False):
            raise WindowError("Windows is still finishing a preview. Please try again in a moment.")
        try:
            with _physical_pixels():
                origin, size = _verify(window)
                pixels = _render(window.handle, size)
                if _verify(window) != (origin, size):
                    raise WindowError(_CHANGED)
                return Shot(window, origin, pixels)
        finally:
            _CAPTURING.release()

    @staticmethod
    def target(shot, point):
        with _physical_pixels():
            return _recipient(shot, point)

    @staticmethod
    def perform(shot, point, target, action):
        with _physical_pixels():
            if action not in ACTIONS or _recipient(shot, point) != target:
                raise WindowError(_CHANGED)
            # Do not combine a manual modifier/drag with an approved click.
            if any(_key_state(k) & 0x8000 for k in (1, 2, 4, 16, 17, 18, 91, 92)):
                raise WindowError("Release the mouse and modifier keys and preview again.")
            hwnd, pid, tid, kind, client, screen = target
            if action == "click":
                _message(hwnd, 0x0201, 1, client)  # WM_LBUTTONDOWN
                if _identity(hwnd) != (pid, tid, kind) or _ancestor(hwnd, 2) != shot.window.handle:
                    raise WindowError("The control closed during the click. Check the app.")
                _message(hwnd, 0x0202, 0, client)  # WM_LBUTTONUP
            else:
                delta = 120 if action == "scroll_up" else -120
                _message(hwnd, 0x020A, (delta & 0xffff) << 16, screen)  # WM_MOUSEWHEEL
