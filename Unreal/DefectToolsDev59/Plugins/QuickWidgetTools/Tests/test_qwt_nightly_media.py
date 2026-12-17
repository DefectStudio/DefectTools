"""Offline tests for the Nightly review component, thumbnail and worker."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

_source = Path(__file__).resolve().parents[1] / "Content" / "Python"
with patch.object(sys, "path", [str(_source)] + sys.path):
    import qwt_nightly_media as media
    import qwt_nightly_worker as worker
    import qwt_nightly_bridge as bridge


class Version(dict):
    def create_component(self, path, data, location):
        self.location = location
        component = dict(data, id="component", size=Path(path).stat().st_size, metadata={},
                         component_locations=[{"location": {"name": "ftrack.server"}}])
        self["components"].append(component)
        return component

    def create_thumbnail(self, path):
        if Path(path).read_bytes():
            self["thumbnail_id"] = "thumb"


class MediaTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "EVO_000_0010_beauty_v002.mp4"
        self.path.write_bytes(b"example mp4")
        self.row = {
            "shot": "EVO_000_0010", "sequence": "EVO",
            "comment": f"Nightly | 20261211_1309_heroMP4s | {self.path.name}",
            "path": str(self.path), "size": self.path.stat().st_size,
            "mtime_ns": self.path.stat().st_mtime_ns,
            "media": {"sha256": hashlib.sha256(self.path.read_bytes()).hexdigest(),
                      "ftr_meta": {"width": 1920, "height": 1080, "frameIn": 0, "frameOut": 47, "frameRate": 24}},
        }
        self.session = Mock()
        self.task = {"name": "Nightly", "id": "task", "parent_id": "shot"}
        self.shot = {"name": self.row["shot"], "id": "shot"}
        self.asset = self.version = None
        self.session.create.side_effect = self.create
        self.session.query.return_value.one.side_effect = lambda: self.version

    def create(self, kind, data):
        if kind == "Asset":
            self.asset = dict(data, id="asset")
            return self.asset
        self.assertEqual(kind, "AssetVersion")
        self.version = Version(data, id="version", components=[], thumbnail_id=None)
        return self.version

    def upload(self, error=None):
        def thumbnail(path, meta, output):
            output.write_bytes(b"image")

        no_download = Mock()
        no_download.get.side_effect = AssertionError("MP4 verification must not download media")
        self.session.get.return_value.get_url.side_effect = AssertionError("No media URL needed")
        original = Version.create_thumbnail

        def attach(instance, path):
            if error:
                raise error
            original(instance, path)

        with patch.dict(sys.modules, {"ftrack_api.symbol": Mock(SERVER_LOCATION_ID="server"),
                                      "requests": no_download}), patch.object(media, "_thumbnail", thumbnail), \
                patch.object(Version, "create_thumbnail", attach):
            result = media.publish(self.session, self.shot, self.task, self.asset, self.version,
                                   self.row, {"id": "render"}, "wip")
            no_download.get.assert_not_called()
            self.session.get.return_value.get_url.assert_not_called()
            return result, no_download

    def test_probe_and_detect_changes(self):
        stream = dict(codec_name="h264", pix_fmt="yuv420p", width=1920, height=1080,
                      nb_frames="48", avg_frame_rate="24000/1001")
        with patch.object(media, "_run", return_value=json.dumps({"streams": [stream]})):
            result = media.probe(self.row)
        self.assertEqual(result["ftr_meta"]["frameOut"], 47)
        self.assertEqual(result["ftr_meta"]["frameRate"], 24000 / 1001)
        self.assertEqual(result["sha256"], self.row["media"]["sha256"])
        self.path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            media.probe(self.row)

    def test_retry_reuses_unpublished_and_skips_verified_version(self):
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            self.upload(RuntimeError("interrupted"))
        self.assertFalse(self.version["is_published"])
        result, transport = self.upload()
        self.assertIs(result, self.version)
        self.assertEqual(result["status_id"], "wip")
        self.assertTrue(result["is_published"])
        self.assertEqual(result["task_id"], self.task["id"])
        self.assertEqual(len(result["components"]), 1)
        self.session.get.assert_called_with("Location", "server")
        self.assertIs(result.location, self.session.get.return_value)
        transport.get.assert_not_called()
        self.session.query.assert_called_once()
        _, repeated = self.upload()
        repeated.get.assert_not_called()
        self.session.query.assert_called_once()
        self.assertEqual(self.session.create.call_count, 2)

    def test_upload_once_and_check_metadata_only(self):
        result, transport = self.upload()
        self.assertEqual(result["components"][0]["metadata"]["shotgather_sha256"],
                         self.row["media"]["sha256"])
        self.session.commit.assert_called_once()
        self.session.query.assert_called_once()
        self.assertIn("component_locations.location.name", self.session.query.call_args.args[0])
        transport.get.assert_not_called()
        self.session.get.return_value.get_url.assert_not_called()

    def test_reject_empty_thumbnail_and_changed_server_location(self):
        with patch.object(Version, "create_thumbnail", lambda *args: None):
            with self.assertRaisesRegex(RuntimeError, "thumbnail"):
                self.upload()
        self.assertFalse(self.version["is_published"])
        def wrong_location():
            self.version["components"][0]["component_locations"] = []
            return self.version
        self.session.query.return_value.one.side_effect = wrong_location
        with self.assertRaisesRegex(RuntimeError, "confirmed"):
            self.upload()

    def test_legacy_versions_require_exact_comment_and_server_location(self):
        version, _ = self.upload()
        component = version["components"][0]
        del component["metadata"]["shotgather_sha256"]
        del self.row["media"]
        self.assertTrue(media.verified(version, self.row))
        self.assertFalse(media.verified(version, dict(self.row, comment="Nightly | another gather")))
        self.assertFalse(media.verified(version, dict(self.row, size=1)))
        component["component_locations"][0]["location"]["name"] = "local.disk"
        self.assertFalse(media.verified(version, self.row))

    def test_zzz_blocked_even_on_direct_publish(self):
        self.row.update(sequence="zzz", shot="ZZZ_000_0010")
        with self.assertRaisesRegex(ValueError, "ZZZ"):
            self.upload()
        self.session.create.assert_not_called()

    def test_conflicting_target_or_hash_prevents_changes(self):
        version, _ = self.upload()
        self.session.reset_mock()
        self.task["parent_id"] = "another shot"
        with self.assertRaisesRegex(ValueError, "task"):
            self.upload()
        self.task["parent_id"] = "shot"
        self.row["media"]["sha256"] = "different"
        self.assertFalse(media.verified(version, self.row))
        with self.assertRaisesRegex(ValueError, "different"):
            self.upload()
        self.session.commit.assert_not_called()


class WorkerTests(unittest.TestCase):
    def test_bundled_library(self):
        sdk = _source / "qwt_nightly_sdk.zip"
        self.assertEqual(hashlib.sha256(sdk.read_bytes()).hexdigest(), worker.SDK_HASH)

    def test_errors_do_not_relay_signed_links(self):
        for text in ("https://example.invalid/?a=secret", "bearer secret", "apiKey=secret"):
            self.assertNotIn("secret", worker._clean(text))

    def test_stopped_before_start(self):
        stop = threading.Event()
        stop.set()
        result = bridge.run(sys.executable, dict(action="preview"), Mock(), stop)
        self.assertTrue(result["cancelled"])

    def test_no_publish_without_preview(self):
        with self.assertRaisesRegex(RuntimeError, "Confirm the preview"):
            bridge.run(sys.executable, dict(action="publish"), Mock(), threading.Event())

    def test_no_account(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(RuntimeError, "Initialize"):
                bridge.run(sys.executable, dict(config=root, show="offline", action="preview"),
                           Mock(), threading.Event())
