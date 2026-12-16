"""World-space bake contracts independent of Unreal's editor process.

Protect range/tick conversion, frame boundaries, world-axis math, immutable
capture data, curve scope/defaults, rollback, native-save callback re-entry and
cache discovery. Real rig/joint fidelity is covered by native Unreal fixtures.
"""
import copy
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
SCRIPT = Path(__file__).resolve().parents[1] / 'Content/Python/world_space_motion.py'
with patch.dict(sys.modules, {'unreal': types.SimpleNamespace(MovieSceneTimeUnit=types.SimpleNamespace(TICK_RESOLUTION='ticks'))}):
    spec = importlib.util.spec_from_file_location('_world_space_motion_contract_subject', SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

class Rate:

    def __init__(self, n, d=1):
        self.numerator = n
        self.denominator = d

class Sequence:

    def get_playback_start(self):
        return 1001

    def get_playback_end(self):
        return 1140

    def get_tick_resolution(self):
        return Rate(24000)

    def get_display_rate(self):
        return Rate(24)

class Fractional(Sequence):

    def get_playback_start(self):
        return 0

    def get_playback_end(self):
        return 10

    def get_display_rate(self):
        return Rate(30000, 1001)

def row(name, keys):
    return {'name': name, 'keys': [{'time': [t, 0.0], 'value': v, 'attrs': {'leave_tangent': s}} for t, v, s in keys], 'has_default': True, 'default': 0.0}

class WorldSpaceMotionTests(unittest.TestCase):

    def test_playback_end_is_exclusive(self):
        a, b, t = m._sample_ticks(Sequence(), None, None)
        self.assertEqual((a, b, len(t), t[0], t[-1]), (1001, 1139, 139, 1001000, 1139000))

    def test_endpoints_and_single_frame(self):
        self.assertEqual(m._sample_ticks(Sequence(), 1001, 1001)[2], [1001000])
        with self.assertRaises(m.WorldSpaceMotionError):
            m._sample_ticks(Sequence(), 1001, 1140)

    def test_fractional_display_rate_uses_rational_ticks(self):
        self.assertEqual(m._sample_ticks(Fractional(), 1, 3)[2], [801, 1602, 2402])

    def test_subframe_step_includes_exact_end(self):
        self.assertEqual(m._sample_ticks(Sequence(), 1001, 1002, 300)[2], [1001000, 1001300, 1001600, 1001900, 1002000])

    def test_quaternion_sign_equivalence(self):
        a = [0, 0, 0, 0, 0, 0, 1, 1, 1, 1]
        b = [0, 0, 0, 0, 0, 0, -1, 1, 1, 1]
        self.assertEqual(m._delta(a, b), (0.0, 0.0, 0.0))

    def test_exact_position_angle_scale_error(self):
        a = [0, 0, 0, 0, 0, 0, 1, 1, 1, 1]
        b = [3, 4, 0, 0, 0, 1, 0, 1, 2, 1]
        self.assertEqual(m._delta(a, b), (5.0, 180.0, 1))

    def baseline(self):
        section = object()
        data = {'sections': {'s': {'record': {'start': 0, 'end': 100}, 'object': section}}, 'channels': {'root': {'section': section, 'record': row('global_ctrl.Location.X', [(0, 0, 0), (50, 200, 0)])}, 'target': {'section': section, 'record': row('body_ctrl.Location.X', [(0, 0, 0.5), (20, 1, 0.1), (100, 3, 0.2)])}, 'other': {'section': section, 'record': row('hand_r_ctrl.Location.X', [(0, 0, 0)])}}}
        return (section, data)

    def changed(self, data):
        return {'sections': {k: {'object': v['object'], 'record': copy.deepcopy(v['record'])} for k, v in data['sections'].items()}, 'channels': {k: {'section': v['section'], 'record': copy.deepcopy(v['record'])} for k, v in data['channels'].items()}}

    def test_selected_inside_range_is_allowed(self):
        section, before = self.baseline()
        after = self.changed(before)
        after['channels']['target']['record']['keys'][1]['value'] = 50
        m._assert_scope(before, after, section, ['body_ctrl'], 10, 90, 'global_ctrl')

    def test_protected_root_never_changes(self):
        section, before = self.baseline()
        after = self.changed(before)
        after['channels']['root']['record']['keys'][0]['value'] = 1
        with self.assertRaisesRegex(m.WorldSpaceMotionError, 'Protected mover'):
            m._assert_scope(before, after, section, ['body_ctrl'], 10, 90, 'global_ctrl')

    def test_outside_range_tangents_are_protected(self):
        section, before = self.baseline()
        after = self.changed(before)
        after['channels']['target']['record']['keys'][0]['attrs']['leave_tangent'] = 0.7
        with self.assertRaisesRegex(m.WorldSpaceMotionError, 'outside range'):
            m._assert_scope(before, after, section, ['body_ctrl'], 10, 90, 'global_ctrl')

    def test_other_control_is_protected(self):
        section, before = self.baseline()
        after = self.changed(before)
        after['channels']['other']['record']['keys'][0]['value'] = 20
        with self.assertRaisesRegex(m.WorldSpaceMotionError, 'Unselected'):
            m._assert_scope(before, after, section, ['body_ctrl'], 10, 90, 'global_ctrl')

    def test_metadata_tampering_changes_checksum(self):
        data = {'schema': 1, 'samples': {'body_ctrl': [[0, 0, 0, 0, 0, 0, 1, 1, 1, 1]]}}
        original = m._digest(data)
        data['samples']['body_ctrl'][0][0] = 0.01
        self.assertNotEqual(original, m._digest(data))

    def test_completed_job_releases_context_but_keeps_status(self):
        original_ed = m._ed
        m._ed = lambda: types.SimpleNamespace(get_focused_level_sequence=lambda: None)
        try:
            job = m._Job('capture', {'applied': False, 'sequence': 'source', 'original_tick': 1001})
            job.stop('succeeded', result={'message': 'Done', 'cache_asset': '/Game/Cache'})
            self.assertIsNone(job.ctx)
            self.assertEqual(job.info['state'], 'succeeded')
            self.assertEqual(job.info['cache_asset'], '/Game/Cache')
        finally:
            m._ed = original_ed

    def test_job_history_is_bounded(self):
        original_ed = m._ed
        m._ed = lambda: types.SimpleNamespace(get_focused_level_sequence=lambda: None)
        m.unreal.register_slate_post_tick_callback = lambda callback: object()
        m.unreal.unregister_slate_post_tick_callback = lambda handle: None
        m._JOBS.clear()
        m._ACTIVE = None
        try:
            for _ in range(25):
                info = m._start('capture', {'applied': False, 'sequence': 'source', 'original_tick': 1001}, 2)
                m._JOBS[info['id']].stop('succeeded', result={'message': 'Done'})
            self.assertEqual(len(m._JOBS), 20)
            self.assertTrue(all((j.ctx is None for j in m._JOBS.values())))
            self.assertEqual(m.status()['state'], 'succeeded')
        finally:
            m._ed = original_ed
            m._JOBS.clear()
            m._ACTIVE = None

    def test_rollback_restores_defaults_after_later_axis_callbacks(self):

        class Channel:

            def __init__(self, name):
                self.name = name
                self.default = 0.0
                self.keys = [{'time': [0, 0.0], 'value': 20.0, 'attrs': {}}]

            def has_default(self):
                return True

            def get_default(self):
                return self.default

            def set_default(self, v):
                self.default = v

        class Section:

            def __getattr__(self, name):
                return lambda *args: None
        a, b = (Channel('hand_l_ik_ctrl.Rotation.X'), Channel('hand_l_ik_ctrl.Rotation.Y'))
        sec = Section()
        seq = object()
        section_record = {'has_start': True, 'start': 0, 'has_end': True, 'end': 10, 'active': True, 'locked': False}

        def record(ch):
            return {'name': ch.name, 'keys': copy.deepcopy(ch.keys), 'has_default': True, 'default': ch.default}
        expected_key = [{'time': [0, 0.0], 'value': 0.0, 'attrs': {}}]
        before = {'sequence': seq, 'sections': {'s': {'object': sec, 'record': section_record}}, 'channels': {n: {'object': ch, 'section': sec, 'record': {'name': ch.name, 'keys': copy.deepcopy(expected_key), 'has_default': True, 'default': 0.0}} for n, ch in [('a', a), ('b', b)]}}

        def snapshot(_):
            return {'sequence': seq, 'sections': {'s': {'object': sec, 'record': section_record}}, 'channels': {n: {'object': ch, 'section': sec, 'record': record(ch)} for n, ch in [('a', a), ('b', b)]}}

        def restore_channel(ch, r):
            ch.keys = copy.deepcopy(r['keys'])
            ch.default = r['default']
            if ch is b:
                a.default = 7.0
        old = (m._restore_channel, m._snapshot, m._channel_record, m._ed)
        m._restore_channel = restore_channel
        m._snapshot = snapshot
        m._channel_record = record
        m._ed = lambda: types.SimpleNamespace(force_update=lambda: None)
        try:
            m._restore_snapshot(before)
            self.assertEqual(a.default, 0.0)
            self.assertEqual(m._fingerprint(before), m._fingerprint(snapshot(seq)))
        finally:
            m._restore_channel, m._snapshot, m._channel_record, m._ed = old

    def test_only_signed_zero_key_values_and_defaults_are_equivalent(self):

        class Key:

            def __init__(self, value, tangent):
                self.value = value
                self.tangent = tangent

            def get_time(self, **kwargs):
                return types.SimpleNamespace(frame_number=types.SimpleNamespace(value=1), sub_frame=0.0)

            def get_value(self):
                return self.value

            def get_arrive_tangent(self):
                return self.tangent

        class Channel:
            channel_name = 'body_ctrl.Location.X'

            def __init__(self, default, value=3.0, tangent=0.2):
                self.default = default
                self.key = Key(value, tangent)

            def get_keys(self):
                return [self.key]

            def has_default(self):
                return True

            def get_default(self):
                return self.default
        baseline = m._channel_record(Channel(-0.0))
        self.assertEqual(m._digest(baseline), m._digest(m._channel_record(Channel(+0.0))))
        self.assertNotEqual(m._digest(baseline), m._digest(m._channel_record(Channel(1e-30))))
        self.assertEqual(m._digest(m._channel_record(Channel(0.0, -0.0))), m._digest(m._channel_record(Channel(0.0, +0.0))))
        self.assertNotEqual(m._digest(m._channel_record(Channel(0.0, 1e-30))), m._digest(m._channel_record(Channel(0.0, 0.0))))
        self.assertNotEqual(m._digest(m._channel_record(Channel(0.0, 3.0, -0.0))), m._digest(m._channel_record(Channel(0.0, 3.0, +0.0))))
        self.assertNotEqual(m._digest({'cache_default': -0.0}), m._digest({'cache_default': +0.0}))

    def test_auto_selection_ignores_proxy_scalars_but_explicit_scalars_reject(self):
        types_by_name = {'global_ctrl': 'EulerTransform', 'hand_l_ik_ctrl': 'EulerTransform', 'arm_stretch': 'Float', 'softness': 'Float', 'keep_aligned': 'Bool'}

        class Hierarchy:

            def get_controls(self):
                return [types.SimpleNamespace(name=n) for n in types_by_name]

            def get_control_settings(self, k):
                return types.SimpleNamespace(control_type=types_by_name[k.name if hasattr(k, 'name') else k])

            def get_parents(self, key, recursive):
                return []

        class Rig:

            def get_hierarchy(self):
                return Hierarchy()

            def current_control_selection(self):
                return ['hand_l_ik_ctrl', 'arm_stretch', 'softness', 'keep_aligned']
        rig = Rig()
        old = (m._focused, m._resolve_rig, m._key)
        m._focused = lambda: object()
        m._resolve_rig = lambda *args: (rig, None, None)
        m._key = lambda n: n
        try:
            self.assertEqual(m.selected_controls(rig), ['hand_l_ik_ctrl'])
            self.assertEqual(m._control_names(rig, None, 'global_ctrl')[0], ['hand_l_ik_ctrl'])
            with self.assertRaisesRegex(m.WorldSpaceMotionError, 'Unsupported transform control'):
                m._control_names(rig, ['arm_stretch'], 'global_ctrl')
        finally:
            m._focused, m._resolve_rig, m._key = old

    def test_native_save_pumping_slate_cannot_reenter_finalize(self):
        seq = object()
        ctx = {'sequence': seq, 'data': {'ticks': [1]}, 'before': {}, 'original_tick': 0, 'applied': False}
        job = m._Job('capture', ctx)
        job.index = 1
        old = (m._focused, m._fingerprint, m._snapshot, m._persist_cache, m._ed)
        calls = []

        def save(context):
            calls.append('save')
            job.tick(0.0)
            return {'message': 'Saved once', 'cache_asset': '/Game/SingleCache'}
        m._focused = lambda: seq
        m._fingerprint = lambda value: 'same'
        m._snapshot = lambda value: {}
        m._persist_cache = save
        m._ed = lambda: types.SimpleNamespace(get_focused_level_sequence=lambda: None)
        try:
            job.tick(0.0)
            self.assertEqual(calls, ['save'])
            self.assertEqual(job.info['state'], 'succeeded')
            self.assertEqual(job.info['cache_asset'], '/Game/SingleCache')
            self.assertIsNone(job.ctx)
            self.assertFalse(job._busy)
            job.tick(0.0)
            self.assertEqual(calls, ['save'])
        finally:
            m._focused, m._fingerprint, m._snapshot, m._persist_cache, m._ed = old

    def test_parent_zero_capabilities_are_type_aware(self):
        self.assertEqual(m._capabilities('eulertransform'), (True, True, True))
        self.assertEqual(m._capabilities('transformnoscale'), (True, True, False))
        self.assertEqual(m._capabilities('rotator'), (False, True, False))
        self.assertEqual(m._capabilities('position'), (True, False, False))

    def test_parent_zero_scope_excludes_scale_and_other_names(self):
        self.assertTrue(m._parent_axis('body_offset_ctrl.Location.X', 'body_offset_ctrl'))
        self.assertTrue(m._parent_axis('body_offset_ctrl.Rotation.Z', 'body_offset_ctrl'))
        self.assertFalse(m._parent_axis('body_offset_ctrl.Scale.X', 'body_offset_ctrl'))
        self.assertFalse(m._parent_axis('other_body_offset_ctrl.Location.X', 'body_offset_ctrl'))

    def test_v2_terminal_guard_is_explicit_without_changing_legacy_range(self):
        self.assertEqual(len(m._range_ticks(Sequence(), 1001, 1140)[2]), 140)
        self.assertEqual(len(m._range_ticks(Sequence(), 1001, 1139)[2]), 139)
        with self.assertRaises(m.WorldSpaceMotionError):
            m._range_ticks(Sequence(), 1001, 1141)

    def test_time_slider_adds_terminal_only_for_whole_playback(self):
        old = (m._ed, m._terminal_key_exists)
        m._terminal_key_exists = lambda *args: True
        try:
            m._ed = lambda: types.SimpleNamespace(get_selection_range_start=lambda: 0, get_selection_range_end=lambda: 0)
            self.assertEqual(m._resolve_range(Sequence(), None, None, [], 'Anim', 'Time Slider', None, None)[:2], (1001, 1140))
            m._ed = lambda: types.SimpleNamespace(get_selection_range_start=lambda: 1002, get_selection_range_end=lambda: 1004)
            self.assertEqual(m._resolve_range(Sequence(), None, None, [], 'Anim', 'time_slider', None, None)[:2], (1002, 1003))
            self.assertEqual(m._resolve_range(Sequence(), None, None, [], 'Anim', 'Start/End', 1005, 1010)[:2], (1005, 1010))
        finally:
            m._ed, m._terminal_key_exists = old

    def test_world_axis_masks_mix_only_requested_axes(self):
        saved = [10, 20, 30, 0, 0, 0, 1, 1, 1, 1]
        current = [100, 200, 300, 0, 0, 1, 0, 1, 1, 1]
        mixed = m._mix_world(saved, current, ['x'], [])
        self.assertEqual(mixed[:3], [10, 200, 300])
        self.assertEqual(mixed[3:7], current[3:7])
        self.assertEqual(m._axes('All'), ['x', 'y', 'z'])
        self.assertEqual(m._axes(['Y', 'X']), ['x', 'y'])

    def test_body_ik_preset_includes_all_transform_ik_and_excludes_scalars(self):
        kinds = {'global_ctrl': 'EulerTransform', 'root_ctrl': 'EulerTransform', 'body_offset_ctrl': 'EulerTransform', 'body_ctrl': 'EulerTransform', 'hand_l_ik_ctrl': 'EulerTransform', 'hand_l_ikorient_ctrl': 'Rotator', 'arm_l_pv_ik_ctrl': 'Position', 'ball_l_ik_ctrl': 'EulerTransform', 'head_ik_ctrl': 'EulerTransform', 'mha_head_ik_ctrl': 'EulerTransform', 'mha_head_ik_switch_ctrl': 'Bool', 'arm_fk_ik_switch': 'Float', 'upperarm_l_fk_ctrl': 'EulerTransform'}

        class H:

            def get_controls(self):
                return [types.SimpleNamespace(name=n) for n in kinds]

            def get_control_settings(self, k):
                return types.SimpleNamespace(control_type=kinds[k.name if hasattr(k, 'name') else k])

            def get_parents(self, k, recursive):
                return []

        class R:

            def get_hierarchy(self):
                return H()
        rig = R()
        old = (m._focused, m._resolve_rig, m._key)
        m._focused = lambda: object()
        m._resolve_rig = lambda *args: (rig, None, None)
        m._key = lambda n: n
        try:
            names = m.auto_controls(rig)
            self.assertEqual(set(names), {'body_ctrl', 'hand_l_ik_ctrl', 'hand_l_ikorient_ctrl', 'arm_l_pv_ik_ctrl', 'ball_l_ik_ctrl', 'head_ik_ctrl', 'mha_head_ik_ctrl'})
        finally:
            m._focused, m._resolve_rig, m._key = old

    def test_outside_key_validation_uses_same_numeric_zero_equivalence(self):

        class Key:
            value = -0.0

            def get_value(self):
                return self.value

            def get_time(self, **kwargs):
                return types.SimpleNamespace(frame_number=types.SimpleNamespace(value=0), sub_frame=0.0)
        key = Key()
        section = object()
        channel = types.SimpleNamespace(get_keys=lambda: [key])
        before = {'channels': {'x': {'object': channel, 'section': section, 'record': row('body_ctrl.Location.X', [(0, 0.0, 0)])}}}
        before['channels']['x']['record']['keys'][0]['attrs'] = {}
        ctx = {'data': {'ticks': [1, 2], 'controls': ['body_ctrl'], 'zero_parents': []}, 'section': section, 'before': before}
        m._restore_outside_tangents(ctx)
        key.value = 1e-30
        with self.assertRaisesRegex(m.WorldSpaceMotionError, 'outside-range key value'):
            m._restore_outside_tangents(ctx)

    def test_curve_length_includes_actual_terminal_native_key(self):

        def key(t):
            return types.SimpleNamespace(get_time=lambda **kwargs: types.SimpleNamespace(frame_number=types.SimpleNamespace(value=t), sub_frame=0.0))
        channel = types.SimpleNamespace(channel_name='body_ctrl.Location.X', get_keys=lambda: [key(1001000), key(1140000)])
        track = types.SimpleNamespace(get_sections=lambda: [types.SimpleNamespace(get_all_channels=lambda: [channel])])
        start, end, ticks = m._resolve_range(Sequence(), None, track, ['body_ctrl'], 'Anim', 'Curve Length', None, None)
        self.assertEqual((start, end, len(ticks), ticks[-1]), (1001, 1140, 140, 1140000))

    def test_apply_result_states_exact_verification_scope(self):
        old = (m._assert_apply_scope, m._snapshot, m._path)
        m._assert_apply_scope = lambda *args: None
        m._snapshot = lambda *args: {}
        m._path = lambda value: value
        try:
            ctx = {'sequence': 'source', 'cache': 'cache', 'section': 'section', 'data': {'controls': ['body_ctrl'], 'zero_parents': ['global_ctrl'], 'translation_axes': ['x', 'y', 'z'], 'rotation_axes': ['x', 'y', 'z']}, 'bone_samples': {'root': [], 'pelvis': [], 'head': []}, 'verification': {'bone_samples_checked': 4}}
            result = m._finish_apply(ctx)
            self.assertEqual(result['verified_body_joint_count'], 2)
            self.assertTrue(result['full_body_verified'])
            self.assertIn('2 body joints', result['message'])
            ctx['verification']['bone_samples_checked'] = 0
            ctx['data']['translation_axes'] = ['x']
            ctx['data']['rotation_axes'] = []
            result = m._finish_apply(ctx)
            self.assertEqual(result['verification_scope'], 'selected_world_axes')
            self.assertFalse(result['full_body_verified'])
            self.assertEqual(result['verified_world_axes'], {'translation': ['x'], 'rotation': []})
            self.assertIn('T: X; R: none', result['message'])
        finally:
            m._assert_apply_scope, m._snapshot, m._path = old

    def test_cache_listing_never_loads_unrelated_animation_assets(self):
        scanned = []
        inspected = []
        default = m.CACHE_ROOT + '/Saved.Saved'
        owned = '/Game/CustomCaches/Owned.Owned'

        class Assets:

            @staticmethod
            def does_directory_exist(path):
                scanned.append(('exists', path))
                return True

            @staticmethod
            def list_assets(path, **kwargs):
                self.assertEqual(path, m.CACHE_ROOT)
                scanned.append(('list', path))
                return [default]

            @staticmethod
            def get_metadata_tag(section, tag):
                return owned
        section = types.SimpleNamespace(get_sequence=lambda: object())
        seq = types.SimpleNamespace(get_tracks=lambda: [types.SimpleNamespace(get_sections=lambda: [section])])
        old = (getattr(m.unreal, 'EditorAssetLibrary', None), m.inspect_cache, m._path)
        m.unreal.EditorAssetLibrary = Assets
        m._path = lambda value: 'source' if value is seq else value

        def inspect(path):
            inspected.append(path)
            return {'sequence': 'source', 'cache_asset': path}
        m.inspect_cache = inspect
        try:
            rows = m.list_caches(seq)
            self.assertEqual({r['cache_asset'] for r in rows}, {default, owned})
            self.assertEqual(set(inspected), {default, owned})
            self.assertEqual(scanned, [('exists', m.CACHE_ROOT), ('list', m.CACHE_ROOT)])
            self.assertNotIn('/Game/WorldSpaceBakerV2/Tests/UnrelatedShot', inspected)
        finally:
            if old[0] is None:
                delattr(m.unreal, 'EditorAssetLibrary')
            else:
                m.unreal.EditorAssetLibrary = old[0]
            m.inspect_cache, m._path = old[1:]
if __name__ == '__main__':
    unittest.main(verbosity=2)
