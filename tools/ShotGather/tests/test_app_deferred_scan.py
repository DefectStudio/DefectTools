"""Qt regressions for inventory-first loading and explicitly requested scans.

Fixtures and copied media use SHOTGATHER_TEST_DIR or the configured TEMP folder.
These tests skip cleanly when the optional GUI dependencies are unavailable.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
APP_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_ROOT))
from shotgather import core

try:
    from PySide6.QtWidgets import QApplication, QMessageBox
    from shotgather.app import MainWindow
except ImportError:
    QApplication = None
    QMessageBox = None
    MainWindow = None

CACHE_ROOT = Path(os.environ.get(
    "SHOTGATHER_TEST_DIR", str(Path(tempfile.gettempdir()) / "ShotGather-tests")
))


@unittest.skipIf(QApplication is None, "PySide6 is not installed; use the bundled runtime for GUI tests")
class DeferredScanGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        CACHE_ROOT.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="shotgather-deferred-gui-", dir=CACHE_ROOT)
        self.fixture = Path(self.temp.name)
        self.dropbox = self.fixture / "defect"
        self.dropbox.mkdir()
        self.windows = []
        self.release_events = []
        self.warnings = []
        self.warning_patch = mock.patch.object(
            QMessageBox, "warning", side_effect=lambda *args: self.warnings.append(str(args[-1]))
        )
        self.warning_patch.start()
        self.show_a, self.manifest_a, self.rows_a = self.make_show("demoA")
        self.show_b, self.manifest_b, self.rows_b = self.make_show("demoB", first_order=3000)

    def tearDown(self):
        for event in self.release_events:
            event.set()
        for window in reversed(self.windows):
            if window.worker is not None:
                window.worker.requestInterruption()
                window.worker.wait(5000)
            self.app.processEvents()
            window.close()
            self.app.processEvents()
            window.deleteLater()
        self.app.processEvents()
        self.warning_patch.stop()
        self.temp.cleanup()

    def make_show(self, name, first_order=2000, *, active=True):
        show = self.dropbox / name
        sequence = show / "sequences" / "PVP"
        sequence.mkdir(parents=True)
        rows = [
            {"order": first_order, "shot_name": "PVP_000_0050", "is_active": active},
            {"order": first_order + 1, "shot_name": "PVP_001_0050", "is_active": False},
        ]
        manifest = sequence / "pvp_sequence_shots_manifest.json"
        self.write_manifest(manifest, rows)
        for row in rows:
            self.make_render(show, row["shot_name"])
        return show, manifest, rows

    @staticmethod
    def write_manifest(path, rows):
        path.write_text(json.dumps({"sequence_name": "PVP", "shots": rows}), encoding="utf-8")

    @staticmethod
    def make_render(show, name, extension="mp4"):
        folder = show / "sequences" / "PVP" / name / "lite" / "unreal" / "_output"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}_beauty_v001.{extension}"
        path.write_bytes((name + extension).encode("ascii") * 100)
        return path

    def make_window(self, *, bypass=False, show="demoA"):
        state = self.fixture / f"state-{len(self.windows)}"
        state.mkdir()
        window = MainWindow(state, initial_root=self.dropbox, initial_show=show, initial_bypass=bypass)
        window._open_output = mock.Mock()
        self.windows.append(window)
        window.show()
        self.wait_for(lambda: window.worker is None and (window.plan is not None or self.warnings))
        self.assertEqual(self.warnings, [])
        return window

    def wait_for(self, condition, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if condition():
                self.app.processEvents()
                if condition():
                    return
            time.sleep(0.005)
        self.fail("Qt operation did not complete before timeout")

    def idle(self, window):
        self.wait_for(lambda: window.worker is None)
        self.assertEqual(self.warnings, [])

    def assert_unscanned(self, window, *, bypass=False):
        self.assertIsNotNone(window.plan)
        self.assertFalse(window.plan.scanned)
        self.assertEqual(window.plan.bypass_manifests, bypass)
        self.assertIn("not scanned", window.stat_values["ready"].text().lower())
        self.assertNotIn("missing", window.status_label.text().lower())
        for entry in window.plan.entries:
            self.assertIsNone(entry.source)
            self.assertEqual(entry.status, "unscanned" if entry.shot.active else "inactive")
        for row in range(window.table.rowCount()):
            if window.table.item(row, 3).text() != "Inactive":
                self.assertEqual(window.table.item(row, 5).text(), "Not scanned")

    def test_startup_populates_list_without_any_render_scan(self):
        with mock.patch.object(core, "scan_renders", side_effect=AssertionError("Startup render scan")) as scan:
            with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Startup output access")) as scan_one:
                window = self.make_window()
                self.assert_unscanned(window)
                self.assertEqual(window.table.rowCount(), 1)
                self.assertEqual(window.table.item(0, 2).text(), "PVP_000_0050")
                self.assertTrue(window.gather_button.isEnabled())
                self.assertTrue(window.scan_button.isEnabled())
                self.assertEqual(window.progress.value(), 0)
                scan.assert_not_called()
                scan_one.assert_not_called()

    def test_show_reload_format_and_bypass_changes_do_not_scan(self):
        with mock.patch.object(core, "scan_renders", side_effect=AssertionError("Automatic render scan")) as scan:
            with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Automatic output access")) as scan_one:
                window = self.make_window()
                window.reload_button.click()
                self.idle(window)
                self.assert_unscanned(window)
                window.format_combo.setCurrentIndex(1)
                self.idle(window)
                self.assertEqual(window.plan.extension, "mov")
                self.assert_unscanned(window)
                window.show_combo.setCurrentIndex(window.show_combo.findText("demoB"))
                self.idle(window)
                self.assertEqual(window.manifest.show_root, self.show_b.resolve())
                self.assertEqual(window.table.item(0, 0).text(), "3000")
                self.assert_unscanned(window)
                window.bypass_check.setChecked(True)
                self.idle(window)
                self.assert_unscanned(window, bypass=True)
                self.assertEqual(window.table.rowCount(), 2)
                self.assertTrue(window.table.isColumnHidden(0))
                self.assertEqual(window.table.horizontalHeaderItem(3).text(), "Included")
                self.assertFalse(window.format_combo.isEnabled())
                window.bypass_check.setChecked(False)
                self.idle(window)
                self.assertEqual(window.plan.extension, "mov")
                self.assert_unscanned(window)
                scan.assert_not_called()
                scan_one.assert_not_called()

    def test_bypass_startup_ignores_bad_json_and_does_not_scan_outputs(self):
        self.manifest_a.write_text("invalid json", encoding="utf-8")
        with mock.patch.object(core, "scan_renders", side_effect=AssertionError("Bypass startup scan")) as scan:
            with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Bypass output access")) as scan_one:
                window = self.make_window(bypass=True)
                self.assert_unscanned(window, bypass=True)
                self.assertEqual(window.table.rowCount(), 2)
                self.assertTrue(window.gather_button.isEnabled())
                scan.assert_not_called()
                scan_one.assert_not_called()

    def test_explicit_scan_updates_readiness_and_missing_media(self):
        original_scan = core.scan_renders
        original_scan_one = core._scan_one
        with mock.patch.object(core, "scan_renders", wraps=original_scan) as scan:
            with mock.patch.object(core, "_scan_one", wraps=original_scan_one) as scan_one:
                window = self.make_window()
                scan.assert_not_called()
                scan_one.assert_not_called()
                window.scan_button.click()
                self.wait_for(lambda: window.worker is None and window.plan.scanned)
                self.assertEqual(self.warnings, [])
                self.assertEqual(scan.call_count, 1)
                self.assertGreater(scan_one.call_count, 0)
                self.assertEqual(window.plan.ready_count, 1)
                self.assertEqual(window.table.item(0, 5).text(), "Ready")
                self.assertTrue(window.gather_button.isEnabled())
                window.plan.active_entries[0].source.unlink()
                window.scan_button.click()
                self.wait_for(lambda: window.worker is None and window.plan.scanned and window.plan.ready_count == 0)
                self.assertFalse(window.gather_button.isEnabled())
                self.assertIn("missing", window.status_label.text().lower())

    def test_format_change_invalidates_old_readiness_without_scanning(self):
        window = self.make_window()
        window.scan_button.click()
        self.wait_for(lambda: window.worker is None and window.plan.scanned)
        self.assertEqual(window.plan.ready_count, 1)
        with mock.patch.object(core, "scan_renders", side_effect=AssertionError("Format triggered scan")) as scan:
            with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Format output access")) as scan_one:
                window.format_combo.setCurrentIndex(1)
                self.idle(window)
                self.assert_unscanned(window)
                self.assertEqual(window.plan.extension, "mov")
                self.assertTrue(window.gather_button.isEnabled())
                scan.assert_not_called()
                scan_one.assert_not_called()

    def test_gather_without_preview_scan_reloads_flags_then_scans_and_copies(self):
        original_scan = core.scan_renders
        with mock.patch.object(core, "scan_renders", wraps=original_scan) as scan:
            window = self.make_window()
            self.assert_unscanned(window)
            self.rows_a[0]["is_active"] = False
            self.rows_a[1]["is_active"] = True
            self.write_manifest(self.manifest_a, self.rows_a)
            window.gather_button.click()
            self.wait_for(lambda: window.worker is None and window.last_output is not None)
            self.assertEqual(self.warnings, [])
            self.assertEqual(scan.call_count, 1)
            copied = list(window.last_output.glob("*.mp4"))
            self.assertEqual([path.name for path in copied], ["2001_PVP_001_0050_beauty_v001.mp4"])
            self.assertEqual(list(window.last_output.glob("*.json")), [])
            self.assertEqual(window.plan.active_entries[0].shot.name, "PVP_001_0050")
            self.assertTrue(window.plan.scanned)
            window._open_output.assert_called_once()

    def test_bypass_gather_refreshes_folder_inventory_and_preserves_names(self):
        window = self.make_window(bypass=True)
        self.assert_unscanned(window, bypass=True)
        self.make_render(self.show_a, "PVP_002_0050")
        window.gather_button.click()
        self.wait_for(lambda: window.worker is None and window.last_output is not None)
        self.assertEqual(self.warnings, [])
        copied = {path.name for path in window.last_output.glob("*.mp4")}
        self.assertEqual(copied, {f"PVP_{section:03d}_0050_beauty_v001.mp4" for section in range(3)})
        self.assertEqual(list(window.last_output.glob("*.json")), [])

    def test_pending_and_cancelled_scan_keep_the_shot_list_visible(self):
        window = self.make_window()
        entered = threading.Event()
        released = threading.Event()
        self.release_events.append(released)
        original_scan = core.scan_renders

        def waiting_scan(manifest, extension="mp4", *, cancel=None, progress=None):
            entered.set()
            deadline = time.monotonic() + 5
            while not released.wait(.005):
                if cancel and cancel():
                    raise core._Cancelled("Cancelled test scan")
                if time.monotonic() > deadline:
                    raise AssertionError("Test scan was not released or cancelled")
            return original_scan(manifest, extension, cancel=cancel, progress=progress)

        with mock.patch.object(core, "scan_renders", side_effect=waiting_scan):
            window.scan_button.click()
            self.wait_for(entered.is_set)
            self.assertIsNotNone(window.worker)
            self.assertEqual(window.table.rowCount(), 1)
            self.assertEqual(window.table.item(0, 2).text(), "PVP_000_0050")
            self.assert_unscanned(window)
            self.assertTrue(window.cancel_button.isEnabled())
            self.assertFalse(window.gather_button.isEnabled())
            window.cancel_button.click()
            self.wait_for(lambda: window.worker is None)
            self.assertEqual(self.warnings, [])
            self.assertEqual(window.table.rowCount(), 1)
            self.assert_unscanned(window)
            self.assertIn("cancel", window.status_label.text().lower())

    def test_zero_active_inventory_disables_gather_without_output_access(self):
        for row in self.rows_a:
            row["is_active"] = False
        self.write_manifest(self.manifest_a, self.rows_a)
        with mock.patch.object(core, "scan_renders", side_effect=AssertionError("Zero-active scan")):
            with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Zero-active output access")):
                window = self.make_window()
                self.assert_unscanned(window)
                self.assertEqual(window.manifest.active_count, 0)
                self.assertFalse(window.gather_button.isEnabled())
                window.inactive_check.setChecked(True)
                self.assertEqual(window.table.rowCount(), 2)

    def test_changing_dropbox_root_invalidates_inventory_without_scan(self):
        with mock.patch.object(core, "scan_renders", side_effect=AssertionError("Root triggered scan")) as scan:
            window = self.make_window()
            window.root_edit.setText(str(self.fixture / "another-root"))
            self.assertIsNone(window.plan)
            self.assertIsNone(window.manifest)
            self.assertEqual(window.table.rowCount(), 0)
            self.assertEqual(window.show_combo.count(), 0)
            self.assertFalse(window.gather_button.isEnabled())
            window._gather()
            scan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
