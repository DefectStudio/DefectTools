"""QuickWidgetTools saved panel for recording and baking character ragdolls.

Artists open Anim Tools > Animation Utilities > Ragdoll Baker. apply() is an offline authoring step;
it creates the portable panel and blank capture template, and never records.
"""
from __future__ import annotations
import json
import traceback
import unreal

ASSET_PATH = '/QuickWidgetTools/Misc/RagdollBaker/WBP_Ragdoll_Baker'
TEMPLATE_PATH = '/QuickWidgetTools/Misc/RagdollBaker/LS_RagdollCaptureTemplate'
MODULE = 'metahuman_ragdoll_baker_ui'
NATIVE_TAG = 'QuickWidgetTools.RagdollBaker.NativeButtons'
_BINDINGS = globals().get('_BINDINGS', {})
_WINDOWS = globals().get('_WINDOWS', set())
_MESSAGES = globals().get('_MESSAGES', {})
_POLL = globals().get('_POLL', {'handle': None, 'elapsed': 0.0})
BUTTONS = (
    ('MHRBSettings', 'Settings', 'settings'),
    ('MHRBRecord', 'Record Selected', 'record'),
    ('MHRBStop', 'Stop & Bake', 'stop'),
    ('MHRBBake', 'Bake Last Recording', 'bake'),
    ('MHRBOutput', 'Show Last Output', 'output'),
    ('MHRBRefresh', 'Refresh', 'refresh'),
)


def _core():
    import metahuman_ragdoll_baker
    return metahuman_ragdoll_baker


def create_template(save=True):
    """Author the reusable blank template directly under the QuickWidget mount."""
    asset = unreal.load_asset(TEMPLATE_PATH)
    if asset is not None:
        if not isinstance(asset, unreal.LevelSequence):
            raise RuntimeError('The Ragdoll Baker capture-template path belongs to another asset type.')
        return asset
    folder, name = TEMPLATE_PATH.rsplit('/', 1)
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    if not isinstance(asset, unreal.LevelSequence):
        raise RuntimeError('Could not create the Ragdoll Baker capture template.')
    asset.set_display_rate(unreal.FrameRate(60, 1))
    asset.set_playback_start(0)
    asset.set_playback_end(300)
    unreal.EditorAssetLibrary.set_metadata_tag(asset, 'QuickWidgetTools.RagdollBaker.Template', 'Blank capture template; never modified by recording')
    if save and not unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError('Could not save the Ragdoll Baker capture template.')
    return asset


def apply(save=True, include_launcher=False):
    """Create/update this feature's panel and template; the shared installer owns Anim Tools."""
    if include_launcher:
        raise RuntimeError('Use animation_library_tools_widget_setup for the shared Anim Tools launcher.')
    import world_space_motion_widget_setup as widgets
    template = create_template(save)
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None:
        factory = unreal.EditorUtilityWidgetBlueprintFactory()
        factory.set_editor_property('parent_class', unreal.EditorUtilityWidget)
        folder, name = ASSET_PATH.rsplit('/', 1)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.EditorUtilityWidgetBlueprint, factory)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('Could not create the Ragdoll Baker utility widget.')
    root = None
    for name in ('MHRBContainer', 'CanvasPanel_0', 'CanvasPanel'):
        candidate = widgets._find(bp, name)
        if candidate is not None and candidate.get_parent() is None:
            root = candidate
            break
    if root is None:
        root = widgets._add(bp, unreal.SizeBox, 'MHRBContainer')
    if isinstance(root, unreal.CanvasPanel):
        box = widgets._add(bp, unreal.SizeBox, 'MHRBCanvasBox', root.get_name())
        slot = box.get_editor_property('slot')
        slot.set_position(unreal.Vector2D(12, 12))
        slot.set_size(unreal.Vector2D(440, 480))
    elif isinstance(root, unreal.SizeBox):
        box = root
    else:
        raise RuntimeError('Unexpected existing Ragdoll Baker root; existing asset retained.')
    box.set_width_override(440)
    box.set_height_override(480)
    scroll = widgets._add(bp, unreal.ScrollBox, 'MHRBScroll', box.get_name())
    panel = widgets._add(bp, unreal.VerticalBox, 'MHRBRoot', scroll.get_name())
    widgets._text(bp, 'MHRBTitle', panel.get_name(), 'Ragdoll Baker', 16)
    widgets._text(bp, 'MHRBInstructions', panel.get_name(), 'Select one character, check Settings, then enter Simulate. Record Selected captures physics; Stop & Bake ends simulation and creates an editable Control Rig copy.', 10)
    for name, label, action in BUTTONS:
        widgets._button(bp, name, panel.get_name(), label)
    widgets._text(bp, 'MHRBStatus', panel.get_name(), 'Ready.', 10, variable=True)
    widgets._text(bp, 'MHRBSummary', panel.get_name(), 'Bone FK by default. Body only; the raw take is retained.', 10, variable=True)
    widgets._text(bp, 'MHRBFidelity', panel.get_name(), 'Bone FK gives one editable control per bone. Turn Use Bone FK off only for approximate MetaHuman reconstruction. The raw take is retained.', 9)
    widgets._compile_save(bp, False)
    # The existing widget-authoring helpers preserve Construct flow and compile
    # saved native UMG; temporarily select this panel's initializer module only.
    previous_module, previous_tag = widgets.MODULE, widgets.NATIVE_TAG
    try:
        widgets.MODULE, widgets.NATIVE_TAG = MODULE, NATIVE_TAG
        graph = widgets._initializer(bp, 'initialize')
        widgets._native_buttons(bp, graph, [(name, action) for name, _, action in BUTTONS])
    finally:
        widgets.MODULE, widgets.NATIVE_TAG = previous_module, previous_tag
    widgets._compile_save(bp, save)
    return {'success': True, 'changed_assets': [bp.get_path_name(), template.get_path_name()]}


def _control(widget, name):
    result = widget.get_editor_property(name)
    if result is None:
        raise RuntimeError('Ragdoll Baker is missing runtime field ' + name)
    return result


def runtime_control_report(widget):
    names = [name for name, _, _ in BUTTONS] + ['MHRBStatus', 'MHRBSummary']
    missing = []
    for name in names:
        try:
            _control(widget, name)
        except Exception:
            missing.append(name)
    return {'success': not missing, 'checked': len(names), 'missing': missing}


def _instance():
    bp = unreal.load_asset(ASSET_PATH)
    widget = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp) if bp else None
    if widget is None:
        raise RuntimeError('Open Ragdoll Baker from Anim Tools first.')
    return widget


def refresh(widget=None):
    widget = widget or _instance()
    data = _core().status()
    state = data['state']
    busy = state not in ('idle', 'complete', 'error', 'cancelled')
    for name in ('MHRBSettings', 'MHRBRecord', 'MHRBBake'):
        _control(widget, name).set_is_enabled(not busy)
    _control(widget, 'MHRBStop').set_is_enabled(state in ('starting', 'recording'))
    _control(widget, 'MHRBBake').set_is_enabled(not busy and bool(data['last_recording']))
    _control(widget, 'MHRBOutput').set_is_enabled(bool(data['last_bake'] or data['last_recording']))
    message = data['last_error'] if state == 'error' else {
        'idle': 'Ready. Select a character and enter Simulate before recording.',
        'starting': 'Starting Take Recorder...',
        'recording': 'Recording physics. Stop & Bake ends simulation.',
        'stopping': 'Finalizing the raw take...',
        'waiting_for_end_play': 'Waiting for simulation to finish before baking...',
        'baking': 'Baking editable body Control Rig keys...',
        'complete': 'Finished. Raw take retained; editable bake opened in Sequencer.',
        'cancelled': 'Recording cancelled.',
    }.get(state, state)
    _control(widget, 'MHRBStatus').set_text(_MESSAGES.get(widget.get_path_name(), message))
    settings = data['settings']
    _control(widget, 'MHRBSummary').set_text('%s | %s | %s fps | %s seconds\n%s\n%s' % (
        _core().bake_mode_label(settings), settings['body_component_name'], settings['fps'], settings['duration_seconds'],
        settings['output_directory'], data['last_bake'] or data['last_recording'] or 'No recording in this project yet.'))
    return data


def _run(path, action):
    widget = unreal.find_object(None, path)
    if widget is None:
        return
    _MESSAGES.pop(path, None)
    try:
        core = _core()
        if action == 'settings': core.show_settings()
        elif action == 'record': core.record_selected()
        elif action == 'stop': core.stop_and_bake()
        elif action == 'bake': core.bake_last_recording()
        elif action == 'output':
            data = core.status()
            output = data['last_bake'] or data['last_recording']
            if output: unreal.EditorAssetLibrary.sync_browser_to_objects([output])
        elif action != 'refresh': raise ValueError('Unknown Ragdoll Baker action: ' + action)
        refresh(widget)
    except Exception as exc:
        unreal.log_error('[RagdollBakerUI] ' + traceback.format_exc())
        _MESSAGES[path] = str(exc)
        _control(widget, 'MHRBStatus').set_text(str(exc))


def _poll(delta):
    _POLL['elapsed'] += delta
    if _POLL['elapsed'] < .25:
        return
    _POLL['elapsed'] = 0.0
    for path in list(_WINDOWS):
        widget = unreal.find_object(None, path)
        if widget is None:
            _WINDOWS.discard(path)
            continue
        try:
            refresh(widget)
        except Exception:
            _WINDOWS.discard(path)
    if not _WINDOWS and _POLL['handle'] is not None:
        unreal.unregister_slate_post_tick_callback(_POLL['handle'])
        _POLL['handle'] = None


def _make_callback(path, action):
    def clicked():
        return _run(path, action)
    return clicked


def initialize(widget):
    report = runtime_control_report(widget)
    if not report['success']:
        raise RuntimeError('Ragdoll Baker saved panel needs an update: ' + ', '.join(report['missing']))
    bp = unreal.load_asset(ASSET_PATH)
    native = json.loads(str(unreal.EditorAssetLibrary.get_metadata_tag(bp, NATIVE_TAG)) or '[]')
    for name, _, action in BUTTONS:
        if name in native:
            continue
        key = (widget.get_path_name(), name)
        delegate = _control(widget, name).on_clicked
        previous = _BINDINGS.get(key)
        if previous is not None:
            delegate.remove_callable(previous)
        callback = _make_callback(widget.get_path_name(), action)
        delegate.add_callable(callback)
        _BINDINGS[key] = callback
    _WINDOWS.add(widget.get_path_name())
    if _POLL['handle'] is None:
        _POLL['handle'] = unreal.register_slate_post_tick_callback(_poll)
    refresh(widget)
    return True


def open_tool():
    bp = unreal.load_asset(ASSET_PATH)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('Ragdoll Baker panel is missing from QuickWidgetTools. Update the complete plugin.')
    subsystem = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem)
    widget = subsystem.find_utility_widget_from_blueprint(bp) or subsystem.spawn_and_register_tab(bp)
    initialize(widget)
    return widget


def settings():
    return _run(_instance().get_path_name(), 'settings')


def record():
    return _run(_instance().get_path_name(), 'record')


def stop():
    return _run(_instance().get_path_name(), 'stop')


def bake():
    return _run(_instance().get_path_name(), 'bake')


def output():
    return _run(_instance().get_path_name(), 'output')

