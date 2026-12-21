"""Offline Dailies tests. Only the Shot list and its membership may change."""

from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch


_source = Path(__file__).resolve().parents[1] / "Content" / "Python"
with patch.object(sys, "path", [str(_source)] + sys.path):
    import qwt_nightly_list as reviews
    from qwt_nightly_dailies import Entry


TITLE = "Shot Dailies - Full Show - 20261216 - 2051 - 02"


def entry(sid, order):
    name = "EVO_000_" + sid
    row = dict(sequence="EVO", shot=name, order=order, active=True)
    shot = dict(id=sid, name=name, parent_id="seq", status=dict(name="Reviewed"),
                custom_attributes=dict(shot_order=order))
    return Entry(row, shot)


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
                       TypedContextList=[], AssetVersionList=[])
        self.commits = self.rollbacks = self.creates = 0
        self.reads = []
        self.fail_verify = False
        self.pending = []

    def query(self, text):
        self.reads.append(text)
        table = text.split(" from ")[1].split()[0]
        if table not in ("ListCategory", "TypedContextList"):
            raise AssertionError(f"Unexpected list query: {text}")
        rows = self.db[table]
        for key, expected in re.findall(r'(\w+) is "([^"]+)"', text):
            rows = [r for r in rows if r[key] == expected]
        if self.fail_verify and table == "TypedContextList" and self.commits:
            return Rows([dict(rows[0], items=[])])
        return Rows(rows)

    def create(self, table, data):
        if table != "TypedContextList":
            raise AssertionError(f"Unexpected write to {table}")
        self.creates += 1
        row = dict(data, id=f"created-{self.creates}", items=[])
        self.pending.append(row)
        return row

    def commit(self):
        self.db["TypedContextList"].extend(self.pending)
        self.pending.clear()
        self.commits += 1

    def rollback(self):
        self.pending.clear()
        self.rollbacks += 1


class DailiesListTests(unittest.TestCase):
    def setUp(self):
        self.session = FakeSession()
        self.db = self.session.db
        self.lists = self.db["TypedContextList"]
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
        self.assertEqual(plan.desired, {e.shot["id"]: e.row["order"] for e in self.entries})
        json.dumps(plan.identity(), allow_nan=False)
        self.assertEqual(self.plan().identity(), plan.identity())
        url = self.save(plan)
        review, = self.lists
        self.assertTrue(review["is_open"])
        self.assertEqual(review["name"], TITLE)
        self.assertEqual(review["category_id"], "category")
        self.assertEqual(review["project_id"], "show")
        self.assertEqual(review["items"], [e.shot for e in self.entries])
        self.assertEqual(url, self.session.server_url + "#view=tasks&itemId=projects&entityId="
                         + review["id"] + "&entityType=list")
        self.assertEqual(self.session.commits, 1)
        retry = self.plan()
        self.assertEqual(retry.current, set(plan.desired))
        self.assertEqual(self.save(retry), url)
        self.assertEqual(self.session.commits, 1)
        self.assertEqual(len(self.lists), 1)

    def test_partial_review_repair_only_appends_missing_shots(self):
        review = self.existing([self.entries[0].shot])
        plan = self.plan()
        self.assertEqual(plan.current, {"0200"})
        self.save(plan)
        self.assertEqual(review["items"], [e.shot for e in self.entries])
        self.assertEqual(len(self.lists), 1)
        self.assertEqual(self.session.creates, 0)

    def test_legacy_version_lists_and_notes_are_untouched(self):
        self.db["AssetVersionList"].append(dict(id="old", name="Nightly Review - 20261216 - 2051 - 02",
                                                 items=[dict(id="legacy-version")]))
        self.entries[0].shot["notes"] = [dict(id="note", content="Shot feedback")]
        self.entries[0].shot["custom_attributes"]["shot_order"] = 13
        versions = deepcopy(self.db["AssetVersionList"])
        shots = deepcopy([e.shot for e in self.entries])
        self.save(self.plan())
        self.assertEqual(self.db["AssetVersionList"], versions)
        self.assertEqual([e.shot for e in self.entries], shots)
        self.assertEqual(self.lists[0]["items"], shots)
        self.assertFalse(any("CustomAttribute" in q for q in self.session.reads))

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
        with self.assertRaises(ValueError):
            self.plan()
        existing.update(items=[], is_open=False)
        with self.assertRaisesRegex(ValueError, "closed"):
            self.plan()
        self.existing([])
        with self.assertRaises(ValueError):
            self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_duplicate_members_in_an_existing_review_are_rejected(self):
        self.existing([self.entries[0].shot, self.entries[0].shot])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.plan()
        self.assertEqual(self.session.commits, 0)

    def test_closed_complete_review_needs_no_changes(self):
        self.existing([e.shot for e in self.entries], is_open=False)
        self.save(self.plan())
        self.assertEqual(self.session.commits, 0)

    def test_membership_and_state_invalidate_plan(self):
        review = self.existing([e.shot for e in self.entries])
        identity = self.plan().identity()
        review["is_open"] = False
        self.assertNotEqual(identity, self.plan().identity())
        review["is_open"] = True
        review["items"].pop()
        self.assertNotEqual(identity, self.plan().identity())

    def test_title_must_identify_the_selected_sequence(self):
        self.plan("Shot Dailies - EVO - 20261216 - 2051")
        for prefix in ("TOR", "ZZZ", "tor"):
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                self.plan(f"Shot Dailies - {prefix} - 20261216 - 2051")
        self.assertEqual(self.session.creates, 0)

    def test_empty_duplicate_or_unsafe_input_blocked(self):
        self.plan(title="Shot Dailies - Full Show - 20261216 - 2051")
        for title in (TITLE + '"', TITLE.replace("Full Show", "Other Show"), "Nightly Shots - 20261216 - 2051"):
            with self.assertRaises(ValueError):
                self.plan(title)
        for bad in [[], [entry("0010", 0), entry("0010", 2)], [entry('bad"', 1)],
                    [entry("0010", True)], [entry("0010", -1)], [entry("0010", "2")]]:
            self.entries = bad
            with self.assertRaises(ValueError):
                self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_inactive_shot_cannot_be_added(self):
        self.entries[0].row["active"] = False
        with self.assertRaises(ValueError):
            self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_cannot_substitute_a_task_or_wrongly_named_shot(self):
        class Task(dict):
            entity_type = "Task"

        selected = self.entries[0]
        for obj in [Task(selected.shot), dict(selected.shot, name="EVO_000_9999")]:
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                self.entries[0] = Entry(selected.row, obj)
                self.plan()
        self.assertEqual(self.session.creates, 0)

    def test_cancel_prevents_list_write_and_commit(self):
        with self.assertRaises(reviews.Cancelled):
            self.save(self.plan(), lambda: True)
        self.assertFalse(self.session.creates)
        with self.assertRaises(reviews.Cancelled):
            self.save(self.plan(), lambda: self.session.creates > 0)
        self.assertEqual(self.session.commits, 0)
        self.assertGreater(self.session.rollbacks, 0)
        self.assertFalse(self.session.pending)
        self.assertFalse(self.lists)

    def test_changed_selection_prevents_first_write(self):
        plan = self.plan()
        self.entries.reverse()
        with self.assertRaises(ValueError):
            self.save(plan)
        self.entries.pop()
        with self.assertRaises(ValueError):
            self.save(plan)
        self.assertEqual(self.session.creates, 0)

    def test_failed_membership_verification_reports_error(self):
        self.session.fail_verify = True
        with self.assertRaisesRegex(RuntimeError, "verify"):
            self.save(self.plan())

    def test_verification_rejects_a_task_even_for_the_expected_id(self):
        class Task(dict):
            entity_type = "Task"

        review = self.existing([e.shot for e in self.entries])
        plan = self.plan()
        review["items"][0] = Task(review["items"][0], name="Nightly")
        with self.assertRaisesRegex(RuntimeError, "verify"):
            self.save(plan)
        self.assertEqual(self.session.commits, 0)

    def test_large_review_uses_bulk_membership_queries(self):
        self.entries = [entry(str(1000 + i), i) for i in range(194)]
        self.save(self.plan())
        self.assertEqual(len(self.lists[0]["items"]), 194)
        self.assertEqual(self.session.commits, 1)
        self.assertEqual(sum(" from TypedContextList " in q for q in self.session.reads), 2)


if __name__ == "__main__":
    unittest.main()
