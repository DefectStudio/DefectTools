"""Rendering Tool > Seq or Show Publish and Dailies > On Clicked > Execute Python Command.

All Unreal reads and UI changes happen on the game thread. The worker has
its own Python and ftrack session. No API key crosses this interface.
"""
from pathlib import Path
import queue
import re
import threading

import unreal as u
import gather_show_active_beauty_mp4s as gather
import initialize_show
import qwt_ftrack_client as client
import qwt_ftrack_store as store
import qwt_nightly_bridge as bridge


_WIDGET = "/QuickWidgetTools/EditorWidgets/WBP_03_RenderingTool"
_TITLE = "Publish to Ftrack"
_DAILIES = "Create Dailies"
_BUTTONS = {
    "PublishToFtrackButton": (False, False),
    "CreateDailiesButton": (True, False),
    "PublishSequenceToFtrackButton": (False, True),
    "CreateSequenceDailiesButton": (True, True),
}
_CONTROLS = (*_BUTTONS, "GatherSequenceMP4Button", "GatherhShowMP4Button", "Sequence_ComboBox")
_job = None


def _selected_sequence(widget):
    # Read exactly the same live dropdown as GatherSequenceMP4, never a saved preference.
    picker = widget.get_editor_property("Sequence_ComboBox")
    name = str(picker.get_selected_option())
    if picker.get_selected_index() < 0:
        raise ValueError("Choose a production sequence in the Rendering Tool first.")
    return gather._sequence_id(name)


def _widget():
    bp = u.load_asset(_WIDGET)
    return u.get_editor_subsystem(u.EditorUtilitySubsystem).find_utility_widget_from_blueprint(bp)


def _interpreter():
    executable = Path(u.Paths.convert_relative_path_to_full(u.get_interpreter_executable_path()))
    if not executable.is_file() or executable.name.lower() not in ("python.exe", "pythonw.exe"):
        raise ValueError("Cannot find the Python interpreter included with this Unreal installation.")
    return str(executable)


def _request(dailies=False, sequence=None):
    settings = initialize_show.get_initialization_state()
    project = initialize_show.get_project_show_name()
    configured = (settings.get("show_name") or project).strip()
    config = Path(u.Paths.convert_relative_path_to_full(settings["settings_path"])).resolve().parent
    if not store.exists(config):
        raise ValueError("Open Quick Widget Tools > Publish > Initialize and use Test & Save first.")
    data = gather.dailies_input(sequence) if dailies else gather.nightly_input(sequence)
    if data.get("sequence") != sequence:
        raise ValueError("The gather selection changed. Check the sequence and preview again.")
    if data["show"].casefold() != configured.casefold() or configured.casefold() != project.casefold():
        raise ValueError("The Unreal project, Initialize Project and the gather must refer to the same show.")
    return dict(data, config=str(config))


def _message(message, title=_TITLE):
    u.EditorDialog.show_message(title, message, u.AppMsgType.OK)


def _confirm(summary, sequence=None):
    scope = f"only to {sequence}" if sequence else "across the show"
    prompt = (summary + f"\n\nShot activity and order apply {scope}, including shots without MP4s."
              "\nOnly gathered, active shots upload to Nightly."
              "\n\nSee Output Log for the per-shot plan. Apply these changes and publish?")
    return u.EditorDialog.show_message(_TITLE, prompt, u.AppMsgType.YES_NO, u.AppReturnType.NO) == u.AppReturnType.YES


def _confirm_dailies(summary, sequence=None):
    scope = f"{sequence} only" if sequence else "Full show"
    prompt = (summary + f"\n\n{scope}. Save a list of Shots?"
              "\nPlay latest follows new versions across departments."
              "\nClick a Shot name for notes across tasks and versions."
              "\n\nSee Output Log for the matched Shots. No uploads or invitations.")
    return u.EditorDialog.show_message(_DAILIES, prompt, u.AppMsgType.YES_NO, u.AppReturnType.NO) == u.AppReturnType.YES


def _offer_review(summary, url, first_shot_id=None, first_shot_name=None):
    prefix = client.SITE.rstrip("/") + "/#view=tasks&itemId=projects&entityId="
    if not re.fullmatch(re.escape(prefix) + r"[A-Za-z0-9_-]+&entityType=list", url):
        _message(summary + "\nOpen Lists > Dailies in Ftrack.", _DAILIES)
        return
    u.log("[QWT Dailies] " + url)
    prompt = summary + "\n\nOpen the Shot list in Ftrack?"
    if first_shot_id and re.fullmatch(r"[A-Za-z0-9_-]+", first_shot_id):
        # Ftrack Studio routes every Shot sidebar through slideEntityType=task.
        # The ID is the verified Shot itself, never a department Task or version.
        url = url.replace("#view=", f"#slideEntityId={first_shot_id}&slideEntityType=task&view=", 1)
        prompt = summary + f"\n\nOpen the list with {first_shot_name} in the Shot sidebar?"
    if u.EditorDialog.show_message(_DAILIES, prompt, u.AppMsgType.YES_NO, u.AppReturnType.NO) == u.AppReturnType.YES:
        u.SystemLibrary.launch_url(url)


def _background(executable, request, events, stop):
    def progress(current, total, label):
        events.put(("progress", (current, total, label)))
    try:
        result = bridge.run(executable, request, progress, stop)
    except RuntimeError as exc:
        events.put(("error", str(exc)))
    except Exception:
        events.put(("error", "Cannot run the Nightly worker. Check the plugin installation and preview again."))
    else:
        events.put(("result", result))


class _Job:
    def __init__(self, widget, button_name, sequence):
        self.widget = widget
        self.button_name = button_name
        self.sequence = sequence
        self.dailies, scoped = _BUTTONS[button_name]
        if scoped != bool(sequence):
            raise ValueError("The action does not match the selected sequence.")
        self.title = (_DAILIES if self.dailies else _TITLE) + " / " + (sequence or "Show")
        self.preview = "preview_dailies" if self.dailies else "preview"
        self.action = "dailies" if self.dailies else "publish"
        self.button = widget.get_editor_property(button_name)
        self.paused = []
        for name in _CONTROLS:
            if name != button_name:
                control = widget.get_editor_property(name)
                self.paused.append((control, control.get_is_enabled()))
        self.caption = self.button.get_child_at(0)
        self.original = self.caption.get_text()
        self.hint = self.button.get_editor_property('tool_tip_text')
        self.handle = None
        self.events = queue.SimpleQueue()
        self.stop = threading.Event()
        self.stage = self.preview
        self.closed = False
        self.busy = False

    def visible(self):
        return not self.closed and u.SystemLibrary.is_valid(self.widget) and _widget() == self.widget

    def start(self, request, token=None):
        executable = _interpreter()
        self.stage = self.action if token else self.preview
        self.caption.set_text(f"Cancel {self.action}" if token else "Cancel preview")
        self.button.set_tool_tip_text("Click to stop after the current operation.")
        for control, _ in self.paused:
            control.set_is_enabled(False)
        if self.handle is None:
            self.handle = u.register_slate_post_tick_callback(self.tick)
        payload = dict(request, action=self.stage)
        if token:
            payload["token"] = token
        threading.Thread(target=_background, name="QWT Nightly", daemon=True,
                         args=(executable, payload, self.events, self.stop)).start()

    def cancel(self):
        self.stop.set()
        if self.visible():
            self.caption.set_text("Stopping…")
            self.button.set_tool_tip_text("Finishing the current operation before stopping.")

    def finish(self):
        global _job
        if _job is self:
            _job = None
        if self.handle is not None:
            u.unregister_slate_post_tick_callback(self.handle)
            self.handle = None
        if self.visible():
            self.caption.set_text(self.original)
            self.button.set_tool_tip_text(self.hint)
            for control, enabled in self.paused:
                control.set_is_enabled(enabled)

    def complete(self, result):
        for line in result.get("details", []):
            u.log(("[QWT Dailies] " if self.dailies else "[QWT Nightly] ") + line)
        summary = result["summary"]
        if self.closed:
            self.finish()
            return
        if self.stage == self.preview and self.stop.is_set():
            self.finish()
            return
        if self.stage == self.preview and result.get("ok") and result.get("eligible") and result.get("token"):
            confirm = _confirm_dailies if self.dailies else _confirm
            if self.sequence and _selected_sequence(self.widget) != self.sequence:
                raise ValueError("The selected sequence changed. Preview again.")
            if confirm(summary, self.sequence) and self.visible() and not self.stop.is_set():
                # Never let a selection change redirect a previously confirmed request.
                if self.sequence and _selected_sequence(self.widget) != self.sequence:
                    raise ValueError("The selected sequence changed. Preview again.")
                self.start(_request(self.dailies, self.sequence), result["token"])
                return
            self.finish()
            return
        self.finish()
        if self.dailies and result.get("ok") and result.get("url") and not self.stop.is_set():
            _offer_review(summary, result["url"], result.get("first_shot_id"), result.get("first_shot_name"))
        else:
            _message(summary + "\n\nSee Output Log for the per-shot results.", self.title)

    def tick(self, delta):
        if _job is not self or self.busy:
            return
        self.busy = True
        try:
            if not self.closed and not self.visible():
                self.closed = True
                self.stop.set()
            latest = None
            while True:
                try:
                    kind, data = self.events.get_nowait()
                except queue.Empty:
                    break
                if kind == "progress":
                    latest = data
                elif kind == "error":
                    self.finish()
                    if not self.closed:
                        _message(data, self.title)
                    return
                elif kind == "result":
                    self.complete(data)
                    return
            if latest and not self.stop.is_set():
                current, total, label = latest
                text = f"Cancel   {current} / {total}" if total else "Cancel · Connecting"
                self.caption.set_text(text)
                self.button.set_tool_tip_text(label + "\nClick to stop after the current operation.")
        except Exception as exc:
            self.stop.set()
            self.finish()
            if not self.closed:
                _message(str(exc) if isinstance(exc, ValueError) else
                         "Could not finish Nightly. Check the connection and preview again.", self.title)
        finally:
            self.busy = False


def _start(button_name):
    """Allow only one job. Clicking its own progress button cancels it."""
    global _job
    if _job is not None:
        if _job.button_name == button_name:
            _job.cancel()
        return
    dailies, scoped = _BUTTONS[button_name]
    try:
        widget = _widget()
        if not widget:
            return
        sequence = _selected_sequence(widget) if scoped else None
        request = _request(dailies, sequence)
        _job = _Job(widget, button_name, sequence)
        _job.start(request)
    except Exception as exc:
        if _job is not None:
            _job.finish()
        _message(str(exc) if isinstance(exc, (ValueError, OSError, RuntimeError)) else
                 f"Cannot start Nightly ({type(exc).__name__}). Check the project and gather settings.",
                 _DAILIES if dailies else _TITLE)


def publish_to_ftrack():
    _start("PublishToFtrackButton")


def create_dailies():
    _start("CreateDailiesButton")


def publish_sequence_to_ftrack():
    _start("PublishSequenceToFtrackButton")


def create_sequence_dailies():
    _start("CreateSequenceDailiesButton")
