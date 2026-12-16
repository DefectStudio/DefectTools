"""QuickWidget native UMG panel for world_space_motion.

Canonical developer authoring: call animation_library_tools_widget_setup.apply()
in the intended editor project. It builds this panel with include_launcher=False
and owns the shared Anim Tools launch section. Saved EUW assets travel with the
plugin; artists only open Anim Tools.
No absolute workstation paths, external UI toolkit, pip packages or DLL changes.
"""
from __future__ import annotations

import json
import traceback
from typing import Any

import unreal

ASSET_PATH = '/QuickWidgetTools/Misc/WorldSpaceBaker/WBP_World_Space_Baker'
ANIM_TOOLS_PATH = '/QuickWidgetTools/EditorWidgets/WBP_07_Anim_Tools'
MODULE = 'world_space_motion_widget_setup'
LOG = '[WorldSpaceBakerUI] '
NATIVE_TAG = 'QuickWidgetTools.WorldSpaceMotion.NativeButtons'
COMMAND_FUNCTION = '/Script/PythonScriptPlugin.PythonScriptLibrary.ExecutePythonCommand'
_BINDINGS = globals().get('_BINDINGS', {})
_SESSIONS = globals().get('_SESSIONS', {})
_POLL = globals().get('_POLL', {'handle': None, 'elapsed': 0.0})

BUTTONS = (
    ('WSMCapture', 'Save', 'capture'),
    ('WSMApply', 'Apply', 'apply_capture'),
    ('WSMDelete', 'Delete', 'delete_capture'),
    ('WSMSelectLocs', 'Select Locs', 'select_locs'),
    ('WSMSelectCtrls', 'Select Ctrls', 'select_ctrls'),
    ('WSMOptions', 'Options', 'toggle_options'),
    ('WSMRefresh', 'Refresh', 'refresh'),
    ('WSMCancel', 'Cancel', 'cancel'),
    ('WSMAnimMode', 'Anim', 'choose_anim'),
    ('WSMPoseMode', 'Pose', 'choose_pose'),
    ('WSMRangeSlider', 'Time Slider', 'range_time_slider'),
    ('WSMRangeManual', 'Start/End', 'range_start_end'),
    ('WSMRangeCurves', 'Curve Length', 'range_curve_length'),
)
DEFAULT_PARENTS = ['global_ctrl', 'root_ctrl', 'body_offset_ctrl']



def _core():
    import world_space_motion
    # Do not reload a module that may own an active asynchronous bake job.
    return world_space_motion


def _find(bp, name):
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ':WidgetTree.' + name))


def _add(bp, cls, name, parent=''):
    widget = _find(bp, name)
    if widget is None:
        widget = unreal.EditorUtilityLibrary.add_source_widget(bp, cls, name, parent or 'None')
    if not isinstance(widget, cls):
        raise RuntimeError('Wrong or missing World Space Motion widget: ' + name)
    if parent and widget.get_parent() != _find(bp, parent):
        raise RuntimeError('Unexpected parent for ' + name + '; existing layout was retained.')
    widget.modify()
    return widget


def _variable(widget):
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        'SetBoolPropertyByName', (widget, 'bIsVariable', True))


def _pad(widget, left=0, top=4, right=0, bottom=4):
    slot = widget.get_editor_property('slot')
    if slot is not None and hasattr(slot, 'set_padding'):
        slot.set_padding(unreal.Margin(left, top, right, bottom))


def _text(bp, name, parent, value, size=11, variable=False):
    widget = _add(bp, unreal.TextBlock, name, parent)
    widget.set_text(value)
    font = widget.get_editor_property('font')
    font.set_editor_property('size', size)
    widget.set_editor_property('font', font)
    widget.set_auto_wrap_text(True)
    if variable:
        _variable(widget)
    _pad(widget)
    return widget


def _edit(bp, name, parent, hint, value=''):
    widget = _add(bp, unreal.EditableTextBox, name, parent)
    _variable(widget)
    widget.set_hint_text(hint)
    if value:
        widget.set_text(value)
    widget.set_editor_property('minimum_desired_width', 120)
    _pad(widget)
    return widget


def _button(bp, name, parent, label, hint=''):
    widget = _add(bp, unreal.EditorUtilityButton, name, parent)
    _variable(widget)
    widget.set_tool_tip_text(hint)
    _text(bp, name + 'Label', name, label, 10, variable=True)
    reference_bp = unreal.load_asset(ANIM_TOOLS_PATH)
    reference = _find(reference_bp, 'MHPickerButton') if reference_bp else None
    if reference is not None:
        widget.set_style(reference.get_editor_property('widget_style'))
        widget.set_background_color(reference.get_editor_property('background_color'))
    _grey_button(widget)
    _pad(widget, top=2, bottom=2)
    return widget


def _root(bp):
    # WidgetTree is not a Python-reflected property on the installed EUW class.
    # Source-widget lookup is the supported bridge used by the other tools.
    # The factory's default canvas is named CanvasPanel_0; handle its alternate
    # unnumbered name and this feature's own previously generated roots too.
    root = None
    for name in ('WSMRootContainer', 'WSMRoot', 'CanvasPanel_0', 'CanvasPanel'):
        candidate = _find(bp, name)
        if candidate is not None and candidate.get_parent() is None:
            root = candidate
            break
    if root is None:
        root = _add(bp, unreal.SizeBox, 'WSMRootContainer')
        root.set_width_override(400)
        root.set_height_override(600)
    if root.get_name() == 'WSMRoot':
        return root
    if isinstance(root, unreal.CanvasPanel):
        box = _add(bp, unreal.SizeBox, 'WSMCanvasBox', root.get_name())
        box.set_width_override(400)
        box.set_height_override(600)
        slot = box.get_editor_property('slot')
        slot.set_position(unreal.Vector2D(12, 12))
        slot.set_size(unreal.Vector2D(400, 600))
    elif root.get_name() == 'WSMRootContainer':
        box = root
    else:
        raise RuntimeError('Existing World Space Motion asset has an unexpected root; it was retained.')
    scroll = _add(bp, unreal.ScrollBox, 'WSMScroll', box.get_name())
    old_panel = _find(bp, 'WSMRoot')
    if old_panel is not None and old_panel.get_parent() == box:
        old_panel.remove_from_parent()
        scroll.add_child(old_panel)
    return _add(bp, unreal.VerticalBox, 'WSMRoot', scroll.get_name())


def _create_panel_asset():
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None:
        factory = unreal.EditorUtilityWidgetBlueprintFactory()
        factory.set_editor_property('parent_class', unreal.EditorUtilityWidget)
        folder, name = ASSET_PATH.rsplit('/', 1)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.EditorUtilityWidgetBlueprint, factory)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('Could not create the World Space Motion Editor Utility Widget.')
    return bp


def _flat_brush(grey, transparent=False, size=None, outline=.0):
    brush = unreal.SlateBrush()
    brush.set_editor_property('draw_as', unreal.SlateBrushDrawType.NO_DRAW_TYPE if transparent else unreal.SlateBrushDrawType.ROUNDED_BOX)
    brush.set_editor_property('tint_color', unreal.SlateColor(specified_color=unreal.LinearColor(grey, grey, grey, 0 if transparent else 1)))
    border = brush.get_editor_property('outline_settings')
    border.set_editor_property('width', float(outline))
    border.set_editor_property('color', unreal.SlateColor(specified_color=unreal.LinearColor(.20, .20, .20, 1)))
    brush.set_editor_property('outline_settings', border)

    return brush


def _grey_button(widget, transparent=False):
    style = widget.get_editor_property('widget_style')
    for name, grey in [('normal', .095), ('hovered', .13), ('pressed', .07), ('disabled', .045)]:
        style.set_editor_property(name, _flat_brush(grey, transparent))
    widget.set_style(style)
    widget.set_background_color(unreal.LinearColor(1, 1, 1, 1))


def _neutral_checkbox(widget):
    # Use Unreal's actual editor checkbox images/checkmark. Constructing a plain
    # SlateBrush with RoundedBox draw type is not equivalent to the native
    # FSlateRoundedBoxBrush and can show debug geometry instead of an icon.
    reference = unreal.get_default_object(unreal.EditorUtilityCheckBox)
    widget.set_editor_property('widget_style', reference.get_editor_property('widget_style'))

def _fill(widget):
    size = unreal.SlateChildSize()
    size.set_editor_property('value', 1.0)
    size.set_editor_property('size_rule', unreal.SlateSizeRule.FILL)
    widget.get_editor_property('slot').set_size(size)


def _separator(bp, name, parent):
    box = _add(bp, unreal.SizeBox, name + 'Box', parent)
    box.set_height_override(1)
    _pad(box, top=9, bottom=9)
    border = _add(bp, unreal.Border, name, box.get_name())
    border.set_brush_color(unreal.LinearColor(.08, .08, .08, 1))


def _radio(bp, name, parent, text):
    button = _button(bp, name, parent, text)
    _grey_button(button, True)
    _fill(button)
    return button


def _mask_row(bp, channel, parent):
    row = _add(bp, unreal.HorizontalBox, 'WSM' + channel + 'Row', parent)
    label_box = _add(bp, unreal.SizeBox, 'WSM' + channel + 'NameBox', row.get_name())
    label_box.set_width_override(26)
    _text(bp, 'WSM' + channel + 'Name', label_box.get_name(), channel, 10)
    for axis, label in [('All', 'All'), ('X', 'X'), ('Y', 'Y'), ('Z', 'Z')]:
        check = _add(bp, unreal.CheckBox, 'WSM' + channel + axis, row.get_name())
        _variable(check)
        check.set_is_checked(axis == 'All')
        _neutral_checkbox(check)
        _text(bp, 'WSM' + channel + axis + 'Label', check.get_name(), label, 10)
        check.set_tool_tip_text(('Preserve world translation' if channel == 'T' else 'Preserve world rotation') + ' on ' + ('all axes.' if axis == 'All' else axis + '.'))
        _fill(check)
    _pad(row, top=2, bottom=2)


def _layout_panel(bp):
    outer = _root(bp)
    panel_size = _add(bp, unreal.SizeBox, 'WSMPanelSize', outer.get_name())
    panel_size.set_min_desired_height(576)
    panel_size.set_min_desired_width(372)
    border = _add(bp, unreal.Border, 'WSMBackground', panel_size.get_name())
    border.set_brush_color(unreal.LinearColor(.057, .057, .057, 1))
    border.set_padding(unreal.Margin(14, 10, 14, 10))
    panel = _add(bp, unreal.VerticalBox, 'WSMCompactPanel', border.get_name())
    _text(bp, 'WSMTitle', panel.get_name(), 'World Space Baker', 14)
    modes = _add(bp, unreal.HorizontalBox, 'WSMModeRow', panel.get_name())
    _radio(bp, 'WSMAnimMode', modes.get_name(), '●  Anim')
    _radio(bp, 'WSMPoseMode', modes.get_name(), '○  Pose')
    _pad(modes, top=6, bottom=3)
    _separator(bp, 'WSMLineOne', panel.get_name())
    ranges = _add(bp, unreal.HorizontalBox, 'WSMRangeModes', panel.get_name())
    for name, text in [('WSMRangeSlider', '● Time Slider'), ('WSMRangeManual', '○ Start/End'), ('WSMRangeCurves', '○ Curve Length')]:
        _radio(bp, name, ranges.get_name(), text)
    row = _add(bp, unreal.HorizontalBox, 'WSMRangeRow', panel.get_name())
    _variable(row)
    _text(bp, 'WSMStartLabel', row.get_name(), 'Start ', 10)
    _edit(bp, 'WSMStart', row.get_name(), 'Start')
    _text(bp, 'WSMEndLabel', row.get_name(), ' End ', 10)
    _edit(bp, 'WSMEnd', row.get_name(), 'End')
    row.set_visibility(unreal.SlateVisibility.COLLAPSED)
    _separator(bp, 'WSMLineTwo', panel.get_name())
    _mask_row(bp, 'T', panel.get_name())
    _mask_row(bp, 'R', panel.get_name())
    _separator(bp, 'WSMLineThree', panel.get_name())
    actions = _add(bp, unreal.HorizontalBox, 'WSMActionRow', panel.get_name())
    for name, text, tip in [('WSMCapture', 'Save', 'Save world motion for the chosen range and controls.'), ('WSMApply', 'Apply', 'Zero saved parent offsets and restore the saved world motion.'), ('WSMDelete', 'Delete', 'Remove this capture’s helper attachment. The saved capture asset is retained.')]:
        button = _button(bp, name, actions.get_name(), text, tip)
        _fill(button)
        _pad(button, left=1, right=1)
    selects = _add(bp, unreal.HorizontalBox, 'WSMSelectRow', panel.get_name())
    for name, text in [('WSMSelectLocs', 'Select Locs'), ('WSMSelectCtrls', 'Select Ctrls')]:
        button = _button(bp, name, selects.get_name(), text)
        _fill(button)
        _pad(button, left=1, right=1)
    _pad(selects, top=12, bottom=6)
    _button(bp, 'WSMOptions', panel.get_name(), 'Options')
    advanced = _add(bp, unreal.VerticalBox, 'WSMAdvanced', panel.get_name())
    _variable(advanced)
    advanced.set_visibility(unreal.SlateVisibility.COLLAPSED)
    _text(bp, 'WSMRigLabel', advanced.get_name(), 'Character / Rig', 10)
    _variable(_add(bp, unreal.ComboBoxString, 'WSMRig', advanced.get_name()))
    _text(bp, 'WSMPresetLabel', advanced.get_name(), 'Controls', 10)
    preset = _add(bp, unreal.ComboBoxString, 'WSMPreset', advanced.get_name())
    _variable(preset)
    preset.clear_options()
    for item in ['Body + IK', 'Selected Controls']:
        preset.add_option(item)
    preset.set_selected_option('Body + IK')
    _text(bp, 'WSMParentsLabel', advanced.get_name(), 'Parents to zero (recorded by Save)', 10)
    _edit(bp, 'WSMProtectedMover', advanced.get_name(), 'Comma-separated parent controls', ', '.join(DEFAULT_PARENTS))
    _text(bp, 'WSMCacheLabel', advanced.get_name(), 'Saved capture', 10)
    _variable(_add(bp, unreal.ComboBoxString, 'WSMCache', advanced.get_name()))
    _button(bp, 'WSMRefresh', advanced.get_name(), 'Refresh')
    _text(bp, 'WSMOptionHint', advanced.get_name(), 'Apply zeros parent offsets and keeps hips + IK in place. Use T All and R All to preserve the full world transform.', 9)
    spacer = _add(bp, unreal.Spacer, 'WSMBottomSpacer', panel.get_name())
    _fill(spacer)
    _text(bp, 'WSMSelection', panel.get_name(), 'Body + IK  •  Zero global / root / body offset', 9, variable=True)
    _text(bp, 'WSMStatus', panel.get_name(), 'Ready. Save motion, then Apply.', 10, variable=True)
    cancel_button = _button(bp, 'WSMCancel', panel.get_name(), 'Cancel')
    cancel_button.set_visibility(unreal.SlateVisibility.COLLAPSED)


def _connect(output_pin, input_pin):
    if input_pin in output_pin.list_connected_pins():
        return
    if not output_pin.try_create_connection(input_pin):
        raise RuntimeError('Could not connect World Space Motion graph pins.')


def _initializer(bp, function):
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'EventGraph')
    if graph is None:
        raise RuntimeError('The utility widget has no EventGraph.')
    token = MODULE + '.' + function
    existing = [n for n in graph.list_all_nodes()
                if n.get_class().get_name() == 'K2Node_ExecutePythonScript'
                and token in str(n.find_input_pin('PythonScript').get_pin_value())]
    if len(existing) > 1:
        raise RuntimeError('Duplicate World Space Motion initializers exist.')
    node = existing[0] if existing else graph.create_node_from_name(
        'Python|Execution|ExecutePythonScript', unreal.Vector2D(720, 3900), [])
    if node is None:
        raise RuntimeError('Could not create the World Space Motion Python initializer.')
    node.modify()
    if [str(v) for v in node.get_editor_property('inputs')] != ['WidgetPath']:
        node.set_editor_property('inputs', ['WidgetPath'])
    node.set_editor_property('outputs', [])
    script = ('import ' + MODULE + ', unreal\n' + MODULE + '.' + function
              + '(unreal.find_object(None, widget_path))')
    if not node.find_input_pin('PythonScript').set_pin_value(script):
        raise RuntimeError('Could not set the utility initialization script.')
    if not node.find_input_pin('WidgetPath').list_connected_pins():
        path_node = graph.create_node_from_name('Utilities|GetObjectPathString', unreal.Vector2D(410, 4200), [])
        self_nodes = [n for n in graph.list_all_nodes() if n.get_class().get_name() == 'K2Node_Self']
        if self_nodes:
            self_node = self_nodes[0]
        else:
            names = [n for n in graph.list_available_nodes([])
                     if 'getareferencetoself' in str(n).replace(' ', '').lower()]
            if len(names) != 1:
                raise RuntimeError('Could not identify the native Self node.')
            self_node = graph.create_node_from_name(names[0], unreal.Vector2D(180, 4200), [])
        _connect(self_node.find_output_pin('self'), path_node.find_input_pin('Object'))
        _connect(path_node.find_output_pin('ReturnValue'), node.find_input_pin('WidgetPath'))
    construct = graph.find_event_node('Construct')
    if construct is None:
        construct = unreal.BlueprintEditorLibrary.add_event_override(bp, 'Construct', unreal.IntPoint(0, 3900))
    if construct is None:
        raise RuntimeError('Could not obtain the widget Construct event.')
    if not existing:
        # Insert a single initialization node before the original Construct flow.
        # Every existing downstream edge/order is retained, including branches.
        old = list(construct.find_then_pin().list_connected_pins())
        if len(old) > 1:
            raise RuntimeError('Construct already has multiple exec connections; existing graph was retained.')
        if old:
            construct.find_then_pin().break_pin_links()
        _connect(construct.find_then_pin(), node.find_execute_pin())
        if old:
            _connect(node.find_then_pin(), old[0])
    return graph


def _native_buttons(bp, graph, buttons):
    native = []
    for button_name, function in buttons:
        title = 'On Clicked (' + button_name + ')'
        events = [n for n in graph.list_all_nodes()
                  if n.get_class().get_name() == 'K2Node_ComponentBoundEvent'
                  and str(n.get_node_title()) == title]
        if not events:
            continue
        if len(events) != 1:
            raise RuntimeError('Duplicate native events for ' + button_name)
        event = events[0]
        links = list(event.find_then_pin().list_connected_pins())
        if len(links) > 1:
            raise RuntimeError('Existing custom click graph retained for ' + button_name)
        command = links[0].get_owning_node() if links else None
        if command is not None:
            if not command.find_input_pin('PythonCommand').is_valid():
                raise RuntimeError('Existing custom click graph retained for ' + button_name)
            # Artist-edited native command literals are deliberately retained.
        else:
            command = graph.add_call_function_node(COMMAND_FUNCTION)
            text = 'import ' + MODULE + '\n' + MODULE + '.' + function + '()'
            command.find_input_pin('PythonCommand').set_pin_value(text)
            _connect(event.find_then_pin(), command.find_execute_pin())
        native.append(button_name)
    unreal.EditorAssetLibrary.set_metadata_tag(bp, NATIVE_TAG, json.dumps(native))


def _compile_save(bp, save):
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError('World Space Motion widget compilation failed.')
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'EventGraph')
    if graph and graph.list_nodes_with_errors():
        raise RuntimeError('World Space Motion graph contains compiler errors.')
    if save and not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + bp.get_path_name())


def _layout_launcher(bp):
    root = _find(bp, 'GridPanel_0')
    if not isinstance(root, unreal.GridPanel):
        raise RuntimeError('Anim Tools no longer has its expected GridPanel_0 root.')
    container = _find(bp, 'WSMLaunchContainer')
    row = 0
    if container is None:
        for child in root.get_all_children():
            slot = child.get_editor_property('slot')
            row = max(row, int(slot.get_editor_property('row')) + max(1, int(slot.get_editor_property('row_span'))))
    container = _add(bp, unreal.SizeBox, 'WSMLaunchContainer', root.get_name())
    container.set_width_override(480)
    slot = container.get_editor_property('slot')
    if row:
        slot.set_row(row)
    slot.set_column(0)
    slot.set_column_span(2)
    slot.set_padding(unreal.Margin(8, 0, 8, 12))
    panel = _add(bp, unreal.VerticalBox, 'WSMLaunchPanel', container.get_name())
    _text(bp, 'WSMLaunchTitle', panel.get_name(), 'World Space Baker', 14)
    _button(bp, 'WSMOpenButton', panel.get_name(), 'Open World Space Baker',
            'Save world motion, zero parent offsets, and restore hips and IK in place.')


def apply(save=True, include_launcher=True):
    """Build/update only this feature's durable panel and Anim Tools launcher.

    This is an offline developer setup step. It never runs Capture/Apply, edits
    animation, builds DLLs, installs plugins, or performs source-control actions.
    """
    bp = _create_panel_asset()
    _layout_panel(bp)
    _compile_save(bp, False)
    graph = _initializer(bp, 'initialize')
    _native_buttons(bp, graph, [(name, function) for name, _, function in BUTTONS])
    _compile_save(bp, save)
    changed = [bp.get_path_name()]
    if include_launcher:
        anim = unreal.load_asset(ANIM_TOOLS_PATH)
        if anim is None:
            raise RuntimeError('Anim Tools asset was not found in the installed plugin.')
        _layout_launcher(anim)
        _compile_save(anim, False)
        graph = _initializer(anim, 'initialize_launcher')
        _native_buttons(anim, graph, [('WSMOpenButton', 'open_tool')])
        _compile_save(anim, save)
        changed.append(anim.get_path_name())
    unreal.log(LOG + 'Saved portable world-space panel and launcher: ' + ', '.join(changed))
    return {'success': True, 'changed_assets': changed}



def _instance(widget=None):
    if widget is not None:
        return widget
    bp = unreal.load_asset(ASSET_PATH)
    instance = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp) if bp else None
    if instance is None:
        raise RuntimeError('Open World Space Baker from Anim Tools first.')
    return instance


def _control(widget, name):
    obj = widget.get_editor_property(name)
    if obj is None:
        raise RuntimeError('World Space Baker is missing ' + name)
    return obj


def _state(widget):
    result = _SESSIONS.setdefault(widget.get_path_name(), {})
    for key, value in {'rigs': {}, 'job': None, 'last_cache': None, 'mode': 'Anim', 'range_mode': 'time_slider', 'expanded': False, 'updating': False, 'cancel_requested': False}.items():
        result.setdefault(key, value)
    return result


def _path(obj):
    return obj.get_path_name() if hasattr(obj, 'get_path_name') else str(obj or '')


def _status(widget, message):
    _control(widget, 'WSMStatus').set_text(str(message))
    unreal.log(LOG + str(message))
    return str(message)


def _parents(widget):
    values = [v.strip() for v in str(_control(widget, 'WSMProtectedMover').get_text()).split(',') if v.strip()]
    if not values:
        raise RuntimeError('Enter the parent controls to zero in Options.')
    return list(dict.fromkeys(values))


def _axes(widget, kind):
    if _control(widget, 'WSM' + kind + 'All').is_checked():
        return ['x', 'y', 'z']
    return [a.lower() for a in ('X', 'Y', 'Z') if _control(widget, 'WSM' + kind + a).is_checked()]


def _frame_field(widget, name):
    value = str(_control(widget, name).get_text()).strip()
    try:
        number = int(value)
    except ValueError:
        raise RuntimeError('Start and End must be integer frames.')
    if str(number) != value.lstrip('+'):
        raise RuntimeError('Start and End must be integer frames.')
    return number


def _range_options(widget):
    mode = _state(widget)['range_mode']
    result = {'range_mode': mode}
    if mode == 'start_end':
        result.update(start_frame=_frame_field(widget, 'WSMStart'), end_frame=_frame_field(widget, 'WSMEnd'))
    return result


def _chosen_rig(widget, required=True):
    label = str(_control(widget, 'WSMRig').get_selected_option())
    path = _state(widget)['rigs'].get(label)
    rig = unreal.find_object(None, path) if path else None
    if required and rig is None:
        raise RuntimeError('Choose the intended character rig in Options, then Refresh.')
    return rig


def _rig_label(seq, rig):
    for proxy in unreal.ControlRigSequencerLibrary.get_control_rigs(seq):
        if proxy.control_rig != rig:
            continue
        matches = [b for b in seq.get_bindings() if proxy.track in list(b.get_tracks())]
        if matches:
            names = []
            binding = matches[0]
            for _ in range(6):
                if not binding.is_valid():
                    break
                names.append(str(binding.get_display_name()))
                binding = binding.get_parent()
            return ' / '.join(reversed(names)) + ' | ' + rig.get_name()
    return rig.get_name() + ' | ' + rig.get_path_name().split(':')[-1]


def _selected_cache(widget):
    path = str(_control(widget, 'WSMCache').get_selected_option()).strip()
    if not path:
        raise RuntimeError('Save motion first, or choose a saved capture in Options.')
    return path


def _refresh_caches(widget, desired=None):
    state = _state(widget)
    box = _control(widget, 'WSMCache')
    desired = desired or str(box.get_selected_option()) or state.get('last_cache')
    state['updating'] = True
    try:
        box.clear_options()
        rows = _core().list_caches()
        if isinstance(rows, dict):
            rows = rows.get('caches', [])
        values = []
        for row in rows or []:
            if isinstance(row, dict):
                row = row.get('cache_asset') or row.get('asset_path') or row.get('path')
            path = _path(row)
            if path and path not in values:
                values.append(path)
                box.add_option(path)
        # A pinned reviewed capture may live outside the default cache folder.
        # Keep it selectable only after validating its source-sequence context.
        if desired and desired not in values:
            try:
                info = _core().inspect_cache(desired)
                focused = unreal.LevelSequenceEditorBlueprintLibrary.get_focused_level_sequence()
                if focused is not None and info.get('sequence') == focused.get_path_name():
                    values.append(desired)
                    box.add_option(desired)
            except Exception:
                pass
        if desired in values:
            box.set_selected_option(desired)
        elif len(values) == 1:
            box.set_selected_option(values[0])
    finally:
        state['updating'] = False


def _summary(widget):
    label = str(_control(widget, 'WSMRig').get_selected_option())
    character = label.split(' | ')[0] if label else 'Choose a character in Options'
    preset = str(_control(widget, 'WSMPreset').get_selected_option()) or 'Body + IK'
    parent_count = len(_parents(widget))
    _control(widget, 'WSMSelection').set_text(character + '\n' + preset + '  •  Zero ' + str(parent_count) + ' parent offsets')


def _paint_modes(widget):
    state = _state(widget)
    state['updating'] = True
    try:
        for name, label, selected in [
            ('WSMAnimMode', 'Anim', state['mode'] == 'Anim'),
            ('WSMPoseMode', 'Pose', state['mode'] == 'Pose'),
            ('WSMRangeSlider', 'Time Slider', state['range_mode'] == 'time_slider'),
            ('WSMRangeManual', 'Start/End', state['range_mode'] == 'start_end'),
            ('WSMRangeCurves', 'Curve Length', state['range_mode'] == 'curve_length'),
        ]:
            _control(widget, name + 'Label').set_text(('● ' if selected else '○ ') + label)
        visible = state['mode'] == 'Anim' and state['range_mode'] == 'start_end'
        _control(widget, 'WSMRangeRow').set_visibility(unreal.SlateVisibility.VISIBLE if visible else unreal.SlateVisibility.COLLAPSED)
        _control(widget, 'WSMAdvanced').set_visibility(unreal.SlateVisibility.VISIBLE if state['expanded'] else unreal.SlateVisibility.COLLAPSED)
        _control(widget, 'WSMOptionsLabel').set_text('Options (open)' if state['expanded'] else 'Options')
    finally:
        state['updating'] = False


def _busy(widget):
    job = _state(widget).get('job')
    return bool(job and _core().status(job).get('state') == 'running')


def _set_busy(widget, busy):
    for name, _, _ in BUTTONS:
        if name != 'WSMCancel':
            _control(widget, name).set_is_enabled(not busy)
    for name in ['WSMRig', 'WSMPreset', 'WSMProtectedMover', 'WSMStart', 'WSMEnd', 'WSMCache']:
        _control(widget, name).set_is_enabled(not busy)
    for kind in ('T', 'R'):
        for axis in ('All', 'X', 'Y', 'Z'):
            _control(widget, 'WSM' + kind + axis).set_is_enabled(not busy)
    for name in ('WSMRangeSlider', 'WSMRangeManual', 'WSMRangeCurves'):
        _control(widget, name).set_is_enabled(not busy and _state(widget)['mode'] == 'Anim')
    cancel_button = _control(widget, 'WSMCancel')
    cancel_button.set_is_enabled(bool(busy))
    cancel_button.set_visibility(unreal.SlateVisibility.VISIBLE if busy else unreal.SlateVisibility.COLLAPSED)


def refresh(widget=None):
    instance = _instance(widget)
    state = _state(instance)
    try:
        if _busy(instance):
            return _status(instance, 'Wait for the running operation or Cancel.')
        seq = unreal.LevelSequenceEditorBlueprintLibrary.get_focused_level_sequence()
        if seq is None:
            raise RuntimeError('Focus the character animation sequence and pause Sequencer.')
        box = _control(instance, 'WSMRig')
        old = str(box.get_selected_option())
        rigs = list(_core().focused_rigs())
        labels = {}
        for rig in rigs:
            label = _rig_label(seq, rig)
            if label in labels:
                label += ' [' + rig.get_path_name().split(':')[-1] + ']'
            labels[label] = rig.get_path_name()
        state['updating'] = True
        state['rigs'] = labels
        box.clear_options()
        for label in labels:
            box.add_option(label)
        selected = [r for r in rigs if _core().selected_controls(r)]
        if old in labels:
            box.set_selected_option(old)
        elif len(selected) == 1:
            box.set_selected_option(next(k for k, v in labels.items() if v == selected[0].get_path_name()))
        elif len(rigs) == 1:
            box.set_selected_option(next(iter(labels)))
        for name, value in [('WSMStart', seq.get_playback_start()), ('WSMEnd', seq.get_playback_end() - 1)]:
            if not str(_control(instance, name).get_text()).strip():
                _control(instance, name).set_text(str(value))
        state['updating'] = False
        _refresh_caches(instance)
        _paint_modes(instance)
        _set_busy(instance, False)
        _summary(instance)
        return _status(instance, 'Ready. Save motion, then Apply.')
    except Exception as exc:
        state['updating'] = False
        return _status(instance, str(exc))


def _choose(widget, field, value):
    instance = _instance(widget)
    if _busy(instance):
        return _status(instance, 'Wait for the running operation or Cancel.')
    _state(instance)[field] = value
    _paint_modes(instance)
    _set_busy(instance, False)
    if field == 'mode' and value == 'Pose':
        _status(instance, 'Pose: save and reapply a single frame.')
    return instance


def choose_anim(widget=None): return _choose(widget, 'mode', 'Anim')
def choose_pose(widget=None): return _choose(widget, 'mode', 'Pose')
def range_time_slider(widget=None): return _choose(widget, 'range_mode', 'time_slider')
def range_start_end(widget=None): return _choose(widget, 'range_mode', 'start_end')
def range_curve_length(widget=None): return _choose(widget, 'range_mode', 'curve_length')


def toggle_options(widget=None):
    instance = _instance(widget)
    state = _state(instance)
    state['expanded'] = not state['expanded']
    _paint_modes(instance)
    return instance


def _start(widget, result, kind):
    if not isinstance(result, dict):
        raise RuntimeError('The baker returned an invalid operation result.')
    state = _state(widget)
    state.update(job=result.get('id'), kind=kind, cancel_requested=False)
    if result.get('cache_asset'):
        state['last_cache'] = _path(result['cache_asset'])
    _set_busy(widget, result.get('state') == 'running')
    _ensure_poll()
    return _status(widget, result.get('message') or 'Started.')


def capture(widget=None):
    instance = _instance(widget)
    try:
        if _busy(instance):
            raise RuntimeError('Wait for the running operation or Cancel.')
        rig = _chosen_rig(instance)
        preset = str(_control(instance, 'WSMPreset').get_selected_option())
        names = None if preset == 'Body + IK' else list(_core().selected_controls(rig))
        if names == []:
            raise RuntimeError('Select the controls to save, or choose Body + IK in Options.')
        t, r = _axes(instance, 'T'), _axes(instance, 'R')
        if not t and not r:
            raise RuntimeError('Choose at least one translation or rotation axis.')
        result = _core().capture(rig=rig, controls=names, preset='body_ik' if names is None else None,
                                 zero_parents=_parents(instance), mode=_state(instance)['mode'],
                                 translation_axes=t, rotation_axes=r, **_range_options(instance))
        return _start(instance, result, 'capture')
    except Exception as exc:
        return _status(instance, 'Save blocked: ' + str(exc))


def apply_capture(widget=None):
    instance = _instance(widget)
    try:
        if _busy(instance):
            raise RuntimeError('Wait for the running operation or Cancel.')
        cache = _selected_cache(instance)
        metadata = _core().inspect_cache(cache)
        saved_parents = metadata.get('zero_parents')
        if saved_parents and {str(n).lower() for n in saved_parents} != {n.lower() for n in _parents(instance)}:
            raise RuntimeError('This capture records different parents. Choose its parents in Options or Save again.')
        sections = list(unreal.LevelSequenceEditorBlueprintLibrary.get_selected_sections())
        if len(sections) > 1:
            raise RuntimeError('Select just one intended Control Rig section, or clear section selection.')
        result = _core().apply(cache_asset=cache, rig=_chosen_rig(instance, False),
                               destination_section=sections[0] if sections else None,
                               mode=_state(instance)['mode'], translation_axes=_axes(instance, 'T'),
                               rotation_axes=_axes(instance, 'R'), **_range_options(instance))
        return _start(instance, result, 'apply')
    except Exception as exc:
        return _status(instance, 'Apply blocked: ' + str(exc))


def _companion(action, widget=None):
    instance = _instance(widget)
    try:
        if _busy(instance):
            raise RuntimeError('Wait for the running operation or Cancel.')
        cache = _selected_cache(instance)
        result = getattr(_core(), action)(cache)
        if isinstance(result, dict):
            message = result.get('message') or ('Completed.' if result.get('success', True) else 'The operation could not complete.')
        else:
            message = str(result)
        _summary(instance)
        return _status(instance, message)
    except Exception as exc:
        return _status(instance, str(exc))


def delete_capture(widget=None): return _companion('delete_capture', widget)
def select_locs(widget=None): return _companion('select_locs', widget)
def select_ctrls(widget=None): return _companion('select_controls', widget)


def cancel(widget=None):
    instance = _instance(widget)
    try:
        state = _state(instance)
        job = state.get('job')
        if not job or not _core().cancel(job):
            state.update(job=None, cancel_requested=False)
            _set_busy(instance, False)
            return _status(instance, 'No running operation.')
        state['cancel_requested'] = True
        _set_busy(instance, True)
        _ensure_poll()
        return _status(instance, 'Cancel requested; restoring...')
    except Exception as exc:
        return _status(instance, 'Cancel: ' + str(exc))


def _tick(delta):
    _POLL['elapsed'] += float(delta)
    if _POLL['elapsed'] < .2:
        return
    _POLL['elapsed'] = 0.0
    for path, state in list(_SESSIONS.items()):
        instance = unreal.find_object(None, path)
        if instance is None:
            _SESSIONS.pop(path, None)
            continue
        job = state.get('job')
        if not job:
            continue
        try:
            info = _core().status(job)
            running = info.get('state') == 'running'
            message = str(info.get('message') or info.get('state') or '')
            if running and state.get('cancel_requested'):
                message = 'Cancel requested; restoring...'
            elif info.get('state') == 'succeeded' and state.get('kind') == 'capture':
                message = 'Saved. Apply will zero the parent offsets and restore motion.'
            _control(instance, 'WSMStatus').set_text((str(round(float(info.get('progress', 0)) * 100)) + '%  ' if running else '') + message)
            _set_busy(instance, running)
            if not running:
                cache = info.get('cache_asset') or (info.get('result') or {}).get('cache_asset')
                if cache:
                    state['last_cache'] = _path(cache)
                    _refresh_caches(instance, state['last_cache'])
                state.update(job=None, cancel_requested=False)
                _summary(instance)
        except Exception as exc:
            _control(instance, 'WSMStatus').set_text(str(exc))
    if not _SESSIONS and _POLL['handle'] is not None:
        unreal.unregister_slate_post_tick_callback(_POLL['handle'])
        _POLL['handle'] = None


def _ensure_poll():
    if _POLL['handle'] is None:
        _POLL['handle'] = unreal.register_slate_post_tick_callback(_tick)


def _make_callback(widget_path, action):
    def callback():
        widget = unreal.find_object(None, widget_path)
        if widget is not None:
            open_tool() if action == 'open_tool' else globals()[action](widget)
    return callback


def _make_mask_callback(widget_path, kind, axis):
    def callback(is_checked):
        widget = unreal.find_object(None, widget_path)
        if widget is None or _state(widget).get('updating'):
            return
        state = _state(widget)
        state['updating'] = True
        try:
            if is_checked and axis == 'All':
                for other in ('X', 'Y', 'Z'):
                    _control(widget, 'WSM' + kind + other).set_is_checked(False)
            elif is_checked:
                _control(widget, 'WSM' + kind + 'All').set_is_checked(False)
        finally:
            state['updating'] = False
    return callback


def _make_cache_callback(widget_path):
    def callback(selected_item, selection_type):
        widget = unreal.find_object(None, widget_path)
        if widget is None or _state(widget).get('updating') or not str(selected_item):
            return
        try:
            data = _core().inspect_cache(str(selected_item))
            parents = data.get('zero_parents')
            if parents:
                _control(widget, 'WSMProtectedMover').set_text(', '.join(str(n) for n in parents))
            mode = str(data.get('mode') or 'Anim')
            _state(widget)['mode'] = 'Pose' if mode.lower() == 'pose' else 'Anim'
            _paint_modes(widget)
            _set_busy(widget, False)
            _summary(widget)
        except Exception as exc:
            _status(widget, str(exc))
    return callback


def _make_rig_callback(widget_path):
    def callback(selected_item, selection_type):
        widget = unreal.find_object(None, widget_path)
        if widget is not None and not _state(widget).get('updating'):
            try:
                _summary(widget)
            except Exception:
                pass
    return callback


def _bind_delegate(widget, name, event, callback):
    key = (widget.get_path_name(), name, event)
    delegate = getattr(_control(widget, name), event)
    previous = _BINDINGS.get(key)
    if previous is not None:
        delegate.remove_callable(previous)
    delegate.add_callable(callback)
    _BINDINGS[key] = callback


def _native_list(path):
    try:
        bp = unreal.load_asset(path)
        return json.loads(str(unreal.EditorAssetLibrary.get_metadata_tag(bp, NATIVE_TAG)) or '[]')
    except Exception:
        return []


def runtime_control_report(widget):
    """Check generated runtime fields, not just Designer/source widget names."""
    names = {'WSMRangeRow', 'WSMAdvanced', 'WSMSelection', 'WSMStatus', 'WSMRig',
             'WSMPreset', 'WSMProtectedMover', 'WSMStart', 'WSMEnd', 'WSMCache'}
    names.update(name for name, _, _ in BUTTONS)
    names.update(name + 'Label' for name, _, _ in BUTTONS)
    names.update('WSM' + kind + axis for kind in ('T', 'R') for axis in ('All', 'X', 'Y', 'Z'))
    missing = []
    for name in sorted(names):
        try:
            _control(widget, name)
        except Exception:
            missing.append(name)
    return {'success': not missing, 'checked': len(names), 'missing': missing}

def initialize(widget):
    if widget is None:
        raise RuntimeError('World Space Baker initializer received no widget.')
    report = runtime_control_report(widget)
    if not report['success']:
        message = 'World Space Baker panel needs a setup refresh: ' + ', '.join(report['missing'])
        unreal.log_warning(LOG + message)
        try:
            _status(widget, message)
        except Exception:
            pass
        return False
    native = _native_list(ASSET_PATH)
    for name, _, action in BUTTONS:
        if name not in native:
            _bind_delegate(widget, name, 'on_clicked', _make_callback(widget.get_path_name(), action))
    for kind in ('T', 'R'):
        for axis in ('All', 'X', 'Y', 'Z'):
            name = 'WSM' + kind + axis
            # Resolve current-engine editor resources at runtime for portability.
            _neutral_checkbox(_control(widget, name))
            _bind_delegate(widget, name, 'on_check_state_changed', _make_mask_callback(widget.get_path_name(), kind, axis))
    _bind_delegate(widget, 'WSMCache', 'on_selection_changed', _make_cache_callback(widget.get_path_name()))
    _bind_delegate(widget, 'WSMRig', 'on_selection_changed', _make_rig_callback(widget.get_path_name()))
    _bind_delegate(widget, 'WSMPreset', 'on_selection_changed', _make_rig_callback(widget.get_path_name()))
    _paint_modes(widget)
    _set_busy(widget, _busy(widget))
    _ensure_poll()
    refresh(widget)
    return True


def initialize_launcher(widget):
    if widget is None:
        raise RuntimeError('World Space Baker launcher initializer received no widget.')
    if 'WSMOpenButton' not in _native_list(ANIM_TOOLS_PATH):
        _bind_delegate(widget, 'WSMOpenButton', 'on_clicked', _make_callback(widget.get_path_name(), 'open_tool'))


def open_tool():
    bp = unreal.load_asset(ASSET_PATH)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('The World Space Baker panel is not installed.')
    subsystem = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem)
    instance = subsystem.find_utility_widget_from_blueprint(bp) or subsystem.spawn_and_register_tab(bp)
    if initialize(instance) is False:
        raise RuntimeError('World Space Baker saved widget needs setup.apply() to refresh its runtime fields.')
    return instance