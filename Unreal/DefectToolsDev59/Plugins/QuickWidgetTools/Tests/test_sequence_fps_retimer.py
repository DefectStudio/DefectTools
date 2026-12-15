"""Behavior checks for FPS conversion planning, before real-engine fixtures."""
import importlib.util
import json
import math
import copy
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "Content/Python/sequence_fps_retimer.py"


class Rate:
    def __init__(self, numerator, denominator=1):
        self.numerator, self.denominator = numerator, denominator


class Number:
    def __init__(self, value):
        self.value = value


class Variant:
    def __init__(self, value=1.0, custom=False):
        self.value, self.custom = value, custom
    def export_text(self):
        return "EMovieSceneTimeWarpType::" + ("Custom" if self.custom else "FixedPlayRate") + "()"
    def to_fixed_play_rate(self):
        if self.custom:
            raise AssertionError("Must not coerce custom time warps")
        return self.value


class Parameters:
    def __init__(self, rate=1.0, custom=False):
        self.variant = Variant(rate, custom)
        self.offset = 137
    def get_editor_property(self, name):
        return self.variant
    def set_editor_property(self, name, value):
        self.variant = value


class Object:
    def __init__(self, name):
        self.name = name
        self.modified = 0
    def get_name(self):
        return self.name
    def get_path_name(self):
        return "/Game/Test.Test:" + self.name
    def get_outermost(self):
        return SimpleNamespace(get_name=lambda: "/Game/Test")
    def modify(self):
        self.modified += 1


class Section(Object):
    def __init__(self, name="Section", kind="MovieSceneFloatSection", keys=(1008000, 1032000), disabled=False):
        super().__init__(name)
        self.kind, self.module = kind, "MovieSceneTracks"
        self.info = dict(section_path=self.get_path_name(), section_class=kind, locked=False, read_only=False,
                         start_tick=1000800, end_tick=1050400, lower_bound="inclusive", upper_bound="exclusive",
                         pre_roll_ticks=240, post_roll_ticks=120, easing=dict(auto_in=80, auto_out=40, manual_in=0, manual_out=0),
                         channels=[dict(name="Channel", type="MovieSceneFloatChannel", enabled=not disabled,
                                        relative_to_section=False, key_count=len(keys), keys=list(keys), owner_package="")])
        self.parameters = Parameters()
        self.child = None
        self.valid = True
        self.calls = 0
    def get_class(self):
        return SimpleNamespace(get_path_name=lambda: "/Script/" + self.module + "." + self.kind)
    def get_editor_property(self, name):
        return self.parameters
    def set_editor_property(self, name, value):
        self.parameters = value
    def get_sequence(self):
        return self.child


class Track(Object):
    def __init__(self, name, sections):
        super().__init__(name)
        self.sections = sections
    def get_sections(self):
        return self.sections


class Sequence(Object):
    def __init__(self):
        super().__init__("Sequence")
        self.rate, self.tick_rate = Rate(30), Rate(24000)
        self.playback_ticks = (1000800, 1050400)
        self.tracks, self.binding_tracks = [], []
        self.scene = Object("MovieScene")
        self.read_only = self.playback_locked = self.markers_locked = False
        self.marks = []
        self.editor_ranges = {"view": [40., 45.], "work": [39., 46.]}
        for name in self.editor_ranges:
            for index, edge in enumerate(("start", "end")):
                setattr(self, f"get_{name}_range_{edge}", lambda n=name, i=index: self.editor_ranges[n][i])
                setattr(self, f"set_{name}_range_{edge}", lambda value, n=name, i=index: self.editor_ranges[n].__setitem__(i, value))
    def get_display_rate(self):
        return self.rate
    def get_tick_resolution(self):
        return self.tick_rate
    def set_display_rate(self, rate):
        self.rate = rate
    def get_playback_start(self):
        return math.floor(self.playback_ticks[0] * self.rate.numerator / self.rate.denominator / 24000)
    def get_playback_end(self):
        return math.floor(self.playback_ticks[1] * self.rate.numerator / self.rate.denominator / 24000)
    def get_tracks(self):
        return self.tracks
    def get_bindings(self):
        return [SimpleNamespace(get_tracks=lambda: self.binding_tracks)]
    def get_movie_scene(self):
        return self.scene
    def get_custom_clock(self):
        return None
    def is_read_only(self):
        return self.read_only
    def is_playback_range_locked(self):
        return self.playback_locked
    def are_marked_frames_locked(self):
        return self.markers_locked
    def sort_marked_frames(self):
        self.marks.sort(key=lambda mark: mark.frame_number.value)


class Native:
    def __init__(self):
        self.validations = []
        self.rollback_titles = []
        self.snapshots = []
        self.fail_apply = False
    def inspect_section(self, section):
        return json.dumps(section.info)
    def validate_section_transform(self, section, scale, pivot):
        self.validations.append(section)
        return section.valid
    def transform_section(self, section, scale, pivot):
        self.snapshots.append((section, copy.deepcopy(section.info)))
        section.calls += 1
        section.modify()
        section.info["start_tick"] = math.floor(pivot + (section.info["start_tick"] - pivot) * scale + .5)
        section.info["end_tick"] = math.floor(pivot + (section.info["end_tick"] - pivot) * scale + .5)
        for channel in section.info["channels"]:
            p = 0 if channel["relative_to_section"] else pivot
            channel["keys"] = [math.floor(p + (value - p) * scale + .5) for value in channel["keys"]]
        return not self.fail_apply
    def rollback_last_transaction(self, title):
        self.rollback_titles.append(title)
        for section, snapshot in self.snapshots:
            section.info = snapshot
        return True
    def set_playback_range_ticks(self, sequence, start, end):
        sequence.playback_ticks = (start, end)
        return True


class Engine(ModuleType):
    def __init__(self):
        super().__init__("unreal")
        self.LevelSequence = Sequence
        self.FrameRate, self.FrameNumber = Rate, Number
        self.native = Native()
        self.QuickWidgetToolsSequenceRetimerLibrary = self.native
        self.MovieSceneTimeUnit = SimpleNamespace(TICK_RESOLUTION="ticks")
        self.MovieSceneTimeWarpExtensions = SimpleNamespace(make_time_warp=lambda rate: Variant(rate))
        self.MovieSceneSequenceExtensions = SimpleNamespace(
            get_marked_frames_from_sequence=lambda seq, unit: seq.marks,
            set_marked_frame_in_sequence=lambda seq, index, frame, unit: setattr(seq.marks[index], "frame_number", frame))
        self.transactions = []
        engine = self
        class Transaction:
            def __init__(self, title):
                self.title = title
            def __enter__(self):
                engine.transactions.append(self.title)
            def __exit__(self, *_args):
                return False
        self.ScopedEditorTransaction = Transaction
    def log(self, _message):
        pass
    def log_error(self, _message):
        pass


class RetimerTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()
        self.patch = patch.dict(sys.modules, {"unreal": self.engine})
        self.patch.start()
        self.addCleanup(self.patch.stop)
        spec = importlib.util.spec_from_file_location("sequence_fps_retimer_under_test", SCRIPT)
        self.core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.core)
        self.seq, self.section = Sequence(), Section()
        self.seq.tracks = [Track("Root", [self.section])]

    def test_30_to_24_is_25_percent_longer_with_same_playback_numbers(self):
        result = self.core.convert_sequence(self.seq, 24, 0)
        self.assertEqual((1251, 1313), (self.seq.get_playback_start(), self.seq.get_playback_end()))
        self.assertEqual((1251000, 1313000), self.seq.playback_ticks)
        self.assertEqual([1260000, 1290000], self.section.info["channels"][0]["keys"])
        self.assertEqual(24000, self.seq.tick_rate.numerator)
        self.assertEqual(1.25, result["scale"])
        self.assertEqual(False, result["saved"])
        self.assertEqual(1, len(self.engine.transactions))

    def test_nonzero_pivot_uses_target_fps_frames(self):
        result = self.core.convert_sequence(self.seq, 24, 24)
        self.assertEqual(24000, result["pivot_tick"])
        self.assertEqual([1254000, 1284000], self.section.info["channels"][0]["keys"])

    def test_binding_and_duplicate_tracks_transform_each_section_once(self):
        bound = Section("BindingSection", disabled=True)
        self.seq.binding_tracks = [self.seq.tracks[0], Track("Binding", [bound, self.section])]
        result = self.core.convert_sequence(self.seq)
        self.assertEqual(1, self.section.calls)
        self.assertEqual(1, bound.calls)
        self.assertEqual(4, result["key_count"])
        self.assertEqual(1, result["disabled_channel_count"])

    def test_locked_late_section_refuses_before_transaction_or_any_change(self):
        late = Section("Locked")
        late.info["locked"] = True
        self.seq.binding_tracks = [Track("Binding", [late])]
        with self.assertRaisesRegex(ValueError, "locked"):
            self.core.convert_sequence(self.seq)
        self.assertEqual([], self.engine.transactions)
        self.assertEqual(0, self.section.calls)
        self.assertEqual(30, self.seq.rate.numerator)

    def test_native_tangent_preflight_refusal_does_not_mutate_prior_sections(self):
        late = Section("BadTangent")
        late.valid = False
        self.seq.binding_tracks = [Track("Binding", [late])]
        with self.assertRaisesRegex(ValueError, "rejected"):
            self.core.convert_sequence(self.seq)
        self.assertEqual(0, self.section.calls)
        self.assertEqual([], self.engine.transactions)

    def test_key_collision_refuses_before_mutation(self):
        self.section.info["channels"][0]["keys"] = [0, 1]
        with self.assertRaisesRegex(ValueError, "merge keys"):
            self.core.convert_sequence(self.seq, 120)
        self.assertEqual([], self.engine.transactions)

    def test_unsupported_audio_and_custom_channels_refuse_before_mutation(self):
        for kind, channel in [("MovieSceneAudioSection", "MovieSceneFloatChannel"), ("MovieSceneFloatSection", "MovieSceneCustomChannel")]:
            with self.subTest(kind=kind, channel=channel):
                self.section.info["section_class"] = kind
                self.section.info["channels"][0]["type"] = channel
                with self.assertRaises(ValueError):
                    self.core.convert_sequence(self.seq)
                self.assertEqual([], self.engine.transactions)

    def test_fixed_subsequence_rate_stretches_child_without_editing_it(self):
        self.section.info["section_class"] = self.section.kind = "MovieSceneSubSection"
        child = Sequence()
        self.section.child = child
        result = self.core.convert_sequence(self.seq)
        self.assertAlmostEqual(.8, self.section.parameters.variant.value)
        self.assertEqual(137, self.section.parameters.offset)
        self.assertEqual(0, child.modified)
        self.assertEqual(30, child.rate.numerator)
        self.assertEqual(1, result["clip_count"])

    def test_custom_timewarp_refuses_without_coercing_it(self):
        self.section.info["section_class"] = self.section.kind = "MovieSceneSubSection"
        self.section.parameters.variant.custom = True
        with self.assertRaisesRegex(ValueError, "nonconstant"):
            self.core.convert_sequence(self.seq)
        self.assertEqual([], self.engine.transactions)

    def test_current_and_child_custom_clocks_refuse_before_mutation(self):
        self.seq.get_custom_clock = lambda: object()
        with self.assertRaisesRegex(ValueError, "custom clock"):
            self.core.convert_sequence(self.seq)
        self.seq.get_custom_clock = lambda: None
        self.section.info["section_class"] = self.section.kind = "MovieSceneSubSection"
        child = Sequence()
        child.get_custom_clock = lambda: object()
        self.section.child = child
        with self.assertRaisesRegex(ValueError, "custom clock"):
            self.core.convert_sequence(self.seq)
        self.assertEqual([], self.engine.transactions)
        self.assertEqual(0, self.section.calls)

    def test_external_channel_owner_refuses_before_mutation(self):
        self.section.info["channels"][0]["owner_package"] = "/Game/SharedCurve"
        with self.assertRaisesRegex(ValueError, "outside the current sequence"):
            self.core.convert_sequence(self.seq)
        self.assertEqual([], self.engine.transactions)

    def test_locked_sequence_playback_and_markers_refuse_before_mutation(self):
        for field in ("read_only", "playback_locked", "markers_locked"):
            with self.subTest(field=field):
                setattr(self.seq, field, True)
                self.seq.marks = [SimpleNamespace(frame_number=Number(1008000))]
                with self.assertRaisesRegex(ValueError, "locked|read-only"):
                    self.core.convert_sequence(self.seq)
                setattr(self.seq, field, False)
                self.assertEqual([], self.engine.transactions)
                self.assertEqual(0, self.section.calls)

    def test_markers_view_and_work_range_retime_with_animation(self):
        self.seq.marks = [SimpleNamespace(frame_number=Number(1008000))]
        self.core.convert_sequence(self.seq)
        self.assertEqual(1260000, self.seq.marks[0].frame_number.value)
        self.assertEqual([50., 56.25], self.seq.editor_ranges["view"])
        self.assertEqual([48.75, 57.5], self.seq.editor_ranges["work"])

    def test_noop_has_no_transaction(self):
        result = self.core.convert_sequence(self.seq, 30)
        self.assertEqual("unchanged", result["status"])
        self.assertEqual([], self.engine.transactions)

    def test_unexpected_apply_failure_uses_guarded_own_transaction_undo(self):
        original = copy.deepcopy(self.section.info)
        self.engine.native.fail_apply = True
        with self.assertRaisesRegex(RuntimeError, "changes were undone"):
            self.core.convert_sequence(self.seq)
        self.assertEqual(original, self.section.info)
        self.assertEqual(self.engine.transactions, self.engine.native.rollback_titles)
        self.assertRegex(self.engine.transactions[0], r"Convert sequence FPS: Sequence \[[0-9a-f]{8}\]")

    def test_fractional_rate_and_negative_pivot_are_accepted(self):
        result = self.core.convert_sequence(self.seq, "24000/1001", "-10")
        self.assertEqual("24000/1001", result["target_fps"])
        self.assertEqual(-10010, result["pivot_tick"])
        self.assertEqual((1251, 1313), (self.seq.get_playback_start(), self.seq.get_playback_end()))

    def test_invalid_fps_and_missing_sequence_do_not_change_asset(self):
        for value in (0, -24, "nan", "1/0", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.core.convert_sequence(self.seq, value)
        with self.assertRaises(ValueError):
            self.core.convert_sequence(None)
        self.assertEqual([], self.engine.transactions)


if __name__ == "__main__":
    unittest.main()
