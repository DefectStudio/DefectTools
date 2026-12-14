"""Build an immutable publish plan from a successful ShotGather MP4 copy."""

from pathlib import Path

from .core import excluded_sequence


def request_for(result):
    """Use only files in the copy receipt, never a glob or the current UI selection."""
    if not result or result.cancelled or not result.copied:
        raise ValueError("Gather the show as MP4 before publishing.")
    if result.plan.extension.lower().lstrip(".") != "mp4":
        raise ValueError("Publish to Ftrack requires a Gather Show MP4 result.")
    manifest = result.plan.manifest
    folder = Path(result.output_folder).resolve(strict=True)
    rows = []
    seen = set()
    for item in result.copied:
        if excluded_sequence(item.shot.sequence, item.shot.name):
            continue
        path = item.destination.resolve(strict=True)
        if path.parent != folder or path.suffix.casefold() != ".mp4" or not path.is_file():
            raise ValueError(f"Invalid gathered MP4: {path.name}")
        stat = path.stat()
        if stat.st_size != item.size or not stat.st_size:
            raise ValueError(f"Gathered MP4 has changed or is empty: {path.name}")
        shot = item.shot
        key = (shot.sequence.casefold(), shot.name.casefold())
        if key in seen:
            raise ValueError(f"Multiple MP4s were gathered for {shot.sequence} / {shot.name}.")
        seen.add(key)
        rows.append({
            "sequence": shot.sequence, "shot": shot.name,
            "order": None if manifest.bypass_manifests else shot.order,
            "path": str(path), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns,
        })
    if not rows:
        raise ValueError("No eligible MP4s. ZZZ is excluded from all publishes and reviews.")
    return {
        "show": manifest.show_root.name, "folder": str(folder),
        "rows": rows, "issues": len(result.issues),
    }


def run(action, request, progress, cancel):
    from . import ftrack_bridge

    return ftrack_bridge.run(dict(request, action=action), progress, cancel)
