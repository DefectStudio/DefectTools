"""Prepare a reviewable, verified server copy without replacing artist media."""

import hashlib
import json
import math
import shutil
import subprocess
import tempfile
import time
from fractions import Fraction
from pathlib import Path

from .core import excluded_sequence

_REVIEW = "ftrackreview-mp4"
_HASH = "shotgather_sha256"


def check_tools():
    missing = [name for name in ("ffprobe", "ffmpeg") if not shutil.which(name)]
    if missing:
        raise RuntimeError(f"Nightly publishing needs {', '.join(missing)} on PATH.")


def _run(*args):
    try:
        return subprocess.run(args, check=True, timeout=180, capture_output=True,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.decode("utf8", "replace").strip()[-500:]
        raise RuntimeError(f"{args[0]} failed: {message}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{args[0]} timed out reading the gathered MP4.") from exc


def _source(row):
    path = Path(row["path"])
    stat = path.stat()
    if not path.is_file() or path.suffix.lower() != ".mp4" or stat.st_size <= 0:
        raise ValueError(f"Expected a non-empty MP4: {path.name}")
    if stat.st_size != row["size"] or stat.st_mtime_ns != row["mtime_ns"]:
        raise ValueError(f"{path.name} changed since gathering. Gather again before retrying.")
    return path


def _digest(chunks):
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update(chunk)
    return digest.hexdigest()


def _sha256(row):
    with _source(row).open("rb") as stream:
        return _digest(iter(lambda: stream.read(1024 * 1024), b""))


def probe(row):
    path = _source(row)
    raw = _run("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=codec_name,pix_fmt,width,height,avg_frame_rate,r_frame_rate,nb_frames",
               "-of", "json", str(path))
    try:
        stream = json.loads(raw)["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        rate = stream.get("avg_frame_rate")
        fps = float(Fraction(stream["r_frame_rate"] if rate in (None, "N/A", "0/0") else rate))
        frames = int(stream["nb_frames"])
        if min(width, height, frames, fps) <= 0 or not math.isfinite(fps):
            raise ValueError
    except (KeyError, IndexError, ValueError, TypeError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError(f"Cannot determine video dimensions, frame count and rate for {path.name}.") from exc
    if stream.get("codec_name") != "h264" or stream.get("pix_fmt") not in ("yuv420p", "yuvj420p"):
        raise ValueError(f"{path.name} must be H.264 8-bit 4:2:0 for direct browser review.")
    return {"sha256": _sha256(row),
            "ftr_meta": {"frameIn": 0, "frameOut": frames - 1, "frameRate": fps,
                         "width": width, "height": height}}


def _thumbnail(path, meta, out):
    seconds = 0.4 * meta["frameOut"] / meta["frameRate"]
    _run("ffmpeg", "-v", "error", "-nostdin", "-ss", str(seconds), "-threads", "2",
         "-i", str(path), "-map", "0:v:0", "-frames:v", "1", "-vf", "scale=480:-2",
         "-threads", "2", str(out))
    if not out.is_file() or not out.stat().st_size:
        raise ValueError(f"Could not extract a thumbnail for {path.name}.")


def _review_components(version):
    return [c for c in version["components"] if c["name"] == _REVIEW]


def _is_server_media(component, row):
    return int(component["size"] or 0) == row["size"] and any(
        link["location"]["name"] == "ftrack.server" for link in component["component_locations"])


def verified(version, row):
    if (version is None or not version["is_published"] or not version["thumbnail_id"]
            or version["comment"] != row["comment"]):
        return False
    components = _review_components(version)
    if len(components) != 1 or not _is_server_media(components[0], row):
        return False
    recorded = components[0]["metadata"].get(_HASH)
    return not recorded or recorded == ((row.get("media") or {}).get("sha256") or _sha256(row))


def _download_matches(server, component, digest):
    import requests

    for delay in (0, 1, 3):
        if delay:
            time.sleep(delay)
        try:
            with requests.get(server.get_url(component), stream=True, timeout=(15, 60)) as response:
                if response.status_code == 200 and _digest(response.iter_content(1024 * 1024)) == digest:
                    return
        except requests.RequestException:
            pass
    raise RuntimeError("The server copy of the review MP4 could not be verified. Retry this batch.")


def _validate_target(shot, task, asset, version, row, render_type):
    if excluded_sequence(row["sequence"], row["shot"]):
        raise ValueError("ZZZ is excluded from all Nightly publishes.")
    if (shot["name"].casefold() != row["shot"].casefold()
            or task["parent_id"] != shot["id"] or task["name"].casefold() != "nightly"):
        raise ValueError("Nightly task does not match this shot.")
    if asset is not None and (asset["parent"]["id"] != shot["id"]
                              or asset["name"].casefold() != "nightly"
                              or asset["type_id"] != render_type["id"]):
        raise ValueError("Existing Nightly asset must be a Render under this shot.")
    if version is not None and (asset is None or version["asset"]["id"] != asset["id"]
                                or version["task_id"] != task["id"] or version["comment"] != row["comment"]):
        raise ValueError("Version belongs to another Nightly task, asset or gather.")


def publish(session, shot, task, asset, version, row, render_type, wip_id):
    """Stage the upload as unpublished until a server download matches its digest."""
    _validate_target(shot, task, asset, version, row, render_type)
    if verified(version, row):
        return version
    if not wip_id:
        raise ValueError("The show's version workflow needs a WIP status.")
    path = _source(row)
    media = row["media"]
    components = _review_components(version) if version is not None else []
    if len(components) > 1:
        raise ValueError("Multiple Nightly review MP4s on this version. Resolve duplicates before retrying.")
    component = components[0] if components else None
    if component is not None:
        if not _is_server_media(component, row) or component["metadata"].get(_HASH) not in (None, media["sha256"]):
            raise ValueError("This Nightly already contains different or unavailable media. Use a new gather.")
    elif version is not None and version["components"]:
        raise ValueError("Existing Nightly contains unrelated components. Refusing to replace them.")

    from ftrack_api.symbol import SERVER_LOCATION_ID

    server = session.get("Location", SERVER_LOCATION_ID)
    with tempfile.TemporaryDirectory(prefix="shotgather-nightly-") as directory:
        image = Path(directory) / "thumbnail.jpg"
        if version is None or not version["thumbnail_id"]:
            _thumbnail(path, media["ftr_meta"], image)
        if asset is None:
            asset = session.create("Asset", {"name": "Nightly", "parent": shot, "type_id": render_type["id"]})
        if version is None:
            version = session.create("AssetVersion", {
                "asset": asset, "task_id": task["id"], "comment": row["comment"],
                "is_published": False, "status_id": wip_id,
            })
        if component is None:
            component = version.create_component(str(path), data={"name": _REVIEW}, location=server)
        component["metadata"]["ftr_meta"] = json.dumps(media["ftr_meta"])
        if image.exists():
            version.create_thumbnail(str(image))
        session.commit()
    _download_matches(server, component, media["sha256"])
    _source(row)
    component["metadata"][_HASH] = media["sha256"]
    version["is_published"] = True
    session.commit()
    saved = session.query(
        "select id, task_id, asset.id, comment, is_published, thumbnail_id, components.id, "
        "components.name, components.size, components.component_locations.location.name "
        f'from AssetVersion where id is "{version["id"]}"'
    ).one()
    if saved["task_id"] != task["id"] or not verified(saved, row):
        raise RuntimeError("Nightly was saved but the review MP4 or thumbnail could not be confirmed.")
    return saved
