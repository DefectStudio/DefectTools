"""Access the currently open Shot Manager tab without saving or rebuilding it."""

import unreal

import shot_manifest_validation as validation


WIDGET_ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_02_Shot_Manager"


def open_manager():
    """Find the existing editor widget, or return None if its tab is closed."""
    blueprint = unreal.load_asset(WIDGET_ASSET_PATH)
    if blueprint is None:
        return None
    subsystem = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem)
    return subsystem.find_utility_widget_from_blueprint(blueprint)


def shot_rows(widget):
    """Index the actual transient rows by full ID, independent of sorting."""
    try:
        rows = widget.get_editor_property("WBP_EditableShotListRow")
    except Exception:
        # The array used by ImportJSONFrameRange can be private. Apply reads
        # the same row instances from the scroll box.
        rows = None
    if not rows:
        rows = widget.get_editor_property("ShotDataUtilityScrollBox").get_all_children()
    by_name = {}
    for row in rows:
        name = row.call_method("GetShotName")
        key = validation.shot_id(name, name[:3])
        if key in by_name:
            raise ValueError(f"Duplicate Shot Manager row: {key}")
        by_name[key] = row
    return by_name


def require_sequence_rows(widget, names):
    """Refuse to stage a sequence against filtered, mixed or incomplete rows."""
    if widget is None:
        raise RuntimeError("Open Shot Manager before importing a sequence.")
    expected = set()
    sequence = None
    for name in names:
        if sequence is None:
            sequence = validation.sequence_id(name[:3])
        key = validation.shot_id(name, sequence)
        if key in expected:
            raise ValueError(f"Duplicate manifest shot: {key}")
        expected.add(key)
    if not expected:
        raise ValueError("Empty Shot Manager import.")
    rows = shot_rows(widget)
    if expected != set(rows):
        raise ValueError(
            f"Select {sequence} in full edit mode and clear Shot Manager filters before importing "
            f"({len(expected - rows.keys())} missing, {len(rows.keys() - expected)} unexpected)."
        )
    for row in rows.values():
        if hasattr(row, "get_visibility") and row.get_visibility() in (
            unreal.SlateVisibility.COLLAPSED, unreal.SlateVisibility.HIDDEN
        ):
            raise ValueError(f"Use full edit mode and clear filters to show all {sequence} rows.")
    return rows


def read_order_active(row):
    """Return the editable order text and checkbox, including any unsaved values."""
    order = str(row.get_editor_property("ShotOrderNumber_Text").get_text())
    active = row.call_method("GetIsActive")
    if not isinstance(active, bool):
        raise ValueError(f"Invalid Shot Manager checkbox value: {active!r}")
    return order, active


def set_order_active(row, order_text, is_active):
    """Set only the two transient controls on the designer row."""
    if not isinstance(is_active, bool):
        raise ValueError(f"Invalid Shot Manager checkbox value: {is_active!r}")
    row.call_method("SetShotOrderNumber", (str(order_text),))
    row.call_method("SetIsActive", (is_active,))


# Reuse the same callable on repeat imports, without retaining any widget
# or row UObject across tab rebuilds or Blueprint Python module reloads.
_single_shot_handlers = globals().get("_single_shot_handlers", {})


def _make_single_shot_handler(name):
    def on_clicked():
        try:
            manager = open_manager()
            row = shot_rows(manager)[name]
            order, active = read_order_active(row)
            start = str(row.get_editor_property("StartFrameTextBox").get_text())
            end = str(row.get_editor_property("EndFrameTextBox").get_text())
            level = row.get_editor_property("StoredAssociatedLevelPath")
            if not start.strip().lstrip("-").isdigit() or not end.strip().lstrip("-").isdigit():
                raise ValueError("Frame inputs must be integers.")
            if int(start) > int(end) or (int(start), int(end)) == (-1, -1):
                raise ValueError("Invalid start/end range.")
            if order.strip() and not order.strip().isdigit():
                raise ValueError("Shot order must be a non-negative integer.")
            manager.call_method("UpdateSingleShotFunction", (name, start, end, level, active, order))
        except Exception as exc:
            unreal.log_error(f"[Shot Manager] Update Single Shot failed for {name}: {exc}")

    return on_clicked


def prepare_single_shot(widget, rows):
    """Enable the existing single-shot action on full-edit rows only.

    lite_PopulateShotList already binds the action and initializes the order.
    PopulateShotList leaves both unbound/blank. The mode toggle does not
    rebuild the rows, so the mode flag alone cannot distinguish the two.
    """
    if widget.get_editor_property("FullEditMode?") is not True:
        return
    for name, row in rows.items():
        if read_order_active(row)[0].strip():
            continue
        if name not in _single_shot_handlers:
            _single_shot_handlers[name] = _make_single_shot_handler(name)
        button = row.get_editor_property("UpdateSingleShotButton")
        button.on_clicked.add_callable_unique(_single_shot_handlers[name])


def read_frame_range(row):
    return row.call_method("GetStoredStartFrame"), row.call_method("GetStoredEndFrame")


def _set_row_range(row, start, end):
    # StartFrameTextBox.OnTextChanged reads BOTH inputs. EndFrameTextBox
    # normally commits only on user input, so set it before changing start.
    row.call_method("SetEndFrame", (end,))
    row.call_method("SetStartFrame", (start,))
    row.call_method("SetStoredStartFrame", (start,))
    row.call_method("SetStoredEndFrame", (end,))


def sync_frame_range(shot_name, start, end, names):
    """Stage both the editable text and the values read by the Apply button."""
    widget = open_manager()
    row = require_sequence_rows(widget, names)[shot_name]
    original = read_frame_range(row)
    prepare_single_shot(widget, {shot_name: row})
    try:
        _set_row_range(row, start, end)
        if read_frame_range(row) != (start, end):
            raise RuntimeError(f"Shot Manager did not retain the range for {shot_name}.")
    except Exception:
        _set_row_range(row, *original)
        raise
