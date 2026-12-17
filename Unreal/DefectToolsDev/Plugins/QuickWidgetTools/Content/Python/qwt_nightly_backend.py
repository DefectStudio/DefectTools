"""Read-only preview and confirmed Nightly publish for Quick Widget Tools.

Use a fresh, authenticated ftrack_api.Session for each execute() call. The
current Unreal records control order and activity. The gather receipt grants
permission to use a particular file but never to omit a missing shot.
"""

from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

import qwt_nightly_media as media


_OMITTED = {"omitted", "omitted from cut"}
_SHOT = re.compile(r"[A-Za-z0-9]{3}_[0-9]{3}_[0-9]{4,}")
_FOLDER = re.compile(r"[0-9]{8}_[0-9]{4}_heroMP4s(?:_[0-9]+)?", re.I)


def _key(value):
    return (value or "").strip().casefold()


def _id(entity):
    return entity["id"] if entity is not None else None


def _query_id(entity):
    # Only server IDs are interpolated into queries, never a supplied show name.
    value = _id(entity)
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid ftrack entity ID. Preview again.")
    return value


def _one(items, label, optional=False):
    matches = list(items)
    if not matches and optional:
        return None
    if len(matches) != 1:
        raise ValueError(f"Expected one {label} in ftrack, found {len(matches)}. Check the hierarchy.")
    return matches[0]


def _named(items, name, label, optional=False):
    return _one((item for item in items if _key(item["name"]) == _key(name)), label, optional)


def _index(items, key):
    groups = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return groups


def _status(item):
    return item["status"]["name"] if item is not None and item["status"] else ""


def _project(session, request):
    show = _key(request["show"])
    if not show or not request.get("project_id"):
        raise ValueError("Initialize Ftrack for this show before publishing.")
    projects = session.query("select id,name,full_name,status from Project").all()
    match = _one((p for p in projects if p["status"] == "active" and
                  show in {_key(p["name"]), _key(p["full_name"])}), "active project matching this show")
    if _id(match) != request["project_id"]:
        raise ValueError("The Ftrack project changed. Initialize again before publishing.")
    return match


def _source_key(item):
    sequence, shot = item["sequence"], item["shot"]
    if _key(sequence) == "zzz" or _key(shot.partition("_")[0]) == "zzz":
        return None
    if not _SHOT.fullmatch(shot) or sequence.upper() != shot[:3].upper():
        raise ValueError("Expected a full Unreal shot name matching its sequence. Gather again.")
    return sequence.upper(), shot.upper()


def _sequence_scope(request):
    """Only an omitted sequence means show. Never widen an invalid selection."""
    if "sequence" not in request:
        return None
    scope = request["sequence"]
    if not isinstance(scope, str) or not re.fullmatch(r"[A-Z0-9]{3}", scope) or scope == "ZZZ":
        raise ValueError("Select a valid sequence in the Rendering Tool.")
    if request.get("folder") is None:
        if request["action"] not in ("preview_dailies", "dailies") or request["rows"]:
            raise ValueError(f"Gather {scope} MP4s before publishing.")
    else:
        folder = Path(request["folder"])
        if (not folder.is_absolute() or ".." in folder.parts or not _FOLDER.fullmatch(folder.name)
                or folder.parent.name != "_output" or folder.parent.parent.name.upper() != scope):
            raise ValueError(f"Expected the timestamped gather in {scope}/_output. Gather again.")
        for row in request["rows"]:
            path = Path(row["path"])
            # A generic beauty filename is valid, but an explicit shot code
            # must never route another shot's media to this Nightly.
            name = re.match(r"(?:[0-9]+_)?(" + _SHOT.pattern + r")(?![0-9])", path.name)
            if path.parent != folder or (name and name[1].upper() != row["shot"].upper()):
                raise ValueError(f"Unexpected MP4 in the {scope} gather. Gather again.")
    for records in (request["shots"], request["rows"]):
        for item in records:
            key = _source_key(item)
            if key is None or key[0] != scope:
                raise ValueError(f"Shot outside the selected sequence {scope}. Gather again.")
    return scope


def _comment_start(scope):
    # Separate retry and review identities, even for gathers in the same minute.
    return f"Nightly | {scope} | " if scope else "Nightly | "


def _check_file(row):
    path = Path(row["path"])
    try:
        stat = path.stat()
        matches = (path.is_file() and not path.is_symlink() and stat.st_size > 0
                   and stat.st_size == row["size"] and stat.st_mtime_ns == row["mtime_ns"])
    except OSError:
        matches = False
    if not matches:
        raise ValueError(f'{row["shot"]} MP4 changed or is unavailable. Gather again.')


def _unreal_shots(records, skipped):
    shots = {}
    for record in records:
        key = _source_key(record)
        if key is None:
            skipped.append("ZZZ excluded from Nightly.")
            continue
        if key in shots:
            raise ValueError(f"Duplicate Unreal shot {key[1]}. Check the data assets.")
        active, order = record["active"], record["order"]
        if type(active) is not bool or type(order) is not int or order < 0:
            raise ValueError(f"{key[1]} needs an explicit active flag and a numeric shot order.")
        shots[key] = dict(sequence=key[0], shot=key[1], active=active, order=order)
    return shots


def _batch(request, scope):
    folder = Path(request["folder"])
    if not folder.is_absolute() or not _FOLDER.fullmatch(folder.name):
        raise ValueError("Choose a timestamped Gather Show MP4 folder.")
    rows, paths, skipped = {}, set(), []
    shots = _unreal_shots(request["shots"], skipped)

    for row in request["rows"]:
        key = _source_key(row)
        if key is None:
            continue
        if key not in shots or not shots[key]["active"]:
            skipped.append(f"{key[1]} — MP4 skipped, no active Unreal shot.")
            continue
        path = Path(row["path"])
        if (key in rows or path in paths or path.parent != folder or path.suffix.lower() != ".mp4"
                or ":" in path.name or "beauty" not in path.name.lower()
                or type(row["size"]) is not int or type(row["mtime_ns"]) is not int):
            raise ValueError(f"{key[1]} has an invalid or duplicate MP4 receipt. Gather again.")
        _check_file(row)
        rows[key] = dict(path=str(path), size=row["size"], mtime_ns=row["mtime_ns"],
                         comment=f"{_comment_start(scope)}{folder.name} | {path.name}")
        paths.add(path)
    return shots, rows, skipped


@dataclass
class Entry:
    row: dict
    sequence: object
    shot: object
    previous_order: object
    change_status: str
    task: object = None
    asset: object = None
    version: object = None
    ready: bool = False
    revive_type: str = ''

    @property
    def has_video(self):
        return "path" in self.row

    @property
    def set_order(self):
        return self.previous_order != self.row["order"]

    @property
    def changed(self):
        return self.set_order or bool(self.change_status or self.revive_type)

    def identity(self):
        # Include unchanged and inactive shots. A concurrent edit to either
        # requires a new preview, even when its requested action is unchanged.
        version = self.version
        media_state = None
        if version is not None:
            parts = sorted([c["id"], c["name"], c["size"], c["metadata"].get("shotgather_sha256"),
                            sorted(link["location"]["name"] for link in c["component_locations"])]
                           for c in version.get("components", []))
            media_state = [version.get("is_published"), version.get("thumbnail_id"), parts]
        return [self.row, _id(self.sequence), _id(self.shot), _status(self.shot),
                self.previous_order, self.change_status, self.revive_type, _id(self.task), _status(self.task),
                self.task.get("status_id") if self.task is not None else None,
                _id(self.asset), self.asset["type_id"] if self.asset is not None else None,
                _id(self.version), media_state, self.ready]

    def description(self):
        changes = []
        if self.shot is None:
            changes.append("create shot at Not Started")
        elif self.change_status:
            changes.append(f"{_status(self.shot) or 'unset'} → {self.change_status}")
        if self.set_order:
            old = self.previous_order if self.previous_order is not None else "unset"
            changes.append(f"order {old} → {self.row['order']}")
        if self.has_video:
            if self.task is None:
                changes.append("create Nightly task (Rendering, WIP)")
            elif self.revive_type:
                changes.append(f"Nightly task {_status(self.task)} → WIP for this upload")
            changes.append("reuse verified MP4" if self.ready else "upload or resume MP4")
        else:
            changes.append("no gathered MP4" if self.row["active"] else "inactive, no upload")
        return f'{self.row["sequence"]} / {self.row["shot"]} — ' + ", ".join(changes)


def _hierarchy(session, project, include_order=True, scope=None):
    pid = _query_id(project)

    def query(fields, where=""):
        return session.query(f'select {fields} where project_id is "{pid}"{where}').all()

    roots = query("id,name,parent_id from Folder", f' and parent_id is "{pid}"')
    root = _named((r for r in roots if r["parent_id"] == pid), "Sequences", "root Sequences folder")
    rid = _query_id(root)
    sequences = query("id,name,parent_id from Sequence", f' and parent_id is "{rid}"')
    groups = _index((s for s in sequences if s["parent_id"] == rid), lambda s: _key(s["name"]))
    fields = "id,name,parent_id,status.name" + (",custom_attributes" if include_order else "")
    where = ""
    if scope:
        sequence = _one(groups[_key(scope)], f"Sequences / {scope}", True)
        if sequence is None:
            return groups, defaultdict(list)
        where = f' and parent_id is "{_query_id(sequence)}"'
    shots = _index(query(fields + " from Shot", where),
                   lambda s: (s["parent_id"], _key(s["name"])))
    return groups, shots


def _prepare(session, project, folder, source, rows, skipped, progress, cancel, scope):
    pid = _query_id(project)

    def query(fields, where=""):
        return session.query(f'select {fields} where project_id is "{pid}"{where}').all()

    groups, shots = _hierarchy(session, project, scope=scope)
    where = ""
    if scope:
        if not groups[_key(scope)]:
            skipped.extend(f"{name} — missing Sequences / {scope} in Ftrack." for _, name in sorted(source))
            return []
        where = f' and parent.parent_id is "{_query_id(groups[_key(scope)][0])}"'
    tasks = _index(query("id,name,parent_id,status.name,status_id,type_id from Task",
                         ' and name is "Nightly"' + where),
                   lambda t: (t["parent_id"], _key(t["name"])))
    assets = _index(session.query(
        'select id,name,parent.id,type_id from Asset where '
        f'parent.project_id is "{pid}" and name is "Nightly"{where}').all(),
        lambda a: (_id(a["parent"]), _key(a["name"])))
    versions = _index(query(
        "id,asset.id,task_id,version,is_published,comment,thumbnail_id,components.id,"
        "components.name,components.size,components.metadata,"
        "components.component_locations.location.name from AssetVersion",
        f' and asset.name is "Nightly" and comment like "{_comment_start(scope)}{folder.name} | %"'),
        lambda v: (_id(v["asset"]), v["comment"]))

    entries = []
    for i, key in enumerate(sorted(source)):
        if cancel():
            break
        sequence, name = key
        progress(i, len(source), f"Checking {name} in Ftrack")
        seq = _one(groups[_key(sequence)], f"Sequences / {sequence}", True)
        if seq is None:
            skipped.append(f"{name} — missing Sequences / {sequence} in Ftrack.")
            continue
        shot = _one(shots[_id(seq), _key(name)], f"{sequence} / {name}", True)
        if shot is None and key not in rows:
            reason = "inactive" if not source[key]["active"] else "no gathered MP4"
            skipped.append(f"{name} — no Ftrack shot created ({reason}).")
            continue

        target = ""
        omitted = _key(_status(shot)) in _OMITTED
        if shot is None or (omitted and source[key]["active"]):
            target = "Not Started"
        elif not omitted and not source[key]["active"]:
            target = "Omitted"
        previous = None if shot is None else shot["custom_attributes"].get("shot_order")
        item = Entry(dict(source[key], **rows.get(key, {})), seq, shot, previous, target)
        if item.has_video and shot is not None:
            item.task = _one(tasks[_id(shot), "nightly"], f"Nightly task for {name}", True)
            item.asset = _one(assets[_id(shot), "nightly"], f"Nightly asset for {name}", True)
            if item.asset is not None:
                item.version = _one(versions[_id(item.asset), item.row["comment"]],
                                    f"matching Nightly version for {name}", True)
            if item.version is not None:
                if item.task is None or item.version["task_id"] != _id(item.task):
                    raise ValueError(f"{name} has a Nightly for this gather linked to another task.")
                item.ready = media.verified(item.version, item.row)
            # Nightly is one task per shot. Only reopen the task selected for a
            # fresh or resumed upload. Existing verified versions stay untouched.
            if not item.ready and item.task is not None and _key(_status(item.task)) in _OMITTED:
                item.revive_type = item.task.get("type_id")
                if not item.revive_type:
                    raise ValueError(f"Cannot resolve the Nightly task type for {name} to check WIP.")
        entries.append(item)
    return entries


def _settings(session, project, entries):
    """Preflight status and asset choices in this show's workflow only."""
    schema = project["project_schema"]
    options = {}
    needed = {e.change_status for e in entries if e.change_status}
    if needed:
        statuses = list(schema.get_statuses("Shot"))
        for name in sorted(needed):
            options[name] = _named(statuses, name, f"{name} shot status")["id"]
    videos = [e for e in entries if e.has_video]
    options["render"] = _named(session.query("select id,name from AssetType").all(),
                               "Render", "Render asset type")
    for item in videos:
        if item.asset is not None and item.asset["type_id"] != _id(options["render"]):
            raise ValueError(f'{item.row["shot"]} has a Nightly asset with a different asset type.')
    if any(e.task is None for e in videos):
        task_type = _named(schema.get_types("Task"), "Rendering", "Rendering task type")
        options["task_type"] = task_type
        options["task_status"] = _named(schema.get_statuses("Task", task_type["id"]),
                                        "WIP", "WIP Rendering status")["id"]
    for type_id in sorted({e.revive_type for e in videos if e.revive_type}):
        options["revive_" + type_id] = _named(
            schema.get_statuses("Task", type_id), "WIP", "WIP status for the current Nightly task")["id"]
    if any(not e.ready for e in videos):
        options["version_wip"] = _named(schema.get_statuses("AssetVersion"), "WIP",
                                        "WIP version status")["id"]
        media.check_tools()
    return options


def _restore_task(session, task, previous, reopen=None):
    # Some site automations submit a linked task as a side effect of uploading.
    if previous:
        saved = session.query("select id,status_id,status.name from Task "
                              f'where id is "{_query_id(task)}"').one()
        status = _key(_status(saved))
        # Reopen only after the MP4 was verified. Do not overwrite an artist's
        # new status or a workflow that has already moved this task into progress.
        target = reopen or previous
        if (status == "submit" or (reopen and status in _OMITTED)) and saved["status_id"] != target:
            saved["status_id"] = target
            session.commit()


def _apply(session, item, options):
    row = item.row
    if item.has_video:
        _check_file(row)
        if not item.ready:
            row["media"] = media.probe(row)
            _check_file(row)
    shot, task = item.shot, item.task
    if shot is None:
        shot = session.create("Shot", dict(name=row["shot"], parent=item.sequence,
                                           status_id=options["Not Started"]))
        # The Ftrack API resolves project-specific shot attributes after commit.
        session.commit()
    elif item.change_status:
        shot["status_id"] = options[item.change_status]
    if item.set_order:
        shot["custom_attributes"]["shot_order"] = row["order"]
    if item.has_video and task is None:
        task = session.create("Task", dict(name="Nightly", parent=shot,
                                           type=options["task_type"], status_id=options["task_status"]))
    if item.changed or (item.has_video and item.task is None):
        session.commit()
    if item.has_video and not item.ready:
        previous = task["status_id"]
        try:
            media.publish(session, shot, task, item.asset, item.version, row,
                          options["render"], options["version_wip"])
        except Exception:
            # A thumbnail or server verification can fail after a version was
            # committed. Do not commit pending upload changes during restoration.
            session.rollback()
            _restore_task(session, task, previous)
            raise
        _restore_task(session, task, previous, options.get("revive_" + item.revive_type))


def _warning(value):
    # The gather worker may include filesystem errors. Do not echo URLs,
    # headers, or credentials if a lower layer embeds them in an exception.
    value = " ".join(str(value).split())
    if re.search(r"(?i)https?://|api[ _-]?key|token|password|signature|bearer|authorization", value):
        return "Gather reported an issue. Check the local gather report."
    return value[:500]


def _publish(session, videos, edits, skipped, options, progress, cancel):
    verified = synced = failed = 0
    details = list(skipped)
    work = videos + edits
    stopped = False
    for i, item in enumerate(work):
        if cancel():
            stopped = True
            break
        if not item.has_video and not verified:
            details.append("No verified MP4. Metadata-only changes were held.")
            break
        name = item.row["shot"]
        progress(i, len(work), f"Publishing {name} / Nightly" if item.has_video else f"Syncing {name}")
        try:
            _apply(session, item, options)
        except Exception as exc:
            session.rollback()
            # Ftrack exceptions can contain signed download URLs or auth data.
            # Only expose safe, bounded guidance for known local failures.
            if isinstance(exc, OSError):
                reason = "check access to the gathered MP4"
            elif isinstance(exc, ValueError) and item.has_video:
                reason = "check the MP4, Nightly task and existing review media"
            else:
                reason = "check Ftrack permissions, workflow and connectivity"
            details.append(f"{name} — failed, {reason}. Preview again to check partial changes.")
            failed += 1
        else:
            verified += int(item.has_video)
            synced += int(item.changed)
            result = "reused" if item.ready else "uploaded and verified" if item.has_video else "metadata only"
            details.append(f"{name} — {result}" + (", metadata saved" if item.changed else ""))
        progress(i + 1, len(work), name)
    summary = ("Stopped. " if stopped else "") + (
        f"Nightly verified for {verified} of {len(videos)} eligible MP4s. "
        f"Metadata saved on {synced} shots. {failed} failed.")
    if stopped or failed:
        summary += "\nPreview and retry this gather to finish. Earlier commits are retained."
    return dict(summary=summary, details=details, cancelled=stopped, ok=not (stopped or failed))


def execute(session, request, progress, cancel):
    """Return a read-only preview, or revalidate a previously confirmed plan."""
    action = request["action"]
    if action not in {"preview", "publish"}:
        raise ValueError("Unknown Nightly action.")
    scope = _sequence_scope(request)
    source, rows, skipped = _batch(request, scope)
    if not rows:
        raise ValueError("No eligible active MP4s. Gather again. No metadata changes were made.")
    folder = Path(request["folder"])
    progress(0, len(source), "Checking Ftrack and existing Nightly versions")
    project = _project(session, request)
    entries = _prepare(session, project, folder, source, rows, skipped, progress, cancel, scope)
    if cancel():
        return dict(summary="Cancelled before saving changes.", details=[], eligible=0,
                    cancelled=True, ok=False)
    videos = [e for e in entries if e.has_video]
    edits = [e for e in entries if not e.has_video and e.changed]
    unchanged = [e for e in entries if not e.has_video and not e.changed]
    warnings = [_warning(w) for w in request.get("warnings", [])]
    notes = skipped + ["Warning — " + w for w in warnings]
    details = notes + [e.description() for e in entries]
    if not videos:
        if action == "publish":
            raise ValueError("No matching MP4s remain. Preview the gather again.")
        return dict(summary="No MP4s matched an existing sequence. No metadata changes will be made.",
                    details=details, eligible=0, ok=False, cancelled=False, token="")

    options = _settings(session, project, entries)
    settings = {k: v if isinstance(v, str) else _id(v) for k, v in options.items()}
    who = session.api_user
    snapshot = [who, session.server_url, _id(project), request["show"], scope, str(folder),
                [source[k] for k in sorted(source)], [rows[k] for k in sorted(rows)],
                [entry.identity() for entry in entries], settings, notes]
    token = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode("utf-8")).hexdigest()
    ready = sum(e.ready for e in videos)
    new_shots = sum(e.shot is None for e in videos)
    new_tasks = sum(e.task is None for e in videos)
    omissions = sum(e.change_status == "Omitted" for e in entries)
    restored = sum(e.change_status == "Not Started" and e.shot is not None for e in entries)
    tasks_reopened = sum(bool(e.revive_type) for e in videos)
    orders = sum(e.set_order for e in entries)
    label = f" / {scope}" if scope else ""
    summary = (
        f'{project["full_name"] or project["name"]}{label} / Nightly  ·  {who}\n{folder.name}\n\n'
        f"Upload or resume  {len(videos) - ready}  ·  Reuse verified  {ready}\n"
        f"Create  {new_shots} shots  ·  {new_tasks} Nightly tasks\n"
        f"Shot order changes  {orders}  ·  Omit  {omissions}  ·  Reactivate  {restored}\n"
        f"Reopen omitted Nightly tasks for new uploads  {tasks_reopened}\n"
        f"Metadata only  {len(edits)}  ·  Skipped  {len(skipped)}  ·  Warnings  {len(warnings)}")
    result = dict(summary=summary, details=details, cancelled=False,
                  ok=True, eligible=len(videos), token=token)
    if action == "preview":
        return result
    if token != request.get("token"):
        raise ValueError("The account, project, shots, files or Nightly versions changed. Preview again.")
    if cancel():
        return dict(result, summary="Cancelled before saving changes.", cancelled=True, ok=False)
    notes.extend(f'{e.row["shot"]} — unchanged, no upload.' for e in unchanged)
    outcome = _publish(session, videos, edits, notes, options, progress, cancel)
    return dict(result, **outcome)
