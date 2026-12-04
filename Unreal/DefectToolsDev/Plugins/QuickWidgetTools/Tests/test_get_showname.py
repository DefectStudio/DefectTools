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


class GetShowNameTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.settings_path = Path(temporary.name) / "QuickWidgetToolsSettings.ini"
        self.folders = ["/Game/_Aardvark", "/Game/_S3Bishop"]
        self.showholders = {f"{folder}/_showholder" for folder in self.folders}
        unreal_boundary = ModuleType("unreal")
        registry = SimpleNamespace(get_sub_paths=lambda *_args, **_kwargs: self.folders)
        unreal_boundary.AssetRegistryHelpers = SimpleNamespace(get_asset_registry=lambda: registry)
        unreal_boundary.EditorAssetLibrary = SimpleNamespace(
            does_asset_exist=lambda asset: asset in self.showholders
        )
        unreal_boundary.log = Mock()
        unreal_boundary.log_warning = Mock()
        unreal_boundary.log_error = Mock()
        self.unreal = unreal_boundary
        module_patch = patch.dict(sys.modules, {"unreal": unreal_boundary})
        module_patch.start()
        self.addCleanup(module_patch.stop)
        self.initializer = load_script("initialize_show")
        self.initializer.get_settings_file_path = lambda: str(self.settings_path)
        initializer_patch = patch.dict(sys.modules, {"initialize_show": self.initializer})
        initializer_patch.start()
        self.addCleanup(initializer_patch.stop)
        self.getter = load_script("get_showname")

    def save_show_name(self, show_name: str) -> None:
        self.settings_path.write_text(
            f"[{self.initializer.SETTINGS_SECTION}]\nshow_name={show_name}\n", encoding="utf-8"
        )

    def test_configured_show_wins_over_alphabetically_earlier_show(self) -> None:
        self.save_show_name("S3Bishop")

        self.assertEqual(self.getter.run(), "S3Bishop")

    def test_matching_uses_sanitized_name_and_returns_actual_folder_case(self) -> None:
        self.save_show_name("MY_Show")
        self.folders.append("/Game/_MyShow")
        self.showholders.add("/Game/_MyShow/_showholder")

        self.assertEqual(self.getter.run(), "MyShow")

    def test_numeric_show_matches_initializer_prefix(self) -> None:
        self.save_show_name("123Show")
        self.folders.append("/Game/_show123show")
        self.showholders.add("/Game/_show123show/_showholder")

        self.assertEqual(self.getter.run(), "show123show")

    def test_missing_configured_show_does_not_select_another_show(self) -> None:
        self.save_show_name("MissingShow")

        self.assertEqual(self.getter.run(), "")
        self.unreal.log_warning.assert_called()

    def test_configured_show_requires_its_showholder(self) -> None:
        self.save_show_name("S3Bishop")
        self.showholders.remove("/Game/_S3Bishop/_showholder")

        self.assertEqual(self.getter.run(), "")

    def test_invalid_configured_name_does_not_match_default_show(self) -> None:
        self.save_show_name("!!!")
        self.folders.append("/Game/_showname")
        self.showholders.add("/Game/_showname/_showholder")

        self.assertEqual(self.getter.run(), "")

    def test_no_saved_name_preserves_legacy_first_valid_show(self) -> None:
        self.assertEqual(self.getter.run(), "Aardvark")

    def test_no_saved_name_skips_folders_without_showholders(self) -> None:
        self.showholders.remove("/Game/_Aardvark/_showholder")

        self.assertEqual(self.getter.run(), "S3Bishop")

    def test_settings_read_failure_does_not_select_another_show(self) -> None:
        with patch.object(self.initializer, "read_text_file", side_effect=OSError("Unreadable settings")):
            self.assertEqual(self.getter.run(), "")

        self.unreal.log_warning.assert_called()


if __name__ == "__main__":
    unittest.main()
