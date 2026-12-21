"""One-time Designer setup for WBP_02_Shot_Manager. Never runs on tab open.

Call apply() from the Unreal Python console with the Shot Manager tab closed.
It never saves. If UMGToolSet is unavailable, create the button's On Clicked
event in Designer when prompted, then call apply() again to connect the pins.
Review, compile and save the widget normally. No shot data is read or written.
"""

import unreal


ASSET = "/QuickWidgetTools/EditorWidgets/WBP_02_Shot_Manager"
BUTTON = "MatchExistingRangeButton"
SCRIPT = (
    "import match_existing_range\n"
    "import importlib\n\n"
    "importlib.reload(match_existing_range)\n\n"
    "match_existing_range.run(show_name, selected_sequence)"
)


def _find(bp, name):
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ":WidgetTree." + name))


def _copy_slot(target, source):
    slot = target.get_editor_property("slot")
    ref = source.get_editor_property("slot")
    slot.set_padding(ref.get_editor_property("padding"))
    slot.set_horizontal_alignment(ref.get_editor_property("horizontal_alignment"))
    slot.set_vertical_alignment(ref.get_editor_property("vertical_alignment"))


def _layout(bp):
    anchor = _find(bp, "PrintShotDataButton")
    box = anchor.get_parent()
    grid = box.get_parent()
    if not isinstance(box, unreal.SizeBox) or not isinstance(grid, unreal.GridPanel):
        raise RuntimeError("Unexpected Print Active Shots layout.")
    slot = box.get_editor_property("slot")
    row = slot.get_editor_property("row")
    column = slot.get_editor_property("column") + max(1, slot.get_editor_property("column_span"))
    for child in grid.get_all_children():
        get = child.get_editor_property("slot").get_editor_property
        r, c = get("row"), get("column")
        if (r <= row < r + max(1, get("row_span")) and c <= column < c + max(1, get("column_span"))):
            if (child.get_name() == "MatchExistingRangeBox"
                    and child.get_child_at(0) == _find(bp, BUTTON)
                    and isinstance(child.get_child_at(0), unreal.EditorUtilityButton)):
                return
            raise RuntimeError("The cell beside Print Active Shots is occupied.")
    if any(_find(bp, name) for name in ("MatchExistingRangeBox", BUTTON, "MatchExistingRangeLabel")):
        raise RuntimeError("Partial or conflicting Match Existing Range controls. Inspect Designer.")
    if any(p.get_name() == ASSET for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()):
        raise RuntimeError("Preserve your pending Shot Manager Blueprint changes before adding the button.")

    bp.modify()
    add = unreal.EditorUtilityLibrary.add_source_widget
    container = add(bp, unreal.SizeBox, "MatchExistingRangeBox", grid.get_name())
    # The new label needs more room than Print. Use the same width as the
    # existing Import JSON Frame Range button in this column.
    below = _find(bp, "ImportJSONFrameRangeButton")
    if below and isinstance(below.get_parent(), unreal.SizeBox):
        container.set_width_override(below.get_parent().get_editor_property("width_override"))
    cell = container.get_editor_property("slot")
    cell.set_row(row)
    cell.set_column(column)
    _copy_slot(container, box)
    button = add(bp, unreal.EditorUtilityButton, BUTTON, container.get_name())
    subsystem = getattr(unreal, "WidgetBlueprintEditorSubsystem", None)
    if subsystem:
        unreal.get_editor_subsystem(subsystem).toggle_widget_as_variable(bp, button, True, True)
    else:
        unreal.get_default_object(unreal.SystemLibrary).call_method(
            "SetBoolPropertyByName", (button, "bIsVariable", True))
    button.set_style(anchor.get_editor_property("widget_style"))
    button.set_background_color(anchor.get_editor_property("background_color"))
    button.set_tool_tip_text(
        "Save master playback ranges to all Shot Data in the selected sequence, "
        "including inactive shots. End Frame is the last included frame.")
    _copy_slot(button, anchor)
    reference = anchor.get_child_at(0)
    label = add(bp, unreal.TextBlock, "MatchExistingRangeLabel", BUTTON)
    label.set_text("Match Existing Range")
    label.set_editor_property("font", reference.get_editor_property("font"))
    label.set_color_and_opacity(reference.get_editor_property("color_and_opacity"))
    _copy_slot(label, reference)


def _events(graph):
    return [n for n in graph.list_all_nodes()
            if n.get_class().get_name() == "K2Node_ComponentBoundEvent"
            and str(n.get_node_title()).replace(" ", "") == f"OnClicked({BUTTON})"]


def _compile(bp):
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("Shot Manager failed to compile. Inspect the Blueprint before saving.")
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    if not graph or graph.list_nodes_with_errors():
        raise RuntimeError("Check the Shot Manager EventGraph before saving.")
    return graph


def _connect(output, target):
    if not output.is_valid() or not target.is_valid() or not output.try_create_connection(target):
        raise RuntimeError("Failed to connect Match Existing Range pins. Inspect before saving.")


def _wire(bp, graph, event):
    links = list(event.find_then_pin().list_connected_pins())
    if links:
        node = links[0].get_owning_node()
        if (len(links) == 1 and node.get_class().get_name() == "K2Node_ExecutePythonScript"
                and node.find_input_pin("PythonScript").get_pin_value() == SCRIPT
                and all(node.find_input_pin(pin).list_connected_pins()
                        for pin in ("ShowName", "SelectedSequence"))):
            return
        raise RuntimeError("This On Clicked event is already wired. Existing logic was retained.")
    # Give this action its own space below the existing nodes.
    y = max(n.get_node_pos().y for n in graph.list_all_nodes()) + 640
    event.set_node_pos(unreal.IntPoint(0, y))
    node = graph.create_node_from_name(
        "Python|Execution|ExecutePythonScript", unreal.Vector2D(640, y), [])
    node.set_editor_property("inputs", ["ShowName", "SelectedSequence"])
    if not node.find_input_pin("PythonScript").set_pin_value(SCRIPT):
        raise RuntimeError("Could not set the Execute Python Script text.")
    show = graph.add_get_member_variable_node("ShowName")
    combo = graph.add_get_member_variable_node("Sequence_ComboBox")
    selected = graph.add_call_function_node("/Script/UMG.ComboBoxString.GetSelectedOption")
    show.set_node_pos(unreal.IntPoint(352, y + 144))
    combo.set_node_pos(unreal.IntPoint(0, y + 272))
    selected.set_node_pos(unreal.IntPoint(320, y + 240))
    _connect(combo.find_output_pin("Sequence_ComboBox"), selected.find_input_pin("self"))
    _connect(show.find_output_pin("ShowName"), node.find_input_pin("ShowName"))
    _connect(selected.find_output_pin("ReturnValue"), node.find_input_pin("SelectedSequence"))
    _connect(event.find_then_pin(), node.find_execute_pin())
    _compile(bp)


def apply():
    """Modify only the current editor's source Blueprint, leaving review and saving to the author."""
    bp = unreal.load_asset(ASSET)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError("Shot Manager was not found.")
    if unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp):
        raise RuntimeError("Preserve any staged row edits and close the running Shot Manager tab first.")
    with unreal.ScopedEditorTransaction("Add Match Existing Range to Shot Manager"):
        _layout(bp)
        graph = _compile(bp)
        events = _events(graph)
        if not events:
            # Authoring only. The compiled widget uses a native event on both versions.
            subsystem = getattr(unreal, "WidgetBlueprintEditorSubsystem", None)
            args = (bp, "OnClicked", BUTTON, unreal.Button.static_class())
            if subsystem:
                bound = unreal.get_editor_subsystem(subsystem).bind_to_event_property(*args, False)
            else:
                tools = unreal.find_object(None, "/Script/UMGToolSet.UMGToolSet")
                if not tools:
                    unreal.log_warning("In Designer select MatchExistingRangeButton, add On Clicked, "
                                       "then run match_existing_range_widget_setup.apply() again.")
                    return False
                bound = unreal.get_default_object(tools).call_method("BindToEventProperty", args)
            if not bound:
                raise RuntimeError("Could not create MatchExistingRangeButton.OnClicked.")
            events = _events(graph)
        if len(events) != 1:
            raise RuntimeError("Expected one MatchExistingRangeButton.OnClicked event.")
        _wire(bp, graph, events[0])
    unreal.log("Match Existing Range compiled. Review and save WBP_02_Shot_Manager.")
    return True
