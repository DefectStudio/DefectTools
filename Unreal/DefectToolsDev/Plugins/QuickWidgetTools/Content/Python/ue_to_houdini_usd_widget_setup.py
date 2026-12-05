"""Save the USD launch button into Misc Tools. Run apply() in Unreal Editor."""

import unreal

ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_10_Misc_Tools"
INITIALIZE_TOKEN = "ue_to_houdini_usd_launcher.initialize"
INITIALIZE_SCRIPT = (
    "import unreal, ue_to_houdini_usd_launcher\n"
    "ue_to_houdini_usd_launcher.initialize(unreal.find_object(None, widget_path))"
)


def _find(bp, name):
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ":WidgetTree." + name))


def _add(bp, cls, name, parent):
    widget = _find(bp, name)
    if widget is None:
        widget = unreal.EditorUtilityLibrary.add_source_widget(bp, cls, name, parent)
    if not isinstance(widget, cls) or widget.get_parent() != _find(bp, parent):
        raise RuntimeError("Wrong class or parent for USD launch control: " + name)
    widget.modify()
    return widget


def _connect(output, input_pin):
    if input_pin not in output.list_connected_pins():
        if input_pin.list_connected_pins() or not output.try_create_connection(input_pin):
            raise RuntimeError("Could not connect the USD launcher without replacing links")


def _append(construct, initializer):
    current, visited = construct, set()
    while current != initializer:
        key = current.get_path_name()
        if key in visited:
            raise RuntimeError("Construct has a cycle; existing links were retained")
        visited.add(key)
        then_pin = current.find_then_pin()
        if not then_pin.is_valid():
            raise RuntimeError("Construct has terminal logic; existing links were retained")
        links = list(then_pin.list_connected_pins())
        if not links:
            _connect(then_pin, initializer.find_execute_pin())
            return
        if len(links) != 1:
            raise RuntimeError("Construct has branching logic; existing links were retained")
        current = links[0].get_owning_node()


def _initializer(bp, graph):
    matches = [n for n in graph.list_all_nodes()
               if n.get_class().get_name() == "K2Node_ExecutePythonScript"
               and INITIALIZE_TOKEN in n.find_input_pin("PythonScript").get_pin_value()]
    if len(matches) > 1:
        raise RuntimeError("More than one USD launcher initializer exists")
    node = matches[0] if matches else graph.create_node_from_name(
        "Python|Execution|ExecutePythonScript", unreal.Vector2D(640, 3320), [])
    if node is None:
        raise RuntimeError("Could not create the USD launcher Python node")
    node.modify()
    inputs = [str(n) for n in node.get_editor_property("inputs")]
    if not inputs:
        node.set_editor_property("inputs", ["WidgetPath"])
    elif inputs != ["WidgetPath"]:
        raise RuntimeError("USD launcher initializer has unexpected inputs")
    if list(node.get_editor_property("outputs")):
        raise RuntimeError("USD launcher initializer has unexpected outputs")
    if not node.find_input_pin("PythonScript").set_pin_value(INITIALIZE_SCRIPT):
        raise RuntimeError("Could not set the USD launch initialization script")

    # UE5.8's Python thunk needs a real string property, not a literal Self pin.
    paths = [n for n in graph.list_all_nodes() if n.get_node_title() == "Get Object Path String"]
    path_node = None
    for candidate in paths:
        links = list(candidate.find_input_pin("Object").list_connected_pins())
        if len(links) == 1 and links[0].get_owning_node().get_class().get_name() == "K2Node_Self":
            path_node = candidate
            break
    if path_node is None:
        path_node = graph.create_node_from_name(
            "Utilities|GetObjectPathString", unreal.Vector2D(120, 3660), [])
        selves = [n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_Self"]
        if path_node is None or not selves:
            raise RuntimeError("Could not find the Misc Tools Self-reference bridge")
        _connect(selves[0].find_output_pin("self"), path_node.find_input_pin("Object"))
    _connect(path_node.find_output_pin("ReturnValue"), node.find_input_pin("WidgetPath"))
    construct = graph.find_event_node("Construct")
    if construct is None:
        construct = unreal.BlueprintEditorLibrary.add_event_override(bp, "Construct", unreal.IntPoint(0, 3320))
    _append(construct, node)


def apply():
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None or not isinstance(_find(bp, "GridPanel_0"), unreal.GridPanel):
        raise RuntimeError("Misc Tools is missing its expected grid")
    bp.modify()
    button = _add(bp, unreal.EditorUtilityButton, "USDExportButton", "GridPanel_0")
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        "SetBoolPropertyByName", (button, "bIsVariable", True))
    reference = _find(bp, "EditorUtilityButton_FrameRangeAlign")
    if reference:
        button.set_style(reference.get_editor_property("widget_style"))
        button.set_background_color(reference.get_editor_property("background_color"))
    slot = button.get_editor_property("slot")
    slot.set_row(1)
    slot.set_column(0)
    slot.set_padding(unreal.Margin(8, 8, 8, 8))
    slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_FILL)
    label = _add(bp, unreal.TextBlock, "USDExportLabel", button.get_name())
    label.set_text("UE to Houdini USD")
    if reference and reference.get_children_count():
        reference_label = reference.get_child_at(0)
        if isinstance(reference_label, unreal.TextBlock):
            label.set_editor_property("font", reference_label.get_editor_property("font"))
            label.set_color_and_opacity(reference_label.get_editor_property("color_and_opacity"))
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("USD launcher controls failed to compile")
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    _initializer(bp, graph)
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp) or graph.list_nodes_with_errors():
        raise RuntimeError("Misc Tools graph failed to compile")
    if not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save Misc Tools")
    return bp


if __name__ == "__main__":
    apply()


