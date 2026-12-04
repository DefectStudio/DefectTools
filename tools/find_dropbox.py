"""Print the shared 'defect' folder in the current user's Dropbox work account.

Run: python find_dropbox.py
Uses only the Python standard library; Dropbox need not be running.
The 'defect' folder must be synced and accessible on this computer.
Configuration reference:
https://help.dropbox.com/installs/locate-dropbox-folder
"""

import json
import os
import sys
from pathlib import Path


def find_defect_folder():
    """Find the direct 'defect' child of the configured work-account root."""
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

        # Modern layouts separate the team root from the member's folder.
        # Older configurations may only provide 'path'.
        root = business.get("root_path")
        if root is None or root == "":
            root = business.get("path")
        if not isinstance(root, str) or not root.strip() or not Path(root).is_absolute():
            errors.append(f"{config}: no valid absolute work-account root")
            continue

        folder = Path(root) / "defect"
        try:
            if folder.is_dir():
                return folder
        except OSError as exc:
            errors.append(f"{folder}: {exc}")
            continue
        errors.append(f"{folder}: folder not found or inaccessible")

    message = "No shared 'defect' folder found in the current user's Dropbox work account."
    if errors:
        message += "\n" + "\n".join(errors)
    raise RuntimeError(message)


if __name__ == "__main__":
    try:
        folder = find_defect_folder()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    print(folder)
