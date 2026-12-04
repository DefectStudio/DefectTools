from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


PYTHON_DIR = Path(__file__).resolve().parents[1] / "Content" / "Python"
SECTION = "/Script/QuickWidgetTools.RenderToolSettings"
STATE_KEYS = (
    "show_name",
    "AutoInitializedShowName",
    "ShowFileServerPath",
    "AutoInitializedShowFolder",
    "AutoInitializedShowFolderName",
    "ShowFolderSource",
)


class ShowFolderInitializationTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.settings_path = self.root / "QuickWidgetToolsSettings.ini"
        self.defect_root = self.root / "defect"
        self.defect_root.mkdir()
        self.target = self.defect_root / "defecttoolsdev"
        self.legacy_path = self.defect_root / "nightfall" / "sequences"
        self.legacy_path.mkdir(parents=True)

        unreal = ModuleType("unreal")
        unreal.Paths = SimpleNamespace(
            get_project_file_path=lambda: str(self.root / "DefectToolsDev.uproject"),
            project_dir=lambda: str(self.root),
        )
        unreal.log = Mock()
        unreal.log_warning = Mock()
        unreal.log_error = Mock()
        resolver_module = ModuleType("dropbox_show_folder")
        self.resolver = Mock(return_value=self.target)
        resolver_module.resolve_show_folder = self.resolver
        modules = patch.dict(sys.modules, {"unreal": unreal, "dropbox_show_folder": resolver_module})
        modules.start()
        self.addCleanup(modules.stop)

        self.module = self.load_script("initialize_show.py", "initialize_show_under_folder_test")
        self.module.get_settings_file_path = lambda: str(self.settings_path)
        self.module.find_existing_show_root_game_path = Mock(return_value=("/Game/_defecttoolsdev", False))
        self.module.ensure_unreal_directory = Mock(return_value="exists")
        self.module.ensure_placeholder_blueprint = Mock(
            side_effect=lambda folder_game_path, root_game_path: (
                "exists", self.module.get_placeholder_asset_path(folder_game_path, root_game_path)
            )
        )
        self.real_create = self.module.create_new_show_structure
        self.creation = Mock(wraps=self.real_create)
        self.module.create_new_show_structure = self.creation
        self.forbidden_calls = []
        self.deny_external_creation(self.module)
        self.save_state()

    def tearDown(self) -> None:
        for forbidden in self.forbidden_calls:
            forbidden.assert_not_called()
        self.assertFalse(self.target.exists(), "Initialization created the external show directory")

    @staticmethod
    def load_script(filename, module_name):
        spec = importlib.util.spec_from_file_location(module_name, PYTHON_DIR / filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def deny_external_creation(self, module) -> None:
        for name in ("create_file_server_structure", "ensure_file_server_directory", "ensure_show_manifest"):
            forbidden = Mock(side_effect=AssertionError(f"External creation forbidden: {name}"))
            setattr(module, name, forbidden)
            self.forbidden_calls.append(forbidden)

    def save_state(self, **values) -> str:
        text = "[Unrelated]\nKeep=value\n\n" + f"[{SECTION}]\n"
        text += "".join(f"{key}={value}\n" for key, value in values.items())
        self.settings_path.write_text(text, encoding="utf-8")
        return text

    def value(self, key: str) -> str:
        return self.module.get_section_value(
            self.settings_path.read_text(encoding="utf-8"), SECTION, key
        )

    def save_auto_state(self, folder=None, **overrides) -> None:
        folder = self.target if folder is None else folder
        values = {
            "show_name": "DefectToolsDev",
            "AutoInitializedShowName": "DefectToolsDev",
            "ShowFileServerPath": str(folder),
            "AutoInitializedShowFolder": str(folder),
            "AutoInitializedShowFolderName": "DefectToolsDev",
            "ShowFolderSource": "auto",
        }
        values.update(overrides)
        self.save_state(**values)

    def test_blank_auto_initialization_saves_missing_target_as_pointer_only(self) -> None:
        result = self.module.auto_initialize_if_needed()

        self.resolver.assert_called_once_with("DefectToolsDev")
        self.creation.assert_called_once()
        self.assertEqual(Path(result["show_folder"]), self.target)
        self.assertTrue(result["auto_initialized"])
        self.assertEqual(self.value("ShowFolderSource"), "auto")
        self.assertEqual(Path(self.value("AutoInitializedShowFolder")), self.target)
        self.assertEqual(self.value("AutoInitializedShowFolderName"), "DefectToolsDev")
        self.assertEqual(result["summary"]["created_file_server_folders"], 0)
        self.assertEqual(result["summary"]["created_file_server_files"], 0)

    def test_saved_auto_name_repairs_stale_existing_pointer_without_unreal_work(self) -> None:
        self.save_auto_state(self.legacy_path, AutoInitializedShowFolderName="nightfall")

        with patch.object(self.module, "run") as initialize:
            result = self.module.auto_initialize_if_needed()

        initialize.assert_not_called()
        self.creation.assert_not_called()
        self.resolver.assert_called_once_with("DefectToolsDev")
        self.assertEqual(Path(result["show_folder"]), self.target)
        self.assertEqual(Path(self.value("ShowFileServerPath")), self.target)

    def test_reopen_with_completed_markers_skips_resolution_and_creation(self) -> None:
        self.save_auto_state()
        reopened = self.load_script("initialize_show.py", "initialize_show_reopened_folder_test")
        reopened.get_settings_file_path = lambda: str(self.settings_path)
        self.deny_external_creation(reopened)

        with patch.object(reopened, "run") as initialize:
            result = reopened.auto_initialize_if_needed()

        initialize.assert_not_called()
        self.resolver.assert_not_called()
        self.assertEqual(Path(result["show_folder"]), self.target)
        self.assertTrue(result["auto_initialized"])
        self.assertTrue(result["skipped"])

    def test_manual_folder_source_is_preserved_without_resolution(self) -> None:
        self.save_auto_state(self.legacy_path, ShowFolderSource="manual")

        result = self.module.auto_initialize_if_needed()

        self.resolver.assert_not_called()
        self.creation.assert_not_called()
        self.assertEqual(Path(result["show_folder"]), self.legacy_path)
        self.assertEqual(self.value("ShowFolderSource"), "manual")

    def test_legacy_non_auto_name_and_folder_are_preserved(self) -> None:
        self.save_state(show_name="LegacyShow", ShowFileServerPath=str(self.legacy_path))

        result = self.module.auto_initialize_if_needed()

        self.resolver.assert_not_called()
        self.creation.assert_not_called()
        self.assertEqual(result["show_name"], "LegacyShow")
        self.assertEqual(Path(result["show_folder"]), self.legacy_path)

    def test_lookup_or_unreal_failure_restores_all_prior_settings(self) -> None:
        for failure in ("missing_dropbox", "unreal_creation"):
            with self.subTest(failure=failure):
                original = self.save_state(
                    show_name="", AutoInitializedShowName="",
                    ShowFileServerPath=str(self.legacy_path), ShowFolderSource="auto",
                    AutoInitializedShowFolder=str(self.legacy_path),
                    AutoInitializedShowFolderName="nightfall",
                )
                self.resolver.side_effect = None
                self.creation.side_effect = None
                if failure == "missing_dropbox":
                    self.resolver.side_effect = FileNotFoundError("Dropbox defect root missing")
                else:
                    self.creation.side_effect = RuntimeError("Unreal asset save failed")

                with self.assertRaises((FileNotFoundError, RuntimeError)):
                    self.module.auto_initialize_if_needed()

                self.assertEqual(self.settings_path.read_text(encoding="utf-8"), original)

    def test_manual_name_override_resolves_pointer_before_unreal_creation(self) -> None:
        self.save_auto_state(self.legacy_path)
        new_target = self.defect_root / "customshow"
        self.resolver.return_value = new_target
        pointers_seen = []

        def observe_pointer(**kwargs):
            pointers_seen.append(self.value("ShowFileServerPath"))
            return self.real_create(**kwargs)

        self.creation.side_effect = observe_pointer
        summary = self.module.run(" CustomShow ")

        self.resolver.assert_called_once_with("CustomShow")
        self.assertEqual([Path(value) for value in pointers_seen], [new_target])
        self.assertEqual(Path(summary["show_file_server_path"]), new_target)
        self.assertEqual(self.value("show_name"), "CustomShow")
        self.assertEqual(self.value("AutoInitializedShowName"), "")
        self.assertEqual(self.value("AutoInitializedShowFolderName"), "CustomShow")
        self.assertFalse(new_target.exists())

    def load_setter(self):
        setter = self.load_script("show_file_server_path.py", "show_folder_setter_under_test")
        setter._get_settings_file_path = lambda: str(self.settings_path)
        return setter

    def test_manual_save_marks_source_and_clears_automatic_folder_markers(self) -> None:
        self.save_auto_state()
        setter = self.load_setter()
        manual_path = self.root / "ManualShowPointer"

        self.assertEqual(setter.run(str(manual_path)), "true")

        self.assertEqual(Path(self.value("ShowFileServerPath")), manual_path)
        self.assertEqual(self.value("ShowFolderSource"), "manual")
        self.assertEqual(self.value("AutoInitializedShowFolder"), "")
        self.assertEqual(self.value("AutoInitializedShowFolderName"), "")
        self.assertEqual(self.value("AutoInitializedShowName"), "DefectToolsDev")
        self.assertIn("Keep=value", self.settings_path.read_text(encoding="utf-8"))
        self.assertFalse(manual_path.exists())

    def test_failed_manual_save_preserves_entire_previous_settings(self) -> None:
        self.save_auto_state()
        original = self.settings_path.read_text(encoding="utf-8")
        setter = self.load_setter()

        with patch.object(setter.os, "replace", side_effect=OSError("Atomic save failed")):
            self.assertEqual(setter.run(str(self.root / "ManualShowPointer")), "")

        self.assertEqual(self.settings_path.read_text(encoding="utf-8"), original)

    def test_test_reset_clears_all_initialization_keys_and_preserves_other_settings(self) -> None:
        self.save_auto_state()

        self.module.clear_initialization_state_for_test()

        for key in STATE_KEYS:
            self.assertEqual(self.value(key), "", key)
        self.assertIn("Keep=value", self.settings_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
