"""Exercise Copy Shot with visible and mismatched restored packages."""
import importlib.util
from copy import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).resolve().parents[1] / "Content" / "Python" / "create_duplicate_shot.py"
ROOT = "/Game/_pvplaunch/Sequences/EVO"
OLD, NEW = "EVO_000_0020", "EVO_000_8000"
ACTIVE = ("PREVIS_v004", "LVL_v001", "LGT_v002", "FX_v001", "ENV_v001", "CAM_v001", "ANM_v001")
ARCHIVE = ("LGT_v001", "PREVIS_v001", "PREVIS_v002", "PREVIS_v003")


def package(shot, suffix):
    return f"{ROOT}/{shot}/SubSequences/{suffix.split('_')[0]}/{shot}_{suffix}"


class Section:
    def __init__(self, target, offset):
        self.target, self.offset = target, offset

    def modify(self):
        return True

    def get_sequence(self):
        return self.target

    def set_sequence(self, target):
        self.target = target

    def get_start_frame(self):
        return 1001 + self.offset

    def get_end_frame(self):
        return 1279


class Track:
    def __init__(self, *sections):
        self.sections = list(sections)

    def modify(self):
        return True

    def remove_section(self, section):
        self.sections.remove(section)

    def get_sections(self):
        return self.sections


class Sequence:
    def __init__(self, path, tracks=()):
        self.path, self.tracks = path, list(tracks)

    def get_path_name(self):
        return f"{self.path}.{self.path.rsplit('/', 1)[1]}"

    def get_tracks(self):
        return self.tracks

    def modify(self):
        return True

    def get_playback_start(self):
        return 1001

    def get_playback_end(self):
        return 1279


class CreateDuplicateShotTests(unittest.TestCase):
    def setUp(self):
        self.assets = {f"{ROOT}/_sequenceholder": object(), f"{ROOT}/{OLD}/{OLD}_Data": Mock()}
        self.children = {s: Sequence(package(OLD, s)) for s in ACTIVE + ARCHIVE}
        self.assets.update({seq.path: seq for seq in self.children.values()})
        self.shared = Sequence("/Game/Shared/Weather")
        self.children["ENV_v001"].tracks = [
            Track(Section(self.children["FX_v001"], 4), Section(self.shared, 8))
        ]
        self.source = Sequence(f"{ROOT}/{OLD}", [
            Track(Section(self.children[s], i)) for i, s in enumerate(ACTIVE)
        ])
        self.assets[self.source.path] = self.source
        self.listing = sorted(s.get_path_name() for s in self.children.values())
        self.folders = {ROOT, self.source.path, f"{self.source.path}/SubSequences"}
        self.library = SimpleNamespace(
            does_asset_exist=self.assets.__contains__, load_asset=Mock(side_effect=self.assets.get),
            does_directory_exist=self.folders.__contains__,
            make_directory=lambda folder: self.folders.add(folder) is None,
            list_assets=Mock(return_value=self.listing),
            duplicate_asset=Mock(side_effect=self.duplicate), save_loaded_asset=Mock(return_value=True),
        )
        self.ue = SimpleNamespace(EditorAssetLibrary=self.library, MovieSceneSubTrack=Track,
                                  LevelSequence=Sequence, log=Mock(), log_warning=Mock(), log_error=Mock())
        spec = importlib.util.spec_from_file_location("create_duplicate_shot", SCRIPT)
        self.script = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": self.ue}):
            spec.loader.exec_module(self.script)

    def duplicate(self, src, dst):
        if dst in self.assets:
            return None
        original = self.assets[src]
        # Unreal copies sections while initially retaining references to the old assets.
        if isinstance(original, Sequence):
            result = Sequence(dst, [Track(*(copy(s) for s in t.sections)) for t in original.tracks])
        else:
            result = Mock()
        self.assets[dst] = result
        return result

    def test_copies_all_packages_once_and_preserves_only_active_master_links(self):
        # Two object paths in one .uasset, as returned by EditorAssetLibrary.list_assets.
        self.listing.append(f"{package(OLD, 'CAM_v001')}.{OLD}_CAM_old")
        self.listing.sort()
        self.assertTrue(self.script.run("pvplaunch", "EVO", OLD, NEW), self.ue.log_error.call_args_list)
        expected = {package(NEW, s) for s in ACTIVE + ARCHIVE}
        self.assertEqual({p for p in self.assets if p.startswith(f"{ROOT}/{NEW}/SubSequences/")}, expected)
        self.assertEqual(self.library.duplicate_asset.call_count, len(expected) + 2)
        master = self.assets[f"{ROOT}/{NEW}"]
        self.assertEqual(len(master.tracks), len(ACTIVE))
        for i, suffix in enumerate(ACTIVE):
            section, = master.tracks[i].sections
            self.assertIs(section.target, self.assets[package(NEW, suffix)])
            self.assertEqual((section.get_start_frame(), section.get_end_frame()), (1001 + i, 1279))
            self.assertIs(self.source.tracks[i].sections[0].target, self.children[suffix])
        nested, shared = self.assets[package(NEW, "ENV_v001")].tracks[0].sections
        self.assertIs(nested.target, self.assets[package(NEW, "FX_v001")])
        self.assertIs(shared.target, self.shared)
        data = self.assets[f"{ROOT}/{NEW}/{NEW}_Data"]
        data.set_editor_property.assert_any_call("EndFrame", 1278)

    def test_skips_restored_packages_before_loading_even_with_old_object_names(self):
        # The hidden ANM file lists only the unsuffixed object. CAM lists both.
        hidden = package(OLD, "ANM_v001_restored")
        visible = package(OLD, "CAM_v001_ReStoReD")
        self.assets[visible] = Sequence(visible)
        self.listing.extend([f"{hidden}.{OLD}_ANM_v001", self.assets[visible].get_path_name(),
                             f"{visible}.{OLD}_CAM_v001", hidden])
        self.assertTrue(self.script.run("pvplaunch", "EVO", OLD, NEW), self.ue.log_error.call_args_list)
        for path in (hidden, visible):
            self.assertNotIn(path, [call.args[0] for call in self.library.load_asset.call_args_list])
            self.assertNotIn(path.replace(OLD, NEW), self.assets)
        self.assertIn(package(NEW, "ANM_v001"), self.assets)
        self.assertIn(package(NEW, "CAM_v001"), self.assets)

    def test_custom_names_and_restored_inside_a_name_are_kept(self):
        parent = self.children["ANM_v001"]
        for suffix in ("ANM_artist_test", "ANM_restored_v002", "ANM_unrestored"):
            child = Sequence(package(OLD, suffix))
            self.assets[child.path] = child
            self.listing.append(child.get_path_name())
            parent.tracks.append(Track(Section(child, 5)))
        self.assertTrue(self.script.run("pvplaunch", "EVO", OLD, NEW))
        copied = self.assets[package(NEW, "ANM_v001")]
        self.assertEqual([t.sections[0].target.path for t in copied.tracks],
                         [t.sections[0].target.path.replace(OLD, NEW) for t in parent.tracks])

    def test_omits_only_local_restored_links_from_duplicate_master_and_nested_sections(self):
        restored = Sequence(package(OLD, "CAM_v001_restored"))
        self.assets[restored.path] = restored
        self.listing.append(restored.get_path_name())
        self.source.tracks[0].sections.insert(0, Section(restored, 3))
        parent = self.children["ENV_v001"]
        parent.tracks[0].sections.insert(1, Section(restored, 6))
        self.shared.path += "_restored"
        self.assertTrue(self.script.run("pvplaunch", "EVO", OLD, NEW), self.ue.log_error.call_args_list)
        active, = self.assets[f"{ROOT}/{NEW}"].tracks[0].sections
        self.assertIs(active.target, self.assets[package(NEW, ACTIVE[0])])
        nested, shared = self.assets[package(NEW, "ENV_v001")].tracks[0].sections
        self.assertIs(nested.target, self.assets[package(NEW, "FX_v001")])
        self.assertIs(shared.target, self.shared)
        self.assertIs(self.source.tracks[0].sections[0].target, restored)
        self.assertIs(parent.tracks[0].sections[1].target, restored)

    def test_only_restored_master_link_does_not_activate_archive_versions(self):
        self.source.tracks = [Track(Section(Sequence(package(OLD, "ANM_v001_restored")), 0))]
        self.assertTrue(self.script.run("pvplaunch", "EVO", OLD, NEW), self.ue.log_error.call_args_list)
        self.assertFalse(list(self.script._subsequence_links(self.assets[f"{ROOT}/{NEW}"])))

    def assert_copy_failed(self):
        self.assertFalse(self.script.run("pvplaunch", "EVO", OLD, NEW))
        self.assertNotIn(f"{ROOT}/{NEW}/{NEW}_Data", self.assets)
        self.assertTrue(self.ue.log_error.called)
        self.assertNotIn("Duplicated shot successfully", str(self.ue.log.call_args_list))

    def test_distinct_packages_with_same_destination_are_rejected_before_writing(self):
        path = f"{self.source.path}/SubSequences/FX/FX_v001"
        self.assets[path] = Sequence(path)
        self.listing.append(self.assets[path].get_path_name())
        self.assert_copy_failed()
        self.library.duplicate_asset.assert_not_called()

    def test_failed_duplicate_does_not_publish_shot_data(self):
        self.library.duplicate_asset.side_effect = (
            lambda src, dst: None if src == package(OLD, "ENV_v001") else self.duplicate(src, dst)
        )
        self.assert_copy_failed()

    def test_omitted_local_reference_is_rejected_before_writing(self):
        self.listing.remove(self.children["ENV_v001"].get_path_name())
        self.assert_copy_failed()
        self.library.duplicate_asset.assert_not_called()

    def test_missing_nested_asset_is_rejected_even_when_not_in_master(self):
        self.children["FX_v001"].tracks = [Track(Section(self.children["LGT_v001"], 1))]
        self.listing.remove(self.children["LGT_v001"].get_path_name())
        self.assert_copy_failed()
        self.library.duplicate_asset.assert_not_called()

    def test_existing_master_is_never_overwritten(self):
        self.assets[f"{ROOT}/{NEW}"] = Sequence(f"{ROOT}/{NEW}")
        self.assert_copy_failed()
        self.library.duplicate_asset.assert_not_called()

    def test_failed_master_save_does_not_publish_shot_data(self):
        self.library.save_loaded_asset.side_effect = lambda seq: seq.path != f"{ROOT}/{NEW}"
        self.assert_copy_failed()
        self.assertIn("Failed to save duplicated master", str(self.ue.log_error.call_args_list))

    def test_silent_master_relink_failure_is_detected(self):
        assign = Section.set_sequence
        skipped = []

        def skip_camera(section, target):
            if target.path == package(NEW, "CAM_v001"):
                skipped.append(target)
            else:
                assign(section, target)

        with patch.object(Section, "set_sequence", skip_camera):
            self.assert_copy_failed()
        self.assertTrue(skipped, self.ue.log_error.call_args_list)


if __name__ == "__main__":
    unittest.main()
