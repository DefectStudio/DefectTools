"""Check Shot Manager's cached and full lists, including row metadata alignment."""
import importlib
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


PLUGIN = Path(__file__).resolve().parents[1] / "Content" / "Python"
ROOT = "/Game/_pvplaunch/Sequences"


class ShotListingTests(unittest.TestCase):
    def setUp(self):
        # Deliberately interleaved registry results, with equal suffixes and a
        # suffix longer than four digits to distinguish numeric from text order.
        self.names = [
            "PVP_050_0064", "PVP_030_0066", "PVP_030_10000", "PVP_050_0065",
            "PVP_030_0065", "PVP_024_0100", "PVP_030_9999", "PVP_050_0062",
        ]
        self.expected = [
            "PVP_024_0100", "PVP_030_0065", "PVP_030_0066", "PVP_030_9999",
            "PVP_030_10000", "PVP_050_0062", "PVP_050_0064", "PVP_050_0065",
        ]
        self.metadata = {
            name: (1000 + i, 1100 + i, f"/Game/{name}.{name}")
            for i, name in enumerate(self.names + ["EVO_099_9050"])
        }

        def list_assets(folder, **kwargs):
            prefix = folder.rsplit("/", 1)[1]
            return [f"{folder}/{n}.{n}" for n in self.metadata if n.startswith(prefix + "_")]

        def load_asset(path):
            name = path.split("/")[-2]
            start, end, level = self.metadata[name]
            fields = dict(StartFrame=start, EndFrame=end, AssociatedLevelPathString=level)
            return SimpleNamespace(get_path_name=lambda: path, get_editor_property=fields.__getitem__)

        library = SimpleNamespace(
            does_directory_exist=lambda path: True, does_asset_exist=lambda path: True,
            list_assets=list_assets, find_asset_data=lambda path: None,
        )
        registry = SimpleNamespace(get_sub_paths=lambda path, recurse: [ROOT + "/PVP", ROOT + "/EVO"])
        unreal = SimpleNamespace(
            EditorAssetLibrary=library, load_asset=load_asset, log=lambda _: None,
            AssetRegistryHelpers=SimpleNamespace(get_asset_registry=lambda: registry),
        )
        self.enterContext(patch.object(sys, "path", [str(PLUGIN), *sys.path]))
        self.enterContext(patch.dict(sys.modules, {"unreal": unreal}))
        for module in ("gather_shot_summaries", "gather_all_shots_and_frame_ranges"):
            sys.modules.pop(module, None)
        self.full = importlib.import_module("gather_all_shots_and_frame_ranges")
        self.cached = importlib.import_module("gather_shot_summaries")

    def check_rows(self, builder, sequence, expected):
        names, starts, ends, levels, found = builder.run("pvplaunch", sequence)
        self.assertEqual(found, 1)
        self.assertEqual(names, expected)
        self.assertEqual(list(zip(starts, ends, levels, strict=True)),
                         [self.metadata[name] for name in names])

    def test_cached_rows_sort_by_group_then_shot(self):
        self.check_rows(self.cached, "PVP", self.expected)

    def test_full_rows_sort_by_group_then_shot(self):
        self.check_rows(self.full, "PVP", self.expected)

    def test_all_keeps_sequence_prefix_first(self):
        self.check_rows(self.full, "ALL", ["EVO_099_9050", *self.expected])


if __name__ == "__main__":
    unittest.main()
