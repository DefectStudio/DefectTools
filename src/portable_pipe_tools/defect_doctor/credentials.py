"""Store the portal key under the current Windows account using DPAPI."""

from __future__ import annotations

import ctypes
import json
import os
import sys
import tempfile
from ctypes import wintypes
from pathlib import Path

from .portal import validate_portal_url, TOKEN_PATTERN


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _dpapi(data: bytes, *, protect: bool) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("Saved desktop credentials require Windows.")
    source_buffer = ctypes.create_string_buffer(data)
    source = _DataBlob(len(data), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_byte)))
    result = _DataBlob()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    if protect:
        function = crypt32.CryptProtectData
        function.argtypes = [ctypes.POINTER(_DataBlob), ctypes.c_wchar_p, ctypes.POINTER(_DataBlob),
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob)]
        function.restype = wintypes.BOOL
        success = function(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(result))
    else:
        function = crypt32.CryptUnprotectData
        function.argtypes = [ctypes.POINTER(_DataBlob), ctypes.POINTER(ctypes.c_wchar_p), ctypes.POINTER(_DataBlob),
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob)]
        function.restype = wintypes.BOOL
        success = function(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(result))
    if not success:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(ctypes.cast(result.pbData, ctypes.c_void_p))


def connection_path(data_dir: Path) -> Path:
    return Path(data_dir) / "portal-connection.bin"


def save_connection(data_dir: Path, portal_url: str, token: str) -> None:
    portal_url = validate_portal_url(portal_url)
    if not TOKEN_PATTERN.fullmatch(token):
        raise ValueError("The desktop key is not valid.")
    path = connection_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    plaintext = json.dumps({"portal_url": portal_url, "token": token}).encode("utf-8")
    protected = _dpapi(plaintext, protect=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".portal-connection-", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            file.write(protected)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def load_connection(data_dir: Path) -> tuple[str, str] | None:
    try:
        protected = connection_path(data_dir).read_bytes()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError("The saved portal connection could not be opened. Connect again.") from exc
    try:
        value = json.loads(_dpapi(protected, protect=False))
        portal_url = validate_portal_url(value["portal_url"])
        token = value["token"]
        if not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token):
            raise ValueError
        return portal_url, token
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as exc:
        raise ValueError("The saved portal connection could not be opened. Connect again.") from exc


def delete_connection(data_dir: Path) -> None:
    connection_path(data_dir).unlink(missing_ok=True)
