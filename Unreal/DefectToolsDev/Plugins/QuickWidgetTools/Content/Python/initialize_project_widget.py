"""Initialize Project widget callbacks; keep manual editing available."""

import unreal

import initialize_show


def _notify_result(success, message, details=""):
    """Show the native editor completion notification without affecting setup."""
    try:
        return bool(unreal.QuickWidgetToolsNotificationLibrary.show_initialization_result(
            success, message, details
        ))
    except Exception as exc:
        unreal.log_warning(f"[InitializeProjectWidget] Could not show notification: {exc}")
        return False


def _set_status(status_text, message="", success=False):
    status_text.set_text(message)
    status_text.set_color_and_opacity(
        unreal.SlateColor(
            specified_color=unreal.LinearColor(0.15, 0.8, 0.3, 1.0)
            if success else unreal.LinearColor(1.0, 0.3, 0.2, 1.0)
        )
    )
    status_text.set_visibility(
        unreal.SlateVisibility.SELF_HIT_TEST_INVISIBLE
        if message else unreal.SlateVisibility.COLLAPSED
    )


def initialize(name_field, status_text, test_button=None, show_folder_field=None):
    """On Construct, complete automatic name and folder setup only as needed."""
    try:
        if test_button is not None:
            def on_test_clicked():
                test_auto_initialize(name_field, status_text, show_folder_field)

            # This button is dedicated to this callback; Construct may repeat.
            test_button.on_clicked.clear()
            test_button.on_clicked.add_callable(on_test_clicked)
        result = initialize_show.auto_initialize_if_needed(str(name_field.get_text()))
        name_field.set_text(result["show_name"])
        if show_folder_field is not None:
            show_folder_field.set_text(result["show_folder"])
        _set_status(
            status_text,
            "\u2713 Project auto-initialized" if result["auto_initialized"] else "",
            success=result["auto_initialized"],
        )
        if result.get("initialized_now", False):
            _notify_result(True, "Project auto-initialized", f"Show: {result['show_name']}")
        return result
    except Exception as exc:
        if not str(name_field.get_text()).strip():
            try:
                state = initialize_show.get_initialization_state()
                name_field.set_text(state["show_name"] or initialize_show.get_project_show_name())
            except Exception:
                pass
        _set_status(status_text, "Auto-initialization failed; use Submit/Save to set the name/folder.")
        unreal.log_error(f"[InitializeProjectWidget] Automatic initialization failed: {exc}")
        _notify_result(False, "Project auto-initialization failed", str(exc))
        return None


def submit(name_field, status_text, show_folder_field=None):
    """Keep Submit as an explicit manual override or retry."""
    name = str(name_field.get_text()).strip()
    if not name:
        return initialize(name_field, status_text, show_folder_field=show_folder_field)
    try:
        result = initialize_show.run(name)
        name_field.set_text(name)
        if show_folder_field is not None:
            folder = result.get("show_file_server_path") or initialize_show.get_saved_show_file_server_path()
            show_folder_field.set_text(folder)
        _set_status(status_text, "\u2713 Project initialized", success=True)
        _notify_result(True, "Project initialized", f"Show: {name}")
        return result
    except Exception as exc:
        _set_status(status_text, "Initialization failed; correct the name and use Submit.")
        unreal.log_error(f"[InitializeProjectWidget] Manual initialization failed: {exc}")
        _notify_result(False, "Project initialization failed", str(exc))
        return None


def test_auto_initialize(name_field, status_text, show_folder_field=None):
    """Reset only initialization settings, then exercise the normal blank-name path."""
    try:
        initialize_show.clear_initialization_state_for_test()
    except Exception as exc:
        _set_status(status_text, "Could not reset initialization; see Output Log.")
        unreal.log_error(f"[InitializeProjectWidget] Initialization test reset failed: {exc}")
        _notify_result(False, "Initialization test could not start", str(exc))
        return None
    name_field.set_text("")
    if show_folder_field is not None:
        show_folder_field.set_text("")
    _set_status(status_text)
    return initialize(name_field, status_text, show_folder_field=show_folder_field)


def save_folder(show_folder_field, status_text):
    """Save an explicit manual folder override using the existing Save control."""
    import show_file_server_path

    try:
        if show_file_server_path.run(str(show_folder_field.get_text())) != "true":
            raise RuntimeError("The show folder could not be saved.")
        show_folder_field.set_text(initialize_show.get_saved_show_file_server_path())
        _set_status(status_text, "\u2713 Show folder saved", success=True)
        return True
    except Exception as exc:
        _set_status(status_text, "Could not save show folder; correct the path and use Save.")
        unreal.log_error(f"[InitializeProjectWidget] Manual show-folder save failed: {exc}")
        return False
