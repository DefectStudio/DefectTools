"""Offline checks for sequence-only Nightlies, including races with show actions."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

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
        self.addCleanup(case.doCleanups)
        case.setUp()
        # Keep EVO present on the server but select only the active Unreal POD shots.
        case.req.update(sequence="POD", folder=None, rows=[], shots=[])
        case.db["Sequence"].append(dict(id="pod", name="POD", parent_id="root"))
        case.add("POD_000_0010", 9999, parent="pod")
        case.add("POD_000_0020", 7, parent="pod")

    def test_pod_without_gather_or_media_uses_only_existing_active_shots(self):
        case = self.case
        case.add("POD_000_0030", 9, parent="pod", active=False)
        case.add("POD_000_0040", 10, parent="pod")["status"]["name"] = "Omitted"
        case.add("POD_000_0050", 11, parent="seq")
        case.add("POD_000_0060", 12, parent="pod")
        case.db["Shot"].pop()
        plan = case.run_action()
        self.assertEqual(plan["eligible"], 2)
        self.assertTrue(case.run_action(plan["token"])["ok"])
        listed, = case.db["TypedContextList"]
        self.assertEqual(listed["name"], "Shot Dailies - POD - 20261218 - 1105")
        self.assertEqual([s["id"] for s in listed["items"]], ["POD_000_0020", "POD_000_0010"])
        self.assertFalse(case.db["AssetVersionList"])
        self.assertFalse(any("AssetVersion" in q for q in case.session.reads))
        self.assertTrue(any('parent_id is "pod"' in q and " from Shot " in q for q in case.session.reads))
        commits = case.session.commits
        self.assertTrue(case.run_action(case.run_action()["token"])["ok"])
        self.assertEqual(case.session.commits, commits)
        self.assertEqual(len(case.db["TypedContextList"]), 1)

    def test_sidebar_follows_confirmed_order_even_on_unordered_list_retry(self):
        case = self.case
        case.db["Shot"][-1]["id"] = "shot-20"
        case.add("POD_000_0030", 1, parent="pod", active=False)
        case.add("POD_000_0040", 2, parent="pod")["status"]["name"] = "Omitted"
        case.db["Task"] = [dict(id="nightly-id", name="Nightly", parent_id="shot-20")]
        case.db["AssetVersion"] = [dict(id="lighting-id", task_id="lighting")]
        preview = case.run_action()
        self.assertNotIn("first_shot_id", preview)
        saved = case.run_action(preview["token"])
        listed, = case.db["TypedContextList"]
        listed["items"].reverse()
        retry = case.run_action(case.run_action()["token"])
        for result in (saved, retry):
            self.assertEqual(result["first_shot_id"], "shot-20")
            self.assertEqual(result["first_shot_name"], "POD_000_0020")
            self.assertIn("Notes and Versions", result["summary"])
        self.assertEqual(case.session.commits, 1)

    def test_show_and_sequence_in_same_minute_use_distinct_lists_with_the_same_first_shot(self):
        case = self.case
        seq = case.run_action(case.run_action()["token"])
        del case.req["sequence"]
        show = case.run_action(case.run_action()["token"])
        self.assertEqual(show["first_shot_id"], seq["first_shot_id"])
        self.assertEqual(show["first_shot_name"], "POD_000_0020")
        self.assertNotEqual(show["url"], seq["url"])
        self.assertEqual([r["name"] for r in case.db["TypedContextList"]],
                         ["Shot Dailies - POD - 20261218 - 1105", "Shot Dailies - Full Show - 20261218 - 1105"])

    def test_stale_receipt_from_another_scope_does_not_restrict_pod(self):
        case = self.case
        plan = case.run_action()
        case.req.update(folder="unavailable", rows=[dict(sequence="EVO", shot="EVO_000_0010")])
        self.assertEqual(case.run_action()["token"], plan["token"])
        self.assertTrue(case.run_action(plan["token"])["ok"])
        listed, = case.db["TypedContextList"]
        self.assertEqual([s["id"] for s in listed["items"]], ["POD_000_0020", "POD_000_0010"])

    def test_invalid_selection_or_mixed_unreal_shots_stop_before_any_query(self):
        case = self.case
        for scope in [None, "", "pod", "ZZZ", "../POD", "P0", "EVO", 'PO"']:
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                case.req["sequence"] = scope
                case.run_action()
        case.req["sequence"] = "POD"
        for active in [True, False]:
            case.req["shots"].append(dict(sequence="EVO", shot="EVO_000_0010", order=2, active=active))
            with self.subTest(active=active), self.assertRaises(ValueError):
                case.run_action()
            case.req["shots"].pop()
        self.assertFalse(case.session.reads)

    def test_show_and_sequence_tokens_are_not_interchangeable(self):
        case = self.case
        pod = case.run_action()
        del case.req["sequence"]
        show = case.run_action()
        self.assertEqual(show["eligible"], pod["eligible"])
        with self.assertRaises(ValueError):
            case.run_action(pod["token"])
        case.req["sequence"] = "POD"
        with self.assertRaises(ValueError):
            case.run_action(show["token"])
        self.assertEqual(case.session.commits, 0)

    def test_shot_omitted_during_confirmation_requires_fresh_preview(self):
        case = self.case
        plan = case.run_action()
        case.db["Shot"][-1]["status"]["name"] = "Omitted"
        with self.assertRaises(ValueError):
            case.run_action(plan["token"])
        self.assertEqual(case.run_action()["eligible"], 1)
        self.assertFalse(case.session.creates)


class ReviewLinkTests(unittest.TestCase):
    def setUp(self):
        self.unreal = Mock()
        self.dialog = self.unreal.EditorDialog.show_message
        self.dialog.return_value = self.unreal.AppReturnType.YES
        self.launch = self.unreal.SystemLibrary.launch_url
        stubs = {"unreal": self.unreal, "gather_show_active_beauty_mp4s": Mock(), "initialize_show": Mock()}
        source = str(_here.parent / "Content" / "Python")
        with patch.dict(sys.modules, stubs), patch.object(sys, "path", [source] + sys.path):
            import qwt_nightly_publish
        self.ui = qwt_nightly_publish
        self.url = self.ui.client.SITE + "/#view=tasks&itemId=projects&entityId=list-12&entityType=list"

    def test_accepted_sequence_review_opens_the_shot_with_list_context(self):
        self.ui._offer_review("Verified", self.url, "shot-20", "POD_000_0020")
        expected = (self.ui.client.SITE + "/#slideEntityId=shot-20&slideEntityType=task"
                    "&view=tasks&itemId=projects&entityId=list-12&entityType=list")
        self.launch.assert_called_once_with(expected)
        self.assertIn("POD_000_0020", self.dialog.call_args.args[1])

    def test_declined_prompt_never_opens_a_browser(self):
        self.dialog.return_value = self.unreal.AppReturnType.NO
        self.ui._offer_review("Verified", self.url, "shot-20", "POD_000_0020")
        self.launch.assert_not_called()

    def test_plain_list_and_invalid_sidebar_id_only_open_the_verified_list(self):
        for sid in (None, "shot-20&entityId=other", "bad#fragment"):
            with self.subTest(sid=sid):
                self.launch.reset_mock()
                self.ui._offer_review("Verified", self.url, sid, "POD_000_0020")
                self.launch.assert_called_once_with(self.url)

    def test_untrusted_list_url_is_never_launched(self):
        self.ui._offer_review("Verified", self.url.replace("https://", "https://wrong.invalid/"),
                              "shot-20", "POD_000_0020")
        self.launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
