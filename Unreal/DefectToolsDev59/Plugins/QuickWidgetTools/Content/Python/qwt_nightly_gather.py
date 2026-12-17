"""Local copy receipts for the Rendering Tool. Shot state stays in Unreal."""

import json
import os
from pathlib import Path
import re
import stat
import tempfile


RECEIPT_NAME = "QuickWidgetToolsLastGatherMP4.json"
_FIELDS = {"sequence", "shot", "path", "size", "mtime_ns"}


def _retry(sequence):
    return f"Run Gather Seq MP4 for {sequence} first." if sequence else "Run Gather Show MP4 first."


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


def save(receipt, show, folder, rows, sequence=None):
    """Replace on the same volume only after flushing the entire successful batch."""
    receipt.parent.mkdir(parents=True, exist_ok=True)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=receipt.parent,
                                        prefix=receipt.name + ".", delete=False) as handle:
            pending = Path(handle.name)
            batch = dict(show=show, folder=str(Path(folder).absolute()), rows=rows)
            if sequence is not None:
                batch["sequence"] = sequence
            json.dump(batch, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(pending, receipt)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def read(receipt, show, sequence=None):
    retry = _retry(sequence)
    try:
        data = json.loads(receipt.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(retry) from None
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read the last gather. {retry}") from exc
    fields = {"show", "folder", "rows"}
    if sequence is not None:
        fields.add("sequence")
    if (not isinstance(data, dict) or set(data) != fields or data.get("sequence") != sequence
            or data["show"] != show or not isinstance(data["folder"], str)
            or not isinstance(data["rows"], list) or not data["rows"]):
        raise ValueError(f"No valid MP4 gather for {show}. {retry}")
    return data


def checked_rows(data, output_root, sequence=None, *, verify_files=True):
    """Check exact receipt entries only. Dailies validates scope without accessing media."""
    retry = _retry(sequence)
    root = Path(output_root).absolute()
    destination = root / sequence if sequence else root
    folder = Path(data["folder"])
    if (data.get("sequence") != sequence or folder.parent != destination / "_output"
            or not re.fullmatch(r"[0-9]{8}_[0-9]{4}_heroMP4s(?:_[0-9]+)?", folder.name)):
        raise ValueError(f"The gather does not belong to this project's output path. {retry}")
    if verify_files:
        try:
            expected = root.resolve(strict=True) / folder.relative_to(root)
            if not folder.is_dir() or folder.resolve(strict=True) != expected:
                raise ValueError(f"MP4 gather folder is missing or redirected. {retry}")
        except OSError as exc:
            raise ValueError(f"Cannot access the MP4 gather folder. {retry}") from exc

    shots, paths = set(), set()
    for row in data["rows"]:
        if (not isinstance(row, dict) or set(row) != _FIELDS
                or any(not isinstance(row[k], str) for k in ("path", "sequence", "shot"))
                or type(row["size"]) is not int or row["size"] <= 0 or type(row["mtime_ns"]) is not int):
            raise ValueError(f"Invalid MP4 receipt. {retry}")
        shot, row_sequence = row["shot"].upper(), row["sequence"].upper()
        path = Path(row["path"])
        if (not re.fullmatch(r"[A-Z0-9]{3}_[0-9]{3}_[0-9]{4,}", shot)
                or shot.split("_", 1)[0] != row_sequence or row_sequence == "ZZZ"
                or (sequence is not None and row_sequence != sequence)
                or path.parent != folder or path.suffix.lower() != ".mp4"
                or "beauty" not in path.name.lower() or ":" in path.name):
            raise ValueError(f"Unexpected MP4 entry for {shot}. {retry}")
        if shot in shots or path in paths:
            raise ValueError(f"Duplicate shot or MP4 in the gather for {shot}. {retry}")
        shots.add(shot)
        paths.add(path)
        if not verify_files:
            continue
        try:
            if copied_file(row["sequence"], row["shot"], path) != row:
                raise ValueError("File changed")
        except (OSError, ValueError) as exc:
            raise ValueError(f"Gathered MP4 missing or changed for {shot}. {retry}") from exc
    return data["rows"]
