"""Maintain Previs Tools with a visible, editable Blueprint click command.

Run ``apply()`` after creating CamToCamSeqButton's On Clicked event. Each saved
button connects directly to an editable Execute Python Command node.
"""

from __future__ import annotations

from typing import Any

import unreal


ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_07_Anim_Tools"
BUTTON_NAME = "CamToCamSeqButton"
CHARACTER_BUTTON_NAME = "ChrToAnimSeqButton"
INITIALIZE_TOKEN = "previs_tools_widget_setup.initialize"
CLICK_EVENT_TITLE = "On Clicked (CamToCamSeqButton)"
COMMAND_FUNCTION = "/Script/PythonScriptPlugin.PythonScriptLibrary.ExecutePythonCommand"
CLICK_COMMAND = (
    "import importlib, previs_camera_tools\n"
    "importlib.reload(previs_camera_tools)\n"
    "previs_camera_tools.cam_to_cam_seq()"
)
CHARACTER_CLICK_COMMAND = (
    "import importlib, previs_character_tools\n"
    "importlib.reload(previs_character_tools)\n"
    "previs_character_tools.chr_to_anim_seq()"
)
LEGACY_STATUS_COMMAND = (
    "import importlib, previs_camera_tools, previs_tools_widget_setup\n"
    "importlib.reload(previs_camera_tools)\n"
    "result = previs_camera_tools.cam_to_cam_seq()\n"
    "previs_tools_widget_setup.show_result(result)"
)
LOG_PREFIX = "[PrevisTools]"

# Retain the previous implementation's delegates across reload long enough to
# detach just those callables. Native Blueprint click bindings are untouched.
_BUTTON_BINDINGS = globals().get("_BUTTON_BINDINGS", {})


def _control(widget: Any, name: str) -> Any:
    if widget is None:
        raise RuntimeError("The Anim Tools widget instance was not found.")
    value = widget.get_editor_property(name)
    if value is None:
        raise RuntimeError("Anim Tools is missing its " + name + " control.")
    return value


def _detach_legacy_callbacks() -> None:
    for key, callback in list(_BUTTON_BINDINGS.items()):
        widget = unreal.find_object(None, key)
        if widget is not None:
            _control(widget, BUTTON_NAME).on_clicked.remove_callable(callback)
        del _BUTTON_BINDINGS[key]


def initialize(widget: Any = None) -> None:
    """Compatibility cleanup for an old Construct graph; never binds a click."""
    _detach_legacy_callbacks()


def show_result(result: Any) -> str:
    """Compatibility for older command literals; the camera tool logs results."""
    return str(result.get("message") or "") if isinstance(result, dict) else str(result or "")


def _find(bp: Any, name: str) -> Any:
    return (unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
            or unreal.find_object(None, bp.get_path_name() + ":WidgetTree." + name))


def _add(bp: Any, widget_class: Any, name: str, parent_name: str) -> Any:
    widget = _find(bp, name)
    if widget is None:
        widget = unreal.EditorUtilityLibrary.add_source_widget(bp, widget_class, name, parent_name)
    if not isinstance(widget, widget_class) or widget.get_parent() != _find(bp, parent_name):
        raise RuntimeError("Wrong class or parent for Previs Tools control: " + name)
    widget.modify()
    return widget


def _variable(widget: Any) -> None:
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        "SetBoolPropertyByName", (widget, "bIsVariable", True)
    )


def _text(bp: Any, name: str, parent_name: str, value: str, size: int = 11) -> Any:
    widget = _add(bp, unreal.TextBlock, name, parent_name)
    widget.set_text(value)
    font = widget.get_editor_property("font")
    font.set_editor_property("size", size)
    widget.set_editor_property("font", font)
    return widget


def _connect(output_pin: Any, input_pin: Any) -> None:
    if any(pin.is_same_native_pin(input_pin) for pin in output_pin.list_connected_pins()):
        return
    if input_pin.list_connected_pins() or not output_pin.try_create_connection(input_pin):
        raise RuntimeError("Could not connect the Previs Tools command without replacing links.")


def _click_setup_state(graph: Any, button_name: str = BUTTON_NAME,
                       allow_missing: bool = False) -> tuple[Any, Any]:
    event_title = "On Clicked (" + button_name + ")"
    events = [node for node in graph.list_all_nodes()
              if node.get_class().get_name() == "K2Node_ComponentBoundEvent"
              and str(node.get_node_title()) == event_title]
    if not events and allow_missing:
        return None, None
    if len(events) != 1:
        raise RuntimeError("Create exactly one On Clicked event for " + button_name + " in the Anim Tools EventGraph, then run apply() again.")
    event = events[0]
    links = list(event.find_then_pin().list_connected_pins())
    if len(links) > 1:
        raise RuntimeError(button_name + " has multiple execution connections; existing graph links were retained.")
    command = links[0].get_owning_node() if links else None
    if command is not None and not (
            command.get_class().get_name() == "K2Node_CallFunction"
            and str(command.get_node_title()).replace(" ", "") == "ExecutePythonCommand"
            and command.find_input_pin("PythonCommand").is_valid()):
        raise RuntimeError(button_name + " is already connected to other logic. Existing graph links were retained.")
    return event, command


def _legacy_initializers(graph: Any) -> list[Any]:
    matches = [node for node in graph.list_all_nodes()
               if node.get_class().get_name() == "K2Node_ExecutePythonScript"
               and INITIALIZE_TOKEN in node.find_input_pin("PythonScript").get_pin_value()]
    if len(matches) > 1:
        raise RuntimeError("Multiple Previs Tools initializers exist; inspect Anim Tools before migration.")
    for node in matches:
        if (len(node.find_execute_pin().list_connected_pins()) > 1
                or len(node.find_then_pin().list_connected_pins()) > 1):
            raise RuntimeError("The old Previs Tools initializer has branching connections; existing graph links were retained.")
    return matches


def _remove_legacy_initializer(graph: Any, node: Any) -> None:
    predecessors = list(node.find_execute_pin().list_connected_pins())
    successors = list(node.find_then_pin().list_connected_pins())
    node.find_execute_pin().break_pin_links()
    node.find_then_pin().break_pin_links()
    for previous in predecessors:
        for following in successors:
            _connect(previous, following)
    graph.remove_nodes([node])


def _wire_click(graph: Any, button_name: str = BUTTON_NAME,
                command_text: str = CLICK_COMMAND) -> Any:
    event, command = _click_setup_state(graph, button_name)
    if command is not None:
        pin = command.find_input_pin("PythonCommand")
        if button_name == BUTTON_NAME and pin.get_pin_value() == LEGACY_STATUS_COMMAND:
            if not pin.set_pin_value(CLICK_COMMAND):
                raise RuntimeError("Could not remove the obsolete camera status-output call.")
        # The command field is deliberately an artist-editable part of the
        # Blueprint. Reapplying setup must preserve any edits made there.
        return command
    command = graph.add_call_function_node(COMMAND_FUNCTION)
    if command is None:
        raise RuntimeError("Could not create the Execute Python Command node.")
    position = event.get_node_pos()
    command.set_node_pos(unreal.IntPoint(position.x + 350, position.y))
    if not command.find_input_pin("PythonCommand").set_pin_value(command_text):
        raise RuntimeError("Could not set " + button_name + "'s Python command.")
    _connect(event.find_then_pin(), command.find_execute_pin())
    return command


def add_character_button(bp: Any = None) -> Any:
    """Stage the new source control for Designer's native On Clicked event.

    This compiles the button variable but does not save or create a runtime
    delegate. Create its On Clicked event in Designer once, then run apply().
    The distributed saved widget already contains that editable native event.
    """
    bp = bp or unreal.load_asset(ASSET_PATH)
    if bp is None:
        raise RuntimeError("The Anim Tools widget asset was not found.")
    panel = _find(bp, "PrevisToolsPanel")
    if not isinstance(panel, unreal.VerticalBox):
        raise RuntimeError("The existing Previs Tools panel was not found.")
    bp.modify()
    button = _add(bp, unreal.EditorUtilityButton, CHARACTER_BUTTON_NAME, panel.get_name())
    _variable(button)
    reference = _find(bp, BUTTON_NAME) or _find(bp, "MHPickerButton") or _find(bp, "ConvertFPSButton")
    if reference is not None:
        button.set_style(reference.get_editor_property("widget_style"))
        button.set_background_color(reference.get_editor_property("background_color"))
    label = _text(bp, "ChrToAnimSeqLabel", button.get_name(), "Chr to Anim Seq")
    if reference is not None and reference.get_children_count():
        reference_label = reference.get_child_at(0)
        if isinstance(reference_label, unreal.TextBlock):
            label.set_editor_property("font", reference_label.get_editor_property("font"))
            label.set_color_and_opacity(reference_label.get_editor_property("color_and_opacity"))
    button.set_tool_tip_text(
        "Copy the selected characters and all their animation to the shot's ANM sequence, "
        "then deactivate the source character tracks.")
    button.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("The character button control failed to compile.")
    return button


def apply(save: bool = True) -> Any:
    """Add the managed section once, preserving other controls and graph links."""
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None:
        raise RuntimeError("The Anim Tools widget asset was not found.")
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    # Validate the editable click chain before changing controls or links.
    _click_setup_state(graph)
    _click_setup_state(graph, CHARACTER_BUTTON_NAME, allow_missing=True)
    old_initializers = _legacy_initializers(graph)
    root = _find(bp, "GridPanel_0")
    if not isinstance(root, unreal.GridPanel):
        raise RuntimeError("Anim Tools no longer has its expected GridPanel_0 root.")
    _detach_legacy_callbacks()
    bp.modify()
    existing = _find(bp, "PrevisToolsContainer")
    row = 0
    for child in root.get_all_children():
        if child == existing:
            continue
        slot = child.get_editor_property("slot")
        # Legacy buttons in this widget have a serialized row_span of zero;
        # GridPanel still lays those out as one occupied row.
        row = max(row, slot.get_editor_property("row") + max(1, slot.get_editor_property("row_span")))
    container = _add(bp, unreal.SizeBox, "PrevisToolsContainer", root.get_name())
    container.set_width_override(480)
    slot = container.get_editor_property("slot")
    slot.set_row(row)
    slot.set_column(0)
    slot.set_column_span(2)
    slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_LEFT)
    slot.set_padding(unreal.Margin(8, 14, 8, 14))
    panel = _add(bp, unreal.VerticalBox, "PrevisToolsPanel", container.get_name())
    _text(bp, "PrevisToolsTitle", panel.get_name(), "Previs Tools", 14)
    for name in ("PrevisToolsDescription", "PrevisToolsStatus"):
        obsolete = unreal.EditorUtilityLibrary.find_source_widget_by_name(bp, name)
        if obsolete is not None:
            if obsolete.get_parent() != panel:
                raise RuntimeError("Unexpected parent for obsolete Previs Tools text: " + name)
            panel.modify()
            obsolete.modify()
            obsolete.remove_from_parent()
    reference = _find(bp, "MHPickerButton") or _find(bp, "ConvertFPSButton")
    for name, label_name, text, tooltip in (
        (BUTTON_NAME, "CamToCamSeqLabel", "Cam To Cam Seq",
         "Copy the selected camera and its component animation to the shot's CAM sequence, "
         "bind the CAM camera cuts, and deactivate the source camera and camera cuts."),
    ):
        button = _add(bp, unreal.EditorUtilityButton, name, panel.get_name())
        _variable(button)
        if reference is not None:
            button.set_style(reference.get_editor_property("widget_style"))
            button.set_background_color(reference.get_editor_property("background_color"))
        label = _text(bp, label_name, button.get_name(), text)
        if reference is not None and reference.get_children_count():
            reference_label = reference.get_child_at(0)
            if isinstance(reference_label, unreal.TextBlock):
                label.set_editor_property("font", reference_label.get_editor_property("font"))
                label.set_color_and_opacity(reference_label.get_editor_property("color_and_opacity"))
        button.set_tool_tip_text(tooltip)
        button.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))
    add_character_button(bp)
    _wire_click(graph)
    _wire_click(graph, CHARACTER_BUTTON_NAME, CHARACTER_CLICK_COMMAND)
    for initializer in old_initializers:
        _remove_legacy_initializer(graph, initializer)
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp) or graph.list_nodes_with_errors():
        raise RuntimeError("The Anim Tools graph failed to compile after adding Previs Tools.")
    if save and not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the Anim Tools widget.")
    unreal.log(LOG_PREFIX + " Configured camera and character transfer buttons in Anim Tools.")
    return bp


if __name__ == "__main__":
    apply()
