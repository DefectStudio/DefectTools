"""Run the Shot Manager range button helpers without an editor or real assets."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


PLUGIN = (Path(__file__).resolve().parents[1] / "Unreal" / "DefectToolsDev" /
          "Plugins" / "QuickWidgetTools" / "Content" / "Python")
SHOT = "EVO_000_0010"
OTHER = "EVO_001_0010"
MASTER = f"/Game/_pvplaunch/Sequences/EVO/{SHOT}"
DATA = f"{MASTER}/{SHOT}_Data.{SHOT}_Data"


class Sequence:
    def __init__(self, path):
        self.path = path
        self.start, self.end, self.locked = 1001, 1201, True
        self.tracks = {}

    def get_path_name(self):
        return self.path

    def find_tracks_by_type(self, track_type):
        return self.tracks.get(track_type, [])

    def is_playback_range_locked(self):
        return self.locked

    def set_playback_range_locked(self, value):
        self.locked = value

    def get_playback_start(self):
        return self.start

    def get_playback_end(self):
        return self.end

    def get_display_rate(self):
        return SimpleNamespace(numerator=25, denominator=1)

    def set_playback_start(self, start):
        assert not self.locked and start < self.end
        self.start = start

    def set_playback_end(self, end):
        assert not self.locked and end > self.start
        self.end = end


def subsection(asset):
    section = Mock()
    section.get_sequence.return_value = asset
    section.get_start_frame.return_value = 1001
    section.get_end_frame.return_value = 1201
    section.get_editor_property.return_value = SimpleNamespace(
        time_scale=1.0, can_loop=False, start_frame_offset=0,
        end_frame_offset=0, first_loop_start_frame_offset=0,
    )

    def update(start, end):
        section.get_start_frame.return_value = start
        section.get_end_frame.return_value = end

    section.set_range.side_effect = update
    return section


class WidgetRow:
    """Match the editable row's asymmetric start and end text events."""
    def __init__(self, name):
        self.name = name
        self.start, self.end = 1001, 1200
        self.stored_start, self.stored_end = self.start, self.end
        self.writes = []

    def call_method(self, method, args=()):
        if method == "GetShotName":
            return self.name
        if method == "GetStoredStartFrame":
            return self.stored_start
        if method == "GetStoredEndFrame":
            return self.stored_end
        self.writes.append(method)
        if method == "SetEndFrame":
            self.end, = args
        elif method == "SetStartFrame":
            if self.start != args[0]:
                self.start, = args
                self.stored_start, self.stored_end = self.start, self.end
        elif method == "SetStoredStartFrame":
            self.stored_start, = args
        elif method == "SetStoredEndFrame":
            self.stored_end, = args
        else:
            raise AssertionError(method)


class FrameRangeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "EVO" / "evo_sequence_shots_manifest_updated.json"
        self.path.parent.mkdir()
        self.manifest = {
            "show_name": "pvplaunch", "sequence_name": "EVO",
            "shots": [
                {"shot_name": OTHER, "start_frame": 1050, "end_frame": 1060},
                {"shot_name": SHOT, "start_frame": 1010, "end_frame": 1010},
            ],
        }
        self.asset = Mock()
        self.asset.get_path_name.return_value = DATA
        self.props = {"StartFrame": 1001, "EndFrame": 1200}
        self.asset.get_editor_property.side_effect = self.props.__getitem__
        self.asset.set_editor_property.side_effect = self.props.__setitem__
        self.master = Sequence(f"{MASTER}.{SHOT}")
        self.assets = {DATA: self.asset, MASTER: self.master}
        self.ue = Mock(LevelSequence=Sequence, MovieSceneSubSection=Mock)
        self.ue.load_asset.side_effect = self.assets.get
        lib = self.ue.EditorAssetLibrary
        lib.does_asset_exist.side_effect = self.assets.__contains__
        lib.does_directory_exist.return_value = False
        lib.load_asset.side_effect = self.assets.get
        self.save = lib.save_loaded_asset
        self.save.return_value = True
        self.enterContext(patch.object(sys, "path", [str(PLUGIN), *sys.path]))
        self.enterContext(patch.dict(sys.modules, {
            "unreal": self.ue, "get_showname": Mock(run=lambda: "pvplaunch"),
        }))
        for module in ("get_json_new_frame_range", "set_frame_range",
                       "shot_manifest_validation", "shot_manager_widget"):
            sys.modules.pop(module, None)
        self.lookup = importlib.import_module("get_json_new_frame_range")
        self.setter = importlib.import_module("set_frame_range")

    def preview(self, shot=SHOT):
        self.path.write_text(json.dumps(self.manifest), encoding="utf-8-sig")
        result = self.lookup.run(shot, self.root)
        return result["success"], result["new_start_frame"], result["new_end_frame"]

    def test_preview_uses_full_id_and_inclusive_end(self):
        self.assertEqual(self.preview(SHOT.lower()), (True, 1010, 1010))
        self.assertEqual(self.preview(OTHER), (True, 1050, 1060))
        self.ue.load_asset.assert_not_called()
        self.assertEqual(self.preview("EVO_002_0010"), (False, -1, -1))
        self.save.assert_not_called()

    def widget_preview(self, rows, private_array=False):
        widget_module = importlib.import_module("shot_manager_widget")
        self.assets[widget_module.WIDGET_ASSET_PATH] = Mock()
        panel = Mock()
        panel.get_all_children.return_value = rows
        widget = Mock()
        properties = {"ShotDataUtilityScrollBox": panel}
        if not private_array:
            properties["WBP_EditableShotListRow"] = rows
        widget.get_editor_property.side_effect = properties.__getitem__
        subsystem = self.ue.get_editor_subsystem.return_value
        subsystem.find_utility_widget_from_blueprint.return_value = widget
        self.path.write_text(json.dumps(self.manifest), encoding="utf-8")
        with patch.object(self.lookup, "_get_sequences_root_path", return_value=self.root), \
                patch.object(widget_module, "prepare_single_shot", create=True):
            return self.lookup.run(SHOT)

    def test_widget_stages_end_only_change_in_exact_row_for_apply(self):
        self.manifest["shots"][1].update(start_frame=1001, end_frame=1101)
        row, sibling = WidgetRow(SHOT), WidgetRow(OTHER)
        result = self.widget_preview([sibling, row])
        self.assertTrue(result["success"], result)
        self.assertEqual((row.start, row.end), (1001, 1101))
        self.assertEqual((row.stored_start, row.stored_end), (1001, 1101))
        self.assertEqual(row.writes[0], "SetEndFrame")
        self.assertEqual(sibling.writes, [])
        self.save.assert_not_called()

    def test_widget_scroll_box_fallback_and_duplicate_guard(self):
        row = WidgetRow(SHOT)
        self.assertTrue(self.widget_preview([row, WidgetRow(OTHER)], private_array=True)["success"])
        self.assertEqual((row.stored_start, row.stored_end), (1010, 1010))
        row.writes.clear()
        duplicate = WidgetRow(SHOT.lower())
        self.assertFalse(self.widget_preview([row, duplicate])["success"])
        self.assertEqual(row.writes + duplicate.writes, [])
        self.save.assert_not_called()

    def test_missing_widget_rejects_staging_but_override_remains_read_only(self):
        self.assertTrue(self.preview()[0])
        with patch.object(self.lookup, "_get_sequences_root_path", return_value=self.root):
            self.assertFalse(self.lookup.run(SHOT)["success"])
        self.save.assert_not_called()

    def test_filtered_widget_preserves_existing_staged_range(self):
        row = WidgetRow(SHOT)
        row.stored_start, row.stored_end = 1005, 1187
        result = self.widget_preview([row])
        self.assertFalse(result["success"])
        self.assertEqual((result["new_start_frame"], result["new_end_frame"]), (1005, 1187))
        self.assertEqual(row.writes, [])
        sibling = WidgetRow(OTHER)
        sibling.get_visibility = lambda: self.ue.SlateVisibility.COLLAPSED
        self.assertFalse(self.widget_preview([row, sibling])["success"])
        self.assertEqual(row.writes + sibling.writes, [])
        self.save.assert_not_called()

    def test_bad_row_invalidates_preview_and_keeps_exact_current_range(self):
        original = self.manifest["shots"][0].copy()
        for bad in ({"shot_name": SHOT}, {"show_name": "other"}, {"sequence_name": "PVP"},
                    {"start_frame": True}, {"start_frame": 1040.5}, {"end_frame": 1040},
                    {"start_frame": -1, "end_frame": -1}):
            with self.subTest(bad=bad):
                self.manifest["shots"][0] = {**original, **bad}
                self.assertEqual(self.preview(), (False, 1001, 1200))
        self.save.assert_not_called()

    def test_stale_or_wrong_show_refused(self):
        source = self.path.with_name("evo_sequence_shots_manifest.json")
        source.write_text(json.dumps({**self.manifest, "generated_utc": "newer"}))
        self.assertEqual(self.preview(), (False, 1001, 1200))
        self.manifest["show_name"] = "other"
        self.assertEqual(self.preview(), (False, 1001, 1200))
        self.save.assert_not_called()

    def test_refuse_sentinel_bad_identity_and_redirectors(self):
        for shot, start, end in ((SHOT, -1, -1), (SHOT, 1050, 1040), (SHOT, False, 1040),
                                 ("EVO_00!0_0010", 1001, 1055), ("PVP_000_0010", 1001, 1055)):
            self.assertFalse(self.setter.run("pvplaunch", "EVO", shot, start, end))
        self.ue.load_asset.assert_not_called()
        self.asset.get_path_name.return_value = DATA.replace(SHOT, OTHER)
        self.assertFalse(self.setter.run("pvplaunch", "EVO", SHOT, 1001, 1055))
        self.asset.get_path_name.return_value = DATA
        self.master.path = self.master.path.replace(SHOT, OTHER)
        self.assertFalse(self.setter.run("pvplaunch", "EVO", SHOT, 1001, 1055))
        self.save.assert_not_called()

    def test_one_frame_uses_exclusive_ue_end_and_ignores_external_assets(self):
        local = Sequence(f"{MASTER}/SubSequences/CAM/{SHOT}_CAM_v001")
        external = Sequence(MASTER.replace(SHOT, OTHER))
        sections = [subsection(local), subsection(external)]
        track = Mock()
        track.get_sections.return_value = sections
        self.master.tracks[self.ue.MovieSceneSubTrack] = [track]
        self.assertTrue(self.setter.run("pvplaunch", "EVO", SHOT, 1010, 1010))
        self.assertEqual(self.props, {"StartFrame": 1010, "EndFrame": 1010})
        for sequence in (local, self.master):
            self.assertEqual((sequence.start, sequence.end, sequence.locked), (1010, 1011, True))
        self.assertEqual((external.start, external.end), (1001, 1201))
        sections[0].set_range.assert_called_once_with(1010, 1011)
        sections[0].set_editor_property.assert_not_called()
        sections[1].set_range.assert_not_called()
        self.assertEqual([call.args[0] for call in self.save.call_args_list],
                         [local, self.master, self.asset])

    def test_noop_apply_does_not_even_enumerate_children(self):
        self.master.find_tracks_by_type = Mock()
        self.assertTrue(self.setter.run("pvplaunch", "EVO", SHOT, 1001, 1200))
        self.master.find_tracks_by_type.assert_not_called()
        self.ue.EditorAssetLibrary.does_directory_exist.assert_not_called()
        self.save.assert_not_called()

    def test_trim_preserves_authored_children_and_nested_playback(self):
        children = [Sequence(f"{MASTER}/SubSequences/child_{i}") for i in range(5)]
        sections = [subsection(asset) for asset in children]
        sections[0].get_editor_property.return_value.time_scale = 0.5
        sections[1].get_editor_property.return_value.start_frame_offset = 50
        sections[2].get_editor_property.return_value.can_loop = True
        sections[3].get_start_frame.return_value = 1020
        # child_4 is also referenced by a protected, retimed section's child.
        nested = Mock()
        nested.get_sections.return_value = [subsection(children[4])]
        children[0].tracks[self.ue.MovieSceneSubTrack] = [nested]
        track = Mock()
        track.get_sections.return_value = sections
        self.master.tracks[self.ue.MovieSceneSubTrack] = [track]
        self.assertTrue(self.setter.run("pvplaunch", "EVO", SHOT, 1033, 1111))
        self.assertEqual((self.master.start, self.master.end), (1033, 1112))
        for child, section in zip(children, sections):
            self.assertEqual((child.start, child.end), (1001, 1201))
            section.set_range.assert_not_called()
            section.set_editor_property.assert_not_called()
        self.assertEqual([call.args[0] for call in self.save.call_args_list],
                         [self.master, self.asset])

    def test_disjoint_playback_move_and_idempotence(self):
        self.assertTrue(self.setter.run("pvplaunch", "EVO", SHOT, 1301, 1360))
        self.assertEqual((self.master.start, self.master.end), (1301, 1361))
        self.save.reset_mock()
        self.assertTrue(self.setter.run("pvplaunch", "EVO", SHOT, 1301, 1360))
        self.save.assert_not_called()

    def test_playback_readback_failure_preserves_lock_and_data(self):
        self.master.set_playback_end = Mock()
        self.assertFalse(self.setter.run("pvplaunch", "EVO", SHOT, 1001, 1050))
        self.assertTrue(self.master.locked)
        self.assertEqual(self.props, {"StartFrame": 1001, "EndFrame": 1200})
        self.save.assert_not_called()

    def test_missing_data_never_uses_other_asset_in_folder(self):
        self.assets.pop(DATA)
        self.assets[f"{MASTER}/{OTHER}_Data.{OTHER}_Data"] = self.asset
        self.assertFalse(self.setter.run("pvplaunch", "EVO", SHOT, 1001, 1050))
        self.ue.EditorAssetLibrary.list_assets.assert_not_called()
        self.save.assert_not_called()

    def test_preserve_interior_camera_cut(self):
        cut = Mock()
        cut.get_start_frame.return_value = 1001
        cut.get_end_frame.return_value = 1050
        self.assertFalse(self.setter._set_section_range(cut, "CameraCut", 1010, 1101, (1001, 1201)))
        cut.set_range.assert_not_called()


if __name__ == "__main__":
    unittest.main()
