"""Publish widget callbacks. See WBP_99_Publish > Event Graph > On Clicked.

Event Construct restores the local panel. Each button calls its own function.
Only the verification worker does network I/O. It cannot touch Unreal or save
credentials. Closing the tab or cancelling discards its result.
"""
from pathlib import Path
import queue
import threading
import time

import unreal as u

import initialize_show
import qwt_ftrack_client as client
import qwt_ftrack_store as store


ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_99_Publish"
ACCOUNT_URL = client.SITE + "/#view=account_settings_override&itemId=me"
SECURITY_URL = client.SITE + "/#view=security_settings&itemId=me"
_pending = None
_context = None
_open_handle = None


def _widget():
    bp = u.load_asset(ASSET_PATH)
    return u.get_editor_subsystem(u.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp)


def _project():
    state = initialize_show.get_initialization_state()
    show = (state.get("show_name") or "").strip() or initialize_show.get_project_show_name()
    directory = Path(u.Paths.convert_relative_path_to_full(state["settings_path"])).resolve().parent
    return directory, show


def _show(widget, name, visible):
    control = widget.get_editor_property(name)
    control.set_visibility(u.SlateVisibility.VISIBLE if visible else u.SlateVisibility.COLLAPSED)


def _status(widget, message, kind="normal"):
    color = {"success": (.32, .89, .45), "error": (1., .53, .30)}.get(kind, (.78, .81, .86))
    label = widget.get_editor_property("ConnectionStatus")
    label.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*color, 1.)))
    label.set_text(message)
    _show(widget, "ConnectionStatus", bool(message))


def _form(widget, *, edit, busy=False):
    _show(widget, "LoginForm", edit)
    _show(widget, "LoginActions", edit or busy)
    _show(widget, "SavedActions", not edit and not busy)
    _show(widget, "TestAndSave", edit)
    widget.get_editor_property("TestAndSave").set_is_enabled(not busy)
    widget.get_editor_property("LoginForm").set_is_enabled(not busy)
    widget.get_editor_property("InitializeButton").set_is_enabled(not busy)


def _clear(widget):
    widget.get_editor_property("ApiKeyField").set_text("")
    widget.get_editor_property("UsernameField").set_text("")


def _failure(widget, message):
    _form(widget, edit=True)
    widget.get_editor_property("ApiKeyField").set_text("")
    _status(widget, message, "error")


def _stop():
    global _pending
    request, _pending = _pending, None
    if request is not None:
        u.unregister_slate_post_tick_callback(request.handle)


def _verify_in_background(output, username, key, show):
    # No logging, UI operations, project access or writes on this thread.
    try:
        result = client.verify(username, key, show)
    except client.VerificationError as exc:
        output.put((None, None, str(exc)))
    except Exception:
        output.put((None, None, "Ftrack verification failed. Please retry."))
    else:
        output.put((result, key, None))


class _Request:
    def __init__(self, widget, context, saved_id):
        self.widget = widget
        self.context = context
        self.saved_id = saved_id
        self.output = queue.SimpleQueue()
        self.deadline = time.monotonic() + 30
        self.handle = None

    def tick(self, delta):
        if _pending is not self:
            return
        try:
            result, key, error = self.output.get_nowait()
        except queue.Empty:
            if time.monotonic() < self.deadline:
                return
            result, key, error = None, None, "Ftrack did not respond. Check your connection and retry."
        _stop()
        widget = _widget()
        if not widget or widget != self.widget:
            return
        try:
            if _project() != self.context:
                _clear(widget)
                _failure(widget, "Project settings changed. Click Initialize again.")
                return
            directory, show = self.context
            if error:
                if self.saved_id:
                    _form(widget, edit=False)
                    _status(widget, error + " Your previous save is unchanged.", "error")
                else:
                    _failure(widget, error)
                return
            if self.saved_id:
                if result["project_id"] != self.saved_id:
                    _form(widget, edit=False)
                    _status(widget, "The project ID changed. Verify your project and reconnect.", "error")
                    return
            else:
                store.save(directory, result["username"], key, show, result["project_id"])
            _clear(widget)
            _form(widget, edit=False)
            _status(widget, f'Connected as {result["username"]}  ·  {show}', "success")
        except store.StorageError as exc:
            _failure(widget, str(exc))
        except Exception:
            _failure(widget, "Could not finish Ftrack setup. Check Initialize Project and try again.")


def _begin(widget, username, key, saved_id=None):
    global _pending
    _stop()
    req = _Request(widget, _context, saved_id)
    _form(widget, edit=saved_id is None, busy=True)
    _status(widget, "Checking the Ftrack account and project access…")
    try:
        req.handle = u.register_slate_post_tick_callback(req.tick)
        _pending = req
        threading.Thread(target=_verify_in_background, name="QWT Ftrack verification",
                         args=(req.output, username, key, _context[1]), daemon=True).start()
    except Exception:
        _stop()
        _failure(widget, "Could not start the connection check. Please retry.")


def _restore(widget, *, verify=False):
    """Display the saved account or the setup form. Only Initialize checks Ftrack."""
    global _context
    _stop()
    _clear(widget)
    _show(widget, "FtrackContainer", True)
    widget.get_editor_property("StudioValue").set_text(client.SITE.removeprefix("https://"))
    _context = None
    try:
        _context = _project()
        directory, show = _context
        widget.get_editor_property("ShowValue").set_text(show)
        saved = store.load(directory, show)
        if saved and verify:
            _begin(widget, saved["username"], saved["api_key"], saved["project_id"])
        elif saved:
            _form(widget, edit=False)
            _status(widget, f'Saved account  ·  {saved["username"]}\nSelect Initialize to verify access.')
        else:
            _form(widget, edit=True)
            _status(widget, "")
    except store.StorageError as exc:
        _form(widget, edit=False)
        _status(widget, str(exc) + " Choose Change account or Forget connection.", "error")
    except Exception:
        widget.get_editor_property("ShowValue").set_text("Unavailable")
        _failure(widget, "Open Initialize Project to check your show settings, then retry.")


def _stop_open():
    global _open_handle
    if _open_handle is not None:
        u.unregister_slate_post_tick_callback(_open_handle)
        _open_handle = None


def _after_construct(delta):
    _stop_open()
    widget = _widget()
    if widget:
        _restore(widget)


def on_open():
    """Event Construct may run just before Unreal registers the utility tab."""
    global _open_handle
    _stop_open()
    widget = _widget()
    if widget:
        _restore(widget)
    else:
        _open_handle = u.register_slate_post_tick_callback(_after_construct)


def initialize():
    _stop_open()
    widget = _widget()
    if widget:
        _restore(widget, verify=True)


def test_and_save():
    widget = _widget()
    if not widget or _pending:
        return
    username = str(widget.get_editor_property("UsernameField").get_text()).strip()
    field = widget.get_editor_property("ApiKeyField")
    key = str(field.get_text()).strip()
    field.set_text("")
    try:
        if not _context or _project() != _context:
            _failure(widget, "Project settings changed. Click Initialize again.")
            return
    except Exception:
        _failure(widget, "Project settings are unavailable. Check Initialize Project.")
        return
    if not username or not key:
        _failure(widget, "Enter your Ftrack username and personal API key.")
        return
    _begin(widget, username, key)


def cancel():
    _stop_open()
    _stop()
    widget = _widget()
    if widget:
        _restore(widget)


def change_account():
    widget = _widget()
    if widget and not _pending:
        _clear(widget)
        _form(widget, edit=True)
        _status(widget, "Your previous connection stays saved until the new account passes both checks.")


def _confirm_forget(show):
    return u.EditorDialog.show_message(
        "Forget Ftrack connection",
        f"Remove the saved login for {show} on this computer? Your Ftrack account and API key will stay active.",
        u.AppMsgType.YES_NO
    ) == u.AppReturnType.YES


def forget_connection():
    widget = _widget()
    if not widget or _pending or not _context:
        return
    directory, show = _context
    if not _confirm_forget(show):
        return
    try:
        if _project() != _context:
            _status(widget, "Project settings changed. Click Initialize again.", "error")
            return
        store.forget(directory)
        _clear(widget)
        _form(widget, edit=True)
        _status(widget, "Removed this project's saved Ftrack connection.")
    except store.StorageError as exc:
        _status(widget, str(exc), "error")
    except Exception:
        _status(widget, "Could not confirm the current project. Click Initialize again.", "error")


def _open(url, hint):
    # Use the default browser's own session. No account details enter the URL.
    widget = _widget()
    if widget:
        _status(widget, hint)
        u.SystemLibrary.launch_url(url)


def find_username():
    _open(ACCOUNT_URL, "In Ftrack, look for Email (Username) under My account > Account.")


def find_api_key():
    _open(SECURITY_URL, "In My account > Security settings, copy the personal API key. Avoid resetting it.")
