"""Calculate show folder pointers in the current Windows user's work Dropbox."""

import json
import os
from pathlib import Path
import re
import stat


def find_defect_folder():
    """Return the accessible direct ``defect`` child of a configured team root."""
    errors = []
    for variable in ("LOCALAPPDATA", "APPDATA"):
        base = os.environ.get(variable)
        if not base:
            continue
        config = Path(base) / "Dropbox" / "info.json"
        try:
            accounts = json.loads(config.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError, UnicodeError) as exc:
            errors.append(f"{config}: {exc}")
            continue

        business = accounts.get("business") if isinstance(accounts, dict) else None
        if not isinstance(business, dict):
            errors.append(f"{config}: no Dropbox work account configured")
            continue

        # In modern layouts 'path' is the member folder, not the team root.
        # Use it only for older configurations without a populated root_path.
        if "root_path" not in business or business["root_path"] == "":
            root = business.get("path")
        else:
            root = business["root_path"]
        if not isinstance(root, str) or not root.strip() or not Path(root).is_absolute():
            errors.append(f"{config}: no valid absolute work-account root")
            continue

        folder = Path(root) / "defect"
        try:
            if folder.is_dir():
                return folder.resolve(strict=True)
        except (OSError, ValueError) as exc:
            errors.append(f"{folder}: {exc}")
            continue
        errors.append(f"{folder}: folder not found or inaccessible")

    message = "No shared 'defect' folder found in the current user's Dropbox work account."
    if errors:
        message += "\n" + "\n".join(errors)
    raise RuntimeError(message)


def sanitize_show_folder_name(show_name):
    """Match the external show_manager filesystem policy, preserving underscores."""
    if not isinstance(show_name, str):
        raise ValueError("Show name must be a nonempty string.")
    name = re.sub(r"[\s\-]+", "_", show_name.strip().lower())
    name = re.sub(r"[^a-z0-9_]", "", name)
    name = re.sub(r"_+", "_", name).strip("_")
    if not name:
        raise ValueError("Show name is empty after filesystem sanitizing.")
    return name


def _validate_show_manifest(folder, expected_name):
    manifest = folder / "_show_manifest.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return
    except (OSError, ValueError, UnicodeError) as exc:
        raise RuntimeError(f"Cannot read show manifest {manifest}: {exc}") from exc

    try:
        manifest_name = sanitize_show_folder_name(data.get("ShowName") if isinstance(data, dict) else None)
    except ValueError as exc:
        raise RuntimeError(f"Show manifest has no valid ShowName: {manifest}") from exc
    if manifest_name != expected_name:
        raise RuntimeError(
            f"Show manifest identity mismatch at {manifest}: "
            f"expected '{expected_name}', found '{manifest_name}'."
        )


def resolve_show_folder(show_name):
    """Return the direct show folder pointer using the production filesystem name.

    This matches show_manager_core.sanitize_show_name: separators become
    underscores, unlike Unreal's content-folder naming. The show folder may be
    absent; this resolver never creates directories or manifests.
    """
    name = sanitize_show_folder_name(show_name)
    supplied_case = re.sub(r"[\s\-]+", "_", show_name.strip())
    supplied_case = re.sub(r"[^a-zA-Z0-9_]", "", supplied_case)
    supplied_case = re.sub(r"_+", "_", supplied_case).strip("_")
    candidates = (name, supplied_case) if supplied_case.lower() == name else (name,)

    defect_folder = find_defect_folder()
    # The lowercase name is the production convention. The second direct
    # candidate also supports existing folders retaining the supplied case.
    for candidate_name in dict.fromkeys(candidates):
        candidate = defect_folder / candidate_name
        try:
            candidate_stat = candidate.stat()
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"Cannot inspect show folder {candidate}: {exc}") from exc
        if not stat.S_ISDIR(candidate_stat.st_mode):
            raise RuntimeError(f"Show folder path exists but is not a directory: {candidate}")
        folder = candidate.resolve(strict=True)
        _validate_show_manifest(folder, name)
        return folder

    return defect_folder / name
