from datetime import datetime, timezone
import importlib
import json
import os
import tempfile

import unreal

import gather_all_shots_and_frame_ranges
import get_outputFolder
import get_sequences
import get_showname
import shot_manifest_validation as validation

LOG_PREFIX = "[ExportSequencesManifest]"
SCHEMA_VERSION = "1.0.0"
SEQUENCE_MANIFEST_TYPE = "sequence_shots_manifest"
PIPELINE_TOOL = "QuickWidgetTools"
PIPELINE_SCRIPT = "export_sequences_manifest.py"
LEGACY_ALL_SEQUENCES_MANIFEST_FILENAME = "all_sequences_shots_manifest.json"


def _log(message):
    unreal.log(f"{LOG_PREFIX} {message}")


def _log_warning(message):
    unreal.log_warning(f"{LOG_PREFIX} Warning: {message}")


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


def _reload_dependencies():
    importlib.reload(get_showname)
    importlib.reload(get_sequences)
    importlib.reload(gather_all_shots_and_frame_ranges)
    importlib.reload(get_outputFolder)
    importlib.reload(validation)


def _get_sequence_names(show_name):
    raw_sequences = get_sequences.run(show_name) or []
    sequence_names = sorted({validation.sequence_id(name) for name in raw_sequences})
    if not sequence_names:
        raise RuntimeError(f"No sequences found for show '{show_name}'.")
    return sequence_names


def _build_sequence_shots(show_name, sequence_name):
    """Read all fields from one exact data asset, never a sibling or default."""
    gather = gather_all_shots_and_frame_ranges
    library = unreal.EditorAssetLibrary
    folder = f"/Game/_{validation.show_id(show_name)}/Sequences/{sequence_name}"
    if not library.does_asset_exist(f"{folder}/_sequenceholder"):
        raise RuntimeError(f"Missing sequence holder for {folder}.")

    shots = []
    seen = set()
    for path in library.list_assets(folder, recursive=False, include_folder=False):
        name = gather._extract_asset_name(path)
        parsed = gather._parse_shot_name(name)
        if not parsed or parsed["sequence_prefix"].upper() != sequence_name.upper():
            continue
        if not gather._is_level_sequence_asset_path(path, name):
            continue
        key = validation.shot_id(name, sequence_name)
        if key in seen:
            raise ValueError(f"Duplicate Level Sequence for {name}.")
        seen.add(key)

        asset_path = validation.shot_data_path(show_name, sequence_name, name)
        if not library.does_asset_exist(asset_path):
            _log_warning(f"Skipping unpaired Level Sequence '{name}'. Missing {asset_path}.")
            continue
        asset = unreal.load_asset(asset_path)
        if not asset:
            raise RuntimeError(f"Failed to load shot data: {asset_path}")
        active, order = validation.read_asset_state(asset, asset_path)
        start = asset.get_editor_property("StartFrame")
        end = asset.get_editor_property("EndFrame")
        if type(start) is not int or type(end) is not int or end < start or (start, end) == (-1, -1):
            raise ValueError(f"Invalid frame range for {name}: {start!r} - {end!r}.")
        shots.append({
            "order": order,
            "show_name": show_name,
            "sequence_name": sequence_name,
            "shot_name": name,
            "start_frame": start,
            "end_frame": end,
            "level_path": gather._read_level_object_path(asset, name),
            "is_active": active,
            "is_active_value": int(active),
        })

    # Keep the historical display order. Identity always uses the full name.
    shots.sort(key=lambda row: (int(row["shot_name"].rsplit("_", 1)[1]), row["shot_name"]))
    return shots


def _build_sequence_manifest(show_name, sequence_name, sequences_root_path, sequence_output_path, shots, generated_utc):
    return {
        "schema_version": SCHEMA_VERSION,
        "manifest_type": SEQUENCE_MANIFEST_TYPE,
        "pipeline_tool": PIPELINE_TOOL,
        "pipeline_script": PIPELINE_SCRIPT,
        "generated_utc": generated_utc,
        "show_name": show_name,
        "sequence_name": sequence_name,
        "sequences_root_path": sequences_root_path,
        "sequence_output_path": sequence_output_path,
        "output_path": sequence_output_path,
        "shot_count": len(shots),
        "active_shot_count": sum(1 for shot in shots if shot["is_active"]),
        "inactive_shot_count": sum(1 for shot in shots if not shot["is_active"]),
        "shots": shots,
    }


def _get_sequence_output_path(sequences_root_path, sequence_name):
    return os.path.normpath(os.path.join(sequences_root_path, sequence_name))


def _get_sequence_manifest_path(sequences_root_path, sequence_name):
    filename = f"{sequence_name.lower()}_sequence_shots_manifest.json"
    return os.path.normpath(os.path.join(_get_sequence_output_path(sequences_root_path, sequence_name), filename))


def _get_legacy_all_sequences_manifest_path(sequences_root_path):
    return os.path.normpath(os.path.join(sequences_root_path, LEGACY_ALL_SEQUENCES_MANIFEST_FILENAME))


def _delete_legacy_all_sequences_manifest(sequences_root_path):
    legacy_manifest_path = _get_legacy_all_sequences_manifest_path(sequences_root_path)
    if not os.path.isfile(legacy_manifest_path):
        return False
    os.remove(legacy_manifest_path)
    _log(f"Deleted legacy all-sequences manifest: {legacy_manifest_path}")
    return True


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    staging_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=os.path.dirname(path),
            prefix=f".{os.path.basename(path)}.", suffix=".tmp", delete=False,
        ) as manifest_file:
            staging_path = manifest_file.name
            json.dump(data, manifest_file, indent=4, ensure_ascii=False)
            manifest_file.write("\n")
        os.replace(staging_path, path)
    finally:
        if staging_path and os.path.exists(staging_path):
            os.remove(staging_path)
    _log(f"Wrote JSON: {path}")


def run():
    try:
        _reload_dependencies()
        show_name = validation.show_id(get_showname.run())
        sequence_names = _get_sequence_names(show_name)
        sequences_root_path = _normalize_path(get_outputFolder.run(sync_output_path=False))
        if not sequences_root_path:
            raise RuntimeError("Could not resolve OutputPath from QuickWidgetToolsSettings.ini.")
        generated_utc = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        manifests = {}
        total_shot_count = 0
        _log(f"Exporting sequence manifests for show '{show_name}' to: {sequences_root_path}")
        for sequence_name in sequence_names:
            shots = _build_sequence_shots(show_name, sequence_name)
            if not shots:
                _log_warning(f"No valid shots for '{sequence_name}'. Leaving existing files intact.")
                continue
            total_shot_count += len(shots)
            sequence_output_path = _get_sequence_output_path(sequences_root_path, sequence_name)
            sequence_manifest = _build_sequence_manifest(show_name, sequence_name, sequences_root_path, sequence_output_path, shots, generated_utc)
            sequence_manifest_path = _get_sequence_manifest_path(sequences_root_path, sequence_name)
            manifests[sequence_manifest_path] = sequence_manifest
        if not manifests:
            raise RuntimeError(f"No valid shot manifests to export for '{show_name}'.")
        # Finish reading every sequence before replacing any previous export.
        for path, manifest in manifests.items():
            _write_json(path, manifest)
        try:
            _delete_legacy_all_sequences_manifest(sequences_root_path)
        except Exception as exc:
            _log_warning(f"Could not delete legacy all-sequences manifest. Error: {exc}")
        _log(f"Export finished. Wrote {len(manifests)} sequence manifest(s), {total_shot_count} total shot row(s).")
        return sequences_root_path
    except Exception as exc:
        _log_error(str(exc))
        return ""
