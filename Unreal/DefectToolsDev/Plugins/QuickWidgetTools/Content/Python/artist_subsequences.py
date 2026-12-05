"""Create one artist-initialled FX or animation subsequence in the current shot.

No startup hooks or shared-tool dependencies. Inspection never writes assets.
"""
import contextlib
import os
import re
import stat

import unreal

_AS_CREATING = globals().get('_AS_CREATING', False)


class _AS_Error(RuntimeError):
    pass


def canonical_department(value='ANM'):
    department = str(value or 'ANM').strip().upper()
    if department == 'ANIM':
        department = 'ANM'
    if department not in ('ANM', 'FX'):
        raise _AS_Error('Choose Anim or FX subsequences.')
    return department


def normalize_initials(value):
    return re.sub(r'[^A-Za-z]', '', str(value or '')).upper()[:3]


def _as_key(asset):
    return str(asset if isinstance(asset, str) else asset.get_path_name()).split('.', 1)[0] if asset else ''


def _as_name(asset):
    return _as_key(asset).rsplit('/', 1)[-1]


def _as_directory(asset):
    return _as_key(asset).rsplit('/', 1)[0]


def _as_sections(sequence):
    sections, seen = [], set()
    for name in ('MovieSceneSubTrack', 'MovieSceneCinematicShotTrack'):
        track_type = getattr(unreal, name, None)
        if track_type is None:
            continue
        for track in sequence.find_tracks_by_type(track_type) or []:
            for section in track.get_sections():
                token = str(section.get_path_name()) if hasattr(section, 'get_path_name') else id(section)
                if token not in seen:
                    seen.add(token)
                    sections.append(section)
    return sections


def _as_child(section):
    return section.get_sequence()


def _as_context(department):
    department = canonical_department(department)
    shot = unreal.LevelSequenceEditorBlueprintLibrary.get_current_level_sequence()
    if not isinstance(shot, unreal.LevelSequence):
        raise _AS_Error('Open the intended shot in Sequencer first.')
    if '/SubSequences/' in _as_key(shot):
        shot = unreal.EditorAssetLibrary.load_asset(_as_key(shot).split('/SubSequences/', 1)[0])
    if not isinstance(shot, unreal.LevelSequence):
        raise _AS_Error('The open subsequence has no loadable owning shot.')
    shot_path = _as_key(shot)
    if not shot_path.startswith('/Game/'):
        raise _AS_Error('Open a shot from this project Content folder; plugin sample sequences are not editable targets.')
    owned = (shot_path + '/SubSequences/').lower()
    pattern = re.compile(r'^' + re.escape(_as_name(shot)) + '_' + department + r'_v\d+$', re.IGNORECASE)
    parents = []
    for section in _as_sections(shot):
        if hasattr(section, 'is_active') and not section.is_active():
            continue
        child = _as_child(section)
        if not child or not pattern.fullmatch(_as_name(child)):
            continue
        if not isinstance(child, unreal.LevelSequence) or not _as_key(child).lower().startswith(owned):
            raise _AS_Error('The department sequence is outside this shot-owned SubSequences folder.')
        parents.append(child)
    if len(parents) != 1:
        raise _AS_Error('The shot must reference exactly one active same-shot ' + department + ' department sequence.')
    parent = parents[0]
    root = _as_directory(parent)
    folder = root + '/Sub_Sub_Sequences' if department == 'ANM' else root
    return {'shot': shot, 'parent': parent, 'department': department, 'folder': folder,
            'folders': (folder, root) if department == 'ANM' else (root,)}


def _as_public(context):
    return {'department': context['department'], 'shot_path': _as_key(context['shot']),
            'parent_path': _as_key(context['parent']), 'folder': context['folder']}


def _as_result(success, message, context=None, asset_path='', changed_files=None):
    result = _as_public(context) if context else {}
    result.update(success=bool(success), message=str(message), asset_path=asset_path,
                  changed_files=list(changed_files or []))
    return result


def _as_check_owner(context):
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    if registry.is_loading_assets():
        raise _AS_Error('Asset discovery is still running. Try again when it finishes.')
    options = unreal.AssetRegistryDependencyOptions(
        include_soft_package_references=True, include_hard_package_references=True,
        include_searchable_names=False, include_soft_management_references=False,
        include_hard_management_references=False)
    owners = registry.get_referencers(_as_key(context['parent']), options) or []
    foreign = [str(owner) for owner in owners if _as_key(str(owner)).lower() != _as_key(context['shot']).lower()]
    if foreign:
        raise _AS_Error('This department sequence is also referenced outside its owning shot: ' + ', '.join(foreign))


def _as_state(state, name, default=False):
    try:
        return getattr(state, name)
    except AttributeError:
        try:
            return state.get_editor_property(name)
        except Exception:
            return default


def _as_check_writable(parent):
    if parent.is_read_only():
        raise _AS_Error('The department sequence is read-only in Sequencer.')
    dirty = unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages() or []
    if any(_as_key(package).lower() == _as_key(parent).lower() for package in dirty):
        raise _AS_Error('Save or revert existing edits to the department sequence before adding a subsequence.')
    helpers = getattr(unreal, 'SourceControlHelpers', None)
    if helpers and helpers.is_enabled():
        if not helpers.is_available():
            raise _AS_Error('The enabled source-control provider is unavailable.')
        state = helpers.query_file_state(_as_key(parent), silent=True, use_source_control_state_cache=False)
        if not _as_state(state, 'is_valid'):
            raise _AS_Error('Source control could not verify the department sequence ownership.')
        if _as_state(state, 'is_checked_out_other'):
            raise _AS_Error('The department sequence is checked out by ' + str(_as_state(state, 'checked_out_other', 'another artist')) + '.')
        if _as_state(state, 'is_conflicted'):
            raise _AS_Error('Resolve the department sequence source-control conflict first.')
    path = _as_key(parent)
    if path.startswith('/Game/'):
        filename = os.path.join(unreal.Paths.project_content_dir(), path[len('/Game/'):] + '.uasset')
        if os.path.isfile(filename):
            attributes = getattr(os.stat(filename), 'st_file_attributes', 0)
            if attributes & getattr(stat, 'FILE_ATTRIBUTE_READONLY', 1) or not os.access(filename, os.W_OK):
                raise _AS_Error('The department sequence file is read-only; resolve its ownership first.')


def _as_duplicate(context, initials):
    family = '(?:ANIM|ANM)' if context['department'] == 'ANM' else 'FX'
    pattern = re.compile(r'^' + re.escape(_as_name(context['shot'])) + '_' + family + '_' + re.escape(initials) + '$', re.IGNORECASE)
    allowed = {folder.lower() for folder in context['folders']}
    paths = []
    for folder in context['folders']:
        if unreal.EditorAssetLibrary.does_directory_exist(folder):
            paths.extend(unreal.EditorAssetLibrary.list_assets(folder, recursive=False, include_folder=False))
    for path in paths:
        if _as_directory(path).lower() in allowed and pattern.fullmatch(_as_name(path)):
            return _as_key(path)
    for section in _as_sections(context['parent']):
        child = _as_child(section)
        if child and pattern.fullmatch(_as_name(child)):
            return _as_key(child)
    return ''


def inspect_current(department='ANM'):
    try:
        context = _as_context(department)
        return _as_result(True, 'Current shot: ' + _as_name(context['shot']), context)
    except Exception as error:
        return _as_result(False, str(error))


def create_subsequence(initials, department='ANM'):
    """Resolve the open shot afresh, then save only one new sequence and its parent."""
    global _AS_CREATING
    if _AS_CREATING:
        return _as_result(False, 'A subsequence is already being created. Please wait.')
    context, asset, track, changed = None, None, None, []
    parent_mutated = False
    _AS_CREATING = True
    try:
        initials = normalize_initials(initials)
        if not initials:
            raise _AS_Error('Enter one to three artist initials using letters A to Z.')
        context = _as_context(department)  # Never reuse a UI-cached shot.
        duplicate = _as_duplicate(context, initials)
        if duplicate:
            return _as_result(False, 'Already exists: ' + _as_name(duplicate) + '. No files changed.', context, duplicate)
        family = 'ANIM' if context['department'] == 'ANM' else 'FX'
        name = _as_name(context['shot']) + '_' + family + '_' + initials
        path = context['folder'] + '/' + name
        if unreal.EditorAssetLibrary.does_asset_exist(path):
            return _as_result(False, 'Already exists: ' + name + '. No files changed.', context, path)
        _as_check_owner(context)
        _as_check_writable(context['parent'])
        if not unreal.EditorAssetLibrary.does_directory_exist(context['folder']):
            if not unreal.EditorAssetLibrary.make_directory(context['folder']):
                raise _AS_Error('Could not create the subsequence folder.')
        transaction = getattr(unreal, 'ScopedEditorTransaction', None)
        with transaction('Create artist subsequence') if transaction else contextlib.nullcontext():
            parent = context['parent']
            asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
                name, context['folder'], unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
            if not asset:
                raise _AS_Error('Could not create the artist subsequence.')
            asset.set_display_rate(parent.get_display_rate())
            asset.set_tick_resolution_directly(parent.get_tick_resolution())
            start, end = int(parent.get_playback_start()), int(parent.get_playback_end())
            asset.set_playback_start(start)
            asset.set_playback_end(end)
            if not unreal.EditorAssetLibrary.save_loaded_asset(asset):
                raise _AS_Error('Could not save the new subsequence.')
            changed.append(_as_key(asset))
            parent.modify()
            parent_mutated = True
            try:
                track = parent.add_track(unreal.MovieSceneSubTrack)
                track.set_display_name(name)
                section = track.add_section()
                section.set_sequence(asset)
                section.set_range(start, end)
                if not unreal.EditorAssetLibrary.save_loaded_asset(parent):
                    raise _AS_Error('Could not save the department sequence; its added track was removed.')
                changed.append(_as_key(parent))
            except Exception:
                if track is not None:
                    parent.remove_track(track)
                raise
        return _as_result(True, 'Created ' + name + '.', context, path, changed)
    except Exception as error:
        message = str(error)
        if asset:
            message += ' The new asset was retained for inspection; no automatic deletion was performed.'
        return _as_result(False, message, context, _as_key(asset), changed)
    finally:
        if parent_mutated:
            try:
                unreal.LevelSequenceEditorBlueprintLibrary.refresh_current_level_sequence()
            except Exception as error:
                unreal.log_warning('[ArtistSubSequences] Refresh Sequencer manually: ' + str(error))
        _AS_CREATING = False


# Native saved widget events call these artist-editable entry points. State is
# plain text/data and survives explicit module reloads; no idle callbacks run.
_UI_BUSY = globals().get('_UI_BUSY', False)
_UI_WIDGET_PATHS = globals().get('_UI_WIDGET_PATHS', {})
_UI_STATES = globals().get('_UI_STATES', {})
last_result = globals().get('last_result', {})
_WIDGET_BLUEPRINTS = {
    'ANM': '/QuickWidgetTools/EditorWidgets/WBP_07_Anim_Tools',
    'FX': '/QuickWidgetTools/EditorWidgets/WBP_08_FX_Tools',
}


def _ui_control(widget, suffix):
    return widget.get_editor_property('ArtistSubsequence' + suffix)


def _ui_status(widget, message):
    """Update optional legacy status text; compact widgets omit this field."""
    try:
        status = _ui_control(widget, 'Status')
    except Exception:
        return
    if status is not None:
        status.set_text(str(message))


def _ui_widget(department, widget=None, current_instance=False):
    if isinstance(widget, str):
        widget = unreal.find_object(None, widget)
    if widget is None and not current_instance:
        path = _UI_WIDGET_PATHS.get(department, '')
        widget = unreal.find_object(None, path) if path else None
    if widget is None:
        bp = unreal.load_asset(_WIDGET_BLUEPRINTS[department])
        widget = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp)
    if widget is None:
        raise RuntimeError('Open the ' + ('Anim' if department == 'ANM' else 'FX') + ' Tools widget first.')
    _UI_WIDGET_PATHS[department] = str(widget.get_path_name())
    return widget


def _ui_state(department):
    return _UI_STATES.setdefault(department, {'initials': '', 'context': {}})


def _ui_initials(widget, state):
    field = _ui_control(widget, 'Initials')
    raw = str(field.get_text())
    state['initials'] = normalize_initials(raw)
    if raw != state['initials']:
        field.set_text(state['initials'])
    return state['initials']


def _ui_enabled(widget, state):
    context = state.get('context', {})
    ready = all(context.get(key) for key in ('shot_path', 'parent_path', 'folder'))
    _ui_control(widget, 'CreateButton').set_is_enabled(bool(ready and state.get('initials') and not _UI_BUSY))
    _ui_control(widget, 'RefreshButton').set_is_enabled(not _UI_BUSY)
    _ui_control(widget, 'Initials').set_is_enabled(not _UI_BUSY)


def _ui_result(widget, state, result):
    state['context'] = {key: str(result.get(key) or '') for key in ('shot_path', 'parent_path', 'folder')}
    shot_name = state['context']['shot_path'].rsplit('/', 1)[-1]
    _ui_control(widget, 'ShotLabel').set_text('Currently open shot: ' + shot_name if shot_name else 'Open a shot in Sequencer, then click Refresh Data.')
    message = str(result.get('message') or '')
    _ui_status(widget, message)
    if message:
        logger = unreal.log if result.get('success') else unreal.log_warning
        logger('[ArtistSubsequences] ' + message)


def initialize(widget=None, department='ANM'):
    """Initialize the newest saved widget instance when its Construct fires."""
    if _UI_BUSY:
        return {'success': False, 'message': 'A sub-sequence action is already running.'}
    department = canonical_department(department)
    instance = _ui_widget(department, widget, current_instance=widget is None)
    state = _ui_state(department)
    field = _ui_control(instance, 'Initials')
    if not str(field.get_text()) and state.get('initials'):
        field.set_text(state['initials'])
    return run('refresh', department, instance)


def run(action='refresh', department='ANM', widget=None):
    """Saved buttons reload this file, then call refresh/create/initials_changed."""
    global _UI_BUSY, last_result
    if _UI_BUSY:
        return {'success': False, 'message': 'A sub-sequence action is already running.'}
    instance, state = None, None
    try:
        department = canonical_department(department)
        instance = _ui_widget(department, widget)
        state = _ui_state(department)
        _UI_BUSY = True
        initials = _ui_initials(instance, state)
        _ui_enabled(instance, state)
        action = str(action).strip().lower()
        if action == 'initials_changed':
            context = state.get('context', {})
            if context.get('shot_path'):
                token = 'ANIM' if department == 'ANM' else 'FX'
                name = context['shot_path'].rsplit('/', 1)[-1] + '_' + token + '_' + initials
                _ui_status(instance, 'Ready: ' + name if initials else 'Enter up to three letters for your initials.')
            last_result = {'success': True, 'initials': initials, 'changed_files': []}
            return last_result
        if action == 'refresh':
            result = inspect_current(department)
        elif action == 'create':
            result = create_subsequence(initials, department)
        else:
            raise ValueError('Unknown sub-sequence action: ' + action)
        last_result = result
        _ui_result(instance, state, result)
        return result
    except Exception as exc:
        last_result = {'success': False, 'message': str(exc), 'changed_files': []}
        if instance is not None:
            try:
                _ui_status(instance, str(exc))
            except Exception:
                pass
        unreal.log_warning('[ArtistSubsequences] ' + str(exc))
        return last_result
    finally:
        _UI_BUSY = False
        if instance is not None and state is not None:
            _ui_enabled(instance, state)
