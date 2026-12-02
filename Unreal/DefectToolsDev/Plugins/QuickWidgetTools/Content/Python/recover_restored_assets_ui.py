"""Misc Tools widget actions for repairing a restored .uasset in place.

Designer controls: RestoredAssetPath (EditableTextBox), RestoredAssetStatus
(TextBlock). The existing RecoverRestoredButton calls recover(); Browse calls
browse(). The selected file keeps its filename. File selection uses the Windows
Unicode dialog, with no extra package.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from typing import Any, Callable

import unreal


WIDGET_ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_10_Misc_Tools"
PATH_WIDGET_NAME = "RestoredAssetPath"
STATUS_WIDGET_NAME = "RestoredAssetStatus"
LOG_PREFIX = "[RestoredAssetRecovery]"

# Preserve this guard when a Blueprint node reloads this UI module. Asset saving
# can pump Slate events, so another click must not start a second recovery.
_BUSY = globals().get("_BUSY", False)
_BROWSE_BINDINGS = globals().get("_BROWSE_BINDINGS", {})


def initialize(widget: Any) -> None:
    """Bind Browse when the saved Misc Tools widget is constructed."""
    button = _control(widget, "BrowseRestoredButton")
    key = widget.get_path_name()
    for old_key in list(_BROWSE_BINDINGS):
        if old_key != key and unreal.find_object(None, old_key) is None:
            del _BROWSE_BINDINGS[old_key]
    previous = _BROWSE_BINDINGS.get(key)
    if previous is not None:
        button.on_clicked.remove_callable(previous)

    # Store only the object path: retaining a widget in this module's global
    # callbacks would keep closed editor tabs (and their world) alive. Resolve
    # the clicked instance, rather than whichever Misc Tools tab is active.
    def callback() -> str | None:
        instance = unreal.find_object(None, key)
        if instance is None:
            _BROWSE_BINDINGS.pop(key, None)
            return None
        return browse(instance)

    button.on_clicked.add_callable(callback)
    _BROWSE_BINDINGS[key] = callback


class _OPENFILENAMEW(ctypes.Structure):
    """commdlg.h layout, including pointer-sized HWND/LPARAM fields on Win64."""

    _fields_ = [
        ("lStructSize", wintypes.DWORD),
        ("hwndOwner", wintypes.HWND),
        ("hInstance", wintypes.HINSTANCE),
        ("lpstrFilter", wintypes.LPCWSTR),
        ("lpstrCustomFilter", wintypes.LPWSTR),
        ("nMaxCustFilter", wintypes.DWORD),
        ("nFilterIndex", wintypes.DWORD),
        ("lpstrFile", wintypes.LPWSTR),
        ("nMaxFile", wintypes.DWORD),
        ("lpstrFileTitle", wintypes.LPWSTR),
        ("nMaxFileTitle", wintypes.DWORD),
        ("lpstrInitialDir", wintypes.LPCWSTR),
        ("lpstrTitle", wintypes.LPCWSTR),
        ("Flags", wintypes.DWORD),
        ("nFileOffset", wintypes.WORD),
        ("nFileExtension", wintypes.WORD),
        ("lpstrDefExt", wintypes.LPCWSTR),
        ("lCustData", wintypes.LPARAM),
        ("lpfnHook", ctypes.c_void_p),
        ("lpTemplateName", wintypes.LPCWSTR),
        ("pvReserved", ctypes.c_void_p),
        ("dwReserved", wintypes.DWORD),
        ("FlagsEx", wintypes.DWORD),
    ]


def _choose_asset_file(initial_directory: str) -> str | None:
    """Return one existing .uasset filename, or None when Browse is cancelled."""
    if os.name != "nt":
        raise RuntimeError("Browse is available on Windows. Paste the .uasset path into the field instead.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    comdlg32 = ctypes.WinDLL("comdlg32", use_last_error=True)
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    comdlg32.GetOpenFileNameW.argtypes = [ctypes.POINTER(_OPENFILENAMEW)]
    comdlg32.GetOpenFileNameW.restype = wintypes.BOOL
    comdlg32.CommDlgExtendedError.argtypes = []
    comdlg32.CommDlgExtendedError.restype = wintypes.DWORD

    filename_buffer = ctypes.create_unicode_buffer(32768)
    dialog = _OPENFILENAMEW()
    dialog.lStructSize = ctypes.sizeof(_OPENFILENAMEW)
    dialog.hwndOwner = user32.GetForegroundWindow()
    dialog.lpstrFilter = "Unreal assets (*.uasset)\0*.uasset\0\0"
    dialog.nFilterIndex = 1
    dialog.lpstrFile = ctypes.cast(filename_buffer, wintypes.LPWSTR)
    dialog.nMaxFile = len(filename_buffer)
    dialog.lpstrInitialDir = initial_directory
    dialog.lpstrTitle = "Choose the restored Unreal asset"
    dialog.lpstrDefExt = "uasset"
    # EXPLORER | FILEMUSTEXIST | PATHMUSTEXIST | NOCHANGEDIR | DONTADDTORECENT.
    dialog.Flags = 0x00080000 | 0x00001000 | 0x00000800 | 0x00000008 | 0x02000000

    if comdlg32.GetOpenFileNameW(ctypes.byref(dialog)):
        return filename_buffer.value
    error = comdlg32.CommDlgExtendedError()
    if error:
        raise RuntimeError(f"The file browser could not open (Windows dialog error 0x{error:04X}).")
    return None


def _find_widget(widget: Any = None) -> Any:
    if widget is not None:
        return widget
    blueprint = unreal.load_asset(WIDGET_ASSET_PATH)
    if blueprint is None:
        raise RuntimeError("The Misc Tools widget asset was not found.")
    subsystem = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem)
    instance = subsystem.find_utility_widget_from_blueprint(blueprint)
    if instance is None:
        raise RuntimeError("Open Quick Widget Tools > Misc Tools, then try again.")
    return instance


def _control(widget: Any, name: str) -> Any:
    control = widget.get_editor_property(name)
    if control is None:
        raise RuntimeError(f"The Misc Tools widget is missing its {name} control.")
    return control


def _status(widget: Any, message: str) -> str:
    if widget is not None:
        try:
            _control(widget, STATUS_WIDGET_NAME).set_text(message)
        except Exception as error:
            unreal.log_warning(f"{LOG_PREFIX} Could not update the status field: {error}")
    unreal.log(f"{LOG_PREFIX} {message}")
    return message


def _clean_path(value: Any) -> str:
    value = str(value or "").strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("\"", "'"):
        value = value[1:-1].strip()
    return value


def _initial_directory(current_path: str) -> str:
    if current_path:
        candidate = Path(current_path).expanduser()
        if candidate.is_dir():
            return str(candidate.resolve())
        if candidate.parent.is_dir():
            return str(candidate.parent.resolve())
    return str(Path(unreal.Paths.project_content_dir()).resolve())


def browse(widget: Any = None, picker: Callable[[str], str | None] | None = None) -> str:
    """Choose a source file and update the widget; cancellation preserves its path."""
    global _BUSY
    instance = widget
    try:
        instance = _find_widget(widget)
        if _BUSY:
            return _status(instance, "Recovery is already running. Please wait.")
        path_field = _control(instance, PATH_WIDGET_NAME)
        previous_path = _clean_path(path_field.get_text())
        initial_directory = _initial_directory(previous_path)
        _BUSY = True
        try:
            selected = (picker or _choose_asset_file)(initial_directory)
        finally:
            _BUSY = False
        if not selected:
            return _status(instance, "Browse cancelled. The selected path has been kept.")
        selected_path = _clean_path(selected)
        path_field.set_text(selected_path)
        return _status(instance, f"Selected {Path(selected_path).name}. Click Recover Restored Asset.")
    except Exception as error:
        return _status(instance, f"Browse failed: {error}")


def recover(widget: Any = None) -> str:
    """Repair the selected file in place and show the core result."""
    global _BUSY
    instance = widget
    try:
        instance = _find_widget(widget)
        if _BUSY:
            return _status(instance, "Recovery is already running. Please wait.")
        path = _clean_path(_control(instance, PATH_WIDGET_NAME).get_text())
        if not path:
            return _status(instance, "Choose a restored .uasset with Browse, or paste its full path first.")
        _BUSY = True
        try:
            _status(instance, "Repairing the selected asset in place...")
            # The saved Blueprint reloads the core before this action. Keep
            # this function injectable for direct callers and tests.
            import recover_restored_assets

            message = recover_restored_assets.run(path)
            return _status(instance, str(message))
        finally:
            _BUSY = False
    except Exception as error:
        return _status(instance, f"Recovery failed: {error}")
