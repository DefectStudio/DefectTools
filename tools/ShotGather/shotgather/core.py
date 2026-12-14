"""Filesystem-only gathering. No Unreal, installed Python, or repository imports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
from typing import Callable

SHOT_NAME = re.compile(r"^(?P<sequence>[A-Za-z0-9]{3})_(?P<section>\d{3})_(?P<shot>\d{4,})$")
EXCLUDED_SEQUENCES = {"ZZZ"}
Cancel = Callable[[], bool]
Progress = Callable[[int, int, str], None]


def excluded_sequence(sequence: str, shot_name: str = "") -> bool:
    """Shared by discovery, copy, and publish, including old or bypassed gathers."""
    return (sequence.strip().upper() in EXCLUDED_SEQUENCES or
            shot_name.partition("_")[0].strip().upper() in EXCLUDED_SEQUENCES)


class ManifestError(ValueError):
    pass


class _Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Shot:
    order: int
    sequence: str
    name: str
    active: bool
    output_folder: Path
    manifest_path: Path | None

    @property
    def sort_key(self) -> tuple:
        return self.order, self.sequence.lower(), int(self.name.rsplit("_", 1)[1]), self.name.lower()


@dataclass(frozen=True)
class ShowManifest:
    show_root: Path
    shots: tuple[Shot, ...]
    manifests: tuple[Path, ...]
    warnings: tuple[str, ...] = ()
    bypass_manifests: bool = False

    @property
    def active_count(self) -> int:
        return sum(shot.active for shot in self.shots)


@dataclass(frozen=True)
class GatherEntry:
    shot: Shot
    source: Path | None
    status: str
    size: int = 0
    message: str = ""


@dataclass(frozen=True)
class GatherPlan:
    manifest: ShowManifest
    extension: str
    entries: tuple[GatherEntry, ...]
    warnings: tuple[str, ...] = ()
    scanned: bool = True

    @property
    def bypass_manifests(self) -> bool:
        return self.manifest.bypass_manifests

    @property
    def active_entries(self) -> tuple[GatherEntry, ...]:
        return tuple(entry for entry in self.entries if entry.shot.active
                     and not excluded_sequence(entry.shot.sequence, entry.shot.name))

    @property
    def ready_count(self) -> int:
        return sum(entry.status == "ready" for entry in self.active_entries)

    @property
    def total_bytes(self) -> int:
        return sum(entry.size for entry in self.active_entries if entry.status == "ready")


@dataclass(frozen=True)
class CopiedFile:
    shot: Shot
    source: Path
    destination: Path
    size: int


@dataclass(frozen=True)
class GatherIssue:
    category: str
    shot_name: str
    message: str


@dataclass(frozen=True)
class GatherResult:
    plan: GatherPlan
    output_folder: Path
    copied: tuple[CopiedFile, ...]
    issues: tuple[GatherIssue, ...]
    cancelled: bool
    report_path: Path | None


def normalize_extension(extension: str) -> str:
    extension = str(extension).strip().lower().lstrip(".")
    if extension not in {"mp4", "mov"}:
        raise ValueError("Choose MP4 or MOV.")
    return extension


def discover_shows(root: str | Path) -> tuple[Path, ...]:
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Dropbox root does not exist: {root}")
    return tuple(sorted(
        (folder for folder in root.iterdir()
         if folder.is_dir() and not folder.name.startswith(".") and (folder / "sequences").is_dir()),
        key=lambda folder: folder.name.casefold(),
    ))


def _integer(value: object, location: str) -> int:
    if isinstance(value, bool) or not re.fullmatch(r"\d+", str(value).strip()):
        raise ManifestError(f"{location}: order must be a nonnegative integer, got {value!r}.")
    return int(str(value).strip())


def _boolean(value: object, location: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, str)):
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "on", "active"}:
            return True
        if text in {"0", "false", "no", "off", "inactive", ""}:
            return False
    raise ManifestError(f"{location}: invalid active status {value!r}.")


def _load_all_shot_folders(show_root: Path, sequences_root: Path) -> ShowManifest:
    """Discover actual shot folders without opening or trusting any manifest."""
    discovered: list[tuple[str, int, int, str, Path]] = []
    for sequence_folder in sequences_root.iterdir():
        sequence = sequence_folder.name.upper()
        if excluded_sequence(sequence) or not sequence_folder.is_dir() or not re.fullmatch(r"[A-Z0-9]{3}", sequence):
            continue
        for shot_folder in sequence_folder.iterdir():
            if not shot_folder.is_dir():
                continue
            match = SHOT_NAME.fullmatch(shot_folder.name)
            if match is None or match["sequence"].upper() != sequence:
                continue
            discovered.append((sequence, int(match["section"]), int(match["shot"]),
                               shot_folder.name.upper(), shot_folder))
    discovered.sort(key=lambda row: (row[0].casefold(), row[1], row[2], row[3].casefold()))
    # These numbers only establish stable discovery order. Bypass never uses
    # them for output filenames or claims they came from a manifest.
    shots = tuple(
        Shot(index, sequence, name, True, folder / "lite" / "unreal" / "_output", None)
        for index, (sequence, _section, _shot, name, folder) in enumerate(discovered, 1)
    )
    return ShowManifest(show_root, shots, (), (), True)


def load_show(show_root: str | Path, *, bypass_manifests: bool = False) -> ShowManifest:
    show_root = Path(show_root).expanduser().resolve()
    sequences_root = show_root / "sequences"
    if not sequences_root.is_dir():
        raise ManifestError(f"Show has no sequences folder: {show_root}")
    if bypass_manifests:
        return _load_all_shot_folders(show_root, sequences_root)
    shots: list[Shot] = []
    manifests: list[Path] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for folder in sorted(sequences_root.iterdir(), key=lambda path: path.name.casefold()):
        sequence = folder.name.upper()
        if not folder.is_dir() or not re.fullmatch(r"[A-Z0-9]{3}", sequence):
            continue
        if excluded_sequence(sequence):
            continue
        # Import proposals ending in _updated.json must never become live input.
        canonical = f"{sequence.lower()}_sequence_shots_manifest.json"
        matches = [path for path in folder.iterdir() if path.is_file() and path.name.lower() == canonical]
        if not matches:
            warnings.append(f"{sequence}: no {canonical}; sequence was not included.")
            continue
        if len(matches) != 1:
            raise ManifestError(f"Multiple canonical manifests in {folder}")
        manifest_path = matches[0]
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ManifestError(f"Cannot read {manifest_path}: {error}") from error
        if not isinstance(data, dict) or not isinstance(data.get("shots"), list):
            raise ManifestError(f"{manifest_path}: expected an object containing a shots list.")
        if data.get("manifest_type", "sequence_shots_manifest") != "sequence_shots_manifest":
            raise ManifestError(f"{manifest_path}: incorrect manifest_type.")
        if str(data.get("sequence_name", sequence)).upper() != sequence:
            raise ManifestError(f"{manifest_path}: sequence_name differs from its sequence folder.")
        for index, row in enumerate(data["shots"], 1):
            location = f"{manifest_path.name}, row {index}"
            if not isinstance(row, dict):
                raise ManifestError(f"{location}: shot must be an object.")
            name = str(row.get("shot_name", "")).strip().upper()
            match = SHOT_NAME.fullmatch(name)
            if not match or match["sequence"].upper() != sequence:
                raise ManifestError(f"{location}: invalid full shot name {name!r} for {sequence}.")
            if name in seen:
                raise ManifestError(f"{location}: duplicate shot {name}.")
            seen.add(name)
            order = _integer(row.get("order"), location)
            if "is_active" not in row and "is_active_value" not in row:
                raise ManifestError(f"{location}: missing active status for {name}.")
            active = _boolean(row.get("is_active", row.get("is_active_value")), location)
            if "is_active" in row and "is_active_value" in row:
                if active != _boolean(row["is_active_value"], location):
                    raise ManifestError(f"{location}: conflicting active fields for {name}.")
            # Use the selected root, never another machine's absolute paths from JSON.
            output_folder = folder / name / "lite" / "unreal" / "_output"
            shots.append(Shot(order, sequence, name, active, output_folder, manifest_path))
        manifests.append(manifest_path)
    if not manifests:
        raise ManifestError(f"No sequence shot manifests found under {sequences_root}")
    shots.sort(key=lambda shot: shot.sort_key)
    order_groups: dict[int, list[str]] = {}
    for shot in shots:
        if shot.active:
            order_groups.setdefault(shot.order, []).append(shot.name)
    for order, names in order_groups.items():
        if len(names) > 1:
            warnings.append(f"Active order {order} is shared by {', '.join(names)}; ties sort by sequence and shot name.")
    return ShowManifest(show_root, tuple(shots), tuple(manifests), tuple(warnings))


def _scan_one(shot: Shot, extension: str) -> GatherEntry:
    if not shot.active:
        return GatherEntry(shot, None, "inactive")
    if not shot.output_folder.is_dir():
        return GatherEntry(shot, None, "missing_folder", message=f"Output folder missing: {shot.output_folder}")
    candidates: list[tuple[int, str, Path, int]] = []
    try:
        for path in shot.output_folder.iterdir():
            if path.suffix.lower() != f".{extension}" or "beauty" not in path.name.lower() or not path.is_file():
                continue
            stat = path.stat()
            candidates.append((stat.st_mtime_ns, path.name.casefold(), path, stat.st_size))
    except OSError as error:
        return GatherEntry(shot, None, "error", message=f"Cannot scan {shot.output_folder}: {error}")
    if not candidates:
        return GatherEntry(shot, None, "missing_media", message=f"No beauty {extension.upper()} in {shot.output_folder}")
    _, _, source, size = max(candidates)
    return GatherEntry(shot, source, "ready", size)


def prepare_plan(manifest: ShowManifest, extension: str = "mp4") -> GatherPlan:
    """Build the shot list without touching any shot's render folder or files."""
    extension = "mp4" if manifest.bypass_manifests else normalize_extension(extension)
    entries = tuple(
        GatherEntry(shot, None, "unscanned" if shot.active else "inactive")
        for shot in manifest.shots
    )
    return GatherPlan(manifest, extension, entries, manifest.warnings, scanned=False)


def scan_renders(manifest: ShowManifest, extension: str = "mp4", *,
                 cancel: Cancel | None = None, progress: Progress | None = None) -> GatherPlan:
    extension = "mp4" if manifest.bypass_manifests else normalize_extension(extension)
    entries: list[GatherEntry] = []
    total = manifest.active_count
    current = 0
    for shot in manifest.shots:
        if cancel and cancel():
            raise _Cancelled("Render scan cancelled.")
        entry = _scan_one(shot, extension)
        entries.append(entry)
        if shot.active:
            current += 1
            if progress:
                progress(current, total, shot.name)
    return GatherPlan(manifest, extension, tuple(entries), manifest.warnings)


def _destination_candidates(folder: Path, filename: str, shot: Shot):
    yield folder / filename
    yield folder / f"{shot.sequence}_{shot.name}_{filename}"
    source_name = Path(filename)
    index = 2
    while True:
        yield folder / f"{shot.sequence}_{shot.name}_{source_name.stem}_{index}{source_name.suffix}"
        index += 1


def _copy_exclusive(source: Path, folder: Path, filename: str, shot: Shot,
                    cancel: Cancel | None, *, preserve_filename: bool = False) -> Path:
    # Exclusive creation also protects two gather processes using the same minute.
    destinations = (folder / filename,) if preserve_filename else _destination_candidates(folder, filename, shot)
    for destination in destinations:
        try:
            output = destination.open("xb")
        except FileExistsError:
            if preserve_filename:
                raise FileExistsError(
                    f"Filename collision: {filename}. Skipped this shot to keep the original filename and existing copy."
                ) from None
            continue
        try:
            with output, source.open("rb") as input_file:
                while True:
                    if cancel and cancel():
                        raise _Cancelled("Gather cancelled.")
                    chunk = input_file.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
            shutil.copystat(source, destination)
            return destination
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    raise RuntimeError("Could not choose a destination filename.")


def _write_report(folder: Path, payload: dict) -> Path:
    index = 1
    while True:
        name = "_ShotGather_report.json" if index == 1 else f"_ShotGather_report_{index:03d}.json"
        path = folder / name
        try:
            with path.open("x", encoding="utf-8") as stream:
                json.dump(payload, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
            return path
        except FileExistsError:
            index += 1


def _create_output_folder(base: Path, *, fresh: bool) -> Path:
    if not fresh:
        base.mkdir(parents=True, exist_ok=True)
        return base
    index = 1
    while True:
        folder = base if index == 1 else base.with_name(f"{base.name}_{index:02d}")
        try:
            folder.mkdir(parents=True, exist_ok=False)
            return folder
        except FileExistsError:
            index += 1


def gather(plan: GatherPlan, *, cancel: Cancel | None = None,
           progress: Progress | None = None, now: datetime | None = None,
           write_report: bool = False) -> GatherResult:
    extension = "mp4" if plan.bypass_manifests else normalize_extension(plan.extension)
    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M")
    output_folder = plan.manifest.show_root / "sequences" / "_output" / f"{timestamp}_hero{extension.upper()}s"
    if cancel and cancel():
        return GatherResult(plan, output_folder, (), (), True, None)
    output_folder = _create_output_folder(output_folder, fresh=plan.bypass_manifests)
    copied: list[CopiedFile] = []
    issues: list[GatherIssue] = []
    cancelled = False
    active = plan.active_entries
    for index, old_entry in enumerate(active, 1):
        if cancel and cancel():
            cancelled = True
            break
        # Match the widget: select the latest file when each shot is processed.
        entry = _scan_one(old_entry.shot, extension)
        if entry.source is None:
            issues.append(GatherIssue(entry.status, entry.shot.name, entry.message))
        else:
            filename = entry.source.name if plan.bypass_manifests else f"{entry.shot.order:03d}_{entry.source.name}"
            try:
                destination = _copy_exclusive(entry.source, output_folder, filename, entry.shot, cancel,
                                              preserve_filename=plan.bypass_manifests)
                copied.append(CopiedFile(entry.shot, entry.source, destination, destination.stat().st_size))
            except _Cancelled:
                cancelled = True
                break
            except FileExistsError as error:
                issues.append(GatherIssue("filename_collision", entry.shot.name, str(error)))
            except OSError as error:
                issues.append(GatherIssue("copy_failed", entry.shot.name, str(error)))
        if progress:
            progress(index, len(active), entry.shot.name)
    payload = {
        "tool": "ShotGather", "show": plan.manifest.show_root.name, "format": extension,
        "mode": "all_shots" if plan.bypass_manifests else "manifest",
        "generated_local": (now or datetime.now()).isoformat(),
        "manifest_paths": [str(path) for path in plan.manifest.manifests],
        "active_shot_count": None if plan.bypass_manifests else len(active),
        "included_shot_count": len(active), "copied_count": len(copied), "cancelled": cancelled,
        "warnings": list(plan.warnings),
        "copied": [{"shot": item.shot.name, "order": None if plan.bypass_manifests else item.shot.order,
                    "source": str(item.source),
                    "destination": str(item.destination), "bytes": item.size} for item in copied],
        "issues": [{"category": issue.category, "shot": issue.shot_name, "message": issue.message} for issue in issues],
    }
    report_path = None
    if write_report:
        try:
            report_path = _write_report(output_folder, payload)
        except OSError as error:
            issues.append(GatherIssue("report_failed", "", str(error)))
    return GatherResult(plan, output_folder, tuple(copied), tuple(issues), cancelled, report_path)


def plan_summary(plan: GatherPlan) -> dict:
    return {
        "show": plan.manifest.show_root.name, "show_root": str(plan.manifest.show_root),
        "format": plan.extension,
        "sequences": len({shot.sequence for shot in plan.manifest.shots}) if plan.bypass_manifests else len(plan.manifest.manifests),
        "mode": "all_shots" if plan.bypass_manifests else "manifest",
        "shots": len(plan.manifest.shots),
        "active": None if plan.bypass_manifests else len(plan.active_entries),
        "included": len(plan.active_entries),
        "scanned": plan.scanned,
        "ready": plan.ready_count if plan.scanned else None,
        "missing": len(plan.active_entries) - plan.ready_count if plan.scanned else None,
        "bytes": plan.total_bytes if plan.scanned else None, "warnings": list(plan.warnings),
        "entries": [{"order": None if plan.bypass_manifests else item.shot.order,
                     "sequence": item.shot.sequence, "shot": item.shot.name,
                     "active": None if plan.bypass_manifests else item.shot.active, "status": item.status,
                     "source": str(item.source) if item.source else None, "message": item.message}
                    for item in plan.entries],
    }
