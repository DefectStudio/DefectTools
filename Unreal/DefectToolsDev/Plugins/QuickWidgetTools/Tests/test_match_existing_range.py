"""Shot Manager range matching with in-memory doubles only."""

import importlib
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch


PYTHON_DIR = Path(__file__).resolve().parents[1] / "Content" / "Python"
PACKAGE = "/Game/_pvplaunch/Sequences/EVO/EVO_000_05100/EVO_000_05100_Data"


def master(start, stop):
    sequence = Mock()
    sequence.get_playback_start.return_value = start
    sequence.get_playback_end.return_value = stop
    sequence.get_display_rate.return_value = SimpleNamespace(numerator=24, denominator=1)
    sequence.get_tick_resolution.return_value = SimpleNamespace(numerator=24000, denominator=1)
    sequence.get_playback_start_seconds.return_value = start / 24
    sequence.get_playback_end_seconds.return_value = stop / 24
    return sequence


class MatchExistingRangeTests(unittest.TestCase):
    def setUp(self):
        self.ue = MagicMock()
        self.dirty = self.ue.EditorLoadingAndSavingUtils.get_dirty_content_packages
        self.dirty.return_value = []
        self.save = self.ue.EditorAssetLibrary.save_loaded_asset
        self.enterContext(patch.object(sys, "path", [str(PYTHON_DIR), *sys.path]))
        self.enterContext(patch.dict(sys.modules, {"unreal": self.ue}))
        for name in ("match_existing_range", "shot_manager_widget"):
            sys.modules.pop(name, None)
        self.match = importlib.import_module("match_existing_range")
        self.save.assert_not_called()

    def test_target_includes_last_frame_even_for_single_frame(self):
        self.assertEqual(self.match._target(master(1001, 1073)), (1001, 1072))
        self.assertEqual(self.match._target(master(1001, 1002)), (1001, 1001))

    def test_target_rejects_invalid_empty_sentinel_and_subframe_bounds(self):
        for start, stop in ((1002, 1001), (1001, 1001), (-1, 0)):
            with self.subTest(start=start, stop=stop), self.assertRaises(ValueError):
                self.match._target(master(start, stop))
        for edge in ("start", "end"):
            sequence = master(1001, 1073)
            getattr(sequence, f"get_playback_{edge}_seconds").return_value += 1 / 24000
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                self.match._target(sequence)

    def test_selection_follows_live_dropdown(self):
        picker, widget = Mock(), Mock()
        picker.get_selected_index.return_value = 0
        widget.get_editor_property.side_effect = {
            "ShowName": "pvplaunch", "Sequence_ComboBox": picker,
        }.__getitem__
        for sequence in ("EVO", "POD"):
            picker.get_selected_option.return_value = sequence
            self.assertEqual(self.match._selection(widget), ("pvplaunch", sequence))

    def test_dirty_normalizes_package_case(self):
        self.dirty.return_value = [SimpleNamespace(get_name=lambda: PACKAGE)]
        self.assertEqual(self.match._dirty(), {PACKAGE.casefold()})

    def test_all_is_a_selector_and_never_a_sequence_folder(self):
        widget, combo = Mock(), Mock()
        widget.get_editor_property.side_effect = {
            "ShowName": "MatchLab", "Sequence_ComboBox": combo,
        }.__getitem__
        combo.get_selected_index.return_value = 0
        combo.get_selected_option.return_value = "ALL"
        with self.assertRaisesRegex(ValueError, "Select one sequence"):
            self.match._selection(widget)

    def test_play_in_editor_exits_before_matching(self):
        editor = self.ue.get_editor_subsystem.return_value
        editor.is_in_play_in_editor.return_value = True
        with patch.object(self.match.ui, "open_manager", return_value=Mock()), \
                patch.object(self.match, "_selection", return_value=("MatchLab", "LAB")), \
                patch.object(self.match, "_match") as match:
            self.match.run("MatchLab", "LAB")
        match.assert_not_called()
        self.save.assert_not_called()
        self.assertIn("Stop Play or Simulate", self.ue.EditorDialog.show_message.call_args.args[1])

    def test_no_selection_or_stale_blueprint_input_does_not_scan(self):
        widget = Mock()
        combo = Mock()
        widget.get_editor_property.side_effect = {
            "ShowName": "pvplaunch", "Sequence_ComboBox": combo,
        }.__getitem__
        combo.get_selected_option.return_value = "POD"
        with patch.object(self.match.ui, "open_manager", return_value=widget):
            combo.get_selected_index.return_value = -1
            self.match.run("pvplaunch", "POD")
            combo.get_selected_index.return_value = 0
            self.match.run("pvplaunch", "EVO")
        self.ue.AssetRegistryHelpers.get_asset_registry.assert_not_called()
        self.save.assert_not_called()

    def test_never_uses_a_nested_master_or_picks_between_duplicate_data(self):
        root, name, _ = PACKAGE.rsplit("/", 2)
        registry = self.ue.AssetRegistryHelpers.get_asset_registry.return_value
        registry.is_loading_assets.return_value = False

        def entry(path, kind):
            return SimpleNamespace(package_name=path, asset_name=path.rsplit("/", 1)[1],
                                   asset_class_path=SimpleNamespace(asset_name=kind), get_asset=Mock())

        original = entry(PACKAGE, "BP_ShotDataAsset_C")
        extra = entry(root + "/backup/" + name + "_Data", "BP_ShotDataAsset_C")
        child = entry(root + "/" + name + "/SubSequences/" + name, "LevelSequence")
        registry.get_assets_by_path.return_value = [child, original, extra]
        masters, assets, unexpected = self.match._inventory(root, "EVO")
        self.assertFalse(unexpected)
        self.assertFalse(masters)
        self.assertEqual(assets[name], [original, extra])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.match._load(assets[name], PACKAGE + "." + name + "_Data", self.match.DATA_CLASS)
        for candidate in (child, original, extra):
            candidate.get_asset.assert_not_called()

    def test_source_control_missing_or_locked_state_blocks_only_that_file(self):
        provider = self.ue.SourceControl
        provider.is_enabled.return_value = provider.is_available.return_value = True
        files = ["free.uasset", "locked.uasset", "missing.uasset"]
        provider.query_file_states.return_value = [
            SimpleNamespace(filename=f, is_valid=True, is_unknown=False, is_deleted=False,
                            is_conflicted=False, is_checked_out_other=f == files[1])
            for f in reversed(files[:2])]
        self.assertEqual(set(self.match._blocked(files)), set(files[1:]))
        provider.query_file_states.assert_called_once_with(
            files, silent=True, use_source_control_state_cache=False)

    def test_already_matching_data_does_not_dirty_or_save(self):
        data, _ = self.shot_data()
        self.match._save(data, (1001, 1073), (1001, 1073), (False, 42))
        data.modify.assert_not_called()
        self.save.assert_not_called()

    def shot_data(self):
        props = dict(StartFrame=1001, EndFrame=1073, IsActive=False, ShotOrderNumber=42)
        data = Mock()
        data.get_name.return_value = "EVO_000_05100_Data"
        data.get_path_name.return_value = PACKAGE + ".EVO_000_05100_Data"
        package = data.get_outermost.return_value
        package.get_name.return_value = PACKAGE

        def modify():
            self.dirty.return_value.append(package)
            return True

        data.modify.side_effect = modify
        data.get_editor_property.side_effect = props.__getitem__
        data.set_editor_property.side_effect = props.__setitem__
        return data, props

    def test_save_writes_only_changed_end_on_inactive_shot(self):
        data, props = self.shot_data()

        def save(asset, only_if_is_dirty):
            self.assertEqual(props["EndFrame"], 1072)
            self.dirty.return_value.clear()
            return True

        self.save.side_effect = save
        self.match._save(data, (1001, 1073), (1001, 1072), (False, 42))
        data.modify.assert_called_once()
        data.set_editor_property.assert_called_once_with("EndFrame", 1072)
        self.save.assert_called_once_with(data, only_if_is_dirty=True)
        self.assertEqual(props["EndFrame"], 1072)

    def test_failed_save_restores_both_fields_without_retry(self):
        data, props = self.shot_data()
        original = props.copy()
        self.save.return_value = False
        with self.assertRaises(RuntimeError):
            self.match._save(data, (1001, 1073), (1010, 1060), (False, 42))
        self.save.assert_called_once_with(data, only_if_is_dirty=True)
        self.assertEqual(props, original)
