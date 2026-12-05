"""Exercise Initialize Project callbacks without loading Unreal or touching assets."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "Content"
    / "Python"
    / "initialize_project_widget.py"
)


class TextControl:
    def __init__(self, text=""):
        self.text = text
        self.is_enabled = True
        self.is_read_only = False

    def get_text(self):
        return self.text

    def set_text(self, text):
        self.text = str(text)

    def set_is_enabled(self, enabled):
        self.is_enabled = enabled

    def set_is_read_only(self, read_only):
        self.is_read_only = read_only


class StatusControl(TextControl):
    def __init__(self):
        super().__init__()
        self.color = None
        self.visibility = None

    def set_color_and_opacity(self, color):
        self.color = color.specified_color

    def set_visibility(self, visibility):
        self.visibility = visibility


class InitializeProjectWidgetTests(unittest.TestCase):
    def setUp(self):
        self.unreal = ModuleType("unreal")
        self.unreal.LinearColor = lambda r, g, b, a: SimpleNamespace(r=r, g=g, b=b, a=a)
        self.unreal.SlateColor = lambda **kwargs: SimpleNamespace(**kwargs)
        self.unreal.SlateVisibility = SimpleNamespace(
            SELF_HIT_TEST_INVISIBLE="visible",
            COLLAPSED="collapsed",
        )
        self.unreal.log_error = Mock()
        self.unreal.log_warning = Mock()
        self.notify = Mock(return_value=True)
        self.unreal.QuickWidgetToolsNotificationLibrary = SimpleNamespace(
            show_initialization_result=self.notify
        )
        self.core = ModuleType("initialize_show")
        self.core.auto_initialize_if_needed = Mock()
        self.core.run = Mock()
        self.core.clear_initialization_state_for_test = Mock()
        self.core.get_saved_show_file_server_path = Mock()
        spec = importlib.util.spec_from_file_location("initialize_project_widget_under_test", SCRIPT_PATH)
        self.widget = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": self.unreal, "initialize_show": self.core}):
            spec.loader.exec_module(self.widget)
        self.name = TextControl()
        self.status = StatusControl()
        self.folder = TextControl()

    def assert_editable(self):
        self.assertTrue(self.name.is_enabled)
        self.assertFalse(self.name.is_read_only)

    def assert_green_success(self, message):
        self.assertEqual(message, self.status.text)
        self.assertEqual("visible", self.status.visibility)
        self.assertGreater(self.status.color.g, self.status.color.r)
        self.assertGreater(self.status.color.g, self.status.color.b)
        self.assertEqual(1.0, self.status.color.a)

    def test_automatic_success_fills_field_and_shows_green_label(self):
        expected = {"show_name": "S3Bishop", "auto_initialized": True}
        self.core.auto_initialize_if_needed.return_value = expected

        result = self.widget.initialize(self.name, self.status)

        self.assertIs(expected, result)
        self.core.auto_initialize_if_needed.assert_called_once_with("")
        self.core.run.assert_not_called()
        self.assertEqual("S3Bishop", self.name.text)
        self.assert_green_success("\u2713 Project auto-initialized")
        self.assert_editable()

    def test_saved_manual_name_and_typed_name_do_not_claim_automatic_success(self):
        for current_name, resolved_name in (("", "SavedManualName"), ("TypedName", "TypedName")):
            with self.subTest(current_name=current_name):
                self.name.set_text(current_name)
                self.status.set_text("\u2713 Project auto-initialized")
                expected = {"show_name": resolved_name, "auto_initialized": False, "skipped": True}
                self.core.auto_initialize_if_needed.reset_mock()
                self.core.auto_initialize_if_needed.return_value = expected

                result = self.widget.initialize(self.name, self.status)

                self.assertIs(expected, result)
                self.core.auto_initialize_if_needed.assert_called_once_with(current_name)
                self.assertEqual(resolved_name, self.name.text)
                self.assertEqual("", self.status.text)
                self.assertEqual("collapsed", self.status.visibility)
                self.core.run.assert_not_called()
                self.assert_editable()

    def test_automatic_failure_keeps_manual_retry_available(self):
        self.core.auto_initialize_if_needed.side_effect = RuntimeError("Dropbox unavailable")

        result = self.widget.initialize(self.name, self.status)

        self.assertIsNone(result)
        self.assertIn("Auto-initialization failed", self.status.text)
        self.assertIn("Submit", self.status.text)
        self.assertEqual("visible", self.status.visibility)
        self.assertGreater(self.status.color.r, self.status.color.g)
        self.assert_editable()
        self.unreal.log_error.assert_called_once()
        self.assertIn("Dropbox unavailable", self.unreal.log_error.call_args.args[0])
        self.name.set_text("ManualRecovery")
        expected = {"settings_show_name": "ManualRecovery"}
        self.core.run.return_value = expected

        self.assertIs(expected, self.widget.submit(self.name, self.status))
        self.core.run.assert_called_once_with("ManualRecovery")
        self.assert_green_success("\u2713 Project initialized")

    def test_submit_uses_typed_override(self):
        self.name.set_text("  MyOverride  ")
        expected = {"settings_show_name": "MyOverride"}
        self.core.run.return_value = expected

        result = self.widget.submit(self.name, self.status)

        self.assertIs(expected, result)
        self.core.run.assert_called_once_with("MyOverride")
        self.core.auto_initialize_if_needed.assert_not_called()
        self.assertEqual("MyOverride", self.name.text)
        self.assert_green_success("\u2713 Project initialized")
        self.assert_editable()

    def test_blank_submit_uses_guarded_auto_helper(self):
        self.name.set_text("   ")
        expected = {"show_name": "S3Bishop", "auto_initialized": True}
        self.core.auto_initialize_if_needed.return_value = expected

        result = self.widget.submit(self.name, self.status)

        self.assertIs(expected, result)
        self.core.auto_initialize_if_needed.assert_called_once()
        self.assertFalse(self.core.auto_initialize_if_needed.call_args.args[0].strip())
        self.core.run.assert_not_called()
        self.assertEqual("S3Bishop", self.name.text)
        self.assert_green_success("\u2713 Project auto-initialized")
        self.assert_editable()

    def test_submit_failure_preserves_typed_name_and_editability(self):
        self.name.set_text("MyOverride")
        self.core.run.side_effect = RuntimeError("Cannot save settings")

        result = self.widget.submit(self.name, self.status)

        self.assertIsNone(result)
        self.assertEqual("MyOverride", self.name.text)
        self.assertIn("Initialization failed", self.status.text)
        self.assertIn("Submit", self.status.text)
        self.assertEqual("visible", self.status.visibility)
        self.assertGreater(self.status.color.r, self.status.color.g)
        self.assert_editable()
        self.core.auto_initialize_if_needed.assert_not_called()
        self.unreal.log_error.assert_called_once()
        self.assertIn("Cannot save settings", self.unreal.log_error.call_args.args[0])

    def test_test_button_resets_then_uses_normal_blank_name_path(self):
        self.name.set_text("PreviousName")
        self.core.auto_initialize_if_needed.return_value = {
            "show_name": "DefectToolsDev", "auto_initialized": True,
        }
        calls = []
        self.core.clear_initialization_state_for_test.side_effect = lambda: calls.append("reset")

        def automatic(name):
            calls.append(("automatic", name))
            return {"show_name": "DefectToolsDev", "auto_initialized": True}

        self.core.auto_initialize_if_needed.side_effect = automatic
        self.widget.test_auto_initialize(self.name, self.status)

        self.assertEqual(["reset", ("automatic", "")], calls)
        self.assertEqual("DefectToolsDev", self.name.text)
        self.assert_green_success("\u2713 Project auto-initialized")
        self.core.run.assert_not_called()

    def test_failed_reset_preserves_name_and_does_not_initialize(self):
        self.name.set_text("ExistingName")
        self.core.clear_initialization_state_for_test.side_effect = OSError("Settings locked")

        self.assertIsNone(self.widget.test_auto_initialize(self.name, self.status))

        self.assertEqual("ExistingName", self.name.text)
        self.core.auto_initialize_if_needed.assert_not_called()
        self.assertIn("Could not reset", self.status.text)
        self.assert_editable()

    def test_construct_binds_test_button_and_replaces_previous_binding(self):
        button = SimpleNamespace(on_clicked=Mock())
        self.core.auto_initialize_if_needed.return_value = {
            "show_name": "SavedName", "auto_initialized": False,
        }

        self.widget.initialize(self.name, self.status, button)

        button.on_clicked.clear.assert_called_once()
        callback = button.on_clicked.add_callable.call_args.args[0]
        with patch.object(self.widget, "test_auto_initialize") as test_initialize:
            callback()
        test_initialize.assert_called_once_with(self.name, self.status, None)

    def test_automatic_success_populates_the_show_folder_pointer(self):
        expected = {
            "show_name": "My_Show", "show_folder": "F:/Dropbox/defect/my_show",
            "auto_initialized": True,
        }
        self.core.auto_initialize_if_needed.return_value = expected

        self.widget.initialize(self.name, self.status, show_folder_field=self.folder)

        self.assertEqual(expected["show_folder"], self.folder.text)
        self.assert_green_success("\u2713 Project auto-initialized")

    def test_full_test_reset_clears_both_fields_before_initializing(self):
        self.name.set_text("OldName")
        self.folder.set_text("F:/OldShow")

        def automatic(name):
            self.assertEqual("", name)
            self.assertEqual("", self.folder.text)
            return {"show_name": "NewName", "show_folder": "F:/defect/newname", "auto_initialized": True}

        self.core.auto_initialize_if_needed.side_effect = automatic
        self.widget.test_auto_initialize(self.name, self.status, self.folder)

        self.assertEqual("NewName", self.name.text)
        self.assertEqual("F:/defect/newname", self.folder.text)

    def test_manual_name_submit_refreshes_the_matching_folder(self):
        self.name.set_text("NewName")
        self.folder.set_text("F:/defect/oldname")
        self.core.run.return_value = {"show_file_server_path": "F:/defect/newname"}

        self.widget.submit(self.name, self.status, self.folder)

        self.assertEqual("F:/defect/newname", self.folder.text)
        self.core.run.assert_called_once_with("NewName")

    def test_manual_folder_save_refreshes_the_saved_path(self):
        saver = ModuleType("show_file_server_path")
        saver.run = Mock(return_value="true")
        self.folder.set_text(r"F:\Custom\MissingShow")
        self.core.get_saved_show_file_server_path.return_value = "F:/Custom/MissingShow"

        with patch.dict(sys.modules, {"show_file_server_path": saver}):
            self.assertTrue(self.widget.save_folder(self.folder, self.status))

        saver.run.assert_called_once_with(r"F:\Custom\MissingShow")
        self.assertEqual("F:/Custom/MissingShow", self.folder.text)
        self.assert_green_success("\u2713 Show folder saved")

    def test_manual_folder_save_failure_keeps_the_entered_path(self):
        saver = ModuleType("show_file_server_path")
        saver.run = Mock(return_value="")
        self.folder.set_text("F:/Custom/Show")

        with patch.dict(sys.modules, {"show_file_server_path": saver}):
            self.assertFalse(self.widget.save_folder(self.folder, self.status))

        self.assertEqual("F:/Custom/Show", self.folder.text)
        self.core.get_saved_show_file_server_path.assert_not_called()
        self.assertIn("Could not save show folder", self.status.text)

    def test_folder_discovery_failure_still_displays_the_saved_name(self):
        self.core.auto_initialize_if_needed.side_effect = RuntimeError("Dropbox not configured")
        self.core.get_initialization_state = Mock(return_value={"show_name": "SavedName"})

        self.assertIsNone(self.widget.initialize(self.name, self.status, show_folder_field=self.folder))

        self.assertEqual("SavedName", self.name.text)
        self.assertIn("Auto-initialization failed", self.status.text)
        self.assert_editable()

    def test_new_automatic_setup_notifies_once(self):
        self.core.auto_initialize_if_needed.return_value = {
            "show_name": "NewShow", "auto_initialized": True, "initialized_now": True,
        }

        self.widget.initialize(self.name, self.status)

        self.notify.assert_called_once_with(True, "Project auto-initialized", "Show: NewShow")

    def test_reopening_completed_setup_does_not_repeat_notification(self):
        self.core.auto_initialize_if_needed.return_value = {
            "show_name": "SavedShow", "auto_initialized": True,
            "initialized_now": False, "skipped": True,
        }

        self.widget.initialize(self.name, self.status)

        self.notify.assert_not_called()

    def test_automatic_failure_notifies_once_with_failure_details(self):
        self.core.auto_initialize_if_needed.side_effect = RuntimeError("Dropbox unavailable")

        self.widget.initialize(self.name, self.status)

        self.notify.assert_called_once_with(False, "Project auto-initialization failed", "Dropbox unavailable")

    def test_test_reset_failure_notifies_without_running_initialization(self):
        self.core.clear_initialization_state_for_test.side_effect = OSError("Settings locked")

        self.widget.test_auto_initialize(self.name, self.status)

        self.notify.assert_called_once_with(False, "Initialization test could not start", "Settings locked")
        self.core.auto_initialize_if_needed.assert_not_called()

    def test_notification_failure_does_not_turn_success_into_initialization_failure(self):
        expected = {"show_name": "MyShow", "auto_initialized": True, "initialized_now": True}
        self.core.auto_initialize_if_needed.return_value = expected
        self.notify.side_effect = RuntimeError("Slate unavailable")

        self.assertIs(expected, self.widget.initialize(self.name, self.status))

        self.assert_green_success("\u2713 Project auto-initialized")
        self.unreal.log_error.assert_not_called()
        self.unreal.log_warning.assert_called_once()

    def test_test_button_produces_one_completion_notification(self):
        self.core.auto_initialize_if_needed.return_value = {
            "show_name": "TestShow", "auto_initialized": True, "initialized_now": True,
        }

        self.widget.test_auto_initialize(self.name, self.status)

        self.notify.assert_called_once_with(True, "Project auto-initialized", "Show: TestShow")


if __name__ == "__main__":
    unittest.main()
