"""Build an internal Ftrack Versions list from one Nightly batch. No media I/O."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import qwt_nightly_list as review
import qwt_nightly_media as media
from qwt_nightly_backend import (
    _OMITTED, _hierarchy, _id, _index, _key, _one, _project, _query_id,
    _comment_start, _sequence_scope, _source_key, _status, _unreal_shots, _warning,
)


_BATCH = re.compile(r"([0-9]{8})_([0-9]{4})_heroMP4s(?:_([0-9]+))?")


@dataclass
class Entry:
    row: dict
    version: object
    component: object

    def identity(self):
        v = self.version
        return [self.row, _id(v), v["version"], v["comment"], _id(v["asset"]),
                _id(v["asset"]["parent"]), v["task_id"], v["thumbnail_id"],
                _id(self.component), self.component["size"]]

    def sort_key(self):
        name = self.row["shot"]
        return self.row["order"], self.row["sequence"], int(name.rsplit("_", 1)[1]), name


def _title(folder, scope):
    match = _BATCH.fullmatch(folder)
    if not match:
        raise ValueError("Expected a timestamped Nightly gather. Check the last MP4 publish.")
    day, time, suffix = match.groups()
    label = f"{scope} - " if scope else ""
    return f"Nightly Review - {label}{day} - {time}" + (f" - {suffix}" if suffix else "")


def _batch(session, pid, request, scope):
    """Use the exact local selection when present. A missing file on disk is irrelevant."""
    marker = _comment_start(scope)
    if request.get("folder") is None:
        # For a workstation without a gather, take the newest published batch.
        # Never fill holes in a review with other nights' versions.
        # Exactly YYYYMMDD_HHMM_ before "heroMP4s". A show lookup must
        # not select a more recent "Nightly | TOR | ..." as its latest batch.
        pattern = marker + "_" * 14 + "heroMP4s% | %"
        found = session.query(
            'select id,comment from AssetVersion '
            f'where project_id is "{pid}" and asset.name is "Nightly" and task.name is "Nightly" '
            f'and is_published is true and comment like "{pattern}" '
            'order by date desc limit 1').all()
        if not found:
            raise ValueError(f"No published Nightly batches for {scope or 'this show'}. Publish first.")
        comment = found[0]["comment"]
        folder, _, filename = comment[len(marker):].partition(" | ")
        if not comment.startswith(marker) or not filename:
            raise ValueError("The latest Nightly is missing its gather reference.")
        return folder, _title(folder, scope), None

    folder = Path(request["folder"])
    title = _title(folder.name, scope)
    expected = {}
    for row in request["rows"]:
        key = _source_key(row)
        if key is None:
            continue
        path = Path(row["path"])
        if (key in expected or path.parent != folder or path.suffix.casefold() != ".mp4"
                or "beauty" not in path.name.casefold() or type(row["size"]) is not int or row["size"] <= 0):
            raise ValueError("Invalid or duplicate MP4 in the last gather. Gather again.")
        expected[key] = (f"{marker}{folder.name} | {path.name}", row["size"])
    if not expected:
        raise ValueError("The last gather contains no eligible MP4s.")
    return folder.name, title, expected


def _versions(session, pid, folder, scope):
    prefix = f"{_comment_start(scope)}{folder} | "
    versions = session.query(
        'select id,version,comment,is_published,thumbnail_id,asset.id,asset.name,asset.type.name,'
        'asset.parent.id,task_id,task.id,task.name,task.parent_id,components.id,components.name,'
        'components.size,components.component_locations.location.name from AssetVersion '
        f'where project_id is "{pid}" and asset.name is "Nightly" and comment like "{prefix}%"').all()
    # LIKE treats underscores as wildcards. Keep the exact marker even for numbered batches.
    return _index((v for v in versions if v["comment"].startswith(prefix)
                   and v["comment"].lower().endswith(".mp4") and v["asset"]["parent"] is not None),
                  lambda v: _id(v["asset"]["parent"]))


def _review_component(version, shot, expected):
    if version is None or not version["is_published"] or not version["thumbnail_id"]:
        return None
    task, asset = version["task"], version["asset"]
    if (task is None or version["task_id"] != _id(task) or task["parent_id"] != _id(shot)
            or _key(task["name"]) != "nightly" or _key(asset["name"]) != "nightly"
            or not asset["type"] or _key(asset["type"]["name"]) != "render"):
        return None
    parts = media._review_components(version)
    if len(parts) != 1 or int(parts[0]["size"] or 0) <= 0:
        return None
    size = expected[1] if expected else int(parts[0]["size"])
    return parts[0] if media._is_server_media(parts[0], {"size": size}) else None


def _select(session, project, source, folder, expected, skipped, cancel, scope):
    groups, shots = _hierarchy(session, project, include_order=False, scope=scope)
    versions = _versions(session, _query_id(project), folder, scope)
    entries = []
    for key, row in sorted(source.items()):
        if cancel():
            break
        sequence, name = key
        if not row["active"]:
            continue
        if expected is not None and key not in expected:
            skipped.append(f"{name} — no MP4 in this gather.")
            continue
        seq = _one(groups[_key(sequence)], f"Sequences / {sequence}", True)
        shot = _one(shots[_id(seq), _key(name)], f"{sequence} / {name}", True) if seq is not None else None
        if shot is None or _key(_status(shot)) in _OMITTED:
            skipped.append(f"{name} — missing or omitted shot in Ftrack.")
            continue
        match = expected[key] if expected is not None else None
        candidates = versions[_id(shot)]
        if match:
            candidates = [v for v in candidates if v["comment"] == match[0]]
        version = _one(candidates, f"{name} Nightly for this gather", True)
        component = _review_component(version, shot, match)
        if component is None:
            skipped.append(f"{name} — no matching published Nightly with review MP4 and thumbnail.")
            continue
        entries.append(Entry(row, version, component))
    return sorted(entries, key=Entry.sort_key)


def _stopped(message="Cancelled before saving the review."):
    return dict(summary=message, details=[], eligible=0, ok=False, cancelled=True)


def execute(session, request, progress, cancel):
    """Only a second, unchanged, explicitly confirmed preview can save."""
    if request["action"] not in ("preview_dailies", "dailies"):
        raise ValueError("Unknown Dailies action.")
    if cancel():
        return _stopped()
    scope = _sequence_scope(request)
    skipped = []
    source = _unreal_shots(request["shots"], skipped)
    progress(0, 3, "Matching published Nightlies to active Unreal shots")
    project = _project(session, request)
    folder, title, expected = _batch(session, _query_id(project), request, scope)
    entries = _select(session, project, source, folder, expected, skipped, cancel, scope)
    if cancel():
        return _stopped()
    warnings = sorted(_warning(w) for w in request.get("warnings", []))
    details = [f'{e.row["order"]}  {e.row["shot"]}  Nightly v{e.version["version"]}' for e in entries]
    details += skipped + warnings
    if not entries:
        button = f"Publish Seq Ftrack for {scope}" if scope else "Publish Show Ftrack"
        return dict(summary=f"{title}\nNo matching published versions. Run {button} first.",
                    details=details, eligible=0, ok=False, cancelled=False)
    progress(1, 3, "Checking the review list and version shot order")
    plan = review.plan(session, project, title, entries)
    source_label = "Last Unreal gather" if expected is not None else "Latest published Ftrack batch"
    snapshot = [session.api_user, session.server_url, request["show"], scope, folder, source_label,
                [e.identity() for e in entries], skipped, warnings, plan.identity()]
    token = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode("utf-8")).hexdigest()
    action = "Create" if plan.existing is None else "Use existing"
    summary = (
        f'{project["full_name"] or project["name"]} / Lists / Dailies  ·  {session.api_user}\n'
        f"{source_label}  ·  {action}  {title}\n\n"
        f"{len(entries)} versions in shot order  ·  {len(plan.current)} already listed  ·  "
        f"{len(entries) - len(plan.current)} to add\n"
        f"Version Shot Order Number updates  {plan.changes}\n"
        f"Skipped active shots  {len(skipped)}  ·  Data warnings  {len(warnings)}")
    if plan.create_field:
        summary += "\nCreate the numeric Shot Order Number field on this project's versions."
    if cancel():
        return _stopped()
    if request["action"] == "preview_dailies":
        return dict(summary=summary, details=details, eligible=len(entries), token=token,
                    ok=True, cancelled=False)
    if token != request.get("token"):
        raise ValueError("The Nightly versions, shot order or review plan changed. Preview Dailies again.")
    progress(2, 3, "Saving version shot order and the review list")
    try:
        url = review.save(session, project, title, entries, plan, cancel)
    except review.Cancelled as exc:
        return _stopped(str(exc))
    progress(3, 3, "Verified the Dailies list")
    summary = (f"{title}\nVerified {len(entries)} versions and their shot order. "
               f"Skipped {len(skipped)} active shots.\n\n"
               "For editorial order, select Nightly Shot Order if available, or choose "
               "Sort > Version > Shot Order Number with Reverse off.")
    return dict(summary=summary, details=details, url=url, eligible=len(entries), ok=True, cancelled=False)

