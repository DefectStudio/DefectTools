from __future__ import annotations

import ctypes
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "Content" / "Python" / "recover_restored_assets_ui.py"
SETUP_PATH = SCRIPT_PATH.with_name("recover_restored_assets_widget_setup.py")


class TextControl:
    def __init__(self, text=""):
        self.text = text

    def get_text(self):
        return self.text

    def set_text(self, text):
        self.text = str(text)


class Widget:
    def __init__(self, path="", object_path="/Temp/MiscTools_0"):
        self.object_path = object_path
        self.controls = {
            "RestoredAssetPath": TextControl(path),
            "RestoredAssetStatus": TextControl(),
            "BrowseRestoredButton": SimpleNamespace(on_clicked=ClickDelegate()),
        }

    def get_editor_property(self, name):
        return self.controls[name]

    def get_path_name(self):
        return self.object_path


class ClickDelegate:
    def __init__(self):
        self.callbacks = []

    def add_callable(self, callback):
        self.callbacks.append(callback)

    def remove_callable(self, callback):
        if callback in self.callbacks:
            self.callbacks.remove(callback)

    def click(self):
        for callback in list(self.callbacks):
            callback()


class RecoveryWidgetTests(unittest.TestCase):
    def setUp(self):
        self.unreal = ModuleType("unreal")
        self.unreal.Paths = SimpleNamespace(project_content_dir=lambda: "I:/AICache")
        self.unreal.log = lambda _message: None
        self.unreal.log_warning = lambda _message: None
        self.objects = {}
        self.unreal.find_object = lambda _outer, path: self.objects.get(path)
        self.module_patch = patch.dict(sys.modules, {"unreal": self.unreal})
        self.module_patch.start()
        self.addCleanup(self.module_patch.stop)
        spec = importlib.util.spec_from_file_location("recover_restored_assets_ui_under_test", SCRIPT_PATH)
        self.ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.ui)

    def test_initialize_replaces_its_previous_browse_binding(self):
        widget = Widget()
        self.objects[widget.get_path_name()] = widget
        delegate = widget.controls["BrowseRestoredButton"].on_clicked
        self.ui.initialize(widget)
        first_callback = delegate.callbacks[0]
        self.ui.initialize(widget)
        self.assertEqual(1, len(delegate.callbacks))
        self.assertIsNot(first_callback, delegate.callbacks[0])
        with patch.object(self.ui, "browse") as browse:
            delegate.click()
        browse.assert_called_once_with(widget)

    def test_browse_binding_routes_to_the_clicked_widget_instance(self):
        first = Widget(object_path="/Temp/MiscTools_0")
        second = Widget(object_path="/Temp/MiscTools_1")
        for widget in (first, second):
            self.objects[widget.get_path_name()] = widget
            self.ui.initialize(widget)
        with patch.object(self.ui, "browse") as browse:
            first.controls["BrowseRestoredButton"].on_clicked.click()
            second.controls["BrowseRestoredButton"].on_clicked.click()
        self.assertEqual([((first,), {}), ((second,), {})], browse.call_args_list)

    def test_closed_widget_callback_does_not_open_browse(self):
        widget = Widget()
        self.objects[widget.get_path_name()] = widget
        self.ui.initialize(widget)
        del self.objects[widget.get_path_name()]
        with patch.object(self.ui, "browse") as browse:
            widget.controls["BrowseRestoredButton"].on_clicked.click()
        browse.assert_not_called()
        self.assertNotIn(widget.get_path_name(), self.ui._BROWSE_BINDINGS)

    def test_initialize_prunes_garbage_collected_widget_bindings(self):
        first = Widget(object_path="/Temp/MiscTools_0")
        self.objects[first.get_path_name()] = first
        self.ui.initialize(first)
        del self.objects[first.get_path_name()]
        second = Widget(object_path="/Temp/MiscTools_1")
        self.objects[second.get_path_name()] = second
        self.ui.initialize(second)
        self.assertEqual({second.get_path_name()}, set(self.ui._BROWSE_BINDINGS))

    def test_cancel_preserves_existing_path(self):
        widget = Widget("D:/old/Asset_restored.uasset")
        result = self.ui.browse(widget, picker=lambda _directory: None)
        self.assertIn("cancelled", result)
        self.assertEqual("D:/old/Asset_restored.uasset", widget.controls["RestoredAssetPath"].text)

    def test_browse_keeps_unicode_path(self):
        widget = Widget()
        selected = "D:/Show/人物/Scène_restored.uasset"
        result = self.ui.browse(widget, picker=lambda _directory: selected)
        self.assertEqual(selected, widget.controls["RestoredAssetPath"].text)
        self.assertIn("Scène_restored.uasset", result)

    def test_browse_failure_resets_busy_and_preserves_path(self):
        widget = Widget("D:/old.uasset")

        def broken_picker(_directory):
            raise RuntimeError("Dialog unavailable")

        result = self.ui.browse(widget, picker=broken_picker)
        self.assertIn("Browse failed: Dialog unavailable", result)
        self.assertFalse(self.ui._BUSY)
        self.assertEqual("D:/old.uasset", widget.controls["RestoredAssetPath"].text)

    def test_empty_path_does_not_call_recovery(self):
        core = ModuleType("recover_restored_assets")
        core.run = lambda _path: self.fail("Empty path must not invoke the core")
        with patch.dict(sys.modules, {"recover_restored_assets": core}):
            result = self.ui.recover(Widget())
        self.assertIn("full path first", result)

    def test_recovery_passes_clean_path_and_displays_core_result(self):
        core = ModuleType("recover_restored_assets")
        seen = []
        core.run = lambda path: seen.append(path) or "Repaired and selected: /Game/Sequence_restored"
        widget = Widget(' "D:/Show/Sequence_restored.uasset" ')
        with patch.dict(sys.modules, {"recover_restored_assets": core}):
            result = self.ui.recover(widget)
        self.assertEqual(["D:/Show/Sequence_restored.uasset"], seen)
        self.assertEqual(result, widget.controls["RestoredAssetStatus"].text)
        self.assertEqual("Repaired and selected: /Game/Sequence_restored", result)
        self.assertFalse(self.ui._BUSY)

    def test_saved_button_script_reloads_core_before_recovery(self):
        spec = importlib.util.spec_from_file_location("recovery_widget_setup_under_test", SETUP_PATH)
        setup = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(setup)
        events = []
        core = ModuleType("recover_restored_assets")
        ui = ModuleType("recover_restored_assets_ui")
        ui.recover = lambda: events.append("recover")
        with patch.dict(sys.modules, {"recover_restored_assets": core, "recover_restored_assets_ui": ui}):
            with patch.object(importlib, "reload", side_effect=lambda module: events.append(module.__name__) or module):
                exec(setup.RECOVER_SCRIPT, {})
        self.assertEqual(["recover_restored_assets", "recover_restored_assets_ui", "recover"], events)

    def test_recovery_failure_becomes_status_and_clears_busy(self):
        core = ModuleType("recover_restored_assets")

        def fail(_path):
            raise RuntimeError("Source is dirty")

        core.run = fail
        widget = Widget("D:/Source_restored.uasset")
        with patch.dict(sys.modules, {"recover_restored_assets": core}):
            result = self.ui.recover(widget)
        self.assertEqual("Recovery failed: Source is dirty", result)
        self.assertFalse(self.ui._BUSY)

    def test_busy_does_not_run_another_action(self):
        self.ui._BUSY = True
        result = self.ui.browse(Widget(), picker=lambda _directory: self.fail("Busy must not open a dialog"))
        self.assertIn("already running", result)

    def test_native_dialog_uses_windows_pointer_sized_layout(self):
        # OPENFILENAMEW is 152 bytes on Win64 (88 bytes on Win32). This catches
        # replacing an HWND, LPARAM, or hook pointer with a 32-bit integer.
        if sys.platform != "win32":
            self.skipTest("Windows ABI check")
        expected = 152 if ctypes.sizeof(ctypes.c_void_p) == 8 else 88
        self.assertEqual(expected, ctypes.sizeof(self.ui._OPENFILENAMEW))


if __name__ == "__main__":
    unittest.main()
