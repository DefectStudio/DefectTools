"""Commit the current row only from Shot Manager's two Apply actions.

Both Update Single Shot and Finalize Apply call run() once per target row.
Finalize has no separate ShotOrderNumber pin, so read the reviewed text from
that exact row at click time. Importers must never call this module.
"""

import re

import unreal

import shot_manager_widget as widget_ui
import shot_manifest_validation as validation


def _reviewed_order(widget, shot, active, original_order):
    row = widget_ui.shot_rows(widget).get(shot)
    if row is None:
        raise ValueError(f"No Shot Manager row for {shot}.")
    text, checked = widget_ui.read_order_active(row)
    if checked != active:
        raise ValueError(f"Active checkbox disagrees with the Apply input for {shot}.")
    text = text.strip()
    # Full edit mode initially leaves this column blank until the order import.
    if not text:
        return original_order
    if not re.fullmatch(r"[0-9]+", text) or int(text) > 2147483647:
        raise ValueError(f"Invalid shot order for {shot}: {text!r}.")
    return int(text)


def _set_changed(asset, state):
    for key, value in zip(("IsActive", "ShotOrderNumber"), state):
        if asset.get_editor_property(key) != value:
            asset.set_editor_property(key, value)


def run(show_name, sequence_name, shot_name, is_active):
    """Apply the checkbox and reviewed order together, with exact path readback."""
    try:
        show = validation.show_id(show_name)
        sequence = validation.sequence_id(sequence_name)
        shot = validation.shot_id(shot_name, sequence)
        if not isinstance(is_active, bool):
            raise ValueError(f"Invalid active flag: {is_active!r}.")
        path = validation.shot_data_path(show, sequence, shot)
        asset = unreal.load_asset(path)
        if asset is None:
            raise LookupError(f"Missing shot data: {path}")
        original = validation.read_asset_state(asset, path)
        widget = widget_ui.open_manager()
        order = original[1] if widget is None else _reviewed_order(widget, shot, is_active, original[1])
        desired = is_active, order
        if original == desired:
            return True
        try:
            _set_changed(asset, desired)
            if validation.read_asset_state(asset, path) != desired:
                raise RuntimeError(f"Shot properties failed verification for {shot}.")
            if not unreal.EditorAssetLibrary.save_loaded_asset(asset):
                raise RuntimeError(f"Could not save {path}.")
        except Exception:
            _set_changed(asset, original)
            raise
        unreal.log(f"[Shot Manager] Applied {shot} active={is_active}, order={order}.")
        return True
    except Exception as error:
        unreal.log_error(f"[Shot Manager] Apply failed for {shot_name}: {error}")
        return False
