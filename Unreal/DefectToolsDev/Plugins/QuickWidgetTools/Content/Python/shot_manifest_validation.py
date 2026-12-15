"""Shared identity checks for the Shot Manager JSON buttons."""

import json
import os
import re


def sequence_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9]{3}", value):
        raise ValueError(f"Invalid three-character sequence name: {value!r}")
    return value.upper()


def show_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"_?[a-zA-Z0-9][a-zA-Z0-9_]*", value):
        raise ValueError(f"Invalid show name: {value!r}")
    return value.removeprefix("_")


def shot_id(value, sequence_name):
    # Never strip punctuation or parse the numeric groups as integers. Unreal
    # ignores case, but every section digit and leading zero identifies a shot.
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[a-zA-Z0-9]{3}_[0-9]{3}_[0-9]{4,}", value)
        or value[:3].upper() != sequence_name.upper()
    ):
        raise ValueError(f"Invalid full shot ID for {sequence_name}: {value!r}")
    return value.upper()


def shot_data_path(show_name, sequence_name, shot_name):
    asset_name = f"{shot_name}_Data"
    return (
        f"/Game/_{show_id(show_name)}/Sequences/{sequence_name}/"
        f"{shot_name}/{asset_name}.{asset_name}"
    )


def read_asset_state(asset, expected_path):
    actual_path = str(asset.get_path_name())
    if actual_path.casefold() != expected_path.casefold():
        raise ValueError(f"Expected {expected_path}, but Unreal resolved {actual_path}.")
    active = asset.get_editor_property("IsActive")
    order = asset.get_editor_property("ShotOrderNumber")
    if not isinstance(active, bool) or type(order) is not int:
        raise ValueError(f"Invalid IsActive or ShotOrderNumber property on {actual_path}.")
    return active, order


def validate_count(payload, key, expected):
    if key in payload and (type(payload[key]) is not int or payload[key] != expected):
        raise ValueError(f"Manifest {key} is {payload[key]!r}, expected {expected}.")


def validate_manifest(payload, show_name, sequence_name, manifest_path=None):
    """Validate the entire sequence before either importer can apply a row."""
    if not isinstance(payload, dict):
        raise ValueError("JSON root must be an object.")
    if payload.get("manifest_type", "sequence_shots_manifest") != "sequence_shots_manifest":
        raise ValueError(f"Unsupported manifest type: {payload['manifest_type']!r}")
    if not str(payload.get("schema_version", "1.0.0")).startswith("1."):
        raise ValueError(f"Unsupported manifest schema: {payload['schema_version']!r}")
    show = show_id(show_name).casefold()
    sequence = sequence_id(sequence_name)

    def check_scope(row, label):
        if show_id(row.get("show_name")).casefold() != show:
            raise ValueError(f"{label} show is {row['show_name']!r}, expected {show_name!r}.")
        if sequence_id(row.get("sequence_name")) != sequence:
            raise ValueError(f"{label} sequence is {row['sequence_name']!r}, expected {sequence!r}.")

    check_scope(payload, "Manifest")
    shots = payload.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("Manifest 'shots' must be a non-empty list.")
    validate_count(payload, "shot_count", len(shots))
    seen = set()
    for row in shots:
        if not isinstance(row, dict):
            raise ValueError("Manifest contains a non-object shot row.")
        name = shot_id(row.get("shot_name"), sequence)
        if name in seen:
            raise ValueError(f"Duplicate shot ID in manifest: {name}")
        seen.add(name)
        if "show_name" in row or "sequence_name" in row:
            check_scope({
                "show_name": row.get("show_name", show_name),
                "sequence_name": row.get("sequence_name", sequence),
            }, name)

    # Shot Manager preserves the source export timestamp. A fresh Export JSON
    # leaves the previous reviewed file beside it, so guard against stale imports.
    if manifest_path:
        source_path = os.path.join(
            os.path.dirname(manifest_path), f"{sequence.lower()}_sequence_shots_manifest.json"
        )
        if os.path.isfile(source_path):
            with open(source_path, encoding="utf-8-sig") as stream:
                source = json.load(stream)
            source_rows = validate_manifest(source, show_name, sequence)
            if (
                payload.get("generated_utc") != source.get("generated_utc")
                or seen != {row["shot_name"].upper() for row in source_rows}
            ):
                raise ValueError(
                    f"Updated manifest does not match the current {sequence} Unreal export. "
                    "Review and export the latest shot list in Shot Manager."
                )
    return shots
