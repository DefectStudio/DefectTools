from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "Content"
    / "Python"
    / "initialize_show.py"
)


def load_initialize_show(project_file: str | None):
    unreal_boundary = ModuleType("unreal")
    unreal_boundary.Paths = SimpleNamespace(get_project_file_path=lambda: project_file)
    unreal_boundary.log = Mock()
    unreal_boundary.log_warning = Mock()
    unreal_boundary.log_error = Mock()
    spec = importlib.util.spec_from_file_location("initialize_show_under_test", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"unreal": unreal_boundary}):
        spec.loader.exec_module(module)
    return module


class InitializeShowTests(unittest.TestCase):
    def test_show_name_uses_project_filename_and_preserves_case(self) -> None:
        project_file = str(Path("UnrelatedCheckoutFolder") / "S3Bishop.uproject")
        module = load_initialize_show(project_file)

        self.assertEqual(module.get_project_show_name(), "S3Bishop")

    def test_run_initializes_structure_with_derived_project_name(self) -> None:
        project_file = str(Path("DifferentDirectory") / "DefectToolsDev.uproject")
        module = load_initialize_show(project_file)
        expected_result = {"show_name": "DefectToolsDev"}

        with TemporaryDirectory() as temporary:
            module.get_settings_file_path = lambda: str(Path(temporary) / "settings.ini")
            module.resolve_automatic_show_folder = Mock(return_value=str(Path(temporary) / "uncreated_show"))
            with patch.object(module, "create_show_structure", return_value=expected_result) as create:
                result = module.run()

        create.assert_called_once_with("DefectToolsDev")
        self.assertIs(result, expected_result)

    def test_missing_project_path_fails_before_creating_structure(self) -> None:
        for project_file in (None, ""):
            with self.subTest(project_file=project_file):
                module = load_initialize_show(project_file)
                with patch.object(module, "create_show_structure") as create:
                    with self.assertRaisesRegex(RuntimeError, "current Unreal project file"):
                        module.run()

                create.assert_not_called()

    def test_unreal_structure_creation_only_reports_external_folder_pointer(self) -> None:
        module = load_initialize_show("S3Bishop.uproject")
        with TemporaryDirectory() as temporary:
            external_folder = Path(temporary) / "uncreated_external_show"
            module.get_saved_show_file_server_path = Mock(return_value=str(external_folder))
            with (
                patch.object(module, "build_all_game_paths", return_value=["/Game/_s3bishop"]),
                patch.object(module, "ensure_unreal_directory", return_value="exists"),
                patch.object(module, "ensure_placeholder_blueprint", return_value=("exists", "/Game/_s3bishop/_showholder")),
                patch.object(module, "create_file_server_structure") as create_external,
                patch.object(module, "ensure_file_server_directory") as create_directory,
                patch.object(module, "ensure_show_manifest") as create_manifest,
                patch.object(module.os, "makedirs") as make_directories,
            ):
                result = module.create_new_show_structure(
                    "S3Bishop", "_s3bishop", "/Game/_s3bishop", str(Path(temporary) / "settings.ini"), "S3Bishop"
                )

            create_external.assert_not_called()
            create_directory.assert_not_called()
            create_manifest.assert_not_called()
            make_directories.assert_not_called()
            self.assertFalse(external_folder.exists())
            self.assertFalse(result["file_server_structure_created"])
            self.assertEqual(result["created_file_server_folders"], 0)
            self.assertEqual(result["created_file_server_files"], 0)


class AutomaticInitializationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.settings_path = str(Path(temporary.name) / "QuickWidgetToolsSettings.ini")
        self.project_file = str(Path("DifferentDirectory") / "S3Bishop.uproject")
        self.module = self.load_module()
        self.show_folder = str(Path(temporary.name) / "uncreated_show").replace("\\", "/")
        self.module.resolve_automatic_show_folder = Mock(return_value=self.show_folder)
        self.module.find_existing_show_root_game_path = Mock(return_value=("/Game/_s3bishop", False))
        self.creation = Mock(side_effect=lambda **kwargs: dict(kwargs))
        self.module.create_new_show_structure = self.creation

    def load_module(self):
        module = load_initialize_show(self.project_file)
        module.get_settings_file_path = lambda: self.settings_path
        return module

    def saved_value(self, key: str) -> str:
        return self.module.get_section_value(
            self.module.read_text_file(self.settings_path), self.module.SETTINGS_SECTION, key
        )

    def test_blank_state_initializes_and_persists_success(self) -> None:
        result = self.module.auto_initialize_if_needed("  ")

        self.assertEqual(result["show_name"], "S3Bishop")
        self.assertTrue(result["auto_initialized"])
        self.assertTrue(result["initialized_now"])
        self.assertFalse(result["skipped"])
        self.assertEqual(self.saved_value("show_name"), "S3Bishop")
        self.assertEqual(self.saved_value("AutoInitializedShowName"), "S3Bishop")
        self.creation.assert_called_once()

    def test_reopening_restores_success_without_initializing_again(self) -> None:
        self.module.auto_initialize_if_needed()
        reopened = self.load_module()

        with patch.object(reopened, "run") as initialize:
            result = reopened.auto_initialize_if_needed()

        initialize.assert_not_called()
        self.assertEqual(result["show_name"], "S3Bishop")
        self.assertTrue(result["auto_initialized"])
        self.assertFalse(result["initialized_now"])
        self.assertTrue(result["skipped"])

    def test_nonempty_widget_name_skips_automatic_initialization(self) -> None:
        with patch.object(self.module, "run") as initialize:
            result = self.module.auto_initialize_if_needed(" ManualShow ")

        initialize.assert_not_called()
        self.assertEqual(result["show_name"], "ManualShow")
        self.assertFalse(result["auto_initialized"])
        self.assertTrue(result["skipped"])
        self.assertEqual(self.saved_value("show_name"), "")

    def test_saved_manual_name_takes_precedence_and_backfills_missing_folder(self) -> None:
        self.module.write_show_name_setting("SavedManualShow")

        with patch.object(self.module, "run") as initialize:
            result = self.module.auto_initialize_if_needed("WidgetText")

        initialize.assert_not_called()
        self.assertEqual(result["show_name"], "SavedManualShow")
        self.assertFalse(result["auto_initialized"])
        self.assertFalse(result["skipped"])
        self.assertEqual(result["show_folder"], self.show_folder)

    def test_stale_auto_marker_does_not_show_success_for_another_name(self) -> None:
        self.module.write_show_name_setting("PreviousShow", auto_initialized=True)
        text = self.module.upsert_section_key(
            self.module.read_text_file(self.settings_path),
            self.module.SETTINGS_SECTION,
            "show_name",
            "DifferentShow",
        )
        self.module.write_text_file(self.settings_path, text)

        with patch.object(self.module, "run") as initialize:
            result = self.module.auto_initialize_if_needed()

        initialize.assert_not_called()
        self.assertFalse(result["auto_initialized"])
        self.assertEqual(result["show_name"], "DifferentShow")

    def test_explicit_manual_override_is_honored_and_clears_auto_status(self) -> None:
        self.module.auto_initialize_if_needed()
        self.creation.reset_mock()

        self.module.run(" CustomShow ")

        self.assertEqual(self.creation.call_args.kwargs["requested_show_name"], "CustomShow")
        self.assertEqual(self.saved_value("show_name"), "CustomShow")
        self.assertEqual(self.saved_value("AutoInitializedShowName"), "")
        self.assertFalse(self.module.auto_initialize_if_needed()["auto_initialized"])

    def test_creation_failure_leaves_name_blank_and_allows_manual_retry(self) -> None:
        self.creation.side_effect = RuntimeError("Failed to save placeholder")

        with self.assertRaisesRegex(RuntimeError, "Failed to save placeholder"):
            self.module.auto_initialize_if_needed()

        self.assertEqual(self.saved_value("show_name"), "")
        self.assertEqual(self.saved_value("AutoInitializedShowName"), "")

        # A failed attempt may leave its root folder behind. That alone must
        # never skip the remaining creation work on retry.
        self.module.find_existing_show_root_game_path.return_value = ("/Game/_s3bishop", True)
        self.creation.side_effect = lambda **kwargs: dict(kwargs)
        self.module.run("S3Bishop")

        self.assertEqual(self.creation.call_count, 2)
        self.assertEqual(self.saved_value("show_name"), "S3Bishop")
        self.assertEqual(self.saved_value("AutoInitializedShowName"), "")

    def test_failed_auto_marker_save_restores_blank_state_for_retry(self) -> None:
        original_text = "[Unrelated]\nKeep=value\n"
        self.module.write_text_file(self.settings_path, original_text)
        write_setting = self.module.write_show_name_setting

        def fail_marker_save(show_name, auto_initialized=False):
            if auto_initialized:
                raise OSError("Cannot save automatic initialization status")
            return write_setting(show_name)

        with patch.object(self.module, "write_show_name_setting", side_effect=fail_marker_save):
            with self.assertRaisesRegex(OSError, "Cannot save automatic"):
                self.module.auto_initialize_if_needed()

        self.assertEqual(self.module.read_text_file(self.settings_path), original_text)
        self.assertEqual(self.saved_value("show_name"), "")
        self.assertTrue(self.module.auto_initialize_if_needed()["initialized_now"])

    def test_failed_settings_commit_does_not_persist_manual_name(self) -> None:
        write_setting = self.module.write_show_name_setting

        def fail_after_write(show_name):
            write_setting(show_name)
            raise OSError("Settings verification failed")

        with patch.object(self.module, "write_show_name_setting", side_effect=fail_after_write):
            with self.assertRaisesRegex(OSError, "Settings verification failed"):
                self.module.run("ManualRetry")

        self.assertEqual(self.saved_value("show_name"), "")
        self.assertEqual(self.saved_value("AutoInitializedShowName"), "")

    def test_previously_configured_complete_show_keeps_structure_untouched(self) -> None:
        self.module.write_show_name_setting("S3Bishop")
        self.module.find_existing_show_root_game_path.return_value = ("/Game/_s3bishop", True)
        self.module.unreal.EditorAssetLibrary = SimpleNamespace(
            does_directory_exist=lambda _path: True,
            does_asset_exist=lambda _path: True,
        )

        result = self.module.run("S3Bishop")

        self.creation.assert_not_called()
        self.assertTrue(result["skipped_structure_creation"])


class ClearInitializationStateTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.settings_path = Path(temporary.name) / "QuickWidgetToolsSettings.ini"
        self.module = load_initialize_show("S3Bishop.uproject")
        self.module.get_settings_file_path = lambda: str(self.settings_path)
        self.module.resolve_automatic_show_folder = Mock(
            return_value=str(Path(temporary.name) / "uncreated_show").replace("\\", "/")
        )
        self.module.find_existing_show_root_game_path = Mock(return_value=("/Game/_s3bishop", False))
        self.module.create_new_show_structure = Mock(side_effect=lambda **kwargs: dict(kwargs))

    def write_initial_settings(self) -> bytes:
        original = (
            "; Keep this comment and Windows line endings\r\n"
            "[Unrelated]\r\n"
            "show_name=UnrelatedShow\r\n"
            "AutoInitializedShowName=UnrelatedMarker\r\n"
            f"[{self.module.SETTINGS_SECTION}]\r\n"
            "show_name=OldShow\r\n"
            "AutoInitializedShowName=OldShow\r\n"
            "ShowFileServerPath=Z:/Shows/OldShow\r\n"
            "AutoInitializedShowFolder=Z:/Shows/OldShow\r\n"
            "AutoInitializedShowFolderName=OldShow\r\n"
            "ShowFolderSource=auto\r\n"
            "CustomSetting=Keep Me\r\n"
            "show_name=DuplicateShow\r\n"
            "  AutoInitializedShowName = SpacedMarker\r\n"
            "[AnotherSection]\r\n"
            "Keep=exactly this"
        ).encode("utf-8")
        self.settings_path.write_bytes(original)
        return original

    def test_reset_clears_only_initialization_keys_and_preserves_other_content(self) -> None:
        original = self.write_initial_settings()
        expected = (
            original.replace(b"show_name=OldShow", b"show_name=")
            .replace(b"AutoInitializedShowName=OldShow", b"AutoInitializedShowName=")
            .replace(b"show_name=DuplicateShow", b"show_name=")
            .replace(b"  AutoInitializedShowName = SpacedMarker", b"  AutoInitializedShowName =")
            .replace(b"ShowFileServerPath=Z:/Shows/OldShow", b"ShowFileServerPath=")
            .replace(b"AutoInitializedShowFolder=Z:/Shows/OldShow", b"AutoInitializedShowFolder=")
            .replace(b"AutoInitializedShowFolderName=OldShow", b"AutoInitializedShowFolderName=")
            .replace(b"ShowFolderSource=auto", b"ShowFolderSource=")
        )

        result = self.module.clear_initialization_state_for_test()

        self.assertEqual(str(self.settings_path), result)
        self.assertEqual(expected, self.settings_path.read_bytes())
        for key in (
            "show_name", "AutoInitializedShowName", "ShowFileServerPath",
            "AutoInitializedShowFolder", "AutoInitializedShowFolderName", "ShowFolderSource",
        ):
            self.assertEqual(
                "", self.module.get_section_value(
                    self.module.read_text_file(str(self.settings_path)), self.module.SETTINGS_SECTION, key
                )
            )

    def test_reset_missing_config_does_not_create_a_file(self) -> None:
        with patch.object(self.module, "write_text_file") as write:
            result = self.module.clear_initialization_state_for_test()

        self.assertEqual(str(self.settings_path), result)
        self.assertFalse(self.settings_path.exists())
        write.assert_not_called()

    def test_reset_missing_settings_section_keeps_file_unchanged(self) -> None:
        original = b"[Other]\r\nshow_name=Keep\r\n"
        self.settings_path.write_bytes(original)
        with patch.object(self.module, "write_text_file") as write:
            self.module.clear_initialization_state_for_test()

        self.assertEqual(original, self.settings_path.read_bytes())
        write.assert_not_called()

    def test_failed_atomic_reset_keeps_existing_config(self) -> None:
        original = self.write_initial_settings()
        with patch.object(self.module.os, "replace", side_effect=OSError("Cannot replace settings")):
            with self.assertRaisesRegex(OSError, "Cannot replace settings"):
                self.module.clear_initialization_state_for_test()

        self.assertEqual(original, self.settings_path.read_bytes())
        self.assertEqual([self.settings_path], list(self.settings_path.parent.iterdir()))

    def test_failed_reset_verification_restores_original_config(self) -> None:
        original = self.write_initial_settings()
        with patch.object(self.module, "get_section_value", return_value="NotCleared"):
            with self.assertRaisesRegex(RuntimeError, "reset verification failed"):
                self.module.clear_initialization_state_for_test()

        self.assertEqual(original, self.settings_path.read_bytes())

    def test_reset_allows_guarded_auto_initialization_again(self) -> None:
        self.module.write_show_name_setting("OldShow", auto_initialized=True)
        self.module.clear_initialization_state_for_test()
        with patch.object(self.module, "run", wraps=self.module.run) as run:
            result = self.module.auto_initialize_if_needed()

        run.assert_called_once_with()
        self.assertEqual("S3Bishop", result["show_name"])
        self.assertTrue(result["auto_initialized"])
        self.assertTrue(result["initialized_now"])


if __name__ == "__main__":
    unittest.main()
