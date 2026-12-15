"""Anim Tools controls for retiming the sequence currently focused in Sequencer."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

import unreal


WIDGET_ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_07_Anim_Tools"
PIVOT_WIDGET_NAME = "FramePivotPoint"
FPS_WIDGET_NAME = "TargetFPS"
BUTTON_WIDGET_NAME = "ConvertFPSButton"
STATUS_WIDGET_NAME = "SequenceFPSStatus"
LOG_PREFIX = "[SequenceFPSRetimer]"

# Saving/rebuilding asset data can pump Slate. Keep a second click from entering
# another conversion, including when the module is refreshed in the same editor.
_BUSY = globals().get("_BUSY", False)
_CONVERT_BINDINGS = globals().get("_CONVERT_BINDINGS", {})


def _find_widget(widget: Any = None) -> Any:
    if widget is not None:
        return widget
    blueprint = unreal.load_asset(WIDGET_ASSET_PATH)
    if blueprint is None:
        raise RuntimeError("The Anim Tools widget asset was not found.")
    subsystem = unreal.get_editor_subsystem(unreal.EditorUtilitySubsystem)
    instance = subsystem.find_utility_widget_from_blueprint(blueprint)
    if instance is None:
        raise RuntimeError("Open Quick Widget Tools > Anim Tools, then try again.")
    return instance


def _control(widget: Any, name: str) -> Any:
    control = widget.get_editor_property(name)
    if control is None:
        raise RuntimeError(f"The Anim Tools widget is missing its {name} control.")
    return control


def _status(widget: Any, message: str) -> str:
    if widget is not None:
        try:
            status = widget.get_editor_property(STATUS_WIDGET_NAME)
        except Exception:
            status = None  # Compact widgets omit the optional result field.
        if status is not None:
            status.set_text(message)
    unreal.log(f"{LOG_PREFIX} {message}")
    return message


def _numeric_text(value: Any, label: str, positive: bool = False) -> str:
    text = str(value or "").strip()
    try:
        number = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"Enter a valid {label}, such as {'24 or 24000/1001' if positive else '0'}.")
    if positive and number <= 0:
        raise ValueError("Target FPS must be greater than zero.")
    return text


def initialize(widget: Any) -> None:
    """Bind Convert FPS to its own widget instance without retaining that widget."""
    button = _control(widget, BUTTON_WIDGET_NAME)
    key = widget.get_path_name()
    for old_key in list(_CONVERT_BINDINGS):
        if old_key != key and unreal.find_object(None, old_key) is None:
            del _CONVERT_BINDINGS[old_key]
    previous = _CONVERT_BINDINGS.get(key)
    if previous is not None:
        button.on_clicked.remove_callable(previous)

    def callback() -> str | None:
        instance = unreal.find_object(None, key)
        if instance is None:
            _CONVERT_BINDINGS.pop(key, None)
            return None
        return convert_fps(instance)

    button.on_clicked.add_callable(callback)
    _CONVERT_BINDINGS[key] = callback


def convert_fps(widget: Any = None) -> str:
    """Read the controls and convert the sequence focused in Sequencer."""
    global _BUSY
    instance = widget
    try:
        instance = _find_widget(widget)
        if _BUSY:
            return _status(instance, "FPS conversion is already running. Please wait.")
        fps = _numeric_text(_control(instance, FPS_WIDGET_NAME).get_text(), "Target FPS", positive=True)
        pivot = _numeric_text(_control(instance, PIVOT_WIDGET_NAME).get_text(), "Frame Pivot Point")
        _BUSY = True
        try:
            _status(instance, "Converting the sequence focused in Sequencer...")
            import sequence_fps_retimer

            return _status(instance, str(sequence_fps_retimer.run(fps, pivot)))
        finally:
            _BUSY = False
    except Exception as error:
        return _status(instance, f"FPS conversion failed: {error}")
