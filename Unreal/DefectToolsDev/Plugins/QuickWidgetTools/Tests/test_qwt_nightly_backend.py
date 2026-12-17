"""Offline Nightly tests. The fake Ftrack session never opens a connection."""
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch, Mock

_source = Path(__file__).resolve().parents[1] / "Content" / "Python"
with patch.object(sys, "path", [str(_source)] + sys.path), patch.dict(
        sys.modules, {"qwt_nightly_media": SimpleNamespace()}):
    import qwt_nightly_backend as nightly


def entity(name, uid=None, **kwargs):
    return dict(name=name, id=uid or name.lower().replace(" ", "-"), **kwargs)


STATES = [entity(name) for name in ["Not Started", "Omitted", "Omitted from cut",
                                    "WIP", "Submit", "Reviewed", "Approved"]]
BY_ID = {s["id"]: s for s in STATES}
# A second task type with a different WIP ID catches accidental use of the
# default Rendering status when reviving an existing Nightly task.
BY_ID["comp-wip"] = entity("WIP", "comp-wip")


class Schema:
    def get_statuses(self, kind, task_type=None):
        if kind == "Task" and task_type == "compositing":
            return [BY_ID["comp-wip"] if s["name"] == "WIP" else s for s in STATES]
        return STATES

    def get_types(self, kind):
        assert kind == "Task"
        return [entity("Rendering"), entity("Compositing")]


class Results(list):
    def all(self):
        return self

    def one(self):
        only, = self
        return only


class Session:
    server_url = "https://example.invalid"
    api_user = "synthetic-artist"

    def __init__(self):
        self.db = dict(
            Project=[entity("demo", full_name="Demo Show", status="active", project_schema=Schema())],
            Folder=[entity("Sequences", parent_id="demo")],
            Sequence=[entity("EVO", parent_id="sequences")],
            Shot=[], Task=[], Asset=[], AssetVersion=[], AssetType=[entity("Render")])
        self.commits = self.rollbacks = self.creates = 0
        self.log = []

    def query(self, text):
        self.log.append(text)
        kind = text.split(" from ")[1].split()[0]
        rows = self.db[kind]
        if 'where id is "' in text:
            rows = [r for r in rows if r["id"] == text.split('"')[1]]
        return Results(rows)

    def create(self, kind, values):
        self.creates += 1
        uid = f"new-{self.creates}"
        row = dict(values, id=uid)
        if kind in ("Shot", "Task"):
            row.update(parent_id=row["parent"]["id"], custom_attributes={},
                       status=BY_ID[row["status_id"]])
        if kind == "Task":
            row["type_id"] = row["type"]["id"]
        self.db[kind].append(row)
        return row

    def commit(self):
        self.commits += 1
        for row in self.db["Shot"] + self.db["Task"]:
            row["status"] = BY_ID[row["status_id"]]

    def rollback(self):
        self.rollbacks += 1


def upload(session, shot, task, asset, version, row, render, wip):
    assert task["parent_id"] == shot["id"]
    if not asset:
        asset = session.create("Asset", {"name":"Nightly","parent":shot,"type_id":render["id"]})
    if not version:
        version = session.create("AssetVersion", {
            "task_id":task["id"],"asset":asset,"status_id":wip,"comment":row["comment"]})
    version.update(ready=True, thumbnail_id="thumb")
    task["status_id"] = "submit"
    session.commit()
    return version


class NightlyTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "20261216_1630_heroMP4s_02"
        self.folder.mkdir()
        self.session = Session()
        self.db = self.session.db
        self.req = dict(show="Demo", project_id="demo", folder=str(self.folder),
                        shots=[], rows=[], warnings=[])
        self.media = Mock()
        self.media.verified.side_effect = lambda v,row: v.get("ready",False)
        self.media.probe.return_value = {"dummy":"video"}
        self.media.publish.side_effect = upload
        mock = patch.object(nightly, "media", self.media)
        mock.start()
        self.addCleanup(mock.stop)
        self.first = self.add(10, video=True)

    def add(self, n, order=321, active=True, video=False, seq="EVO"):
        name = f"{seq}_000_{n:04d}"
        source = dict(sequence=seq, shot=name, active=active, order=order)
        self.req["shots"].append(source)
        if video:
            path = self.folder / f"987_{name}_Beauty.mp4"
            path.write_bytes(b"synthetic mp4")
            info = path.stat()
            self.req["rows"].append(dict(sequence=seq, shot=name, path=str(path),
                                         size=info.st_size, mtime_ns=info.st_mtime_ns))
        return source

    def existing(self, source, status="Approved", order=0, parent=None):
        shot = entity(source["shot"],parent_id=parent or source["sequence"].lower(),
                      custom_attributes={"shot_order":order},status=entity(status),
                      status_id=entity(status)["id"])
        self.db["Shot"].append(shot)
        return shot

    def existing_task(self, shot, status="Omitted", kind="Rendering", name="Nightly"):
        state = entity(status)
        task_type = entity(kind)
        task = entity(name, uid=f'task-{len(self.db["Task"])}', parent=shot,
                      parent_id=shot["id"], type=task_type, type_id=task_type["id"],
                      status=state, status_id=state["id"])
        self.db["Task"].append(task)
        return task

    def run_action(self, token=None, cancel=lambda:False, progress=lambda *a: None):
        request = dict(self.req,action="preview" if token is None else "publish",token=token)
        return nightly.execute(self.session,request,progress,cancel)

    def preview(self):
        before = self.session.creates, self.session.commits
        plan = self.run_action()
        self.assertEqual(before,(self.session.creates,self.session.commits))
        return plan

    def publish(self):
        return self.run_action(self.preview()["token"])

    def test_new_shot_new_task_verified_retry(self):
        self.assertTrue(self.publish()["ok"])
        shot, = self.db["Shot"]
        task, = self.db["Task"]
        version, = self.db["AssetVersion"]
        self.assertEqual(shot["name"], "EVO_000_0010")
        self.assertEqual(shot["custom_attributes"]["shot_order"],321)
        self.assertEqual(shot["status_id"], "not-started")
        self.assertEqual((task["name"], task["type"]["name"], task["status_id"]),
                         ("Nightly","Rendering","wip"))
        self.assertEqual(version["status_id"], "wip")
        self.assertEqual(version["comment"],f"Nightly | {self.folder.name} | 987_EVO_000_0010_Beauty.mp4")
        self.assertIn("Reuse verified  1",self.preview()["summary"])
        before = self.session.commits
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(before,self.session.commits)
        self.media.publish.assert_called_once()

    def test_synced_shots_omitted_reactivated_and_absent(self):
        video = self.existing(self.first, status="Omitted from cut")
        inactive = self.existing(self.add(20,active=False,order=9999))
        cut = self.existing(self.add(30,active=False,order=999), status="Omitted from cut")
        reactivated = self.existing(self.add(40,active=True,order=9999),status="Omitted")
        other = self.existing(self.add(50,order=0),status="WIP",order=77)
        absent = self.existing(dict(shot="EVO_000_0060",sequence="EVO"),status="Reviewed",order=96)
        self.add(70,active=False)
        self.add(80,active=True)
        self.add(90,active=False,video=True)
        another = self.existing(self.add(100,active=False),parent="outside")
        zzz = self.existing(self.add(110,active=False,video=True,seq="ZZZ"))
        self.req["warnings"] = ["adjusted input", "https://example.invalid?token=sensitive"]
        result = self.preview()
        self.assertEqual(result["eligible"],1)
        self.assertIn("Omit  1",result["summary"])
        self.assertIn("Reactivate  2",result["summary"])
        self.assertIn("9999"," ".join(result["details"]))
        self.assertNotIn("sensitive",str(result))
        self.assertEqual(inactive["status_id"], "approved")
        self.assertTrue(self.publish()["ok"])
        self.assertEqual([r["status_id"] for r in (video,inactive,cut,reactivated,other,absent,another,zzz)],
                         ["not-started","omitted","omitted-from-cut","not-started","wip","reviewed","approved","approved"])
        self.assertEqual([r["custom_attributes"]["shot_order"] for r in (video,inactive,cut,reactivated,other,absent,another,zzz)],
                         [321,9999,999,9999,0,96,0,0])
        self.assertEqual(len(self.db["Shot"]),8)
        self.assertEqual(len(self.db["Task"]),1)
        self.assertEqual(len(self.db["AssetVersion"]),1)
        self.media.publish.assert_called_once()

    def test_no_meta_only_when_all_gathered_shots_missing_or_inactive(self):
        target = self.existing(self.add(20,active=False,order=9999))
        self.first["sequence"] = "PVP"
        self.first["shot"] = "PVP_000_0010"
        self.req["rows"][0].update(sequence="PVP",shot="PVP_000_0010")
        view = self.preview()
        self.assertFalse(view["ok"])
        self.assertIn("missing Sequences",str(view["details"]))
        with self.assertRaises(ValueError):
            self.run_action(view["token"])
        self.first["active"] = False
        with self.assertRaises(ValueError):
            self.preview()
        self.req["rows"] = []
        with self.assertRaises(ValueError):
            self.preview()
        self.assertEqual(target["status_id"], "approved")
        self.assertEqual(self.session.commits,0)

    def test_concurrent_changes_reject_even_unedited_inactive_shot(self):
        source = self.add(20,active=False,order=9999)
        target = self.existing(source,status="Omitted",order=9999)
        for mapping, field, value in [
            (source,"order",999), (source,"active",True),
            (target,"status",entity("Omitted from cut")),
            (target["custom_attributes"],"shot_order",888),
            (self.first,"order",1000), (self.req,"show","Demo Show")]:
            token = self.preview()["token"]
            previous,mapping[field] = mapping[field],value
            with self.assertRaisesRegex(ValueError,"changed"):
                self.run_action(token)
            mapping[field] = previous
        token = self.preview()["token"]
        self.session.api_user = "other"
        with self.assertRaisesRegex(ValueError,"changed"):
            self.run_action(token)
        self.assertEqual(self.session.commits,0)

    def test_duplicate_wrong_project_and_ambiguity(self):
        self.req["project_id"] = "wrong-id"
        with self.assertRaisesRegex(ValueError,"project changed"):
            self.preview()
        self.req["project_id"] = "demo"
        self.db["Project"][0]["status"] = "inactive"
        with self.assertRaisesRegex(ValueError,"active project"):
            self.preview()
        self.db["Project"][0]["status"] = "active"
        self.existing(self.first)
        for collection in (self.db["Project"],self.db["Folder"],self.db["Sequence"],self.db["Shot"],
                           self.req["rows"],self.req["shots"]):
            collection.append(dict(collection[0]))
            with self.assertRaises(ValueError):
                self.preview()
            collection.pop()
        self.assertEqual(self.session.commits,0)

    def test_reject_changed_files_and_bad_identifiers(self):
        path = Path(self.req["rows"][0]["path"])
        for field,value in [("active",1),("active",None),("order",True),("order",-1),
                            ("shot","EVO_000_001"),("sequence","ABC")]:
            before,self.first[field] = self.first[field],value
            with self.assertRaises(ValueError):
                self.preview()
            self.first[field] = before
        token = self.preview()["token"]
        path.write_bytes(b"new")
        with self.assertRaisesRegex(ValueError,"changed"):
            self.run_action(token)
        self.assertEqual(self.session.commits,0)
        self.assertEqual(self.session.creates,0)

    def test_all_media_fail_no_other_edits(self):
        target = self.existing(self.add(20,active=False))
        self.media.probe.side_effect = ValueError("a fake API key")
        failure = self.publish()
        self.assertFalse(failure["ok"])
        self.assertNotIn("fake",str(failure))
        self.assertEqual(target["status_id"],"approved")
        self.assertEqual(self.session.commits,0)
        self.assertGreater(self.session.rollbacks,0)

    def test_partial_upload_retry_and_submission_restore(self):
        self.add(20,order=999,video=True)
        def flaky(*args):
            version = upload(*args)
            if self.media.publish.call_count == 1:
                version["ready"] = False
                raise RuntimeError("token=unprintable")
        self.media.publish.side_effect = flaky
        failure = self.publish()
        self.assertFalse(failure["ok"])
        self.assertNotIn("unprintable",str(failure))
        self.assertEqual(len(self.db["AssetVersion"]),2)
        self.assertTrue(all(t["status_id"]=="wip" for t in self.db["Task"]))
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(len(self.db["Shot"]),2)
        self.assertEqual(len(self.db["Task"]),2)
        self.assertEqual(len(self.db["Asset"]),2)
        self.assertEqual(len(self.db["AssetVersion"]),2)
        self.assertEqual(self.media.publish.call_count,3)

    def test_changed_version_and_wrong_task_or_asset(self):
        self.publish()
        token = self.preview()["token"]
        version = self.db["AssetVersion"][0]
        version["thumbnail_id"] = "different"
        with self.assertRaisesRegex(ValueError,"changed"):
            self.run_action(token)
        version["task_id"] = "different"
        with self.assertRaisesRegex(ValueError,"another task"):
            self.preview()
        version["task_id"] = self.db["Task"][0]["id"]
        self.db["Asset"][0]["type_id"] = "different"
        with self.assertRaisesRegex(ValueError,"asset type"):
            self.preview()
        self.media.publish.assert_called_once()

    def test_cancellation(self):
        self.add(20,video=True)
        token = self.preview()["token"]
        before = self.run_action(token,cancel=lambda:True)
        self.assertTrue(before["cancelled"])
        self.assertFalse(self.session.commits)
        stop = []
        def progress(i,total,text):
            if text == "EVO_000_0010":
                stop.append(i)
        after = self.run_action(token,cancel=lambda:bool(stop),progress=progress)
        self.assertTrue(after["cancelled"])
        self.assertFalse(after["ok"])
        self.assertEqual(len(self.db["AssetVersion"]),1)
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(len(self.db["AssetVersion"]),2)


    def test_no_action_without_token_and_supported_operation(self):
        with self.assertRaisesRegex(ValueError,"changed"):
            self.run_action("")
        for action in ("dailies", "preview_dailies", "review"):
            with self.assertRaisesRegex(ValueError,"Unknown"):
                nightly.execute(self.session,dict(self.req,action=action),lambda *a:None,lambda:False)
        self.assertFalse(self.session.creates)
        self.assertFalse(self.session.commits)

    def test_preflight_requires_exact_parent_and_schema_status(self):
        outside = self.existing(self.first,parent="unrelated")
        self.db["Sequence"].append(entity("EVO",uid="unrelated",parent_id="outside"))
        self.db["Folder"].append(entity("Sequences",uid="outside",parent_id="other-show"))
        self.existing(self.add(20,active=False),status="Approved")
        status_lookup = Mock(return_value=[s for s in STATES if s["name"] != "Omitted"])
        schema = self.db["Project"][0]["project_schema"]
        with patch.object(schema, "get_statuses", status_lookup):
            with self.assertRaisesRegex(ValueError,"Omitted"):
                self.preview()
        self.assertFalse(self.session.commits)
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(outside["custom_attributes"]["shot_order"],0)
        self.assertEqual(self.db["Shot"][-1]["parent_id"], "evo")

    def test_duplicate_nightly_and_unrelated_task_guard(self):
        self.assertTrue(self.publish()["ok"])
        for kind in ("Task", "Asset", "AssetVersion"):
            self.db[kind].append(dict(self.db[kind][0],id="conflict"))
            with self.assertRaisesRegex(ValueError,"Nightly"):
                self.preview()
            self.db[kind].pop()
        artist_task = self.existing_task(self.db["Shot"][0], status="Approved", name="Animation")
        self.db["AssetVersion"][0]["ready"] = False
        self.db["Task"][0].update(status=entity("Reviewed"),status_id="reviewed")
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(artist_task["status_id"],"approved")
        self.assertEqual(self.db["Task"][0]["status_id"],"reviewed")
        self.assertEqual(len(self.db["Task"]),2)

    def test_changed_during_probe_and_invalid_path(self):
        path = Path(self.req["rows"][0]["path"])
        fake = dict(self.req["rows"][0])
        for name in ["outside.mp4","beauty.mov","../beauty.mp4"]:
            self.req["rows"][0]["path"] = str(self.folder/name)
            with self.assertRaises(ValueError):
                self.preview()
        self.req["rows"][0] = fake
        self.media.probe.side_effect = lambda row:path.write_bytes(b"changed during probe")
        result = self.publish()
        self.assertFalse(result["ok"])
        self.assertFalse(self.session.commits)
        self.assertFalse(self.session.creates)
        self.media.publish.assert_not_called()


    def test_omitted_nightly_new_upload_keeps_parent_and_unrelated_statuses(self):
        shot = self.existing(self.first, status="Approved", order=self.first["order"])
        nightly_task = self.existing_task(shot, status="Omitted", kind="Compositing")
        artist_task = self.existing_task(shot, status="Omitted", name="Animation")
        preview = self.preview()
        self.assertEqual(nightly_task["status_id"], "omitted")
        self.assertEqual(nightly_task["status"]["name"], "Omitted")
        self.assertIn("WIP", " ".join(preview["details"]))
        self.media.publish.assert_not_called()

        self.assertTrue(self.run_action(preview["token"])["ok"])
        # upload() simulates a site automation that changes the task to Submit.
        # The status safeguard must now restore WIP, not the old omission.
        self.assertEqual(nightly_task["status_id"], "comp-wip")
        self.assertEqual(nightly_task["status"]["name"], "WIP")
        self.assertEqual(shot["status_id"], "approved")
        self.assertEqual(artist_task["status_id"], "omitted")
        self.assertEqual(self.db["AssetVersion"][0]["task_id"], nightly_task["id"])
        self.assertEqual(len(self.db["Task"]), 2)
        self.assertTrue(self.publish()["ok"])
        self.media.publish.assert_called_once()

    def test_omitted_nightly_verified_retry_preserves_historical_task(self):
        self.assertTrue(self.publish()["ok"])
        shot, = self.db["Shot"]
        task, = self.db["Task"]
        shot.update(status=BY_ID["omitted"], status_id="omitted")
        task.update(status=BY_ID["omitted-from-cut"], status_id="omitted-from-cut")
        plan = self.preview()
        self.assertEqual(shot["status_id"], "omitted")
        self.assertEqual(task["status_id"], "omitted-from-cut")
        self.assertNotIn("WIP", " ".join(plan["details"]))
        self.assertTrue(self.run_action(plan["token"])["ok"])
        self.assertEqual(shot["status_id"], "not-started")
        self.assertEqual(task["status_id"], "omitted-from-cut")
        self.assertEqual(task["status"]["name"], "Omitted from cut")
        before = self.session.commits
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(self.session.commits, before)
        self.assertEqual(len(self.db["Task"]), 1)
        self.assertEqual(len(self.db["AssetVersion"]), 1)
        self.media.publish.assert_called_once()

    def test_historical_nightly_no_mp4_left_untouched(self):
        anchor = self.existing(self.first, status="Omitted", order=321)
        reviewed = self.existing_task(anchor, status="Reviewed")
        active = self.existing(self.add(20), status="Reviewed", order=321)
        historical = self.existing_task(active, status="Omitted from cut", kind="Compositing")
        inactive = self.existing(self.add(30, active=False), status="Omitted", order=321)
        keep = self.existing_task(inactive, status="Omitted")
        inactive_other = self.existing(self.add(40, active=False), status="Approved", order=321)
        keep_reviewed = self.existing_task(inactive_other, status="Reviewed")
        self.existing(self.add(50), status="Approved", order=321)  # No task and no video.
        missing_ue = self.existing(dict(shot="EVO_000_0060", sequence="EVO"), order=321)
        untouched = self.existing_task(missing_ue, status="Omitted")
        count = len(self.db["Task"])
        plan = self.preview()
        self.assertEqual(plan["eligible"], 1)
        self.assertEqual(historical["status_id"], "omitted-from-cut")
        self.assertFalse(any("EVO_000_0020" in line and "WIP" in line for line in plan["details"]))
        self.assertTrue(self.run_action(plan["token"])["ok"])
        self.assertEqual((anchor["status_id"], reviewed["status_id"]), ("not-started", "reviewed"))
        self.assertEqual((active["status_id"], historical["status_id"]), ("reviewed", "omitted-from-cut"))
        self.assertEqual(historical["status"]["name"], "Omitted from cut")
        self.assertEqual(keep["status_id"], "omitted")
        self.assertEqual(keep_reviewed["status_id"], "reviewed")
        self.assertEqual(untouched["status_id"], "omitted")
        self.assertEqual(len(self.db["Task"]), count)
        self.assertEqual(len(self.db["AssetVersion"]), 1)
        self.assertTrue(self.publish()["ok"])
        self.media.publish.assert_called_once()

    def test_omitted_nightly_without_wip_fails_before_any_write(self):
        shot = self.existing(self.first, order=321)
        task = self.existing_task(shot, kind="Compositing")
        schema = self.db["Project"][0]["project_schema"]
        def without_wip(kind, task_type=None):
            if kind == "Task" and task_type == "compositing":
                return [s for s in STATES if s["name"] != "WIP"]
            return STATES
        with patch.object(schema, "get_statuses", side_effect=without_wip):
            with self.assertRaisesRegex(ValueError, "WIP"):
                self.preview()
        self.assertEqual(task["status_id"], "omitted")
        self.assertFalse(self.session.creates)
        self.assertFalse(self.session.commits)
        self.media.publish.assert_not_called()

    def test_omitted_nightly_concurrent_status_change_blocks_previous_plan(self):
        shot = self.existing(self.first, order=321)
        task = self.existing_task(shot)
        token = self.preview()["token"]
        task.update(status=BY_ID["reviewed"], status_id="reviewed")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.run_action(token)
        self.assertFalse(self.session.creates)
        self.assertFalse(self.session.commits)
        self.media.publish.assert_not_called()
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(task["status_id"], "reviewed")


    def test_omitted_nightly_resumed_upload_reactivates_shot_and_task(self):
        self.assertTrue(self.publish()["ok"])
        shot, = self.db["Shot"]
        task, = self.db["Task"]
        version, = self.db["AssetVersion"]
        shot.update(status=BY_ID["omitted"], status_id="omitted")
        task.update(status=BY_ID["omitted-from-cut"], status_id="omitted-from-cut")
        version["ready"] = False
        plan = self.preview()
        self.assertEqual(shot["status_id"], "omitted")
        self.assertEqual(task["status_id"], "omitted-from-cut")
        self.assertIn("WIP", " ".join(plan["details"]))
        self.assertTrue(self.run_action(plan["token"])["ok"])
        self.assertEqual(shot["status_id"], "not-started")
        self.assertEqual(task["status_id"], "wip")
        self.assertEqual(task["status"]["name"], "WIP")
        self.assertTrue(version["ready"])
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(len(self.db["Task"]), 1)
        self.assertEqual(len(self.db["AssetVersion"]), 1)
        self.assertEqual(self.media.publish.call_count, 2)

    def test_omitted_nightly_still_omitted_after_new_version(self):
        shot = self.existing(self.first, order=321)
        task = self.existing_task(shot)
        def no_status_change(*args):
            version = upload(*args)
            task["status_id"] = "omitted"
            self.session.commit()
            return version
        self.media.publish.side_effect = no_status_change
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(task["status_id"], "wip")

    def test_interrupted_media_leaves_old_omission(self):
        shot = self.existing(self.first, order=321)
        task = self.existing_task(shot)
        self.media.publish.side_effect = RuntimeError("Server verification interrupted")
        self.assertFalse(self.publish()["ok"])
        self.assertEqual(task["status_id"], "omitted")

    def test_workflow_already_reopened_nightly(self):
        shot = self.existing(self.first, order=321)
        task = self.existing_task(shot)
        def workflow_update(*args):
            version = upload(*args)
            task["status_id"] = "reviewed"
            self.session.commit()
            return version
        self.media.publish.side_effect = workflow_update
        self.assertTrue(self.publish()["ok"])
        self.assertEqual(task["status_id"], "reviewed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
