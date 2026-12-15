"""
Stage one reviewed manifest in the open Shot Manager widget.

Blueprint / Execute Python usage:
    import unreal
    import import_sequences_manifest
    import importlib

    importlib.reload(import_sequences_manifest)
    result = import_sequences_manifest.run(sequence_name)

Reads:
    [SequencesRoot]/[SEQ]/[seq]_sequence_shots_manifest_updated.json

Only the row order text and active checkbox are changed. The existing Apply
and Update Single Shot actions remain the commit points.
"""

import importlib
import json
import os

import unreal

import get_outputFolder
import get_showname
import shot_manager_widget
import shot_manifest_validation as validation


LOG_PREFIX = "[ImportSequencesManifest]"
UPDATED_SEQUENCE_MANIFEST_SUFFIX = "_sequence_shots_manifest_updated.json"


def _log(message):
    unreal.log(f"{LOG_PREFIX} {message}")


def _log_error(message):
    unreal.log_error(f"{LOG_PREFIX} Error: {message}")


def _normalize_path(path_value):
    value = str(path_value or "").strip().strip('"').strip("'")
    if not value:
        return ""
    value = value.replace("\\", "/")
    while "//" in value:
        value = value.replace("//", "/")
    return value.rstrip("/")


def _read_active(row):
    states = []
    for key in ("is_active", "is_active_value"):
        if key not in row:
            continue
        value = row[key]
        text = str(value).strip().casefold()
        if text in ("1", "true", "yes", "y", "active", "on"):
            states.append(True)
        elif text in ("0", "false", "no", "n", "inactive", "off"):
            states.append(False)
        else:
            raise ValueError(f"Invalid {key} for {row['shot_name']}: {value!r}")
    if len(set(states)) != 1:
        raise ValueError(f"Missing or conflicting active flags for {row['shot_name']}.")
    return states[0]


def _read_order(row):
    value = row.get("order")
    text = str(value).strip()
    if not text.isascii() or not text.isdecimal() or int(text) > 2147483647:
        raise ValueError(f"Invalid ShotOrderNumber for {row['shot_name']}: {value!r}")
    return int(text)


def _read_json_file(json_path):
    with open(json_path, "r", encoding="utf-8-sig") as json_file:
        data = json.load(json_file)
    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object: {json_path}")
    return data


def _reload_dependencies():
    importlib.reload(get_outputFolder)
    importlib.reload(get_showname)
    importlib.reload(validation)
    importlib.reload(shot_manager_widget)


def _get_default_sequences_root_path():
    sequences_root_path = _normalize_path(get_outputFolder.run(sync_output_path=False))
    if not sequences_root_path:
        raise RuntimeError("Could not resolve OutputPath from QuickWidgetToolsSettings.ini.")
    return sequences_root_path


def _get_active_show_name():
    return validation.show_id(get_showname.run())


def _get_updated_sequence_manifest_path(sequences_root_path, sequence_name):
    if not os.path.isdir(sequences_root_path):
        raise RuntimeError(f"Sequences root folder does not exist: {sequences_root_path}")
    manifest_filename = f"{sequence_name.lower()}{UPDATED_SEQUENCE_MANIFEST_SUFFIX}"
    return os.path.normpath(
        os.path.join(sequences_root_path, sequence_name, manifest_filename)
    )


def _build_manifest_shot_rows(manifest_path, expected_show_name, expected_sequence_name):
    manifest = _read_json_file(manifest_path)
    shots = validation.validate_manifest(
        manifest, expected_show_name, expected_sequence_name, manifest_path
    )
    rows = [
        {
            "show_name": expected_show_name,
            "sequence_name": expected_sequence_name,
            "shot_name": shot["shot_name"],
            "is_active": _read_active(shot),
            "shot_order_number": _read_order(shot),
            "manifest_path": manifest_path,
        }
        for shot in shots
    ]
    active = sum(row["is_active"] for row in rows)
    validation.validate_count(manifest, "active_shot_count", active)
    validation.validate_count(manifest, "inactive_shot_count", len(rows) - active)
    return rows


def _expand_active_only_list(widget, rows):
    """Edit Mode can be on while the widget still contains its original lite rows.

    PopulateShotList replaces the row widgets. Only rebuild a proven, unedited
    active-only view, before staging anything. Never do this from the frame
    button's Blueprint loop, which is iterating the same array.
    """
    if widget is None:
        return
    expected = {row["shot_name"].upper() for row in rows}
    visible = shot_manager_widget.shot_rows(widget)
    if not visible or not visible.keys() < expected:
        return
    sequence = rows[0]["sequence_name"]
    show = rows[0]["show_name"]
    prop = widget.get_editor_property
    if prop("FullEditMode?") is not True:
        raise ValueError(f"Turn Edit Mode On for {sequence}, then click Import JSON Order Active again.")
    if str(prop("FilterShotNumber_TextBox").get_text()):
        raise ValueError("Clear Filter by Number before importing. The current rows were left intact.")
    if (prop("Sequence_ComboBox").get_selected_option() != sequence
            or validation.show_id(prop("ShowName")).casefold() != show.casefold()):
        raise ValueError("Shot Manager selection changed. Check the show and sequence.")

    # The lite builder keeps all source names/flags but creates active rows only.
    names = [validation.shot_id(name, sequence) for name in prop("Current_ShotNames")]
    flags = list(prop("IsActive?"))
    if (len(names) != len(expected) or len(flags) != len(names) or set(names) != expected
            or {name for name, active in zip(names, flags) if active} != visible.keys()):
        return
    source_path = os.path.join(
        os.path.dirname(rows[0]["manifest_path"]), f"{sequence.lower()}_sequence_shots_manifest.json"
    )
    if not os.path.isfile(source_path):
        return
    source = validation.validate_manifest(_read_json_file(source_path), show, sequence)
    baseline = {record["shot_name"].upper(): record for record in source}
    if baseline.keys() != expected:
        return
    for name, row in visible.items():
        original = baseline[name]
        bounds = original["start_frame"], original["end_frame"]
        displayed = tuple(str(row.get_editor_property(key).get_text())
                          for key in ("StartFrameTextBox", "EndFrameTextBox"))
        if (shot_manager_widget.read_order_active(row) != (str(_read_order(original)), _read_active(original))
                or shot_manager_widget.read_frame_range(row) != bounds
                or displayed != tuple(map(str, bounds))
                or str(row.get_editor_property("StoredAssociatedLevelPath")) != original["level_path"]):
            raise ValueError(
                f"{name} differs from the original export. Kept the current rows to protect edits. "
                "Review those values before refreshing in Edit Mode."
            )
    _log(f"Loading all {len(expected)} {sequence} rows for review, including {len(expected) - len(visible)} inactive shots.")
    widget.call_method("PopulateShotList", (sequence,))


def _stage_order_active(rows, summary):
    widget = shot_manager_widget.open_manager()
    _expand_active_only_list(widget, rows)
    # Re-fetch and verify every row after any rebuild. Never stage a subset.
    visible = shot_manager_widget.require_sequence_rows(
        widget, [row["shot_name"] for row in rows]
    )
    # Capture the actual editable text, including blank fields and pending
    # manual edits, before changing the first checkbox.
    original = {}
    proposed = {}
    for row in rows:
        name = row["shot_name"].upper()
        original[name] = shot_manager_widget.read_order_active(visible[name])
        proposed[name] = str(row["shot_order_number"]), row["is_active"]

    shot_manager_widget.prepare_single_shot(widget, visible)
    changed = []
    try:
        for name, desired in proposed.items():
            if original[name] != desired:
                changed.append(name)
                shot_manager_widget.set_order_active(visible[name], *desired)
        for name, desired in proposed.items():
            if shot_manager_widget.read_order_active(visible[name]) != desired:
                raise RuntimeError(f"Widget did not retain order and active state for {name}.")
    except Exception as exc:
        failed = name
        for name in reversed(changed):
            try:
                shot_manager_widget.set_order_active(visible[name], *original[name])
                if shot_manager_widget.read_order_active(visible[name]) != original[name]:
                    raise RuntimeError("Widget did not restore the previous values.")
            except Exception as rollback_error:
                issue = f"{name}: {rollback_error}"
                summary["rollback_failures"].append(issue)
                _log_error(f"Could not restore {issue}")
        raise RuntimeError(
            f"Widget import stopped at {failed}: {exc}. "
            f"Restore failures: {len(summary['rollback_failures'])}."
        ) from exc

    summary["updated_count"] = len(changed)
    summary["unchanged_count"] = len(proposed) - len(changed)


def run(sequence_name, sequences_root_path=None):
    """
    Preview one sequence's *_sequence_shots_manifest_updated.json file.

    Args:
        sequence_name (str): Three-character sequence name, for example "JNG".
        sequences_root_path (str | None): Optional override for the sequences root.

    Returns:
        dict: Import summary. success is True only when every manifest shot was
        found in the widget and its controls match the staged values.
    """
    summary = {
        "success": False,
        "sequence_name": "",
        "manifest_path": "",
        "manifest_count": 0,
        "shot_count": 0,
        "updated_count": 0,
        "unchanged_count": 0,
        "missing_asset_count": 0,
        "failed_count": 0,
        "missing_assets": [],
        "failed_shots": [],
        "rollback_failures": [],
        "error": "",
    }

    try:
        _reload_dependencies()
        clean_sequence_name = validation.sequence_id(sequence_name)
        active_show_name = _get_active_show_name()
        root_path = (
            _normalize_path(sequences_root_path)
            if sequences_root_path
            else _get_default_sequences_root_path()
        )
        manifest_path = _get_updated_sequence_manifest_path(
            root_path,
            clean_sequence_name,
        )
        summary["sequence_name"] = clean_sequence_name
        summary["manifest_path"] = manifest_path

        if not os.path.isfile(manifest_path):
            raise FileNotFoundError(
                f"Updated sequence manifest does not exist: {manifest_path}"
            )

        summary["manifest_count"] = 1
        shot_rows = _build_manifest_shot_rows(
            manifest_path,
            active_show_name,
            clean_sequence_name,
        )
        summary["shot_count"] = len(shot_rows)

        _stage_order_active(shot_rows, summary)
        summary["success"] = True
        _log(
            f"Staged {summary['updated_count']} order/active changes for {clean_sequence_name}. "
            "No assets changed. Review the widget before applying."
        )
        return summary
    except Exception as exc:
        summary["failed_count"] += 1
        summary["failed_shots"].append(str(exc))
        summary["error"] = str(exc)
        _log_error(str(exc))
        return summary


if __name__ == "__main__":
    _log(
        "Module loaded. Call run(sequence_name) or "
        "run(sequence_name, sequences_root_path)."
    )
