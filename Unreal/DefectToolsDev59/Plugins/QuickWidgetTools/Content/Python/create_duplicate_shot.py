"""
Duplicate an existing shot Level Sequence, its shot subsequences, and its shot data asset.

Blueprint usage:
    import create_duplicate_shot
    import importlib
    importlib.reload(create_duplicate_shot)

    result = create_duplicate_shot.run(
        show_name,
        sequence_name,
        old_shot_name,
        new_shot_name,
    )

What this does:
    - Validates that the old master shot sequence exists.
    - Validates that the new master shot sequence does not already exist.
    - Plans one copy per Level Sequence package under the old SubSequences folder.
    - Checks destination collisions and local links before writing any assets.
    - Skips local packages ending in _restored and omits their sections from the copy.
    - Copies all other versions and remaps nested links after every target exists.
    - Duplicates the intact master and retargets its sections in place.
    - Preserves shared references, track layout, section timing and version choices.
    - Duplicates the old shot data asset to <new_shot_name>_Data when one exists.
    - Updates common shot data properties on the duplicated data asset.
    - Resets the duplicated data asset ShotOrderNumber to 9999.

Returns:
    bool: True on success, or False on failure.
"""

import re
import unreal


LOG_PREFIX = "[CreateDuplicateShot]"

CORE_SUBSEQUENCE_ORDER = ["ANM", "CAM", "ENV", "FX", "LGT", "LVL", "PREVIS"]
VERSION_PATTERN = re.compile(r"_v\d{3}$", re.IGNORECASE)
DEFAULT_SHOT_ORDER_NUMBER = 9999


def _log(message):
    unreal.log(f"{LOG_PREFIX} {message}")


def _log_warning(message):
    unreal.log_warning(f"{LOG_PREFIX} Warning: {message}")


def _log_error(message):
    unreal.log_error(f"{LOG_PREFIX} Error: {message}")


def _sanitize_show_name(value):
    if value is None:
        return ""
    return "".join(ch for ch in str(value) if ch.isalnum())


def _sanitize_sequence_name(value):
    if value is None:
        return ""
    cleaned = re.sub(r"[^A-Za-z0-9_]", "", str(value))
    return cleaned.upper()


def _sanitize_shot_name(value):
    if value is None:
        return ""
    cleaned = re.sub(r"[^A-Za-z0-9_]", "", str(value))
    return cleaned.upper()


def _ensure_folder(path):
    if unreal.EditorAssetLibrary.does_directory_exist(path):
        return True
    if unreal.EditorAssetLibrary.make_directory(path):
        _log(f"Created folder: {path}")
        return True
    _log_error(f"Failed to create folder: {path}")
    return False


def _get_asset_name_from_package_path(package_path):
    package_path = _get_package_path(package_path)
    return package_path.rsplit("/", 1)[-1]


def _get_package_path(asset_path):
    """
    Convert either package paths or dotted object paths to package paths.

    Examples:
        /Game/Foo/Bar -> /Game/Foo/Bar
        /Game/Foo/Bar.Bar -> /Game/Foo/Bar
    """
    if not asset_path:
        return ""

    value = str(asset_path)
    folder_path, asset_reference_name = value.rsplit("/", 1)
    package_name = asset_reference_name.split(".", 1)[0]
    return f"{folder_path}/{package_name}"


def _get_sequence_tracks(sequence):
    if hasattr(sequence, "get_tracks"):
        return sequence.get_tracks()

    if hasattr(sequence, "get_master_tracks"):
        return sequence.get_master_tracks()

    raise RuntimeError("Unable to inspect sequence tracks.")


def _add_subsequence_track(sequence):
    if hasattr(sequence, "add_track"):
        return sequence.add_track(unreal.MovieSceneSubTrack)

    if hasattr(sequence, "add_master_track"):
        return sequence.add_master_track(unreal.MovieSceneSubTrack)

    _log_error("Unable to create subsequence track: sequence has neither add_track() nor add_master_track().")
    return None


def _get_track_sections(track):
    if hasattr(track, "get_sections"):
        return track.get_sections()

    if hasattr(unreal, "MovieSceneTrackExtensions") and hasattr(unreal.MovieSceneTrackExtensions, "get_sections"):
        return unreal.MovieSceneTrackExtensions.get_sections(track)

    raise RuntimeError("Unable to inspect track sections.")


def _set_subsequence_reference(section, sequence_asset):
    if hasattr(section, "set_sequence"):
        section.set_sequence(sequence_asset)
        return True

    if hasattr(section, "set_sub_sequence"):
        section.set_sub_sequence(sequence_asset)
        return True

    try:
        section.set_editor_property("sub_sequence", sequence_asset)
        return True
    except Exception:
        return False


def _get_subsequence_reference(section):
    if hasattr(section, "get_sequence"):
        return section.get_sequence()

    if hasattr(section, "get_sub_sequence"):
        return section.get_sub_sequence()

    return section.get_editor_property("sub_sequence")


def _frame_to_int(value):
    if value is None:
        return None

    if isinstance(value, int) and not isinstance(value, bool):
        return value

    if hasattr(value, "value"):
        try:
            return int(value.value)
        except Exception:
            return None

    try:
        return int(value)
    except Exception:
        return None


def _get_sequence_playback_start(sequence):
    if hasattr(sequence, "get_playback_start"):
        try:
            return _frame_to_int(sequence.get_playback_start())
        except Exception:
            return None

    return None


def _get_sequence_playback_end(sequence):
    if hasattr(sequence, "get_playback_end"):
        try:
            return _frame_to_int(sequence.get_playback_end())
        except Exception:
            return None

    return None


def _set_section_range(section, start_frame, end_frame):
    if start_frame is None or end_frame is None:
        return False

    if hasattr(section, "set_range"):
        section.set_range(start_frame, end_frame)
        return True

    if hasattr(section, "set_start_frame") and hasattr(section, "set_end_frame"):
        section.set_start_frame(start_frame)
        section.set_end_frame(end_frame)
        return True
    return False


def _get_relative_path(asset_path, root_path):
    package_path = _get_package_path(asset_path)
    root_path = root_path.rstrip("/")

    if package_path == root_path:
        return ""

    prefix = f"{root_path}/"
    if not package_path.startswith(prefix):
        return ""

    return package_path[len(prefix):]


def _replace_shot_name_in_asset_name(old_asset_name, old_shot_name, new_shot_name):
    if old_asset_name.startswith(old_shot_name):
        return f"{new_shot_name}{old_asset_name[len(old_shot_name):]}"

    if old_shot_name in old_asset_name:
        return old_asset_name.replace(old_shot_name, new_shot_name)

    _log_warning(
        f"Asset name '{old_asset_name}' did not contain old shot name '{old_shot_name}'. "
        f"Prefixing with new shot name."
    )
    return f"{new_shot_name}_{old_asset_name}"


def _infer_subsequence_folder_name(asset_name, old_shot_name, new_shot_name):
    normalized_name = asset_name

    if normalized_name.startswith(new_shot_name):
        remainder = normalized_name[len(new_shot_name):]
    elif normalized_name.startswith(old_shot_name):
        remainder = normalized_name[len(old_shot_name):]
    else:
        remainder = normalized_name

    remainder = remainder.lstrip("_")
    remainder = VERSION_PATTERN.sub("", remainder)

    if not remainder:
        return "MISC"

    return remainder.split("_", 1)[0].upper()


def _get_destination_subsequence_folder(old_asset_path, old_root, new_root, old_shot_name, new_shot_name, new_asset_name):
    relative_path = _get_relative_path(old_asset_path, old_root)
    relative_parts = [part for part in relative_path.split("/") if part]

    if len(relative_parts) > 1:
        old_relative_folder = "/".join(relative_parts[:-1])
        new_relative_folder = old_relative_folder.replace(old_shot_name, new_shot_name)
        return f"{new_root}/{new_relative_folder}"

    folder_name = _infer_subsequence_folder_name(new_asset_name, old_shot_name, new_shot_name)
    return f"{new_root}/{folder_name}"


def _sort_subsequence_item(item):
    asset_path, _sequence_asset = item
    asset_name = _get_asset_name_from_package_path(asset_path)

    suffix_folder = "ZZZ"
    parts = _get_package_path(asset_path).split("/")
    if "SubSequences" in parts:
        index = parts.index("SubSequences")
        if index + 1 < len(parts) - 1:
            suffix_folder = parts[index + 1]

    try:
        order_index = CORE_SUBSEQUENCE_ORDER.index(suffix_folder.upper())
    except ValueError:
        order_index = len(CORE_SUBSEQUENCE_ORDER)

    return order_index, suffix_folder, asset_name


def _is_restored_package(package):
    # A restored file can still contain the original, unsuffixed object name.
    return package.casefold().endswith("_restored")


def _list_old_subsequence_assets(old_subsequence_root):
    library = unreal.EditorAssetLibrary
    if not library.does_directory_exist(old_subsequence_root):
        _log_warning(f"Old SubSequences folder does not exist: {old_subsequence_root}")
        return {}

    # list_assets can return multiple object paths for one package.
    sequences = {}
    seen = set()
    for asset_path in library.list_assets(old_subsequence_root, recursive=True, include_folder=False):
        package = _get_package_path(asset_path)
        key = package.casefold()
        if key in seen:
            _log(f"Skipping repeated object entry for package: {package}")
            continue
        seen.add(key)
        if _is_restored_package(package):
            _log(f"Skipping restored subsequence package: {package}")
            continue
        asset = library.load_asset(package)
        if not asset:
            raise RuntimeError(f"Cannot inspect asset in SubSequences: {package}")
        if not isinstance(asset, unreal.LevelSequence):
            _log_warning(f"Skipping non-LevelSequence asset in SubSequences: {package}")
            continue
        if _get_package_path(asset.get_path_name()).casefold() != key:
            _log(f"Skipping redirector to a different package: {package}")
            continue
        sequences[package] = asset
    return sequences


def _subsequence_links(sequence):
    for track in _get_sequence_tracks(sequence):
        if isinstance(track, unreal.MovieSceneSubTrack):
            for section in _get_track_sections(track):
                target = _get_subsequence_reference(section)
                if target:
                    yield track, section, _get_package_path(target.get_path_name())


def _plan_subsequence_copies(master, old_root, new_root, old_shot_name, new_shot_name):
    sources = _list_old_subsequence_assets(old_root)
    plan = {}
    destinations = {}
    for package, sequence in sources.items():
        name = _replace_shot_name_in_asset_name(
            _get_asset_name_from_package_path(package), old_shot_name, new_shot_name
        )
        folder = _get_destination_subsequence_folder(
            package, old_root, new_root, old_shot_name, new_shot_name, name
        )
        destination = f"{folder}/{name}"
        previous = destinations.get(destination.casefold())
        if previous:
            raise RuntimeError(f"Both {previous} and {package} would copy to {destination}")
        if unreal.EditorAssetLibrary.does_asset_exist(destination):
            raise RuntimeError(f"Destination subsequence asset already exists: {destination}")
        destinations[destination.casefold()] = package
        plan[package.casefold()] = (sequence, destination)

    # An omitted local asset must not quietly become a link back to the old shot.
    prefix = old_root.rstrip("/").casefold() + "/"
    restored_links = set()
    for parent in [master, *sources.values()]:
        for _, _, path in _subsequence_links(parent):
            key = path.casefold()
            if not key.startswith(prefix):
                continue
            if _is_restored_package(path):
                restored_links.add(key)
            elif key not in plan:
                raise RuntimeError(f"Missing local subsequence: {parent.get_path_name()} -> {path}")
    _log(f"Planned {len(plan)} unique subsequence copies.")
    return plan, restored_links


def _duplicate_sequence(source, destination):
    library = unreal.EditorAssetLibrary
    package = _get_package_path(source.get_path_name())
    _log(f"Duplicating Level Sequence: {package} -> {destination}")
    if library.does_asset_exist(destination) or not library.duplicate_asset(package, destination):
        raise RuntimeError(f"Failed to duplicate Level Sequence: {package} -> {destination}")
    result = library.load_asset(destination)
    if (not isinstance(result, unreal.LevelSequence)
            or _get_package_path(result.get_path_name()).casefold() != destination.casefold()):
        raise RuntimeError(f"Invalid duplicated Level Sequence: {destination}")
    return result


def _remap_sequence_links(source, duplicate, copies, restored_links):
    """Retarget sections in place, dropping only links to local restored packages."""
    original = list(_subsequence_links(source))
    current = list(_subsequence_links(duplicate))
    if len(current) != len(original):
        raise RuntimeError(f"Subsequence count changed while duplicating {source.get_path_name()}")

    kept = len(original)
    for (_, _, source_path), (track, section, current_path) in zip(original, current):
        if source_path.casefold() in restored_links:
            if current_path.casefold() != source_path.casefold():
                raise RuntimeError(f"Unexpected reference in {duplicate.get_path_name()}: {current_path}")
            duplicate.modify()
            track.modify()
            track.remove_section(section)
            if section in _get_track_sections(track):
                raise RuntimeError(f"Failed to omit restored subsequence: {source_path}")
            _log(f"Omitted restored subsequence link from copy: {source_path}")
            kept -= 1
            continue
        target = copies.get(source_path.casefold())
        # Assets outside this shot's SubSequences tree are deliberately shared.
        expected = _get_package_path(target.get_path_name()) if target else source_path
        if current_path.casefold() == expected.casefold():
            continue
        if not target or current_path.casefold() != source_path.casefold():
            raise RuntimeError(f"Unexpected reference in {duplicate.get_path_name()}: {current_path}")
        duplicate.modify()
        section.modify()
        if not _set_subsequence_reference(section, target):
            raise RuntimeError(f"Failed to set subsequence reference: {expected}")
        # SetSequence can silently decline an incompatible or locked edit.
        actual = _get_subsequence_reference(section)
        if not actual or _get_package_path(actual.get_path_name()).casefold() != expected.casefold():
            raise RuntimeError(f"Subsequence reference did not stick: {source_path} -> {expected}")
    return kept


def _duplicate_subsequence_assets(plan, restored_links):
    copies = {}
    for key, (source, destination) in plan.items():
        if not _ensure_folder(destination.rsplit("/", 1)[0]):
            raise RuntimeError(f"Cannot create folder for {destination}")
        copies[key] = _duplicate_sequence(source, destination)

    # A sequence can reference a sibling that sorts after it, even several levels deep.
    for key, (source, destination) in plan.items():
        _remap_sequence_links(source, copies[key], copies, restored_links)
        if not unreal.EditorAssetLibrary.save_loaded_asset(copies[key]):
            raise RuntimeError(f"Failed to save duplicated subsequence: {destination}")
    return copies


def _try_set_editor_property(asset_object, property_name, value):
    try:
        asset_object.set_editor_property(property_name, value)
        _log(f"Set {property_name}={value!r}")
        return True
    except Exception:
        return False


def _update_duplicated_shot_data_asset(asset_object, asset_path, sequence_name, new_shot_name, start_frame, end_frame):
    if not asset_object:
        _log_error(f"Shot data asset object is invalid: {asset_path}")
        return ""

    _try_set_editor_property(asset_object, "IsActive", True)

    if not _try_set_editor_property(
        asset_object,
        "ShotOrderNumber",
        DEFAULT_SHOT_ORDER_NUMBER,
    ):
        _log_error(
            f"Failed to set ShotOrderNumber={DEFAULT_SHOT_ORDER_NUMBER} "
            f"on duplicated shot data asset: {asset_path}"
        )
        return ""

    if start_frame is not None:
        _try_set_editor_property(asset_object, "StartFrame", int(start_frame))

    if end_frame is not None:
        _try_set_editor_property(asset_object, "EndFrame", int(end_frame))

    # Optional metadata fields. Some versions of BP_ShotDataAsset may not have these.
    for property_name in ("ShotName", "Shot", "ShotId", "ShotID"):
        if _try_set_editor_property(asset_object, property_name, new_shot_name):
            break

    for property_name in ("SequenceName", "Sequence", "SequenceId", "SequenceID"):
        if _try_set_editor_property(asset_object, property_name, sequence_name):
            break

    if not unreal.EditorAssetLibrary.save_loaded_asset(asset_object):
        _log_error(f"Failed to save duplicated shot data asset: {asset_path}")
        return ""

    _log(f"Saved duplicated shot data asset: {asset_path}")
    return asset_path


def _duplicate_shot_data_asset(old_shot_folder, new_shot_folder, old_shot_name, new_shot_name, sequence_name, start_frame, end_frame):
    old_data_asset_name = f"{old_shot_name}_Data"
    new_data_asset_name = f"{new_shot_name}_Data"
    old_data_asset_path = f"{old_shot_folder}/{old_data_asset_name}"
    new_data_asset_path = f"{new_shot_folder}/{new_data_asset_name}"

    if not unreal.EditorAssetLibrary.does_asset_exist(old_data_asset_path):
        _log_warning(f"Old shot data asset does not exist, skipping data asset duplicate: {old_data_asset_path}")
        return ""

    if unreal.EditorAssetLibrary.does_asset_exist(new_data_asset_path):
        _log_error(f"New shot data asset already exists: {new_data_asset_path}")
        return ""

    _log(f"Duplicating shot data asset: {old_data_asset_path} -> {new_data_asset_path}")
    duplicated_asset = unreal.EditorAssetLibrary.duplicate_asset(old_data_asset_path, new_data_asset_path)
    if not duplicated_asset:
        _log_error(f"Failed to duplicate shot data asset: {old_data_asset_path} -> {new_data_asset_path}")
        return ""

    loaded_asset = unreal.EditorAssetLibrary.load_asset(new_data_asset_path)
    if not loaded_asset:
        _log_error(f"Duplicated shot data asset could not be loaded: {new_data_asset_path}")
        return ""

    return _update_duplicated_shot_data_asset(
        loaded_asset,
        new_data_asset_path,
        sequence_name,
        new_shot_name,
        start_frame,
        end_frame,
    )


def _add_unlinked_subsequences(master, copies):
    """Preserve the original fallback for a source master without any links."""
    items = [(_get_package_path(asset.get_path_name()), asset) for asset in copies.values()]
    for path, asset in sorted(items, key=_sort_subsequence_item):
        track = _add_subsequence_track(master)
        section = track.add_section() if track else None
        if (not section or not _set_subsequence_reference(section, asset)
                or _get_subsequence_reference(section) != asset):
            raise RuntimeError(f"Failed to add subsequence to empty master: {path}")
        start = _get_sequence_playback_start(asset)
        end = _get_sequence_playback_end(asset)
        if not _set_section_range(section, start, end):
            raise RuntimeError(f"Failed to set subsequence range: {path}")


def run(show_name, sequence_name, old_shot_name, new_shot_name):
    try:
        sanitized_show_name = _sanitize_show_name(show_name)
        sanitized_sequence_name = _sanitize_sequence_name(sequence_name)
        sanitized_old_shot_name = _sanitize_shot_name(old_shot_name)
        sanitized_new_shot_name = _sanitize_shot_name(new_shot_name)

        _log(f"Sanitized show_name: {sanitized_show_name}")
        _log(f"Sanitized sequence_name: {sanitized_sequence_name}")
        _log(f"Sanitized old_shot_name: {sanitized_old_shot_name}")
        _log(f"Sanitized new_shot_name: {sanitized_new_shot_name}")

        if not sanitized_show_name:
            _log_error("show_name was empty after sanitizing.")
            return False

        if not sanitized_sequence_name:
            _log_error("sequence_name was empty after sanitizing.")
            return False

        if not sanitized_old_shot_name:
            _log_error("old_shot_name was empty after sanitizing.")
            return False

        if not sanitized_new_shot_name:
            _log_error("new_shot_name was empty after sanitizing.")
            return False

        if sanitized_old_shot_name == sanitized_new_shot_name:
            _log_error("old_shot_name and new_shot_name cannot be the same.")
            return False

        base_sequence_folder = f"/Game/_{sanitized_show_name}/Sequences/{sanitized_sequence_name}"
        sequence_holder_path = f"{base_sequence_folder}/_sequenceholder"
        old_master_sequence_path = f"{base_sequence_folder}/{sanitized_old_shot_name}"
        new_master_sequence_path = f"{base_sequence_folder}/{sanitized_new_shot_name}"
        old_subsequence_root = f"{old_master_sequence_path}/SubSequences"
        new_shot_folder = new_master_sequence_path
        new_subsequence_root = f"{new_shot_folder}/SubSequences"
        old_data_asset_path = f"{old_master_sequence_path}/{sanitized_old_shot_name}_Data"
        new_data_asset_path = f"{new_shot_folder}/{sanitized_new_shot_name}_Data"

        if not unreal.EditorAssetLibrary.does_directory_exist(base_sequence_folder):
            _log_error(f"Sequence folder does not exist: {base_sequence_folder}")
            return False

        if not unreal.EditorAssetLibrary.does_asset_exist(sequence_holder_path):
            _log_error(f"Sequence folder does not contain required '_sequenceholder': {sequence_holder_path}")
            return False

        if not unreal.EditorAssetLibrary.does_asset_exist(old_master_sequence_path):
            _log_error(f"Old master shot Level Sequence does not exist: {old_master_sequence_path}")
            return False

        if unreal.EditorAssetLibrary.does_asset_exist(new_master_sequence_path):
            _log_error(f"New master shot Level Sequence already exists: {new_master_sequence_path}")
            return False

        if unreal.EditorAssetLibrary.does_directory_exist(new_shot_folder):
            _log_error(f"New shot content folder already exists: {new_shot_folder}")
            return False

        if unreal.EditorAssetLibrary.does_asset_exist(new_data_asset_path):
            _log_error(f"New shot data asset already exists: {new_data_asset_path}")
            return False

        if unreal.EditorAssetLibrary.does_asset_exist(old_data_asset_path):
            _log(f"Old shot data asset found: {old_data_asset_path}")
        else:
            _log_warning(f"Old shot data asset not found. Duplicate will continue without data asset: {old_data_asset_path}")

        old_master_sequence = unreal.EditorAssetLibrary.load_asset(old_master_sequence_path)
        if not old_master_sequence or not isinstance(old_master_sequence, unreal.LevelSequence):
            _log_error(f"Old master asset is invalid or not a Level Sequence: {old_master_sequence_path}")
            return False

        plan, restored_links = _plan_subsequence_copies(
            old_master_sequence, old_subsequence_root, new_subsequence_root,
            sanitized_old_shot_name, sanitized_new_shot_name,
        )
        if not _ensure_folder(new_shot_folder) or not _ensure_folder(new_subsequence_root):
            return False

        copies = _duplicate_subsequence_assets(plan, restored_links)
        new_master_sequence = _duplicate_sequence(old_master_sequence, new_master_sequence_path)
        links = _remap_sequence_links(old_master_sequence, new_master_sequence, copies, restored_links)
        # A master that linked only restored versions must not pick up unrelated versions.
        if not links and copies and not any(_subsequence_links(old_master_sequence)):
            _log_warning("Source master has no subsequence links. Adding all copied sequences.")
            _add_unlinked_subsequences(new_master_sequence, copies)
            links = len(copies)
        if not unreal.EditorAssetLibrary.save_loaded_asset(new_master_sequence):
            _log_error(f"Failed to save duplicated master sequence: {new_master_sequence_path}")
            return False
        _log(f"Saved {len(copies)} subsequence assets and {links} master links.")

        master_start_frame = _get_sequence_playback_start(new_master_sequence)
        master_end_frame = _get_sequence_playback_end(new_master_sequence)
        if master_end_frame is not None:
            # Sequencer has an exclusive upper bound. Shot Data stores the last frame.
            master_end_frame -= 1

        if unreal.EditorAssetLibrary.does_asset_exist(old_data_asset_path):
            duplicated_data_asset_path = _duplicate_shot_data_asset(
                old_master_sequence_path,
                new_shot_folder,
                sanitized_old_shot_name,
                sanitized_new_shot_name,
                sanitized_sequence_name,
                master_start_frame,
                master_end_frame,
            )
            if not duplicated_data_asset_path:
                _log_error("Shot data asset duplicate failed.")
                return False

        _log(f"Duplicated shot successfully: {new_master_sequence_path}")
        return True

    except Exception as exc:
        _log_error(str(exc))
        return False
