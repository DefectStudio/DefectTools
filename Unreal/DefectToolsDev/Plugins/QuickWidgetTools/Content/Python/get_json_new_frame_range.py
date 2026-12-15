"""Read one shot's proposed frame range from its updated sequence manifest.

Widget calls stage the validated range in the matching UI row for Apply.
This does not modify Unreal assets or JSON. A root override is read-only.

Blueprint / Execute Python usage:
    import get_json_new_frame_range
    import importlib

    importlib.reload(get_json_new_frame_range)
    result = get_json_new_frame_range.run(shot_name)

    new_start_frame = result["new_start_frame"]
    new_end_frame = result["new_end_frame"]

The sequence is derived from the shot name. For example, LOT_000_0125 reads:
    [SequencesRoot]/LOT/lot_sequence_shots_manifest_updated.json
"""

import importlib
import json
import os
import re

import unreal

import get_outputFolder
import get_showname
import shot_manifest_validation


LOG_PREFIX = "[GetJsonNewFrameRange]"
UPDATED_SEQUENCE_MANIFEST_SUFFIX = "_sequence_shots_manifest_updated.json"


def _log(message):
    unreal.log(f"{LOG_PREFIX} {message}")


def _log_error(message):
    unreal.log_error(f"{LOG_PREFIX} Error: {message}")


def _normalize_path(path_value):
    value = str(path_value or "").strip().strip('"').strip("'")
    if not value:
        return ""
    return os.path.normpath(value)


def _parse_shot_name(shot_name):
    sequence = shot_manifest_validation.sequence_id(str(shot_name)[:3])
    return shot_manifest_validation.shot_id(shot_name, sequence), sequence


def _get_sequences_root_path(sequences_root_path=None):
    if sequences_root_path:
        root_path = _normalize_path(sequences_root_path)
    else:
        importlib.reload(get_outputFolder)
        root_path = _normalize_path(get_outputFolder.run(sync_output_path=False))
    if not root_path:
        raise RuntimeError(
            "Could not resolve OutputPath from QuickWidgetToolsSettings.ini."
        )
    if not os.path.isdir(root_path):
        raise FileNotFoundError(f"Sequences root folder does not exist: {root_path}")
    return root_path


def _get_manifest_path(sequences_root_path, sequence_name):
    manifest_filename = (
        f"{sequence_name.lower()}{UPDATED_SEQUENCE_MANIFEST_SUFFIX}"
    )
    return os.path.normpath(
        os.path.join(
            sequences_root_path,
            sequence_name,
            manifest_filename,
        )
    )


def _read_manifest(manifest_path, expected_show_name, expected_sequence_name):
    if not os.path.isfile(manifest_path):
        raise FileNotFoundError(
            f"Updated sequence manifest does not exist: {manifest_path}"
        )
    with open(manifest_path, "r", encoding="utf-8-sig") as json_file:
        manifest_data = json.load(json_file)
    return shot_manifest_validation.validate_manifest(
        manifest_data, expected_show_name, expected_sequence_name, manifest_path
    )


def _coerce_frame(value, field_name, shot_name):
    if isinstance(value, bool):
        raise ValueError(
            f"Invalid {field_name} for shot '{shot_name}': expected int, got bool."
        )
    text = str(value).strip()
    if not re.fullmatch(r"[+-]?[0-9]+", text):
        raise ValueError(
            f"Invalid {field_name} for shot '{shot_name}': {value!r}"
        )
    return int(text)


def _find_shot_frame_range(shots, expected_shot_name):
    # The widget queries one row at a time. Validate every range before
    # releasing even the first one, so a bad later row cannot cause a partial import.
    result = None
    for shot_data in shots:
        row_shot_name = shot_data["shot_name"].strip().upper()
        start = _coerce_frame(shot_data.get("start_frame"), "start_frame", row_shot_name)
        end = _coerce_frame(shot_data.get("end_frame"), "end_frame", row_shot_name)
        if end < start or (start, end) == (-1, -1):
            raise ValueError(f"Invalid range for shot '{row_shot_name}': {start}-{end}.")
        if row_shot_name == expected_shot_name:
            result = start, end

    if result is None:
        raise LookupError(
            f"Shot '{expected_shot_name}' was not found in the updated manifest."
        )
    return result


def _current_range(active_show, sequence_name, shot_name, use_widget):
    # The BP always copies the output pins to the row, even on failure.
    # Preserve staged edits first. Only use the exact shot asset as a fallback.
    if use_widget:
        try:
            import shot_manager_widget

            manager = shot_manager_widget.open_manager()
            if manager is not None:
                row = shot_manager_widget.shot_rows(manager).get(shot_name)
                if row is not None:
                    return shot_manager_widget.read_frame_range(row)
        except Exception as exc:
            _log_error(f"Staged range unavailable: {exc}")
    if active_show:
        import set_frame_range

        importlib.reload(set_frame_range)
        return set_frame_range.read_current_range(active_show, sequence_name, shot_name)
    return None


def run(shot_name, sequences_root_path=None):
    """Return one shot's frame range from its *_updated.json manifest.

    Args:
        shot_name (str): Shot name such as "LOT_000_0125".
        sequences_root_path (str | None): Optional test/manual root override.

    Returns:
        dict: On success, new_start_frame and new_end_frame are integers.
        On failure the widget retains its current row range if available,
        then falls back to the matching asset or -1/-1. Check success first.
    """
    result = {
        "success": False,
        "shot_name": "",
        "sequence_name": "",
        "manifest_path": "",
        "new_start_frame": -1,
        "new_end_frame": -1,
        "error": "",
    }

    active_show = ""
    try:
        clean_shot_name, sequence_name = _parse_shot_name(shot_name)
        result["shot_name"] = clean_shot_name
        result["sequence_name"] = sequence_name

        active_show = get_showname.run()
        if not active_show:
            raise RuntimeError("Could not identify the active Unreal show.")
        root_path = _get_sequences_root_path(sequences_root_path)
        manifest_path = _get_manifest_path(root_path, sequence_name)
        result["manifest_path"] = manifest_path

        shots = _read_manifest(manifest_path, active_show, sequence_name)
        new_start_frame, new_end_frame = _find_shot_frame_range(
            shots,
            clean_shot_name,
        )
        if sequences_root_path is None:
            import shot_manager_widget

            shot_manager_widget.sync_frame_range(
                clean_shot_name, new_start_frame, new_end_frame,
                (row["shot_name"] for row in shots),
            )
        result["new_start_frame"] = new_start_frame
        result["new_end_frame"] = new_end_frame
        result["success"] = True

        _log(
            f"Found {clean_shot_name} in {manifest_path}: "
            f"{new_start_frame}-{new_end_frame}"
        )
        return result
    except Exception as exc:
        result["error"] = str(exc)
        _log_error(str(exc))
        if result["shot_name"]:
            try:
                current = _current_range(
                    active_show, sequence_name, clean_shot_name, sequences_root_path is None
                )
                if current is not None:
                    result["new_start_frame"], result["new_end_frame"] = current
                    _log(f"Keeping current {clean_shot_name} range: {current}")
            except Exception as fallback_error:
                _log_error(f"Current range unavailable: {fallback_error}")
        return result


if __name__ == "__main__":
    _log("Module loaded. Call run(shot_name).")
