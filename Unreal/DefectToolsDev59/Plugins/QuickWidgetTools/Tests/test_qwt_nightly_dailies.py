"""End-to-end Dailies tests with synthetic shot assets and a memory-only Ftrack."""

from copy import deepcopy
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import Mock, patch

_here = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(_here.parent / "Content" / "Python"), str(_here)] + sys.path):
    import qwt_nightly_dailies as dailies
    import qwt_nightly_bridge as bridge
    from test_qwt_nightly_list import FakeSession, Rows, field


class Session(FakeSession):
    api_user = "testing"

    def __init__(self):
        super().__init__()
        self.db.update(
            Project=[dict(id="show", status="active", name="demo", full_name="Demo Show")],
            Folder=[dict(id="root", name="Sequences", parent_id="show")],
            Sequence=[dict(id="seq", name="EVO", parent_id="root")],
            Shot=[], AssetVersion=[])
        self.db["CustomAttributeConfiguration"].append(field("version-order"))

    def query(self, text):
        table = text.split(" from ")[1].split()[0]
        if table in ("Project", "Folder", "Sequence", "Shot", "AssetVersion"):
            self.reads.append(text)
            return Rows(self.db[table][:1] if "limit 1" in text else self.db[table])
        return super().query(text)


class DailiesTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.db = self.session.db
        self.folder = Path("missing") / "20261216_2051_heroMP4s_02"
        self.req = dict(show="demo", project_id="show", shots=[], folder=str(self.folder), rows=[])
        self.v = self.add("EVO_000_0010", 9999)

    def add(self, name, order, active=True):
        shot = dict(shot=name, sequence=name[:3])
        self.req["shots"].append(dict(shot, active=active, order=order))
        filename = name + "_beauty.mp4"
        self.req["rows"].append(dict(shot, path=str(self.folder / filename), size=22))
        self.db["Shot"].append(dict(id=name, name=name, parent_id="seq", status=dict(name="Reviewed")))
        component = dict(id="c-" + name, name="ftrackreview-mp4", size=22,
                         component_locations=[dict(location=dict(name="ftrack.server"))])
        item = dict(id="v-" + name, version=3, comment=f"Nightly | {self.folder.name} | {filename}",
                    thumbnail_id="thumb", is_published=True, components=[component],
                    task_id="t-" + name, task=dict(id="t-" + name, name="Nightly", parent_id=name),
                    asset=dict(id="a-" + name, name="Nightly", type=dict(name="Render"), parent=dict(id=name)))
        self.db["AssetVersion"].append(item)
        return item

    def run_action(self, token=None, cancel=lambda: False):
        req = dict(self.req, action="dailies" if token else "preview_dailies", token=token)
        return dailies.execute(self.session, req, lambda *args: None, cancel)

    def test_ordered_partial_save_and_retry_without_local_files(self):
        self.add("EVO_000_0070", 10)
        self.add("EVO_001_0050", 2)
        self.add("EVO_000_0050", 2)
        self.add("EVO_000_0080", 999)
        self.add("EVO_000_0040", 1, False)
        self.add("EVO_000_0090", 4)["is_published"] = False
        self.add("ZZZ_000_0050", 0)
        previous = deepcopy(self.db)
        plan = self.run_action()
        self.assertEqual(self.db, previous)
        self.assertEqual(self.session.commits, 0)
        self.assertEqual(plan["eligible"], 5)
        self.assertIn("Nightly Review - 20261216 - 2051 - 02", plan["summary"])
        self.assertEqual(sum(" from AssetVersion " in q for q in self.session.reads), 1)
        result = self.run_action(plan["token"])
        self.assertIn("entityType=list", result["url"])
        self.assertEqual(self.db["AssetVersion"], previous["AssetVersion"])
        self.assertEqual(self.db["Shot"], previous["Shot"])
        listed, = self.db["AssetVersionList"]
        self.assertEqual([v["id"] for v in listed["items"]], ["v-EVO_" + n for n in
                          ("000_0050", "001_0050", "000_0070", "000_0080", "000_0010")])
        self.assertEqual([v["value"] for v in self.db["CustomAttributeValue"]], [2, 2, 10, 999, 9999])
        commits = self.session.commits
        self.run_action(self.run_action()["token"])
        self.assertEqual(self.session.commits, commits)
        self.assertEqual(len(self.db["AssetVersionList"]), 1)

    def test_server_fallback_never_mixes_other_nights(self):
        self.req.update(folder=None, rows=[])
        self.add("EVO_000_0040", 12)["comment"] = "Nightly | 20260101_1030_heroMP4s | 012_beauty.mp4"
        plan = self.run_action()
        self.assertEqual(plan["eligible"], 1)
        self.assertIn("Latest published Ftrack batch", plan["summary"])
        self.assertEqual(self.session.creates, 0)

    def test_no_server_fallback_with_unpublished_local_batch(self):
        self.v["comment"] = "Nightly | 20260101_1030_heroMP4s | old_beauty.mp4"
        self.assertFalse(self.run_action()["ok"])
        self.assertFalse(any("limit 1" in query for query in self.session.reads))
        self.assertEqual(self.session.commits, 0)

    def test_require_matching_shot_task_asset_and_server_media(self):
        self.v["task"]["parent_id"] = "other"
        self.add("EVO_000_0020", 1)["thumbnail_id"] = None
        self.add("EVO_000_0030", 2)["components"][0]["size"] = 23
        self.add("EVO_000_0040", 3)["components"][0]["component_locations"] = []
        self.add("EVO_000_0050", 4)["task"]["name"] = "Lighting"
        self.add("EVO_000_0060", 5)["asset"]["type"]["name"] = "Other"
        self.add("EVO_000_0070", 6)["asset"]["parent"]["id"] = "another"
        self.add("EVO_000_0080", 7)
        self.db["Shot"][-1]["status"]["name"] = "Omitted from cut"
        self.add("EVO_000_0090", 8)
        self.db["Shot"][-1]["parent_id"] = "other-sequence"
        self.assertEqual(self.run_action()["eligible"], 0)
        self.assertEqual(self.session.creates, 0)

    def test_active_shot_with_old_omitted_task_is_reviewable(self):
        self.v["task"]["status"] = {"name": "Omitted"}
        self.run_action(self.run_action()["token"])
        self.assertEqual(self.v["task"]["status"]["name"], "Omitted")

    def test_duplicate_candidates_block_writes(self):
        self.db["AssetVersion"].append(dict(self.v, id="duplicate"))
        with self.assertRaisesRegex(ValueError, "Expected one"):
            self.run_action()
        self.assertEqual(self.session.creates, 0)

    def test_order_and_version_changes_require_new_confirmation(self):
        token = self.run_action()["token"]
        self.req["shots"][0]["order"] = 999
        with self.assertRaisesRegex(ValueError, "Preview"):
            self.run_action(token)
        token = self.run_action()["token"]
        self.v["id"] = "different"
        with self.assertRaisesRegex(ValueError, "Preview"):
            self.run_action(token)
        self.assertEqual(self.session.creates, 0)

    def test_account_changes_and_cancellation(self):
        token = self.run_action()["token"]
        self.session.api_user = "someone-else"
        with self.assertRaisesRegex(ValueError, "Preview"):
            self.run_action(token)
        self.assertTrue(self.run_action(token, lambda: True)["cancelled"])
        self.req["project_id"] = "wrong-show"
        with self.assertRaisesRegex(ValueError, "project changed"):
            self.run_action()
        self.assertEqual(self.session.creates, 0)

    def test_worker_rejects_dailies_without_token(self):
        with self.assertRaisesRegex(RuntimeError, "Confirm the preview"):
            bridge.run(sys.executable, dict(action="dailies"), Mock(), threading.Event())

