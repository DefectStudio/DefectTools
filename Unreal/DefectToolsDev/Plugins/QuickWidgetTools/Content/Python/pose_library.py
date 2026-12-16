"""Python-only Anim Pose Library controller for its saved QuickWidget panel.

Library data and thumbnail textures are ordinary project assets. No native tool
module, configuration edit or background installer is required.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import math
import os
import re
import time
import traceback
import uuid
import unreal

ASSET_PATH = '/QuickWidgetTools/Misc/PoseLibrary/WBP_Pose_Library'
TILE_COUNT = 9
_STATES = globals().get('_STATES', {})
_BINDINGS = globals().get('_BINDINGS', {})
_THUMBNAIL = globals().get('_THUMBNAIL', {'job': None, 'handle': None})
_CLOSE = globals().get('_CLOSE', {'handle': None})


def _core():
    import pose_library_core
    return pose_library_core


def _publishing():
    return bool(getattr(_core(), 'is_publishing', lambda: False)())


def _instance(widget=None):
    if widget is not None:
        return widget
    bp = unreal.load_asset(ASSET_PATH)
    value = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp) if bp else None
    if value is None:
        raise RuntimeError('Open Anim Pose Library from Anim Tools first.')
    return value


def _field(widget, name):
    value = widget.get_editor_property(name)
    if value is None:
        raise RuntimeError('The saved Pose Library panel is missing ' + name + '. Update the complete tool files.')
    return value


def _state(widget):
    return _STATES.setdefault(widget.get_path_name(), {'category': 'Hands', 'mode': 'Merge',
        'page': 0, 'items': [], 'visible': [], 'selected': None, 'rigs': {},
        'updating': False, 'preview_asset': None, 'range_initialized': False})


def _status(widget, text):
    _field(widget, 'PLStatus').set_text(str(text))


def _result_message(value, default):
    if isinstance(value, dict):
        return str(value.get('message') or value.get('status') or default)
    return str(value) if value else default


def _asset(path):
    value = unreal.load_asset(path) if isinstance(path, str) else path
    if value is None:
        raise RuntimeError('The selected library asset is unavailable. Refresh after syncing the project.')
    return value


def _selected(widget):
    value = _state(widget).get('selected')
    if not value:
        raise RuntimeError('Select a pose or animation image first.')
    return value


def _rig(widget):
    label = str(_field(widget, 'PLRig').get_selected_option())
    path = _state(widget)['rigs'].get(label)
    value = unreal.find_object(None, path) if path else None
    if value is None:
        raise RuntimeError('Choose the intended Character / Rig from the focused sequence.')
    return value


def _strength(widget):
    return max(0.0, min(1.0, float(_field(widget, 'PLStrength').get_value())))


def _cancel_live_preview(widget=None):
    if _core().is_preview_active():
        _core().cancel_preview()
    if widget is not None:
        _state(widget)['preview_asset'] = None


def _set_label(widget, name, text):
    _field(widget, name + 'Label').set_text(text)


def _refresh_targets(widget):
    state = _state(widget)
    previous = str(_field(widget, 'PLRig').get_selected_option())
    options = {}
    try:
        rigs = _core().focused_rigs()
    except Exception as exc:
        rigs = []
        _status(widget, str(exc) + ' Open a paused sequence and click Refresh.')
    for rig in rigs:
        try:
            if not _core().capture_control_names(rig, state['category']):
                continue
            path = rig.get_path_name()
            sequence = unreal.LevelSequenceEditorBlueprintLibrary.get_focused_level_sequence()
            if sequence is not None:
                import world_space_motion_widget_setup as widgets
                label = widgets._rig_label(sequence, rig)
            else:
                label = path.rsplit(':', 1)[-1]
            if label in options:
                label = path
            options[label] = path
        except Exception:
            continue
    state['rigs'] = options
    combo = _field(widget, 'PLRig')
    combo.clear_options()
    combo.add_option('Choose character / rig...')
    for label in sorted(options):
        combo.add_option(label)
    combo.set_selected_option(previous if previous in options else 'Choose character / rig...')


def _details(widget):
    state = _state(widget)
    item = state.get('selected')
    is_pose = bool(item and item.get('kind') == 'Pose')
    is_clip = bool(item and item.get('kind') == 'Animation')
    compatible = False
    if item:
        text = str(item.get('name', '')) + '\n' + str(item.get('kind', '')) + ' / ' + str(item.get('category', ''))
        text += '\nRevision ' + str(item.get('revision', 1)) + '\n' + str(item.get('rig_class', ''))
        _field(widget, 'PLSelected').set_text(text)
        try:
            result = _core().check_compatibility(_rig(widget), _asset(item['path']))
            compatible = bool(result.get('success'))
            message = _result_message(result, 'Compatible.' if compatible else 'The selected rig is incompatible.')
        except Exception as exc:
            message = str(exc)
        _field(widget, 'PLCompatibility').set_text(message)
    else:
        _field(widget, 'PLSelected').set_text('Select an item.')
        _field(widget, 'PLCompatibility').set_text('')
    for name in ('PLPreview', 'PLApplyPose', 'PLApplyKey'):
        _field(widget, name).set_is_enabled(is_pose and compatible)
    _field(widget, 'PLStrength').set_is_enabled(is_pose)
    _field(widget, 'PLCancel').set_is_enabled(_core().is_preview_active())
    for name, mode in [('PLInsert', 'Insert'), ('PLMerge', 'Merge'), ('PLReplace', 'Replace')]:
        _field(widget, name).set_is_enabled(is_clip)
        _set_label(widget, name, ('● ' if state['mode'] == mode else '○ ') + mode)
    _field(widget, 'PLApplyAnimation').set_is_enabled(is_clip and compatible)
    _field(widget, 'PLRetake').set_is_enabled(bool(item) and _THUMBNAIL.get('job') is None)
    for name, category in [('PLHands', 'Hands'), ('PLFaces', 'Faces'), ('PLBody', 'Body')]:
        _set_label(widget, name, ('● ' if state['category'] == category else '○ ') + category)
    kind = str(_field(widget, 'PLKind').get_selected_option())
    _field(widget, 'PLRangeRow').set_visibility(unreal.SlateVisibility.VISIBLE if kind == 'Animation' else unreal.SlateVisibility.COLLAPSED)
    _field(widget, 'PLStrengthText').set_text('Strength ' + str(round(_strength(widget) * 100)) + '%')


def _browser(widget, keep_page=True):
    state = _state(widget)
    selected_path = state['selected'].get('path') if state.get('selected') else None
    kind_text = str(_field(widget, 'PLTypeFilter').get_selected_option())
    kind = {'Poses': 'Pose', 'Animation': 'Animation'}.get(kind_text)
    items = _core().list_items(category=state['category'], kind=kind,
                               search=str(_field(widget, 'PLSearch').get_text()))
    state['items'] = items
    pages = max(1, int(math.ceil(len(items) / TILE_COUNT)))
    state['page'] = min(max(0, state['page'] if keep_page else 0), pages - 1)
    state['visible'] = items[state['page'] * TILE_COUNT:(state['page'] + 1) * TILE_COUNT]
    for index in range(TILE_COUNT):
        tile = _field(widget, 'PLTile' + str(index))
        tile.set_visibility(unreal.SlateVisibility.VISIBLE if index < len(state['visible']) else unreal.SlateVisibility.HIDDEN)
        if index >= len(state['visible']):
            continue
        item = state['visible'][index]
        label = str(item.get('name', 'Untitled')) + '\n' + str(item.get('kind', ''))
        if item.get('path') == selected_path:
            label = '● ' + label
        _field(widget, 'PLTileLabel' + str(index)).set_text(label)
        tile.set_tool_tip_text(str(item.get('path', '')))
        image = _field(widget, 'PLTileImage' + str(index))
        texture = unreal.load_asset(item.get('thumbnail_asset', '')) if item.get('thumbnail_asset') else None
        if isinstance(texture, unreal.Texture2D):
            image.set_brush_from_texture(texture, False)
            image.set_opacity(1.0)
        else:
            image.set_brush_from_texture(None, False)
            image.set_opacity(0.08)
    _field(widget, 'PLPage').set_text('Page ' + str(state['page'] + 1) + ' / ' + str(pages) + ' · ' + str(len(items)) + ' items')
    _field(widget, 'PLPrevious').set_is_enabled(state['page'] > 0)
    _field(widget, 'PLNext').set_is_enabled(state['page'] + 1 < pages)
    if selected_path:
        state['selected'] = next((item for item in items if item['path'] == selected_path), None)
    _details(widget)


def refresh(widget=None):
    widget = _instance(widget)
    state = _state(widget)
    if state['updating'] or _publishing():
        return widget
    state['updating'] = True
    try:
        project = unreal.Paths.get_base_filename(unreal.Paths.get_project_file_path())
        _field(widget, 'PLProject').set_text(project)
        _field(widget, 'PLLibraryRoot').set_text(_core().get_library_root())
        _refresh_targets(widget)
        if not state['range_initialized']:
            seq = unreal.LevelSequenceEditorBlueprintLibrary.get_focused_level_sequence()
            if seq is not None:
                _field(widget, 'PLStart').set_text(str(seq.get_playback_start()))
                _field(widget, 'PLEnd').set_text(str(seq.get_playback_end() - 1))
                state['range_initialized'] = True
        _browser(widget)
    finally:
        state['updating'] = False
    return widget


def _action(function, message=None):
    widget = _instance()
    state = _state(widget)
    if _publishing() or state.get('acting') or _THUMBNAIL.get('importing'):
        return {'success': False, 'message': 'A pose operation is finishing. Try this action again.'}
    state['acting'] = True
    try:
        result = function(widget)
        if message:
            _status(widget, _result_message(result, message))
        _details(widget)
        return result
    except Exception as exc:
        _status(widget, str(exc))
        unreal.log_warning('[AnimPoseLibrary] ' + str(exc))
        return {'success': False, 'message': str(exc)}
    finally:
        state['acting'] = False


def select_tile(index):
    def run(widget):
        state = _state(widget)
        if index >= len(state['visible']):
            return
        item = state['visible'][index]
        previous = state.get('selected')
        if previous is None or previous.get('path') != item['path']:
            _cancel_live_preview(widget)
        state['selected'] = item
        _browser(widget)
    return _action(run)


def _choose_category(category):
    def run(widget):
        _cancel_live_preview(widget)
        state = _state(widget)
        state.update(category=category, page=0, selected=None)
        refresh(widget)
    return _action(run)


def choose_hands(): return _choose_category('Hands')
def choose_faces(): return _choose_category('Faces')
def choose_body(): return _choose_category('Body')


def _page(delta):
    def run(widget):
        _state(widget)['page'] += delta
        _browser(widget)
    return _action(run)


def previous_page(): return _page(-1)
def next_page(): return _page(1)


def set_library_root():
    def run(widget):
        _cancel_live_preview(widget)
        _core().set_library_root(str(_field(widget, 'PLLibraryRoot').get_text()))
        _state(widget).update(selected=None, page=0)
        refresh(widget)
        return {'message': 'Shared library folder saved in the project settings asset.'}
    return _action(run, 'Library folder updated.')


def preview():
    def run(widget):
        item = _selected(widget)
        result = _core().begin_preview(_rig(widget), _asset(item['path']))
        _state(widget)['preview_asset'] = item['path']
        _core().set_preview_strength(_strength(widget))
        return result
    return _action(run, 'Preview active. Strength blends from the original pose; Cancel restores it.')


def cancel_preview():
    def run(widget):
        result = _core().cancel_preview()
        _state(widget)['preview_asset'] = None
        return result
    return _action(run, 'Preview cancelled; original values restored.')


def _apply_pose(key):
    def run(widget):
        item = _selected(widget)
        if _core().is_preview_active() and _state(widget).get('preview_asset') == item['path']:
            result = _core().apply_preview(key=key)
        else:
            result = _core().apply_pose(_rig(widget), _asset(item['path']), strength=_strength(widget), key=key)
        _state(widget)['preview_asset'] = None
        return result
    return _action(run, 'Pose applied and keyed.' if key else 'Pose applied without keys.')


def apply_pose(): return _apply_pose(False)
def apply_and_key(): return _apply_pose(True)


def _choose_mode(mode):
    return _action(lambda widget: _state(widget).update(mode=mode))


def choose_insert(): return _choose_mode('Insert')
def choose_merge(): return _choose_mode('Merge')
def choose_replace(): return _choose_mode('Replace')


def apply_animation():
    return _action(lambda widget: _core().apply_animation_clip(
        _rig(widget), _asset(_selected(widget)['path']), mode=_state(widget)['mode']), 'Animation applied. Save the sequence when ready.')


def _cache_root():
    override = os.environ.get('QW_POSE_CACHE_ROOT')
    if override:
        return Path(override).expanduser().resolve()
    shared = os.environ.get('QUICKWIDGET_CACHE_ROOT')
    if shared:
        return Path(shared).expanduser().resolve() / 'PoseLibrary'
    return Path(os.environ.get('LOCALAPPDATA') or str(Path.home() / '.cache')) / 'QuickWidgetTools' / 'PoseLibrary'


def capture_thumbnail(asset, widget=None):
    """Capture a viewport image, then import its pixels into a shared Texture2D asset."""
    widget = _instance(widget)
    if _THUMBNAIL.get('job') is not None:
        raise RuntimeError('A thumbnail capture is already running. Wait for it to finish.')
    asset = _asset(asset)
    destination = _cache_root() / 'Thumbnails'
    destination.mkdir(parents=True, exist_ok=True)
    filename = destination / ('PoseLibrary_' + uuid.uuid4().hex + '.png')
    task = unreal.AutomationLibrary.take_high_res_screenshot(512, 512, str(filename))
    if task is None or not task.is_valid_task():
        raise RuntimeError('Item saved. Thumbnail capture needs a rendered level viewport. Frame the viewport and click Retake Thumbnail.')
    _THUMBNAIL['job'] = {'task': task, 'filename': filename, 'asset': asset.get_path_name(),
                         'widget': widget.get_path_name(), 'started': time.monotonic()}
    _status(widget, 'Item saved. Capturing viewport thumbnail...')
    if _THUMBNAIL.get('handle') is None:
        _THUMBNAIL['handle'] = unreal.register_slate_post_tick_callback(_thumbnail_tick)
    return {'success': True, 'message': 'Thumbnail capture started.'}


def _import_thumbnail(job):
    asset = _asset(job['asset'])
    item = _core().get_item(asset)
    root = str(item['path']).rsplit('/', 2)[0]
    suffix = hashlib.sha256(asset.get_path_name().encode('utf-8')).hexdigest()[:8]
    safe_name = re.sub('[^A-Za-z0-9_]', '_', asset.get_name())[:48]
    name = 'T_PL_' + safe_name + '_' + suffix
    task = unreal.AssetImportTask()
    task.set_editor_property('automated', True)
    task.set_editor_property('async_', False)
    task.set_editor_property('filename', str(job['filename']))
    task.set_editor_property('destination_path', root + '/Thumbnails')
    task.set_editor_property('destination_name', name)
    task.set_editor_property('replace_existing', True)
    task.set_editor_property('save', False)
    task.set_editor_property('factory', unreal.TextureFactory())
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    if not task.is_async_import_complete():
        raise RuntimeError('The thumbnail import has not completed. The pose/clip stays saved; try Retake Thumbnail.')
    values = list(task.get_objects())
    texture = next((value for value in values if isinstance(value, unreal.Texture2D)), None)
    if texture is None:
        raise RuntimeError('The viewport image could not be imported. The pose/clip remains saved; try Retake Thumbnail.')
    # This generated image is carried by its own uasset. No reimport source on
    # this workstation is needed by another artist opening the shared library.
    # AssetImportData is VisibleAnywhere on UTexture, so the ordinary editor
    # property setter can reject clearing it. Use the stock reflected property
    # setter, as the existing widget tools do for their editor-only fields.
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        'SetObjectPropertyByName', (texture, 'AssetImportData', None))
    if texture.get_editor_property('asset_import_data') is not None:
        raise RuntimeError('The generated thumbnail could not clear its temporary import source. The item stays saved; try Retake Thumbnail.')
    if not unreal.EditorAssetLibrary.save_loaded_asset(texture, only_if_is_dirty=False):
        raise RuntimeError('Could not save the thumbnail texture.')
    _core().attach_thumbnail(asset, texture.get_path_name())
    return texture


def _thumbnail_tick(delta):
    # Import/save may pump Slate. Re-entrant ticks must not import the same job
    # a second time or clear a different pending operation.
    if _THUMBNAIL.get('importing') or _publishing():
        return
    job = _THUMBNAIL.get('job')
    if job is None:
        handle = _THUMBNAIL.get('handle')
        if handle is not None:
            unreal.unregister_slate_post_tick_callback(handle)
            _THUMBNAIL['handle'] = None
        return
    task = job['task']
    if not task.is_task_done() and time.monotonic() - job['started'] < 45:
        return
    widget = unreal.find_object(None, job['widget'])
    _THUMBNAIL['importing'] = True
    try:
        if not job['filename'].is_file():
            raise RuntimeError('Item saved, but the viewport thumbnail was unavailable. Frame a rendered viewport and use Retake Thumbnail.')
        texture = _import_thumbnail(job)
        if widget is not None:
            _status(widget, 'Thumbnail saved with the library item. Share both assets through Anchorpoint.')
            refresh(widget)
    except Exception as exc:
        if widget is not None:
            _status(widget, str(exc))
        unreal.log_warning('[AnimPoseLibrary] ' + str(exc))
    finally:
        _THUMBNAIL['job'] = None
        _THUMBNAIL['importing'] = False


def retake_thumbnail():
    return _action(lambda widget: capture_thumbnail(_asset(_selected(widget)['path']), widget))


def save_item():
    def run(widget):
        name = str(_field(widget, 'PLName').get_text()).strip()
        if not name:
            raise RuntimeError('Enter a readable name for the new item.')
        kind = str(_field(widget, 'PLKind').get_selected_option())
        selected_only = bool(_field(widget, 'PLSelectedOnly').is_checked())
        category = _state(widget)['category']
        if kind == 'Animation':
            try:
                start = int(str(_field(widget, 'PLStart').get_text()))
                end = int(str(_field(widget, 'PLEnd').get_text()))
            except ValueError:
                raise RuntimeError('Enter whole display-frame numbers for Start and End.')
            asset = _core().capture_animation(_rig(widget), name, category, start, end, selected_only=selected_only)
        else:
            asset = _core().capture_pose(_rig(widget), name, category, selected_only=selected_only)
        _state(widget)['selected'] = _core().get_item(asset)
        refresh(widget)
        _status(widget, 'Saved ' + asset.get_name() + '. Capturing its thumbnail...')
        try:
            capture_thumbnail(asset, widget)
        except Exception as exc:
            _status(widget, str(exc))
        return asset
    return _action(run)


def _bind(widget, name, event, callback):
    delegate = getattr(_field(widget, name), event)
    key = (widget.get_path_name(), name, event)
    previous = _BINDINGS.get(key)
    if previous is not None:
        delegate.remove_callable(previous)
    delegate.add_callable(callback)
    _BINDINGS[key] = callback


def _changed(path, kind):
    def process():
        widget = unreal.find_object(None, path)
        if widget is None or _state(widget)['updating'] or _state(widget).get('acting') or _publishing():
            return
        state = _state(widget)
        state['updating'] = True
        try:
            if kind in ('search', 'type'):
                _browser(widget, keep_page=False)
            elif kind == 'rig':
                _cancel_live_preview(widget)
                _details(widget)
            elif kind == 'strength':
                if _core().is_preview_active():
                    _core().set_preview_strength(_strength(widget))
                _details(widget)
            else:
                _details(widget)
        except Exception as exc:
            _status(widget, str(exc))
        finally:
            state['updating'] = False
    # Unreal validates the Python callable's declared argument count when the
    # multicast delegate is bound. A generic *args callback declares zero and
    # is rejected for text/slider/selection events.
    if kind in ('search', 'strength'):
        def value_changed(value):
            process()
        return value_changed
    def selection_changed(selected, selection_type):
        process()
    return selection_changed


def runtime_control_report(widget):
    from pose_library_widget_setup import VARIABLES
    missing = []
    for name in sorted(VARIABLES):
        try:
            _field(widget, name)
        except Exception:
            missing.append(name)
    return {'success': not missing, 'checked': len(VARIABLES), 'missing': missing}


def initialize(widget):
    report = runtime_control_report(widget)
    if not report['success']:
        raise RuntimeError('Pose Library saved panel needs an update: ' + ', '.join(report['missing']))
    path = widget.get_path_name()
    _bind(widget, 'PLSearch', 'on_text_changed', _changed(path, 'search'))
    _bind(widget, 'PLTypeFilter', 'on_selection_changed', _changed(path, 'type'))
    _bind(widget, 'PLRig', 'on_selection_changed', _changed(path, 'rig'))
    _bind(widget, 'PLKind', 'on_selection_changed', _changed(path, 'kind'))
    _bind(widget, 'PLStrength', 'on_value_changed', _changed(path, 'strength'))
    refresh(widget)
    return True


def _finish_close(delta):
    if _publishing():
        return
    handle = _CLOSE.get('handle')
    if handle is not None:
        unreal.unregister_slate_post_tick_callback(handle)
        _CLOSE['handle'] = None
    close_tool()


def close_tool():
    # A native evaluation may pump Slate and deliver Destruct while its masks
    # are temporarily held. Defer cleanup until its synchronous guard releases.
    if _publishing():
        if _CLOSE.get('handle') is None:
            _CLOSE['handle'] = unreal.register_slate_post_tick_callback(_finish_close)
        return
    try:
        _cancel_live_preview()
    except Exception as exc:
        unreal.log_warning('[AnimPoseLibrary] Could not finish preview cleanup: ' + str(exc))


def open_tool():
    bp = unreal.load_asset(ASSET_PATH)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('The Python Pose Library panel is missing. Update the complete QuickWidget tool additions.')
    subsystem = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem)
    widget = subsystem.find_utility_widget_from_blueprint(bp) or subsystem.spawn_and_register_tab(bp)
    initialize(widget)
    return widget


for _index in range(TILE_COUNT):
    globals()['select_tile_' + str(_index)] = (lambda index=_index: select_tile(index))


