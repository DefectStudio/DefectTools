"""Author the saved Animation Utilities section in the existing Anim Tools widget.

Developer setup only: run apply() with UMGToolSet enabled while authoring.
The distributed widgets contain native OnClicked -> Execute Python Command
bindings. Opening Anim Tools never installs, rebuilds or edits these assets.
"""
from __future__ import annotations

import json
import unreal

ASSET_PATH = '/QuickWidgetTools/EditorWidgets/WBP_07_Anim_Tools'
CONTAINER_NAME = 'AnimationLibrariesContainer'
NATIVE_TAG = 'QuickWidgetTools.AnimationLibraries.NativeButtons'
COMMAND_FUNCTION = '/Script/PythonScriptPlugin.PythonScriptLibrary.ExecutePythonCommand'
BUTTONS = (
    ('PoseLibraryOpenButton', 'Anim Pose Library',
     'import pose_library\npose_library.open_tool()',
     'Browse, capture and apply shared hand, face and body poses or animation clips.'),
    ('WSMOpenButton', 'World Space Baker',
     'import world_space_motion_widget_setup\nworld_space_motion_widget_setup.open_tool()',
     'Save world motion, zero parent offsets, and bake preserved hips and IK motion.'),
    ('RagdollOpenButton', 'Ragdoll Baker',
     'import metahuman_ragdoll_baker_ui\nmetahuman_ragdoll_baker_ui.open_tool()',
     'Capture and bake MetaHuman ragdoll animation in the current project.'),
)


def _find(bp, name):
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ':WidgetTree.' + name))


def _add(bp, cls, name, parent):
    widget = _find(bp, name)
    if widget is None:
        widget = unreal.EditorUtilityLibrary.add_source_widget(bp, cls, name, parent)
    if not isinstance(widget, cls) or widget.get_parent() != _find(bp, parent):
        raise RuntimeError('Existing Anim Tools layout was retained: unexpected ' + name + ' class or parent.')
    widget.modify()
    return widget


def _variable(widget):
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        'SetBoolPropertyByName', (widget, 'bIsVariable', True))


def _text(bp, name, parent, text, size=11):
    widget = _add(bp, unreal.TextBlock, name, parent)
    widget.set_text(text)
    font = widget.get_editor_property('font')
    font.set_editor_property('size', size)
    widget.set_editor_property('font', font)
    return widget


def _next_free_row(root):
    row = 0
    for child in root.get_all_children():
        if child.get_name() == CONTAINER_NAME:
            continue
        slot = child.get_editor_property('slot')
        row = max(row, int(slot.get_editor_property('row'))
                  + max(1, int(slot.get_editor_property('row_span'))))
    return row


def _launcher_placement(bp, root):
    """Use verified free space below the known right-column subsequence panel."""
    artist = _find(bp, 'ArtistSubsequenceContainer')
    expected = isinstance(artist, unreal.SizeBox) and artist.get_parent() == root
    if expected:
        slot = artist.get_editor_property('slot')
        expected = (int(slot.get_editor_property('row')) == 0
                    and int(slot.get_editor_property('column')) == 2
                    and max(1, int(slot.get_editor_property('row_span'))) == 5
                    and max(1, int(slot.get_editor_property('column_span'))) == 1)
    end_row = max(6, _next_free_row(root))
    if expected:
        for child in root.get_all_children():
            if child.get_name() == CONTAINER_NAME:
                continue
            slot = child.get_editor_property('slot')
            row, col = int(slot.get_editor_property('row')), int(slot.get_editor_property('column'))
            rows = max(1, int(slot.get_editor_property('row_span')))
            columns = max(1, int(slot.get_editor_property('column_span')))
            if row < end_row and row + rows > 5 and col <= 2 < col + columns:
                expected = False
                break
    if expected:
        return 5, 2, 1, end_row - 5
    # A different artist layout is not inferred from names or screen positions.
    # Appending only our section is the guarded fallback; old rows stay intact.
    unreal.log_warning('[AnimationLibraries] Known right-column space is unavailable; '
                       'appending Animation Utilities after the existing grid rows.')
    return _next_free_row(root), 0, 2, 1

def _layout(bp):
    root = _find(bp, 'GridPanel_0')
    if not isinstance(root, unreal.GridPanel):
        raise RuntimeError('Anim Tools has no expected GridPanel_0; existing layout was retained.')
    row, column, column_span, row_span = _launcher_placement(bp, root)
    container = _add(bp, unreal.SizeBox, CONTAINER_NAME, root.get_name())
    _variable(container)
    container.set_width_override(480)
    slot = container.get_editor_property('slot')
    slot.set_row(row)
    slot.set_row_span(row_span)
    slot.set_column(column)
    slot.set_column_span(column_span)
    slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_LEFT)
    slot.set_vertical_alignment(unreal.VerticalAlignment.V_ALIGN_TOP)
    slot.set_padding(unreal.Margin(8, 12, 8, 14))
    panel = _add(bp, unreal.VerticalBox, 'AnimationLibrariesPanel', container.get_name())
    title = _text(bp, 'AnimationLibrariesTitle', panel.get_name(), 'Animation Utilities', 14)
    title.get_editor_property('slot').set_padding(unreal.Margin(0, 0, 0, 8))
    buttons = _add(bp, unreal.VerticalBox, 'AnimationLibrariesButtons', panel.get_name())
    reference = _find(bp, 'MHPickerButton')
    if reference is None:
        raise RuntimeError('The existing MHPickerButton style reference was not found.')
    for index, (name, label, _, hint) in enumerate(BUTTONS):
        button = _add(bp, unreal.EditorUtilityButton, name, buttons.get_name())
        _variable(button)
        button.set_style(reference.get_editor_property('widget_style'))
        button.set_background_color(reference.get_editor_property('background_color'))
        button.set_tool_tip_text(hint)
        label_widget = _text(bp, name + 'Label', button.get_name(), label)
        if reference.get_children_count():
            reference_label = reference.get_child_at(0)
            if isinstance(reference_label, unreal.TextBlock):
                label_widget.set_editor_property('font', reference_label.get_editor_property('font'))
                label_widget.set_color_and_opacity(reference_label.get_editor_property('color_and_opacity'))
        button_slot = button.get_editor_property('slot')
        button_slot.set_padding(unreal.Margin(0, 2, 0, 4))


def _events(graph, name):
    return [node for node in graph.list_all_nodes()
            if node.get_class().get_name() == 'K2Node_ComponentBoundEvent'
            and str(node.get_node_title()).replace(' ', '') == 'OnClicked(' + name + ')']


def _ensure_event(bp, graph, name):
    events = _events(graph, name)
    if not events:
        # UMGToolSet is needed only in the developer's authoring process. Saved
        # native button events have no UMGToolSet runtime dependency.
        tool_class = unreal.load_class(None, '/Script/UMGToolSet.UMGToolSet')
        if tool_class is None:
            raise RuntimeError('Author widget assets with -EnablePlugins=UMGToolSet, then run apply() again.')
        if not unreal.get_default_object(tool_class).call_method(
                'BindToEventProperty', args=(bp, 'OnClicked', name, unreal.Button.static_class())):
            raise RuntimeError('Could not create the native OnClicked event for ' + name)
        events = _events(graph, name)
    if len(events) != 1:
        raise RuntimeError('Expected exactly one OnClicked event for ' + name + '; existing graph was retained.')
    return events[0]


def _connect(output, input_pin):
    if any(pin.is_same_native_pin(input_pin) for pin in output.list_connected_pins()):
        return
    if input_pin.list_connected_pins() or not output.try_create_connection(input_pin):
        raise RuntimeError('Could not connect the animation tool command without replacing links.')


def _wire_click(bp, graph, name, text, index):
    event = _ensure_event(bp, graph, name)
    links = list(event.find_then_pin().list_connected_pins())
    if len(links) > 1:
        raise RuntimeError('Existing branching click graph was retained for ' + name)
    command = links[0].get_owning_node() if links else None
    if command is not None:
        if (command.get_class().get_name() != 'K2Node_CallFunction'
                or str(command.get_node_title()).replace(' ', '') != 'ExecutePythonCommand'
                or not command.find_input_pin('PythonCommand').is_valid()):
            raise RuntimeError('Existing custom click graph was retained for ' + name)
        # The saved literal remains an artist-editable command. Never replace it
        # when reapplying setup, including intentional local artist edits.
        return
    command = graph.add_call_function_node(COMMAND_FUNCTION)
    if command is None:
        raise RuntimeError('Could not create the Python command for ' + name)
    event.set_node_pos(unreal.IntPoint(0, 4700 + index * 220))
    command.set_node_pos(unreal.IntPoint(360, 4700 + index * 220))
    if not command.find_input_pin('PythonCommand').set_pin_value(text):
        raise RuntimeError('Could not set the Python command for ' + name)
    _connect(event.find_then_pin(), command.find_execute_pin())


def _compile(bp):
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError('Animation library widget compilation failed: ' + bp.get_path_name())
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'EventGraph')
    if graph is None or graph.list_nodes_with_errors():
        raise RuntimeError('Animation library widget has graph errors: ' + bp.get_path_name())
    return graph


def _save(bp, save):
    if save and not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + bp.get_path_name())


def apply(save=True):
    """Create the durable panel and append just this section; never edit animation.

    This explicit developer command is idempotent. It preserves existing
    controls, event graphs, edited command literals and Construct execution flow.
    """
    import world_space_motion_widget_setup as baker
    import metahuman_ragdoll_baker_ui as ragdoll
    import pose_library_widget_setup as pose
    anim = unreal.load_asset(ASSET_PATH)
    if not isinstance(anim, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('The existing Anim Tools utility widget was not found.')
    # Preflight layout ownership before creating or saving any feature asset.
    for name, _, _, _ in BUTTONS:
        existing = _find(anim, name)
        if existing is not None:
            parent = existing.get_parent()
            if parent is None or parent.get_name() != 'AnimationLibrariesButtons':
                raise RuntimeError('Existing ' + name + ' belongs to another layout; inspect before migration.')
    baker.apply(save=False, include_launcher=False)
    panel = unreal.load_asset(baker.ASSET_PATH)
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(panel, 'EventGraph')
    new_panel_events = {name for name, _, _ in baker.BUTTONS if not _events(graph, name)}
    for name, _, _ in baker.BUTTONS:
        _ensure_event(panel, graph, name)
    baker._native_buttons(panel, graph, [(name, function) for name, _, function in baker.BUTTONS])
    for index, (name, _, _) in enumerate(baker.BUTTONS):
        if name in new_panel_events:
            event = _events(graph, name)[0]
            event.set_node_pos(unreal.IntPoint(0, 4800 + index * 220))
            command = event.find_then_pin().list_connected_pins()[0].get_owning_node()
            command.set_node_pos(unreal.IntPoint(360, 4800 + index * 220))
    _compile(panel)
    ragdoll_result = ragdoll.apply(save=False)
    ragdoll_panel = unreal.load_asset(ragdoll.ASSET_PATH)
    ragdoll_graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(ragdoll_panel, 'EventGraph')
    for index, (name, _, action) in enumerate(ragdoll.BUTTONS):
        _wire_click(ragdoll_panel, ragdoll_graph, name,
                    'import metahuman_ragdoll_baker_ui\nmetahuman_ragdoll_baker_ui.' + action + '()', index)
    unreal.EditorAssetLibrary.set_metadata_tag(ragdoll_panel, ragdoll.NATIVE_TAG,
                                              json.dumps([row[0] for row in ragdoll.BUTTONS]))
    _compile(ragdoll_panel)
    pose_result = pose.apply(save=False)
    pose_panel = unreal.load_asset(pose.ASSET_PATH)
    _compile(pose_panel)
    anim.modify()
    _layout(anim)
    graph = _compile(anim)
    for index, (name, _, command, _) in enumerate(BUTTONS):
        _wire_click(anim, graph, name, command, index)
    unreal.EditorAssetLibrary.set_metadata_tag(anim, NATIVE_TAG,
                                              json.dumps([row[0] for row in BUTTONS]))
    _compile(anim)
    _save(panel, save)
    _save(pose_panel, save)
    _save(ragdoll_panel, save)
    _save(unreal.load_asset(ragdoll.TEMPLATE_PATH), save)
    _save(anim, save)
    changed = [anim.get_path_name(), panel.get_path_name()] + pose_result['changed_assets'] + ragdoll_result['changed_assets']
    unreal.log('[AnimationLibraries] Authored native Python launchers and tool panels: ' + ', '.join(changed))
    return {'success': True, 'changed_assets': changed,
            'native_launchers': [row[0] for row in BUTTONS],
            'baker_native_buttons': len(baker.BUTTONS),
            'ragdoll_native_buttons': len(ragdoll.BUTTONS),
            'pose_native_buttons': len(pose.BUTTONS)}