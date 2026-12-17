"""Offline checks for sequence-only Nightlies, including races with show actions."""

from copy import deepcopy
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

_here = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(_here)] + sys.path):
    import test_qwt_nightly_backend as publishing
    import test_qwt_nightly_dailies as reviews


class SequencePublishTests(unittest.TestCase):
    def setUp(self):
        # Share the existing offline media stub and Ftrack schema.
        case = self.case = publishing.NightlyTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.folder = case.folder.parent / "TOR" / "_output" / case.folder.name
        case.folder.mkdir(parents=True)
        case.req.update(sequence="TOR", folder=str(case.folder), rows=[], shots=[])
        case.db["Sequence"].append(publishing.entity("TOR", parent_id="sequences"))
        self.first = case.add(10, order=9999, seq="TOR", video=True)

    def test_upload_order_omission_and_retry_are_limited_to_selected_sequence(self):
        case = self.case
        omit = case.existing(case.add(20, seq="TOR", active=False))
        other = case.existing(dict(shot="EVO_000_0010", sequence="EVO"), order=51)
        old_task = case.existing_task(other)
        before = deepcopy((other, old_task))
        self.assertIn("TOR / Nightly", case.preview()["summary"])
        self.assertTrue(case.publish()["ok"])
        self.assertEqual(omit["status_id"], "omitted")
        self.assertEqual(omit["custom_attributes"]["shot_order"], 321)
        self.assertEqual(case.db["Shot"][-1]["parent_id"], "tor")
        self.assertEqual(case.db["Shot"][-1]["custom_attributes"]["shot_order"], 9999)
        version, = case.db["AssetVersion"]
        self.assertEqual(version["comment"],
                         f"Nightly | TOR | {case.folder.name} | 987_TOR_000_0010_Beauty.mp4")
        self.assertTrue(case.publish()["ok"])
        self.assertEqual(case.media.publish.call_count, 1)
        self.assertEqual((other, old_task), before)
        self.assertTrue(any('parent_id is "tor"' in q and " from Shot " in q for q in case.session.log))

    def test_same_minute_show_and_sequence_have_independent_versions(self):
        case = self.case
        self.assertTrue(case.publish()["ok"])
        del case.req["sequence"]
        self.assertTrue(case.publish()["ok"])
        scoped, show = case.db["AssetVersion"]
        self.assertTrue(show["comment"].startswith(f"Nightly | {case.folder.name} | "))
        self.assertEqual(scoped["task_id"], show["task_id"])
        self.assertNotEqual(show["comment"], scoped["comment"])
        self.assertEqual(case.media.publish.call_count, 2)

    def test_confirmed_show_token_does_not_grant_sequence_write_or_vice_versa(self):
        case = self.case
        token = case.preview()["token"]
        del case.req["sequence"]
        with self.assertRaisesRegex(ValueError, "Preview"):
            case.run_action(token)
        token = case.preview()["token"]
        case.req["sequence"] = "TOR"
        with self.assertRaisesRegex(ValueError, "Preview"):
            case.run_action(token)
        self.assertEqual(case.session.commits, 0)

    def test_invalid_scope_or_mixed_receipt_stops_before_any_query(self):
        case = self.case
        for scope in [None, "", "tor", "ZZZ", "../TOR", "T0", "EVO", 'TO"']:
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                case.req["sequence"] = scope
                case.preview()
        case.req["sequence"] = "TOR"
        for key in ["shots", "rows"]:
            for scope in ["EVO", "ZZZ"]:
                case.req[key].append(dict(case.req[key][0], sequence=scope, shot=scope + "_000_0010"))
                with self.subTest(key=key, scope=scope), self.assertRaises(ValueError):
                    case.preview()
                case.req[key].pop()
        self.assertFalse(case.session.log)

    def test_inactive_foreign_metadata_cannot_be_added_at_confirmation(self):
        case = self.case
        token = case.preview()["token"]
        other = case.existing(case.add(30, active=False, seq="EVO"))
        before = deepcopy(other)
        with self.assertRaisesRegex(ValueError, "outside"):
            case.run_action(token)
        self.assertEqual(other, before)
        self.assertEqual(case.session.commits, 0)

    def test_reject_foreign_file_and_accept_generic_beauty_name(self):
        case = self.case
        row, = case.req["rows"]
        path = Path(row["path"])
        path = path.rename(path.with_name("987_EVO_000_0010_Beauty.mp4"))
        row["path"] = str(path)
        with self.assertRaisesRegex(ValueError, "Unexpected MP4"):
            case.preview()
        row["path"] = str(path.rename(path.with_name("987_hero_beauty.mp4")))
        self.assertTrue(case.preview()["ok"])

    def test_missing_sequence_never_creates_a_shot_in_another_sequence(self):
        case = self.case
        case.db["Sequence"].pop()
        self.assertFalse(case.preview()["ok"])
        self.assertEqual(case.session.creates, 0)


class SequenceReviewTests(unittest.TestCase):
    def setUp(self):
        case = self.case = reviews.DailiesTests()
        case.setUp()
        case.folder = _here / "TOR" / "_output" / "20261217_0837_heroMP4s_02"
        case.req.update(sequence="TOR", folder=str(case.folder), rows=[], shots=[])
        case.db["Sequence"].append(dict(id="tor", name="TOR", parent_id="root"))
        self.first = self.add("TOR_000_0010", 9999)
        # Emulate SQL LIKE, date descending and limit 1. Intentionally return
        # all versions for the subsequent exact-match query to test both layers.
        original = case.session.query

        def query(text):
            if " from AssetVersion " in text and "limit 1" in text:
                case.session.reads.append(text)
                pattern = text.split('comment like "')[1].split('"')[0]
                regex = re.escape(pattern).replace("_", ".").replace("%", ".*")
                return reviews.Rows([v for v in case.db["AssetVersion"] if
                                     re.fullmatch(regex, v["comment"]) and v["is_published"]][:1])
            return original(text)

        case.session.query = query

    def add(self, name, order):
        case = self.case
        item = case.add(name, order)
        case.db["Shot"][-1]["parent_id"] = "tor"
        item["comment"] = item["comment"].replace("Nightly | ", "Nightly | TOR | ")
        return item

    def test_ordered_local_review_ignores_other_scopes_and_reuses_list(self):
        case = self.case
        other = self.add("TOR_000_0020", 7)
        case.db["AssetVersion"].append(dict(self.first, id="same-minute-show",
                                            comment=self.first["comment"].replace("TOR | ", "")))
        plan = case.run_action()
        self.assertEqual(plan["eligible"], 2)
        self.assertTrue(case.run_action(plan["token"])["ok"])
        listed, = case.db["AssetVersionList"]
        self.assertEqual(listed["name"], "Nightly Review - TOR - 20261217 - 0837 - 02")
        self.assertEqual(listed["items"], [other, self.first])
        self.assertEqual([v["value"] for v in case.db["CustomAttributeValue"]], [7, 9999])
        commits = case.session.commits
        self.assertTrue(case.run_action(case.run_action()["token"])["ok"])
        self.assertEqual(case.session.commits, commits)
        self.assertEqual(len(case.db["AssetVersionList"]), 1)

    def test_local_receipt_never_substitutes_a_show_or_older_sequence_batch(self):
        case = self.case
        case.db["AssetVersion"].append(dict(self.first, id="older",
                                            comment=self.first["comment"].replace("_0837_", "_0836_")))
        self.first["comment"] = self.first["comment"].replace("TOR | ", "")
        self.assertFalse(case.run_action()["ok"])
        self.assertFalse(any("limit 1" in q for q in case.session.reads))

    def test_latest_batch_fallback_never_crosses_sequence_and_show_scopes(self):
        case = self.case
        case.req.update(folder=None, rows=[])
        # A newer EVO-only publish should be ignored by both requests.
        case.db["AssetVersion"].insert(0, dict(self.first, id="evo",
                                               comment="Nightly | EVO | 20261218_1400_heroMP4s | evo.mp4"))
        plan = case.run_action()
        self.assertEqual(plan["eligible"], 1)
        self.assertIn("Nightly Review - TOR - 20261217 - 0837 - 02", plan["summary"])
        del case.req["sequence"]
        case.req["shots"] = [dict(sequence="EVO", shot="EVO_000_0010", order=4, active=True)]
        show = case.run_action()
        self.assertEqual(show["eligible"], 1)
        self.assertIn("Nightly Review - 20261216 - 2051 - 02", show["summary"])
        with self.assertRaisesRegex(ValueError, "Preview"):
            case.run_action(plan["token"])
        self.assertEqual(case.session.commits, 0)

    def test_only_show_versions_without_sequence_gather_cannot_create_review(self):
        case = self.case
        case.req.update(folder=None, rows=[])
        case.db["AssetVersion"].remove(self.first)
        with self.assertRaisesRegex(ValueError, "No published Nightly batches for TOR"):
            case.run_action()
        self.assertEqual(case.session.creates, 0)

    def test_mixed_rows_mixed_shots_and_wrong_folder_stop_before_query(self):
        case = self.case
        for key in ("shots", "rows"):
            case.req[key].append(dict(case.req[key][0], sequence="EVO", shot="EVO_000_0010"))
            with self.subTest(key=key), self.assertRaises(ValueError):
                case.run_action()
            case.req[key].pop()
        for folder in (None, case.folder.parent.parent / case.folder.name,
                       _here / "EVO" / "_output" / case.folder.name,
                       Path("TOR") / "_output" / case.folder.name):
            case.req["folder"] = str(folder) if folder else None
            with self.subTest(folder=folder), self.assertRaises(ValueError):
                case.run_action()
        self.assertFalse(case.session.reads)


if __name__ == "__main__":
    unittest.main()
