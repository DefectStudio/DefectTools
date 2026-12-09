"""V2 GUI for registered local rendering and worker-initiated queue claims."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from portable_pipe_tools.render_farm.animations import (
    DEFAULT_ANIMATION_SPRITE_FOLDER,
    SPRITE_DISPLAY_SCALE,
    SPRITE_FRAME_INTERVAL_MS,
    SPRITE_FRAME_SIZE,
    get_stage_sprite_paths,
    inspect_sprite_sheet,
)
from portable_pipe_tools.render_farm.queue import (
    default_worker_name,
    safe_name,
)
from portable_pipe_tools.render_farm.listener import (
    DEFAULT_MAXIMUM_IDLE_POLL_INTERVAL_SECONDS,
    DEFAULT_POLL_INTERVAL_SECONDS,
    ContinuousWorkerState,
    ListenerAction,
    adaptive_poll_interval_seconds,
    parse_poll_interval_seconds,
    waiting_status,
)
from portable_pipe_tools.render_farm.local_paths import (
    derive_show_file_server_path,
)
from portable_pipe_tools.render_farm.cloud_dispatch import (
    DispatcherClient,
)
from portable_pipe_tools.render_farm.cloud_queue import (
    get_default_cloud_spool_root,
)
from portable_pipe_tools.app_runtime import default_settings_path
from portable_pipe_tools.apps.worker_project_list import WorkerProjectList
from portable_pipe_tools.render_farm.company_connection import load_company_worker_connection
from portable_pipe_tools.render_farm.scheduled_render_agent import ScheduledRenderAgent
from portable_pipe_tools.render_farm.worker_setup import check_worker_setup
from portable_pipe_tools.render_farm.engine_discovery import find_installed_unreal_editor
from portable_pipe_tools.render_farm.registered_render import render_registered_job
from portable_pipe_tools.render_farm.registered_claims import RegisteredQueueWorker
from portable_pipe_tools.render_farm.preparation_errors import is_disk_space_error
from portable_pipe_tools.render_farm.v2_gui_settings import (
    load_or_detect_unreal_editor,
    save_unreal_editor_preference,
    load_listener_preferences,
    save_listener_preferences,
)
from portable_pipe_tools.render_farm.settings import (
    load_saved_local_uproject,
    load_saved_poll_interval_seconds,
    load_saved_render_farm_root,
)
from portable_pipe_tools.render_farm.render_progress import (
    DEFAULT_NO_PROGRESS_TIMEOUT_SECONDS,
    DEFAULT_STARTUP_TIMEOUT_SECONDS,
    DEFAULT_FINALIZATION_TIMEOUT_SECONDS,
)
from portable_pipe_tools.render_farm.unreal_runner import (
    DEFAULT_RENDER_TIMEOUT_SECONDS,
)
from portable_pipe_tools.render_farm.self_update import (
    RENDER_WORKER_RESTART_EXIT_CODE,
    RenderWorkerUpdateResult,
    resolve_render_worker_repository_root,
    update_render_worker_checkout,
)
from portable_pipe_tools.render_farm.worker import (
    DEFAULT_MINIMUM_STAGE_SECONDS,
    WORKER_STAGE_LABELS,
    WorkerResult,
    WorkerStage,
    run_once,
)
from portable_pipe_tools.render_farm.workers import (
    WorkerAlreadyActiveError,
    WorkerHeartbeat,
    WorkerStopRequestedError,
)


WORKER_LOGGER = logging.getLogger("render_worker")
NO_ACTIVE_JOB_TEXT = "No Active Job"
SECONDS_PER_HOUR = 60.0 * 60.0
DEFAULT_RENDER_TIMEOUT_HOURS = DEFAULT_RENDER_TIMEOUT_SECONDS / SECONDS_PER_HOUR
MINIMUM_RENDER_TIMEOUT_HOURS = 0.25
MAXIMUM_RENDER_TIMEOUT_HOURS = 24.0
MINIMUM_PROGRESS_TIMEOUT_MINUTES = 1.0
MAXIMUM_PROGRESS_TIMEOUT_MINUTES = 1440.0
AUTOMATIC_START_DELAY_MS = 250
PERIODIC_UPDATE_INTERVAL_MS = 2 * 60 * 1_000

HEARTBEAT_STATUS_BY_STAGE = {
    WorkerStage.STOPPED: "stopped",
    WorkerStage.WAITING: "waiting",
    WorkerStage.MOVING: "moving_files",
    WorkerStage.RENDERING: "rendering",
    WorkerStage.FINISHING: "finishing",
}


def parse_render_timeout_hours(value: str | float) -> float:
    raw_value = str(value).strip()
    try:
        hours = float(raw_value)
    except ValueError as error:
        raise ValueError(
            "Give Up On Render Timer must be a number of hours."
        ) from error

    if not MINIMUM_RENDER_TIMEOUT_HOURS <= hours <= MAXIMUM_RENDER_TIMEOUT_HOURS:
        raise ValueError(
            "Give Up On Render Timer must be between "
            f"{MINIMUM_RENDER_TIMEOUT_HOURS:g} and "
            f"{MAXIMUM_RENDER_TIMEOUT_HOURS:g} hours."
        )
    return hours


def format_render_timeout_hours(hours: float) -> str:
    unit = "hour" if hours == 1 else "hours"
    return f"{hours:g} {unit}"


def parse_progress_timeout_minutes(value: str | float, label: str = "Progress timeout") -> float:
    try:
        minutes = float(str(value).strip())
    except ValueError as error:
        raise ValueError(f"{label} must be a number of minutes.") from error
    if not MINIMUM_PROGRESS_TIMEOUT_MINUTES <= minutes <= MAXIMUM_PROGRESS_TIMEOUT_MINUTES:
        raise ValueError(f"{label} must be between 1 and 1440 minutes.")
    return minutes


def format_job_activity(job: dict[str, Any]) -> str:
    shot_name = str(job.get("shot_name") or "Unknown").strip()

    raw_version_value = job.get("render_version")
    raw_version = (
        "" if raw_version_value is None else str(raw_version_value).strip()
    )
    version_digits = raw_version[1:] if raw_version.lower().startswith("v") else raw_version
    try:
        version = f"v{int(version_digits):03d}"
    except ValueError:
        version = raw_version or "Unknown"

    render_config = str(job.get("render_config") or "").strip()
    render_setting = render_config.rsplit("/", 1)[-1]
    render_setting = render_setting.split(".", 1)[0] or "Unknown"

    return (
        f"Shot: {shot_name}  —  Version: {version}  —  "
        f"Render Setting: {render_setting}"
    )


class QueueLogHandler(logging.Handler):
    """Forward worker log records to the Tk main thread through a queue."""

    def __init__(self, output_queue: Queue[str]) -> None:
        super().__init__()
        self.output_queue = output_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.output_queue.put(self.format(record))
        except Exception:
            self.handleError(record)


@dataclass(frozen=True)
class BackgroundCompletion:
    label: str
    on_success: Callable[[Any], None]
    on_error: Callable[[Exception], None] | None = None
    result: Any = None
    error: Exception | None = None


@dataclass(frozen=True)
class ListenerConfiguration:
    farm_root: Path
    worker_name: str
    unreal_editor_cmd: Path
    local_uproject: Path
    local_show_file_server_path: Path
    poll_interval_seconds: int
    render_timeout_seconds: float | None
    dispatcher_client: DispatcherClient | None
    no_progress_timeout_seconds: float = DEFAULT_NO_PROGRESS_TIMEOUT_SECONDS
    startup_timeout_seconds: float = DEFAULT_STARTUP_TIMEOUT_SECONDS
    finalization_timeout_seconds: float = DEFAULT_FINALIZATION_TIMEOUT_SECONDS


class RenderWorkerV2App:
    def __init__(self, *, settings_path: Path | None = None,
                 automatic_updates: bool = True, auto_start: bool = False) -> None:
        self.settings_path = settings_path or default_settings_path()
        self.root = tk.Tk()
        self.root.title("Render Worker V2 — Automatic Claims")
        self.root.geometry("1080x980")
        self.root.minsize(900, 850)

        self.farm_root_var = tk.StringVar(value=load_saved_render_farm_root())
        self.worker_name_var = tk.StringVar(value=default_worker_name() + "-V2")
        saved_poll_interval = load_saved_poll_interval_seconds()
        self.poll_interval_var = tk.StringVar(
            value=saved_poll_interval or str(DEFAULT_POLL_INTERVAL_SECONDS)
        )
        self.no_progress_timeout_minutes_var = tk.StringVar(
            value=f"{DEFAULT_NO_PROGRESS_TIMEOUT_SECONDS / 60:g}")
        self.startup_timeout_minutes_var = tk.StringVar(
            value=f"{DEFAULT_STARTUP_TIMEOUT_SECONDS / 60:g}")
        self.finalization_timeout_minutes_var = tk.StringVar(
            value=f"{DEFAULT_FINALIZATION_TIMEOUT_SECONDS / 60:g}")
        self.unreal_editor_cmd_var = tk.StringVar(
            value=load_or_detect_unreal_editor(self.settings_path)
        )
        self.local_uproject_var = tk.StringVar(
            value=load_saved_local_uproject()
        )
        self.status_var = tk.StringVar(value="Add your local projects, then Check Setup")
        # The operator can turn off the launch default for this session.
        self.override_local_changes_var = tk.BooleanVar(value=True)
        self._registered_render_active = False
        self._registered_render_cancel = Event()
        self._close_after_registered_render = False
        self._render_blocked_reason = None
        preferences = load_listener_preferences(self.settings_path)
        for key, variable in (("worker_name", self.worker_name_var),
                              ("poll_interval_seconds", self.poll_interval_var),
                              ("no_progress_timeout_minutes", self.no_progress_timeout_minutes_var),
                              ("startup_timeout_minutes", self.startup_timeout_minutes_var),
                              ("finalization_timeout_minutes", self.finalization_timeout_minutes_var)):
            if key in preferences:
                value = preferences[key]
                if key.endswith("_timeout_minutes"):
                    try:
                        value = f"{float(value):g}"
                    except (TypeError, ValueError):
                        pass
                variable.set(str(value))
        self.current_stage_var = tk.StringVar(
            value=WORKER_STAGE_LABELS[WorkerStage.STOPPED]
        )
        self.current_job_var = tk.StringVar(value=NO_ACTIVE_JOB_TEXT)

        self._busy = False
        self._closing = False
        self._automatic_updates_enabled = automatic_updates
        self._auto_start_after_update = auto_start
        self._startup_update_complete = not automatic_updates
        self._restart_pending = False
        self._restart_requires_active_listener = False
        self._exit_code = 0
        self._worker_git_branch = ""
        self._worker_git_commit = ""
        self._worker_heartbeat: WorkerHeartbeat | None = None
        self._stop_requested_remotely = False
        self._disk_space_stop_reason: str | None = None
        self._listener_state = ContinuousWorkerState()
        self._listener_configuration: ListenerConfiguration | None = None
        self._schedule_agent: ScheduledRenderAgent | None = None
        self._listener_after_id: str | None = None
        self._listener_seconds_remaining = 0
        self._listener_empty_checks = 0
        self._active_stage = WorkerStage.STOPPED
        self._log_queue: Queue[str] = Queue()
        self._stage_queue: Queue[WorkerStage] = Queue()
        self._job_queue: Queue[dict[str, Any]] = Queue()
        self._completion_queue: Queue[BackgroundCompletion] = Queue()
        self._poll_after_id: str | None = None
        self._startup_update_after_id: str | None = None
        self._automatic_start_after_id: str | None = None
        self._periodic_update_after_id: str | None = None
        self._restart_after_id: str | None = None
        self._animation_after_id: str | None = None
        self._animation_frame_index = 0
        self._animation_frames: dict[WorkerStage, list[tk.PhotoImage]] = {}

        self._worker_log_handler = QueueLogHandler(self._log_queue)
        self._worker_log_handler.setFormatter(
            logging.Formatter(
                fmt="[%(asctime)s] %(levelname)s: %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        WORKER_LOGGER.addHandler(self._worker_log_handler)
        WORKER_LOGGER.setLevel(logging.INFO)

        self._build_ui()
        self.unreal_editor_cmd_var.trace_add("write", lambda *_: self._refresh_control_states())
        self.unreal_editor_cmd_entry.bind("<FocusOut>", self._save_engine_field)
        self.unreal_editor_cmd_entry.bind("<Return>", self._save_engine_field)
        detected_show_root = self._refresh_derived_show_file_server_path()
        self._load_animation_assets()
        self._set_worker_stage(WorkerStage.STOPPED)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._schedule_queue_poll()
        self._refresh_control_states()
        self._log("V2 local rendering: select a registered project, then Render job file…")
        self._log(
            "Registered renders pull the latest project branch, submodules and LFS assets before Unreal starts. "
            "Each run writes to WorkerV2Renders under that show's Dropbox folder."
        )
        if self.farm_root_var.get():
            self._log(f"Loaded saved RenderFarm folder: {self.farm_root_var.get()}")
        if self.unreal_editor_cmd_var.get():
            self._log(
                f"Unreal command-line executable: {self.unreal_editor_cmd_var.get()}"
            )
        if self.local_uproject_var.get():
            self._log(
                f"Worker-local Unreal project: {self.local_uproject_var.get()}"
            )
            if detected_show_root is not None:
                self._log(
                    "Derived worker-local show root: "
                    f"{detected_show_root}"
                )
        else:
            self._log(
                "Add each local Unreal project in Projects on this worker."
            )
        self._log(
            f"Project animation sprites: {DEFAULT_ANIMATION_SPRITE_FOLDER}"
        )
        if automatic_updates:
            self._startup_update_after_id = self.root.after(0, self._begin_startup_update_check)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        ttk.Label(
            outer,
            text="Render Worker V2",
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor="w")

        ttk.Label(
            outer,
            text=(
                "SQL render worker — process one supervised job or listen "
                "continuously for Unreal Movie Render Graph jobs."
            ),
        ).pack(anchor="w", pady=(2, 12))

        setup_frame = ttk.LabelFrame(outer, text="Worker Setup", padding=10)
        setup_frame.pack(fill="x")
        setup_frame.columnconfigure(1, weight=1)

        ttk.Label(setup_frame, text="Worker Name").grid(
            row=0,
            column=0,
            sticky="w",
            padx=(0, 8),
            pady=4,
        )
        self.worker_name_entry = ttk.Entry(
            setup_frame,
            textvariable=self.worker_name_var,
        )
        self.worker_name_entry.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(setup_frame, text="Initial Idle Poll (seconds)").grid(
            row=4,
            column=0,
            sticky="w",
            padx=(0, 8),
            pady=4,
        )
        self.poll_interval_spinbox = ttk.Spinbox(
            setup_frame,
            from_=1,
            to=3600,
            textvariable=self.poll_interval_var,
            width=10,
        )
        self.poll_interval_spinbox.grid(row=4, column=1, sticky="w", pady=4)
        ttk.Label(
            setup_frame,
            text=(
                "Doubles while idle to 120 seconds, with timing jitter; "
                "default is 15."
            ),
        ).grid(row=4, column=2, sticky="w", padx=(8, 0), pady=4)

        timeout_fields = (
            ("no_progress_timeout_spinbox", "No Render Progress (minutes)",
             self.no_progress_timeout_minutes_var,
             "Advancing frames, samples or warmup steps reset this stall timer."),
            ("startup_timeout_spinbox", "Startup / Loading Limit (minutes)",
             self.startup_timeout_minutes_var,
             "Allows time for Unreal startup and asset loading before render work begins."),
            ("finalization_timeout_spinbox", "Finalization Stall Limit (minutes)",
             self.finalization_timeout_minutes_var,
             "Allows output writing and finalization; useful output progress resets it."),
        )
        for row, (name, label, variable, help_text) in enumerate(timeout_fields, start=5):
            ttk.Label(setup_frame, text=label).grid(
                row=row, column=0, sticky="w", padx=(0, 8), pady=4)
            control = ttk.Spinbox(
                setup_frame, from_=MINIMUM_PROGRESS_TIMEOUT_MINUTES,
                to=MAXIMUM_PROGRESS_TIMEOUT_MINUTES, increment=1,
                textvariable=variable, width=10, command=self._save_progress_timeout_fields)
            control.grid(row=row, column=1, sticky="w", pady=4)
            control.bind("<FocusOut>", self._save_progress_timeout_fields)
            control.bind("<Return>", self._save_progress_timeout_fields)
            setattr(self, name, control)
            ttk.Label(setup_frame, text=help_text).grid(
                row=row, column=2, sticky="w", padx=(8, 0), pady=4)
        # Preserve the old attribute for setup-state checks, without a total-duration control.
        self.render_timeout_spinbox = self.no_progress_timeout_spinbox

        self.override_local_changes_checkbox = ttk.Checkbutton(
            setup_frame, text="Override Local Changes", variable=self.override_local_changes_var)
        self.override_local_changes_checkbox.grid(row=8, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Label(
            setup_frame, text="Discards local project changes without a backup.",
            font=("Segoe UI", 9),
        ).grid(row=8, column=2, sticky="w", padx=(8, 0), pady=4)

        worker_name_fields = setup_frame.grid_slaves(row=0)
        # Keep Dropbox and engine selection ahead of the project list.
        for widget in setup_frame.grid_slaves():
            row = int(widget.grid_info()["row"])
            if row >= 1:
                widget.grid_configure(row=row + 1)
        self.project_list = WorkerProjectList(setup_frame, settings_path=self.settings_path,
                                              on_change=self._log, on_root_change=self._refresh_control_states)
        self.project_list.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 10))
        self.engine_setup_frame = ttk.Frame(self.project_list, padding=(8, 0))
        self.engine_setup_frame.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.engine_setup_frame.columnconfigure(1, weight=1)
        ttk.Label(self.engine_setup_frame, text="UnrealEditor-Cmd.exe").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.unreal_editor_cmd_entry = ttk.Entry(self.engine_setup_frame, textvariable=self.unreal_editor_cmd_var)
        self.unreal_editor_cmd_entry.grid(row=0, column=1, sticky="ew", pady=4)
        self.unreal_editor_cmd_browse_button = ttk.Button(
            self.engine_setup_frame, text="Browse...", command=self._browse_unreal_editor_cmd)
        self.unreal_editor_cmd_browse_button.grid(row=0, column=2, sticky="w", padx=(8, 0), pady=4)
        self.unreal_editor_cmd_scan_button = ttk.Button(
            self.engine_setup_frame, text="Scan", command=self._scan_unreal_editor_cmd)
        self.unreal_editor_cmd_scan_button.grid(row=0, column=3, sticky="w", padx=(8, 0), pady=4)
        self.project_list.projects_frame.grid_configure(row=2)
        self._root_setup_fields = worker_name_fields + [self.engine_setup_frame]
        self._setup_fields = [widget for widget in setup_frame.grid_slaves()
                              if widget is not self.project_list and widget not in worker_name_fields]

        button_row = ttk.Frame(outer)
        button_row.pack(fill="x", pady=(12, 8))

        self.render_one_button = ttk.Button(
            button_row,
            text="Render job file…",
            command=self._render_registered_job,
        )
        self.render_one_button.pack(side="left", padx=(0, 8))

        self.start_worker_button = ttk.Button(
            button_row,
            text="Start Worker",
            command=self._start_worker,
        )
        self.start_worker_button.pack(side="left", padx=(0, 8))

        self.stop_worker_button = ttk.Button(
            button_row,
            text="Stop Worker",
            command=self._stop_worker,
            state="disabled",
        )
        self.stop_worker_button.pack(side="left", padx=(0, 8))

        self.clear_log_button = ttk.Button(
            button_row,
            text="Clear Log",
            command=self._clear_log,
        )
        self.clear_log_button.pack(side="right")

        self.check_setup_button = ttk.Button(button_row, text="Check Setup", command=self._check_setup)
        self.check_setup_button.pack(side="left", padx=(0, 8), before=self.render_one_button)

        activity_frame = ttk.LabelFrame(outer, text="Worker Activity", padding=8)
        activity_frame.pack(fill="x", pady=(2, 10))

        ttk.Label(
            activity_frame,
            textvariable=self.current_stage_var,
            anchor="center",
            font=("Segoe UI", 11, "bold"),
        ).pack(fill="x", pady=(0, 4))
        self.animation_image_label = ttk.Label(
            activity_frame,
            anchor="center",
            text="Loading animation...",
        )
        self.animation_image_label.pack(fill="x")
        ttk.Label(
            activity_frame,
            textvariable=self.current_job_var,
            anchor="center",
            font=("Segoe UI", 10),
        ).pack(fill="x", pady=(2, 0))

        log_header = ttk.Frame(outer)
        log_header.pack(fill="x", pady=(2, 4))
        ttk.Label(
            log_header,
            text="Worker Output Log",
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        log_frame = ttk.Frame(outer)
        log_frame.pack(fill="both", expand=True)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(
            log_frame,
            wrap="none",
            height=24,
            state="disabled",
            font=("Consolas", 10),
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

        y_scroll = ttk.Scrollbar(
            log_frame,
            orient="vertical",
            command=self.log_text.yview,
        )
        y_scroll.grid(row=0, column=1, sticky="ns")

        x_scroll = ttk.Scrollbar(
            log_frame,
            orient="horizontal",
            command=self.log_text.xview,
        )
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.log_text.configure(
            yscrollcommand=y_scroll.set,
            xscrollcommand=x_scroll.set,
        )

        self._setup_footer = ttk.Separator(outer, orient="horizontal")
        self._setup_footer.pack(fill="x", pady=(8, 4))
        ttk.Label(outer, textvariable=self.status_var).pack(anchor="w")
        self._worker_sections = [(widget, widget.pack_info()) for widget in
                                 (button_row, activity_frame, log_header, log_frame)]
        self._setup_is_visible = None

    def _set_setup_visibility(self, root_is_set: bool, engine_is_set: bool) -> None:
        state = (root_is_set, engine_is_set)
        if self._setup_is_visible == state:
            return
        previous = self._setup_is_visible
        self._setup_is_visible = state
        visible = root_is_set and engine_is_set
        for widget in self._root_setup_fields:
            if root_is_set:
                widget.grid()
            else:
                widget.grid_remove()
        for widget in self._setup_fields:
            if visible:
                widget.grid()
            else:
                widget.grid_remove()
        for widget, options in self._worker_sections:
            if visible:
                widget.pack(**options, before=self._setup_footer)
            else:
                widget.pack_forget()
        if visible:
            self.root.minsize(900, 850)
            if previous is not None and not all(previous):
                self.root.geometry("1080x980")
        else:
            self.root.minsize(900, 200)
            self.root.geometry("1080x300" if root_is_set else "1080x240")

    def run(self) -> int:
        self.root.mainloop()
        return self._exit_code

    def _begin_startup_update_check(self) -> None:
        self._startup_update_after_id = None
        if self._closing:
            return

        repository_root = resolve_render_worker_repository_root()
        self.status_var.set("Checking for Render Worker updates")
        self._log(
            "Checking the Render Worker Git checkout before enabling worker "
            f"controls: {repository_root}"
        )
        self._run_background(
            label="Render Worker update check",
            work=lambda: update_render_worker_checkout(repository_root),
            on_success=self._startup_update_succeeded,
            on_error=self._startup_update_failed,
        )

    def _startup_update_succeeded(
        self,
        result: RenderWorkerUpdateResult,
    ) -> None:
        git_pull = result.git_pull
        self._worker_git_branch = git_pull.branch
        self._worker_git_commit = git_pull.commit_after
        if result.update_installed:
            self._restart_pending = True
            self.status_var.set("Render Worker updated — restarting")
            self._log(
                "Render Worker update installed: "
                f"branch={git_pull.branch}, "
                f"commit={git_pull.commit_before[:12]} -> "
                f"{git_pull.commit_after[:12]}"
            )
            self._log("Restarting so the newly pulled worker code is loaded.")
            self._refresh_control_states()
            self._restart_after_id = self.root.after(
                750,
                self._restart_after_update,
            )
            return

        self._startup_update_complete = True
        self.status_var.set("Ready — Render Worker is up to date")
        self._log(
            "Render Worker is up to date: "
            f"branch={git_pull.branch}, commit={git_pull.commit_after[:12]}"
        )
        self._refresh_control_states()
        if self._auto_start_after_update:
            self._schedule_automatic_start()

    def _startup_update_failed(self, error: Exception) -> None:
        self.status_var.set("Update check failed — worker controls are disabled")
        self._log(
            "The Render Worker will not listen for or render jobs until its own "
            "Git checkout can be verified and updated."
        )
        self._refresh_control_states()
        messagebox.showerror(
            "Render Worker Update Failed",
            "The Render Worker could not safely update itself, so job processing "
            "remains disabled.\n\n"
            f"{error}\n\n"
            "Check the Git connection and make sure the Render Worker checkout "
            "has no local or untracked changes, then reopen the Render Worker.",
            parent=self.root,
        )

    def _restart_after_update(self) -> None:
        self._restart_after_id = None
        if self._disk_space_stop_reason or (
            self._restart_requires_active_listener
            and (not self._listener_state.active or self._listener_state.stop_requested)
        ):
            self.status_var.set("Update installed — reopen worker to load it")
            self._log("Update restart canceled because the worker was stopped.")
            return
        self._shutdown_application(RENDER_WORKER_RESTART_EXIT_CODE)

    def _schedule_automatic_start(self) -> None:
        if self._closing or self._disk_space_stop_reason or self._automatic_start_after_id is not None:
            return
        self.status_var.set("Ready — starting worker automatically")
        self._log(
            "Startup checks passed. The automatic worker will start without "
            "waiting for Start Worker."
        )
        self._automatic_start_after_id = self.root.after(
            AUTOMATIC_START_DELAY_MS,
            self._automatic_start_worker,
        )

    def _automatic_start_worker(self) -> None:
        self._automatic_start_after_id = None
        if self._closing or self._disk_space_stop_reason:
            return
        self._start_worker(require_confirmation=False)

    def _schedule_periodic_update_check(self) -> None:
        if (
            self._closing
            or not self._automatic_updates_enabled
            or self._disk_space_stop_reason
            or self._restart_pending
            or not self._listener_state.active
            or self._periodic_update_after_id is not None
        ):
            return
        self._periodic_update_after_id = self.root.after(
            PERIODIC_UPDATE_INTERVAL_MS,
            self._run_periodic_update_check,
        )

    def _run_periodic_update_check(self) -> None:
        self._periodic_update_after_id = None
        if self._closing or self._restart_pending or not self._listener_state.active:
            return
        if (
            self._busy
            or self._active_stage is not WorkerStage.WAITING
            or self._listener_state.stop_requested
            or self._listener_state.job_running
            or (getattr(self, "_schedule_agent", None) is not None and self._schedule_agent.is_busy)
        ):
            self._schedule_periodic_update_check()
            return

        self._cancel_listener_countdown()
        repository_root = resolve_render_worker_repository_root()
        schedule_agent = self._stop_schedule_agent()
        def update_checkout():
            if schedule_agent is not None:
                schedule_agent.stop(wait=True)
            return update_render_worker_checkout(repository_root)
        started = self._run_background(
            label="Periodic Render Worker update check",
            work=update_checkout,
            on_success=self._periodic_update_succeeded,
            on_error=self._periodic_update_failed,
        )
        if not started:
            self._resume_listener_after_periodic_update()
            self._schedule_periodic_update_check()

    def _periodic_update_succeeded(
        self,
        result: RenderWorkerUpdateResult,
    ) -> None:
        git_pull = result.git_pull
        # A changed checkout does not change code already loaded in this process.
        # Preserve its revision even when Stop cancels the pending restart.
        loaded_commit = self._worker_git_commit
        self._worker_git_branch = git_pull.branch
        if result.update_installed or (loaded_commit and loaded_commit != git_pull.commit_after):
            self._log(
                "Periodic update installed: "
                f"branch={git_pull.branch}, "
                f"commit={(loaded_commit or git_pull.commit_before)[:12]} -> "
                f"{git_pull.commit_after[:12]}"
            )
            self._restart_pending = True
            if not self._listener_state.active or self._listener_state.stop_requested:
                self.status_var.set("Update installed — reopen worker to load it")
                self._log(
                    "The worker was stopped while the update was being checked, "
                    "so its stop request was preserved instead of restarting it."
                )
                self._refresh_control_states()
                return

            self._restart_requires_active_listener = True
            self.status_var.set("Render Worker updated while waiting — restarting")
            self._log(
                "Restarting while idle so the updated worker code is loaded."
            )
            self._refresh_control_states()
            self._restart_after_id = self.root.after(
                750,
                self._restart_after_update,
            )
            return

        self._worker_git_commit = git_pull.commit_after
        self._log(
            "Periodic update check found no changes: "
            f"branch={git_pull.branch}, commit={git_pull.commit_after[:12]}"
        )
        self._resume_listener_after_periodic_update()
        self._schedule_periodic_update_check()

    def _periodic_update_failed(self, error: Exception) -> None:
        if is_disk_space_error(error):
            self._stop_for_disk_space(error)
            return
        self._log(
            "Periodic update check warning: "
            f"{type(error).__name__}: {error}. The worker will keep listening "
            "and retry later."
        )
        self._resume_listener_after_periodic_update()
        self._schedule_periodic_update_check()

    def _resume_listener_after_periodic_update(self) -> None:
        if (
            self._listener_state.active
            and not self._listener_state.stop_requested
            and self._listener_configuration is not None
        ):
            self._start_schedule_agent()
            self._schedule_listener_check_now()

    def _cancel_periodic_update_check(self) -> None:
        if self._periodic_update_after_id is not None:
            self.root.after_cancel(self._periodic_update_after_id)
            self._periodic_update_after_id = None

    def _browse_farm_root(self) -> None:
        current_value = self.farm_root_var.get().strip()
        selected = filedialog.askdirectory(
            title="Choose Show Render Farm Base Folder",
            initialdir=current_value or None,
        )
        if selected:
            self.farm_root_var.set(selected)
            self._remember_farm_root(Path(selected))
            self._log(f"Selected show RenderFarm base folder: {selected}")
            self._refresh_derived_show_file_server_path(log_result=True)

    def _scan_unreal_editor_cmd(self) -> None:
        if (self._busy or self._listener_state.active or not self._startup_update_complete
                or self._restart_pending or not self.project_list.dropbox_root.get().strip()):
            return

        def completed(detected: Path | None) -> None:
            if detected is None:
                message = "No Unreal Engine 5.8 installation found. Use Browse to select UnrealEditor-Cmd.exe."
                self.status_var.set(message)
                self._log(message)
                return
            self.unreal_editor_cmd_var.set(str(detected))
            self.status_var.set("Unreal Engine 5.8 detected. Add your local projects, then Check Setup.")
            self._remember_unreal_editor_cmd(detected)
            self._log(f"Detected Unreal command-line executable: {detected}")

        def failed(error: Exception) -> None:
            self.status_var.set(f"Unreal engine scan failed: {error}. Use Browse or try Scan again.")

        if self._run_background("Scanning for Unreal Engine 5.8",
                                work=lambda: find_installed_unreal_editor(["5.8"]),
                                on_success=completed, on_error=failed):
            self.status_var.set("Scanning for Unreal Engine 5.8...")

    def _browse_unreal_editor_cmd(self) -> None:
        current_value = self.unreal_editor_cmd_var.get().strip()
        selected = filedialog.askopenfilename(
            title="Choose UnrealEditor-Cmd.exe",
            initialdir=str(Path(current_value).parent) if current_value else None,
            initialfile=(
                Path(current_value).name
                if current_value
                else "UnrealEditor-Cmd.exe"
            ),
            filetypes=(
                ("Unreal command-line editor", "UnrealEditor-Cmd.exe"),
                ("Executables", "*.exe"),
            ),
        )
        if selected:
            self.unreal_editor_cmd_var.set(selected)
            self._remember_unreal_editor_cmd(Path(selected))
            self._log(f"Selected Unreal command-line executable: {selected}")

    def _browse_local_uproject(self) -> None:
        current_value = self.local_uproject_var.get().strip()
        selected = filedialog.askopenfilename(
            title="Choose This Worker's Local Unreal Project",
            initialdir=str(Path(current_value).parent) if current_value else None,
            initialfile=Path(current_value).name if current_value else None,
            filetypes=(
                ("Unreal project", "*.uproject"),
                ("All files", "*.*"),
            ),
        )
        if selected:
            self.local_uproject_var.set(selected)
            self._remember_local_uproject(Path(selected))
            self._log(f"Selected worker-local Unreal project: {selected}")

    def _get_farm_root(self) -> Path:
        raw_path = self.farm_root_var.get().strip()
        if not raw_path:
            raise ValueError("Please choose the show RenderFarm base folder.")
        return Path(raw_path).expanduser()

    def _get_worker_name(self) -> str:
        raw_name = self.worker_name_var.get().strip()
        if not raw_name:
            raise ValueError("Please enter a worker name.")
        worker_name = safe_name(raw_name, "WORKER")
        self.worker_name_var.set(worker_name)
        return worker_name

    def _get_dispatcher_client(self) -> DispatcherClient:
        return DispatcherClient(load_company_worker_connection())

    def _save_worker_preferences(self):
        timeouts = self._get_progress_timeout_seconds()
        save_listener_preferences(self.settings_path, worker_name=self._get_worker_name(),
                                  poll_interval_seconds=self._get_poll_interval_seconds(),
                                  **self._progress_timeout_preferences(timeouts),
                                  use_cloud_dispatcher=True)

    @staticmethod
    def _progress_timeout_preferences(timeouts):
        return {name.removesuffix("_seconds") + "_minutes": seconds / 60
                for name, seconds in timeouts.items()}

    def _save_progress_timeout_fields(self, event=None):
        try:
            save_listener_preferences(self.settings_path,
                                      **self._progress_timeout_preferences(self._get_progress_timeout_seconds()))
        except (OSError, ValueError) as error:
            self._show_input_error(error)

    def _check_setup(self):
        if self._busy or self._listener_state.active or not self._setup_prerequisites_set():
            return
        try:
            self._save_engine_field()
            self._save_worker_preferences()
            dispatcher = self._get_dispatcher_client()
        except Exception as error:
            self._show_input_error(error)
            return
        def completed(report):
            self.status_var.set("Setup checks passed" if report.ok else "Setup needs attention")
            self._log(report.describe())
            show = messagebox.showinfo if report.ok else messagebox.showwarning
            show("Worker Setup", report.describe(), parent=self.root)
        self._run_background("Checking setup", lambda: check_worker_setup(self.settings_path, dispatcher=dispatcher),
                             completed)

    def _get_unreal_editor_cmd(self) -> Path:
        raw_path = self.unreal_editor_cmd_var.get().strip()
        if not raw_path:
            raise ValueError("Please choose UnrealEditor-Cmd.exe.")
        executable = Path(raw_path).expanduser()
        if not executable.is_file():
            raise FileNotFoundError(
                f"UnrealEditor-Cmd.exe was not found: {executable}"
            )
        return executable

    def _get_local_uproject(self) -> Path:
        raw_path = self.local_uproject_var.get().strip()
        if not raw_path:
            raise ValueError(
                "Please choose this computer's Local Unreal Project (.uproject)."
            )
        local_uproject = Path(raw_path).expanduser()
        if local_uproject.suffix.casefold() != ".uproject":
            raise ValueError(
                "The Local Unreal Project must be a .uproject file."
            )
        if not local_uproject.is_file():
            raise FileNotFoundError(
                f"The Local Unreal Project was not found: {local_uproject}"
            )
        return local_uproject

    def _refresh_derived_show_file_server_path(
        self,
        log_result: bool = False,
    ) -> Path | None:
        raw_farm_root = self.farm_root_var.get().strip()
        if not raw_farm_root:
            return None
        try:
            show_root = derive_show_file_server_path(Path(raw_farm_root))
        except Exception as error:
            if log_result:
                self._log(f"RENDER FARM PATH ERROR: {error}")
            return None

        if log_result:
            self._log(f"Derived worker-local show root: {show_root}")
        return show_root

    def _get_derived_show_file_server_path(self, farm_root: Path) -> Path:
        return derive_show_file_server_path(farm_root)

    def _get_poll_interval_seconds(self) -> int:
        interval = parse_poll_interval_seconds(self.poll_interval_var.get())
        self.poll_interval_var.set(str(interval))
        return interval

    def _get_render_timeout_seconds(self) -> None:
        # V2 renders may run indefinitely while actual render work is advancing.
        return None

    def _get_progress_timeout_seconds(self) -> dict[str, float]:
        timeouts = {}
        for name, variable, label in (
            ("no_progress_timeout_seconds", self.no_progress_timeout_minutes_var, "No Render Progress"),
            ("startup_timeout_seconds", self.startup_timeout_minutes_var, "Startup / Loading Limit"),
            ("finalization_timeout_seconds", self.finalization_timeout_minutes_var, "Finalization Stall Limit"),
        ):
            minutes = parse_progress_timeout_minutes(variable.get(), label)
            variable.set(f"{minutes:g}")
            timeouts[name] = minutes * 60
        return timeouts

    @staticmethod
    def _progress_timeout_description(timeouts: dict[str, float]) -> str:
        return (
            f"No render progress: {timeouts['no_progress_timeout_seconds'] / 60:g} minutes; "
            f"startup/loading: {timeouts['startup_timeout_seconds'] / 60:g} minutes; "
            f"finalization stall: {timeouts['finalization_timeout_seconds'] / 60:g} minutes. "
            "No total render-duration limit."
        )

    def _start_worker(self, *, require_confirmation: bool = True) -> None:
        if not self._setup_prerequisites_set():
            return
        if not self._startup_update_complete or self._restart_pending:
            self._log(
                "Start Worker ignored: the Render Worker update check has not "
                "completed successfully."
            )
            return
        if self._listener_state.active:
            self._log("Start Worker ignored: the automatic worker is already active.")
            return
        if self._busy:
            self._log("Start Worker ignored: another worker operation is active.")
            return

        try:
            self._save_engine_field()
            override_local_changes = self.override_local_changes_var.get()
            self._registered_queue_worker = RegisteredQueueWorker(
                self.settings_path, self._get_worker_name(),
                dispatcher_client=self._get_dispatcher_client(), progress=self._log,
                override_local_changes=override_local_changes)
            first_project = self._registered_queue_worker.projects[0]
            farm_root = Path(first_project.render_farm_root)
            local_uproject = Path(first_project.local_uproject)
            local_show_file_server_path = farm_root.parent
            configuration = ListenerConfiguration(
                farm_root=farm_root,
                worker_name=self._get_worker_name(),
                unreal_editor_cmd=self._get_unreal_editor_cmd(),
                local_uproject=local_uproject,
                local_show_file_server_path=local_show_file_server_path,
                poll_interval_seconds=self._get_poll_interval_seconds(),
                render_timeout_seconds=self._get_render_timeout_seconds(),
                **self._get_progress_timeout_seconds(),
                dispatcher_client=self._get_dispatcher_client(),
            )
        except Exception as error:
            self._show_input_error(error)
            return

        local_project_message = str(configuration.local_uproject)
        try:
            save_listener_preferences(self.settings_path, worker_name=configuration.worker_name,
                                      poll_interval_seconds=configuration.poll_interval_seconds,
                                      **self._progress_timeout_preferences({
                                          "no_progress_timeout_seconds": configuration.no_progress_timeout_seconds,
                                          "startup_timeout_seconds": configuration.startup_timeout_seconds,
                                          "finalization_timeout_seconds": configuration.finalization_timeout_seconds,
                                      }),
                                      use_cloud_dispatcher=True)
        except (OSError, ValueError) as error:
            self._show_input_error(error)
            return
        coordination_message = "Company V2 SQL service (atomic leases)"
        maximum_idle_poll_interval = max(
            configuration.poll_interval_seconds,
            DEFAULT_MAXIMUM_IDLE_POLL_INTERVAL_SECONDS,
        )
        self._log("Claiming only registered, available shows: " + ", ".join(
            project.project_id for project in self._registered_queue_worker.projects))
        self._log("Each claimed job updates its registered Git project before rendering; failed updates stop the render.")
        self._log(
            "Override Local Changes: " + ("ON — local project changes may be discarded without a backup."
                                         if override_local_changes else "OFF"))

        heartbeat_root = get_default_cloud_spool_root(configuration.worker_name)
        heartbeat = WorkerHeartbeat(
            heartbeat_root,
            configuration.worker_name,
            worker_git_branch=self._worker_git_branch,
            worker_git_commit=self._worker_git_commit,
        )
        try:
            heartbeat.start()
        except WorkerStopRequestedError as error:
            self.status_var.set("Worker stopped by a pending remote request")
            self._log(f"Remote STOP request honored before startup: {error}")
            messagebox.showwarning(
                "Render Worker Stopped Remotely",
                "A pending empty STOP marker was found and consumed. The worker "
                "was not started.",
                parent=self.root,
            )
            return
        except WorkerAlreadyActiveError as error:
            self.status_var.set("Worker name is already active")
            self._log(f"Worker start blocked: {error}")
            messagebox.showerror(
                "Worker Name Already Active",
                str(error),
                parent=self.root,
            )
            return
        except Exception as error:
            self.status_var.set("Could not publish worker heartbeat")
            self._log(
                "Worker start blocked by heartbeat error: "
                f"{type(error).__name__}: {error}"
            )
            messagebox.showerror(
                "Render Worker Heartbeat Failed",
                str(error),
                parent=self.root,
            )
            return

        if not self._listener_state.start():
            heartbeat.stop()
            self._log("Start Worker ignored: the automatic worker is already active.")
            return

        self._worker_heartbeat = heartbeat
        self._stop_requested_remotely = False
        self._disk_space_stop_reason = None
        self._render_blocked_reason = None
        self._listener_configuration = configuration
        self._listener_empty_checks = 0
        self._remember_farm_root(configuration.farm_root)
        self._remember_unreal_editor_cmd(configuration.unreal_editor_cmd)
        self._remember_local_uproject(configuration.local_uproject)
        self._remember_poll_interval(configuration.poll_interval_seconds)
        self._cancel_listener_countdown()
        self._refresh_control_states()
        self._set_worker_stage(WorkerStage.WAITING)
        self.status_var.set("Automatic worker started — checking for jobs")
        self._log(
            "Automatic worker started. Adaptive idle polling: "
            f"{configuration.poll_interval_seconds} seconds initially, doubling "
            f"to {maximum_idle_poll_interval} seconds with timing jitter."
        )
        self._log(self._progress_timeout_description({
            "no_progress_timeout_seconds": configuration.no_progress_timeout_seconds,
            "startup_timeout_seconds": configuration.startup_timeout_seconds,
            "finalization_timeout_seconds": configuration.finalization_timeout_seconds,
        }))
        self._log(f"Local Unreal project: {local_project_message}")
        self._log(
            "Worker-local show root derived from Render Farm folder: "
            f"{configuration.local_show_file_server_path}"
        )
        self._log(f"Job coordination: {coordination_message}")
        if configuration.dispatcher_client is not None:
            self._log(f"Worker-local D1 job spool: {heartbeat_root}")
        self._start_schedule_agent()
        self._schedule_listener_check_now()
        if self._automatic_updates_enabled:
            self._schedule_periodic_update_check()

    def _stop_worker(self) -> None:
        if self._registered_render_active:
            self._registered_render_cancel.set()
            self.status_var.set("Stopping local render…")
            self.stop_worker_button.configure(state="disabled")
        else:
            self._request_worker_stop(remotely=False)

    def _render_registered_job(self) -> None:
        if not self._setup_prerequisites_set():
            return
        if self._busy:
            return
        if self.project_list.dialog is not None and self.project_list.dialog.winfo_exists():
            self.project_list.dialog.lift()
            return
        selected = self.project_list.tree.selection()
        if not selected:
            messagebox.showinfo("Select a project", "Select a registered project in the list first.", parent=self.root)
            return
        path = filedialog.askopenfilename(parent=self.root, title="Choose the shot's job.json",
                                          initialdir=str(self.settings_path.parent),
                                          filetypes=[("Render job", "*.json")])
        if not path:
            return
        try:
            self._save_engine_field()
            timeout = self._get_render_timeout_seconds()
            timeouts = self._get_progress_timeout_seconds()
            self._save_worker_preferences()
            override_local_changes = self.override_local_changes_var.get()
        except (OSError, ValueError) as error:
            self._show_input_error(error)
            return
        self._registered_render_cancel.clear()
        self._registered_render_active = True
        self.current_job_var.set(f"{selected[0]} — {Path(path).name}")
        self._set_worker_stage(WorkerStage.RENDERING)
        self._run_background(
            "Registered local render",
            lambda: render_registered_job(self.settings_path, selected[0], Path(path),
                                           timeout_seconds=timeout, progress=self._log,
                                           **timeouts,
                                           cancelled=self._registered_render_cancel.is_set,
                                           override_local_changes=override_local_changes),
            self._registered_render_finished,
            on_error=self._registered_render_failed,
        )

    def _registered_render_finished(self, result) -> None:
        self._registered_render_active = False
        self.status_var.set("Render complete" if result["success"] else result.get("reason", "Render failed"))
        if result.get("render", {}).get("process_still_running"):
            self._render_blocked_reason = (
                "Worker blocked: Unreal could not be stopped. Close Unreal or reboot this machine before restarting."
            )
            self.status_var.set(self._render_blocked_reason)
            self._log(self._render_blocked_reason)
        self._log(f"{'SUCCESS' if result['success'] else 'FAILED'}: {result.get('reason', '')}")
        self._log(f"Run folder: {result['run_root']}")
        self._clear_current_job()
        self._refresh_control_states()
        if self._close_after_registered_render:
            self.root.after_idle(self._on_close)

    def _registered_render_failed(self, error) -> None:
        self._registered_render_active = False
        self.status_var.set(f"Local render stopped: {error}")
        self._refresh_control_states()
        if self._close_after_registered_render:
            self.root.after_idle(self._on_close)
        else:
            messagebox.showerror("Local render", str(error), parent=self.root)

    def _request_worker_stop(self, *, remotely: bool) -> None:
        if not self._listener_state.active:
            if not remotely:
                self._log("Stop Worker ignored: the automatic worker is not active.")
            return

        self._stop_requested_remotely = remotely
        self._stop_schedule_agent()
        if self._worker_heartbeat is not None:
            self._worker_heartbeat.request_stop()
        action = self._listener_state.request_stop()
        self._cancel_listener_countdown()
        if getattr(self, "_periodic_update_after_id", None) is not None:
            self._cancel_periodic_update_check()
        if getattr(self, "_automatic_start_after_id", None) is not None:
            self.root.after_cancel(self._automatic_start_after_id)
            self._automatic_start_after_id = None
        self._refresh_control_states()
        if action is ListenerAction.FINISH_CURRENT:
            self.status_var.set(
                ("Remote stop requested" if remotely else "Stop requested")
                + " — interrupting the render or finishing the queue check"
            )
            self._log(
                ("Remote STOP marker detected. " if remotely else "Stop requested. ")
                + "No new job will be claimed; an active Unreal render will be "
                "interrupted and requeued."
            )
            return

        self._finish_listener_stopped()

    def _schedule_listener_check_now(self) -> None:
        self._cancel_listener_countdown()
        if not self._listener_state.active:
            return
        self._listener_after_id = self.root.after(
            0,
            self._run_listener_job_check,
        )

    def _run_listener_job_check(self) -> None:
        self._listener_after_id = None
        configuration = self._listener_configuration
        if configuration is None or not self._listener_state.begin_job_check():
            if not self._listener_state.active:
                self._finish_listener_stopped()
            return

        heartbeat = self._worker_heartbeat

        def stop_requested() -> bool:
            return self._listener_state.stop_requested or (
                heartbeat is not None and heartbeat.poll_remote_stop()
            )

        started = self._run_background(
            label="Automatic worker job check",
            work=lambda: self._registered_queue_worker.run_next(
                stage_callback=self._stage_queue.put,
                render_timeout_seconds=configuration.render_timeout_seconds,
                no_progress_timeout_seconds=configuration.no_progress_timeout_seconds,
                startup_timeout_seconds=configuration.startup_timeout_seconds,
                finalization_timeout_seconds=configuration.finalization_timeout_seconds,
                stopped=stop_requested,
                job_callback=self._job_queue.put,
            ),
            on_success=self._listener_job_check_finished,
            on_error=self._listener_job_check_errored,
        )
        if not started:
            action = self._listener_state.finish_job_check_with_error()
            if action is ListenerAction.STOPPED:
                self._finish_listener_stopped()
            else:
                self._schedule_listener_wait()

    def _listener_job_check_finished(self, result: WorkerResult | None) -> None:
        if result is not None and result.status == "blocked":
            self._render_blocked_reason = (
                "Worker blocked: Unreal could not be stopped. Close Unreal or reboot this machine before restarting."
            )
            self._job_processed(result)
            self._log(self._render_blocked_reason)
            self._listener_state.request_stop()
            self._listener_state.finish_job_check(job_was_available=True)
            self._finish_listener_stopped()
            return
        if result is not None and is_disk_space_error(result.reason):
            self._stop_for_disk_space(result.reason, job_check_finished=True)
            return
        if result is not None and result.status == "stopped":
            self._stop_requested_remotely = True
            self._listener_state.request_stop()
        if result is not None:
            self._listener_empty_checks = 0
        action = self._listener_state.finish_job_check(
            job_was_available=result is not None
        )
        self._job_processed(result)

        if action is ListenerAction.STOPPED:
            self._finish_listener_stopped()
        elif action is ListenerAction.CHECK_NOW:
            self._log("Automatic worker checking immediately for another job.")
            self._schedule_listener_check_now()
        else:
            self._schedule_listener_wait()

    def _listener_job_check_errored(self, error: Exception) -> None:
        if is_disk_space_error(error):
            self._stop_for_disk_space(error, job_check_finished=True)
            return
        action = self._listener_state.finish_job_check_with_error()
        if action is ListenerAction.STOPPED:
            self._finish_listener_stopped()
            return
        self._log("Automatic worker will continue listening after the error.")
        self._schedule_listener_wait()

    def _stop_for_disk_space(self, error: Exception | str, *, job_check_finished=False) -> None:
        self._stop_schedule_agent()
        self._disk_space_stop_reason = "Worker stopped: free disk space, then Start Worker to resume."
        self._log(f"Disk-space failure: {error}. Automatic retries are disabled until you restart the worker.")
        # Cancellation is in memory: a full control disk must not block stopping.
        action = self._listener_state.request_stop()
        self._cancel_listener_countdown()
        if getattr(self, "_periodic_update_after_id", None) is not None:
            self._cancel_periodic_update_check()
        if getattr(self, "_automatic_start_after_id", None) is not None:
            self.root.after_cancel(self._automatic_start_after_id)
            self._automatic_start_after_id = None
        if self._worker_heartbeat is not None:
            self._worker_heartbeat.request_stop()
        if job_check_finished:
            self._listener_state.finish_job_check_with_error()
            self._finish_listener_stopped()
        elif action is ListenerAction.STOPPED:
            self._finish_listener_stopped()
        else:
            self.status_var.set("Disk space exhausted — stopping the current operation")
            self._refresh_control_states()

    def _schedule_listener_wait(self) -> None:
        configuration = self._listener_configuration
        if configuration is None or not self._listener_state.active:
            return
        self._cancel_listener_countdown()
        self._listener_seconds_remaining = adaptive_poll_interval_seconds(
            configuration.poll_interval_seconds,
            self._listener_empty_checks,
        )
        self._listener_empty_checks += 1
        self._set_worker_stage(WorkerStage.WAITING)
        self._listener_countdown_tick()

    def _listener_countdown_tick(self) -> None:
        self._listener_after_id = None
        if not self._listener_state.active:
            return
        if self._listener_state.stop_requested:
            self._finish_listener_stopped()
            return
        if self._listener_seconds_remaining <= 0:
            self._schedule_listener_check_now()
            return

        self.status_var.set(waiting_status(self._listener_seconds_remaining))
        self._listener_seconds_remaining -= 1
        self._listener_after_id = self.root.after(
            1_000,
            self._listener_countdown_tick,
        )

    def _cancel_listener_countdown(self) -> None:
        if self._listener_after_id is not None:
            self.root.after_cancel(self._listener_after_id)
            self._listener_after_id = None

    def _finish_listener_stopped(self) -> None:
        self._stop_schedule_agent()
        stopped_remotely = self._stop_requested_remotely
        self._cancel_listener_countdown()
        self._cancel_periodic_update_check()
        self._listener_configuration = None
        self._listener_empty_checks = 0
        self._listener_state.active = False
        self._listener_state.stop_requested = False
        self._listener_state.job_running = False
        self._stop_worker_heartbeat()
        self._set_worker_stage(WorkerStage.STOPPED)
        self._clear_current_job()
        self.status_var.set(
            getattr(self, "_render_blocked_reason", None)
            or getattr(self, "_disk_space_stop_reason", None)
            or ("Worker stopped remotely" if stopped_remotely else "Worker stopped")
        )
        self._refresh_control_states()
        self._log(
            "Automatic worker stopped by remote request."
            if stopped_remotely
            else "Automatic worker stopped."
        )
        self._stop_requested_remotely = False

    def _start_schedule_agent(self) -> None:
        """Separate process so GPU rendering cannot delay due group submission."""
        if getattr(self, "_schedule_agent", None) is not None:
            return
        configuration = self._listener_configuration
        if configuration is None or not self._listener_state.active or self._listener_state.stop_requested:
            return
        agent = ScheduledRenderAgent(self.settings_path, configuration.worker_name,
                                     progress=self._log_queue.put)
        self._schedule_agent = agent
        def start():
            try:
                if (getattr(self, "_schedule_agent", None) is agent
                        and self._listener_state.active and not self._listener_state.stop_requested
                        and not self._closing and not self._restart_pending):
                    agent.start()
                    if (getattr(self, "_schedule_agent", None) is not agent
                            or self._listener_state.stop_requested or self._closing):
                        agent.stop()
            except Exception as error:
                self._log_queue.put(f"[Schedule] Companion unavailable: {error}")
        Thread(target=start, name="schedule-start", daemon=True).start()

    def _stop_schedule_agent(self):
        agent = getattr(self, "_schedule_agent", None)
        self._schedule_agent = None
        if agent is not None:
            agent.stop()
        return agent

    def _stop_worker_heartbeat(self) -> None:
        heartbeat = self._worker_heartbeat
        self._worker_heartbeat = None
        if heartbeat is not None:
            heartbeat.stop(remove_files=True)

    def _render_one_job_with_unreal(self) -> None:
        if not self._startup_update_complete or self._restart_pending:
            self._log(
                "Render One Job ignored: the Render Worker update check has not "
                "completed successfully."
            )
            return
        try:
            farm_root = self._get_farm_root()
            worker_name = self._get_worker_name()
            unreal_editor_cmd = self._get_unreal_editor_cmd()
            local_uproject = self._get_local_uproject()
            render_timeout_seconds = self._get_render_timeout_seconds()
            timeouts = self._get_progress_timeout_seconds()
            local_show_file_server_path = (
                self._get_derived_show_file_server_path(farm_root)
            )
            dispatcher_client = self._get_dispatcher_client()
        except Exception as error:
            self._show_input_error(error)
            return

        local_project_message = str(local_uproject)
        confirmed = messagebox.askyesno(
            "Render One Farm Job with Unreal",
            "This will claim the next queued job and launch a real Unreal render.\n\n"
            "Before claiming the job, the worker requires a clean Git checkout "
            "and pulls the latest upstream branch using git pull --ff-only.\n\n"
            + self._progress_timeout_description(timeouts) + "\n\n"
            f"Local Unreal project:\n{local_project_message}\n\n"
            "Show path derived from Render Farm folder:\n"
            f"{local_show_file_server_path}\n\n"
            "Job coordination: "
            + (
                "Cloudflare D1 Dispatcher (atomic leases)\n\n"
                if dispatcher_client is not None
                else "Legacy filesystem queue\n\n"
            )
            + "Continue?",
            parent=self.root,
        )
        if not confirmed:
            self._log("Real Unreal render cancelled before claiming a job.")
            return

        self._remember_farm_root(farm_root)
        self._remember_unreal_editor_cmd(unreal_editor_cmd)
        self._remember_local_uproject(local_uproject)
        self._save_worker_preferences()
        self._run_background(
            label="Render one job with Unreal",
            work=lambda: run_once(
                farm_root=farm_root,
                worker_name=worker_name,
                simulate_success=False,
                minimum_stage_seconds=DEFAULT_MINIMUM_STAGE_SECONDS,
                stage_callback=self._stage_queue.put,
                render_with_unreal=True,
                unreal_editor_cmd=unreal_editor_cmd,
                local_uproject=local_uproject,
                render_timeout_seconds=render_timeout_seconds,
                **timeouts,
                job_callback=self._job_queue.put,
                dispatcher_client=dispatcher_client,
                dispatcher_app_version="render-worker-gui",
                dispatcher_capabilities={
                    "git_branch": self._worker_git_branch,
                    "git_commit": self._worker_git_commit,
                },
            ),
            on_success=self._job_processed,
        )

    def _job_processed(self, result: WorkerResult | None) -> None:
        if result is None:
            self._log("No queued job was available.")
            self._clear_current_job()
            return
        if result.status == "stopped":
            self._log(result.reason)
            self._clear_current_job()
            return
        self._log(f"Job finished with status: {result.status.upper()}")
        self._log(f"Final job folder: {result.final_folder}")
        self._log(f"Reason: {result.reason}")
        self._clear_current_job()

    def _run_background(
        self,
        label: str,
        work: Callable[[], Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[Exception], None] | None = None,
    ) -> bool:
        if self._busy:
            self._log("Another worker operation is already running.")
            return False

        self._set_busy(True, label)
        self._log(f"{label} started...")

        def perform_work() -> None:
            try:
                result = work()
            except Exception as error:
                completion = BackgroundCompletion(
                    label=label,
                    on_success=on_success,
                    on_error=on_error,
                    error=error,
                )
            else:
                completion = BackgroundCompletion(
                    label=label,
                    on_success=on_success,
                    on_error=on_error,
                    result=result,
                )
            self._completion_queue.put(completion)

        Thread(
            target=perform_work,
            name="RenderWorkerUiTask",
            daemon=True,
        ).start()
        return True

    def _schedule_queue_poll(self) -> None:
        self._poll_after_id = self.root.after(100, self._poll_queues)

    def _poll_queues(self) -> None:
        if self._closing:
            return

        while True:
            try:
                message = self._log_queue.get_nowait()
            except Empty:
                break
            self._append_log_line(message)

        while True:
            try:
                stage = self._stage_queue.get_nowait()
            except Empty:
                break
            self._set_worker_stage(stage)

        while True:
            try:
                job = self._job_queue.get_nowait()
            except Empty:
                break
            self.current_job_var.set(format_job_activity(job))
            if self._worker_heartbeat is not None:
                self._worker_heartbeat.update_activity(
                    HEARTBEAT_STATUS_BY_STAGE[self._active_stage],
                    job,
                )

        while True:
            try:
                completion = self._completion_queue.get_nowait()
            except Empty:
                break
            self._handle_background_completion(completion)

        self._poll_worker_heartbeat()
        self._schedule_queue_poll()

    def _poll_worker_heartbeat(self) -> None:
        heartbeat = self._worker_heartbeat
        if heartbeat is None:
            return
        for error in heartbeat.pop_errors():
            self._log(
                "Worker heartbeat warning: "
                f"{type(error).__name__}: {error}"
            )
            if is_disk_space_error(error) and self._listener_state.active:
                self._stop_for_disk_space(error)
                return
        if (
            heartbeat.remote_stop_event.is_set()
            and self._listener_state.active
            and not self._listener_state.stop_requested
        ):
            self._request_worker_stop(remotely=True)

    def _handle_background_completion(
        self,
        completion: BackgroundCompletion,
    ) -> None:
        self._set_busy(False, "Ready")
        if completion.error is not None:
            self._set_idle_or_stopped_stage()
            self._clear_current_job()
            self._log(
                f"ERROR during {completion.label}: "
                f"{type(completion.error).__name__}: {completion.error}"
            )
            if completion.on_error is not None:
                completion.on_error(completion.error)
                return
            messagebox.showerror(
                "Render Worker Error",
                str(completion.error),
                parent=self.root,
            )
            return

        completion.on_success(completion.result)
        self._log(f"{completion.label} finished.")
        self._set_idle_or_stopped_stage()

    def _set_busy(self, busy: bool, status: str) -> None:
        self._busy = busy
        self.status_var.set(status)
        self._refresh_control_states()

    def _setup_prerequisites_set(self) -> bool:
        return bool(self.project_list.dropbox_root.get().strip() and self.unreal_editor_cmd_var.get().strip())

    def _refresh_control_states(self) -> None:
        update_gate_locked = (
            not self._startup_update_complete or self._restart_pending
        )
        operation_locked = (
            update_gate_locked or self._busy or self._listener_state.active or self._registered_render_active
        )
        root_is_set = bool(self.project_list.dropbox_root.get().strip())
        engine_is_set = bool(self.unreal_editor_cmd_var.get().strip())
        self._set_setup_visibility(root_is_set, engine_is_set)
        configuration_locked = operation_locked or not (root_is_set and engine_is_set)
        prerequisite_state = "disabled" if operation_locked or not root_is_set else "normal"
        button_state = "disabled" if configuration_locked else "normal"
        entry_state = "disabled" if configuration_locked else "normal"
        self.start_worker_button.configure(state=button_state)
        self.stop_worker_button.configure(
            state=(
                "normal"
                if (
                    self._listener_state.active
                    and not self._listener_state.stop_requested
                )
                else "disabled"
            )
        )
        self.worker_name_entry.configure(state=prerequisite_state)
        self.poll_interval_spinbox.configure(state=entry_state)
        for control in (self.no_progress_timeout_spinbox, self.startup_timeout_spinbox,
                        self.finalization_timeout_spinbox):
            control.configure(state=entry_state)
        self.override_local_changes_checkbox.configure(state=entry_state)
        self.unreal_editor_cmd_entry.configure(state=prerequisite_state)
        self.unreal_editor_cmd_browse_button.configure(state=prerequisite_state)
        self.unreal_editor_cmd_scan_button.configure(state=prerequisite_state)
        self.check_setup_button.configure(state=button_state)
        self.clear_log_button.configure(state="normal" if root_is_set and engine_is_set else "disabled")

        self.render_one_button.configure(state=button_state)
        self.project_list.set_editing_enabled(not operation_locked, projects_available=engine_is_set)
        if not root_is_set:
            self.status_var.set("First, choose the Dropbox project root using Browse.")
        elif not engine_is_set:
            self.status_var.set("Next, use Scan or Browse to choose UnrealEditor-Cmd.exe, or enter its path.")
        elif self.status_var.get() in ("First, choose the Dropbox project root using Browse.",
                                       "Next, use Scan or Browse to choose UnrealEditor-Cmd.exe, or enter its path."):
            self.status_var.set("Add your local projects, then Check Setup.")
        can_stop = ((self._registered_render_active and not self._registered_render_cancel.is_set())
                    or (self._listener_state.active and not self._listener_state.stop_requested))
        self.stop_worker_button.configure(state="normal" if can_stop else "disabled")

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _log(self, message: str) -> None:
        timestamp = datetime.now().astimezone().strftime("%H:%M:%S")
        self._append_log_line(f"[{timestamp}] {message}")

    def _append_log_line(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _show_input_error(self, error: Exception) -> None:
        self._log(f"INPUT ERROR: {error}")
        messagebox.showerror(
            "Render Worker Setup",
            str(error),
            parent=self.root,
        )

    def _remember_farm_root(self, farm_root: Path) -> None:
        pass  # Layout review does not overwrite V1 settings.

    def _remember_unreal_editor_cmd(self, unreal_editor_cmd: str | Path) -> None:
        try:
            save_unreal_editor_preference(unreal_editor_cmd, self.settings_path)
        except (OSError, ValueError) as error:
            self._log(f"WARNING: Could not save UnrealEditor-Cmd.exe: {error}")
            self.status_var.set("Could not save engine selection — see log")

    def _save_engine_field(self, event=None) -> None:
        self._remember_unreal_editor_cmd(self.unreal_editor_cmd_var.get().strip())

    def _remember_local_uproject(
        self,
        local_uproject: Path | None,
    ) -> None:
        pass  # Layout review does not overwrite V1 settings.

    def _remember_poll_interval(self, poll_interval_seconds: int) -> None:
        pass  # Layout review does not overwrite V1 settings.

    def _remember_render_timeout(self, render_timeout_hours: float) -> None:
        pass  # Layout review does not overwrite V1 settings.

    def _load_animation_assets(self) -> None:
        if self._animation_after_id is not None:
            self.root.after_cancel(self._animation_after_id)
            self._animation_after_id = None

        self._animation_frames = {}
        errors: list[str] = []

        for stage, sprite_path in get_stage_sprite_paths(
            DEFAULT_ANIMATION_SPRITE_FOLDER
        ).items():
            try:
                sheet_info = inspect_sprite_sheet(sprite_path)
                sheet_image = tk.PhotoImage(file=str(sprite_path))
                frames: list[tk.PhotoImage] = []
                for frame_index in range(sheet_info.frame_count):
                    source_x = frame_index * SPRITE_FRAME_SIZE
                    frame = tk.PhotoImage(
                        width=SPRITE_FRAME_SIZE,
                        height=SPRITE_FRAME_SIZE,
                    )
                    frame.tk.call(
                        str(frame),
                        "copy",
                        str(sheet_image),
                        "-from",
                        source_x,
                        0,
                        source_x + SPRITE_FRAME_SIZE,
                        SPRITE_FRAME_SIZE,
                        "-to",
                        0,
                        0,
                    )
                    frames.append(
                        frame.zoom(SPRITE_DISPLAY_SCALE, SPRITE_DISPLAY_SCALE)
                    )
                self._animation_frames[stage] = frames
            except Exception as error:
                errors.append(f"{sprite_path.name}: {error}")

        if errors:
            for error_message in errors:
                self._log(f"ANIMATION WARNING: {error_message}")
        else:
            frame_summary = ", ".join(
                f"{stage.value}={len(frames)}"
                for stage, frames in self._animation_frames.items()
            )
            self._log(f"Loaded animation frames: {frame_summary}")

        self._set_worker_stage(self._active_stage)

    def _clear_current_job(self) -> None:
        self.current_job_var.set(NO_ACTIVE_JOB_TEXT)
        if self._worker_heartbeat is not None:
            self._worker_heartbeat.clear_current_job()

    def _set_idle_or_stopped_stage(self) -> None:
        stage = (
            WorkerStage.WAITING
            if self._listener_state.active
            else WorkerStage.STOPPED
        )
        if self._active_stage is not stage:
            self._set_worker_stage(stage)

    def _set_worker_stage(self, stage: WorkerStage) -> None:
        self._active_stage = stage
        self.current_stage_var.set(WORKER_STAGE_LABELS[stage])
        if self._worker_heartbeat is not None:
            self._worker_heartbeat.update_activity(
                HEARTBEAT_STATUS_BY_STAGE[stage]
            )
        self._animation_frame_index = 0
        if self._animation_after_id is not None:
            self.root.after_cancel(self._animation_after_id)
            self._animation_after_id = None
        self._show_next_animation_frame()

    def _show_next_animation_frame(self) -> None:
        frames = self._animation_frames.get(self._active_stage, [])
        if not frames:
            self.animation_image_label.configure(
                image="",
                text="Animation unavailable",
            )
            return

        frame_index = min(self._animation_frame_index, len(frames) - 1)
        frame = frames[frame_index]
        self.animation_image_label.configure(image=frame, text="")

        if (
            self._active_stage is WorkerStage.STOPPED
            and frame_index == len(frames) - 1
        ):
            self._animation_after_id = None
            return

        self._animation_frame_index = (frame_index + 1) % len(frames)
        self._animation_after_id = self.root.after(
            SPRITE_FRAME_INTERVAL_MS,
            self._show_next_animation_frame,
        )

    def _on_close(self) -> None:
        try:
            self._save_worker_preferences()
        except (OSError, ValueError) as error:
            self._show_input_error(error)
            return
        self._save_engine_field()
        if self._registered_render_active:
            self._close_after_registered_render = True
            self._stop_worker()
            return
        if self._listener_state.active:
            self._stop_schedule_agent()
            if self._worker_heartbeat is not None:
                self._worker_heartbeat.request_stop()
            action = self._listener_state.request_stop()
            self._cancel_listener_countdown()
            self._refresh_control_states()
            if action is ListenerAction.FINISH_CURRENT:
                self.status_var.set(
                    "Stop requested — interrupting the render or finishing the "
                    "queue check"
                )
                messagebox.showwarning(
                    "Render Worker Stopping",
                    "Stop has been requested. The window will remain open until "
                    "the active render is interrupted or the queue check finishes.",
                    parent=self.root,
                )
                return
            self._listener_configuration = None

        if self._busy:
            messagebox.showwarning(
                "Render Worker Busy",
                "Wait for the current filesystem operation to finish before closing.",
                parent=self.root,
            )
            return

        self._shutdown_application(0)

    def _shutdown_application(self, exit_code: int) -> None:
        if self._closing:
            return

        self._closing = True
        self._exit_code = exit_code
        self._stop_schedule_agent()
        self._stop_worker_heartbeat()
        if self._poll_after_id is not None:
            self.root.after_cancel(self._poll_after_id)
            self._poll_after_id = None
        if self._startup_update_after_id is not None:
            self.root.after_cancel(self._startup_update_after_id)
            self._startup_update_after_id = None
        if self._automatic_start_after_id is not None:
            self.root.after_cancel(self._automatic_start_after_id)
            self._automatic_start_after_id = None
        self._cancel_periodic_update_check()
        if self._restart_after_id is not None:
            self.root.after_cancel(self._restart_after_id)
            self._restart_after_id = None
        if self._animation_after_id is not None:
            self.root.after_cancel(self._animation_after_id)
            self._animation_after_id = None
        self._cancel_listener_countdown()
        WORKER_LOGGER.removeHandler(self._worker_log_handler)
        self.root.destroy()


def main() -> int:
    app = RenderWorkerV2App()
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
