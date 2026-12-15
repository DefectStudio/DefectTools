# -*- coding: utf-8 -*-
"""
initialize_show.py

Designed to be called from an Editor Utility Widget via:
    import initialize_show
    import importlib
    importlib.reload(initialize_show)
    initialize_show.run()

What it does:
- Uses the current Unreal project's .uproject filename or an explicit manual name
- Saves the name and show-folder pointer in the project's per-user settings
- Creates or repairs starter Unreal content folders and placeholder Blueprints
- Tracks automatic name and folder completion separately, with manual overrides
- Never creates external show folders, subdirectories, or manifests during initialization
- Never recursively saves the whole show directory
- Safe to re-run
- Logs all actions
"""

import json
import os
import re
import tempfile
import traceback

import unreal


# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------

DEFAULT_SHOW_NAME = "showname"
PLACEHOLDER_ASSET_NAME = "_folderholder"
ROOT_PLACEHOLDER_ASSET_NAME = "_showholder"

SETTINGS_FILE_NAME = "QuickWidgetToolsSettings.ini"
SETTINGS_SECTION = "/Script/QuickWidgetTools.RenderToolSettings"
SHOW_NAME_SETTINGS_KEY = "show_name"
AUTO_INITIALIZED_SHOW_NAME_KEY = "AutoInitializedShowName"
AUTO_INITIALIZED_SHOW_FOLDER_KEY = "AutoInitializedShowFolder"
AUTO_INITIALIZED_SHOW_FOLDER_NAME_KEY = "AutoInitializedShowFolderName"
SHOW_FOLDER_SOURCE_KEY = "ShowFolderSource"
SHOW_FILE_SERVER_PATH_KEY = "ShowFileServerPath"

SHOW_MANIFEST_FILE_NAME = "_show_manifest.json"

FOLDER_TREE = {
    "Assets": [
        "chr_ExampleCharacter",
        "lvl_ExampleLevel",
        "prp_ExampleProp",
        "fol_ExampleFoliage",
        "vhl_ExampleVehicle",
        "mat_ExampleMaterial",
        "msc_ExampleMisc",
        "fx_ExampleFX",
    ],
    "Sequences": [],
    "RenderSettings": [
        "OCIO",
    ],
    "Audio": [],
}

# Legacy filesystem layout helpers below are not part of project initialization.
# The external show structure is owned by another system.
FILE_SERVER_TOP_LEVEL_FOLDERS = (
    "assets",
    "sequences",
    "render_settings",
    "audio",
)


# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------

def log(message):
    unreal.log(f"[InitializeShow] {message}")


def log_warning(message):
    unreal.log_warning(f"[InitializeShow] {message}")


def log_error(message):
    unreal.log_error(f"[InitializeShow] {message}")


# -----------------------------------------------------------------------------
# Name utilities
# -----------------------------------------------------------------------------

def get_project_show_name():
    """Use the open .uproject's filename, preserving its original casing."""
    project_file = unreal.Paths.get_project_file_path()
    if not project_file:
        raise RuntimeError("Cannot determine the current Unreal project file.")

    project_name = os.path.splitext(os.path.basename(project_file))[0].strip()
    if not project_name:
        raise RuntimeError("The current Unreal project file has no project name.")
    return project_name


def to_lower_safe_name(raw_text):
    parts = re.findall(r"[A-Za-z0-9]+", raw_text or "")
    return "".join(parts).lower()


def sanitize_show_name(user_text):
    """
    Builds the default new-show folder name.

    Existing show folders are resolved separately with exact casing, so entering
    S3Bishop can correctly match /Game/_S3Bishop instead of forcing /Game/_s3bishop.
    """
    cleaned = to_lower_safe_name((user_text or "").strip())
    cleaned = re.sub(r"[^a-z0-9]", "", cleaned)

    if not cleaned:
        cleaned = DEFAULT_SHOW_NAME

    if cleaned[0].isdigit():
        cleaned = "show" + cleaned

    return "_" + cleaned


def show_match_key(value):
    text = str(value or "").strip()
    if text.startswith("_"):
        text = text[1:]
    return to_lower_safe_name(text)


# -----------------------------------------------------------------------------
# Unreal path helpers
# -----------------------------------------------------------------------------

def join_game_path(parent, child):
    return f"{parent.rstrip('/')}/{child.strip('/')}"


def build_all_game_paths(show_folder_name):
    """
    Returns every folder path we want, including the root show folder.
    """
    root = f"/Game/{show_folder_name}"
    paths = [root]

    for top_level, children in FOLDER_TREE.items():
        top_path = join_game_path(root, top_level)
        paths.append(top_path)

        for child in children:
            child_path = join_game_path(top_path, child)
            paths.append(child_path)

    return paths


def get_placeholder_asset_name(folder_game_path, root_game_path):
    if folder_game_path.rstrip("/") == root_game_path.rstrip("/"):
        return ROOT_PLACEHOLDER_ASSET_NAME
    return PLACEHOLDER_ASSET_NAME


def get_placeholder_asset_path(folder_game_path, root_game_path):
    placeholder_asset_name = get_placeholder_asset_name(folder_game_path, root_game_path)
    return f"{folder_game_path.rstrip('/')}/{placeholder_asset_name}"


def find_existing_show_root_game_path(requested_show_name, fallback_sanitized_show_name):
    """
    Returns:
        (root_game_path, exists)

    This searches top-level /Game folders for a case-insensitive show-name match
    and uses the exact existing folder path when found.
    """
    target_key = show_match_key(requested_show_name)
    fallback_root = f"/Game/{fallback_sanitized_show_name}"

    try:
        asset_registry = unreal.AssetRegistryHelpers.get_asset_registry()
        sub_paths = asset_registry.get_sub_paths("/Game", recurse=False)
    except Exception as exc:
        log_warning(f"Could not query /Game sub paths from asset registry: {exc}")
        sub_paths = []

    for folder_path in sorted(sub_paths):
        folder_name = folder_path.split("/")[-1]
        if not folder_name.startswith("_"):
            continue
        if show_match_key(folder_name) != target_key:
            continue

        showholder_asset_path = f"{folder_path.rstrip('/')}/{ROOT_PLACEHOLDER_ASSET_NAME}"
        if unreal.EditorAssetLibrary.does_asset_exist(showholder_asset_path):
            log(f"Found existing show folder by _showholder: {folder_path}")
            return folder_path, True

        if unreal.EditorAssetLibrary.does_directory_exist(folder_path):
            log(f"Found existing show folder by directory match: {folder_path}")
            return folder_path, True

    if unreal.EditorAssetLibrary.does_directory_exist(fallback_root):
        log(f"Found existing show folder by fallback path: {fallback_root}")
        return fallback_root, True

    return fallback_root, False


# -----------------------------------------------------------------------------
# Settings helpers
# -----------------------------------------------------------------------------

def normalize_file_path(path_value):
    value = str(path_value or "").strip()
    if not value:
        return ""

    value = value.replace("\\", "/")
    while "//" in value:
        value = value.replace("//", "/")

    return value.rstrip("/")


def find_config_dir(project_dir):
    candidates = [
        os.path.join(project_dir, "Saved", "Config", "WindowsEditor"),
        os.path.join(project_dir, "Saved", "Config", "Windows"),
        os.path.join(project_dir, "Saved", "Config"),
    ]

    for folder in candidates:
        log(f"Checking config folder candidate: {folder}")
        if os.path.isdir(folder):
            log(f"Using existing config folder: {folder}")
            return folder

    fallback = os.path.join(project_dir, "Saved", "Config", "WindowsEditor")
    log_warning(f"No candidate config folder existed. Falling back to: {fallback}")
    return fallback


def get_settings_file_path():
    project_dir = unreal.Paths.project_dir()
    log(f"Project dir: {project_dir}")

    config_dir = find_config_dir(project_dir)
    settings_path = os.path.join(config_dir, SETTINGS_FILE_NAME)
    settings_path = os.path.normpath(settings_path)

    log(f"Resolved settings file path: {settings_path}")
    return settings_path


def read_text_file(path):
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write_text_file(path, text):
    settings_dir = os.path.dirname(path) or "."
    os.makedirs(settings_dir, exist_ok=True)
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=f".{os.path.basename(path)}.", suffix=".tmp", dir=settings_dir
    )
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temporary_path, path)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def restore_settings_after_failure(settings_path, before_text):
    try:
        if read_text_file(settings_path) != before_text:
            write_text_file(settings_path, before_text)
    except Exception as exc:
        log_error(f"Could not restore initialization settings after failure: {exc}")


def find_section_bounds(lines, section_name):
    section_header = f"[{section_name}]"
    section_start = -1
    section_end = len(lines)

    for i, line in enumerate(lines):
        if line.strip() == section_header:
            section_start = i
            break

    if section_start == -1:
        return -1, -1

    for i in range(section_start + 1, len(lines)):
        stripped = lines[i].strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section_end = i
            break

    return section_start, section_end


def get_section_value(text, section_name, key):
    lines = text.splitlines()
    section_start, section_end = find_section_bounds(lines, section_name)
    if section_start == -1:
        return ""

    prefix = f"{key}="
    for i in range(section_start + 1, section_end):
        stripped = lines[i].strip()
        if stripped.startswith(prefix):
            return stripped[len(prefix):].strip()

    return ""


def upsert_section_key(existing_text, section_name, key, value):
    lines = existing_text.splitlines()
    section_header = f"[{section_name}]"
    new_key_line = f"{key}={value}"

    section_start, section_end = find_section_bounds(lines, section_name)

    if section_start == -1:
        log(f"Section not found. Appending new section: {section_header}")
        if existing_text and not existing_text.endswith("\n"):
            existing_text += "\n"
        if existing_text and not existing_text.endswith("\n\n"):
            existing_text += "\n"
        existing_text += f"{section_header}\n{new_key_line}\n"
        return existing_text

    prefix = f"{key}="
    for i in range(section_start + 1, section_end):
        stripped = lines[i].strip()
        if stripped.startswith(prefix):
            if lines[i] == new_key_line:
                log(f"Settings key already correct: {key}={value}")
            else:
                log(f"Updating {key} on line {i + 1}.")
                lines[i] = new_key_line
            return "\n".join(lines) + "\n"

    log(f"Adding {key} inside existing section before line {section_end + 1}.")
    lines.insert(section_end, new_key_line)
    return "\n".join(lines) + "\n"


def write_show_name_setting(requested_show_name, auto_initialized=False):
    """
    Writes:
        [/Script/QuickWidgetTools.RenderToolSettings]
        show_name=<requested_show_name>
    """
    settings_path = get_settings_file_path()
    show_name_value = str(requested_show_name or DEFAULT_SHOW_NAME).strip() or DEFAULT_SHOW_NAME

    before_text = read_text_file(settings_path)
    updated_text = upsert_section_key(
        existing_text=before_text,
        section_name=SETTINGS_SECTION,
        key=SHOW_NAME_SETTINGS_KEY,
        value=show_name_value,
    )
    marker_value = show_name_value if auto_initialized else ""
    updated_text = upsert_section_key(
        existing_text=updated_text,
        section_name=SETTINGS_SECTION,
        key=AUTO_INITIALIZED_SHOW_NAME_KEY,
        value=marker_value,
    )

    if updated_text != before_text:
        write_text_file(settings_path, updated_text)
        log(f"Wrote {SHOW_NAME_SETTINGS_KEY}='{show_name_value}' to settings file: {settings_path}")
    else:
        log(f"Settings file already has {SHOW_NAME_SETTINGS_KEY}='{show_name_value}'")

    verified_text = read_text_file(settings_path)
    verified_value = get_section_value(verified_text, SETTINGS_SECTION, SHOW_NAME_SETTINGS_KEY)
    if verified_value != show_name_value:
        raise RuntimeError(
            f"Post-write verification failed. Expected {SHOW_NAME_SETTINGS_KEY}='{show_name_value}' "
            f"but found '{verified_value}'"
        )
    verified_marker = get_section_value(verified_text, SETTINGS_SECTION, AUTO_INITIALIZED_SHOW_NAME_KEY)
    if verified_marker != marker_value:
        raise RuntimeError("Post-write verification failed for the automatic initialization status.")

    return settings_path, show_name_value


def get_initialization_state():
    settings_path = get_settings_file_path()
    text = read_text_file(settings_path)
    return {
        "settings_path": settings_path,
        "text": text,
        "show_name": get_section_value(text, SETTINGS_SECTION, SHOW_NAME_SETTINGS_KEY),
        "auto_name": get_section_value(text, SETTINGS_SECTION, AUTO_INITIALIZED_SHOW_NAME_KEY),
        "show_folder": normalize_file_path(get_section_value(text, SETTINGS_SECTION, SHOW_FILE_SERVER_PATH_KEY)),
        "folder_source": get_section_value(text, SETTINGS_SECTION, SHOW_FOLDER_SOURCE_KEY),
        "auto_folder": normalize_file_path(get_section_value(text, SETTINGS_SECTION, AUTO_INITIALIZED_SHOW_FOLDER_KEY)),
        "auto_folder_name": get_section_value(text, SETTINGS_SECTION, AUTO_INITIALIZED_SHOW_FOLDER_NAME_KEY),
    }


def write_show_folder_setting(show_folder, source="auto", show_name="", complete=False):
    """Save a folder pointer and its source; never create external show data."""
    settings_path = get_settings_file_path()
    before_text = read_text_file(settings_path)
    folder = normalize_file_path(show_folder)
    values = {
        SHOW_FILE_SERVER_PATH_KEY: folder,
        SHOW_FOLDER_SOURCE_KEY: source,
        AUTO_INITIALIZED_SHOW_FOLDER_KEY: folder if source == "auto" and complete else "",
        AUTO_INITIALIZED_SHOW_FOLDER_NAME_KEY: str(show_name) if source == "auto" and complete else "",
    }
    updated_text = before_text
    for key, value in values.items():
        updated_text = upsert_section_key(updated_text, SETTINGS_SECTION, key, value)
    try:
        if updated_text != before_text:
            write_text_file(settings_path, updated_text)
        verified_text = read_text_file(settings_path)
        for key, value in values.items():
            if get_section_value(verified_text, SETTINGS_SECTION, key) != value:
                raise RuntimeError(f"Show-folder settings verification failed for {key}.")
    except Exception:
        restore_settings_after_failure(settings_path, before_text)
        raise
    return folder


def needs_automatic_show_folder(state, automatic_name=False):
    if state["folder_source"] == "manual" and state["show_folder"]:
        return False
    return (
        state["folder_source"] == "auto"
        or not state["show_folder"]
        or automatic_name
        or bool(state["show_name"] and state["auto_name"] == state["show_name"])
    )


def automatic_show_folder_is_complete(state, show_name):
    return bool(
        state["folder_source"] == "auto"
        and state["show_folder"]
        and state["auto_folder"]
        and os.path.normcase(state["show_folder"]) == os.path.normcase(state["auto_folder"])
        and state["auto_folder_name"] == show_name
    )


def resolve_automatic_show_folder(show_name):
    import dropbox_show_folder

    return normalize_file_path(dropbox_show_folder.resolve_show_folder(show_name))


def clear_initialization_state_for_test():
    """Clear initialization names, folder pointers and status; retain all content."""
    settings_path = get_settings_file_path()
    try:
        with open(settings_path, "r", encoding="utf-8", newline="") as handle:
            before_text = handle.read()
    except FileNotFoundError:
        return settings_path

    keys = (
        SHOW_NAME_SETTINGS_KEY, AUTO_INITIALIZED_SHOW_NAME_KEY, SHOW_FILE_SERVER_PATH_KEY,
        AUTO_INITIALIZED_SHOW_FOLDER_KEY, AUTO_INITIALIZED_SHOW_FOLDER_NAME_KEY, SHOW_FOLDER_SOURCE_KEY,
    )
    in_settings_section = False
    updated_lines = []
    for line in before_text.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_settings_section = stripped == f"[{SETTINGS_SECTION}]"
        elif in_settings_section and "=" in line:
            key, _value = line.split("=", 1)
            if key.strip() in keys:
                newline = line[len(line.rstrip("\r\n")):]
                line = f"{key}={newline}"
        updated_lines.append(line)
    updated_text = "".join(updated_lines)

    try:
        if updated_text != before_text:
            write_text_file(settings_path, updated_text)
        verified_text = read_text_file(settings_path)
        for key in keys:
            if get_section_value(verified_text, SETTINGS_SECTION, key):
                raise RuntimeError(f"Initialization reset verification failed for {key}.")
    except Exception:
        restore_settings_after_failure(settings_path, before_text)
        raise
    return settings_path


def get_saved_show_file_server_path():
    settings_path = get_settings_file_path()
    if not os.path.exists(settings_path):
        log_warning(f"Settings file does not exist yet. Skipping file-server init: {settings_path}")
        return ""

    text = read_text_file(settings_path)
    saved_path = get_section_value(text, SETTINGS_SECTION, SHOW_FILE_SERVER_PATH_KEY)
    saved_path = normalize_file_path(saved_path)

    if not saved_path:
        log_warning(
            f"No {SHOW_FILE_SERVER_PATH_KEY} found in [{SETTINGS_SECTION}]. "
            "Skipping file-server init."
        )
        return ""

    log(f"Loaded {SHOW_FILE_SERVER_PATH_KEY}: {saved_path}")
    return saved_path


# -----------------------------------------------------------------------------
# Unreal folder helpers
# -----------------------------------------------------------------------------

def ensure_unreal_directory(game_path):
    """
    Creates the Unreal directory if missing.
    Returns:
        "created" or "exists"
    Raises on unexpected errors.
    """
    if unreal.EditorAssetLibrary.does_directory_exist(game_path):
        return "exists"

    ok = unreal.EditorAssetLibrary.make_directory(game_path)
    if not ok:
        if unreal.EditorAssetLibrary.does_directory_exist(game_path):
            return "exists"
        raise RuntimeError(f"Failed to create directory: {game_path}")

    return "created"


# -----------------------------------------------------------------------------
# Blueprint placeholder helpers
# -----------------------------------------------------------------------------

def ensure_placeholder_blueprint(folder_game_path, root_game_path):
    """
    Ensures a placeholder Blueprint asset exists in the given folder.
    The Blueprint parent class is Object.

    If an asset already exists at the target path, it is left alone and is not
    deleted, recreated, or overwritten.

    Returns:
        ("created", asset_path) or ("exists", asset_path)
    """
    placeholder_asset_name = get_placeholder_asset_name(folder_game_path, root_game_path)
    asset_path = get_placeholder_asset_path(folder_game_path, root_game_path)

    if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
        return "exists", asset_path

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.Object)
    factory.set_editor_property("edit_after_new", False)

    asset_obj = asset_tools.create_asset(
        asset_name=placeholder_asset_name,
        package_path=folder_game_path,
        asset_class=unreal.Blueprint,
        factory=factory,
    )

    if not asset_obj:
        raise RuntimeError(f"Failed to create Blueprint placeholder: {asset_path}")

    saved = unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False)
    if not saved:
        raise RuntimeError(f"Created placeholder Blueprint but failed to save: {asset_path}")

    loaded_after_save = unreal.EditorAssetLibrary.load_asset(asset_path)
    if loaded_after_save is None:
        raise RuntimeError(f"Placeholder Blueprint was created but could not be loaded after save: {asset_path}")

    return "created", asset_path


# -----------------------------------------------------------------------------
# File-server helpers
# -----------------------------------------------------------------------------

def build_file_server_folder_paths(show_root_path):
    root = normalize_file_path(show_root_path)
    if not root:
        return []

    paths = [root]
    for folder_name in FILE_SERVER_TOP_LEVEL_FOLDERS:
        paths.append(os.path.join(root, folder_name))

    return [os.path.normpath(path) for path in paths]


def ensure_file_server_directory(folder_path):
    normalized = os.path.normpath(str(folder_path or "").strip())
    if not normalized:
        raise RuntimeError("File-server folder path was empty.")

    if os.path.isdir(normalized):
        return "exists"

    os.makedirs(normalized, exist_ok=True)

    if os.path.isdir(normalized):
        return "created"

    raise RuntimeError(f"Failed to create file-server folder: {normalized}")


def ensure_show_manifest(show_root_path, requested_show_name):
    show_root = os.path.normpath(str(show_root_path or "").strip())
    if not show_root:
        raise RuntimeError("Cannot create show manifest because show_root_path was empty.")

    manifest_path = os.path.join(show_root, SHOW_MANIFEST_FILE_NAME)
    manifest_path = os.path.normpath(manifest_path)

    if os.path.isfile(manifest_path):
        log(f"Show manifest already exists: {manifest_path}")
        return "exists", manifest_path

    manifest_data = {
        "ShowName": str(requested_show_name or DEFAULT_SHOW_NAME).strip() or DEFAULT_SHOW_NAME,
    }

    os.makedirs(show_root, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(manifest_data, handle, indent=2)
        handle.write("\n")

    if not os.path.isfile(manifest_path):
        raise RuntimeError(f"Failed to create show manifest: {manifest_path}")

    return "created", manifest_path


def create_file_server_structure(requested_show_name):
    """
    Creates missing file-server show root folders only if ShowFileServerPath exists
    in the settings file. Existing folders/files are left untouched.
    """
    show_root = get_saved_show_file_server_path()
    if not show_root:
        return {
            "file_server_enabled": False,
            "show_file_server_path": "",
            "created_file_server_folders": 0,
            "existing_file_server_folders": 0,
            "created_file_server_files": 0,
            "existing_file_server_files": 0,
        }

    folder_paths = build_file_server_folder_paths(show_root)

    created_folders = 0
    existing_folders = 0

    for folder_path in folder_paths:
        result = ensure_file_server_directory(folder_path)
        if result == "created":
            created_folders += 1
            log(f"Created file-server folder: {folder_path}")
        else:
            existing_folders += 1
            log(f"File-server folder already exists: {folder_path}")

    manifest_result, manifest_path = ensure_show_manifest(show_root, requested_show_name)
    if manifest_result == "created":
        created_files = 1
        existing_files = 0
        log(f"Created show manifest: {manifest_path}")
    else:
        created_files = 0
        existing_files = 1

    return {
        "file_server_enabled": True,
        "show_file_server_path": show_root,
        "created_file_server_folders": created_folders,
        "existing_file_server_folders": existing_folders,
        "created_file_server_files": created_files,
        "existing_file_server_files": existing_files,
        "show_manifest_path": manifest_path,
    }


# -----------------------------------------------------------------------------
# Scan / preview helpers
# -----------------------------------------------------------------------------

def file_server_pointer_summary():
    """Describe the configured pointer without creating folders or manifests."""
    show_folder = get_saved_show_file_server_path()
    return {
        "file_server_enabled": bool(show_folder),
        "show_file_server_path": show_folder,
        "file_server_structure_created": False,
        "created_file_server_folders": 0,
        "existing_file_server_folders": 0,
        "created_file_server_files": 0,
        "existing_file_server_files": 0,
    }


def scan_missing_items(show_name):
    """
    Useful if you later want a preview mode from Blueprint.
    Returns:
        dict
    """
    sanitized_show_name = sanitize_show_name(show_name)
    root_game_path, show_exists = find_existing_show_root_game_path(show_name, sanitized_show_name)
    show_folder_name = root_game_path.split("/")[-1]
    all_game_paths = build_all_game_paths(show_folder_name)

    missing_folder_count = 0
    missing_asset_count = 0

    if show_exists:
        log(f"Existing show detected during scan: {root_game_path}")
        return {
            "requested_show_name": show_name,
            "sanitized_show_name": sanitized_show_name,
            "root_game_path": root_game_path,
            "existing_show_detected": True,
            "total_target_folders": 0,
            "missing_folders": 0,
            "missing_assets": 0,
        }

    for folder_path in all_game_paths:
        if not unreal.EditorAssetLibrary.does_directory_exist(folder_path):
            missing_folder_count += 1

        asset_path = get_placeholder_asset_path(folder_path, root_game_path)
        if not unreal.EditorAssetLibrary.does_asset_exist(asset_path):
            missing_asset_count += 1

    return {
        "requested_show_name": show_name,
        "sanitized_show_name": sanitized_show_name,
        "root_game_path": root_game_path,
        "existing_show_detected": False,
        "total_target_folders": len(all_game_paths),
        "missing_folders": missing_folder_count,
        "missing_assets": missing_asset_count,
    }


# -----------------------------------------------------------------------------
# Main creation logic
# -----------------------------------------------------------------------------

def existing_show_summary(requested_show_name, sanitized_show_name, root_game_path, settings_path, settings_show_name):
    summary = {
        "requested_show_name": requested_show_name,
        "sanitized_show_name": sanitized_show_name,
        "root_game_path": root_game_path,
        "existing_show_detected": True,
        "skipped_structure_creation": True,
        "created_folders": 0,
        "existing_folders": 0,
        "created_assets": 0,
        "existing_assets": 0,
        "file_server_enabled": False,
        "show_file_server_path": "",
        "created_file_server_folders": 0,
        "existing_file_server_folders": 0,
        "created_file_server_files": 0,
        "existing_file_server_files": 0,
        "settings_path": settings_path,
        "settings_show_name": settings_show_name,
    }

    log("Existing show structure is complete. Retaining the existing structure.")
    log("No Unreal folders, Unreal assets, file-server folders, or file-server files were created.")
    log("Done.")
    log("Summary:")
    log(f"  Requested Show Name: {summary['requested_show_name']}")
    log(f"  Sanitized Show Name: {summary['sanitized_show_name']}")
    log(f"  Existing Root Path: {summary['root_game_path']}")
    log(f"  Settings File: {summary['settings_path']}")
    log(f"  Settings show_name: {summary['settings_show_name']}")
    log(f"  Skipped structure creation: {summary['skipped_structure_creation']}")
    return summary


def create_new_show_structure(requested_show_name, sanitized_show_name, root_game_path, settings_path, settings_show_name):
    show_folder_name = root_game_path.split("/")[-1]
    all_game_paths = build_all_game_paths(show_folder_name)
    root_placeholder_asset_path = get_placeholder_asset_path(root_game_path, root_game_path)

    created_folders = 0
    existing_folders = 0
    created_assets = 0
    existing_assets = 0

    for folder_path in all_game_paths:
        folder_result = ensure_unreal_directory(folder_path)
        if folder_result == "created":
            created_folders += 1
            log(f"Created folder: {folder_path}")
        else:
            existing_folders += 1
            log(f"Folder already exists: {folder_path}")

        asset_result, asset_path = ensure_placeholder_blueprint(
            folder_game_path=folder_path,
            root_game_path=root_game_path,
        )
        if asset_result == "created":
            created_assets += 1
            log(f"Created placeholder Blueprint: {asset_path}")
        else:
            existing_assets += 1
            log(f"Placeholder Blueprint already exists: {asset_path}")

    # External show data belongs to the pipeline's show-management system.
    # Initialization stores its pointer only, even when the target is missing.
    file_server_summary = file_server_pointer_summary()

    # Do not call EditorAssetLibrary.save_directory(root_game_path, recursive=True).
    # That can load/build/checkout a very large number of existing project assets.
    # Newly created placeholder assets are saved individually inside ensure_placeholder_blueprint().

    try:
        if created_assets > 0 and unreal.EditorAssetLibrary.does_asset_exist(root_placeholder_asset_path):
            unreal.EditorAssetLibrary.sync_browser_to_objects([root_placeholder_asset_path])
    except Exception as exc:
        log_warning(f"sync_browser_to_objects warning: {exc}")

    summary = {
        "requested_show_name": requested_show_name,
        "sanitized_show_name": sanitized_show_name,
        "root_game_path": root_game_path,
        "root_placeholder_asset_path": root_placeholder_asset_path,
        "existing_show_detected": False,
        "skipped_structure_creation": False,
        "total_target_folders": len(all_game_paths),
        "created_folders": created_folders,
        "existing_folders": existing_folders,
        "created_assets": created_assets,
        "existing_assets": existing_assets,
        "settings_path": settings_path,
        "settings_show_name": settings_show_name,
    }
    summary.update(file_server_summary)

    log("Done.")
    log("Summary:")
    log(f"  Requested Show Name: {summary['requested_show_name']}")
    log(f"  Sanitized Show Name: {summary['sanitized_show_name']}")
    log(f"  Root Path: {summary['root_game_path']}")
    log(f"  Root Placeholder: {summary['root_placeholder_asset_path']}")
    log(f"  Total Target Folders: {summary['total_target_folders']}")
    log(f"  Created Unreal folders: {summary['created_folders']}")
    log(f"  Existing Unreal folders: {summary['existing_folders']}")
    log(f"  Created placeholder Blueprints: {summary['created_assets']}")
    log(f"  Existing placeholder Blueprints: {summary['existing_assets']}")
    log(f"  Settings File: {summary['settings_path']}")
    log(f"  Settings show_name: {summary['settings_show_name']}")
    log(f"  File-server enabled: {summary['file_server_enabled']}")
    if summary["file_server_enabled"]:
        log(f"  Show File Server Path: {summary['show_file_server_path']}")
        log(f"  Created file-server folders: {summary['created_file_server_folders']}")
        log(f"  Existing file-server folders: {summary['existing_file_server_folders']}")
        log(f"  Created file-server files: {summary['created_file_server_files']}")
        log(f"  Existing file-server files: {summary['existing_file_server_files']}")
        log(f"  Show Manifest: {summary.get('show_manifest_path', '')}")

    return summary


def create_show_structure(requested_show_name):
    sanitized_show_name = sanitize_show_name(requested_show_name)
    root_game_path, existing_show_detected = find_existing_show_root_game_path(
        requested_show_name=requested_show_name,
        fallback_sanitized_show_name=sanitized_show_name,
    )

    log(f"Requested show name: {requested_show_name}")
    log(f"Sanitized show name: {sanitized_show_name}")
    log(f"Target game path: {root_game_path}")
    log(f"Existing show detected: {existing_show_detected}")

    settings_path = get_settings_file_path()
    settings_show_name = str(requested_show_name or "").strip()
    before_settings_text = read_text_file(settings_path)
    saved_show_name = get_section_value(before_settings_text, SETTINGS_SECTION, SHOW_NAME_SETTINGS_KEY)
    initialized_same_show = (
        existing_show_detected
        and bool(saved_show_name)
        and show_match_key(saved_show_name) == show_match_key(requested_show_name)
    )
    if initialized_same_show:
        for folder_path in build_all_game_paths(root_game_path.split("/")[-1]):
            asset_path = get_placeholder_asset_path(folder_path, root_game_path)
            if (
                not unreal.EditorAssetLibrary.does_directory_exist(folder_path)
                or not unreal.EditorAssetLibrary.does_asset_exist(asset_path)
            ):
                initialized_same_show = False
                break

    if initialized_same_show:
        summary = existing_show_summary(
            requested_show_name=requested_show_name,
            sanitized_show_name=sanitized_show_name,
            root_game_path=root_game_path,
            settings_path=settings_path,
            settings_show_name=settings_show_name,
        )
    else:
        summary = create_new_show_structure(
            requested_show_name=requested_show_name,
            sanitized_show_name=sanitized_show_name,
            root_game_path=root_game_path,
            settings_path=settings_path,
            settings_show_name=settings_show_name,
        )

    # A partially created root must never count as successful initialization.
    # Commit the name only after all required creation/save operations succeed.
    try:
        settings_path, settings_show_name = write_show_name_setting(requested_show_name)
    except Exception:
        restore_settings_after_failure(settings_path, before_settings_text)
        raise
    summary["settings_path"] = settings_path
    summary["settings_show_name"] = settings_show_name
    return summary


# -----------------------------------------------------------------------------
# Cleanup helper
# -----------------------------------------------------------------------------

def delete_all_placeholder_assets(show_name):
    """
    Deletes _showholder at the root and _folderholder in subfolders for a given show.
    """
    sanitized_show_name = sanitize_show_name(show_name)
    root_game_path, _existing_show_detected = find_existing_show_root_game_path(show_name, sanitized_show_name)
    show_folder_name = root_game_path.split("/")[-1]
    all_game_paths = build_all_game_paths(show_folder_name)

    deleted_count = 0

    for folder_path in all_game_paths:
        asset_path = get_placeholder_asset_path(folder_path, root_game_path)
        if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
            deleted = unreal.EditorAssetLibrary.delete_asset(asset_path)
            if deleted:
                deleted_count += 1
                log(f"Deleted placeholder Blueprint: {asset_path}")
            else:
                log_warning(f"Failed to delete placeholder Blueprint: {asset_path}")

    log(f"Deleted {deleted_count} placeholder Blueprints for show {root_game_path}")
    return deleted_count


# -----------------------------------------------------------------------------
# Entry point for Blueprint
# -----------------------------------------------------------------------------

def run(show_name=None):
    """
    Main entry point called from the Execute Python Script node.
    """
    state = None
    try:
        explicit_name = str(show_name or "").strip()
        requested_show_name = explicit_name or get_project_show_name()
        state = get_initialization_state()
        automatic_folder = needs_automatic_show_folder(state, automatic_name=not explicit_name)
        show_folder = state["show_folder"]
        if automatic_folder and not automatic_show_folder_is_complete(state, requested_show_name):
            # Resolve the new show's pointer before touching any Unreal content.
            show_folder = resolve_automatic_show_folder(requested_show_name)
            write_show_folder_setting(show_folder, show_name=requested_show_name)

        summary = create_show_structure(requested_show_name)
        if not explicit_name:
            write_show_name_setting(requested_show_name, auto_initialized=True)
        if automatic_folder:
            write_show_folder_setting(
                show_folder, show_name=requested_show_name, complete=True
            )
        summary.update(file_server_pointer_summary())
        return summary
    except Exception as exc:
        if state is not None:
            restore_settings_after_failure(state["settings_path"], state["text"])
        log_error(f"Failed to initialize show: {exc}")
        log_error(traceback.format_exc())
        raise


def auto_initialize_if_needed(current_show_name=""):
    """Initialize the name and folder pointer independently, with no external writes."""
    state = get_initialization_state()
    saved_show_name = state["show_name"]
    if saved_show_name:
        automatic_folder = needs_automatic_show_folder(state)
        initialized_now = False
        if automatic_folder and not automatic_show_folder_is_complete(state, saved_show_name):
            try:
                show_folder = resolve_automatic_show_folder(saved_show_name)
                write_show_folder_setting(show_folder, show_name=saved_show_name, complete=True)
                state = get_initialization_state()
                initialized_now = True
            except Exception:
                restore_settings_after_failure(state["settings_path"], state["text"])
                raise
        folder_ready = bool(state["show_folder"]) and (
            not automatic_folder or automatic_show_folder_is_complete(state, saved_show_name)
        )
        return {
            "show_name": saved_show_name,
            "show_folder": state["show_folder"],
            "auto_initialized": state["auto_name"] == saved_show_name and folder_ready,
            "folder_auto_initialized": automatic_show_folder_is_complete(state, saved_show_name),
            "initialized_now": initialized_now,
            "skipped": not initialized_now,
        }

    current_show_name = str(current_show_name or "").strip()
    if current_show_name:
        return {
            "show_name": current_show_name,
            "show_folder": state["show_folder"],
            "auto_initialized": False,
            "initialized_now": False,
            "skipped": True,
        }

    try:
        summary = run()
        show_name = summary["settings_show_name"]
        state_after = get_initialization_state()
    except Exception:
        # If the status could not be saved after creation, keep the prior blank
        # state so reopening or pressing Submit can retry safely.
        restore_settings_after_failure(state["settings_path"], state["text"])
        raise

    return {
        "show_name": show_name,
        "show_folder": state_after["show_folder"],
        "auto_initialized": state_after["auto_name"] == show_name and bool(state_after["show_folder"]),
        "folder_auto_initialized": automatic_show_folder_is_complete(state_after, show_name),
        "initialized_now": True,
        "skipped": False,
        "summary": summary,
    }
