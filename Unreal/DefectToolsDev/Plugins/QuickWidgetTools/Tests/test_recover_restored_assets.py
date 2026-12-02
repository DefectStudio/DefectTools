"""Exercise in-place recovery safety without opening an Unreal project."""

import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "Content" / "Python" / "recover_restored_assets.py"
SCRATCH_ROOT = Path(os.environ.get("QWT_TEST_TEMP_ROOT", "I:/AICache/QuickWidgetTools-RestoredAsset-InPlace-20261201/UnitTests"))
PACKAGE_BYTES = b"\xc1\x83\x2a\x9e" + b"test package contents"


class AssetData:
    def __init__(self, name, engine, redirector=False):
        self.asset_name, self.engine, self.redirector = name, engine, redirector

    def is_valid(self):
        return True

    def is_redirector(self):
        return self.redirector

    def is_u_asset(self):
        return self.asset_name == "Example_restored" and not self.redirector

    def get_asset(self):
        return self.engine.asset


class Package:
    def get_name(self):
        return "/Game/Sequence/Example_restored"


class Asset:
    def __init__(self, engine):
        self.engine, self.name = engine, "Example"

    def get_outermost(self):
        return self.engine.package

    def get_path_name(self):
        return self.engine.package.get_name() + "." + self.name

    def rename(self, name, outer):
        self.engine.renames.append((name, outer))
        if self.engine.fail_rename:
            return False
        self.name = name
        if self.engine.on_rename:
            self.engine.on_rename()
        return True


class UnrealBoundary(ModuleType):
    def __init__(self, content, source):
        super().__init__("unreal")
        self.content, self.source = content, source
        self.package, self.preloaded = Package(), False
        self.asset = Asset(self)
        self.records = [AssetData("Example", self)]
        self.scans, self.loads, self.renames, self.saves, self.selections, self.messages = [], [], [], [], [], []
        self.dirty, self.collision = [], None
        self.on_load = self.on_rename = None
        self.fail_rename = self.fail_save = False
        self.Paths = SimpleNamespace(project_content_dir=lambda: str(content))
        self.AssetRegistryHelpers = SimpleNamespace(get_asset_registry=lambda: self)
        self.EditorLoadingAndSavingUtils = SimpleNamespace(get_dirty_content_packages=lambda: self.dirty, save_packages=self.save_packages)
        self.EditorAssetLibrary = SimpleNamespace(sync_browser_to_objects=self.selections.append)

    def scan_files_synchronous(self, paths, force):
        self.scans.append((paths, force))

    def get_assets_by_package_name(self, package, disk_only, skip_filtered):
        return self.records

    def load_package(self, package):
        self.loads.append(package)
        if self.on_load:
            self.on_load()
        self.preloaded = True
        return self.package

    def find_object(self, outer, name, follow_redirectors):
        assert follow_redirectors is False
        if name == self.package.get_name():
            return self.package if self.preloaded else None
        return self.collision

    def save_packages(self, packages, dirty_only):
        self.saves.append((packages, dirty_only))
        if self.fail_save:
            return False
        self.source.write_bytes(PACKAGE_BYTES + b" repaired internal name")
        self.records = [AssetData("Example", self, redirector=True), AssetData("Example_restored", self)]
        return True

    def log(self, message):
        self.messages.append(message)

    def log_error(self, message):
        self.messages.append(message)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        SCRATCH_ROOT.mkdir(parents=True, exist_ok=True)
        self.temp = TemporaryDirectory(prefix="case_", dir=str(SCRATCH_ROOT))
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.content = self.root / "Project" / "Content"
        self.source = self.content / "Sequence" / "Example_restored.uasset"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(PACKAGE_BYTES)
        self.engine = UnrealBoundary(self.content, self.source)
        previous = sys.modules.get("unreal")
        sys.modules["unreal"] = self.engine
        self.addCleanup(lambda: sys.modules.__setitem__("unreal", previous) if previous is not None else sys.modules.pop("unreal", None))
        spec = importlib.util.spec_from_file_location("recovery_under_test", SCRIPT)
        self.script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.script)

    def assert_no_write(self):
        self.assertEqual([], self.engine.renames)
        self.assertEqual([], self.engine.saves)

    def test_repairs_internal_name_and_saves_only_same_file(self):
        files_before = sorted(self.content.rglob("*.uasset"))
        result = self.script.recover(str(self.source))
        self.assertEqual("repaired", result["status"])
        self.assertEqual(self.source.as_posix(), result["filename"])
        self.assertEqual([("Example_restored", None)], self.engine.renames)
        self.assertEqual([([self.engine.package], False)], self.engine.saves)
        self.assertEqual(files_before, sorted(self.content.rglob("*.uasset")))
        self.assertEqual([["/Game/Sequence/Example_restored"]], self.engine.selections)

    def test_repeat_with_internal_alias_is_idempotent(self):
        self.script.recover(str(self.source))
        saved_bytes = self.source.read_bytes()
        second = self.script.recover(str(self.source))
        self.assertEqual("already_visible", second["status"])
        self.assertEqual(1, len(self.engine.renames))
        self.assertEqual(1, len(self.engine.saves))
        self.assertEqual(saved_bytes, self.source.read_bytes())

    def test_check_only_does_not_load_rename_or_save(self):
        result = self.script.recover(str(self.source), check_only=True)
        self.assertEqual("checked", result["status"])
        self.assertEqual("/Game/Sequence/Example_restored.Example_restored", result["object_path"])
        self.assertEqual([], self.engine.loads)
        self.assert_no_write()

    def test_file_from_different_project_is_rejected_before_scan(self):
        outside = self.root / "OtherProject" / "Content" / self.source.name
        outside.parent.mkdir(parents=True)
        outside.write_bytes(PACKAGE_BYTES)
        with self.assertRaisesRegex(ValueError, "open project's Content"):
            self.script.recover(str(outside))
        self.assertEqual([], self.engine.scans)
        self.assert_no_write()

    def test_lfs_pointer_is_rejected_before_scan(self):
        self.source.write_text("version https://git-lfs.github.com/spec/v1\noid sha256:test\nsize 123\n")
        with self.assertRaisesRegex(ValueError, "full .uasset"):
            self.script.recover(str(self.source))
        self.assertEqual([], self.engine.scans)
        self.assert_no_write()

    def test_dirty_source_is_rejected_before_load(self):
        self.engine.dirty = [self.engine.package]
        with self.assertRaisesRegex(RuntimeError, "unsaved changes"):
            self.script.recover(str(self.source))
        self.assertEqual([], self.engine.loads)
        self.assert_no_write()

    def test_restored_disk_file_with_cached_old_asset_is_rejected(self):
        self.engine.preloaded = True
        self.engine.asset.name = "PreviouslyRepairedName"
        self.source.write_bytes(PACKAGE_BYTES + b" newly restored historical data")
        restored_bytes = self.source.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "already loaded.*Restart"):
            self.script.recover(str(self.source))
        self.assertEqual(restored_bytes, self.source.read_bytes())
        self.assertEqual([], self.engine.loads)
        self.assert_no_write()

    def test_same_package_object_collision_is_rejected_before_fatal_rename(self):
        self.engine.collision = object()
        with self.assertRaisesRegex(RuntimeError, "Another object"):
            self.script.recover(str(self.source))
        self.assert_no_write()

    def test_ambiguous_and_redirector_only_packages_are_rejected(self):
        for records in ([AssetData("Example", self.engine), AssetData("Other", self.engine)], [AssetData("Example", self.engine, redirector=True)]):
            with self.subTest(records=records):
                self.engine.records = records
                with self.assertRaises(RuntimeError):
                    self.script.recover(str(self.source))
                self.assert_no_write()

    def test_file_changed_during_load_is_rejected_even_with_same_size_and_timestamp(self):
        original_stat = self.source.stat()

        def replace_bytes():
            self.source.write_bytes(PACKAGE_BYTES[:-1] + b"X")
            os.utime(self.source, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))

        self.engine.on_load = replace_bytes
        with self.assertRaisesRegex(RuntimeError, "changed during inspection"):
            self.script.recover(str(self.source))
        self.assert_no_write()

    def test_external_change_after_rename_prevents_overwrite_and_reports_unsaved_state(self):
        self.engine.on_rename = lambda: self.source.write_bytes(PACKAGE_BYTES + b"external restore")
        result = self.script.run(str(self.source))
        self.assertIn("internal rename remains unsaved in memory", result)
        self.assertEqual([], self.engine.saves)
        self.assertEqual(PACKAGE_BYTES + b"external restore", self.source.read_bytes())

    def test_rename_failure_does_not_save(self):
        self.engine.fail_rename = True
        result = self.script.run(str(self.source))
        self.assertIn("could not rename", result)
        self.assertEqual([], self.engine.saves)
        self.assertEqual(PACKAGE_BYTES, self.source.read_bytes())

    def test_save_failure_reports_unsaved_rename_and_preserves_disk(self):
        self.engine.fail_save = True
        result = self.script.run(str(self.source))
        self.assertIn("could not save the selected file", result)
        self.assertIn("unsaved in memory", result)
        self.assertEqual(PACKAGE_BYTES, self.source.read_bytes())
        self.assertEqual([], self.engine.selections)


if __name__ == "__main__":
    unittest.main()
