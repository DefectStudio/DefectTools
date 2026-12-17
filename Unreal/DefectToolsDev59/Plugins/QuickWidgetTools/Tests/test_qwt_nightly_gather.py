"""Synthetic project only. No editor, network, credentials or media needed."""

from datetime import datetime
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class _LevelSequence:
    pass


class _Shot:
    def __init__(self, path, active, order):
        self.path = path
        self.props = dict(IsActive=active, ShotOrderNumber=order)

    def get_editor_property(self, name):
        return self.props[name]

    def get_path_name(self):
        return self.path


class GatherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="QWT-Gather-")
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.cfg = self.project / "Saved" / "Config" / "WindowsEditor"
        self.cfg.mkdir(parents=True)
        self.output = self.project / "show" / "sequences"
        self.set_output(self.output)
        self.asset_root = "/Game/_show/Sequences"
        self.folders = {self.asset_root: []}
        self.assets = {"/Game/_show/_showholder": True}
        self.logs = []

        def list_assets(path, *, recursive, include_folder):
            self.assertFalse(recursive)
            return [entry for entry in self.folders[path] if include_folder or not entry.endswith("/")]

        library = SimpleNamespace(
            list_assets=list_assets,
            does_directory_exist=lambda path: path.rstrip("/") in self.folders,
            does_asset_exist=lambda path: path.replace("//", "/") in self.assets,
            load_asset=self.assets.get,
        )
        registry = SimpleNamespace(get_sub_paths=lambda *args, **kwargs: ["/Game/_show"])
        unreal = SimpleNamespace(
            Paths=SimpleNamespace(project_dir=lambda: str(self.project), convert_relative_path_to_full=str),
            AssetRegistryHelpers=SimpleNamespace(get_asset_registry=lambda: registry),
            EditorAssetLibrary=library, load_asset=self.assets.get, LevelSequence=_LevelSequence,
            log=self.logs.append, log_warning=self.logs.append, log_error=self.logs.append,
        )
        source = Path(__file__).resolve().parents[1] / "Content" / "Python"
        self.enterContext(patch.object(sys, "path", [str(source)] + sys.path))
        self.enterContext(patch.dict(sys.modules, {"unreal": unreal}))
        for module in ("gather_show_active_beauty_mp4s", "build_active_beauty_mp4_dump",
                       "qwt_nightly_gather", "shot_manifest_validation", "get_sequences"):
            sys.modules.pop(module, None)
        self.g = importlib.import_module("gather_show_active_beauty_mp4s")
        self.g._open_folder_in_file_browser = Mock()
        self.g.datetime = Mock()
        self.g.datetime.now.return_value = datetime(2026, 12, 16, 20, 15)
        self.receipt = self.g._receipt_path()
        self.primary = "EVO_000_1090"
        self.duplicate_number = "EVO_001_1090"
        self.hero = self.add(self.primary, True, 999)
        self.add(self.duplicate_number, False, 9999)
        self.add("TOR_001_0550", True, 0, media=False)
        self.add("ZZZ_000_0010", True, 12)

    def set_output(self, folder):
        (self.cfg / "QuickWidgetToolsSettings.ini").write_text(
            f"[/Script/QuickWidgetTools.RenderToolSettings]\nOutputPath={folder}\n", encoding="utf-8")

    def add(self, name, active, order, media=True, master=True):
        sequence = name.split("_")[0]
        root = f"{self.asset_root}/{sequence}"
        if root not in self.folders:
            self.folders[self.asset_root].append(root + "/")
            self.folders[root] = []
            self.assets[root + "/_sequenceholder"] = True
        self.folders[root].append(f"{root}/{name}/")
        if master:
            seq = f"{root}/{name}.{name}"
            self.folders[root].append(seq)
            self.assets[seq] = _LevelSequence()
        path = f"{root}/{name}/{name}_Data.{name}_Data"
        shot = _Shot(path, active, order)
        self.assets[path] = shot
        if media:
            source = self.output / sequence / name / "lite" / "unreal" / "_output"
            source.mkdir(parents=True)
            for suffix in ("mp4", "mov"):
                (source / f"hero_beauty.{suffix}").write_bytes(b"dummy")
        return shot

    def gather(self):
        path = self.g.run(["EVO", "EVO", "zzz", "TOR"], ".MP4")
        self.assertTrue(path)
        return Path(path)

    def saved(self):
        return json.loads(self.receipt.read_text(encoding="utf-8"))

    def replace(self, value):
        self.receipt.write_text(json.dumps(value), encoding="utf-8")

    def test_only_gathered_copies_and_current_unreal_state(self):
        folder = self.gather()
        self.assertEqual(folder.name, "20261216_2015_heroMP4s")
        self.g._open_folder_in_file_browser.assert_called_once_with(str(folder))
        self.assertEqual([p.name for p in folder.iterdir()], ["999_hero_beauty.mp4"])
        (folder / "050_other_beauty.mp4").write_bytes(b"unrelated")
        saved = self.saved()
        self.assertEqual(set(saved), {"show", "folder", "rows"})
        self.assertEqual(len(saved["rows"]), 1)
        self.assertEqual(set(saved["rows"][0]), {"sequence", "shot", "path", "size", "mtime_ns"})
        self.hero.props["ShotOrderNumber"] = 0
        self.add("PVP_002_1000", False, 999, master=False, media=False)
        current = self.g.nightly_input()
        self.assertEqual(set(current), {"show", "folder", "shots", "rows", "warnings"})
        self.assertEqual(current["rows"], saved["rows"])
        self.assertEqual({r["shot"]: (r["active"], r["order"]) for r in current["shots"]}, {
            self.primary: (True, 0), self.duplicate_number: (False, 9999),
            "TOR_001_0550": (True, 0), "PVP_002_1000": (False, 999),
        })
        self.assertTrue(any("TOR_001_0550" in item for item in current["warnings"]))
        self.assertEqual(self.saved(), saved)

    def test_same_minute_generates_independent_gathers(self):
        first = self.gather()
        second = self.gather()
        self.assertEqual(second.name, first.name + "_02")
        self.assertEqual(self.g.nightly_input()["folder"], str(second))
        self.assertEqual(len(self.g.nightly_input()["rows"]), 1)
        self.assertTrue((first / "999_hero_beauty.mp4").exists())

    def test_missing_corrupt_and_stale_receipts(self):
        for content in (None, "", "{}", "{bad"):
            if content is not None:
                self.receipt.write_text(content)
            with self.assertRaisesRegex(ValueError, "Gather Show MP4 first"):
                self.g.nightly_input()
        self.gather()
        self.assertTrue(self.g.run(["EVO"], "mov"))
        self.assertFalse(self.receipt.exists())
        self.gather()
        self.assertEqual(self.g.run(["ZZZ"]), "")
        self.assertFalse(self.receipt.exists())
        self.gather()
        with patch.object(self.g.active_beauty, "_safe_copy_file", return_value=False):
            self.assertEqual(self.g.run(["EVO"]), "")
        self.assertFalse(self.receipt.exists())

    def test_atomic_failure_never_reuses_old_receipt(self):
        self.gather()
        with patch.object(self.g.receipt.os, "replace", side_effect=OSError("synthetic")):
            self.gather()
        self.assertFalse(list(self.cfg.glob(self.receipt.name + "*")))
        self.assertTrue(any("Receipt save failed" in item for item in self.logs))

    def test_partial_success_excludes_failed_and_empty(self):
        self.add("EVO_001_0123", True, 100)
        self.add("EVO_001_0124", True, 200)
        copy = self.g.active_beauty._safe_copy_file

        def partial(source, destination):
            if "0123" in source:
                Path(destination).write_bytes(b"partial")
                return False
            if "0124" in source:
                Path(destination).touch()
                return True
            return copy(source, destination)

        with patch.object(self.g.active_beauty, "_safe_copy_file", partial):
            self.gather()
        batch = self.g.nightly_input()
        self.assertEqual([row["shot"] for row in batch["rows"]], [self.primary])
        self.assertTrue(all(any(name in w for w in batch["warnings"]) for name in ("0123", "0124")))

    def test_unreadable_or_redirected_metadata_never_becomes_false_or_zero(self):
        invalid = [
            self.add("EVO_000_1001", "false", 10),
            self.add("EVO_000_1002", True, False),
            self.add("EVO_000_1003", True, -1),
            self.add("EVO_000_1004", False, 9),
            self.add("EVO_000_1005", True, 5),
            self.add("EVO_000_1006", True, 6),
        ]
        del invalid[3].props["ShotOrderNumber"]
        invalid[4].path = self.hero.path
        del self.assets[invalid[5].path]
        self.gather()
        batch = self.g.nightly_input()
        self.assertEqual(len(batch["rows"]), 1)
        self.assertTrue(all(any(f"EVO_000_100{i}" in w for w in batch["warnings"]) for i in range(1, 7)))
        self.assertFalse(any(r["shot"].startswith("EVO_000_100") for r in batch["shots"]))

    def test_deactivated_since_gather(self):
        second = self.add("EVO_002_1050", True, 0)
        self.gather()
        self.hero.props["IsActive"] = False
        self.assertEqual([r["shot"] for r in self.g.nightly_input()["rows"]], ["EVO_002_1050"])
        second.props["IsActive"] = False
        with self.assertRaisesRegex(ValueError, "Gather Show MP4 again"):
            self.g.nightly_input()

    def test_reject_changed_missing_or_duplicate_file(self):
        self.gather()
        saved = self.saved()
        row = saved["rows"][0]
        self.replace(dict(saved, rows=[row, row]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.g.nightly_input()
        self.replace(saved)
        path = Path(row["path"])
        timestamp = row["mtime_ns"] + 5_000_000_000
        os.utime(path, ns=(timestamp, timestamp))
        with self.assertRaisesRegex(ValueError, "changed"):
            self.g.nightly_input()
        path.write_bytes(b"changed size")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.g.nightly_input()
        path.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            self.g.nightly_input()

    def test_reject_wrong_project_outside_folder_or_injected_metadata(self):
        folder = self.gather()
        saved = self.saved()
        row = saved["rows"][0]
        for invalid in (
            dict(saved, show="other"),
            dict(saved, folder=str(folder.parent.parent / folder.name)),
            dict(saved, rows=[dict(row, path=str(folder.parent / "other_beauty.mp4"))]),
            dict(saved, rows=[dict(row, active=False, order=7)]),
        ):
            self.replace(invalid)
            with self.assertRaisesRegex(ValueError, "Gather Show MP4 first"):
                self.g.nightly_input()
        self.replace(saved)
        self.set_output(self.project / "other" / "sequences")
        with self.assertRaisesRegex(ValueError, "output path"):
            self.g.nightly_input()


if __name__ == "__main__":
    unittest.main()
