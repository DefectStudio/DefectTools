import os
import re
import shutil

import unreal


LOG_PREFIX = "[BuildActiveBeautyMp4Dump]"

# This matches your current render output convention.
RENDER_CONTEXT_SEGMENTS = ["lite", "unreal", "_output"]

# Expected settings file location / key.
SETTINGS_FILE_NAME = "QuickWidgetToolsSettings.ini"
SETTINGS_SECTION = "/Script/QuickWidgetTools.RenderToolSettings"
SETTINGS_KEY = "OutputPath"


def _log(message):
    unreal.log(f"{LOG_PREFIX} {message}")


def _log_warning(message):
    unreal.log_warning(f"{LOG_PREFIX} Warning: {message}")


def _log_error(message):
    unreal.log_error(f"{LOG_PREFIX} Error: {message}")


def _sanitize_show_name(show_name):
    return "".join(ch for ch in str(show_name or "") if ch.isalnum())


def _sanitize_sequence_name(sequence_name):
    cleaned = "".join(
        ch for ch in str(sequence_name or "") if ch.isalnum() or ch == "_"
    )
    return cleaned.upper()


def _extract_asset_name(asset_path):
    leaf = str(asset_path).rsplit("/", 1)[-1]
    return leaf.split(".", 1)[0]


def _parse_shot_name(asset_name):
    match = re.fullmatch(r"([A-Za-z0-9]+)_(\d{3})_(\d{4,})", asset_name)
    if not match:
        return None
    return {
        "sequence_prefix": match.group(1).upper(),
        "shot_number": int(match.group(3)),
    }


def _find_config_dir(project_dir):
    candidates = [
        os.path.join(project_dir, "Saved", "Config", "WindowsEditor"),
        os.path.join(project_dir, "Saved", "Config", "Windows"),
        os.path.join(project_dir, "Saved", "Config"),
    ]

    for folder in candidates:
        if os.path.isdir(folder):
            return folder

    return os.path.join(project_dir, "Saved", "Config", "WindowsEditor")


def _get_settings_file_path():
    project_dir = unreal.Paths.project_dir()
    config_dir = _find_config_dir(project_dir)
    return os.path.normpath(os.path.join(config_dir, SETTINGS_FILE_NAME))


def _read_text_file(path):
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _find_section_bounds(lines, section_name):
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


def _get_section_value(text, section_name, key):
    lines = text.splitlines()
    section_start, section_end = _find_section_bounds(lines, section_name)
    if section_start == -1:
        return ""

    prefix = f"{key}="
    for i in range(section_start + 1, section_end):
        stripped = lines[i].strip()
        if stripped.startswith(prefix):
            return stripped[len(prefix):].strip()

    return ""


def _get_saved_output_root():
    settings_path = _get_settings_file_path()
    _log(f"Settings path: {settings_path}")

    if not os.path.exists(settings_path):
        _log_error("Settings file does not exist.")
        return ""

    text = _read_text_file(settings_path)
    output_path = _get_section_value(text, SETTINGS_SECTION, SETTINGS_KEY).strip()

    if not output_path:
        _log_error("OutputPath was not found in QuickWidgetToolsSettings.ini.")
        return ""

    normalized = os.path.normpath(output_path)
    _log(f"Saved output root: {normalized}")
    return normalized


def _find_current_show_name():
    asset_registry = unreal.AssetRegistryHelpers.get_asset_registry()
    sub_paths = asset_registry.get_sub_paths("/Game", recurse=False)
    candidate_folders = sorted(
        path for path in sub_paths if path.split("/")[-1].startswith("_")
    )

    for folder_path in candidate_folders:
        folder_name = folder_path.split("/")[-1]
        showholder_asset_path = f"{folder_path}/_showholder"
        if unreal.EditorAssetLibrary.does_asset_exist(showholder_asset_path):
            show_name = folder_name[1:] if folder_name.startswith("_") else folder_name
            _log(f"Current show resolved: {show_name}")
            return show_name

    _log_error("Could not find current show folder with _showholder.")
    return ""


def _normalize_sequence_output_root(output_root, sequence_name):
    """
    We want:
        <saved_output_root>/<SEQ>

    But if the saved root already ends with the sequence folder, do not double it.
    """
    normalized_root = os.path.normpath(output_root)
    normalized_sequence = _sanitize_sequence_name(sequence_name)

    if os.path.basename(normalized_root).upper() == normalized_sequence:
        return normalized_root

    return os.path.join(normalized_root, normalized_sequence)


def _build_shot_output_folder_path(sequence_output_root, shot_name):
    return os.path.join(
        sequence_output_root,
        shot_name,
        *RENDER_CONTEXT_SEGMENTS,
    )


def _ensure_directory(path):
    os.makedirs(path, exist_ok=True)
    return os.path.normpath(path)


def _safe_copy_file(source_path, dest_path):
    try:
        parent_dir = os.path.dirname(dest_path)
        os.makedirs(parent_dir, exist_ok=True)
        shutil.copy2(source_path, dest_path)
        return True
    except Exception as exc:
        _log_error(f"Failed to copy '{source_path}' -> '{dest_path}': {exc}")
        return False


def run(sequence_name):
    """Open the completed Gather Seq MP4 folder and return its path, or return an empty string."""
    # Defer the import because both gather modes use the path and copy helpers above.
    import gather_show_active_beauty_mp4s as gather

    folder = gather.run_sequence(sequence_name)
    if folder:
        gather._open_folder_in_file_browser(folder)
    return folder
