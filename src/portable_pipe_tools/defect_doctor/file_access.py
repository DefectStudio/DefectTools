"""Local, non-recursive selection for one Doctor review. No network calls here."""

from __future__ import annotations

import os
import re
import stat
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from itertools import islice
from pathlib import Path

MAX_ENTRIES = 200
MAX_FILES = 3
_LOG = re.compile(r"\.(?:log|out|err|jsonl)(?:[._-]\d[\d._-]{0,24})?$", re.I)
_TEXT = {".txt", ".md", ".csv", ".json", ".ini", ".xml", ".yaml", ".yml", ".toml"}
_PRIVATE = re.compile(
    r"(?:^|[._ -])(?:credentials?|secrets?|passwords?|passwd|id_rsa|private[-_ ]?key|"
    r"api[-_ ]?key|tokens?|cookies?|wallet|login data|auth|accounts?)(?:$|[._ -])", re.I,
)


class FileProblem(Exception):
    """A safe explanation that never includes a local path or file content."""


@dataclass(frozen=True)
class Entry:
    name: str
    kind: str
    modified: float


@dataclass(frozen=True)
class Folder:
    path: Path
    items: tuple[Entry, ...]
    truncated: bool


def _kind(name):
    if name.startswith(".") or _PRIVATE.search(name):
        return "other"
    if _LOG.search(name):
        return "log"
    return "text" if Path(name).suffix.lower() in _TEXT else "other"


def _priority(item):
    if item.kind == "folder" and item.name.lower() in ("log", "logs", "diagnostics"):
        return 0, 0, item.name.lower()
    rank = {"log": 1, "folder": 2, "text": 3, "other": 4}[item.kind]
    return rank, -item.modified if item.kind == "log" else 0, item.name.lower()


# Hidden/system entries, links, placeholders and offline files are not choices.
_SKIP = (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM |
         stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE |
         0x40000 | 0x400000)  # RECALL_ON_OPEN / RECALL_ON_DATA_ACCESS
_DEVICE = re.compile(r"(?:con|prn|aux|nul|conin\$|conout\$|(?:com|lpt)[0-9¹²³])(?:\..*)?$", re.I)
_INVALID = "Choose a specific folder or file on a local drive without links or cloud placeholders."


def _check_path(path):
    if (not path.is_absolute() or len(path.parts) < 2 or path.anchor.startswith(("\\\\", "//"))
            or (os.name == "nt" and not re.fullmatch("[A-Za-z]:", path.drive))):
        raise FileProblem(_INVALID)
    for part in path.parts[1:]:
        if (not part.isprintable() or part.endswith((" ", ".")) or _DEVICE.fullmatch(part)
                or any(char in part for char in '<>:"|?*')):
            raise FileProblem(_INVALID)


@contextmanager
def _pinned(folder, *, for_file=False):
    """Hold each parent open without delete sharing until the operation finishes."""
    _check_path(folder)
    with _safe_selection(), ExitStack() as stack:
        if os.name == "nt":
            from .win32_files import fixed_drive, open_local
            if not fixed_drive(folder.anchor):
                raise FileProblem(_INVALID)
        current = Path(folder.anchor)
        for part in folder.parts[1:-1] if for_file else folder.parts[1:]:
            current = current / part
            if os.name == "nt":
                stack.enter_context(open_local(current, directory=True))
            elif not stat.S_ISDIR(current.lstat().st_mode):
                raise FileProblem(_INVALID)
        yield


@contextmanager
def _safe_selection():
    try:
        yield
    except OSError:
        raise FileProblem("This location is unavailable. Choose another local folder or file.") from None


def list_folder(path: Path) -> Folder:
    """List one bounded directory. Do not open a child to decide what it is."""
    items = []
    truncated = False
    with _pinned(path), os.scandir(path) as entries:
        for index, entry in enumerate(islice(entries, MAX_ENTRIES + 1)):
            if index == MAX_ENTRIES:
                truncated = True
                break
            if (not entry.name.isprintable() or entry.name.startswith(".")
                    or _PRIVATE.search(entry.name)):
                continue
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            if getattr(info, "st_file_attributes", 0) & _SKIP:
                continue
            if stat.S_ISDIR(info.st_mode):
                kind = "folder"
            elif stat.S_ISREG(info.st_mode):
                kind = _kind(entry.name)
            else:
                continue
            items.append(Entry(entry.name, kind, info.st_mtime))
    return Folder(path, tuple(sorted(items, key=_priority)), truncated)


MAX_TEXT = 12_000
MAX_READ = 64 * 1024
_NOT_TEXT = "Choose a non-empty UTF-8 or UTF-16 text file. Binary files aren’t supported."


@dataclass(frozen=True)
class Preview:
    kind: str
    text: str
    count: int
    truncated: bool
    redacted: bool = False
    sources: tuple[str, ...] = ()


# A local first pass. Automatic Anchorpoint reviews apply a second filter.
_CREDENTIAL = re.compile(
    r"""(?ix)\b(?:authorization|cookie|set-cookie|password|passwd|passphrase|"""
    r"""(?:access|refresh|id|auth|api|session|private|client|secret)[_-]?(?:key|token|secret|id)|"""
    r"""signature|sig|token|secret|pwd|bearer|credential|connectionstring)\b["']?\s*[:= ]"""
)
_INLINE = re.compile(
    r"""(?ix)\b(?:https?|ssh|git|ftp|postgres(?:ql)?|mysql|mongodb)://[^\s<>]+"""
    r"""|[^\s<>@"']{1,96}@[a-z0-9.-]{1,160}"""
    r"""|(?:[a-z]:[\\/]+users[\\/]+|/(?:home|users)/)[^\\/\r\n]+"""
    r"""|\b(?:ddt_|sk-|gh[pousr]_|github_pat_|glpat-|xox[baprs]-|eyJ)[a-z0-9_.=-]{8,}"""
)
_MASK = "[hidden]"


def redact(value: str) -> str:
    """Drop entire credential lines and blocks before excerpting large text."""
    if "PRIVATE KEY-----" in value.upper():
        raise FileProblem("This selection appears to contain a private key. Choose a different log.")
    return "\n".join(_MASK if _CREDENTIAL.search(line) else _INLINE.sub(_MASK, line)
                     for line in value.split("\n"))


def preview_names(folder: Folder) -> Preview:
    lines = []
    length = 0
    for item in folder.items:
        name = item.name + ("/" if item.kind == "folder" else "")
        if length + len(name) + 1 > MAX_TEXT:
            break
        lines.append(name)
        length += len(name) + 1
    if not lines:
        raise FileProblem("This folder has no names to review. Choose a different folder.")
    text = "\n".join(lines)
    cleaned = redact(text)
    clipped = len(cleaned) > MAX_TEXT
    if clipped:
        cleaned = cleaned[:MAX_TEXT].rpartition("\n")[0]
    return Preview("listing", cleaned, cleaned.count("\n") + 1,
                   folder.truncated or len(lines) < len(folder.items) or clipped, cleaned != text)


def _tail(path: Path):
    with _pinned(path, for_file=True):
        if os.name == "nt":
            from .win32_files import read_tail
            return read_tail(path, MAX_READ)
        # Portable development fixtures. The shipping picker runs on Windows.
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise FileProblem(_INVALID)
            start = max(0, info.st_size - MAX_READ)
            return os.pread(fd, 4, 0), os.pread(fd, MAX_READ, start), start
        finally:
            os.close(fd)


def _decode(path):
    header, raw, start = _tail(path)
    if header.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16-le" if header.startswith(b"\xff\xfe") else "utf-16-be"
        if start and start % 2:
            raise FileProblem(_NOT_TEXT)
        raw = raw if start else raw[2:]
    else:
        encoding = "utf-8-sig"
        if start:
            # The cut may fall in the middle of a UTF-8 character.
            offset = 0
            while offset < min(len(raw), 3) and 0x80 <= raw[offset] <= 0xBF:
                offset += 1
            raw = raw[offset:]
    try:
        value = raw.decode(encoding)
    except UnicodeError:
        raise FileProblem(_NOT_TEXT) from None
    value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    # Remove common terminal colour codes and invisible formatting before
    # redaction. Keep rejecting other escapes, bidi controls and binary data.
    value = re.sub(r"\x1b\[[0-9;:]{0,48}m", "", value)
    value = value.translate({0xA0: " ", 0x202F: " ", 0x200B: None, 0xFEFF: None})
    if start:
        # Never include a leading fragment of an unknown assignment or token.
        value = value.partition("\n")[2]
    if not value.strip() or any(ch != "\n" and not ch.isprintable() for ch in value):
        raise FileProblem(_NOT_TEXT)
    return value, bool(start)


def preview_files(paths) -> Preview:
    paths = tuple(Path(item) for item in paths)
    if not 1 <= len(paths) <= MAX_FILES or len(set(paths)) != len(paths):
        raise FileProblem("Choose between one and three different text files.")
    for path in paths:
        _check_path(path)
        if _kind(path.name) not in ("text", "log"):
            raise FileProblem("Choose a log or supported text file without private account data.")
    pieces = []
    truncated = False
    redacted = False
    budget = MAX_TEXT // len(paths) - 32
    for index, path in enumerate(paths, 1):
        original, clipped = _decode(path)
        value = redact(original)
        redacted |= value != original
        if len(value) > budget:
            value = value[-budget:].partition("\n")[2]
            clipped = True
        if not value.strip():
            raise FileProblem("The last log line is too long. Choose a shorter text excerpt.")
        truncated |= clipped
        pieces.append((f"--- File {index} ---\n" if len(paths) > 1 else "") + value)
    return Preview("excerpt", "\n\n".join(pieces), len(paths), truncated, redacted,
                   tuple(path.name for path in paths))
