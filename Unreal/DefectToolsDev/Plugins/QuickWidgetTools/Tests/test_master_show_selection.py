from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


PYTHON_ROOT = Path(__file__).resolve().parents[1] / "Content" / "Python"


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", PYTHON_ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MasterShowSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.settings_path = Path(temporary.name) / "QuickWidgetToolsSettings.ini"
        self.folders = ["/Game/_Aardvark", "/Game/_s3bishop"]
        unreal_boundary = ModuleType("unreal")
        registry = SimpleNamespace(get_sub_paths=lambda *_args, **_kwargs: self.folders)
        unreal_boundary.AssetRegistryHelpers = SimpleNamespace(get_asset_registry=lambda: registry)
        unreal_boundary.EditorAssetLibrary = SimpleNamespace(
            does_asset_exist=lambda path: path.endswith("/_showholder") or path.startswith("/Game/_Aardvark/"),
            does_directory_exist=lambda path: path.startswith("/Game/_Aardvark/"),
            list_assets=lambda *_args, **_kwargs: [],
        )
        unreal_boundary.log = Mock()
        unreal_boundary.log_warning = Mock()
        unreal_boundary.log_error = Mock()
        unreal_patch = patch.dict(sys.modules, {"unreal": unreal_boundary})
        unreal_patch.start()
        self.addCleanup(unreal_patch.stop)
        self.initializer = load_script("initialize_show")
        self.initializer.get_settings_file_path = lambda: str(self.settings_path)
        self.getter = load_script("get_showname")
        shared_patch = patch.dict(
            sys.modules, {"initialize_show": self.initializer, "get_showname": self.getter}
        )
        shared_patch.start()
        self.addCleanup(shared_patch.stop)
        self.creator = load_script("create_master_sequence")
        self.updater = load_script("update_master_shot_sequence_subsequences")
        self.consumers = (self.creator, self.updater)

    def save_show_name(self, name: str) -> None:
        self.settings_path.write_text(
            f"[{self.initializer.SETTINGS_SECTION}]\nshow_name={name}\n", encoding="utf-8"
        )

    def test_configured_name_resolves_only_actual_sanitized_folder(self) -> None:
        self.save_show_name("S3_Bishop")
        before_text = self.settings_path.read_text(encoding="utf-8")

        for consumer in self.consumers:
            with self.subTest(consumer=consumer.__name__):
                self.assertEqual(consumer._read_show_name_from_settings(), "S3_Bishop")
                self.assertEqual(consumer._candidate_show_folders(), ["/Game/_s3bishop"])

        self.assertEqual(self.settings_path.read_text(encoding="utf-8"), before_text)

    def test_missing_configured_show_does_not_fall_back_to_other_roots(self) -> None:
        self.save_show_name("MissingShow")

        for consumer in self.consumers:
            with self.subTest(consumer=consumer.__name__):
                self.assertEqual(consumer._candidate_show_folders(), [])

    def test_invalid_configured_show_does_not_fall_back_to_other_roots(self) -> None:
        self.save_show_name("!!!")

        for consumer in self.consumers:
            with self.subTest(consumer=consumer.__name__):
                self.assertEqual(consumer._candidate_show_folders(), [])

    def test_unconfigured_project_keeps_legacy_candidates(self) -> None:
        for consumer in self.consumers:
            with self.subTest(consumer=consumer.__name__):
                self.assertEqual(consumer._candidate_show_folders(), self.folders)

    def test_unreadable_settings_do_not_fall_back_to_other_roots(self) -> None:
        with patch.object(self.initializer, "read_text_file", side_effect=OSError("Unreadable settings")):
            for consumer in self.consumers:
                with self.subTest(consumer=consumer.__name__):
                    self.assertEqual(consumer._candidate_show_folders(), [])

    def test_sequence_missing_from_configured_show_does_not_target_another_show(self) -> None:
        self.save_show_name("S3_Bishop")

        self.assertEqual(self.creator._find_show_folder_for_sequence("AAA"), "")

    def test_master_missing_from_configured_show_does_not_load_another_show(self) -> None:
        self.save_show_name("S3_Bishop")
        other_show_master = object()

        def load_sequence(path):
            return other_show_master if path.startswith("/Game/_Aardvark/") else None

        with patch.object(self.updater, "_load_level_sequence", side_effect=load_sequence) as load:
            self.assertEqual(self.updater._find_master_sequence("AAA_0010"), (None, ""))

        self.assertTrue(load.called)
        self.assertTrue(all(call.args[0].startswith("/Game/_s3bishop/") for call in load.call_args_list))


if __name__ == "__main__":
    unittest.main()
