"""Expose shot order as a numeric version attribute for ftrack's Versions view."""

import json
import math
from dataclasses import dataclass


KEY = "shot_order"
LABEL = "Shot Order Number"


def _effective(configurations, project_id, entity_type):
    matches = [c for c in configurations if c["entity_type"] == entity_type
               and c["project_id"] in (None, project_id)
               and (c["object_type_id"] is None if entity_type == "assetversion"
                    else c["object_type"] and c["object_type"]["name"].casefold() == "shot")]
    local = [c for c in matches if c["project_id"] == project_id]
    matches = local or matches
    if len(matches) > 1:
        raise ValueError(f"Multiple {LABEL} configurations apply to {entity_type}. Check ftrack settings.")
    return matches[0] if matches else None


def _values(session, configuration_id, version_ids):
    quoted = ",".join(f'"{version_id}"' for version_id in version_ids)
    values = session.query(
        "select configuration_id,entity_id,value from CustomAttributeValue "
        f'where configuration_id is "{configuration_id}" and entity_id in ({quoted})').all()
    return {v["entity_id"]: v for v in values}


@dataclass
class OrderPlan:
    configuration: object
    create: dict | None
    items: tuple

    def identity(self):
        create = None
        if self.create is not None:
            create = dict(self.create)
            create["type"] = create["type"]["id"]
            for key in ("read_security_roles", "write_security_roles"):
                create[key] = sorted(role["id"] for role in create[key])
        return [self.configuration["id"] if self.configuration is not None else None,
                create, [[version_id, order, previous["value"] if previous is not None else None]
                         for version_id, order, previous in self.items]]

    @property
    def changes(self):
        return sum(previous is None or previous["value"] != order
                   for _, order, previous in self.items)


def plan(session, project, entries):
    """Read-only plan; manifest order wins, bypass uses the existing shot value."""
    desired = []
    for entry in entries:
        order = entry.row["order"]
        if order is None and entry.shot is not None:
            order = entry.shot["custom_attributes"].get(KEY)
        if order is None:
            continue
        if isinstance(order, bool) or not isinstance(order, (int, float)) or not math.isfinite(order):
            raise ValueError(f'{entry.row["shot"]} has an invalid numeric {LABEL}.')
        desired.append((entry.version["id"], order))
    if not desired:
        return OrderPlan(None, None, ())

    configurations = session.query(
        "select id,key,entity_type,project_id,object_type_id,object_type.name,type.id,type.name,"
        "read_security_roles.id,write_security_roles.id from CustomAttributeConfiguration "
        f'where key is "{KEY}"').all()
    configuration = _effective(configurations, project["id"], "assetversion")
    create = None
    previous = {}
    if configuration is not None:
        if configuration["type"]["name"].casefold() != "number":
            raise ValueError(f"The version {LABEL} field must be a number, not text.")
        previous = _values(session, configuration["id"], [v for v, _ in desired])
    else:
        source = _effective(configurations, project["id"], "task")
        if source is None:
            raise ValueError(f"Configure the project's Shot {LABEL} field before creating Dailies.")
        types = session.query('select id,name from CustomAttributeType where name is "number"').all()
        if len(types) != 1:
            raise ValueError("Expected one numeric custom attribute type in ftrack.")
        create = dict(key=KEY, label=LABEL, entity_type="assetversion", object_type_id=None,
                      project_id=project["id"], type=types[0], default=None,
                      config=json.dumps({"isdecimal": False}),
                      read_security_roles=list(source["read_security_roles"]),
                      write_security_roles=list(source["write_security_roles"]))
    return OrderPlan(configuration, create,
                     tuple((v, order, previous.get(v)) for v, order in desired))


def save(session, planned):
    """Save and re-query only version metadata; never upload or change shots."""
    if not planned.items:
        return
    configuration = planned.configuration
    if configuration is None:
        configuration = session.create("CustomAttributeConfiguration", planned.create)
        session.commit()
    changed = False
    for version_id, order, previous in planned.items:
        if previous is None:
            # Direct values avoid the API proxy's cached configuration list.
            session.create("CustomAttributeValue", dict(configuration_id=configuration["id"],
                                                        entity_id=version_id, value=order))
            changed = True
        elif previous["value"] != order:
            previous["value"] = order
            changed = True
    if changed:
        session.commit()
    saved = _values(session, configuration["id"], [v for v, _, _ in planned.items])
    if any(v not in saved or saved[v]["value"] != order for v, order, _ in planned.items):
        raise RuntimeError(f"Could not verify version {LABEL} values. Retry Create Dailys.")
