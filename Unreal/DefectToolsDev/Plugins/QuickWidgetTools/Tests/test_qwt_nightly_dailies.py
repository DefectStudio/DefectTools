"""End-to-end Shot Dailies tests with synthetic Unreal data and a memory-only Ftrack."""

from copy import deepcopy
from datetime import datetime
from pathlib import Path
import re
import sys
import threading
import unittest
from unittest.mock import Mock, patch

_here = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(_here.parent / "Content" / "Python"), str(_here)] + sys.path):
    import qwt_nightly_dailies as dailies
    import qwt_nightly_bridge as bridge
    from test_qwt_nightly_list import FakeSession, Rows


TITLE = "Shot Dailies - Full Show - 20261218 - 1105"


class Session(FakeSession):
    api_user = "testing"

    def __init__(self):
        super().__init__()
        self.db.update(
            Project=[dict(id="show", status="active", name="demo", full_name="Demo Show")],
            Folder=[dict(id="root", name="Sequences", parent_id="show")],
            Sequence=[dict(id="seq", name="EVO", parent_id="root")],
            Shot=[])

    def query(self, text):
        table = text.split(" from ")[1].split()[0]
        if (table not in ("Project", "Folder", "Sequence", "Shot", "ListCategory", "TypedContextList")
                or re.search(r"\b(?:assets?|versions?|tasks?|components?|thumbnail_id)\b", text, re.I)):
            raise AssertionError(f"Shot Dailies must never inspect versions, assets, tasks or media: {text}")
        if table in ("Project", "Folder", "Sequence", "Shot"):
            self.reads.append(text)
            rows = self.db[table]
            if table == "Shot":
                parent = re.search(r'parent_id is "([^"]+)"', text)
                if parent:
                    rows = [s for s in rows if s["parent_id"] == parent[1]]
            return Rows(rows)
        return super().query(text)


class DailiesTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.db = self.session.db
        self.req = dict(show="demo", project_id="show", shots=[], folder=None, rows=[])
        self.add("EVO_000_0010", 9999)
        self.clock = self.enterContext(patch.object(dailies, "datetime", wraps=datetime))
        self.clock.now.return_value = datetime(2026, 12, 18, 11, 5, 59)

    def add(self, name, order, active=True, parent="seq"):
        self.req["shots"].append(dict(shot=name, sequence=name[:3], active=active, order=order))
        self.db["Shot"].append(dict(id=name, name=name, parent_id=parent, status=dict(name="Reviewed"),
                                    custom_attributes=dict(shot_order=order)))
        return self.db["Shot"][-1]

    def run_action(self, token=None, cancel=lambda: False):
        req = dict(self.req, action="dailies" if token else "preview_dailies", token=token)
        return dailies.execute(self.session, req, lambda *args: None, cancel)

    def test_ordered_shot_list_without_a_gather_then_noop_retry(self):
        self.add("EVO_000_0070", 10)
        self.add("EVO_001_0050", 2)
        self.add("EVO_000_0050", 2)
        self.add("EVO_000_0080", 999)
        self.add("EVO_000_0040", 1, False)
        self.add("EVO_000_0090", 4)["status"]["name"] = "Omitted"
        self.add("ZZZ_000_0050", 0)
        previous = deepcopy(self.db)
        plan = self.run_action()
        self.assertEqual(self.db, previous)
        self.assertEqual(self.session.commits, 0)
        self.assertEqual(plan["eligible"], 5)
        self.assertIn(TITLE, plan["summary"])
        self.assertFalse(any("AssetVersion" in q for q in self.session.reads))
        result = self.run_action(plan["token"])
        self.assertIn("#view=tasks&itemId=projects", result["url"])
        self.assertIn("entityType=list", result["url"])
        self.assertEqual(self.db["Shot"], previous["Shot"])
        self.assertEqual(self.db["AssetVersionList"], [])
        listed, = self.db["TypedContextList"]
        self.assertEqual(listed["name"], TITLE)
        self.assertEqual([s["id"] for s in listed["items"]], ["EVO_" + n for n in
                          ("000_0050", "001_0050", "000_0070", "000_0080", "000_0010")])
        self.assertEqual([s["custom_attributes"]["shot_order"] for s in listed["items"]],
                         [2, 2, 10, 999, 9999])
        commits = self.session.commits
        self.run_action(self.run_action()["token"])
        self.assertEqual(self.session.commits, commits)
        self.assertEqual(len(self.db["TypedContextList"]), 1)

    def test_show_includes_multiple_sequences_and_shots_without_media(self):
        self.add("EVO_000_0020", 20)
        self.db["Sequence"].append(dict(id="pod", name="POD", parent_id="root"))
        self.add("POD_000_0090", 5, parent="pod")
        plan = self.run_action()
        self.assertEqual(plan["eligible"], 3)
        self.assertTrue(self.run_action(plan["token"])["ok"])
        listed, = self.db["TypedContextList"]
        self.assertEqual([s["id"] for s in listed["items"]], ["POD_000_0090", "EVO_000_0020", "EVO_000_0010"])
        self.assertFalse(any("AssetVersion" in q for q in self.session.reads))

    def test_stale_show_gather_does_not_filter_or_name_the_list(self):
        self.add("EVO_000_0020", 5)
        before = self.run_action()
        folder = _here / "_output" / "20240101_0130_heroMP4s"
        self.req.update(folder=str(folder), rows=[dict(sequence="EVO", shot="EVO_000_0010",
                                                     path=str(folder / "missing.mp4"), size=99)])
        self.assertEqual(self.run_action()["token"], before["token"])
        self.assertTrue(self.run_action(before["token"])["ok"])
        listed, = self.db["TypedContextList"]
        self.assertEqual(listed["name"], TITLE)
        self.assertEqual(len(listed["items"]), 2)

    def test_play_latest_is_independent_of_department_publishes(self):
        plan = self.run_action()
        self.db["AssetVersion"] = [dict(id="lighting", is_published=True)]
        self.assertEqual(self.run_action()["token"], plan["token"])
        self.assertTrue(self.run_action(plan["token"])["ok"])
        listed, = self.db["TypedContextList"]
        self.assertEqual(listed["items"], self.db["Shot"])
        self.assertEqual(self.session.creates, 1)

    def test_preview_minute_survives_confirmation_after_rollover(self):
        plan = self.run_action()
        self.clock.now.return_value = datetime(2026, 12, 19, 0, 1)
        self.assertTrue(self.run_action(plan["token"])["ok"])
        self.assertEqual(self.db["TypedContextList"][0]["name"], TITLE)
        self.assertIn("Shot Dailies - Full Show - 20261219 - 0001", self.run_action()["summary"])

    def test_show_opens_first_eligible_shot_across_sequences_on_save_and_retry(self):
        self.db["Sequence"].append(dict(id="pod", name="POD", parent_id="root"))
        self.add("EVO_000_0020", 20)
        self.add("POD_000_0030", 1, parent="pod", active=False)
        self.add("EVO_000_0040", 2)["status"]["name"] = "Omitted"
        self.add("POD_000_0050", 7, parent="pod")["id"] = "first-pod"
        self.add("POD_000_0060", 3, parent="pod")
        self.db["Shot"].pop()  # Missing in ftrack.
        preview = self.run_action()
        self.assertNotIn("first_shot_id", preview)
        saved = self.run_action(preview["token"])
        listed, = self.db["TypedContextList"]
        self.assertEqual([s["id"] for s in listed["items"]], ["first-pod", "EVO_000_0020", "EVO_000_0010"])
        listed["items"].reverse()
        retry = self.run_action(self.run_action()["token"])
        for result in (saved, retry):
            self.assertEqual(result["first_shot_id"], "first-pod")
            self.assertEqual(result["first_shot_name"], "POD_000_0050")
            self.assertIn("Notes and Versions", result["summary"])
            self.assertIn("All versions", result["summary"])
        self.assertEqual(self.session.commits, 1)

    def test_existing_version_review_never_changes_shot_list_creation(self):
        self.db["AssetVersionList"].append(dict(id="old", name="Nightly Review - 20261218 - 1105",
                                                 project_id="show", category_id="category", is_open=True,
                                                 items=[dict(id="old-version")]))
        old = deepcopy(self.db["AssetVersionList"])
        self.assertTrue(self.run_action(self.run_action()["token"])["ok"])
        self.assertEqual(self.db["AssetVersionList"], old)
        self.assertEqual(len(self.db["TypedContextList"]), 1)
        self.assertFalse(any("AssetVersionList" in q for q in self.session.reads))

    def test_changed_list_membership_requires_new_confirmation(self):
        plan = self.run_action()
        self.db["TypedContextList"].append(dict(id="new-list", name=TITLE, project_id="show",
                                               category_id="category", is_open=True, items=self.db["Shot"][:]))
        with self.assertRaises(ValueError):
            self.run_action(plan["token"])
        self.assertEqual(self.session.commits, 0)

    def test_no_matching_active_non_omitted_shots_prevents_writes(self):
        self.db["Shot"][0]["status"]["name"] = "Omitted"
        self.add("EVO_000_0060", 5)
        self.db["Shot"][-1]["status"]["name"] = "Omitted from cut"
        self.add("EVO_000_0070", 6, parent="other-sequence")
        self.add("EVO_000_0080", 7, active=False)
        self.add("EVO_000_0090", 8)
        self.db["Shot"].pop()
        result = self.run_action()
        self.assertFalse(result["ok"])
        self.assertFalse(result.get("token"))
        self.assertEqual(result["eligible"], 0)
        self.assertEqual(self.session.creates, 0)

    def test_duplicate_shot_match_blocks_writes(self):
        self.db["Shot"].append(dict(self.db["Shot"][0], id="duplicate"))
        with self.assertRaisesRegex(ValueError, "Expected one"):
            self.run_action()
        self.assertEqual(self.session.creates, 0)

    def test_order_and_eligibility_changes_require_new_confirmation(self):
        self.add("EVO_000_0020", 9)
        token = self.run_action()["token"]
        self.req["shots"][0]["order"] = 999
        with self.assertRaises(ValueError):
            self.run_action(token)
        token = self.run_action()["token"]
        self.req["shots"][0]["active"] = False
        with self.assertRaises(ValueError):
            self.run_action(token)
        self.assertEqual(self.session.creates, 0)

    def test_changed_ftrack_shot_order_warns_and_dailies_never_overwrites_it(self):
        token = self.run_action()["token"]
        shot = self.db["Shot"][0]
        shot["custom_attributes"]["shot_order"] = 17
        with self.assertRaises(ValueError):
            self.run_action(token)
        plan = self.run_action()
        self.assertTrue(any("order differs" in line.lower() for line in plan["details"]))
        self.assertTrue(self.run_action(plan["token"])["ok"])
        self.assertEqual(shot["custom_attributes"]["shot_order"], 17)

    def test_tampered_preview_token_is_rejected(self):
        token = self.run_action()["token"]
        for bad in ("untrusted", token + "a", token.replace("20261218", "20261217"), "20261895_2715:" + "a" * 64):
            with self.subTest(token=bad), self.assertRaises(ValueError):
                self.run_action(bad)
        self.assertEqual(self.session.creates, 0)

    def test_account_changes_and_cancellation(self):
        token = self.run_action()["token"]
        self.session.api_user = "someone-else"
        with self.assertRaises(ValueError):
            self.run_action(token)
        self.assertTrue(self.run_action(token, lambda: True)["cancelled"])
        self.req["project_id"] = "wrong-show"
        with self.assertRaisesRegex(ValueError, "project changed"):
            self.run_action()
        self.assertEqual(self.session.creates, 0)

    def test_worker_rejects_dailies_without_token(self):
        with self.assertRaisesRegex(RuntimeError, "Confirm the preview"):
            bridge.run(sys.executable, dict(action="dailies"), Mock(), threading.Event())
