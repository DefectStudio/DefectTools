"""Local copy receipts for the Rendering Tool. Shot state stays in Unreal."""

import json
import os
from pathlib import Path
import re
import stat
import tempfile


RECEIPT_NAME = "QuickWidgetToolsLastGatherMP4.json"
_FIELDS = {"sequence", "shot", "path", "size", "mtime_ns"}
_RETRY = "Run Gather Show MP4 first."


def new_folder(output, name):
    """An entire gather gets a fresh folder and a stable Nightly identity."""
    output = Path(output)
    if output.resolve(strict=True) != output.parent.resolve(strict=True) / "_output":
        raise ValueError("The _output folder is redirected outside the configured output path.")
    index = 1
    while True:
        folder = output / (name if index == 1 else f"{name}_{index:02d}")
        try:
            folder.mkdir()
            return str(folder)
        except FileExistsError:
            index += 1


def copied_file(sequence, shot, destination):
    path = Path(destination).absolute()
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
        raise ValueError(f"Empty or invalid MP4 for {shot}: {path.name}")
    return dict(sequence=sequence, shot=shot, path=str(path),
                size=info.st_size, mtime_ns=info.st_mtime_ns)


def save(receipt, show, folder, rows):
    """Replace on the same volume only after flushing the entire successful batch."""
    receipt.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=receipt.parent,
                                        prefix=receipt.name + ".", delete=False) as handle:
            pending = Path(handle.name)
            json.dump(dict(show=show, folder=str(Path(folder).absolute()), rows=rows), handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(pending, receipt)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def read(receipt, show):
    try:
        data = json.loads(receipt.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(_RETRY) from None
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read the last gather. {_RETRY}") from exc
    if (not isinstance(data, dict) or set(data) != {"show", "folder", "rows"}
            or data["show"] != show or not isinstance(data["folder"], str)
            or not isinstance(data["rows"], list) or not data["rows"]):
        raise ValueError(f"No valid MP4 gather for {show}. {_RETRY}")
    return data


def checked_rows(data, output_root):
    """Check exact receipt entries only. Never enumerate a previous dump folder."""
    output_root = Path(output_root).absolute()
    folder = Path(data["folder"])
    if (folder.parent != output_root / "_output"
            or not re.fullmatch(r"[0-9]{8}_[0-9]{4}_heroMP4s(?:_[0-9]+)?", folder.name)):
        raise ValueError(f"The gather does not belong to this project's output path. {_RETRY}")
    try:
        expected = output_root.resolve(strict=True) / "_output" / folder.name
        if not folder.is_dir() or folder.resolve(strict=True) != expected:
            raise ValueError(f"MP4 gather folder is missing or redirected. {_RETRY}")
    except OSError as exc:
        raise ValueError(f"Cannot access the MP4 gather folder. {_RETRY}") from exc

    shots, paths = set(), set()
    for row in data["rows"]:
        if (not isinstance(row, dict) or set(row) != _FIELDS
                or any(not isinstance(row[k], str) for k in ("path", "sequence", "shot"))
                or type(row["size"]) is not int or type(row["mtime_ns"]) is not int):
            raise ValueError(f"Invalid MP4 receipt. {_RETRY}")
        shot, sequence = row["shot"].upper(), row["sequence"].upper()
        path = Path(row["path"])
        if (not re.fullmatch(r"[A-Z0-9]{3}_[0-9]{3}_[0-9]{4,}", shot)
                or shot.split("_", 1)[0] != sequence or sequence == "ZZZ"
                or path.parent != folder or path.suffix.lower() != ".mp4"
                or "beauty" not in path.name.lower() or ":" in path.name):
            raise ValueError(f"Unexpected MP4 entry for {shot}. {_RETRY}")
        if shot in shots or path in paths:
            raise ValueError(f"Duplicate shot or MP4 in the gather for {shot}. {_RETRY}")
        shots.add(shot)
        paths.add(path)
        try:
            if copied_file(row["sequence"], row["shot"], path) != row:
                raise ValueError("File changed")
        except (OSError, ValueError) as exc:
            raise ValueError(f"Gathered MP4 missing or changed for {shot}. {_RETRY}") from exc
    return data["rows"]
