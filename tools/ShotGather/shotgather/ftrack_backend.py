"""Nightly publishing. Runs only inside the current user's ftrack MCP environment."""

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import ftrack_media as media
from . import ftrack_order as order
from .core import excluded_sequence


def _key(name):
    return name.strip().casefold()


def _one(found, label, optional=False):
    values = list(found)
    if not values and optional:
        return None
    if len(values) != 1:
        raise ValueError(f"Expected one {label} in ftrack, found {len(values)}. Check the hierarchy.")
    return values[0]


def _named(objects, name, label, optional=False):
    return _one((o for o in objects if _key(o["name"]) == _key(name)), label, optional)


def _status(entity):
    return entity["status"]["name"] if entity["status"] else ""


def _id(entity):
    return entity["id"] if entity is not None else None


def _project(session, show):
    projects = session.query("select id,name,full_name,status from Project").all()
    return _one((p for p in projects if p["status"] == "active" and
                 _key(show) in {_key(p["name"]), _key(p["full_name"] or "")}),
                f"active project named {show}")


def _checked_file(row):
    path = Path(row["path"])
    stat = path.stat()
    if stat.st_size != row["size"] or stat.st_mtime_ns != row["mtime_ns"]:
        raise ValueError(f"{path.name} changed after the gather. Gather again before publishing.")


def _batch(request):
    folder = Path(request["folder"])
    match = re.fullmatch(r"(\d{8})_(\d{4})_heroMP4s(_\d+)?", folder.name, re.I)
    if not match or not request["rows"]:
        raise ValueError("Expected a timestamped ShotGather MP4 folder with copied shots.")
    seen = set()
    rows = []
    for row in request["rows"]:
        if excluded_sequence(row["sequence"], row["shot"]):
            continue
        key = (_key(row["sequence"]), _key(row["shot"]))
        path = Path(row["path"])
        if not all(key) or key in seen or path.parent != folder or path.suffix.casefold() != ".mp4":
            raise ValueError(f"Invalid or duplicate shot in gather: {path.name}")
        seen.add(key)
        _checked_file(row)
        rows.append(dict(row, comment=f"Nightly | {folder.name} | {path.name}"))
    if not rows:
        raise ValueError("No eligible MP4s. ZZZ is excluded from all publishes and reviews.")
    title = f"Nightly Review - {match[1]} - {match[2]}"
    if match[3]:
        title += " - " + match[3][1:]
    return title, rows


@dataclass
class Entry:
    row: dict
    sequence: object
    shot: object
    task: object
    asset: object
    version: object
    ready: bool
    update_order: bool

    def identity(self):
        return [self.row, _id(self.sequence), _id(self.shot), _id(self.task), _id(self.asset),
                _id(self.version), self.ready, self.update_order,
                self.shot["custom_attributes"].get("shot_order") if self.update_order and self.shot is not None else None]


def _index(entities, parent):
    result = defaultdict(list)
    for entity in entities:
        result[parent(entity)].append(entity)
    return result


def _prepare(session, project, rows, progress, cancel, dailies):
    pid = project["id"]

    def query(fields, where=""):
        return session.query(f'select {fields} where project_id is "{pid}"{where}').all()

    roots = query("id,name,parent_id from Folder", f' and parent_id is "{pid}"')
    root = _named(roots, "Sequences", "Sequences folder at the project root")
    sequences = query("id,name,parent_id from Sequence", f' and parent_id is "{root["id"]}"')
    shots = _index(query("id,name,parent_id,status.name,custom_attributes from Shot"),
                   lambda s: (s["parent_id"], _key(s["name"])))
    tasks = _index(query("id,name,parent_id,status.name from Task", ' and name is "Nightly"'),
                   lambda t: t["parent_id"])
    assets = _index(session.query(
        'select id,name,parent.id,type_id from Asset where '
        f'parent.project_id is "{pid}" and name is "Nightly"').all(), lambda a: a["parent"]["id"])
    # The timestamped folder was validated by _batch. Avoid pulling the entire
    # show's version history and component metadata every night.
    folder = Path(rows[0]["path"]).parent.name
    versions = _index(query(
        "id,asset.id,task_id,version,is_published,comment,thumbnail_id,components.id,"
        "components.name,components.size,components.metadata,"
        "components.component_locations.location.name from AssetVersion",
        f' and asset.name is "Nightly" and comment like "Nightly | {folder} | %"'),
        lambda v: (v["asset"]["id"], v["comment"]))

    entries, skipped = [], []
    for i, row in enumerate(rows):
        if cancel():
            break
        name = row["shot"]
        progress(i, len(rows), f"Checking {name} in ftrack")
        seq = _named(sequences, row["sequence"], f'Sequences / {row["sequence"]}', True)
        if seq is None:
            skipped.append(f'{name} — missing Sequences / {row["sequence"]} in ftrack')
            continue
        shot = _one(shots[seq["id"], _key(name)], f'{seq["name"]} / {name}', True)
        if shot is not None and _key(_status(shot)) in ("omitted", "omitted from cut"):
            skipped.append(f"{name} — omitted in ftrack")
            continue
        task = _one(tasks[_id(shot)], f"Nightly task for {name}", True)
        asset = _one(assets[_id(shot)], f"Nightly asset for {name}", True)
        version = _one(versions[_id(asset), row["comment"]], f"matching Nightly version for {name}", True)
        if version is not None and (task is None or version["task_id"] != _id(task)):
            raise ValueError(f"{name} already has a publish for this gather linked to another task.")
        ready = version is not None and media.verified(version, row)
        if dailies and not ready:
            skipped.append(f"{name} — no verified Nightly for this gather")
            continue
        order = row["order"]
        update = not dailies and order is not None and (
            shot is None or shot["custom_attributes"].get("shot_order") != order)
        entries.append(Entry(row, seq, shot, task, asset, version, ready, update))
    return entries, skipped


def _settings(session, project, entries):
    """Resolve workflow choices on this project only, before the first change."""
    pending = [item for item in entries if not item.ready]
    options = {}
    if not pending:
        return options
    schema = project["project_schema"]
    options["render"] = _named(session.query("select id,name from AssetType").all(),
                               "Render", "Render asset type")
    for item in pending:
        if item.asset is not None and item.asset["type_id"] != options["render"]["id"]:
            raise ValueError(f'{item.row["shot"]} has a Nightly asset with a different asset type.')
    options["version_wip"] = _named(schema.get_statuses("AssetVersion"), "WIP",
                                    "WIP version status")["id"]
    if any(item.shot is None for item in pending):
        options["shot_status"] = _named(schema.get_statuses("Shot"), "Not Started",
                                        "Not Started shot status")["id"]
    if any(item.task is None for item in pending):
        task_type = _named(schema.get_types("Task"), "Rendering", "Rendering task type")
        options["task_type"] = task_type
        options["task_status"] = _named(schema.get_statuses("Task", task_type["id"]),
                                        "WIP", "WIP Rendering status")["id"]
    media.check_tools()
    return options


def _list_plan(session, project, title, entries):
    category = _named(session.query("select id,name from ListCategory").all(), "Dailies",
                      "Dailies list category")
    lists = session.query('select id,name,category_id,is_open from AssetVersionList '
                          f'where project_id is "{project["id"]}"').all()
    existing = _named((v for v in lists if v["category_id"] == category["id"]),
                      title, f"Dailies list {title}", True)
    current = {_id(item) for item in existing["items"]} if existing is not None else set()
    wanted = {_id(item.version) for item in entries}
    if current - wanted:
        raise ValueError(f"{title} already contains other versions. Leave it intact and "
                         "use a separate gather timestamp for a new review.")
    if existing is not None and not existing["is_open"] and current != wanted:
        raise ValueError(f"{title} is closed. Reopen it in ftrack to add missing versions.")
    return category, existing, current


def _dailies(session, project, title, entries, plan, ordering):
    category, review, current = plan
    order.save(session, ordering)
    missing = [item.version for item in entries if _id(item.version) not in current]
    if review is None:
        review = session.create("AssetVersionList", {
            "name": title, "project_id": project["id"], "category_id": category["id"],
            "is_open": True,
        })
    if missing:
        review["items"].extend(missing)
        session.commit()
    review_id = review["id"]
    saved = session.query('select id,name,items.id from AssetVersionList '
                          f'where id is "{review_id}"').one()
    if {_id(item) for item in saved["items"]} != {_id(item.version) for item in entries}:
        raise RuntimeError("The Dailies list did not match the requested versions after saving. "
                           "Check it in ftrack before retrying.")
    return (session.server_url.rstrip("/") +
            f"/#view=versions_v1&itemId=projects&entityId={review_id}&entityType=list")


def _publish_one(session, entry, options):
    row = entry.row
    _checked_file(row)
    if not entry.ready:
        row["media"] = media.probe(row)
        _checked_file(row)

    shot = entry.shot
    if shot is None:
        shot = session.create("Shot", dict(name=row["shot"], parent=entry.sequence,
                                           status_id=options["shot_status"]))
    if entry.update_order:
        if entry.shot is None:
            # Resolve project-scoped custom attributes against the saved shot.
            session.commit()
        shot["custom_attributes"]["shot_order"] = row["order"]

    task = entry.task
    if task is None:
        task = session.create("Task", dict(name="Nightly", parent=shot,
                                           type=options["task_type"], status_id=options["task_status"]))
    if entry.update_order or entry.task is None:
        session.commit()
    if not entry.ready:
        old_status_id = task["status_id"]
        media.publish(session, shot, task, entry.asset, entry.version, row,
                      options["render"], options["version_wip"])
        # Some sites automatically submit the linked task at publish time.
        refreshed = session.query("select id,status_id,status.name from Task "
                                  f'where id is "{task["id"]}"').one()
        if _key(_status(refreshed)) == "submit" and refreshed["status_id"] != old_status_id:
            refreshed["status_id"] = old_status_id
            session.commit()


def _publish(session, entries, options, progress, cancel, details):
    completed = failed = 0
    for i, item in enumerate(entries):
        if cancel():
            break
        name = item.row["shot"]
        progress(i, len(entries), f"Publishing {name} / Nightly")
        try:
            _publish_one(session, item, options)
        except Exception as exc:
            session.rollback()
            error = str(exc) if isinstance(exc, (ValueError, RuntimeError, OSError)) else type(exc).__name__
            details.append(f"{name} — failed: {error}")
            failed += 1
        else:
            completed += 1
            details.append(f"{name} — " + ("reused" if item.ready else "published and verified"))
        progress(i + 1, len(entries), name)
    return completed, failed


def execute(session, request, progress, cancel):
    """Preview and recheck the same snapshot before making any changes."""
    action = request["action"]
    if action not in {"preview", "publish", "preview_dailies", "dailies"}:
        raise ValueError("Unknown ftrack action.")
    dailies = action in {"preview_dailies", "dailies"}
    title, rows = _batch(request)
    progress(0, len(rows), "Checking the ftrack project and Nightly versions")
    project = _project(session, request["show"])
    entries, skipped = _prepare(session, project, rows, progress, cancel, dailies)
    if cancel():
        return dict(summary="Cancelled before saving changes.", details=[], eligible=0,
                    cancelled=True, ok=False)
    who = session.api_user
    destination = f'{session.server_url}  •  {who}\n{project["full_name"]}'
    details = list(skipped)
    snapshot = [who, session.server_url, project["id"], dailies,
                [entry.identity() for entry in entries], skipped]
    if dailies:
        plan = _list_plan(session, project, title, entries) if entries else (None, None, set())
        ordering = order.plan(session, project, entries)
        category, existing, current = plan
        snapshot.extend([_id(category), _id(existing), sorted(current), ordering.identity()])
        summary = (f"{destination} / Lists / Dailies\n{title}\n\n"
                   f"{len(entries)} verified Nightly versions in this gather. "
                   f"{len(current)} already on the list, {len(entries)-len(current)} to add.")
        if ordering.items:
            summary += f"\nVersion Shot Order Number updates  {ordering.changes}"
            if ordering.create is not None:
                summary += "\nCreate the project's numeric version Shot Order Number field."
        if entries and len(ordering.items) < len(entries):
            summary += (f"\nNo shot order available for {len(entries)-len(ordering.items)} versions; "
                        "their existing values will be kept.")
        if not entries:
            summary += "\nPublish the MP4s to Nightly first."
    else:
        options = _settings(session, project, entries)
        snapshot.append({k: v if isinstance(v, str) else _id(v) for k, v in options.items()})
        new_shots = sum(e.shot is None for e in entries)
        new_tasks = sum(e.task is None for e in entries)
        ready = sum(e.ready for e in entries)
        orders = sum(e.update_order for e in entries)
        summary = (f"{destination} / Sequences / Nightly\n{Path(request['folder']).name}\n\n"
                   f"Eligible shots  {len(entries)}\n"
                   f"Create  {new_shots} shots  ·  {new_tasks} Nightly tasks\n"
                   f"Upload or resume  {len(entries)-ready}  ·  Reuse verified  {ready}\n"
                   f"Shot order changes  {orders}")
        if all(r["order"] is None for r in rows):
            summary += "\nBypass mode leaves shot order unchanged."
        details.extend(f'{e.row["sequence"]} / {e.row["shot"]} — '
                       + ("create shot, " if e.shot is None else "")
                       + ("create Nightly, " if e.task is None else "")
                       + ("reuse" if e.ready else "publish") for e in entries)
    if skipped:
        summary += f"\nSkipped  {len(skipped)}. See Details for reasons."
        if len(skipped) <= 3:
            summary += "\n" + "\n".join(skipped)
    if request.get("issues"):
        summary += f'\nGather reported {request["issues"]} issues. Only copied files are included.'
    token = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    result = dict(summary=summary, details=details, cancelled=False,
                  ok=bool(entries), eligible=len(entries), token=token)
    if action.startswith("preview"):
        return result
    if not entries or token != request.get("token"):
        raise ValueError("The files, project or Nightly versions changed. Preview the batch again.")
    if cancel():
        return dict(result, summary="Cancelled before saving changes.", cancelled=True, ok=False)
    if dailies:
        progress(0, 1, "Saving the Nightly review list")
        url = _dailies(session, project, title, entries, plan, ordering)
        progress(1, 1, "Verified the review list")
        summary = (f"{title}\nVerified {len(entries)} versions in Dailies. Skipped {len(skipped)}.\n"
                   f"Shot Order Number verified on {len(ordering.items)} versions.")
        if ordering.items:
            summary += "\nIn ftrack, sort Versions by Shot Order Number ascending and save the view once."
        if len(ordering.items) < len(entries):
            summary += (f"\n{len(entries)-len(ordering.items)} versions have no source shot order; "
                        "their existing values were kept.")
        return dict(result, summary=summary, url=url)
    log = list(skipped)
    completed, failed = _publish(session, entries, options, progress, cancel, log)
    stopped = completed + failed < len(entries)
    summary = ("Stopped. " if stopped else "") + (
        f"Nightly verified for {completed} of {len(entries)} eligible shots. "
        f"{failed} failed. {len(rows)-len(entries)} skipped.")
    if stopped or failed:
        summary += "\nRetry Publish to Ftrack to finish this gather."
    return dict(result, summary=summary, details=log, cancelled=stopped, ok=not (stopped or failed))
