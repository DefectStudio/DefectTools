"""Behavior contracts for the Python library UI without an editor process."""
from pathlib import Path
import importlib.util
import sys
import types
import unittest
import inspect


class Delegate:
    def __init__(self, expected):
        self.expected = expected
        self.callbacks = []
    def add_callable(self, callback):
        params = list(inspect.signature(callback).parameters.values())
        if any(p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in params) or len(params) != self.expected:
            raise TypeError('Unreal delegate requires exactly %d declared arguments' % self.expected)
        self.callbacks.append(callback)
    def remove_callable(self, callback):
        self.callbacks.remove(callback)


class Field:
    def __init__(self):
        self.text = ''; self.selected = ''; self.options = []; self.value = 1.0
        self.checked = False; self.enabled = True
        self.on_text_changed = Delegate(1)
        self.on_selection_changed = Delegate(2)
        self.on_value_changed = Delegate(1)
    def get_text(self): return self.text
    def set_text(self, value): self.text = str(value)
    def get_selected_option(self): return self.selected
    def set_selected_option(self, value): self.selected = str(value)
    def clear_options(self): self.options.clear()
    def add_option(self, value): self.options.append(value)
    def get_value(self): return self.value
    def set_is_enabled(self, value): self.enabled = value
    def set_visibility(self, value): self.visibility = value
    def set_tool_tip_text(self, value): self.hint = value
    def set_brush_from_texture(self, *args): self.texture = args[0]
    def set_opacity(self, value): self.opacity = value
    def is_checked(self): return self.checked


class Asset:
    def __init__(self, path): self.path = path
    def get_path_name(self): return self.path
    def get_name(self): return self.path.rsplit('/', 1)[-1].split('.')[0]


class Widget:
    def __init__(self): self.fields = {}
    def get_path_name(self): return '/Transient.PoseLibraryTest'
    def get_editor_property(self, name): return self.fields.setdefault(name, Field())


class Core:
    def __init__(self):
        self.active = False; self.calls = []; self.attached = []
        self.items = [{'path': '/Game/Show/Library/Hands/Pose_R001.Pose_R001',
                       'name': 'Grip', 'kind': 'Pose', 'category': 'Hands', 'revision': 1},
                      {'path': '/Game/Show/Library/Hands/Clip_R001.Clip_R001',
                       'name': 'Grip Animation', 'kind': 'Animation', 'category': 'Hands', 'revision': 1}]
    def focused_rigs(self): return [Asset('/Transient.CharacterA.Rig'), Asset('/Transient.CharacterB.Rig')]
    def capture_control_names(self, rig, category): return ['finger_r_ctrl']
    def get_library_root(self): return '/Game/Show/Library'
    def list_items(self, **kwargs): self.calls.append(('list', kwargs)); return self.items
    def check_compatibility(self, rig, asset): return {'success': True, 'message': 'Compatible.'}
    def is_preview_active(self): return self.active
    def cancel_preview(self): self.calls.append(('cancel',)); self.active = False; return {'success': True}
    def begin_preview(self, rig, asset): self.calls.append(('preview', rig, asset)); self.active = True; return {'success': True}
    def set_preview_strength(self, strength): self.calls.append(('strength', strength)); return {'success': True}
    def apply_preview(self, key=False): self.calls.append(('apply_preview', key)); self.active = False; return {'success': True}
    def apply_pose(self, rig, asset, strength=1, key=False): self.calls.append(('apply_pose', key, strength)); return {'success': True}
    def apply_animation_clip(self, rig, asset, mode='Merge'): self.calls.append(('clip', mode)); return {'success': True}
    def get_item(self, asset): return next(item for item in self.items if item['path'] == asset.get_path_name())
    def attach_thumbnail(self, asset, path): self.attached.append((asset.get_path_name(), path))


class Tests(unittest.TestCase):
    def setUp(self):
        self.previous = sys.modules.get('unreal')
        self.objects = {}
        self.fake = types.SimpleNamespace(
            log_warning=lambda text: None,
            find_object=lambda outer, path: self.objects.get(path),
            load_asset=lambda path: Asset(path),
            Texture2D=type('Texture', (), {}),
            SlateVisibility=types.SimpleNamespace(VISIBLE='visible', HIDDEN='hidden', COLLAPSED='collapsed'),
            Paths=types.SimpleNamespace(get_base_filename=lambda value: 'Show', get_project_file_path=lambda: '/Show.uproject'),
            LevelSequenceEditorBlueprintLibrary=types.SimpleNamespace(get_focused_level_sequence=lambda: None))
        sys.modules['unreal'] = self.fake
        source = Path(__file__).resolve().parents[1] / 'Content' / 'Python' / 'pose_library.py'
        spec = importlib.util.spec_from_file_location('_pose_ui_contract_module', source)
        self.ui = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.ui)
        self.widget = Widget(); self.core = Core()
        self.ui._core = lambda: self.core
        self.ui._instance = lambda widget=None: widget or self.widget
        self.widget.get_editor_property('PLTypeFilter').selected = 'All items'
        self.widget.get_editor_property('PLKind').selected = 'Pose'
        for rig in self.core.focused_rigs(): self.objects[rig.get_path_name()] = rig
        self.ui.refresh(self.widget)
    def tearDown(self):
        if self.previous is None: sys.modules.pop('unreal', None)
        else: sys.modules['unreal'] = self.previous
    def choose_rig(self):
        state = self.ui._state(self.widget)
        self.widget.get_editor_property('PLRig').selected = sorted(state['rigs'])[0]
    def select_pose(self):
        self.choose_rig(); self.ui.select_tile(0)
    def test_browser_opens_without_a_focused_sequence(self):
        def no_sequence():
            raise RuntimeError('Open a Level Sequence in Sequencer.')
        self.core.focused_rigs = no_sequence
        self.ui.refresh(self.widget)
        self.assertEqual(self.ui._state(self.widget)['rigs'], {})
        self.assertEqual(self.widget.get_editor_property('PLRig').selected, 'Choose character / rig...')
        self.assertEqual(self.widget.get_editor_property('PLRig').options, ['Choose character / rig...'])
        self.assertIn('Open a paused sequence', self.widget.get_editor_property('PLStatus').text)
        for field in ('PLPreview', 'PLApplyPose', 'PLApplyKey', 'PLApplyAnimation'):
            self.assertFalse(self.widget.get_editor_property(field).enabled)
    def test_runtime_binding_uses_exact_unreal_delegate_signatures(self):
        self.ui.runtime_control_report = lambda widget: {'success': True, 'checked': 61, 'missing': []}
        self.assertTrue(self.ui.initialize(self.widget))
        expected = [('PLSearch', 'on_text_changed', 1), ('PLTypeFilter', 'on_selection_changed', 2),
                    ('PLRig', 'on_selection_changed', 2), ('PLKind', 'on_selection_changed', 2),
                    ('PLStrength', 'on_value_changed', 1)]
        for field, event, count in expected:
            delegate = getattr(self.widget.get_editor_property(field), event)
            self.assertEqual(len(delegate.callbacks), 1)
            self.assertEqual(len(inspect.signature(delegate.callbacks[0]).parameters), count)
        self.ui.initialize(self.widget)
        for field, event, count in expected:
            self.assertEqual(len(getattr(self.widget.get_editor_property(field), event).callbacks), 1)
    def test_two_rigs_are_not_implicitly_targeted(self):
        combo = self.widget.get_editor_property('PLRig')
        self.assertEqual(len(self.ui._state(self.widget)['rigs']), 2)
        self.assertEqual(combo.selected, 'Choose character / rig...')
        self.ui.select_tile(0)
        result = self.ui.preview()
        self.assertFalse(result['success'])
        self.assertFalse(any(row[0] == 'preview' for row in self.core.calls))
    def test_apply_and_key_are_distinct_explicit_policies(self):
        self.select_pose(); self.ui.apply_pose(); self.ui.apply_and_key()
        calls = [row for row in self.core.calls if row[0] == 'apply_pose']
        self.assertEqual([row[1] for row in calls], [False, True])
    def test_preview_strength_does_not_apply_or_key(self):
        self.select_pose(); self.widget.get_editor_property('PLStrength').value = 0.4
        self.ui.preview()
        self.assertTrue(self.core.active)
        self.assertIn(('strength', 0.4), self.core.calls)
        self.assertFalse(any(row[0].startswith('apply') for row in self.core.calls))
    def test_committing_active_preview_uses_captured_baseline(self):
        self.select_pose(); self.ui.preview(); self.ui.apply_and_key()
        self.assertIn(('apply_preview', True), self.core.calls)
        self.assertFalse(self.core.active)
        self.assertFalse(any(row[0] == 'apply_pose' for row in self.core.calls))
    def test_changing_item_restores_preview_before_next_selection(self):
        self.select_pose(); self.ui.preview(); self.ui.select_tile(1)
        self.assertFalse(self.core.active)
        self.assertTrue(any(row[0] == 'cancel' for row in self.core.calls))
        self.assertEqual(self.ui._state(self.widget)['selected']['kind'], 'Animation')
    def test_category_change_restores_preview_and_clears_item(self):
        self.select_pose(); self.ui.preview(); self.ui.choose_faces()
        self.assertFalse(self.core.active)
        self.assertIsNone(self.ui._state(self.widget)['selected'])
        self.assertEqual(self.ui._state(self.widget)['category'], 'Faces')
    def test_clip_modes_reach_backend_without_pose_keying(self):
        self.choose_rig(); self.ui.select_tile(1)
        self.ui.choose_insert(); self.ui.apply_animation()
        self.ui.choose_merge(); self.ui.apply_animation()
        self.ui.choose_replace(); self.ui.apply_animation()
        self.assertEqual([row[1] for row in self.core.calls if row[0] == 'clip'], ['Insert', 'Merge', 'Replace'])
        self.assertFalse(any(row[0].startswith('apply') for row in self.core.calls))
    def test_search_and_type_filter_are_forwarded(self):
        self.widget.get_editor_property('PLSearch').text = 'grip'
        self.widget.get_editor_property('PLTypeFilter').selected = 'Animation'
        self.ui._browser(self.widget, keep_page=False)
        args = [row[1] for row in self.core.calls if row[0] == 'list'][-1]
        self.assertEqual(args, {'category': 'Hands', 'kind': 'Animation', 'search': 'grip'})
    def test_thumbnail_import_native_reentry_is_ignored(self):
        self.objects[self.widget.get_path_name()] = self.widget
        calls = []
        def nested_import(job):
            calls.append(job['asset'])
            self.ui._thumbnail_tick(0.01)
            return object()
        self.ui._import_thumbnail = nested_import
        self.ui._THUMBNAIL['job'] = {
            'task': types.SimpleNamespace(is_task_done=lambda: True),
            'filename': types.SimpleNamespace(is_file=lambda: True),
            'widget': self.widget.get_path_name(), 'asset': '/Game/Test/Pose.Pose', 'started': 0}
        self.ui._thumbnail_tick(0.01)
        self.assertEqual(calls, ['/Game/Test/Pose.Pose'])
        self.assertIsNone(self.ui._THUMBNAIL['job'])
        self.assertFalse(self.ui._THUMBNAIL['importing'])
    def test_callbacks_and_actions_wait_for_native_publishing(self):
        self.select_pose()
        self.objects[self.widget.get_path_name()] = self.widget
        self.core.active = True
        self.core.is_publishing = lambda: True
        before = list(self.core.calls)
        self.ui._changed(self.widget.get_path_name(), 'rig')('ignored', None)
        result = self.ui.apply_pose()
        self.assertFalse(result['success'])
        self.assertEqual(self.core.calls, before)
        self.assertTrue(self.core.active)
        self.ui._THUMBNAIL['job'] = {'task': None}
        self.ui._thumbnail_tick(0.01)
        self.assertIsNotNone(self.ui._THUMBNAIL['job'])
        self.ui._THUMBNAIL['job'] = None
    def test_close_restores_active_preview(self):
        self.core.active = True; self.ui.close_tool()
        self.assertFalse(self.core.active)


if __name__ == '__main__':
    unittest.main()

