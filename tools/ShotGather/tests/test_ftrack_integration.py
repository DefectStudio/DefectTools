"""Local worker, media verification, and Qt button tests. No network calls."""

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from shotgather import core, ftrack_bridge as bridge, ftrack_media as media

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication, QMessageBox
    from shotgather.app import MainWindow
except ImportError:
    QApplication = None


class BridgeTests(unittest.TestCase):
    def exchange(self, script, cancel=lambda: False):
        self.updates = []
        with subprocess.Popen(
            [sys.executable, "-I", "-B", "-u", "-c", "import sys, json\n" + script],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ) as child:
            try:
                return bridge._consume(child, {"action": "preview", "show": "séquence"},
                                       lambda *args: self.updates.append(args), cancel)
            finally:
                if child.poll() is None:
                    child.kill()

    def test_cooperative_cancel(self):
        result = self.exchange("""
request = json.loads(sys.stdin.buffer.readline())
print(json.dumps(dict(type='progress', current=1, total=2, label=request['show'])))
assert sys.stdin.buffer.read(1) == b''
print(json.dumps(dict(type='result', result={'cancelled': True, 'uploaded': 1})))
""", lambda: bool(self.updates))
        self.assertEqual({"cancelled": True, "uploaded": 1}, result)
        self.assertEqual([(1, 2, "séquence")], self.updates)

    def test_errors_never_echo_raw_output(self):
        for script in ("print('private value')", "sys.exit(1)", "print('[]')"):
            with self.assertRaises(RuntimeError) as caught:
                self.exchange(script)
            self.assertNotIn("private value", str(caught.exception))
        with patch.dict(os.environ, {"FTRACK_API_KEY": "sensitive-value"}):
            self.assertNotIn("sensitive-value", bridge._safe_message("failed: sensitive-value"))

    def test_safe_user_message(self):
        with self.assertRaisesRegex(RuntimeError, "No matching show"):
            self.exchange("print(json.dumps(dict(type='error', message='No matching show')))")

    def test_unknown_action_prevents_launch(self):
        with patch.object(bridge, "_installation") as install:
            with self.assertRaises(ValueError):
                bridge.run({"action": "bogus"}, lambda *a: None, lambda: False)
            install.assert_not_called()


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

        with patch.dict(sys.modules, {"ftrack_api.symbol": Mock(SERVER_LOCATION_ID="server")}), \
                patch.object(media, "_thumbnail", thumbnail), \
                patch.object(media, "_download_matches", side_effect=error) as download:
            result = media.publish(self.session, self.shot, self.task, self.asset, self.version,
                                   self.row, {"id": "render"}, "wip")
            return result, download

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
        result, download = self.upload()
        self.assertIs(result, self.version)
        self.assertEqual(result["status_id"], "wip")
        self.assertTrue(result["is_published"])
        self.assertEqual(result["task_id"], self.task["id"])
        self.assertEqual(len(result["components"]), 1)
        self.session.get.assert_called_with("Location", "server")
        self.assertIs(result.location, self.session.get.return_value)
        download.assert_called_once()
        _, repeated = self.upload()
        repeated.assert_not_called()
        self.assertEqual(self.session.create.call_count, 2)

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


@unittest.skipIf(QApplication is None, "Use the bundled runtime for Qt controls")
class ControlsTests(unittest.TestCase):
    def test_button_order_eligibility_and_confirmation(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch("shotgather.app.QTimer.singleShot"):
                window = MainWindow(root, initial_root=root)
            self.addCleanup(window.close)
            window.resize(920, 640)
            window.show()
            app.processEvents()
            self.assertLess(window.gather_button.x(), window.publish_button.x())
            self.assertLess(window.publish_button.x(), window.dailies_button.x())
            self.assertFalse(window.publish_button.isEnabled())
            self.assertFalse(window.dailies_button.isEnabled())
            file = root / "ABC_000_0010.mp4"
            file.write_bytes(b"mp4")
            shot = core.Shot(1, "ABC", "ABC_000_0010", True, root, None)
            plan = core.GatherPlan(core.ShowManifest(root, (shot,), ()), "mp4", ())
            result = core.GatherResult(plan, root, (core.CopiedFile(shot, file, file, 3),), (), False, None)
            window._set_publish_source(result)
            self.assertTrue(window.publish_button.isEnabled())
            self.assertTrue(window.dailies_button.isEnabled())

            def immediate(fn, callback, label):
                callback(fn(lambda *args: None, lambda: False))

            response = dict(summary="Nightly", details=[], eligible=1, token="checked", ok=True)
            with patch.object(window, "_start", immediate), \
                    patch.object(bridge, "run", return_value=response) as run, \
                    patch.object(QMessageBox, "information"), \
                    patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as ask:
                window.publish_button.click()
                self.assertEqual([c.args[0]["action"] for c in run.call_args_list], ["preview"])
                ask.return_value = QMessageBox.StandardButton.Yes
                window.dailies_button.click()
                self.assertEqual(run.call_args.args[0]["action"], "dailies")
                self.assertEqual(run.call_args.args[0]["token"], "checked")
            window._set_publish_source(replace(result, cancelled=True))
            self.assertFalse(window.dailies_button.isEnabled())
            window._set_publish_source(result)
            window._clear_show()
            self.assertFalse(window.publish_button.isEnabled())
            window.close()
