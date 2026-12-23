"""Refresh WBP_03_RenderingTool without losing in-progress render choices."""

import unreal


# The rendering row calls its Render checkbox IsActive. This is a local queue
# choice, separate from the Shot Data flag that determines which rows appear.
_OPTIONS = ("IsActive", "IsHero", "MP4", "EXR", "VRAMPlus")


def run(shot_list):
    """Rebuild the selected sequence and carry options across by full shot ID."""
    render_tool = shot_list.get_typed_outer(unreal.EditorUtilityWidget)
    sequence = render_tool.get_editor_property("Sequence_ComboBox").get_selected_option()
    if not sequence:
        unreal.log_warning("[Rendering Tool] Select a sequence before refreshing.")
        return False

    offset = shot_list.get_scroll_offset()
    choices = {
        row.call_method("GetShotName"): tuple(row.call_method("Get" + key) for key in _OPTIONS)
        for row in shot_list.get_all_children()
    }

    # Use the same Blueprint as the sequence picker so visible rows and the
    # frame ranges used for queueing are always rebuilt together.
    render_tool.call_method("PopulateShotList")

    for row in shot_list.get_all_children():
        saved = choices.get(row.call_method("GetShotName"))
        if saved is None:
            continue  # Newly active shots keep the widget's normal defaults.
        for key, value in zip(_OPTIONS, saved):
            if row.call_method("Get" + key) != value:
                row.call_method("Set" + key, (value,))

    shot_list.set_scroll_offset(offset)
    unreal.log(f"[Rendering Tool] Refreshed {shot_list.get_children_count()} active shots in {sequence}.")
    return True
