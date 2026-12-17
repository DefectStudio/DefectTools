"""Offline Dailies list and numeric version order tests. No SDK or network."""

from copy import deepcopy
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


_source = Path(__file__).resolve().parents[1] / "Content" / "Python"
with patch.object(sys, "path", [str(_source)] + sys.path):
    import qwt_nightly_list as reviews


TITLE = "Nightly Review - 20261216 - 2051 - 02"


def entry(vid, order):
    return SimpleNamespace(row=dict(shot="EVO_000_" + vid, order=order), version=dict(id=vid))


def field(uid, pid="show", kind="assetversion", datatype="number"):
    shot = kind == "task"
    return dict(id=uid, key="shot_order", entity_type=kind, project_id=pid,
                object_type_id="shot" if shot else None,
                object_type=dict(name="Shot") if shot else None,
                type=dict(name=datatype, id=datatype),
                read_security_roles=[dict(id="b"), dict(id="a")],
                write_security_roles=[dict(id="c")])


class Rows(list):
    def all(self):
        return self

    def one(self):
        row, = self
        return row


class FakeSession:
    server_url = "https://example.invalid/"

    def __init__(self):
        self.db = dict(ListCategory=[dict(id="category", name="Dailies")],
                       AssetVersionList=[], CustomAttributeType=[dict(name="number", id="num")],
                       CustomAttributeConfiguration=[field("shot-order", kind="task")],
                       CustomAttributeValue=[])
        self.commits = self.rollbacks = self.creates = 0
        self.reads = []
        self.fail_verify = None

    def query(self, text):
        self.reads.append(text)
        table = text.split(" from ")[1].split()[0]
        rows = self.db[table]
        for key, expected in re.findall(r'(\w+) is "([^"]+)"', text):
            rows = [r for r in rows if r[key] == expected]
        if "entity_id in" in text:
            ids = re.findall(r'"([^"]+)"', text.split("entity_id in")[1])
            rows = [r for r in rows if r["entity_id"] in ids]
        if table == self.fail_verify and self.commits:
            if table == "CustomAttributeValue":
                return Rows([])
            return Rows([dict(rows[0], items=[])])
        return Rows(rows)

    def create(self, table, data):
        self.creates += 1
        row = dict(data, id=f"created-{self.creates}")
        if table == "AssetVersionList":
            row["items"] = []
        self.db[table].append(row)
        return row

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class DailiesListTests(unittest.TestCase):
    def setUp(self):
        self.session = FakeSession()
        self.db = self.session.db
        self.fields = self.db["CustomAttributeConfiguration"]
        self.lists = self.db["AssetVersionList"]
        self.values = self.db["CustomAttributeValue"]
        self.project = dict(id="show")
        self.entries = [entry("0200", 2), entry("0010", 10), entry("0020", 10),
                        entry("0300", 999), entry("0400", 9999)]

    def plan(self, title=TITLE):
        return reviews.plan(self.session, self.project, title, self.entries)

    def save(self, planned, cancel=lambda: False):
        return reviews.save(self.session, self.project, TITLE, self.entries, planned, cancel)

    def existing(self, items, is_open=True):
        review = dict(id="existing", project_id="show", category_id="category",
                      name=TITLE, is_open=is_open, items=items)
        self.lists.append(review)
        return review

    def test_preview_and_first_save_then_noop_retry(self):
        before = deepcopy(self.db)
        plan = self.plan()
        self.assertEqual(self.db, before)
        self.assertEqual(self.session.commits, 0)
        self.assertIsNone(plan.existing)
        self.assertTrue(plan.create_field)
        self.assertEqual(plan.changes, 5)
        json.dumps(plan.identity(), allow_nan=False)
        self.fields[0]["read_security_roles"].reverse()
        self.assertEqual(self.plan().identity(), plan.identity())
        url = self.save(plan)
        source, target = self.fields
        self.assertEqual(target["project_id"], "show")
        self.assertEqual(target["entity_type"], "assetversion")
        self.assertEqual(target["type"]["name"], "number")
        self.assertEqual(target["key"], "shot_order")
        self.assertEqual(target["label"], "Shot Order Number")
        self.assertIsNone(target["default"])
        for key in ("read_security_roles", "write_security_roles"):
            self.assertCountEqual(source[key], target[key])
        review, = self.lists
        self.assertTrue(review["is_open"])
        self.assertEqual(review["items"], [e.version for e in self.entries])
        self.assertEqual([(x["entity_id"], x["value"]) for x in self.values],
                         [(e.version["id"], e.row["order"]) for e in self.entries])
        self.assertEqual(url, self.session.server_url + "#view=versions_v1&itemId=projects&entityId="
                         + review["id"] + "&entityType=list")
        writes = self.session.commits
        retry = self.plan()
        self.assertFalse(retry.create_field)
        self.assertEqual(retry.changes, 0)
        self.assertEqual(self.save(retry), url)
        self.assertEqual(self.session.commits, writes)
        self.assertEqual(len(self.lists), 1)

    def test_partial_review_repair_updates_only_the_chosen_field_and_versions(self):
        self.fields.extend([field("foreign", "other"), field("global", None), field("local")])
        review = self.existing([self.entries[0].version])
        self.values.extend([dict(configuration_id="local", entity_id="0200", value=300),
                            dict(configuration_id="global", entity_id="0200", value=70),
                            dict(configuration_id="local", entity_id="8888", value=900)])
        plan = self.plan()
        self.assertEqual(plan.current, {"0200"})
        self.assertEqual(plan.field["id"], "local")
        self.save(plan)
        self.assertEqual([x["value"] for x in self.values[:3]], [2, 70, 900])
        self.assertEqual(review["items"], [e.version for e in self.entries])
        self.assertEqual(len(self.lists), 1)

    def test_same_title_foreign_project_or_different_category_unchanged(self):
        foreign = self.existing([dict(id="other")])
        foreign["project_id"] = "foreign"
        another = self.existing([])
        another["category_id"] = "other"
        self.save(self.plan())
        self.assertEqual(foreign["items"], [dict(id="other")])
        self.assertFalse(another["items"])
        self.assertEqual(len(self.lists), 3)

    def test_conflicts_closed_and_ambiguous_lists_guarded(self):
        existing = self.existing([dict(id="other")])
        with self.assertRaisesRegex(ValueError, "other versions"):
            self.plan()
        existing.update(items=[], is_open=False)
        with self.assertRaisesRegex(ValueError, "closed"):
            self.plan()
        self.existing([])
        with self.assertRaisesRegex(ValueError, "one Dailies list"):
            self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_changed_review_values_and_permissions_invalidate_plan(self):
        review = self.existing([e.version for e in self.entries])
        identity = self.plan().identity()
        review["is_open"] = False
        self.assertNotEqual(identity, self.plan().identity())
        review["is_open"] = True
        self.fields[0]["write_security_roles"].clear()
        self.assertNotEqual(identity, self.plan().identity())
        self.save(self.plan())
        identity = self.plan().identity()
        self.values[0]["value"] = 777
        self.assertNotEqual(identity, self.plan().identity())

    def test_invalid_or_duplicate_configuration_guards(self):
        self.fields.append(field("wrong", datatype="text"))
        with self.assertRaisesRegex(ValueError, "numeric"):
            self.plan()
        self.fields.append(field("second"))
        with self.assertRaisesRegex(ValueError, "one assetversion"):
            self.plan()
        self.fields.clear()
        with self.assertRaisesRegex(ValueError, "Configure the Shot"):
            self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_empty_duplicate_or_unsafe_input_blocked(self):
        self.plan(title="Nightly Review - 20261216 - 2051")
        with self.assertRaises(ValueError):
            self.plan(title='Nightly Review - 20261216 - 2051"')
        for bad in [[], [entry("x", 0), entry("x", 2)], [entry('bad"', 1)],
                    [entry("x", True)], [entry("x", -1)], [entry("x", "2")]]:
            self.entries = bad
            with self.assertRaises(ValueError):
                self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_cancel_prevents_first_write_or_list_after_saved_metadata(self):
        self.fields.append(field("local"))
        with self.assertRaises(reviews.Cancelled):
            self.save(self.plan(), lambda: True)
        self.assertFalse(self.session.creates)
        with self.assertRaises(reviews.Cancelled):
            self.save(self.plan(), lambda: self.session.commits > 0)
        self.assertFalse(self.lists)
        self.assertEqual(len(self.values), 5)
        self.save(self.plan())
        self.assertEqual(len(self.values), 5)
        self.assertEqual(len(self.lists), 1)

    def test_failed_order_verification_holds_review(self):
        self.session.fail_verify = "CustomAttributeValue"
        with self.assertRaisesRegex(RuntimeError, "verify version"):
            self.save(self.plan())
        self.assertFalse(self.lists)

    def test_failed_membership_verification_reports_error(self):
        self.session.fail_verify = "AssetVersionList"
        with self.assertRaisesRegex(RuntimeError, "verify the Dailies list"):
            self.save(self.plan())

    def test_large_review_uses_bulk_order_queries(self):
        self.entries = [entry(str(1000 + i), i) for i in range(194)]
        self.fields.append(field("global", None))
        self.save(self.plan())
        self.assertEqual(len(self.values), 194)
        self.assertEqual(self.session.commits, 2)
        self.assertEqual(sum(" from CustomAttributeValue " in q for q in self.session.reads), 2)


if __name__ == "__main__":
    unittest.main()
