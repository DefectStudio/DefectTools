"""Pin a local directory chain and read only the approved, non-link disk file."""

import ctypes as c
import os
import stat
from contextlib import contextmanager
from ctypes import wintypes as w

from .file_access import FileProblem, _INVALID, _SKIP


class _Info(c.Structure):
    _fields_ = [
        ("attributes", w.DWORD), ("created", w.FILETIME), ("accessed", w.FILETIME),
        ("written", w.FILETIME), ("volume", w.DWORD), ("size_hi", w.DWORD),
        ("size_lo", w.DWORD), ("links", w.DWORD), ("index_hi", w.DWORD), ("index_lo", w.DWORD),
    ]


_kernel = c.WinDLL("kernel32", use_last_error=True)


def _bind(name, result, *args):
    fn = getattr(_kernel, name)
    fn.argtypes, fn.restype = args, result
    return fn


_drive_type = _bind("GetDriveTypeW", w.UINT, w.LPCWSTR)
_device = _bind("QueryDosDeviceW", w.DWORD, w.LPCWSTR, w.LPWSTR, w.DWORD)
_create = _bind("CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
_type = _bind("GetFileType", w.DWORD, w.HANDLE)
_info = _bind("GetFileInformationByHandle", w.BOOL, w.HANDLE, c.POINTER(_Info))
_close = _bind("CloseHandle", w.BOOL, w.HANDLE)


def fixed_drive(root):
    device = c.create_unicode_buffer(1024)
    # Exclude UNC, mapped shares and substituted drives before walking any component.
    return (bool(_device(root[:2], device, len(device)))
            and device.value.lower().startswith("\\device\\harddiskvolume")
            and _drive_type(root) == 3)


@contextmanager
def open_local(path, *, directory):
    # AppData itself is hidden. It may be an ancestor, but hidden files and
    # reparse points (including junctions) must never be read.
    skip = _SKIP & ~stat.FILE_ATTRIBUTE_HIDDEN if directory else _SKIP
    if os.lstat(path).st_file_attributes & skip:
        raise FileProblem(_INVALID)
    flags = 0x00200000  # FILE_FLAG_OPEN_REPARSE_POINT
    if directory:
        flags |= 0x02000000  # FILE_FLAG_BACKUP_SEMANTICS
    # Read attributes on parents, generic read on the leaf. Permit log writers.
    handle = _create(str(path), 0x80 if directory else 0x80000000, 3, None, 3, flags, None)
    if handle == w.HANDLE(-1).value:
        raise FileProblem("Windows could not open this selection. Check access or choose a different item.")
    try:
        info = _Info()
        if (_type(handle) != 1 or not _info(handle, c.byref(info)) or info.attributes & skip
                or bool(info.attributes & stat.FILE_ATTRIBUTE_DIRECTORY) != directory
                or (not directory and info.links != 1)):
            raise FileProblem(_INVALID)
        yield handle
    finally:
        _close(handle)


_seek = _bind("SetFilePointerEx", w.BOOL, w.HANDLE, c.c_longlong, c.POINTER(c.c_longlong), w.DWORD)
_size = _bind("GetFileSizeEx", w.BOOL, w.HANDLE, c.POINTER(c.c_longlong))
_read = _bind("ReadFile", w.BOOL, w.HANDLE, w.LPVOID, w.DWORD, c.POINTER(w.DWORD), w.LPVOID)


def read_tail(path, limit):
    """Bound reads to four signature bytes and a short tail of the same handle."""
    with open_local(path, directory=False) as handle:
        def read_at(offset, amount):
            buf, count = c.create_string_buffer(amount), w.DWORD()
            if (not _seek(handle, offset, None, 0)
                    or not _read(handle, buf, amount, c.byref(count), None)):
                raise FileProblem("This log changed or could not be read. Choose it again.")
            return buf.raw[:count.value]

        size = c.c_longlong()
        if not _size(handle, c.byref(size)) or size.value < 0:
            raise FileProblem("Windows could not read the file size.")
        start = max(0, size.value - limit)
        return read_at(0, 4), read_at(start, min(limit, size.value)), start
