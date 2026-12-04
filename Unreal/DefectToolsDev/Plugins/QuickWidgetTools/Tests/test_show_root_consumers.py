"""Keep show-dependent utilities aligned with the central configured show resolver."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "Content" / "Python"
CONSUMERS = (
    "get_active_shots",
    "get_shot_info",
    "cache_shot_frame_ranges_to_data_assets",
    "shot_subsequence_version_up",
    "build_active_hero_links",
    "build_active_beauty_mp4_dump",
    "hero_latest_render",
)


class ShowRootConsumerTests(unittest.TestCase):
    def load_consumer(self, name, resolved_show):
        unreal = ModuleType("unreal")
        unreal.log = Mock()
        unreal.log_warning = Mock()
        unreal.log_error = Mock()
        registry = SimpleNamespace(
            get_sub_paths=Mock(return_value=["/Game/_AAAOther", "/Game/_ZConfigured"])
        )
        unreal.AssetRegistryHelpers = SimpleNamespace(get_asset_registry=Mock(return_value=registry))
        unreal.EditorAssetLibrary = SimpleNamespace(does_asset_exist=Mock(return_value=True))
        resolver = ModuleType("get_showname")
        resolver.run = Mock(return_value=resolved_show)
        spec = importlib.util.spec_from_file_location(f"{name}_under_test", SCRIPTS_DIR / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": unreal, "get_showname": resolver}):
            spec.loader.exec_module(module)
        return module, resolver, unreal

    def test_all_consumers_use_configured_show_even_when_another_root_sorts_first(self):
        for name in CONSUMERS:
            with self.subTest(consumer=name):
                module, resolver, unreal = self.load_consumer(name, "ZConfigured")

                self.assertEqual("ZConfigured", module._find_current_show_name())

                resolver.run.assert_called_once_with()
                unreal.AssetRegistryHelpers.get_asset_registry.assert_not_called()
                unreal.EditorAssetLibrary.does_asset_exist.assert_not_called()
                unreal.log.assert_called_once()
                self.assertIn("ZConfigured", unreal.log.call_args.args[0])
                unreal.log_error.assert_not_called()

    def test_missing_configured_root_does_not_fall_back_to_another_show(self):
        for name in CONSUMERS:
            with self.subTest(consumer=name):
                module, resolver, unreal = self.load_consumer(name, "")

                self.assertEqual("", module._find_current_show_name())

                resolver.run.assert_called_once_with()
                unreal.AssetRegistryHelpers.get_asset_registry.assert_not_called()
                unreal.EditorAssetLibrary.does_asset_exist.assert_not_called()
                if name == "shot_subsequence_version_up":
                    unreal.log_error.assert_not_called()
                else:
                    unreal.log_error.assert_called_once()
                    self.assertIn("Could not find current show folder", unreal.log_error.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
