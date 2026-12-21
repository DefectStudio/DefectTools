"""Create Dailies as Ftrack object lists. Only lists and membership are writable."""

from dataclasses import dataclass
import re

from qwt_nightly_backend import _id, _key, _named, _query_id


_TITLE = re.compile(r"Shot Dailies - (?:Full Show|((?!ZZZ)[A-Z0-9]{3})) - [0-9]{8} - [0-9]{4}(?: - [0-9]+)?")
_FIELDS = "select id,name,project_id,category_id,is_open,items.id from TypedContextList "


class Cancelled(RuntimeError):
    """The user cancelled before the next write."""


def _orders(entries):
    """Map each matched Shot (never its task, asset or version) to editorial order."""
    desired = {}
    for entry in entries:
        sid = _query_id(entry.shot)
        if (entry.row["active"] is not True or _key(entry.shot["name"]) != _key(entry.row["shot"])
                or getattr(entry.shot, "entity_type", "Shot") != "Shot"):
            raise ValueError("Expected a matching active Unreal shot and Ftrack Shot. Preview again.")
        number = entry.row["order"]
        if type(number) is not int or number < 0:
            raise ValueError(f'{entry.row["shot"]} has an invalid Shot Order Number.')
        if sid in desired:
            raise ValueError("A Shot occurs more than once. Check the selected shots.")
        desired[sid] = number
    if not desired:
        raise ValueError("No eligible Shots for Dailies.")
    return desired


@dataclass
class ListPlan:
    project_id: str
    title: str
    category_id: str
    existing: object
    current: set
    desired: dict

    def identity(self):
        return ["TypedContextList", self.project_id, self.title, self.category_id, _id(self.existing),
                self.existing["is_open"] if self.existing is not None else None,
                sorted(self.current), list(self.desired.items())]


def plan(session, project, title, entries):
    """Read only. A same-name Shot list must be a subset of the selected Shots."""
    match = _TITLE.fullmatch(title)
    if not match:
        raise ValueError("Expected a timestamped Dailies Shot list title.")
    if match[1] and any(e.row["sequence"] != match[1] for e in entries):
        raise ValueError("The selected shots are outside this sequence review.")
    desired = _orders(entries)
    pid = _query_id(project)
    category = _named(session.query("select id,name from ListCategory").all(),
                      "Dailies", "Dailies list category")
    cid = _query_id(category)
    reviews = session.query(_FIELDS + f'where project_id is "{pid}" and category_id is "{cid}" '
                            f'and name is "{title}"').all()
    existing = _named((r for r in reviews if r["category_id"] == cid and r["project_id"] == pid),
                      title, f"Dailies list {title}", optional=True)
    current = set()
    if existing is not None:
        current = {_query_id(item) for item in existing["items"]}
        if len(current) != len(existing["items"]) or current - desired.keys():
            raise ValueError(f"{title} has unexpected or duplicate members. Check the Shot list in Ftrack.")
        if not existing["is_open"] and current != desired.keys():
            raise ValueError(f"{title} is closed. Reopen it in Ftrack to add missing shots.")
    return ListPlan(pid, title, cid, existing, current, desired)


def _check_cancel(session, cancel):
    if cancel():
        session.rollback()
        raise Cancelled("Stopped before saving. Preview Create Dailies again to resume.")


def save(session, project, title, entries, planned, cancel):
    """Only store Shot references. Ftrack resolves the latest media when the list plays."""
    if (_id(project) != planned.project_id or title != planned.title
            or list(_orders(entries).items()) != list(planned.desired.items())):
        raise ValueError("The selected Dailies shots or orders changed. Preview again.")
    _check_cancel(session, cancel)
    review = planned.existing
    if review is None:
        review = session.create("TypedContextList", dict(project_id=planned.project_id,
                                category_id=planned.category_id, is_open=True, name=title))
    missing = [e.shot for e in entries if _id(e.shot) not in planned.current]
    if missing:
        review["items"].extend(missing)
        _check_cancel(session, cancel)
        session.commit()

    rid = _query_id(review)
    saved = session.query(_FIELDS + f'where id is "{rid}"').one()
    if (_id(saved) != rid or saved["project_id"] != planned.project_id
            or saved["category_id"] != planned.category_id or saved["name"] != title
            or len(saved["items"]) != len(planned.desired)
            or any(getattr(item, "entity_type", "Shot") != "Shot" for item in saved["items"])
            or {_id(item) for item in saved["items"]} != planned.desired.keys()):
        raise RuntimeError(f"Could not verify {title}. Check the Shot list before retrying.")
    return session.server_url.rstrip("/") + f"/#view=tasks&itemId=projects&entityId={rid}&entityType=list"
