"""Build one Ftrack Shot list from the active Unreal cut. Playback is resolved by Ftrack."""

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import re

import qwt_nightly_list as review
from qwt_nightly_backend import (
    _OMITTED, _hierarchy, _id, _key, _one, _project, _sequence_scope, _status, _unreal_shots, _warning,
)


@dataclass
class Entry:
    row: dict
    shot: object

    def identity(self):
        return [self.row, _id(self.shot), self.shot["parent_id"],
                self.shot["custom_attributes"].get("shot_order")]

    def sort_key(self):
        name = self.row["shot"]
        return self.row["order"], self.row["sequence"], int(name.rsplit("_", 1)[1]), name


def _stamp(request):
    # The preview and confirmed run use separate worker processes. Keep the
    # preview's title even if the artist confirms after a minute boundary.
    if request["action"] == "preview_dailies":
        return datetime.now().strftime("%Y%m%d_%H%M")
    match = re.fullmatch(r"([0-9]{8}_[0-9]{4}):[0-9a-f]{64}", request.get("token") or "")
    if not match:
        raise ValueError("Preview Dailies again before saving the Shot list.")
    return match[1]


def _select(session, project, source, skipped, cancel, scope):
    groups, shots = _hierarchy(session, project, include_order=True, scope=scope)
    entries = []
    for (sequence, name), row in sorted(source.items()):
        if cancel():
            break
        if not row["active"]:
            continue
        seq = _one(groups[_key(sequence)], f"Sequences / {sequence}", True)
        shot = _one(shots[_id(seq), _key(name)], f"{sequence} / {name}", True) if seq is not None else None
        if shot is None:
            skipped.append(f"{name} - missing Shot or sequence in Ftrack.")
        elif _key(_status(shot)) in _OMITTED:
            skipped.append(f"{name} - omitted in Ftrack.")
        else:
            entries.append(Entry(row, shot))
    return sorted(entries, key=Entry.sort_key)


def _stopped(message="Cancelled before saving the Shot list."):
    return dict(summary=message, details=[], eligible=0, ok=False, cancelled=True)


def execute(session, request, progress, cancel):
    """Recheck Shot membership and order at confirmation. Never inspect media or versions."""
    if request["action"] not in ("preview_dailies", "dailies"):
        raise ValueError("Unknown Dailies action.")
    if cancel():
        return _stopped()
    # Already-open editors can send an old gather. Only the selected scope
    # and live Unreal assets are relevant to a Shot list.
    scope = _sequence_scope(dict(request, folder=None, rows=[]))
    stamp = _stamp(request)
    title = f"Shot Dailies - {scope or 'Full Show'} - {stamp[:8]} - {stamp[9:]}"
    skipped = []
    source = _unreal_shots(request["shots"], skipped)
    progress(0, 3, "Matching active Unreal shots to Ftrack Shots")
    project = _project(session, request)
    entries = _select(session, project, source, skipped, cancel, scope)
    if cancel():
        return _stopped()
    warnings = sorted(_warning(w) for w in request.get("warnings", []))
    details = [f'{e.row["order"]}  {e.row["shot"]}' for e in entries]
    details += skipped + warnings
    if not entries:
        return dict(summary=f"{title}\nNo active Unreal shots matched non-omitted Ftrack Shots. "
                            "Check the selected sequence, shot data and Ftrack hierarchy.",
                    details=details, eligible=0, ok=False, cancelled=False)
    progress(1, 3, "Checking Shot membership and order")
    order_changes = [e for e in entries if e.shot["custom_attributes"].get("shot_order") != e.row["order"]]
    details += [f'{e.row["shot"]} - Ftrack Shot order differs from Unreal.' for e in order_changes]
    if cancel():
        return _stopped()
    plan = review.plan(session, project, title, entries)
    snapshot = [session.api_user, session.server_url, request["show"], scope,
                [e.identity() for e in entries], skipped, warnings, plan.identity()]
    digest = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode("utf-8")).hexdigest()
    token = f"{stamp}:{digest}"
    action = "Create" if plan.existing is None else "Use existing"
    summary = (
        f'{project["full_name"] or project["name"]} / Lists / Dailies  ·  {session.api_user}\n'
        f"{action}  {title}\n\n"
        f"{len(entries)} shots in Unreal order  ·  {len(plan.current)} already listed  ·  "
        f"{len(entries) - len(plan.current)} to add\n"
        f"Skipped active shots  {len(skipped)}  ·  Data warnings  {len(warnings)}\n"
        "Shots without playable media are included.")
    if order_changes:
        summary += f"\n{len(order_changes)} Ftrack Shot orders differ from Unreal."
    if cancel():
        return _stopped()
    if request["action"] == "preview_dailies":
        return dict(summary=summary, details=details, eligible=len(entries), token=token,
                    ok=True, cancelled=False)
    if token != request.get("token"):
        raise ValueError("The selected Shots, shot order or review plan changed. Preview Dailies again.")
    progress(2, 3, "Saving Shot membership in Dailies")
    try:
        url = review.save(session, project, title, entries, plan, cancel)
    except review.Cancelled as exc:
        return _stopped(str(exc))
    progress(3, 3, "Verified the Dailies list")
    # Ftrack can return list members in arbitrary order. Start with the first
    # eligible Shot in the confirmed cut, even across sequences or on a retry.
    first = entries[0]
    summary = (f"{title}\nVerified {len(entries)} Shots. Skipped {len(skipped)} active shots.\n\n"
               "Use Order Check and sort by Shot Order Number ascending.\n"
               "Use Play latest on the list for playback.\n"
               "In Player Feedback, check All versions for earlier notes on the same asset.\n"
               "Select a Shot name for Notes and Versions across departments.")
    return dict(summary=summary, details=details, url=url, eligible=len(entries), ok=True,
                cancelled=False, first_shot_id=_id(first.shot), first_shot_name=first.row["shot"])
