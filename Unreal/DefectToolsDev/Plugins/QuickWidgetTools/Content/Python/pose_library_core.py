"""Project-shared pose/clip library using stock Unreal Python APIs only.

Records are ordinary LevelSequence assets with versioned metadata. No custom
native classes, editor DLLs, startup hooks, or project configuration edits.
"""
from __future__ import annotations
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
import copy
import hashlib
import json
import math
import os
import uuid
import re
import struct
import unreal
import world_space_motion as W

SCHEMA = 1
META = 'QuickWidgetTools.PoseLibrary.Record'
SETTINGS_PATH = '/Game/PoseLibrarySettings'
SETTINGS_META = 'QuickWidgetTools.PoseLibrary.Settings'
DEFAULT_ROOT = '/Game/PoseLibrary'
CATEGORIES = ('Hands', 'Faces', 'Body')
_PREVIEW = None
_PUBLISHING = False
_LAST_STATUS = 'Choose a category and a character rig in the focused sequence.'

class PoseLibraryError(RuntimeError):
    pass

def _require(condition, text):
    if not condition:
        raise PoseLibraryError(text)
    return condition

def _status(text, **values):
    global _LAST_STATUS
    _LAST_STATUS = str(text)
    return dict(success=True, message=_LAST_STATUS, **values)

def get_last_status(): return _LAST_STATUS

def _enum(v):
    if isinstance(v, (str, bool, int, float)) or v is None: return v
    if isinstance(v, (list, tuple)): return [_enum(x) for x in v]
    if isinstance(v, dict): return {str(k): _enum(x) for k, x in v.items()}
    match = re.search(r'<?([A-Za-z0-9_]+)\.([A-Z0-9_]+)(?::|>)', str(v))
    if match: return {'__enum__': match.group(1), 'name': match.group(2)}
    raise PoseLibraryError('Unsupported saved data type: ' + str(type(v)))

def _decode(v):
    if isinstance(v, dict):
        if '__enum__' in v:
            return getattr(getattr(unreal, v['__enum__']), v['name'])
        return {k: _decode(x) for k, x in v.items()}
    if isinstance(v, list): return [_decode(x) for x in v]
    return v

def _json(v): return json.dumps(_enum(v), sort_keys=True, separators=(',', ':'), allow_nan=False)
def _digest(v): return hashlib.sha256(_json(v).encode('utf8')).hexdigest()
def _path(a): return a.get_path_name() if hasattr(a, 'get_path_name') else str(a)
def _asset(a): return unreal.load_asset(a) if isinstance(a, str) else a

def _root(root):
    root = str(root).strip().rstrip('/')
    _require(bool(re.fullmatch(r'/Game/[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*', root)),
             'Use a project content folder such as /Game/PoseLibrary.')
    return root

def get_settings():
    asset = unreal.load_asset(SETTINGS_PATH)
    if asset:
        text = unreal.EditorAssetLibrary.get_metadata_tag(asset, SETTINGS_META)
        if text:
            data = json.loads(str(text))
            return {'root': _root(data['root']), 'project_name': str(data.get('project_name', ''))}
    return {'root': DEFAULT_ROOT, 'project_name': ''}

def get_library_root(): return get_settings()['root']

def set_library_root(root, project_name=None):
    _require(not is_preview_active(), 'Apply or Cancel the preview before changing the library.')
    settings = get_settings()
    settings['root'] = _root(root)
    if project_name is not None: settings['project_name'] = str(project_name).strip()
    asset = unreal.load_asset(SETTINGS_PATH)
    if asset is None:
        asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            'PoseLibrarySettings', '/Game', unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    else:
        _require(unreal.EditorAssetLibrary.get_metadata_tag(asset, SETTINGS_META),
                 'The settings path /Game/PoseLibrarySettings belongs to an existing asset. Rename that asset or choose another project before creating library settings.')
    _require(isinstance(asset, unreal.LevelSequence), 'The shared settings path is occupied by another asset type.')
    asset.modify()
    unreal.EditorAssetLibrary.set_metadata_tag(asset, SETTINGS_META, _json(settings))
    _require(unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False), 'Could not save shared library settings.')
    return _status('Saved the shared project library folder.', **settings)

def _load(asset):
    obj = _asset(asset)
    _require(isinstance(obj, unreal.LevelSequence), 'Choose a Python Pose Library item.')
    text = unreal.EditorAssetLibrary.get_metadata_tag(obj, META)
    _require(text, 'This asset is not a Python Pose Library item. Capture it through this library.')
    d = json.loads(str(text))
    expected = d.pop('checksum', None)
    _require(d.get('schema') == SCHEMA and expected == _digest(d), 'The library schema or checksum is invalid.')
    _require(d.get('kind') in ('Pose', 'Animation') and d.get('category') in CATEGORIES, 'Unsupported library item.')
    return obj, d

def _save(obj, d):
    payload = copy.deepcopy(d)
    payload['checksum'] = _digest(d)
    obj.modify()
    unreal.EditorAssetLibrary.set_metadata_tag(obj, META, _json(payload))
    _require(unreal.EditorAssetLibrary.save_loaded_asset(obj, only_if_is_dirty=False), 'Could not save the library item. Check project write access.')

def get_item(asset):
    obj, d = _load(asset)
    return {k: d.get(k) for k in ('name', 'kind', 'category', 'rig_class', 'thumbnail_asset', 'revision', 'created_utc', 'duration_ticks', 'start_frame', 'end_frame')} | {'path': obj.get_path_name(), 'controls': len(d['controls'])}

def attach_thumbnail(asset, texture_path):
    obj, d = _load(asset)
    texture = unreal.load_asset(str(texture_path))
    _require(isinstance(texture, unreal.Texture2D) and texture.get_path_name().startswith('/Game/'), 'Choose a project Texture2D thumbnail asset.')
    d['thumbnail_asset'] = texture.get_path_name()
    _save(obj, d)
    return get_item(obj)

def list_items(category=None, kind=None, search=''):
    root = get_library_root()
    if not unreal.EditorAssetLibrary.does_directory_exist(root): return []
    found = {}
    for path in unreal.EditorAssetLibrary.list_assets(root, recursive=True, include_folder=False):
        obj = unreal.load_asset(path)
        if not isinstance(obj, unreal.LevelSequence): continue
        if not unreal.EditorAssetLibrary.get_metadata_tag(obj, META): continue
        try: item = get_item(obj)
        except (PoseLibraryError, ValueError, KeyError): continue
        if category and item['category'] != category: continue
        if kind and kind not in ('All', 'All items') and item['kind'] != kind: continue
        if str(search).lower() not in item['name'].lower(): continue
        key = (item['name'], item['kind'], item['category'], item['rig_class'])
        if key not in found or int(item['revision']) > int(found[key]['revision']): found[key] = item
    return sorted(found.values(), key=lambda x: (x['category'], x['kind'], x['name'].lower(), x['rig_class']))

def focused_rigs():
    try: return W.focused_rigs()
    except W.WorldSpaceMotionError as exc: raise PoseLibraryError(str(exc)) from exc

def _key(name): return W._key(name)
def _kind(rig, name):
    raw = str(rig.get_hierarchy().get_control_settings(_key(name)).control_type).lower().replace('_', '')
    for kind in ('transformnoscale', 'eulertransform', 'transform', 'vector2d', 'position', 'rotator', 'scalefloat', 'scale', 'integer', 'float', 'bool'):
        if kind in raw: return kind
    return ''

def _animatable(settings):
    return any(s in str(settings.animation_type).lower().replace('_', '') for s in ('animationcontrol', 'animationchannel'))

def _hand_names():
    names = []
    for digit in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        names += ['%s_%02d_r_ctrl' % (digit, i) for i in range(1, 4)]
        if digit != 'thumb': names.append(digit + '_metacarpal_r_ctrl')
        names.append(digit + '_curl_r_ctrl')
    return names

def capture_control_names(rig, category='Hands', selected_only=False):
    _require(category in CATEGORIES, 'Choose Hands, Faces or Body.')
    _require(rig is not None, 'Choose a live character rig.')
    h = rig.get_hierarchy()
    existing = {str(k.name): k for k in h.get_controls()}
    selected = set(str(n) for n in rig.current_control_selection())
    if category == 'Hands':
        names = _hand_names()
        if any(n not in existing or not _kind(rig, n) for n in names): return []
    else:
        is_face = 'face' in rig.get_class().get_path_name().lower()
        if (category == 'Faces') != is_face: return []
        if category == 'Body' and any(n not in existing for n in _hand_names()): return []
        anchors = {'global_ctrl', 'root_ctrl', 'world_ctrl', 'scene_ctrl', 'global', 'world', 'ctrl_facegui', 'ctrl_face_gui'}
        names = []
        for n, key in existing.items():
            s = h.get_control_settings(key)
            if s.is_transient_control or n.lower().startswith('mha_') or n.lower() in anchors or not _kind(rig, n): continue
            if not _animatable(s) and not ('_curl_' in n and n.endswith('_ctrl')): continue
            if category == 'Faces' and not n.startswith('CTRL_'): continue
            names.append(n)
    return [n for n in names if not selected_only or n in selected]

def _parent(rig, name):
    key = rig.get_hierarchy().get_first_parent(_key(name))
    return [str(key.name), str(key.type)]

def _default_space(rig, name):
    h, key = rig.get_hierarchy(), _key(name)
    weights = list(h.get_parent_weight_array(key))
    if len(weights) <= 1: return True
    for i, weight in enumerate(weights):
        for attr in ('location', 'rotation', 'scale'):
            if abs(float(getattr(weight, attr)) - (1.0 if i == 0 else 0.0)) > 0.00001: return False
    return True

def _absolute_base_blend(section):
    blend = section.get_blend_type()
    return not bool(blend.is_valid) or _enum_name(blend.blend_type)=='ABSOLUTE'
def _context(rig, controls, section_required=False):
    try:
        seq = W._focused()
        actual, track, binding = W._resolve_rig(seq, rig)
    except W.WorldSpaceMotionError as exc: raise PoseLibraryError(str(exc)) from exc
    _require(actual == rig, 'Choose the rig explicitly from the focused sequence.')
    _require(controls, 'This rig has no supported controls in the chosen category or selection.')
    _require(all(_absolute_base_blend(s) for s in track.get_sections()),
             'Use an absolute base Control Rig section. Additive, relative and override animation layers require a validated adapter.')
    _require(not unreal.ControlRigSequencerLibrary.is_layered_control_rig(rig), 'Use a base Control Rig track; animation layers need a validated adapter.')
    for n in controls:
        _require(_kind(rig, n), 'Missing or unsupported control: ' + n)
        _require(_default_space(rig, n), 'Restore ' + n + ' to its default control space first.')
    section = None
    if section_required:
        sections = list(track.get_sections())
        _require(len(sections) == 1, 'Keying and clips require one base Control Rig section.')
        section = sections[0]
        _require(section.is_active() and not section.is_locked(), 'The rig section must be active and unlocked.')
        frame = unreal.LevelSequenceEditorBlueprintLibrary.get_current_time()
        _require((not section.has_start_frame() or frame >= section.get_start_frame()) and
                 (not section.has_end_frame() or frame < section.get_end_frame()), 'Move the playhead inside the active rig section.')
    return seq, track, section

def _vec(v): return [float(v.x), float(v.y), float(v.z)]
def _quat(q): return [float(q.x), float(q.y), float(q.z), float(q.w)]
def _rot(r): return [float(r.roll), float(r.pitch), float(r.yaw)]
def _rotator(v): return unreal.Rotator(pitch=v[1], yaw=v[2], roll=v[0])

def _read_value(rig, name, initial=False):
    h, kind = rig.get_hierarchy(), _kind(rig, name)
    raw = h.get_control_value(_key(name), unreal.RigControlValueType.INITIAL if initial else unreal.RigControlValueType.CURRENT)
    H = unreal.RigHierarchy
    if kind == 'bool': return bool(H.get_int_from_control_value(raw) & 255)
    if kind == 'integer': return int(H.get_int_from_control_value(raw))
    if kind in ('float', 'scalefloat'): return float(H.get_float_from_control_value(raw))
    if kind == 'vector2d':
        v = H.get_vector2d_from_control_value(raw); return [float(v.x), float(v.y)]
    if kind in ('position', 'scale'): return _vec(H.get_vector_from_control_value(raw))
    # The stock GetControlValue getter substitutes the preferred Euler cache.
    # Read actual local control transforms so stale Euler caches never turn a
    # visibly edited hand into a neutral captured pose.
    t = h.get_local_transform(_key(name), initial)
    if kind == 'rotator': return _rot(t.rotation.rotator())
    value = W._transform_data(t)
    if kind == 'transformnoscale': value[7:] = [1.,1.,1.]
    return value

def _value_object(kind, v):
    if kind in ('bool', 'integer', 'float', 'scalefloat'): return v
    if kind == 'vector2d': return unreal.Vector2D(*v)
    if kind in ('position', 'scale'): return unreal.Vector(*v)
    if kind == 'rotator': return _rotator(v)
    if kind == 'eulertransform': return unreal.EulerTransform(location=unreal.Vector(*v[:3]), rotation=unreal.Quat(*v[3:7]).rotator(), scale=unreal.Vector(*v[7:]))
    if kind == 'transformnoscale': return unreal.TransformNoScale(location=unreal.Vector(*v[:3]), rotation=unreal.Quat(*v[3:7]))
    return W._transform(v)

def _make_value(kind, v):
    method = {'bool': 'bool', 'integer': 'int', 'float': 'float', 'scalefloat': 'float',
              'vector2d': 'vector2d', 'position': 'vector', 'scale': 'vector',
              'rotator': 'rotator', 'eulertransform': 'euler_transform',
              'transformnoscale': 'transform_no_scale', 'transform': 'transform'}[kind]
    return getattr(unreal.RigHierarchy, 'make_control_value_from_' + method)(_value_object(kind, v))

def _snapshot_controls(rig, names):
    return {n: {'kind': _kind(rig, n), 'parent': _parent(rig, n), 'value': _read_value(rig, n)} for n in names}

def _raw_controls(rig):
    h = rig.get_hierarchy()
    rows = []
    for key in h.get_controls():
        kind = _kind(rig, str(key.name))
        rot = h.get_control_preferred_rotator(key) if kind in ('eulertransform','transform','transformnoscale','rotator') else None
        raw = _make_value(kind, _read_value(rig,str(key.name))) if rot is not None else h.get_control_value(key)
        rows.append((key, raw, rot))
    return rows

def _restore_raw(rig, values):
    h = rig.get_hierarchy()
    for key, raw, preferred in values:
        h.set_control_value(key, raw)
        if preferred is not None: h.set_control_preferred_rotator(key, preferred)

def _slerp(a, b, strength):
    dot = sum(x*y for x, y in zip(a, b))
    if dot < 0: b = [-x for x in b]; dot = -dot
    if dot > .9995:
        out = [x + (y-x)*strength for x,y in zip(a,b)]
    else:
        theta = math.acos(max(-1., min(1., dot))); s = math.sin(theta)
        out = [(math.sin((1-strength)*theta)*x + math.sin(strength*theta)*y)/s for x,y in zip(a,b)]
    norm = math.sqrt(sum(x*x for x in out))
    return [x/norm for x in out]

def _blend(kind, a, b, strength, rotation_only=False):
    if strength <= 0: return copy.deepcopy(a)
    if kind in ('bool', 'integer'): return b if strength >= 1 else a
    if kind in ('float', 'scalefloat'): return a + (b-a)*strength
    if kind in ('eulertransform', 'transform', 'transformnoscale'):
        result = [x+(y-x)*strength for x,y in zip(a,b)]
        result[3:7] = _slerp(a[3:7], b[3:7], strength)
        if rotation_only: result[:3], result[7:] = a[:3], a[7:]
        return result
    if kind == 'rotator':
        return _rot(unreal.Quat(*_slerp(_quat(_rotator(a).quaternion()), _quat(_rotator(b).quaternion()), strength)).rotator())
    return [x+(y-x)*strength for x,y in zip(a,b)]

def is_publishing(): return _PUBLISHING


def _publish_physical(seq, rig):
    global _PUBLISHING
    _require(not _PUBLISHING, 'A pose evaluation is already in progress. Try this action again.')
    _PUBLISHING = True
    try:
        return _publish_physical_impl(seq, rig)
    finally:
        _PUBLISHING = False


def _publish_physical_impl(seq, rig):
    """Publish a no-key hierarchy pose through stock Sequencer's mesh evaluator.

    The shipped world-transform getter refreshes the bound skeletal component,
    but first evaluates Sequencer. Hold the rig's authored controls by masking
    their curves only during that synchronous read. Restore the exact original
    masks, flush deferred Sequencer evaluation at the unchanged local time, and
    restore every rig's raw values. No channel key/default or setting is edited.
    """
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    position = editor.get_local_position(W.TICKS)
    _, track, _ = W._resolve_rig(seq, rig)
    sections = list(track.get_sections())
    _require(len(sections) == 1,
             'Pose preview and Apply require one active, unlocked base Control Rig section.')
    section = sections[0]
    authored = [(other, _raw_controls(other)) for other in focused_rigs()]
    controls = list(rig.get_hierarchy().get_controls())
    _require(controls, 'The rig has no controls to evaluate.')
    enabled = [str(k.name) for k in controls
               if unreal.ControlRigSequencerLibrary.get_controls_mask(section, k.name)]
    try:
        if enabled: unreal.ControlRigSequencerLibrary.set_controls_mask(section, enabled, False)
        W._refresh_physical(rig, [str(controls[0].name)])
    finally:
        try:
            if enabled: unreal.ControlRigSequencerLibrary.set_controls_mask(section, enabled, True)
        finally:
            try:
                # The unchanged local time calls ForceEvaluate, clearing pending
                # evaluation. force_update would queue another evaluation.
                editor.set_local_position(position, W.TICKS)
            finally:
                for other, raw in authored: _restore_raw(other, raw)
                current = next(raw for other, raw in authored if other == rig)
                try:
                    rig.execute('Forwards Solve')
                finally:
                    _restore_raw(rig, current)
                    unreal.EditorLevelLibrary.editor_invalidate_viewports()


def _write_values(seq, rig, records, values, undo=False):
    """Hierarchy writes bypass Auto Key; stock mesh publish sends no key notice."""
    h = rig.get_hierarchy()
    for n in sorted(records, key=lambda n: records[n]['kind'] not in ('bool', 'integer')):
        kind, v = records[n]['kind'], values[n]
        h.set_control_value(_key(n), _make_value(kind, v), setup_undo=undo)
        if kind in ('eulertransform','transform','transformnoscale'):
            h.set_control_preferred_rotator(_key(n), unreal.Quat(*v[3:7]).rotator())
        elif kind == 'rotator': h.set_control_preferred_rotator(_key(n), _rotator(v))
    _publish_physical(seq, rig)

def _new_record(rig, name, category, kind, controls):
    name = str(name).strip() or ('New Pose' if kind == 'Pose' else 'New Animation')
    base = re.sub(r'[^A-Za-z0-9_]', '_', name).strip('_') or 'Item'
    folder = get_library_root() + '/' + category
    prefix = ('Pose_' if kind == 'Pose' else 'Clip_') + base + '_R'
    existing = unreal.EditorAssetLibrary.list_assets(folder, recursive=False, include_folder=False) if unreal.EditorAssetLibrary.does_directory_exist(folder) else []
    revisions = [int(m.group(1)) for p in existing if (m := re.search(re.escape(prefix) + r'(\d+)(?:\.|$)', p.rsplit('/', 1)[-1]))]
    rev = max(revisions, default=0) + 1
    while unreal.EditorAssetLibrary.does_asset_exist(folder + '/' + prefix + '%02d' % rev): rev += 1
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(prefix + '%02d' % rev, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    _require(asset is not None, 'Could not create a library revision in ' + folder)
    return asset, {'schema': SCHEMA, 'kind': kind, 'name': name, 'category': category,
                   'rig_class': rig.get_class().get_path_name(), 'controls': controls,
                   'created_utc': datetime.now(timezone.utc).isoformat(), 'revision': rev,
                   'thumbnail_asset': '', 'source_sequence': W._focused().get_path_name()}

def capture_pose(rig, name, category='Hands', selected_only=False):
    _require(not is_preview_active(), 'Apply or Cancel the active preview before capturing.')
    names = capture_control_names(rig, category, selected_only)
    _context(rig, names)
    records = _snapshot_controls(rig, names)
    asset, data = _new_record(rig, name, category, 'Pose', records)
    _save(asset, data)
    _status('Saved pose revision %d: %d controls.' % (data['revision'], len(records)))
    return asset

def _validate(rig, asset, section_required=False):
    obj, d = _load(asset)
    _require(rig.get_class().get_path_name() == d['rig_class'], 'The source and target rig classes differ. Choose a matching rig.')
    allowed = set(capture_control_names(rig, d['category']))
    names = list(d['controls'])
    seq, track, section = _context(rig, names, section_required)
    for n, saved in d['controls'].items():
        _require(n in allowed and saved['kind'] == _kind(rig, n) and saved['parent'] == _parent(rig, n),
                 'Control profile mismatch: ' + n + '. Nothing has been changed.')
    return obj, d, seq, track, section

def check_compatibility(rig, asset):
    try:
        _, d, _, _, _ = _validate(rig, asset)
        return _status('Compatible: %d controls with matching rig class, types and parents.' % len(d['controls']))
    except Exception as exc:
        global _LAST_STATUS
        _LAST_STATUS = str(exc)
        return {'success': False, 'message': _LAST_STATUS}

def is_preview_active(): return _PREVIEW is not None

def _preview_valid(p):
    try: return W._focused() == p['sequence'] and W._get_tick() == p['tick'] and p['rig'] in focused_rigs()
    except Exception: return False

def _restore_preview(p):
    if _preview_valid(p):
        _restore_raw(p['rig'], p['all_baseline'])
        _publish_physical(p['sequence'], p['rig'])
    else:
        unreal.LevelSequenceEditorBlueprintLibrary.refresh_current_level_sequence()

def begin_preview(rig, asset):
    global _PREVIEW
    _require(not _PUBLISHING, 'A pose evaluation is already in progress. Try this action again.')
    if is_preview_active(): cancel_preview()
    obj, d, seq, track, _ = _validate(rig, asset, True)
    _require(d['kind'] == 'Pose', 'Choose a Pose item for preview.')
    _PREVIEW = {'rig': rig, 'sequence': seq, 'track': track, 'tick': W._get_tick(),
                'data': d, 'asset': obj, 'strength': 1., 'baseline': _snapshot_controls(rig, d['controls']),
                'all_baseline': _raw_controls(rig), 'curve_baseline': W._snapshot(seq)}
    return set_preview_strength(1.)

def _desired(p, strength):
    values = {}
    for n, record in p['data']['controls'].items():
        kind = record['kind']
        s = 0. if 'fk_ik_switch' in n and strength < 1. else strength
        values[n] = _blend(kind, p['baseline'][n]['value'], record['value'], s, p['data']['category'] == 'Hands')
    return values

def set_preview_strength(strength):
    global _PREVIEW
    _require(not _PUBLISHING, 'A pose evaluation is already in progress. Try this action again.')
    _require(_PREVIEW is not None, 'Select Preview first.')
    p = _PREVIEW
    if not _preview_valid(p):
        cancel_preview()
        raise PoseLibraryError('Preview ended because the sequence, playhead or rig changed. Preview the pose again.')
    _require(math.isfinite(float(strength)), 'Strength must be finite.')
    strength = max(0., min(1., float(strength)))
    try:
        _context(p['rig'], p['data']['controls'], True)
        _restore_raw(p['rig'], p['all_baseline'])
        if strength == 0.: _restore_preview(p)
        else: _write_values(p['sequence'], p['rig'], p['data']['controls'], _desired(p, strength))
        _require(W._fingerprint(W._snapshot(p['sequence'])) == W._fingerprint(p['curve_baseline']),
                 'A preview unexpectedly changed animation keys. The operation was restored.')
        p['strength'] = strength
    except Exception:
        _restore_snapshot(p['curve_baseline'])
        _restore_preview(p)
        _PREVIEW = None
        raise
    return _status('Preview %d%%: %d controls; no keys.' % (round(strength*100), len(p['data']['controls'])))

def cancel_preview():
    global _PREVIEW
    _require(not _PUBLISHING, 'A pose evaluation is already in progress. Try this action again.')
    p, _PREVIEW = _PREVIEW, None
    if p: _restore_preview(p)
    return _status('Preview cancelled. Controls restored; no keys were written.')

def _channel_name_control(text, names):
    for n in names:
        if text == n or text.startswith(n + '.'): return n
    return None

def _wanted_channel(text, names, category):
    return _channel_name_control(text, names) is not None and (category != 'Hands' or '.Rotation.' in text)

def _parse_exported_axis_mask(text):
    line = re.search(r'(?m)^\s*TransformMask\s*=\s*(.*)$', text)
    if not line: return None
    value = line.group(1).strip()
    if value == '()': return 0
    match = re.fullmatch(r'\(\s*Mask\s*=\s*(\d+)\s*\)',value)
    _require(match is not None,'This section uses an unsupported transform-mask format. Nothing was changed.')
    return int(match.group(1))

def _section_axis_mask(section):
    """Read protected native state through Unreal's stock read-only text exporter.

    The exporter omits values identical to the CDO. Read that CDO explicitly
    when omitted; never assume that a section's disabled axes are enabled.
    """
    exporter = getattr(unreal,'ObjectExporterT3D',None)
    _require(exporter is not None,'This Unreal build cannot inspect section axes through Python. No animation was changed.')
    base = os.environ.get('QUICKWIDGET_CACHE_ROOT')
    if not base:
        base = str(Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.cache')))/'QuickWidgetTools')
    folder = Path(base)/'PoseLibrary'/'MaskReads'
    folder.mkdir(parents=True,exist_ok=True)
    def read(obj):
        filename = folder/(uuid.uuid4().hex+'.t3d')
        try:
            task=unreal.AssetExportTask()
            task.object=obj;task.exporter=exporter();task.filename=str(filename)
            task.automated=True;task.prompt=False;task.replace_identical=True
            _require(unreal.Exporter.run_asset_export_task(task) and filename.is_file(),
                     'Could not inspect the Control Rig section axis mask. No animation was changed.')
            return _parse_exported_axis_mask(filename.read_text(encoding='utf8',errors='strict'))
        finally:
            if filename.exists(): filename.unlink()
    value = read(section)
    if value is None: value=read(unreal.get_default_object(section.get_class()))
    _require(value is not None,'The section axis mask could not be validated. Nothing was changed.')
    return value
def _channel_map(section, names, category, require_controls=True, rig=None):
    mask = _section_axis_mask(section)
    channels = {}
    for ch in section.get_all_channels():
        text = str(ch.channel_name)
        if not _wanted_channel(text, names, category): continue
        _require(text not in channels, 'Duplicate channel: ' + text)
        _require(any(t in ch.get_class().get_name() for t in ('Float', 'Double', 'Bool', 'Integer', 'Byte')), 'Unsupported curve: ' + text)
        control = _channel_name_control(text, names)
        _require(unreal.ControlRigSequencerLibrary.get_controls_mask(section, control), 'The rig section masks ' + control + '. Enable it before keying or pasting.')
        parts = text.split('.')
        axes = {'X':0,'Y':1,'Z':2,'Roll':0,'Pitch':1,'Yaw':2}
        axis = axes.get(parts[-1])
        if axis is not None:
            group = parts[-2].lower() if len(parts)>=3 else ''
            shift = {'location':0,'translation':0,'rotation':3,'scale':6}.get(group)
            if shift is None and rig is not None:
                kind = _kind(rig,control)
                shift = {'vector2d':0,'position':0,'rotator':3,'scale':6}.get(kind)
            if shift is not None:
                _require(mask & (1 << (shift+axis)), 'The rig section disables a required axis: '+text)
        channels[text] = ch
    _require(channels, 'No supported channels for this category in the rig section.')
    if require_controls:
        found = {_channel_name_control(c, names) for c in channels}
        for n in names:
            if n in found: continue
            _require(rig is not None and not _animatable(rig.get_hierarchy().get_control_settings(_key(n)))
                     and _near_value(_read_value(rig,n), _read_value(rig,n,True)),
                     'Missing/key-disabled control or nondefault proxy: ' + n + '. Bake its result into the driven controls first.')
    return channels

def _near_value(a,b,tolerance=.00001):
    if isinstance(a, list): return len(a)==len(b) and all(_near_value(x,y,tolerance) for x,y in zip(a,b))
    if isinstance(a, bool): return a == b
    return abs(float(a)-float(b)) <= tolerance

def _pose_channel_value(name, records, values):
    control = _channel_name_control(name, records)
    kind, v = records[control]['kind'], values[control]
    suffix = name[len(control):].strip('.').split('.')
    if not suffix or suffix == ['']: return v
    axes = {'X':0,'Y':1,'Z':2,'Roll':0,'Pitch':1,'Yaw':2}
    index = axes.get(suffix[-1])
    _require(index is not None, 'Unsupported pose channel: ' + name)
    if kind in ('eulertransform','transform','transformnoscale'):
        group = suffix[-2].lower() if len(suffix)>1 else ''
        if group in ('location','translation'): return v[index]
        if group == 'rotation': return _rot(unreal.Quat(*v[3:7]).rotator())[index]
        if group == 'scale': return v[7+index]
        raise PoseLibraryError('Unsupported transform channel: ' + name)
    return v[index]

def _key_time(k): return Fraction(int(k['time'][0])) + Fraction(str(k['time'][1]))

def _restore_attributes(ch, records, predicate=lambda row: True):
    by_time = {_key_time(r): r for r in records if predicate(r)}
    for key in ch.get_keys():
        t = key.get_time(time_unit=W.TICKS)
        tick = Fraction(int(t.frame_number.value)) + Fraction(str(float(t.sub_frame)))
        row = by_time.get(tick)
        if row:
            for attr, value in row['attrs'].items():
                if hasattr(key, 'set_'+attr): getattr(key, 'set_'+attr)(_decode(value))

def _restore_channel(ch, row):
    """Typed native scripting signatures differ for numeric and discrete keys."""
    numeric = any(s in ch.get_class().get_name() for s in ('Float','Double'))
    for key in list(ch.get_keys()): ch.remove_key(key)
    if row['has_default']: ch.set_default(row['default'])
    elif hasattr(ch,'remove_default'): ch.remove_default()
    created = []
    for data in row['keys']:
        if numeric:
            key = ch.add_key(unreal.FrameNumber(data['time'][0]),data['value'],sub_frame=data['time'][1],time_unit=W.TICKS)
        else:
            _require(data['time'][1]==0.,'Discrete keys cannot use fractional ticks.')
            key = ch.add_key(unreal.FrameNumber(data['time'][0]),data['value'],time_unit=W.TICKS)
        created.append((key,data))
    for key,data in created:
        for attr,value in data['attrs'].items():
            if hasattr(key,'set_'+attr): getattr(key,'set_'+attr)(_decode(value))

def _fresh_snapshot_handles(before):
    # Stock mask restoration rebuilds proxies. Rebind every channel by its
    # stable section/index/name identity before any default/key restoration.
    current = W._snapshot(before['sequence'])
    _require(before['channels'].keys()==current['channels'].keys(),
             'Cannot restore after the channel layout changed. Reload the unchanged source.')
    return dict(before, channels={key:dict(entry,object=current['channels'][key]['object'])
                                  for key,entry in before['channels'].items()})


def _restore_defaults(before):
    W._restore_channel_defaults(_fresh_snapshot_handles(before))


def _restore_snapshot(before):
    before = _fresh_snapshot_handles(before)
    for entry in before['sections'].values():
        section,row=entry['object'],entry['record']
        section.modify();section.set_start_frame_bounded(row['has_start']);section.set_end_frame_bounded(row['has_end'])
        if row['has_start']:section.set_start_frame(row['start'])
        if row['has_end']:section.set_end_frame(row['end'])
        section.set_is_active(row['active']);section.set_is_locked(row['locked'])
    for entry in before['channels'].values():
        if W._digest(W._channel_record(entry['object']))!=W._digest(entry['record']):_restore_channel(entry['object'],entry['record'])
    _restore_defaults(before)
    W._ed().force_update()
    _require(W._fingerprint(before)==W._fingerprint(W._snapshot(before['sequence'])),
             'Rollback failed. Reload the unchanged animation sequence before saving.')

def _assert_exact_scope(before, after, changed, allowed_inside=None):
    _require(before['sections'].keys() == after['sections'].keys(), 'Unexpected section changes; operation rolled back.')
    for path in before['sections']:
        _require(before['sections'][path]['record'] == after['sections'][path]['record'], 'Section bounds/states changed; operation rolled back.')
    _require(before['channels'].keys() == after['channels'].keys(), 'Unexpected channel structure changes; operation rolled back.')
    for key, entry in before['channels'].items():
        a, b = entry['record'], after['channels'][key]['record']
        if key not in changed:
            _require(W._digest(a) == W._digest(b), 'An unselected channel changed; operation rolled back: ' + a['name'])
        elif allowed_inside:
            outside = lambda row: not allowed_inside(_key_time(row))
            _require(a['has_default'] == b['has_default'] and a['default'] == b['default'] and
                     W._digest([r for r in a['keys'] if outside(r)]) == W._digest([r for r in b['keys'] if outside(r)]),
                     'Keys/defaults outside the requested frame changed; operation rolled back: ' + a['name'])

def apply_preview(key=False):
    global _PREVIEW
    _require(not _PUBLISHING, 'A pose evaluation is already in progress. Try this action again.')
    _require(_PREVIEW is not None and _preview_valid(_PREVIEW), 'Preview this pose again before applying.')
    p = _PREVIEW
    _, d, seq, track, section = _validate(p['rig'], p['asset'], bool(key))
    values = _desired(p, p['strength'])
    channels = _channel_map(section, d['controls'], d['category'], rig=p['rig']) if key else {}
    if key:
        for n, record in d['controls'].items():
            if not _animatable(p['rig'].get_hierarchy().get_control_settings(_key(n))):
                _require(_near_value(values[n], _read_value(p['rig'],n,True)), 'Nondefault proxy ' + n + ' cannot be keyed. Bake its driven controls first.')
    _restore_preview(p)
    before = W._snapshot(seq)
    tick = Fraction(p['tick'][0]) + Fraction(str(p['tick'][1]))
    _require(tick.denominator == 1 or not key, 'Move to a whole tick before keying.')
    changed = {k for k,e in before['channels'].items() if e['section']==section and e['record']['name'] in channels}
    try:
        with unreal.ScopedEditorTransaction('Apply and key library pose' if key else 'Apply library pose'):
            p['rig'].modify(); p['rig'].get_hierarchy().modify()
            if key: seq.modify(); track.modify(); section.modify()
            _write_values(seq,p['rig'],d['controls'],values,undo=True)
            if key:
                # Stock mask restoration rebuilds scripting channel handles.
                channels = _channel_map(section, d['controls'], d['category'], rig=p['rig'])
                for name,ch in channels.items():
                    value = _pose_channel_value(name,d['controls'],values)
                    existing = [k for k in ch.get_keys() if int(k.get_time(time_unit=W.TICKS).frame_number.value)==int(tick)]
                    if existing: existing[0].set_value(value)
                    else: ch.add_key(unreal.FrameNumber(int(tick)),value,time_unit=W.TICKS)
                for name,ch in channels.items():
                    original = next(e['record'] for e in before['channels'].values() if e['section']==section and e['record']['name']==name)
                    _restore_attributes(ch,original['keys'],lambda r: _key_time(r)!=tick)
            _restore_defaults(before)
            _assert_exact_scope(before,W._snapshot(seq),changed, (lambda t: t==tick) if key else None)
    except Exception:
        _restore_snapshot(before); _restore_preview(p); raise
    _PREVIEW = None
    if key: W._evaluate(float(tick))
    return _status('Applied and keyed %d controls at this frame in one Undo action.' % len(d['controls']) if key else
                   'Applied %d controls without keys. Use Apply & Key to retain the pose in animation.' % len(d['controls']))

def apply_pose(rig, asset, strength=1., key=False):
    begin_preview(rig,asset)
    set_preview_strength(strength)
    return apply_preview(key)


def _f32(value):
    value = struct.unpack('f',struct.pack('f',float(value)))[0]
    _require(math.isfinite(value),'A value or tangent exceeds the supported float range.')
    return value

def _native_key_precision(row, channel_type):
    row = copy.deepcopy(row)
    if 'Float' in channel_type and not isinstance(row['value'],bool): row['value'] = _f32(row['value'])
    for attr in ('arrive_tangent','leave_tangent','arrive_tangent_weight','leave_tangent_weight'):
        if attr in row['attrs']: row['attrs'][attr] = _f32(row['attrs'][attr])
    return row
def _enum_name(value):
    if isinstance(value,dict): return value.get('name','')
    text = str(value)
    return text.rsplit('.',1)[-1].split(':')[0].strip('<> ').upper()

def _enum_member(type_name, member):
    return {'__enum__': type_name, 'name': member}

def _boundary(record, tick, channel_type, pre='CONSTANT', post='CONSTANT'):
    keys = sorted(record['keys'], key=_key_time)
    for row in keys:
        if _key_time(row)==tick: return copy.deepcopy(row)
    numeric = 'Float' in channel_type or 'Double' in channel_type
    def constant(value):
        attrs = {}
        if numeric:
            attrs = {'interpolation_mode': _enum_member('RichCurveInterpMode','RCIM_CONSTANT'),
                     'tangent_mode': _enum_member('RichCurveTangentMode','RCTM_USER'),
                     'arrive_tangent': 0., 'leave_tangent': 0.,
                     'tangent_weight_mode': _enum_member('RichCurveTangentWeightMode','RCTWM_WEIGHTED_NONE'),
                     'arrive_tangent_weight': 0., 'leave_tangent_weight': 0.}
        return {'time':[int(tick),0.], 'value':value, 'attrs':attrs}
    if not keys:
        _require(record['has_default'], 'A captured curve has no keys or default value: '+record['name'])
        return constant(record['default'])
    if tick < _key_time(keys[0]):
        _require(not numeric or 'CONSTANT' in _enum_name(pre), 'The Start boundary uses nonconstant extrapolation; bake a boundary key first.')
        return constant(keys[0]['value'])
    if tick > _key_time(keys[-1]):
        _require(not numeric or 'CONSTANT' in _enum_name(post), 'The End boundary uses nonconstant extrapolation; bake a boundary key first.')
        return constant(keys[-1]['value'])
    left = max((r for r in keys if _key_time(r)<tick),key=_key_time)
    right = min((r for r in keys if _key_time(r)>tick),key=_key_time)
    if not numeric: return constant(left['value'])
    mode = _enum_name(left['attrs'].get('interpolation_mode','CONSTANT'))
    if 'CONSTANT' in mode: return constant(left['value'])
    a,b = float(_key_time(left)),float(_key_time(right))
    dt = b-a; u=(float(tick)-a)/dt
    p0,p1 = float(left['value']),float(right['value'])
    if 'LINEAR' in mode:
        row = constant(p0+(p1-p0)*u)
        row['attrs']['interpolation_mode'] = copy.deepcopy(left['attrs']['interpolation_mode'])
        return row
    leave_weight = _enum_name(left['attrs'].get('tangent_weight_mode','NONE'))
    arrive_weight = _enum_name(right['attrs'].get('tangent_weight_mode','NONE'))
    _require(not any(x in leave_weight for x in ('LEAVE','BOTH')) and not any(x in arrive_weight for x in ('ARRIVE','BOTH')),
             'A weighted curve crosses a capture boundary. Add keys at Start and End, then capture again.')
    m0,m1=float(left['attrs'].get('leave_tangent',0)),float(right['attrs'].get('arrive_tangent',0))
    value=(2*u**3-3*u*u+1)*p0+(u**3-2*u*u+u)*dt*m0+(-2*u**3+3*u*u)*p1+(u**3-u*u)*dt*m1
    derivative=((6*u*u-6*u)*p0+(3*u*u-4*u+1)*dt*m0+(-6*u*u+6*u)*p1+(3*u*u-2*u)*dt*m1)/dt
    row=constant(value)
    row['attrs']['interpolation_mode']=copy.deepcopy(left['attrs']['interpolation_mode'])
    row['attrs']['arrive_tangent']=row['attrs']['leave_tangent']=derivative
    return row

def _crop_curve(record, start, end, channel_type, pre='CONSTANT', post='CONSTANT'):
    record=_enum(record)
    rows=[_boundary(record,start,channel_type,pre,post)]
    rows.extend(copy.deepcopy(r) for r in record['keys'] if start<_key_time(r)<end)
    rows.append(_boundary(record,end,channel_type,pre,post))
    source=sorted(record['keys'],key=_key_time)
    if source and end>_key_time(source[-1]):
        for row in rows:
            if _key_time(row)==_key_time(source[-1]) and row['attrs']:
                row['attrs']['interpolation_mode']=_enum_member('RichCurveInterpMode','RCIM_CONSTANT')
                row['attrs']['leave_tangent']=0.
    for row in rows:
        t=_key_time(row)-start
        row['time']=[int(t),float(t-int(t))]
    return {'name':record['name'],'channel_type':channel_type,'keys':[_native_key_precision(r,channel_type) for r in rows]}

def capture_animation(rig,name,category,start_frame,end_frame,selected_only=False):
    _require(not is_preview_active(),'Apply or Cancel the active preview before capturing a clip.')
    names=capture_control_names(rig,category,selected_only)
    seq,track,section=_context(rig,names,True)
    start_frame,end_frame=int(start_frame),int(end_frame)
    _require(end_frame>start_frame and end_frame-start_frame<=1000000,'Animation End must be later than Start. Save a single frame as a pose.')
    _require((not section.has_start_frame() or start_frame>=section.get_start_frame()) and
             (not section.has_end_frame() or end_frame<section.get_end_frame()),'The capture range must fit inside the active rig section.')
    ratio=W._rate(seq.get_tick_resolution())/W._rate(seq.get_display_rate())
    start,end=W._round(start_frame*ratio),W._round(end_frame*ratio)
    _require(end>start,'This range collapses at the sequence tick resolution.')
    channels=_channel_map(section,names,category,rig=rig)
    _require(any(ch.get_keys() for ch in channels.values()),'No keyed curves were found. Save a pose instead.')
    curves={}
    for channel_name,ch in channels.items():
        pre=ch.get_pre_infinity_extrapolation() if hasattr(ch,'get_pre_infinity_extrapolation') else 'CONSTANT'
        post=ch.get_post_infinity_extrapolation() if hasattr(ch,'get_post_infinity_extrapolation') else 'CONSTANT'
        curves[channel_name]=_crop_curve(W._channel_record(ch),start,end,ch.get_class().get_name(),pre,post)
    controls={n:{'kind':_kind(rig,n),'parent':_parent(rig,n)} for n in names}
    asset,data=_new_record(rig,name,category,'Animation',controls)
    data.update(channels=curves,start_frame=start_frame,end_frame=end_frame,duration_ticks=end-start,
                source_tick_rate=[seq.get_tick_resolution().numerator,seq.get_tick_resolution().denominator],
                source_display_rate=[seq.get_display_rate().numerator,seq.get_display_rate().denominator])
    _save(asset,data)
    _status('Saved animation revision %d: %d curves, frames %dâ€“%d.'%(data['revision'],len(curves),start_frame,end_frame))
    return asset

def _retime_key(row, factor, start):
    row=copy.deepcopy(row)
    t=W._round(_key_time(row)*factor)+start
    _require(-(2**31)<=t<2**31,'Pasting would move a key beyond the supported time range.')
    row['time']=[int(t),0.]
    attrs=row['attrs']
    if 'CUBIC' in _enum_name(attrs.get('interpolation_mode','')):
        stretch=float(factor)
        for side in ('arrive','leave'):
            tangent=side+'_tangent'
            weight=side+'_tangent_weight'
            if attrs.get(tangent,0)!=0: attrs[tangent]/=stretch
            elif weight in attrs: attrs[weight]*=stretch
    return row

def prepare_paste(target,saved,start,duration,factor,mode):
    """Pure Maya Insert/Merge/Replace planning; all validation precedes writes."""
    _require(mode in ('Insert','Merge','Replace'),'Choose Insert, Merge or Replace.')
    _require(duration>0,'The clip duration collapses at the destination tick resolution.')
    end=start+duration
    combined={}
    for raw in target['keys']:
        row=copy.deepcopy(raw);t=_key_time(row)
        if mode=='Replace' and start<=t<=end: continue
        if mode=='Insert' and t>=start:
            t+=duration
            _require(-(2**31)<=t<2**31,'Inserting would move a key beyond the supported time range.')
            row['time']=[int(t),float(t-int(t))]
        combined[t]=row
    previous=None
    for raw in saved['keys']:
        row=_native_key_precision(_retime_key(raw,factor,start),saved.get('channel_type',''));t=_key_time(row)
        _require(previous is None or t>previous,'Retiming collapses source keys. Use a finer tick resolution.')
        combined[t]=row;previous=t
    out=copy.deepcopy(target)
    out['keys']=[combined[t] for t in sorted(combined)]
    return out

def apply_animation_clip(rig,asset,mode='Merge'):
    _require(not is_preview_active(),'Apply or Cancel the active preview before pasting a clip.')
    obj,d,seq,track,section=_validate(rig,asset,True)
    _require(d['kind']=='Animation','Choose an Animation item.')
    _require(mode in ('Insert','Merge','Replace'),'Choose Insert, Merge or Replace.')
    channels=_channel_map(section,d['controls'],d['category'],rig=rig)
    _require(d.get('duration_ticks',0)>0,'The saved clip has no valid duration.')
    source_rate=Fraction(*d['source_tick_rate'])
    _require(source_rate>0,'Invalid source tick resolution.')
    factor=W._rate(seq.get_tick_resolution())/source_rate
    tick=W._get_tick()
    _require(tick[1]==0,'Move the playhead to a whole tick before pasting a clip.')
    start=tick[0];duration=W._round(d['duration_ticks']*factor)
    before=W._snapshot(seq);prepared={};changed=set()
    for name,saved in d['channels'].items():
        _require(name in channels and saved['channel_type']==channels[name].get_class().get_name(),'Missing or changed channel: '+name)
        ch=channels[name]
        old=W._channel_record(ch)
        new=prepare_paste(_enum(old),saved,start,duration,factor,mode)
        prepared[name]=new
        changed.update(k for k,e in before['channels'].items() if e['section']==section and e['record']['name']==name)
    max_tick=max(_key_time(k) for v in prepared.values() for k in v['keys'])
    old_end=section.get_end_frame() if section.has_end_frame() else None
    new_end=old_end
    if old_end is not None:
        display_ratio=W._rate(seq.get_display_rate())/W._rate(seq.get_tick_resolution())
        if max_tick>=Fraction(old_end)/display_ratio:
            new_end=math.floor(max_tick*display_ratio)+1
    try:
        with unreal.ScopedEditorTransaction('Apply animation clip: '+mode):
            seq.modify();track.modify();section.modify()
            for name,record in prepared.items(): _restore_channel(channels[name],_decode(record))
            _restore_defaults(before)
            if new_end!=old_end: section.set_end_frame(new_end)
            after=W._snapshot(seq)
            for key,old in before['channels'].items():
                current=after['channels'][key]['record']
                if key in changed:
                    expected=_decode(prepared[old['record']['name']])
                    _require(W._digest(current)==W._digest(expected),'Pasted curve verification failed: '+old['record']['name'])
                else: _require(W._digest(current)==W._digest(old['record']),'Unselected channel changed during paste.')
            for path,entry in before['sections'].items():
                expected=copy.deepcopy(entry['record'])
                if entry['object']==section and new_end!=old_end: expected['end']=new_end
                _require(expected==after['sections'][path]['record'],'Unexpected section state change during paste.')
    except Exception:
        _restore_snapshot(before)
        raise
    W._evaluate(float(start))
    return _status('%s %s at the playhead: %d curves, one Undo action.'%({'Insert':'Inserted','Merge':'Merged','Replace':'Replaced'}[mode],d['name'],len(prepared)),
                   curves=len(prepared),mode=mode,duration_ticks=duration)












