"""Maintain the saved Misc Tools recovery controls and their Python nodes.

Run apply() in the Unreal editor after changing this setup. Normal users only
need the saved widget; this module is not invoked by its recovery button.
"""

import unreal


ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_10_Misc_Tools"
RECOVER_SCRIPT = (
    "import importlib, recover_restored_assets, recover_restored_assets_ui\n"
    "importlib.reload(recover_restored_assets)\n"
    "importlib.reload(recover_restored_assets_ui)\n"
    "recover_restored_assets_ui.recover()"
)
INITIALIZE_SCRIPT = (
    "import importlib, unreal, recover_restored_assets_ui\n"
    "importlib.reload(recover_restored_assets_ui)\n"
    "recover_restored_assets_ui.initialize(unreal.find_object(None, widget_path))"
)


def _find(bp, name):
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ":WidgetTree." + name))


def _add(bp, cls, name, parent):
    widget = _find(bp, name)
    if widget is None:
        widget = unreal.EditorUtilityLibrary.add_source_widget(bp, cls, name, parent)
    if not isinstance(widget, cls):
        raise RuntimeError("Wrong or missing widget: " + name)
    if widget.get_parent() is None and parent != "None":
        _find(bp, parent).add_child(widget)
    widget.modify()
    return widget


def _text(bp, name, parent, text, size=11):
    widget = _add(bp, unreal.TextBlock, name, parent)
    widget.set_text(text)
    font = widget.get_editor_property("font")
    font.set_editor_property("size", size)
    widget.set_editor_property("font", font)
    return widget


def _variable(widget):
    # The designer flag is protected from generic editor-property assignment.
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        "SetBoolPropertyByName", (widget, "bIsVariable", True)
    )


def _connect(output, input_pin):
    if not output.try_create_connection(input_pin):
        raise RuntimeError("Could not connect recovery widget nodes")


def _script_node(graph, event, code, position):
    linked = list(event.find_then_pin().list_connected_pins())
    node = linked[0].get_owning_node() if linked else None
    if node is None:
        node = graph.create_node_from_name(
            "Python|Execution|ExecutePythonScript", unreal.Vector2D(*position), []
        )
        if node is None:
            raise RuntimeError("Could not create Execute Python Script")
        _connect(event.find_then_pin(), node.find_execute_pin())
    if node.get_class().get_name() != "K2Node_ExecutePythonScript":
        raise RuntimeError("Recovery event is connected to an unexpected node")
    node.modify()
    if not node.find_input_pin("PythonScript").set_pin_value(code):
        raise RuntimeError("Could not set the recovery Python script")
    return node


def apply():
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None:
        raise RuntimeError("Misc Tools widget was not found")
    button = _find(bp, "RecoverRestoredButton")
    panel = _find(bp, "RestoredAssetRecoveryPanel")
    if button is None:
        parent_name = panel.get_name() if panel else "GridPanel_0"
        button = _add(bp, unreal.EditorUtilityButton, "RecoverRestoredButton", parent_name)
        _variable(button)
        _text(bp, "RecoverRestoredLabel", button.get_name(), "Recover Restored Asset")
    bp.modify()
    if button.get_children_count() == 0:
        _text(bp, "RecoverRestoredLabel", button.get_name(), "Recover Restored Asset")
    reference_button = _find(bp, "EditorUtilityButton_FrameRangeAlign")
    if reference_button:
        button.set_style(reference_button.get_editor_property("widget_style"))
        button.set_background_color(reference_button.get_editor_property("background_color"))
    if panel is None:
        parent = button.get_parent()
        if not isinstance(parent, unreal.GridPanel):
            raise RuntimeError("Expected the existing recovery button in the Misc Tools grid")
        old_slot = button.get_editor_property("slot")
        row = old_slot.get_editor_property("row")
        column = old_slot.get_editor_property("column")
        panel = _add(bp, unreal.VerticalBox, "RestoredAssetRecoveryPanel", parent.get_name())
        slot = panel.get_editor_property("slot")
        slot.set_row(row)
        slot.set_column(column)
        slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_FILL)
        slot.set_padding(unreal.Margin(8, 14, 8, 8))

    title = _text(bp, "RestoredAssetTitle", panel.get_name(), "Recover Restored Asset", 14)
    description = _text(
        bp, "RestoredAssetDescription", panel.get_name(),
        "Choose a restored .uasset from this project's Content folder."
    )
    description.set_auto_wrap_text(True)
    description.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    path_box = _add(bp, unreal.SizeBox, "RestoredAssetPathContainer", panel.get_name())
    path_box.set_width_override(480)
    path_row = _add(bp, unreal.HorizontalBox, "RestoredAssetPathRow", path_box.get_name())
    path = _add(bp, unreal.EditableTextBox, "RestoredAssetPath", path_row.get_name())
    _variable(path)
    path.set_hint_text("Full path to the restored .uasset")
    path.set_editor_property("minimum_desired_width", 360)
    path.get_editor_property("slot").set_size(
        unreal.SlateChildSize(value=1, size_rule=unreal.SlateSizeRule.FILL)
    )
    browse = _add(bp, unreal.EditorUtilityButton, "BrowseRestoredButton", path_row.get_name())
    _variable(browse)
    browse.get_editor_property("slot").set_padding(unreal.Margin(8, 0, 0, 0))
    _text(bp, "BrowseRestoredLabel", browse.get_name(), "Browse...")
    # EditableTextBox's desired width grows with the full filesystem path.
    # Constrain that row so a long shot path cannot push Browse off-screen.
    path_box.add_child(path_row)
    # Reparent in one step, after creating the other source widgets. Keeping the
    # original attached during construction preserves its tracked widget GUID.
    panel.add_child(button)
    button.get_editor_property("slot").set_padding(unreal.Margin(0, 8, 0, 8))
    if isinstance(button.get_child_at(0), unreal.TextBlock):
        button.get_child_at(0).set_text("Recover Restored Asset")
    status = _text(
        bp, "RestoredAssetStatus", panel.get_name(),
        "Repairs selected file in place; keeps its filename."
    )
    _variable(status)
    status.set_auto_wrap_text(True)
    status.set_editor_property("wrap_text_at", 520)

    # Keep setup repeatable without accumulating or reordering controls.
    for child in (title, description, path_box, button, status):
        child.remove_from_parent()
        panel.add_child(child)
    description.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    button.get_editor_property("slot").set_padding(unreal.Margin(0, 8, 0, 8))

    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("Recovery controls failed to compile")
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    events = [n for n in graph.list_all_nodes() if "On Clicked (RecoverRestoredButton)" == n.get_node_title()]
    if not events:
        events = [n for n in graph.list_all_nodes() if n.get_name() == "K2Node_ComponentBoundEvent_5"]
    if len(events) != 1:
        raise RuntimeError("Could not identify the existing RecoverRestoredButton event")
    _script_node(graph, events[0], RECOVER_SCRIPT, (144, 2992))

    # Bind the native file dialog from Construct; the standard graph action
    # database does not expose UMG component-bound events for new buttons.
    construct = graph.find_event_node("Construct")
    if construct is None:
        construct = unreal.BlueprintEditorLibrary.add_event_override(bp, "Construct", unreal.IntPoint(-400, 3320))
    initializer = _script_node(graph, construct, INITIALIZE_SCRIPT, (144, 3320))
    initializer.set_editor_property("inputs", ["WidgetPath"])
    self_nodes = [n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_Self"]
    if self_nodes:
        self_node = self_nodes[0]
    else:
        actions = [name for name in graph.list_available_nodes([]) if "self" in name.lower()]
        matches = [name for name in actions if "getareferencetoself" in name.replace(" ", "").lower()]
        if len(matches) != 1:
            raise RuntimeError("Could not identify Self-reference action: " + str(actions))
        self_node = graph.create_node_from_name(matches[0], unreal.Vector2D(-100, 3480), [])
    # Direct Self is not an addressable FProperty for ExecutePythonScript's
    # custom thunk in UE 5.8. A native function return supplies a real string
    # property and also avoids retaining the widget in Python module globals.
    path_nodes = [n for n in graph.list_all_nodes() if n.get_node_title() == "Get Object Path String"]
    path_node = path_nodes[0] if path_nodes else graph.create_node_from_name(
        "Utilities|GetObjectPathString", unreal.Vector2D(-100, 3480), []
    )
    if path_node is None:
        raise RuntimeError("Could not create the widget object-path node")
    _connect(self_node.find_output_pin("self"), path_node.find_input_pin("Object"))
    _connect(path_node.find_output_pin("ReturnValue"), initializer.find_input_pin("WidgetPath"))

    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("The recovery widget graph failed to compile")
    errors = graph.list_nodes_with_errors()
    if errors:
        raise RuntimeError("Misc Tools compilation errors: " + str(errors))
    if not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save Misc Tools")
    unreal.log("[RecoveryWidget] Saved Browse, path, status and recovery button wiring.")
    return bp


if __name__ == "__main__":
    apply()
