"""Create Dailies. Only the selected versions' shot_order and review list are writable."""

from dataclasses import dataclass
import json
import re

from qwt_nightly_backend import _id, _key, _named, _one, _query_id


_LABEL = "Shot Order Number"
_TITLE = re.compile(r"Nightly Review - (?:(?!ZZZ)([A-Z0-9]{3}) - )?[0-9]{8} - [0-9]{4}(?: - [0-9]+)?")


class Cancelled(RuntimeError):
    """The user cancelled before the next write."""


def _effective(configs, project_id, kind):
    """Project-specific fields override global fields with the same key."""
    matches = [c for c in configs if c["entity_type"] == kind
               and c["project_id"] in (None, project_id)
               and (c["object_type_id"] is None if kind == "assetversion"
                    else c["object_type"] and _key(c["object_type"]["name"]) == "shot")]
    local = [c for c in matches if c["project_id"] == project_id]
    return _one(local or matches, f"{kind} {_LABEL} field", optional=True)


def _field(session, project_id):
    configs = session.query(
        "select id,key,entity_type,project_id,object_type_id,object_type.name,type.id,type.name,"
        "read_security_roles.id,write_security_roles.id from CustomAttributeConfiguration "
        'where key is "shot_order"').all()
    target = _effective(configs, project_id, "assetversion")
    if target is not None:
        if _key(target["type"]["name"]) != "number":
            raise ValueError(f"The version {_LABEL} field must be numeric.")
        return target, None
    source = _effective(configs, project_id, "task")
    if source is None:
        raise ValueError(f"Configure the Shot {_LABEL} field before creating Dailies.")
    number = _one(session.query('select id,name from CustomAttributeType where name is "number"').all(),
                  "numeric custom attribute type")
    create = dict(key="shot_order", label=_LABEL, entity_type="assetversion", object_type_id=None,
                  project_id=project_id, type=number, default=None, config=json.dumps({"isdecimal": False}),
                  read_security_roles=list(source["read_security_roles"]),
                  write_security_roles=list(source["write_security_roles"]))
    return None, create


def _values(session, field, desired):
    # Query the chosen field and versions in bulk. All IDs have passed _query_id.
    ids = ",".join(f'"{key}"' for key in desired)
    rows = session.query(
        "select configuration_id,entity_id,value from CustomAttributeValue "
        f'where configuration_id is "{_query_id(field)}" and entity_id in ({ids})').all()
    return {row["entity_id"]: row for row in rows}


def _orders(entries):
    desired = {}
    for entry in entries:
        vid = _query_id(entry.version)
        number = entry.row["order"]
        if type(number) is not int or number < 0:
            raise ValueError(f'{entry.row["shot"]} has an invalid {_LABEL}.')
        if vid in desired:
            raise ValueError("A Nightly version occurs more than once. Check the selected shots.")
        desired[vid] = number
    if not desired:
        raise ValueError("No eligible Nightly versions for Dailies.")
    return desired


@dataclass
class ListPlan:
    project_id: str
    title: str
    category_id: str
    existing: object
    current: set
    field: object
    create: dict | None
    desired: dict
    previous: dict

    @property
    def create_field(self):
        return self.create is not None

    @property
    def changes(self):
        return sum(vid not in self.previous or self.previous[vid]["value"] != order
                   for vid, order in self.desired.items())

    def identity(self):
        create = None
        if self.create_field:
            create = dict(self.create, type=_id(self.create["type"]))
            for key in ("read_security_roles", "write_security_roles"):
                create[key] = sorted(_id(role) for role in self.create[key])
        return [self.project_id, self.title, self.category_id, _id(self.existing),
                self.existing["is_open"] if self.existing is not None else None,
                sorted(self.current), _id(self.field), create, list(self.desired.items()),
                sorted((key, value["value"]) for key, value in self.previous.items())]


def plan(session, project, title, entries):
    """Read only. A same-name list must be a subset of the selected Nightlies."""
    match = _TITLE.fullmatch(title)
    if not match:
        raise ValueError("Expected a timestamped Nightly Review title.")
    if match[1] and any(e.row["sequence"] != match[1] for e in entries):
        raise ValueError("The selected versions are outside this sequence review.")
    desired = _orders(entries)
    pid = _query_id(project)
    category = _named(session.query("select id,name from ListCategory").all(),
                      "Dailies", "Dailies list category")
    cid = _query_id(category)
    reviews = session.query(
        "select id,name,category_id,is_open,items.id from AssetVersionList "
        f'where project_id is "{pid}" and category_id is "{cid}" and name is "{title}"').all()
    existing = _named((v for v in reviews if v["category_id"] == cid),
                      title, f"Dailies list {title}", optional=True)
    current = {_id(item) for item in existing["items"]} if existing is not None else set()
    if current - desired.keys():
        raise ValueError(f"{title} already contains other versions. Use a new review timestamp.")
    if existing is not None and not existing["is_open"] and current != desired.keys():
        raise ValueError(f"{title} is closed. Reopen it in Ftrack to add missing versions.")
    field, create = _field(session, pid)
    previous = _values(session, field, desired) if field is not None else {}
    return ListPlan(pid, title, cid, existing, current, field, create, desired, previous)


def _check_cancel(session, cancel):
    if cancel():
        session.rollback()
        raise Cancelled("Stopped before the next change. Preview Create Dailies again to resume.")


def save(session, project, title, entries, planned, cancel):
    """Apply the revalidated plan, preserving existing members and unrelated field values."""
    if (_id(project) != planned.project_id or title != planned.title
            or _orders(entries) != planned.desired):
        raise ValueError("The selected Dailies versions or shot orders changed. Preview again.")
    _check_cancel(session, cancel)
    field = planned.field
    if planned.create_field:
        field = session.create("CustomAttributeConfiguration", planned.create)
        _check_cancel(session, cancel)
        session.commit()
        _check_cancel(session, cancel)

    # Direct values avoid the SDK's cached configuration list for newly created fields.
    if planned.changes:
        for vid, order in planned.desired.items():
            previous = planned.previous.get(vid)
            if previous is None:
                session.create("CustomAttributeValue", dict(configuration_id=_id(field),
                                                            entity_id=vid, value=order))
            elif previous["value"] != order:
                previous["value"] = order
        _check_cancel(session, cancel)
        session.commit()
        saved = _values(session, field, planned.desired)
        if any(vid not in saved or saved[vid]["value"] != order
               for vid, order in planned.desired.items()):
            raise RuntimeError(f"Could not verify version {_LABEL} values. Retry Create Dailies.")

    _check_cancel(session, cancel)
    review = planned.existing
    if review is None:
        review = session.create("AssetVersionList", dict(name=title, project_id=planned.project_id,
                                                        category_id=planned.category_id, is_open=True))
    missing = [e.version for e in entries if _id(e.version) not in planned.current]
    if missing:
        # Ftrack's Versions view may override insertion order with a personal sort.
        review["items"].extend(missing)
        _check_cancel(session, cancel)
        session.commit()
    rid = _query_id(review)
    saved = session.query('select id,name,project_id,category_id,items.id from AssetVersionList '
                          f'where id is "{rid}"').one()
    if (saved["project_id"] != planned.project_id or saved["category_id"] != planned.category_id
            or saved["name"] != title or {_id(item) for item in saved["items"]} != planned.desired.keys()):
        raise RuntimeError("Could not verify the Dailies list. Check it in Ftrack before retrying.")
    return session.server_url.rstrip("/") + f"/#view=versions_v1&itemId=projects&entityId={rid}&entityType=list"
