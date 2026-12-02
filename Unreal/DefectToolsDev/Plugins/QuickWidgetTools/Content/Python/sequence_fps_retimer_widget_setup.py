"""Add the focused-sequence FPS retimer to the saved Anim Tools widget.

Run apply() in Unreal Editor after editing this setup. Existing tool controls and
Construct logic are retained. Normal users only need the saved widget/plugin.
"""

import unreal


ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_07_Anim_Tools"
INITIALIZE_TOKEN = "sequence_fps_retimer_ui.initialize"
INITIALIZE_SCRIPT = (
    "import importlib, unreal, sequence_fps_retimer, sequence_fps_retimer_ui\n"
    "importlib.reload(sequence_fps_retimer)\n"
    "importlib.reload(sequence_fps_retimer_ui)\n"
    "sequence_fps_retimer_ui.initialize(unreal.find_object(None, widget_path))"
)


def _find(bp, name):
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ":WidgetTree." + name))


def _add(bp, widget_class, name, parent_name):
    widget = _find(bp, name)
    if widget is None:
        widget = unreal.EditorUtilityLibrary.add_source_widget(bp, widget_class, name, parent_name)
    if not isinstance(widget, widget_class):
        raise RuntimeError("Wrong or missing retimer control: " + name)
    parent = _find(bp, parent_name)
    if widget.get_parent() != parent:
        raise RuntimeError("Retimer control has an unexpected parent: " + name)
    widget.modify()
    return widget


def _variable(widget):
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        "SetBoolPropertyByName", (widget, "bIsVariable", True)
    )


def _text(bp, name, parent_name, text, size=11):
    widget = _add(bp, unreal.TextBlock, name, parent_name)
    widget.set_text(text)
    font = widget.get_editor_property("font")
    font.set_editor_property("size", size)
    widget.set_editor_property("font", font)
    return widget


def _connect(output_pin, input_pin):
    if input_pin in output_pin.list_connected_pins():
        return
    if not output_pin.try_create_connection(input_pin):
        raise RuntimeError("Could not connect the FPS retimer's initialization nodes")


def _append_initializer(construct, initializer):
    """Append once after a linear Construct flow without replacing user links."""
    current = construct
    visited = set()
    while current != initializer:
        key = current.get_path_name()
        if key in visited:
            raise RuntimeError("Construct has a cycle; the existing flow was not changed.")
        visited.add(key)
        then_pin = current.find_then_pin()
        if not then_pin.is_valid():
            raise RuntimeError("Construct has branching or terminal logic; append the retimer initializer manually.")
        connected = list(then_pin.list_connected_pins())
        if not connected:
            _connect(then_pin, initializer.find_execute_pin())
            return
        if len(connected) != 1:
            raise RuntimeError("Construct has branching flow; the existing connections were not changed.")
        current = connected[0].get_owning_node()


def _initializer(graph, bp):
    matches = [
        node for node in graph.list_all_nodes()
        if node.get_class().get_name() == "K2Node_ExecutePythonScript"
        and INITIALIZE_TOKEN in node.find_input_pin("PythonScript").get_pin_value()
    ]
    if len(matches) > 1:
        raise RuntimeError("Multiple FPS retimer initializers exist; inspect the Anim Tools graph.")
    node = matches[0] if matches else graph.create_node_from_name(
        "Python|Execution|ExecutePythonScript", unreal.Vector2D(400, 208), []
    )
    if node is None:
        raise RuntimeError("Could not create the FPS retimer's Execute Python Script node")
    node.modify()
    # Only the managed initializer is touched. Clear old custom arguments before
    # adding our single string argument so reconstructed nodes retain no pins.
    if [str(name) for name in node.get_editor_property("inputs")] != ["WidgetPath"]:
        for name in node.get_editor_property("inputs"):
            node.find_input_pin(str(name)).break_pin_links()
        node.set_editor_property("inputs", ["WidgetPath"])
    if list(node.get_editor_property("outputs")):
        for name in node.get_editor_property("outputs"):
            node.find_output_pin(str(name)).break_pin_links()
        node.set_editor_property("outputs", [])
    if not node.find_input_pin("PythonScript").set_pin_value(INITIALIZE_SCRIPT):
        raise RuntimeError("Could not set the FPS retimer initialization script")

    # Connecting literal Self directly to Execute Python Script is not supported
    # by UE5.8's custom thunk. Materialize a native string return instead.
    path_links = list(node.find_input_pin("WidgetPath").list_connected_pins())
    if len(path_links) > 1:
        raise RuntimeError("The FPS retimer's WidgetPath has multiple connections.")
    if path_links:
        path_node = path_links[0].get_owning_node()
        if path_node.get_node_title() != "Get Object Path String":
            raise RuntimeError("The FPS retimer's WidgetPath is connected to an unexpected node.")
    else:
        path_node = graph.create_node_from_name(
            "Utilities|GetObjectPathString", unreal.Vector2D(120, 400), []
        )
    if path_node is None:
        raise RuntimeError("Could not create the FPS retimer widget-path bridge")
    self_links = list(path_node.find_input_pin("Object").list_connected_pins())
    if self_links:
        self_node = self_links[0].get_owning_node()
        if self_node.get_class().get_name() != "K2Node_Self":
            raise RuntimeError("The FPS retimer widget-path bridge has an unexpected object source.")
    else:
        self_nodes = [n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_Self"]
        if self_nodes:
            self_node = self_nodes[0]
        else:
            actions = [name for name in graph.list_available_nodes([])
                       if "getareferencetoself" in name.replace(" ", "").lower()]
            if len(actions) != 1:
                raise RuntimeError("Could not identify the Self-reference graph action")
            self_node = graph.create_node_from_name(actions[0], unreal.Vector2D(-120, 400), [])
    _connect(self_node.find_output_pin("self"), path_node.find_input_pin("Object"))
    _connect(path_node.find_output_pin("ReturnValue"), node.find_input_pin("WidgetPath"))

    construct = graph.find_event_node("Construct")
    if construct is None:
        construct = unreal.BlueprintEditorLibrary.add_event_override(bp, "Construct", unreal.IntPoint(0, 208))
    _append_initializer(construct, node)


def apply():
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None:
        raise RuntimeError("The Anim Tools widget was not found")
    root = _find(bp, "GridPanel_0")
    if not isinstance(root, unreal.GridPanel):
        raise RuntimeError("Anim Tools no longer has the expected GridPanel_0 root")
    bp.modify()

    container = _add(bp, unreal.SizeBox, "SequenceFPSRetimerContainer", root.get_name())
    container.set_width_override(480)
    root_slot = container.get_editor_property("slot")
    root_slot.set_row(4)
    root_slot.set_column(0)
    root_slot.set_column_span(2)
    root_slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_LEFT)
    root_slot.set_padding(unreal.Margin(8, 14, 8, 14))
    panel = _add(bp, unreal.VerticalBox, "SequenceFPSRetimerPanel", container.get_name())
    _text(bp, "SequenceFPSRetimerTitle", panel.get_name(), "Sequence FPS Retimer", 14)
    description = _text(
        bp, "SequenceFPSDescription", panel.get_name(),
        "Retimes the sequence currently focused in Sequencer."
    )
    description.set_auto_wrap_text(True)
    description.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    inputs = _add(bp, unreal.GridPanel, "SequenceFPSInputs", panel.get_name())
    for row, name, label_text, default, hint in (
        (0, "FramePivotPoint", "Frame Pivot Point", "0", "0"),
        (1, "TargetFPS", "Target FPS", "24", "24 or 24000/1001"),
    ):
        label = _text(bp, name + "Label", inputs.get_name(), label_text)
        label_slot = label.get_editor_property("slot")
        label_slot.set_row(row)
        label_slot.set_column(0)
        label_slot.set_padding(unreal.Margin(0, 4, 12, 4))
        label_slot.set_vertical_alignment(unreal.VerticalAlignment.V_ALIGN_CENTER)
        field = _add(bp, unreal.EditableTextBox, name, inputs.get_name())
        _variable(field)
        if not str(field.get_text()).strip():
            field.set_text(default)
        field.set_hint_text(hint)
        field.set_editor_property("minimum_desired_width", 160)
        field_slot = field.get_editor_property("slot")
        field_slot.set_row(row)
        field_slot.set_column(1)
        field_slot.set_padding(unreal.Margin(0, 4, 0, 4))
    pivot_hint = _text(
        bp, "SequenceFPSPivotHint", panel.get_name(),
        "Pivot uses target-FPS frames. Use 0 to keep frame numbers."
    )
    pivot_hint.set_auto_wrap_text(True)
    pivot_hint.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    button = _add(bp, unreal.EditorUtilityButton, "ConvertFPSButton", panel.get_name())
    _variable(button)
    reference = _find(bp, "MHPickerButton")
    if reference is not None:
        button.set_style(reference.get_editor_property("widget_style"))
        button.set_background_color(reference.get_editor_property("background_color"))
    _text(bp, "ConvertFPSLabel", button.get_name(), "Convert FPS")
    button.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    status = _text(
        bp, "SequenceFPSStatus", panel.get_name(),
        "Converts the focused sequence; leaves it unsaved. One Undo reverts it."
    )
    _variable(status)
    status.set_auto_wrap_text(True)
    status.set_editor_property("wrap_text_at", 460)

    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("The FPS retimer controls failed to compile")
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    _initializer(graph, bp)
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("The FPS retimer graph failed to compile")
    errors = graph.list_nodes_with_errors()
    if errors:
        raise RuntimeError("Anim Tools graph errors: " + str(errors))
    if not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the Anim Tools widget")
    unreal.log("[SequenceFPSRetimer] Saved Anim Tools controls and initialization; existing tools preserved.")
    return bp


if __name__ == "__main__":
    apply()
