"""Maintain the clean Shot Mover section in the Anim Tools widget.

Run ``stage()`` to add the three button variables. Create their native
On Clicked events in Designer, then run ``apply()`` to connect each event to
an editable Execute Python Command node. The distributed widget already
contains those native events; runtime delegate initialization is unnecessary.
"""

from __future__ import annotations

from typing import Any

import unreal

import previs_tools_widget_setup as shared


BUTTONS = (
    ("SpawnShotMoverButton", "SpawnShotMoverLabel", "Spawn Shot Mover", "spawn_shot_mover"),
    ("AttachShotToMoverButton", "AttachShotToMoverLabel", "Attach Shot To Mover", "attach_shot_to_mover"),
    ("DetachShotMoverButton", "DetachShotMoverLabel", "Detach Shot Mover", "detach_shot_mover"),
)


def _blueprint(bp: Any = None) -> Any:
    bp = bp or unreal.load_asset(shared.ASSET_PATH)
    if bp is None:
        raise RuntimeError("The Anim Tools widget asset was not found.")
    return bp


def _layout(bp: Any) -> None:
    root = shared._find(bp, "GridPanel_0")
    if not isinstance(root, unreal.GridPanel):
        raise RuntimeError("Anim Tools no longer has its expected GridPanel_0 root.")
    bp.modify()
    existing = shared._find(bp, "ShotMoverContainer")
    row = 0
    for child in root.get_all_children():
        if child == existing:
            continue
        slot = child.get_editor_property("slot")
        row = max(row, slot.get_editor_property("row") + max(1, slot.get_editor_property("row_span")))
    container = shared._add(bp, unreal.SizeBox, "ShotMoverContainer", root.get_name())
    container.set_width_override(480)
    slot = container.get_editor_property("slot")
    slot.set_row(row)
    slot.set_column(0)
    slot.set_column_span(2)
    slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_LEFT)
    slot.set_padding(unreal.Margin(8, 0, 8, 14))
    panel = shared._add(bp, unreal.VerticalBox, "ShotMoverPanel", container.get_name())
    shared._text(bp, "ShotMoverTitle", panel.get_name(), "Shot Mover", 14)
    reference = (shared._find(bp, shared.BUTTON_NAME)
                 or shared._find(bp, "MHPickerButton")
                 or shared._find(bp, "ConvertFPSButton"))
    for button_name, label_name, text, _ in BUTTONS:
        button = shared._add(bp, unreal.EditorUtilityButton, button_name, panel.get_name())
        shared._variable(button)
        label = shared._text(bp, label_name, button.get_name(), text)
        if reference is not None:
            button.set_style(reference.get_editor_property("widget_style"))
            button.set_background_color(reference.get_editor_property("background_color"))
            if reference.get_children_count():
                reference_label = reference.get_child_at(0)
                if isinstance(reference_label, unreal.TextBlock):
                    label.set_editor_property("font", reference_label.get_editor_property("font"))
                    label.set_color_and_opacity(reference_label.get_editor_property("color_and_opacity"))
        button.get_editor_property("slot").set_padding(unreal.Margin(0, 4, 0, 8))


def _compile(bp: Any, graph: Any = None) -> None:
    if not unreal.BlueprintEditorLibrary.compile_blueprint(bp):
        raise RuntimeError("The Shot Mover controls failed to compile.")
    if graph is not None and graph.list_nodes_with_errors():
        raise RuntimeError("The Shot Mover button graph contains compiler errors.")


def stage(bp: Any = None) -> Any:
    """Add and compile the controls without saving or creating runtime delegates."""
    bp = _blueprint(bp)
    _layout(bp)
    _compile(bp)
    return bp


def apply(save: bool = True, bp: Any = None) -> Any:
    """Wire existing native click events, preserving user-edited command text."""
    bp = _blueprint(bp)
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    # Missing events or existing custom execution chains must be handled before
    # changing any controls. The native events are created once in Designer.
    for button_name, _, _, _ in BUTTONS:
        shared._click_setup_state(graph, button_name)
    _layout(bp)
    for button_name, _, _, entry_point in BUTTONS:
        command = (
            "import importlib, shot_mover_tools\n"
            "importlib.reload(shot_mover_tools)\n"
            "shot_mover_tools." + entry_point + "()"
        )
        shared._wire_click(graph, button_name, command)
    _compile(bp, graph)
    if save and not unreal.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the Anim Tools widget.")
    unreal.log("[ShotMover] Configured the three native Shot Mover button commands.")
    return bp


if __name__ == "__main__":
    apply()
