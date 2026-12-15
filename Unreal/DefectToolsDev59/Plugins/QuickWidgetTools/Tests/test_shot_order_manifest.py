"""Exercise the two widget entry points without loading or saving real assets."""

import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import Mock, patch


PYTHON_DIR = Path(__file__).resolve().parents[1] / "Content" / "Python"
SEQUENCES = "/Game/_pvplaunch/Sequences"
EVO = f"{SEQUENCES}/EVO"


class ShotData:
    def __init__(self, name, order, active):
        self.path = f"{EVO}/{name}/{name}_Data.{name}_Data"
        self.properties = dict(
            ShotOrderNumber=order, IsActive=active, StartFrame=1001, EndFrame=1140,
            AssociatedLevelPathString="/Game/TestLevel",
        )

    def get_path_name(self):
        return self.path

    def get_editor_property(self, key):
        return self.properties[key]

    def set_editor_property(self, key, value):
        raise AssertionError(f"Import must not write {self.path}.{key}")


class EditableRow:
    def __init__(self, name, active):
        self.name = name
        self.order = ""
        self.active = active
        self.ignore_order = False
        self.single_shot_button = Mock()

    def call_method(self, method, args=()):
        if method == "GetShotName":
            return self.name
        if method == "GetIsActive":
            return self.active
        if method == "SetIsActive":
            self.active = args[0]
        elif method == "SetShotOrderNumber":
            if not self.ignore_order:
                self.order = args[0]
        else:
            raise AssertionError(f"Unexpected edit: {method}")

    def get_editor_property(self, name):
        if name == "UpdateSingleShotButton":
            return self.single_shot_button
        if name != "ShotOrderNumber_Text":
            raise LookupError(name)
        return self

    def get_text(self):
        return self.order


class ShotManifestTests(unittest.TestCase):
    def setUp(self):
        project = Path(self.enterContext(TemporaryDirectory()))
        self.root = project / "sequences"
        self.source = self.root / "EVO/evo_sequence_shots_manifest.json"
        self.updated = self.source.with_name("evo_sequence_shots_manifest_updated.json")
        self.settings = settings = project / "Saved/Config/WindowsEditor/QuickWidgetToolsSettings.ini"
        settings.parent.mkdir(parents=True)
        settings.write_text(
            f"[/Script/QuickWidgetTools.RenderToolSettings]\nOutputPath={self.root}\n",
            encoding="utf-8",
        )

        self.a = ShotData("EVO_000_0010", 9999, False)
        self.b = ShotData("EVO_001_0010", 1, True)
        self.assets = {a.path: a for a in (self.a, self.b)}
        self.original = [asset.properties.copy() for asset in (self.a, self.b)]
        self.names = ["EVO_001_0010", "EVO_000_0010"]

        unreal = ModuleType("unreal")
        unreal.log = Mock()
        unreal.log_error = Mock()
        unreal.log_warning = Mock()
        unreal.Paths = Mock()
        unreal.Paths.project_dir.return_value = str(project)
        unreal.AssetRegistryHelpers = Mock()
        unreal.AssetRegistryHelpers.get_asset_registry().get_sub_paths.return_value = ["/Game/_pvplaunch"]
        unreal.load_asset = self.assets.get
        lib = unreal.EditorAssetLibrary = Mock()
        lib.does_directory_exist.side_effect = lambda path: path in (SEQUENCES, EVO)
        lib.does_asset_exist.side_effect = lambda path: (
            path in ("/Game/_pvplaunch/_showholder", f"{EVO}/_sequenceholder")
            or path in self.assets
        )
        lib.list_assets.side_effect = lambda path, **kwargs: (
            [EVO] if path == SEQUENCES else [f"{EVO}/{name}.{name}" for name in self.names]
        )
        lib.find_asset_data.return_value.asset_class_path = "LevelSequence"
        self.save = lib.save_loaded_asset
        self.save.return_value = True
        self.unreal = unreal

        self.enterContext(patch.object(sys, "path", [str(PYTHON_DIR), *sys.path]))
        self.enterContext(patch.dict(sys.modules, {"unreal": unreal}))
        for name in (
            "export_sequences_manifest", "export_sequences_manifest_impl",
            "import_sequences_manifest", "get_showname", "get_sequences", "get_outputFolder",
            "shot_manifest_validation", "shot_manager_widget", "gather_all_shots_and_frame_ranges",
            "set_shot_activeState", "change_shot_order_number", "shot_order_numbers_clean",
        ):
            sys.modules.pop(name, None)
        self.exporter = importlib.import_module("export_sequences_manifest")
        self.importer = importlib.import_module("import_sequences_manifest")
        self.first = EditableRow("EVO_000_0010", False)
        self.second = EditableRow("EVO_001_0010", True)
        self.manager = Mock()
        self.full_edit = False
        self.rows = [self.second, self.first]
        self.manager.get_editor_property.side_effect = self.widget_property
        self.assets[self.importer.shot_manager_widget.WIDGET_ASSET_PATH] = object()
        unreal.EditorUtilitySubsystem = object()
        unreal.get_editor_subsystem = Mock()
        self.find_widget = unreal.get_editor_subsystem().find_utility_widget_from_blueprint
        self.find_widget.return_value = self.manager

    def widget_property(self, name):
        if name == "WBP_EditableShotListRow":
            return self.rows
        if name == "FullEditMode?":
            return self.full_edit
        raise AttributeError(name)

    def export(self):
        self.assertEqual(self.exporter.run(), self.root.as_posix())
        return json.loads(self.source.read_text(encoding="utf-8"))

    def review(self):
        manifest = self.export()
        first, second = manifest["shots"]
        first.update(order=1, is_active=True, is_active_value=1, end_frame=1050)
        second.update(order=2, is_active=False, is_active_value=0)
        return manifest

    def stage(self, manifest):
        self.updated.write_text(json.dumps(manifest), encoding="utf-8")
        with patch.object(self.unreal, "load_asset", wraps=self.assets.get) as load:
            result = self.importer.run("EVO")
            for call in load.call_args_list:
                self.assertEqual(call.args[0], self.importer.shot_manager_widget.WIDGET_ASSET_PATH)
        self.save.assert_not_called()
        self.assertEqual([self.a.properties, self.b.properties], self.original)
        return result

    def assert_original(self):
        self.assertEqual((self.first.order, self.first.active), ("", False))
        self.assertEqual((self.second.order, self.second.active), ("", True))

    def test_full_ids_roundtrip_and_reimport(self):
        manifest = self.review()
        self.assertEqual(manifest["active_shot_count"], 1)
        self.assertEqual(manifest["inactive_shot_count"], 1)
        manifest["shots"].reverse()
        summary = self.stage(manifest)
        self.assertTrue(summary["success"], summary)
        self.assertEqual(summary["updated_count"], 2)
        self.assertEqual((self.first.order, self.first.active), ("1", True))
        self.assertEqual((self.second.order, self.second.active), ("2", False))
        self.assertEqual(self.stage(manifest)["unchanged_count"], 2)

    def test_apply_saves_only_the_reviewed_row_and_bulk_is_idempotent(self):
        self.assertTrue(self.stage(self.review())["success"])
        source, reviewed = self.source.read_bytes(), self.updated.read_bytes()
        apply = importlib.import_module("set_shot_activeState")
        final_pin = importlib.import_module("change_shot_order_number")
        for asset in (self.a, self.b):
            asset.set_editor_property = asset.properties.__setitem__

        # The single-row path has a final verification pin after the shared apply.
        self.assertTrue(apply.run("pvplaunch", "EVO", self.second.name, False))
        result = final_pin.run(self.second.name, 2)
        self.assertTrue(result["success"], result)
        self.save.assert_called_once_with(self.b)
        self.assertEqual(self.a.properties, self.original[0])
        self.assertEqual(self.b.properties, dict(self.original[1], IsActive=False, ShotOrderNumber=2))

        # Finalize Apply calls the shared handler only, once per row.
        for _ in range(2):
            for row in self.rows:
                self.assertTrue(apply.run("pvplaunch", "EVO", row.name, row.active))
        self.assertEqual(self.save.call_count, 2)
        self.assertEqual(self.a.properties, dict(self.original[0], IsActive=True, ShotOrderNumber=1))
        self.assertEqual((self.source.read_bytes(), self.updated.read_bytes()), (source, reviewed))

    def test_blank_order_and_save_failure_preserve_current_values(self):
        apply = importlib.import_module("set_shot_activeState")
        self.a.set_editor_property = self.a.properties.__setitem__
        self.assertTrue(apply.run("pvplaunch", "EVO", self.first.name, False))
        self.save.assert_not_called()
        self.first.active = True
        self.first.order = "12"
        self.save.return_value = False
        self.assertFalse(apply.run("pvplaunch", "EVO", self.first.name, True))
        self.assertEqual(self.a.properties, self.original[0])

    def test_closed_filtered_mixed_and_duplicate_rows_are_rejected(self):
        manifest = self.review()
        for rows in ([self.first], [self.first, self.first],
                     [self.first, self.second, EditableRow("POD_000_0010", True)]):
            self.rows = rows
            self.assertFalse(self.stage(manifest)["success"])
            self.assert_original()
        self.find_widget.return_value = None
        self.assertFalse(self.stage(manifest)["success"])
        self.assert_original()

    def test_hidden_row_blocks_all_staging(self):
        self.unreal.SlateVisibility = Mock()
        self.second.get_visibility = lambda: self.unreal.SlateVisibility.HIDDEN
        self.assertFalse(self.stage(self.review())["success"])
        self.assert_original()

    def test_full_edit_stages_rows_without_firing_the_single_shot_action(self):
        self.full_edit = True
        manifest = self.review()
        self.assertTrue(self.stage(manifest)["success"])
        self.assertTrue(self.stage(manifest)["success"])
        for row in self.rows:
            row.single_shot_button.on_clicked.add_callable_unique.assert_called_once()
        self.manager.call_method.assert_not_called()

    def test_export_and_preview_do_not_rewrite_settings(self):
        self.settings.write_text(
            "[/Script/QuickWidgetTools.RenderToolSettings]\n"
            f"ShowFileServerPath={self.root.parent}\nOutputPath=old\n",
            encoding="utf-8",
        )
        before = self.settings.read_bytes()
        self.assertTrue(self.stage(self.review())["success"])
        self.assertEqual(self.settings.read_bytes(), before)

    def test_invalid_late_row_blocks_entire_sequence(self):
        for invalid in (
            dict(shot_name="evo_000_0010"),
            dict(shot_name="EVO_00-1_0010"),
            dict(shot_name="TOR_001_0010"),
            dict(show_name="another_show"),
            dict(sequence_name="POD"),
            dict(is_active="typo"),
            dict(is_active_value=1),
            dict(order=-1),
            dict(order=True),
        ):
            with self.subTest(invalid=invalid):
                manifest = self.review()
                manifest["shots"][-1].update(invalid)
                self.assertFalse(self.stage(manifest)["success"])
                self.assert_original()
                self.save.assert_not_called()

    def test_stale_or_truncated_review_is_rejected(self):
        for invalid in (dict(generated_utc="older"), dict(shot_count=1), dict(active_shot_count=2)):
            manifest = self.review()
            manifest.update(invalid)
            self.assertFalse(self.stage(manifest)["success"])
        manifest = self.review()
        manifest["shots"].pop()
        manifest.update(shot_count=1, inactive_shot_count=0)
        self.assertFalse(self.stage(manifest)["success"])
        self.assert_original()
        self.save.assert_not_called()

    def test_redirected_asset_rejected_during_export(self):
        self.assets[self.b.path] = self.a
        self.assertEqual(self.exporter.run(), "")
        self.assert_original()
        self.save.assert_not_called()

    def test_failed_widget_readback_restores_unsaved_edits(self):
        self.first.order = "0045"
        self.second.ignore_order = True
        result = self.stage(self.review())
        self.assertFalse(result["success"])
        self.assertEqual(result["rollback_failures"], [])
        self.assertEqual((self.first.order, self.first.active), ("0045", False))
        self.assertEqual((self.second.order, self.second.active), ("", True))

    def test_unpaired_level_sequence_never_borrows_another_shots_data(self):
        self.names.append("EVO_002_0010")
        self.assertEqual(self.export()["shot_count"], 2)
        self.assertIn("EVO_002_0010", str(self.unreal.log_warning.call_args_list))

    def test_unreadable_asset_does_not_replace_previous_export_with_defaults(self):
        previous = self.export()
        self.b.properties["IsActive"] = None
        self.assertEqual(self.exporter.run(), "")
        self.assertEqual(json.loads(self.source.read_text(encoding="utf-8")), previous)


if __name__ == "__main__":
    unittest.main()
