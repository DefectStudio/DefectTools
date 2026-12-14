"""Simulate the ftrack session. These tests never use a production connection."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from shotgather import core, ftrack_backend as backend, ftrack_publish as publish


def entity(name, **fields):
    return dict(name=name, id=name.lower(), **fields)


class Schema:
    def get_types(self, kind):
        return [entity("Rendering")]

    def get_statuses(self, kind, *args):
        return [entity("WIP"), entity("Not Started")]


class Results(list):
    def all(self):
        return self

    def one(self):
        value, = self
        return value


class FakeSession:
    server_url = "https://studio.ftrackapp.com"
    api_user = "current-user"

    def __init__(self):
        self.db = {
            "Project": [entity("demo", full_name="Demo", status="active", project_schema=Schema())],
            "Folder": [entity("Sequences", parent_id="demo")],
            "Sequence": [entity("ABC", parent_id="sequences")],
            "Shot": [], "Task": [], "Asset": [], "AssetVersion": [], "AssetVersionList": [],
            "AssetType": [entity("Render")], "ListCategory": [entity("Dailies")],
            "CustomAttributeType": [entity("number")],
            "CustomAttributeConfiguration": [dict(
                id="shot-order", key="shot_order", entity_type="task", project_id="demo",
                object_type_id="shot", object_type=entity("Shot"), type=entity("number"),
                read_security_roles=[entity("Reader")], write_security_roles=[entity("Writer")],
            )],
            "CustomAttributeValue": [],
        }
        self.writes = 0

    def query(self, query):
        kind = query.split(" from ")[1].split()[0]
        results = self.db[kind]
        if 'where id is "' in query:
            results = [v for v in results if v["id"] == query.split('"')[1]]
        if kind == "CustomAttributeConfiguration":
            key = re.search(r'key is "([^"]+)"', query)
            if key:
                results = [v for v in results if v["key"] == key.group(1)]
        elif kind == "CustomAttributeType":
            name = re.search(r'name is "([^"]+)"', query)
            if name:
                results = [v for v in results if v["name"] == name.group(1)]
        elif kind == "CustomAttributeValue":
            configuration = re.search(r'configuration_id is "([^"]+)"', query)
            ids = re.search(r'entity_id in \(([^)]+)\)', query)
            if configuration:
                results = [v for v in results if v["configuration_id"] == configuration.group(1)]
            if ids:
                wanted = set(re.findall(r'"([^"]+)"', ids.group(1)))
                results = [v for v in results if v["entity_id"] in wanted]
        return Results(results)

    def create(self, kind, values):
        self.writes += 1
        item = dict(values, id=str(self.writes))
        if kind in ("Shot", "Task"):
            item.update(parent_id=item["parent"]["id"], custom_attributes={},
                        status=entity(item["status_id"]))
        if kind == "AssetVersionList":
            item["items"] = []
        self.db[kind].append(item)
        return item

    def commit(self):
        self.writes += 1

    def rollback(self):
        pass


def fake_upload(session, shot, task, asset, version, row, render_type, wip_id):
    if not asset:
        asset = session.create("Asset", dict(name="Nightly", parent=shot, type_id=render_type["id"]))
    if not version:
        version = session.create("AssetVersion", dict(asset=asset, task_id=task["id"],
                                                       comment=row["comment"], status_id=wip_id))
    version["ready"] = True
    task.update(status_id="submit", status=entity("Submit"))
    return version


class NightlyTests(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        show = Path(work.name) / "demo"
        self.folder = show / "sequences" / "_output" / "20261211_1309_heroMP4s"
        self.folder.mkdir(parents=True)
        self.path = self.folder / "123_ABC_000_0010_beauty.mp4"
        self.path.write_bytes(b"example")
        shot = core.Shot(123, "ABC", "ABC_000_0010", True, self.folder, None)
        manifest = core.ShowManifest(show, (shot,), ())
        plan = core.GatherPlan(manifest, "mp4", ())
        copy = core.CopiedFile(shot, self.path, self.path, 7)
        self.result = core.GatherResult(plan, self.folder, (copy,), (), False, None)
        self.request = publish.request_for(self.result)
        self.session = FakeSession()
        self.db = self.session.db
        mock = patch.object(backend, "media")
        self.media = mock.start()
        self.addCleanup(mock.stop)
        self.media.publish.side_effect = fake_upload
        self.media.verified.side_effect = lambda v, row: v.get("ready", False)

    def execute(self, action, token=None):
        return backend.execute(self.session, dict(self.request, action=action, token=token),
                               lambda *args: None, lambda: False)

    def confirm(self, preview="preview", action="publish"):
        before = self.session.writes
        result = self.execute(preview)
        self.assertEqual(self.session.writes, before)
        return self.execute(action, result["token"])

    def test_gather_guards(self):
        from dataclasses import replace

        for bad in (replace(self.result, cancelled=True), replace(self.result, copied=()),
                    replace(self.result, copied=self.result.copied * 2),
                    replace(self.result, plan=replace(self.result.plan, extension="mov"))):
            with self.assertRaises(ValueError):
                publish.request_for(bad)
        bypass = replace(self.result.plan.manifest, bypass_manifests=True)
        request = publish.request_for(replace(self.result, plan=replace(self.result.plan, manifest=bypass)))
        self.assertIsNone(request["rows"][0]["order"])

    def test_publish_retry_list_and_retry(self):
        self.assertFalse(self.execute("preview_dailies")["eligible"])
        self.assertTrue(self.confirm()["ok"])
        shot, = self.db["Shot"]
        task, = self.db["Task"]
        version, = self.db["AssetVersion"]
        self.assertEqual(shot["parent"]["name"], "ABC")
        self.assertEqual(shot["custom_attributes"]["shot_order"], 123)
        self.assertEqual(task["name"], "Nightly")
        self.assertEqual(task["status_id"], "wip")
        self.assertEqual(version["task_id"], task["id"])
        self.assertEqual(version["status_id"], "wip")
        self.assertTrue(self.confirm()["ok"])
        self.media.publish.assert_called_once()
        self.db["AssetVersion"].append(dict(version, id="other", comment="A different batch"))
        for _ in range(2):
            result = self.confirm("preview_dailies", "dailies")
            self.assertIn("entityType=list", result["url"])
            review, = self.db["AssetVersionList"]
            self.assertEqual(review["name"], "Nightly Review - 20261211 - 1309")
            self.assertEqual(review["items"], [version])
        review["items"].append(self.db["AssetVersion"][-1])
        with self.assertRaisesRegex(ValueError, "other versions"):
            self.execute("preview_dailies")

    def test_existing_and_omitted(self):
        self.confirm()
        self.db["Shot"][0]["status"] = entity("Omitted")
        self.assertEqual(self.execute("preview")["eligible"], 0)
        self.assertEqual(self.execute("preview_dailies")["eligible"], 0)
        self.db["Shot"][0]["status"] = entity("In progress")
        self.db["Shot"][0]["custom_attributes"]["shot_order"] = 9999
        self.confirm()
        self.assertEqual(self.db["Shot"][0]["custom_attributes"]["shot_order"], 123)
        self.media.publish.assert_called_once()

    def test_zzz_never_reaches_copy_publish_or_review(self):
        from dataclasses import replace

        item = self.result.copied[0]
        zzz = replace(item.shot, name="ZZZ_000_0010", sequence="zzz")
        stale = replace(item, shot=zzz, destination=self.folder / "not_present.mp4")
        mixed = replace(self.result, copied=(stale, item))
        self.assertEqual(publish.request_for(mixed), self.request)
        plan = replace(self.result.plan, entries=(core.GatherEntry(zzz, None, "ready"),))
        with patch.object(core, "_scan_one", side_effect=AssertionError("ZZZ reached the copier")):
            self.assertFalse(core.gather(plan).copied)
        injected = dict(self.request["rows"][0], shot=zzz.name, sequence="ZzZ")
        self.request["rows"].insert(0, injected)
        self.assertEqual(self.confirm()["eligible"], 1)
        self.assertEqual([s["name"] for s in self.db["Shot"]], ["ABC_000_0010"])
        self.assertEqual(self.confirm("preview_dailies", "dailies")["eligible"], 1)
        self.request["rows"] = [injected]
        for action in ("preview", "publish", "preview_dailies", "dailies"):
            with self.assertRaisesRegex(ValueError, "ZZZ"):
                self.execute(action)

    def test_preflight_guards(self):
        token = self.execute("preview")["token"]
        self.session.api_user = "other"
        with self.assertRaisesRegex(ValueError, "changed"):
            self.execute("publish", token)
        self.db["Sequence"].append(entity("abc"))
        with self.assertRaisesRegex(ValueError, "Sequences"):
            self.execute("preview")
        self.db["Sequence"].clear()
        preview = self.execute("preview")
        self.assertFalse(preview["eligible"])
        self.assertIn("missing Sequences", preview["details"][0])
        self.path.write_bytes(b"changed size")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.execute("publish", token)
        self.assertFalse(self.session.writes)

    def test_partial_publish_and_retry(self):
        path = self.folder / "124_ABC_000_0020_beauty.mp4"
        path.write_bytes(b"example")
        self.request["rows"].append(dict(self.request["rows"][0], path=str(path),
                                         shot="ABC_000_0020", mtime_ns=path.stat().st_mtime_ns))
        self.media.probe.side_effect = [RuntimeError("invalid video"), {}, {}]
        result = self.confirm()
        self.assertFalse(result["ok"])
        self.assertEqual(len(self.db["Shot"]), 1)
        self.assertEqual(self.confirm("preview_dailies", "dailies")["eligible"], 1)
        self.assertTrue(self.confirm()["ok"])
        self.assertEqual(self.confirm("preview_dailies", "dailies")["eligible"], 2)
        review, = self.db["AssetVersionList"]
        self.assertEqual(len(review["items"]), 2)
        self.assertEqual(len(self.db["Task"]), 2)
        self.assertEqual(len(self.db["AssetVersion"]), 2)
