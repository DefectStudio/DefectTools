from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any, Callable, Iterable

from portable_pipe_tools.render_farm.auto_refresh_worker import (
    AutoRefreshResult,
    AutoRefreshWorker,
)
from portable_pipe_tools.render_farm.auto_refresh_interval import (
    AUTO_REFRESH_INTERVAL_LABELS,
    format_auto_refresh_interval,
    parse_auto_refresh_interval,
)
from portable_pipe_tools.render_farm.delete_render_jobs import (
    delete_render_jobs_with_dispatcher,
)
from portable_pipe_tools.render_farm.cloud_dispatch import (
    DispatcherClient,
    load_dispatcher_connection,
)
from portable_pipe_tools.render_farm.cloud_manager import (
    format_cloud_render_progress,
    get_cloud_render_jobs,
    get_cloud_render_workers,
    get_worker_gpus,
    hydrate_cloud_render_job,
)
from portable_pipe_tools.render_farm.get_all_render_jobs import (
    get_all_render_jobs,
)
from portable_pipe_tools.render_farm.get_render_log import get_render_log
from portable_pipe_tools.render_farm.group_rerender import (
    GroupRerenderPlan,
    GroupRerenderResult,
    prepare_group_next_version_rerender,
    submit_group_next_version_rerender,
)
from portable_pipe_tools.render_farm.job_groups import (
    JobGroup,
    create_job_group,
    dissolve_job_group,
    get_job_groups,
    remove_jobs_from_groups,
    rename_job_group,
)
from portable_pipe_tools.render_farm.get_render_job_details import (
    get_render_job_details,
)
from portable_pipe_tools.render_farm.manager_settings import (
    get_default_manager_settings_path,
    load_saved_auto_refresh_enabled,
    load_saved_auto_refresh_interval_minutes,
    load_saved_dropbox_folder,
    load_saved_open_job_groups,
    save_auto_refresh_enabled,
    save_auto_refresh_interval_minutes,
    save_dropbox_folder,
    save_open_job_groups,
)
from portable_pipe_tools.render_farm.manage_render_jobs import (
    clear_render_job_blacklist,
    control_cloud_render_job,
    recover_stalled_render_job,
    resubmit_failed_render_job,
)
from portable_pipe_tools.render_farm.queue import (
    BLACKLISTED_WORKERS_FIELD,
    CLOUD_DISPATCHER_COORDINATION,
    DISPATCHER_COORDINATION_FIELD,
    IS_RENDERING_FOLDER,
    RENDER_FAILED_FOLDER,
)
from portable_pipe_tools.render_farm.render_job import RenderJob
from portable_pipe_tools.render_farm.rerender import (
    RerenderPlan,
    prepare_next_version_rerender,
    submit_next_version_rerender,
)
from portable_pipe_tools.render_farm.render_time import format_render_time
from portable_pipe_tools.render_farm.schedules import (
    RenderSchedule, ScheduleRun, enroll_group_schedule, format_pacific_timestamp,
    format_schedule_weekdays, get_schedule_runs, get_schedules, remove_schedule,
    set_schedule_enabled, submit_schedule, validate_schedule_time,
    validate_schedule_weekdays,
)
from portable_pipe_tools.render_farm.sort_render_jobs import (
    default_sort_descending,
    sort_render_jobs,
)
from portable_pipe_tools.render_farm.workers import (
    WorkerRecord,
    create_worker_stop_request,
    list_render_workers,
)
from portable_pipe_tools.apps.farm_render_manager_icon import (
    apply_farm_render_manager_icon,
    configure_windows_app_identity,
)
from portable_pipe_tools.render_farm.dropbox_projects import list_dropbox_projects


WINDOW_BACKGROUND = "#252629"
PANEL_BACKGROUND = "#2d2f32"
PANEL_HEADER = "#3b3d40"
TOOLBAR_BACKGROUND = "#333538"
BORDER_COLOR = "#161719"
TEXT_COLOR = "#d8dadd"
MUTED_TEXT = "#a5a9ae"
SELECTION_COLOR = "#315f7a"


@dataclass(frozen=True)
class ListColumn:
    key: str
    heading: str
    width: int
    anchor: str = "w"
    stretch: bool = False


# The column definitions are intentionally centralized. The real queue schema can
# replace or extend them without requiring layout changes.
JOB_COLUMNS = (
    ListColumn("job_name", "Job Name", 125),
    ListColumn("worker", "Worker", 94),
    ListColumn("user", "User", 68),
    ListColumn("status", "Status", 71),
    ListColumn("render_time", "Render Time", 85, anchor="center"),
    ListColumn("errors", "Errors", 41, anchor="center"),
    ListColumn("progress", "Render Progress", 145, anchor="center"),
    ListColumn("submitted", "Submitted", 135),
    ListColumn("completed", "Completed", 135),
)

WORKER_COLUMNS = (
    ListColumn("worker_name", "Worker", 145, stretch=True),
    ListColumn("gpu", "GPU / VRAM", 185),
    ListColumn("project", "Project", 100),
    ListColumn("status", "Status", 135),
    ListColumn("current_job", "Current Job", 170),
    ListColumn("last_seen", "Last Seen", 85),
    ListColumn("commit", "Commit", 90),
)

PROJECT_CHOICES = ("All Projects",)
JobSelectionKey = tuple[str, str]
WorkerSelectionKey = tuple[str, str, str]
JOBS_VIEW = "jobs"
WORKERS_VIEW = "workers"
SCHEDULES_VIEW = "schedules"
SCHEDULE_COLUMNS = (
    ListColumn("group", "Render Group", 190, stretch=True),
    ListColumn("status", "Schedule / Status", 105),
    ListColumn("time", "Time (Pacific)", 95),
    ListColumn("days", "Days", 170),
    ListColumn("next", "Next Submission (Pacific)", 175),
    ListColumn("last", "Last Rendered (Pacific)", 175),
)
PACIFIC_STANDARD_TIME = timezone(timedelta(hours=-8), name="PST")
PACIFIC_DAYLIGHT_TIME = timezone(timedelta(hours=-7), name="PDT")
RENDER_TIME_REFRESH_MILLISECONDS = 1_000


def _nth_sunday(year: int, month: int, occurrence: int) -> int:
    first_weekday = datetime(year, month, 1).weekday()
    first_sunday = 1 + ((6 - first_weekday) % 7)
    return first_sunday + (occurrence - 1) * 7


def _pacific_timezone_for(utc_value: datetime) -> timezone:
    year = utc_value.year
    daylight_start_utc = datetime(
        year,
        3,
        _nth_sunday(year, 3, 2),
        10,
        tzinfo=timezone.utc,
    )
    daylight_end_utc = datetime(
        year,
        11,
        _nth_sunday(year, 11, 1),
        9,
        tzinfo=timezone.utc,
    )
    if daylight_start_utc <= utc_value < daylight_end_utc:
        return PACIFIC_DAYLIGHT_TIME
    return PACIFIC_STANDARD_TIME


def format_submitted_pacific(value: str) -> str:
    raw_value = str(value or "").strip()
    if not raw_value:
        return ""

    normalized_value = raw_value
    if normalized_value.upper().endswith("Z"):
        normalized_value = normalized_value[:-1] + "+00:00"
    try:
        submitted = datetime.fromisoformat(normalized_value)
    except ValueError:
        return raw_value

    if submitted.tzinfo is None:
        submitted = submitted.replace(tzinfo=timezone.utc)
    submitted_utc = submitted.astimezone(timezone.utc)
    submitted_pacific = submitted_utc.astimezone(
        _pacific_timezone_for(submitted_utc)
    )
    return submitted_pacific.strftime("%Y-%m-%d  |  %H:%M")


def _format_gpu_summary(gpus: list[tuple[str, int]]) -> str:
    if not gpus:
        return "—"
    model, vram_mib = gpus[0]
    short_model = model.removeprefix("NVIDIA GeForce ")
    if vram_mib < 1024:
        memory = f"{vram_mib} MiB"
    else:
        vram_gib = f"{vram_mib / 1024:.1f}".removesuffix(".0")
        memory = f"{vram_gib} GiB"
    additional = f" (+{len(gpus) - 1})" if len(gpus) > 1 else ""
    return f"{short_model} · {memory}{additional}"


class FarmRenderManagerApp:
    """Deadline-inspired UI for monitoring render jobs and their details."""

    def __init__(
        self,
        settings_path: Path | None = None,
        prompt_on_startup: bool = True,
    ) -> None:
        configure_windows_app_identity()
        self.root = tk.Tk()
        self.root.title("Farm Render Manager V2")
        self.root.geometry("1280x800")
        self.root.minsize(960, 620)
        self._app_icon_image = apply_farm_render_manager_icon(self.root)

        self.settings_path = settings_path or get_default_manager_settings_path()
        try:
            dispatcher_connection = load_dispatcher_connection("manager")
        except Exception:
            dispatcher_connection = None
        self.dispatcher_client = (
            DispatcherClient(dispatcher_connection)
            if dispatcher_connection is not None
            else None
        )
        if self.dispatcher_client is not None:
            self.dispatcher_read_client = self.dispatcher_client
        else:
            try:
                dispatcher_read_connection = load_dispatcher_connection("worker")
            except Exception:
                dispatcher_read_connection = None
            self.dispatcher_read_client = (
                DispatcherClient(dispatcher_read_connection)
                if dispatcher_read_connection is not None
                else None
            )
            if self.dispatcher_read_client is None:
                try:
                    dispatcher_read_connection = load_dispatcher_connection("viewer")
                except Exception:
                    dispatcher_read_connection = None
                self.dispatcher_read_client = (
                    DispatcherClient(dispatcher_read_connection)
                    if dispatcher_read_connection is not None
                    else None
                )
        self.project_var = tk.StringVar(value=PROJECT_CHOICES[0])
        self.auto_refresh_var = tk.BooleanVar(
            value=load_saved_auto_refresh_enabled(self.settings_path)
        )
        refresh_interval_minutes = load_saved_auto_refresh_interval_minutes(
            self.settings_path
        )
        self.auto_refresh_interval_var = tk.StringVar(
            value=format_auto_refresh_interval(refresh_interval_minutes)
        )
        self.summary_var = tk.StringVar(
            value="Jobs: 0    Queued: 0    Rendering: 0    Completed: 0    Failed: 0"
        )
        self.list_title_var = tk.StringVar(value="Jobs")
        self.list_count_var = tk.StringVar(value="Render queue")
        self.details_title_var = tk.StringVar(
            value="Job Details - No Job Selected"
        )
        self.detail_count_var = tk.StringVar(value="0 properties")
        self.log_title_var = tk.StringVar(value="Render Log - Current Output")
        self.log_source_var = tk.StringVar(value="Waiting for selection")
        self.status_var = tk.StringVar(value="Ready")
        self.last_update_var = tk.StringVar(value="Last update: --")
        self.repository_status_var = tk.StringVar(
            value="Repository: Not connected"
        )
        self.repository_path: Path | None = None
        self.view_mode = JOBS_VIEW
        self.all_jobs: list[RenderJob] = []
        self.all_job_groups: list[JobGroup] = []
        self.all_schedules: list[RenderSchedule] = []
        self._editing_schedule: RenderSchedule | None = None
        self._schedule_editor_dirty = False
        self._schedule_editor_loading = False
        self._schedule_editor_drafts: dict[str, tuple[RenderSchedule, str, tuple[int, ...]]] = {}
        self._schedule_last_selected_id: str | None = None
        self._schedule_busy = False
        self._schedule_history_busy = False
        self._schedule_history_pending: RenderSchedule | None = None
        self._schedule_results: Queue[tuple[str, Any, Exception | None, Callable]] = Queue()
        self._schedule_after_id: str | None = None
        self.schedule_time_var = tk.StringVar(value="23:00")
        self.schedule_day_vars = [tk.BooleanVar(value=True) for _ in range(7)]
        self.schedule_state_var = tk.StringVar(value="Select a render group to set its schedule.")
        self._groups_by_item: dict[str, JobGroup] = {}
        self._open_job_groups = load_saved_open_job_groups(self.settings_path)
        self._job_groups_generation = 0
        self._group_busy = False
        self._group_after_id: str | None = None
        self._group_results: Queue[tuple[Any, Exception | None]] = Queue()
        self.all_workers: list[WorkerRecord] = []
        self._removed_worker_checkins: set[tuple[str, str]] = set()
        self.job_sort_column: str | None = None
        self.job_sort_descending = False
        self._jobs_by_item: dict[str, RenderJob] = {}
        self._workers_by_item: dict[str, WorkerRecord] = {}
        self._auto_refresh_results: Queue[AutoRefreshResult] = Queue()
        self._auto_refresh_after_id: str | None = None
        self._refresh_feedback_after_id: str | None = None
        self._render_time_after_id: str | None = None
        self._rerender_after_id: str | None = None
        self._rerender_busy = False
        self._rerender_results: Queue[tuple[Any, Exception | None]] = Queue()
        self._rerender_progress: Queue[str] = Queue()
        self._pending_group_rerenders: dict[str, tuple[GroupRerenderPlan, GroupRerenderResult]] = {}
        self._group_rerender_active = False
        self._closing = False
        self.auto_refresh_worker = AutoRefreshWorker(
            repository_path_provider=lambda: self.repository_path,
            result_queue=self._auto_refresh_results,
            interval_seconds=refresh_interval_minutes * 60,
            snapshot_loader=self._load_manager_snapshot,
            groups_loader=self._load_shared_job_groups,
            schedules_loader=self._load_shared_schedules,
            generation_provider=lambda: self._job_groups_generation,
        )

        self._configure_styles()
        self._build_menu()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._schedule_render_time_refresh()
        if self.auto_refresh_var.get():
            self.auto_refresh_worker.start()
        self._schedule_auto_refresh_poll()
        self._schedule_after_id = self.root.after(100, self._poll_schedule_results)
        if prompt_on_startup:
            self.root.after_idle(self._initialize_repository)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.root.configure(background=WINDOW_BACKGROUND)
        self.root.option_add("*Font", ("Segoe UI", 9))

        style.configure("App.TFrame", background=WINDOW_BACKGROUND)
        style.configure("Panel.TLabel", background=PANEL_BACKGROUND, foreground=TEXT_COLOR)
        style.configure("Toolbar.TFrame", background=TOOLBAR_BACKGROUND)
        style.configure("Panel.TFrame", background=PANEL_BACKGROUND)
        style.configure("PanelHeader.TFrame", background=PANEL_HEADER)
        style.configure(
            "Toolbar.TLabel",
            background=TOOLBAR_BACKGROUND,
            foreground=TEXT_COLOR,
        )
        style.configure(
            "RepositoryDisconnected.TLabel",
            background=TOOLBAR_BACKGROUND,
            foreground="#b8bbc0",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "RepositoryConnected.TLabel",
            background=TOOLBAR_BACKGROUND,
            foreground="#74d680",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "RepositoryUnavailable.TLabel",
            background=TOOLBAR_BACKGROUND,
            foreground="#ffb45f",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "ToolbarTitle.TLabel",
            background=TOOLBAR_BACKGROUND,
            foreground="#f0f1f2",
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "Summary.TLabel",
            background=WINDOW_BACKGROUND,
            foreground=MUTED_TEXT,
            font=("Segoe UI", 9),
        )
        style.configure(
            "PanelHeader.TLabel",
            background=PANEL_HEADER,
            foreground=TEXT_COLOR,
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "PanelCount.TLabel",
            background=PANEL_HEADER,
            foreground=MUTED_TEXT,
            font=("Segoe UI", 8),
        )
        style.configure(
            "Status.TLabel",
            background=TOOLBAR_BACKGROUND,
            foreground=MUTED_TEXT,
            font=("Segoe UI", 8),
        )
        style.configure(
            "Deadline.TCombobox",
            fieldbackground="#202124",
            background="#45484c",
            foreground=TEXT_COLOR,
            arrowcolor=TEXT_COLOR,
            bordercolor=BORDER_COLOR,
            lightcolor="#56595d",
            darkcolor=BORDER_COLOR,
            padding=3,
        )
        style.map(
            "Deadline.TCombobox",
            fieldbackground=[("readonly", "#202124")],
            foreground=[("readonly", TEXT_COLOR)],
            selectbackground=[("readonly", "#202124")],
            selectforeground=[("readonly", TEXT_COLOR)],
        )
        style.configure(
            "Deadline.TButton",
            background="#45484c",
            foreground=TEXT_COLOR,
            bordercolor=BORDER_COLOR,
            lightcolor="#56595d",
            darkcolor=BORDER_COLOR,
            padding=(10, 4),
        )
        style.map(
            "Deadline.TButton",
            background=[("active", "#55585c"), ("pressed", "#292b2e")],
            foreground=[("disabled", "#74777b")],
        )
        style.configure(
            "RefreshSuccess.TButton",
            background="#347149",
            foreground="#ffffff",
            bordercolor="#1d442a",
            lightcolor="#4b8c60",
            darkcolor="#1d442a",
            padding=(10, 4),
        )
        style.map(
            "RefreshSuccess.TButton",
            background=[("active", "#3f8256")],
        )
        style.configure(
            "RefreshFailed.TButton",
            background="#8a3e3e",
            foreground="#ffffff",
            bordercolor="#552323",
            lightcolor="#a75252",
            darkcolor="#552323",
            padding=(10, 4),
        )
        style.configure(
            "Deadline.TCheckbutton",
            background=TOOLBAR_BACKGROUND,
            foreground=TEXT_COLOR,
            indicatorbackground="#202124",
            indicatorforeground="#74d680",
            bordercolor=BORDER_COLOR,
            padding=(5, 2),
        )
        style.map(
            "Deadline.TCheckbutton",
            background=[("active", TOOLBAR_BACKGROUND)],
            foreground=[("active", "#ffffff")],
        )
        style.configure(
            "Deadline.Treeview",
            background=PANEL_BACKGROUND,
            fieldbackground=PANEL_BACKGROUND,
            foreground=TEXT_COLOR,
            borderwidth=0,
            relief="flat",
            rowheight=24,
            font=("Segoe UI", 9),
        )
        style.map(
            "Deadline.Treeview",
            background=[("selected", SELECTION_COLOR)],
            foreground=[("selected", "#ffffff")],
        )
        style.configure(
            "Deadline.Treeview.Heading",
            background="#45474a",
            foreground="#e4e5e6",
            bordercolor=BORDER_COLOR,
            lightcolor="#5a5d61",
            darkcolor=BORDER_COLOR,
            relief="flat",
            padding=(5, 4),
            font=("Segoe UI", 8, "bold"),
        )
        style.map(
            "Deadline.Treeview.Heading",
            background=[("active", "#53565a")],
        )
        style.configure(
            "Deadline.Vertical.TScrollbar",
            background="#484b4f",
            troughcolor="#242528",
            bordercolor=BORDER_COLOR,
            arrowcolor=TEXT_COLOR,
        )
        style.configure(
            "Deadline.Horizontal.TScrollbar",
            background="#484b4f",
            troughcolor="#242528",
            bordercolor=BORDER_COLOR,
            arrowcolor=TEXT_COLOR,
        )
        style.configure(
            "Deadline.TPanedwindow",
            background=WINDOW_BACKGROUND,
            sashwidth=7,
        )

    def _build_menu(self) -> None:
        menu_options = {
            "background": "#303236",
            "foreground": TEXT_COLOR,
            "activebackground": SELECTION_COLOR,
            "activeforeground": "#ffffff",
            "borderwidth": 0,
        }
        menu_bar = tk.Menu(self.root, **menu_options)
        for menu_name, item_names in (
            ("File", ("Change Dropbox Folder...", "Exit")),
            ("Edit", ("Select All", "Clear Selection")),
            ("View", ("Refresh", "Reset Layout")),
            ("Tools", ("Options...",)),
            ("Help", ("About Farm Render Manager",)),
        ):
            menu = tk.Menu(menu_bar, tearoff=False, **menu_options)
            for item_name in item_names:
                if item_name == "Exit":
                    menu.add_command(label=item_name, command=self._on_close)
                elif item_name == "Change Dropbox Folder...":
                    menu.add_command(
                        label=item_name,
                        command=self._browse_repository_folder,
                    )
                elif item_name == "Select All":
                    menu.add_command(
                        label=item_name,
                        accelerator="Ctrl+A",
                        command=self._select_all_jobs,
                    )
                elif item_name == "Clear Selection":
                    menu.add_command(
                        label=item_name,
                        command=self._clear_job_selection,
                    )
                else:
                    menu.add_command(label=item_name)
            menu_bar.add_cascade(label=menu_name, menu=menu)
        self.root.configure(menu=menu_bar)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, style="App.TFrame")
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(2, weight=1)

        self._build_toolbar(outer)

        ttk.Label(
            outer,
            textvariable=self.summary_var,
            style="Summary.TLabel",
        ).grid(row=1, column=0, sticky="ew", padx=8, pady=(5, 4))

        vertical_pane = ttk.Panedwindow(
            outer,
            orient=tk.VERTICAL,
            style="Deadline.TPanedwindow",
        )
        vertical_pane.grid(row=2, column=0, sticky="nsew", padx=5)

        upper = ttk.Frame(vertical_pane, style="App.TFrame")
        upper.columnconfigure(0, weight=1)
        upper.rowconfigure(0, weight=1)
        vertical_pane.add(upper, weight=3)

        log_container = ttk.Frame(vertical_pane, style="App.TFrame")
        log_container.columnconfigure(0, weight=1)
        log_container.rowconfigure(0, weight=1)
        vertical_pane.add(log_container, weight=2)

        horizontal_pane = ttk.Panedwindow(
            upper,
            orient=tk.HORIZONTAL,
            style="Deadline.TPanedwindow",
        )
        horizontal_pane.grid(row=0, column=0, sticky="nsew")

        jobs_shell, jobs_content = self._create_panel(
            horizontal_pane,
            title_variable=self.list_title_var,
            count_variable=self.list_count_var,
        )
        horizontal_pane.add(jobs_shell, weight=6)

        details_shell, details_content = self._create_panel(
            horizontal_pane,
            title_variable=self.details_title_var,
            count_variable=self.detail_count_var,
        )
        horizontal_pane.add(details_shell, weight=4)

        self.job_list_frame = ttk.Frame(jobs_content, style="Panel.TFrame")
        self.job_list_frame.grid(row=0, column=0, sticky="nsew")
        self.job_list_frame.columnconfigure(0, weight=1)
        self.job_list_frame.rowconfigure(0, weight=1)
        self.worker_list_frame = ttk.Frame(jobs_content, style="Panel.TFrame")
        self.worker_list_frame.grid(row=0, column=0, sticky="nsew")
        self.worker_list_frame.columnconfigure(0, weight=1)
        self.worker_list_frame.rowconfigure(0, weight=1)
        self.schedule_list_frame = ttk.Frame(jobs_content, style="Panel.TFrame")
        self.schedule_list_frame.grid(row=0, column=0, sticky="nsew")
        self.schedule_list_frame.columnconfigure(0, weight=1)
        self.schedule_list_frame.rowconfigure(0, weight=1)

        self._build_job_list(self.job_list_frame)
        self._build_worker_list(self.worker_list_frame)
        self._build_schedule_list(self.schedule_list_frame)
        self.job_list_frame.tkraise()
        self.job_details_frame = ttk.Frame(details_content, style="Panel.TFrame")
        self.job_details_frame.grid(row=0, column=0, sticky="nsew")
        self.job_details_frame.columnconfigure(0, weight=1)
        self.job_details_frame.rowconfigure(0, weight=1)
        self._build_job_detail_list(self.job_details_frame)
        self._build_schedule_editor(details_content)
        self.job_details_frame.tkraise()
        self._build_log_panel(log_container)
        self._build_status_bar(outer)

    def _build_toolbar(self, parent: ttk.Frame) -> None:
        toolbar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(8, 6))
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(7, weight=1)

        ttk.Label(
            toolbar,
            text="Farm Render Manager V2",
            style="ToolbarTitle.TLabel",
        ).grid(row=0, column=0, sticky="w", padx=(0, 14))

        ttk.Separator(toolbar, orient="vertical").grid(
            row=0,
            column=1,
            sticky="ns",
            padx=(0, 14),
        )

        ttk.Label(
            toolbar,
            text="Project:",
            style="Toolbar.TLabel",
        ).grid(row=0, column=2, sticky="w", padx=(0, 6))

        self.project_combo = ttk.Combobox(
            toolbar,
            textvariable=self.project_var,
            values=PROJECT_CHOICES,
            state="readonly",
            width=28,
            style="Deadline.TCombobox",
        )
        self.project_combo.grid(row=0, column=3, sticky="w", padx=(0, 7))
        self.project_combo.bind(
            "<<ComboboxSelected>>",
            lambda _event: self._apply_project_filter(),
        )

        self.refresh_button = ttk.Button(
            toolbar,
            text="Refresh",
            style="Deadline.TButton",
            command=self._on_manual_refresh_clicked,
        )
        self.refresh_button.grid(row=0, column=4, sticky="w")

        ttk.Checkbutton(
            toolbar,
            text="Auto-refresh",
            variable=self.auto_refresh_var,
            command=self._on_auto_refresh_toggled,
            style="Deadline.TCheckbutton",
        ).grid(row=0, column=5, sticky="w", padx=(8, 0))

        self.auto_refresh_interval_combo = ttk.Combobox(
            toolbar,
            textvariable=self.auto_refresh_interval_var,
            values=AUTO_REFRESH_INTERVAL_LABELS,
            state="readonly",
            width=10,
            style="Deadline.TCombobox",
        )
        self.auto_refresh_interval_combo.grid(
            row=0,
            column=6,
            sticky="w",
            padx=(7, 0),
        )
        self.auto_refresh_interval_combo.bind(
            "<<ComboboxSelected>>",
            self._on_auto_refresh_interval_selected,
        )

        self.jobs_view_button = ttk.Button(
            toolbar, text="Jobs", style="Deadline.TButton",
            command=lambda: self._set_list_view(JOBS_VIEW),
        )
        self.jobs_view_button.grid(row=0, column=8, sticky="e", padx=(8, 0))
        self.schedule_toggle_button = ttk.Button(
            toolbar, text="Schedule", style="Deadline.TButton",
            command=self._toggle_schedule_view,
        )
        self.schedule_toggle_button.grid(row=0, column=9, sticky="e", padx=(8, 0))
        self.view_toggle_button = ttk.Button(
            toolbar,
            text="Workers",
            style="Deadline.TButton",
            command=self._toggle_list_view,
        )
        self.view_toggle_button.grid(
            row=0,
            column=10,
            sticky="e",
            padx=(8, 12),
        )

        self.repository_status_label = ttk.Label(
            toolbar,
            textvariable=self.repository_status_var,
            style="RepositoryDisconnected.TLabel",
        )
        self.repository_status_label.grid(row=0, column=11, sticky="e")

    def _create_panel(
        self,
        parent: ttk.Frame,
        *,
        title: str | None = None,
        title_variable: tk.StringVar | None = None,
        count_text: str | None = None,
        count_variable: tk.StringVar | None = None,
    ) -> tuple[tk.Frame, ttk.Frame]:
        shell = tk.Frame(
            parent,
            background=BORDER_COLOR,
            borderwidth=1,
            relief="solid",
        )
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(1, weight=1)

        header = ttk.Frame(shell, style="PanelHeader.TFrame", padding=(7, 4))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        title_options: dict[str, Any] = {"style": "PanelHeader.TLabel"}
        if title_variable is not None:
            title_options["textvariable"] = title_variable
        else:
            title_options["text"] = title or ""
        ttk.Label(header, **title_options).grid(row=0, column=0, sticky="w")

        count_options: dict[str, Any] = {"style": "PanelCount.TLabel"}
        if count_variable is not None:
            count_options["textvariable"] = count_variable
        else:
            count_options["text"] = count_text or ""
        ttk.Label(header, **count_options).grid(row=0, column=1, sticky="e")

        content = ttk.Frame(shell, style="Panel.TFrame")
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        return shell, content

    def _build_job_list(self, parent: ttk.Frame) -> None:
        self.job_tree = self._create_tree(
            parent,
            JOB_COLUMNS,
            selectmode="extended",
        )
        self._configure_status_tags(self.job_tree)
        self.job_tree.configure(
            show="tree headings",
            displaycolumns=tuple(column.key for column in JOB_COLUMNS[1:]),
        )
        self.job_tree.heading(
            "#0", text="Job Name", anchor="w",
            command=lambda: self._queue_job_sort("job_name"),
        )
        self.job_tree.column("#0", width=220, minwidth=130, stretch=False)
        self.job_tree.tag_configure("job_group", foreground="#e5c477")
        self._job_folder_image = tk.PhotoImage(master=self.root, width=16, height=14)
        self._job_folder_image.put("#9b763e", to=(1, 3, 15, 13))
        self._job_folder_image.put("#c89b51", to=(2, 1, 8, 5))
        self._job_folder_image.put("#dab16c", to=(2, 5, 15, 12))
        for column in JOB_COLUMNS:
            self.job_tree.heading(
                column.key,
                command=lambda key=column.key: self._queue_job_sort(key),
            )
        self.job_tree.bind("<<TreeviewSelect>>", self._on_job_selected)
        self.job_tree.bind("<Button-3>", self._show_job_context_menu)
        self.job_tree.bind("<Delete>", self._on_delete_key)
        self.job_tree.bind("<Control-a>", self._select_all_jobs)
        self.job_tree.bind("<<TreeviewOpen>>", self._on_job_group_opened)
        self.job_tree.bind("<<TreeviewClose>>", self._on_job_group_closed)

        self.job_context_menu = tk.Menu(
            self.root,
            tearoff=False,
            background="#303236",
            foreground=TEXT_COLOR,
            activebackground="#8a3e3e",
            activeforeground="#ffffff",
            borderwidth=0,
        )
        self.job_context_menu.add_command(
            label="Stop Job",
            command=self._stop_selected_jobs,
        )
        self._stop_job_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_command(
            label="Requeue Job",
            command=self._requeue_selected_jobs,
        )
        self._requeue_job_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_command(
            label="Render Again as Next Version...",
            command=self._rerender_selected_job,
        )
        self._rerender_job_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_separator()
        self.job_context_menu.add_command(
            label="Group Render Jobs", command=self._group_selected_jobs,
        )
        self._group_jobs_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_command(
            label="Remove from Group", command=self._remove_selected_jobs_from_groups,
        )
        self._remove_from_group_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_separator()
        self.job_context_menu.add_command(
            label="Recover Stalled Job",
            command=self._recover_selected_stalled_jobs,
        )
        self._recover_stalled_job_menu_index = int(
            self.job_context_menu.index("end")
        )
        self.job_context_menu.add_command(
            label="Resubmit",
            command=self._resubmit_selected_jobs,
        )
        self._resubmit_job_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_command(
            label="Clear Black List",
            command=self._clear_selected_job_blacklists,
        )
        self._clear_blacklist_menu_index = int(self.job_context_menu.index("end"))
        self.job_context_menu.add_separator()
        self.job_context_menu.add_command(
            label="Delete",
            accelerator="Del",
            command=self._delete_selected_jobs,
        )
        self.group_context_menu = tk.Menu(
            self.root, tearoff=False, background="#303236", foreground=TEXT_COLOR,
            activebackground=SELECTION_COLOR, activeforeground="#ffffff",
        )
        self.group_context_menu.add_command(label="Rename Group...", command=self._rename_selected_group)
        self.group_context_menu.add_command(label="Ungroup Render Jobs", command=self._dissolve_selected_group)
        self.group_context_menu.add_separator()
        self.group_context_menu.add_command(
            label="Render Group Again as Next Version",
            command=self._rerender_selected_group,
        )
        self._rerender_group_menu_index = int(self.group_context_menu.index("end"))
        self.group_context_menu.add_command(
            label="Send Group to Scheduled Rendering",
            command=self._send_group_to_schedule,
        )
        self._schedule_group_menu_index = int(self.group_context_menu.index("end"))

    def _build_schedule_list(self, parent: ttk.Frame) -> None:
        self.schedule_tree = self._create_tree(parent, SCHEDULE_COLUMNS, selectmode="browse")
        self.schedule_tree.configure(
            show="tree headings",
            displaycolumns=tuple(column.key for column in SCHEDULE_COLUMNS[1:]),
        )
        self.schedule_tree.heading("#0", text="Render Group / Shot", anchor="w")
        self.schedule_tree.column("#0", width=230, minwidth=150, stretch=True)
        self._configure_status_tags(self.schedule_tree)
        self.schedule_tree.tag_configure("job_group", foreground="#e5c477")
        self.schedule_tree.bind("<<TreeviewSelect>>", self._on_schedule_selected)
        self.schedule_tree.bind("<<TreeviewClose>>", self._on_schedule_group_closed)

    def _build_schedule_editor(self, parent: ttk.Frame) -> None:
        frame = self.schedule_editor_frame = ttk.Frame(parent, style="Panel.TFrame", padding=16)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        ttk.Label(frame, text="Time", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        self.schedule_time_entry = ttk.Entry(frame, textvariable=self.schedule_time_var, width=10)
        self.schedule_time_entry.grid(row=1, column=0, sticky="w", pady=(5, 3))
        self.schedule_time_entry.bind("<Return>", lambda _event: self._submit_schedule())
        ttk.Label(frame, text="24-hour HH:MM  |  Pacific time (PST/PDT, automatic DST)",
                  style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=(0, 17))
        ttk.Label(frame, text="Days of the week", style="Panel.TLabel").grid(row=3, column=0, sticky="w")
        days = ttk.Frame(frame, style="Panel.TFrame")
        days.grid(row=4, column=0, sticky="w", pady=(7, 17))
        self.schedule_day_buttons = []
        for index, name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            button = ttk.Checkbutton(days, text=name, variable=self.schedule_day_vars[index],
                                     style="Deadline.TCheckbutton")
            button.grid(row=index // 4, column=index % 4, sticky="w", padx=(0, 12), pady=3)
            self.schedule_day_buttons.append(button)
        buttons = ttk.Frame(frame, style="Panel.TFrame")
        buttons.grid(row=5, column=0, sticky="w")
        self.schedule_submit_button = ttk.Button(buttons, text="Submit", style="Deadline.TButton",
                                                command=self._submit_schedule)
        self.schedule_submit_button.grid(row=0, column=0, padx=(0, 7))
        self.schedule_pause_button = ttk.Button(buttons, text="Pause", style="Deadline.TButton",
                                               command=self._pause_schedule)
        self.schedule_pause_button.grid(row=0, column=1, padx=(0, 7))
        self.schedule_remove_button = ttk.Button(buttons, text="Remove", style="Deadline.TButton",
                                                command=self._remove_schedule)
        self.schedule_remove_button.grid(row=0, column=2)
        ttk.Label(frame, textvariable=self.schedule_state_var, style="Panel.TLabel", wraplength=345,
                  justify="left").grid(row=6, column=0, sticky="nw", pady=(15, 8))
        ttk.Label(frame, text="An updated Worker must be listening with access to this group's Dropbox "
                  "outputs. The Manager can be closed. Time controls submission; rendering starts "
                  "when workers are available.", style="Panel.TLabel", wraplength=345,
                  justify="left").grid(row=7, column=0, sticky="nw")
        self.schedule_time_var.trace_add("write", self._schedule_editor_changed)
        for variable in self.schedule_day_vars:
            variable.trace_add("write", self._schedule_editor_changed)
        self._update_schedule_controls()

    def _schedule_editor_changed(self, *_args: Any) -> None:
        if not self._schedule_editor_loading and self._editing_schedule is not None:
            self._schedule_editor_dirty = True
            self.schedule_state_var.set("Unsaved changes. Submit to activate this time and these days.")

    def _update_schedule_controls(self) -> None:
        editable = self._editing_schedule is not None and self.dispatcher_client is not None and not self._schedule_busy
        for widget in (self.schedule_time_entry, self.schedule_submit_button,
                       self.schedule_remove_button, *self.schedule_day_buttons):
            widget.configure(state="normal" if editable else "disabled")
        self.schedule_pause_button.configure(state="normal" if editable and self._editing_schedule.enabled else "disabled")

    def _set_schedule_editor(self, schedule: RenderSchedule | None, force: bool = False) -> None:
        if (not force and schedule is not None and self._editing_schedule is not None
                and schedule.schedule_id == self._editing_schedule.schedule_id and self._schedule_editor_dirty):
            return
        previous = self._editing_schedule
        if (previous is not None and self._schedule_editor_dirty
                and any(item.schedule_id == previous.schedule_id for item in self.all_schedules)):
            self._schedule_editor_drafts[previous.schedule_id] = (
                previous, self.schedule_time_var.get(),
                tuple(index for index, variable in enumerate(self.schedule_day_vars) if variable.get()),
            )
        if force and schedule is not None:
            self._schedule_editor_drafts.pop(schedule.schedule_id, None)
        draft = self._schedule_editor_drafts.get(schedule.schedule_id) if schedule is not None else None
        if draft is not None:
            # Keep the revision the edits started from, so concurrent changes
            # are rejected by the server rather than overwritten on Submit.
            schedule, editor_time, editor_days = draft
        else:
            editor_time = schedule.time_pst if schedule and schedule.time_pst else "23:00"
            editor_days = schedule.weekdays if schedule and not schedule.draft else tuple(range(7))
        self._editing_schedule = schedule
        self._schedule_editor_loading = True
        try:
            self.schedule_time_var.set(editor_time)
            for index, variable in enumerate(self.schedule_day_vars):
                variable.set(index in editor_days)
        finally:
            self._schedule_editor_loading = False
        self._schedule_editor_dirty = draft is not None
        if schedule is None:
            self.details_title_var.set("Schedule - No Group Selected")
            self.schedule_state_var.set("Right-click a group in Jobs and choose Send Group to Scheduled Rendering.")
        else:
            self.details_title_var.set(f"Schedule - {schedule.group_name}")
            state = "Draft - choose a time and days, then Submit." if schedule.draft else (
                "Active" if schedule.enabled else "Paused - Submit to resume.")
            self.schedule_state_var.set(f"{state}\nNext submission: {format_pacific_timestamp(schedule.next_run_utc)}")
            if draft is not None:
                self.schedule_state_var.set("Unsaved changes. Submit to activate this time and these days.")
        self.detail_count_var.set("Pacific / PST-PDT")
        self._update_schedule_controls()

    def _set_schedules(self, schedules: Iterable[RenderSchedule]) -> None:
        schedules = list(schedules)
        selected = self.schedule_tree.selection()
        selected_item = selected[0] if selected else None
        saved_ids = {schedule.schedule_id for schedule in self.all_schedules}
        self._schedule_editor_drafts = {
            identifier: draft for identifier, draft in self._schedule_editor_drafts.items() if identifier in saved_ids
        }
        if self._schedule_last_selected_id not in saved_ids:
            self._schedule_last_selected_id = None
        selected_id = self._selected_schedule_id() if selected else self._schedule_last_selected_id
        visible_ids = {schedule.schedule_id for schedule in schedules}
        groups = {group.group_id: group for group in self.all_job_groups}
        jobs = {job.job_id: job for job in self.all_jobs if job.control_source == "cloud"}
        for item in self.schedule_tree.get_children():
            if item not in visible_ids:
                self.schedule_tree.delete(item)
        for index, schedule in enumerate(schedules):
            state = "Draft" if schedule.draft else "Active" if schedule.enabled else "Paused"
            values = (schedule.group_name, state, schedule.time_pst or "--",
                      format_schedule_weekdays(schedule.weekdays),
                      format_pacific_timestamp(schedule.next_run_utc),
                      format_pacific_timestamp(schedule.last_rendered_utc))
            if self.schedule_tree.exists(schedule.schedule_id):
                self.schedule_tree.item(schedule.schedule_id, text=schedule.group_name, values=values)
                self.schedule_tree.move(schedule.schedule_id, "", index)
            else:
                self.schedule_tree.insert(
                    "", "end", iid=schedule.schedule_id, text=schedule.group_name,
                    image=self._job_folder_image, values=values, open=False, tags=("job_group",),
                )
            group = groups.get(schedule.group_id)
            member_ids = sorted(group.job_ids if group else (),
                                key=lambda job_id: (jobs[job_id].job_name.casefold() if job_id in jobs else job_id.casefold(), job_id))
            children = set()
            for position, job_id in enumerate(member_ids):
                job = jobs.get(job_id)
                item_id = f"schedule-job:{schedule.schedule_id}:{job_id}"
                children.add(item_id)
                name = job.job_name if job else job_id
                child_values = (name, job.status.title() if job else "Unavailable", "", "", "",
                                format_pacific_timestamp(job.render_finished_utc) if job else "--")
                tag = self._status_tag(job.status) if job else "stale"
                if self.schedule_tree.exists(item_id):
                    self.schedule_tree.item(item_id, text=name, values=child_values, tags=(tag,))
                    self.schedule_tree.move(item_id, schedule.schedule_id, position)
                else:
                    self.schedule_tree.insert(schedule.schedule_id, "end", iid=item_id,
                                              text=name, values=child_values, tags=(tag,))
            for item_id in self.schedule_tree.get_children(schedule.schedule_id):
                if item_id not in children:
                    self.schedule_tree.delete(item_id)
        self.list_count_var.set(f"{len(schedules)} groups  |  Shared across Managers")
        self.summary_var.set(f"Scheduled groups: {len(schedules)}    Active: {sum(s.enabled for s in schedules)}"
                             "    Timezone: Pacific (PST/PDT)")
        if selected_id in visible_ids:
            restored = selected_item if selected_item and self.schedule_tree.exists(selected_item) else selected_id
            if self.schedule_tree.selection() != (restored,):
                self.schedule_tree.selection_set(restored)
        self._on_schedule_selected()

    def _selected_schedule_id(self) -> str | None:
        selected = self.schedule_tree.selection()
        if not selected:
            return None
        item = selected[0]
        return self.schedule_tree.parent(item) or item

    def _on_schedule_group_closed(self, _event: Any = None) -> None:
        item = self.schedule_tree.focus()
        selected = self.schedule_tree.selection()
        if selected and self.schedule_tree.parent(selected[0]) == item:
            self.schedule_tree.selection_set(item)

    def _on_schedule_selected(self, _event: Any = None) -> None:
        if self.view_mode != SCHEDULES_VIEW:
            return
        selected_id = self._selected_schedule_id()
        schedule = next((s for s in self.all_schedules if s.schedule_id == selected_id), None)
        if schedule is not None:
            self._schedule_last_selected_id = schedule.schedule_id
        self._set_schedule_editor(schedule)
        if schedule is None:
            self._set_log_text("No scheduled group selected.", "Waiting for selection")
        else:
            self._load_schedule_history(schedule)

    def _load_schedule_history(self, schedule: RenderSchedule) -> None:
        if self.dispatcher_read_client is None:
            return
        if self._schedule_history_busy:
            self._schedule_history_pending = schedule
            return
        self._schedule_history_busy = True
        schedule_id = schedule.schedule_id
        self._schedule_history_request_id = schedule_id
        def loaded(runs: list[ScheduleRun]) -> None:
            if self.view_mode == SCHEDULES_VIEW and self._selected_schedule_id() == schedule_id:
                self._show_schedule_history(runs)
        self._run_schedule_task("Load schedule history", lambda: get_schedule_runs(
            self.dispatcher_read_client, schedule_id), loaded, mutation=False)

    def _show_schedule_history(self, runs: Iterable[ScheduleRun]) -> None:
        schedule = self._editing_schedule
        if schedule is None:
            return
        current = next((s for s in self.all_schedules if s.schedule_id == schedule.schedule_id), schedule)
        lines = [current.group_name, "All times are Pacific local time (PST/PDT; daylight saving automatic).",
                 f"Last submitted: {format_pacific_timestamp(current.last_submitted_utc)}",
                 f"Last rendered (all shots completed): {format_pacific_timestamp(current.last_rendered_utc)}"]
        if current.last_message:
            lines.append(f"Latest result: {current.last_message}")
        runs = list(runs)
        if not runs:
            lines.extend(("", "No scheduled runs yet. Submit a time and weekdays to activate this group."))
        for run in runs:
            lines.extend(("", f"{format_pacific_timestamp(run.scheduled_for_utc)}  |  {run.status.upper()}",
                          f"  Submitted: {format_pacific_timestamp(run.submitted_utc)}",
                          f"  Rendered:  {format_pacific_timestamp(run.rendered_utc)}",
                          f"  Jobs: {run.submitted_job_count}/{run.source_job_count} submitted, "
                          f"{run.completed_job_count} completed, {run.failed_job_count} failed"))
            if run.message:
                lines.append(f"  {run.message}")
            for job in run.jobs:
                lines.append(f"    {job.new_job_id or job.source_job_id}  |  {job.status}"
                             + (f"  |  {job.message}" if job.message else ""))
        self._set_log_text("\n".join(lines), current.group_name)

    def _accept_schedule(self, schedule: RenderSchedule) -> None:
        self.all_schedules = [s for s in self.all_schedules if s.schedule_id != schedule.schedule_id] + [schedule]
        self._set_list_view(SCHEDULES_VIEW)
        if self.schedule_tree.exists(schedule.schedule_id):
            self.schedule_tree.selection_set(schedule.schedule_id)
            self.schedule_tree.focus(schedule.schedule_id)
            self.schedule_tree.see(schedule.schedule_id)
        self._set_schedule_editor(schedule, force=True)
        self._load_schedule_history(schedule)

    def _send_group_to_schedule(self) -> None:
        groups = [self._groups_by_item[item] for item in self.job_tree.selection() if item in self._groups_by_item]
        if len(groups) != 1 or self.dispatcher_client is None or self._schedule_busy:
            return
        self.project_var.set(PROJECT_CHOICES[0])
        self._run_schedule_task("Add group to Scheduled Rendering", lambda: enroll_group_schedule(
            self.dispatcher_client, groups[0].group_id), self._accept_schedule)

    def _submit_schedule(self) -> None:
        schedule = self._editing_schedule
        if schedule is None or self.dispatcher_client is None or self._schedule_busy:
            return
        try:
            time_pst = validate_schedule_time(self.schedule_time_var.get())
            weekdays = validate_schedule_weekdays(i for i, value in enumerate(self.schedule_day_vars) if value.get())
        except ValueError as error:
            messagebox.showerror("Scheduled Rendering", str(error), parent=self.root)
            return
        self._run_schedule_task("Submit render schedule", lambda: submit_schedule(
            self.dispatcher_client, schedule, time_pst=time_pst, weekdays=weekdays), self._accept_schedule)

    def _pause_schedule(self) -> None:
        schedule = self._editing_schedule
        if schedule is not None and self.dispatcher_client is not None and not self._schedule_busy:
            self._run_schedule_task("Pause render schedule", lambda: set_schedule_enabled(
                self.dispatcher_client, schedule, enabled=False), self._accept_schedule)

    def _remove_schedule(self) -> None:
        schedule = self._editing_schedule
        if schedule is None or self.dispatcher_client is None or self._schedule_busy:
            return
        def removed(_result: Any) -> None:
            self.all_schedules = [s for s in self.all_schedules if s.schedule_id != schedule.schedule_id]
            self._apply_project_filter()
        self._run_schedule_task("Remove render schedule", lambda: remove_schedule(
            self.dispatcher_client, schedule), removed)

    def _run_schedule_task(self, title: str, operation: Callable, on_success: Callable,
                           *, mutation: bool = True) -> None:
        key = title if mutation else f"history:{self._schedule_history_request_id}"
        if mutation:
            self._schedule_busy = True
            self._job_groups_generation += 1
            self._update_schedule_controls()
            self.status_var.set(f"{title}...")
        def run() -> None:
            try:
                result, error = operation(), None
            except Exception as caught:
                result, error = None, caught
            self._schedule_results.put((key, result, error, on_success))
        Thread(target=run, name="FarmScheduleRequest", daemon=True).start()

    def _poll_schedule_results(self) -> None:
        self._schedule_after_id = None
        if self._closing:
            return
        while True:
            try:
                title, result, error, on_success = self._schedule_results.get_nowait()
            except Empty:
                break
            if title.startswith("history:"):
                self._schedule_history_busy = False
                requested_id = title.removeprefix("history:")
                if error is not None:
                    if self.view_mode == SCHEDULES_VIEW and self._selected_schedule_id() == requested_id:
                        self._set_log_text(f"Could not load schedule history:\n{error}", "Schedule history unavailable")
                else:
                    on_success(result)
                pending = self._schedule_history_pending
                self._schedule_history_pending = None
                if pending is not None and pending.schedule_id != requested_id:
                    self._load_schedule_history(pending)
                continue
            self._schedule_busy = False
            self._job_groups_generation += 1
            self._update_schedule_controls()
            if error is not None:
                self.status_var.set(f"{title} failed: {error}")
                messagebox.showerror("Scheduled Rendering", str(error), parent=self.root)
            else:
                on_success(result)
                self.status_var.set(f"{title}: saved")
        self._schedule_after_id = self.root.after(100, self._poll_schedule_results)

    def _build_worker_list(self, parent: ttk.Frame) -> None:
        self.worker_tree = self._create_tree(
            parent,
            WORKER_COLUMNS,
            selectmode="browse",
        )
        self._configure_status_tags(self.worker_tree)
        self.worker_tree.bind("<<TreeviewSelect>>", self._on_worker_selected)
        self.worker_tree.bind("<Button-3>", self._show_worker_context_menu)

        self.worker_context_menu = tk.Menu(
            self.root,
            tearoff=False,
            background="#303236",
            foreground=TEXT_COLOR,
            activebackground="#8a3e3e",
            activeforeground="#ffffff",
            borderwidth=0,
        )
        self.worker_context_menu.add_command(
            label="STOP Worker",
            command=self._stop_selected_worker,
        )
        self.worker_context_menu.add_separator()
        self.worker_context_menu.add_command(
            label="Remove Stale Worker",
            command=self._remove_selected_stale_worker,
        )
        self._remove_worker_menu_index = int(self.worker_context_menu.index("end"))

    def _build_job_detail_list(self, parent: ttk.Frame) -> None:
        self.job_detail_tree = ttk.Treeview(
            parent,
            columns=("value",),
            show="tree headings",
            selectmode="browse",
            style="Deadline.Treeview",
        )
        self.job_detail_tree.grid(row=0, column=0, sticky="nsew")
        self.job_detail_tree.heading("#0", text="Property", anchor="w")
        self.job_detail_tree.heading("value", text="Value", anchor="w")
        self.job_detail_tree.column(
            "#0",
            width=175,
            minwidth=120,
            anchor="w",
            stretch=False,
        )
        self.job_detail_tree.column(
            "value",
            width=290,
            minwidth=140,
            anchor="w",
            stretch=True,
        )

        y_scroll = ttk.Scrollbar(
            parent,
            orient="vertical",
            command=self.job_detail_tree.yview,
            style="Deadline.Vertical.TScrollbar",
        )
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll = ttk.Scrollbar(
            parent,
            orient="horizontal",
            command=self.job_detail_tree.xview,
            style="Deadline.Horizontal.TScrollbar",
        )
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.job_detail_tree.configure(
            yscrollcommand=y_scroll.set,
            xscrollcommand=x_scroll.set,
        )
        self.job_detail_tree.tag_configure(
            "section",
            background="#3b3d40",
            foreground="#f0f1f2",
            font=("Segoe UI", 9, "bold"),
        )
        self._configure_status_tags(self.job_detail_tree)

    def _create_tree(
        self,
        parent: ttk.Frame,
        columns: tuple[ListColumn, ...],
        selectmode: str = "browse",
    ) -> ttk.Treeview:
        column_keys = tuple(column.key for column in columns)
        tree = ttk.Treeview(
            parent,
            columns=column_keys,
            show="headings",
            selectmode=selectmode,
            style="Deadline.Treeview",
        )
        tree.grid(row=0, column=0, sticky="nsew")

        for column in columns:
            tree.heading(column.key, text=column.heading, anchor=column.anchor)
            tree.column(
                column.key,
                width=column.width,
                minwidth=min(50, column.width),
                anchor=column.anchor,
                stretch=column.stretch,
            )

        y_scroll = ttk.Scrollbar(
            parent,
            orient="vertical",
            command=tree.yview,
            style="Deadline.Vertical.TScrollbar",
        )
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll = ttk.Scrollbar(
            parent,
            orient="horizontal",
            command=tree.xview,
            style="Deadline.Horizontal.TScrollbar",
        )
        x_scroll.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        return tree

    def _configure_status_tags(self, tree: ttk.Treeview) -> None:
        tree.tag_configure("queued", foreground="#d6d7d9")
        tree.tag_configure("rendering", foreground="#74d680")
        tree.tag_configure("done", foreground="#70aee8")
        tree.tag_configure("failed", foreground="#ff7777")
        tree.tag_configure("waiting", foreground="#74d680")
        tree.tag_configure("stopping", foreground="#e6c56c")
        tree.tag_configure("stale", foreground="#ff7777")

    def _build_log_panel(self, parent: ttk.Frame) -> None:
        log_shell, log_content = self._create_panel(
            parent,
            title_variable=self.log_title_var,
            count_variable=self.log_source_var,
        )
        log_shell.grid(row=0, column=0, sticky="nsew", pady=(5, 0))

        self.log_text = tk.Text(
            log_content,
            wrap="none",
            state="disabled",
            height=10,
            relief="flat",
            borderwidth=0,
            background="#1d1e20",
            foreground="#c9cccf",
            insertbackground="#ffffff",
            selectbackground=SELECTION_COLOR,
            font=("Consolas", 9),
            padx=7,
            pady=6,
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

        y_scroll = ttk.Scrollbar(
            log_content,
            orient="vertical",
            command=self.log_text.yview,
            style="Deadline.Vertical.TScrollbar",
        )
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll = ttk.Scrollbar(
            log_content,
            orient="horizontal",
            command=self.log_text.xview,
            style="Deadline.Horizontal.TScrollbar",
        )
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.log_text.configure(
            yscrollcommand=y_scroll.set,
            xscrollcommand=x_scroll.set,
        )

    def _build_status_bar(self, parent: ttk.Frame) -> None:
        status_bar = ttk.Frame(parent, style="Toolbar.TFrame", padding=(7, 3))
        status_bar.grid(row=3, column=0, sticky="ew", pady=(5, 0))
        status_bar.columnconfigure(1, weight=1)
        ttk.Label(
            status_bar,
            textvariable=self.status_var,
            style="Status.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            status_bar,
            textvariable=self.last_update_var,
            style="Status.TLabel",
        ).grid(row=0, column=2, sticky="e")

    def _toggle_list_view(self) -> None:
        self._set_list_view(WORKERS_VIEW)

    def _toggle_schedule_view(self) -> None:
        self._set_list_view(SCHEDULES_VIEW)

    def _set_list_view(self, mode: str) -> None:
        entering_schedule = mode == SCHEDULES_VIEW and self.view_mode != SCHEDULES_VIEW
        self.view_mode = mode
        if mode == SCHEDULES_VIEW:
            if entering_schedule:
                selected_id = self._selected_schedule_id()
                for item in self.schedule_tree.get_children():
                    self.schedule_tree.item(item, open=False)
                if selected_id is not None:
                    self.schedule_tree.selection_set(selected_id)
            self.schedule_list_frame.tkraise()
            self.schedule_editor_frame.tkraise()
            self.list_title_var.set("Scheduled Render Groups")
            self.log_title_var.set("Scheduled Rendering - Output and History (Pacific)")
        elif mode == WORKERS_VIEW:
            self.worker_list_frame.tkraise()
            self.job_details_frame.tkraise()
            self.list_title_var.set("Workers")
            self.list_count_var.set("Farm workers")
            self.log_title_var.set("Worker Status - Heartbeat JSON")
        else:
            self.job_list_frame.tkraise()
            self.job_details_frame.tkraise()
            self.list_title_var.set("Jobs")
            self.list_count_var.set("Render queue")
            self.log_title_var.set("Render Log - Current Output")
        self._apply_project_filter()

    def set_projects(self, projects: Iterable[str]) -> None:
        """Replace the project filter choices while preserving All Projects."""
        choices = [PROJECT_CHOICES[0]]
        choices.extend(project for project in projects if project not in choices)
        self.project_combo.configure(values=tuple(choices))
        if self.project_var.get() not in choices:
            self.project_var.set(PROJECT_CHOICES[0])

    def _update_project_choices(self) -> None:
        if self.repository_path is not None:
            self.set_projects(list_dropbox_projects(self.repository_path))

    def _initialize_repository(self) -> None:
        saved_folder = load_saved_dropbox_folder(self.settings_path)
        if saved_folder:
            saved_path = Path(saved_folder).expanduser()
            if saved_path.is_dir():
                self._set_repository_connected(saved_path)
            else:
                self.repository_path = None
                self.repository_status_var.set("Repository: Folder unavailable")
                self.repository_status_label.configure(
                    style="RepositoryUnavailable.TLabel"
                )
                self.status_var.set(
                    f"Saved Dropbox folder was not found: {saved_path}"
                )
            return

        self._browse_repository_folder(first_startup=True)

    def _browse_repository_folder(self, first_startup: bool = False) -> None:
        title = (
            "First Time Setup - Choose Dropbox Folder"
            if first_startup
            else "Choose Dropbox Folder"
        )
        initial_directory = (
            str(self.repository_path)
            if self.repository_path and self.repository_path.is_dir()
            else None
        )
        selected = filedialog.askdirectory(
            title=title,
            initialdir=initial_directory,
            mustexist=True,
            parent=self.root,
        )
        if not selected:
            self.status_var.set("Dropbox connection has not been configured")
            return

        selected_path = Path(selected).expanduser()
        if not selected_path.is_dir():
            messagebox.showerror(
                "Farm Render Manager",
                f"The selected Dropbox folder does not exist:\n{selected_path}",
                parent=self.root,
            )
            return

        try:
            save_dropbox_folder(selected_path, self.settings_path)
        except Exception as error:
            messagebox.showerror(
                "Farm Render Manager",
                f"Could not save the local configuration:\n{error}",
                parent=self.root,
            )
            self.status_var.set(f"Could not save configuration: {error}")
            return

        self._set_repository_connected(selected_path)

    def _set_repository_connected(self, dropbox_folder: Path) -> None:
        self.repository_path = dropbox_folder
        self.repository_status_var.set("Repository: Connected")
        self.repository_status_label.configure(style="RepositoryConnected.TLabel")
        self.status_var.set(f"Connected to Dropbox folder: {dropbox_folder}")
        self._refresh_jobs()

    def _refresh_jobs(self) -> bool:
        if self.repository_path is None:
            self.status_var.set("Connect a Dropbox repository before refreshing")
            return False

        selected_job_keys = tuple(
            (job.project.casefold(), job.job_id)
            for item_id in self.job_tree.selection()
            if (job := self._jobs_by_item.get(item_id)) is not None
        )
        selected_worker_keys = tuple(
            (worker.project.casefold(), worker.worker_name.casefold(), worker.session_id)
            for item_id in self.worker_tree.selection()
            if (worker := self._workers_by_item.get(item_id)) is not None
        )

        try:
            self._update_project_choices()
            jobs, workers = self._load_manager_snapshot(self.repository_path)
            groups = self._load_shared_job_groups()
            schedules = self._load_shared_schedules()
        except Exception as error:
            self.status_var.set(f"Could not load render jobs: {error}")
            messagebox.showerror(
                "Farm Render Manager",
                f"Could not load render jobs:\n{error}",
                parent=self.root,
            )
            return False

        self.all_jobs = jobs
        self.all_workers = workers
        self.all_job_groups = groups
        self.all_schedules = schedules
        self._job_groups_generation += 1
        self._apply_project_filter(selected_job_keys, selected_worker_keys)
        unreadable_count = sum(job.load_error is not None for job in jobs)
        warning = (
            f" ({unreadable_count} with incomplete metadata)"
            if unreadable_count
            else ""
        )
        self.status_var.set(
            f"Loaded {len(jobs)} render jobs and {len(workers)} workers{warning}"
        )
        self.last_update_var.set(
            f"Last update: {datetime.now().astimezone().strftime('%H:%M:%S')}"
        )
        return True

    def _load_shared_job_groups(self) -> list[JobGroup]:
        dispatcher = getattr(self, "dispatcher_read_client", None)
        return get_job_groups(dispatcher) if dispatcher is not None else []

    def _load_shared_schedules(self) -> list[RenderSchedule]:
        dispatcher = getattr(self, "dispatcher_read_client", None)
        if dispatcher is None or not callable(getattr(dispatcher, "list_schedules", None)):
            return []
        return get_schedules(dispatcher)

    def _load_manager_snapshot(
        self,
        repository_path: Path,
    ) -> tuple[list[RenderJob], list[WorkerRecord]]:
        dispatcher_read_client = getattr(
            self,
            "dispatcher_read_client",
            getattr(self, "dispatcher_client", None),
        )
        if dispatcher_read_client is None:
            return (
                get_all_render_jobs(repository_path),
                list_render_workers(repository_path),
            )
        jobs = get_cloud_render_jobs(dispatcher_read_client, repository_path)
        workers = get_cloud_render_workers(
            dispatcher_read_client,
            repository_path,
            jobs,
        )
        return jobs, workers

    def _on_manual_refresh_clicked(self) -> None:
        if self._refresh_feedback_after_id is not None:
            self.root.after_cancel(self._refresh_feedback_after_id)
            self._refresh_feedback_after_id = None

        self.refresh_button.configure(
            text="Refreshing...",
            state="disabled",
            style="Deadline.TButton",
        )
        self.status_var.set("Refreshing render jobs...")
        self.root.update_idletasks()

        succeeded = self._refresh_jobs()
        if succeeded:
            self.refresh_button.configure(
                text="Refreshed  ✓",
                state="normal",
                style="RefreshSuccess.TButton",
            )
        else:
            self.refresh_button.configure(
                text="Refresh failed",
                state="normal",
                style="RefreshFailed.TButton",
            )
        self._refresh_feedback_after_id = self.root.after(
            1_500,
            self._reset_refresh_button,
        )

    def _reset_refresh_button(self) -> None:
        self._refresh_feedback_after_id = None
        self.refresh_button.configure(
            text="Refresh",
            state="normal",
            style="Deadline.TButton",
        )

    def _on_auto_refresh_toggled(self) -> None:
        enabled = self.auto_refresh_var.get()
        try:
            save_auto_refresh_enabled(enabled, self.settings_path)
        except Exception as error:
            messagebox.showerror(
                "Farm Render Manager",
                f"Could not save the auto-refresh setting:\n{error}",
                parent=self.root,
            )
            self.status_var.set(f"Could not save auto-refresh setting: {error}")
            self.auto_refresh_var.set(self.auto_refresh_worker.running)
            return

        if enabled:
            self.auto_refresh_worker.start()
            self.status_var.set(
                "Auto-refresh enabled (every "
                f"{self.auto_refresh_interval_var.get()})"
            )
        else:
            self.auto_refresh_worker.stop()
            self.status_var.set("Auto-refresh disabled")

    def _on_auto_refresh_interval_selected(
        self,
        _event: tk.Event[tk.Misc] | None = None,
    ) -> None:
        previous_minutes = int(self.auto_refresh_worker.interval_seconds / 60)
        try:
            minutes = parse_auto_refresh_interval(
                self.auto_refresh_interval_var.get()
            )
            save_auto_refresh_interval_minutes(minutes, self.settings_path)
        except Exception as error:
            self.auto_refresh_interval_var.set(
                format_auto_refresh_interval(previous_minutes)
            )
            messagebox.showerror(
                "Farm Render Manager",
                f"Could not save the auto-refresh interval:\n{error}",
                parent=self.root,
            )
            self.status_var.set(
                f"Could not save auto-refresh interval: {error}"
            )
            return

        was_running = self.auto_refresh_worker.running
        if was_running:
            self.auto_refresh_worker.stop()
        self.auto_refresh_worker.set_interval_seconds(minutes * 60)
        if was_running and self.auto_refresh_var.get():
            self.auto_refresh_worker.start()
        self.status_var.set(
            f"Auto-refresh interval set to {format_auto_refresh_interval(minutes)}"
        )

    def _schedule_auto_refresh_poll(self) -> None:
        self._auto_refresh_after_id = self.root.after(
            250,
            self._poll_auto_refresh_results,
        )

    def _schedule_render_time_refresh(self) -> None:
        self._render_time_after_id = self.root.after(
            RENDER_TIME_REFRESH_MILLISECONDS,
            self._refresh_render_time_cells,
        )

    def _refresh_render_time_cells(self) -> None:
        self._render_time_after_id = None
        if self._closing:
            return

        now_utc = datetime.now(timezone.utc)
        for item_id, job in self._jobs_by_item.items():
            if job.status.casefold() != "rendering":
                continue
            self.job_tree.set(
                item_id,
                "render_time",
                format_render_time(
                    job.render_started_utc,
                    job.render_finished_utc,
                    running=True,
                    now_utc=now_utc,
                ),
            )
        self._schedule_render_time_refresh()

    def _poll_auto_refresh_results(self) -> None:
        self._auto_refresh_after_id = None
        if self._closing:
            return

        while True:
            try:
                result = self._auto_refresh_results.get_nowait()
            except Empty:
                break

            if not self.auto_refresh_var.get():
                continue
            if self.repository_path != result.repository_path:
                continue
            if self._group_busy or self._rerender_busy or self._schedule_busy:
                continue
            if result.generation is not None and result.generation != self._job_groups_generation:
                continue
            if result.error is not None:
                self.status_var.set(f"Auto-refresh failed: {result.error}")
                continue

            selected_job_keys = tuple(
                (job.project.casefold(), job.job_id)
                for item_id in self.job_tree.selection()
                if (job := self._jobs_by_item.get(item_id)) is not None
            )
            selected_worker_keys = tuple(
                (
                    worker.project.casefold(),
                    worker.worker_name.casefold(),
                    worker.session_id,
                )
                for item_id in self.worker_tree.selection()
                if (worker := self._workers_by_item.get(item_id)) is not None
            )
            jobs = list(result.jobs)
            workers = list(result.workers)
            self.all_jobs = jobs
            self.all_workers = workers
            if result.groups is not None:
                self.all_job_groups = list(result.groups)
            if result.schedules is not None:
                self.all_schedules = list(result.schedules)
            try:
                self._update_project_choices()
            except (OSError, ValueError) as error:
                self.status_var.set(f"Dropbox projects unavailable: {error}")
                continue
            self._apply_project_filter(selected_job_keys, selected_worker_keys)
            unreadable_count = sum(job.load_error is not None for job in jobs)
            warning = (
                f" ({unreadable_count} with incomplete metadata)"
                if unreadable_count
                else ""
            )
            self.status_var.set(
                f"Auto-refreshed {len(jobs)} render jobs and "
                f"{len(workers)} workers{warning}"
            )
            self.last_update_var.set(
                "Last update: "
                f"{datetime.now().astimezone().strftime('%H:%M:%S')}"
            )

        self._schedule_auto_refresh_poll()

    def _apply_project_filter(
        self,
        selected_job_keys: tuple[JobSelectionKey, ...] = (),
        selected_worker_keys: tuple[WorkerSelectionKey, ...] = (),
    ) -> None:
        selected_project = self.project_var.get()
        if self.view_mode == SCHEDULES_VIEW:
            group_projects = {
                group.group_id: {job.project for job in self.all_jobs if job.job_id in group.job_ids}
                for group in self.all_job_groups
            }
            self._set_schedules(
                schedule for schedule in self.all_schedules
                if selected_project == PROJECT_CHOICES[0]
                or selected_project in group_projects.get(schedule.group_id, set())
            )
            return
        if self.view_mode == WORKERS_VIEW:
            visible_workers = (
                self.all_workers
                if selected_project == PROJECT_CHOICES[0]
                else [
                    worker
                    for worker in self.all_workers
                    if worker.project == selected_project
                ]
            )
            self.set_workers(visible_workers, selected_worker_keys)
            return

        visible_jobs = (
            self.all_jobs
            if selected_project == PROJECT_CHOICES[0]
            else [
                job for job in self.all_jobs if job.project == selected_project
            ]
        )
        if self.job_sort_column is not None:
            visible_jobs = sort_render_jobs(
                visible_jobs,
                self.job_sort_column,
                self.job_sort_descending,
            )
        self.set_jobs(visible_jobs, selected_job_keys)

    def _queue_job_sort(self, column: str) -> None:
        """Let Tk finish the heading release before rebuilding the job rows."""
        self.root.after_idle(self._sort_jobs_by_column, column)

    def _sort_jobs_by_column(self, column: str) -> None:
        selected_job_keys = tuple(
            (job.project.casefold(), job.job_id)
            for item_id in self.job_tree.selection()
            if (job := self._jobs_by_item.get(item_id)) is not None
        )
        if column == self.job_sort_column:
            self.job_sort_descending = not self.job_sort_descending
        else:
            self.job_sort_column = column
            self.job_sort_descending = default_sort_descending(column)

        self._update_job_sort_headings()
        self._apply_project_filter(selected_job_keys)

    def _update_job_sort_headings(self) -> None:
        for column in JOB_COLUMNS:
            marker = ""
            if column.key == self.job_sort_column:
                marker = " \u25bc" if self.job_sort_descending else " \u25b2"
            self.job_tree.heading(column.key, text=f"{column.heading}{marker}")
            if column.key == "job_name":
                self.job_tree.heading("#0", text=f"{column.heading}{marker}")

    def set_jobs(
        self,
        jobs: Iterable[RenderJob],
        selected_job_keys: tuple[JobSelectionKey, ...] = (),
    ) -> None:
        """Render shared folders and their jobs, preserving this view's state."""
        selected_group_ids = {
            self._groups_by_item[item].group_id
            for item in self.job_tree.selection() if item in self._groups_by_item
        }
        for item, group in self._groups_by_item.items():
            if self.job_tree.item(item, "open"):
                self._open_job_groups.add(group.group_id)
            else:
                self._open_job_groups.discard(group.group_id)
        previous_yview = self.job_tree.yview()
        self.job_tree.delete(*self.job_tree.get_children())
        self._jobs_by_item.clear()
        self._groups_by_item.clear()
        self.details_title_var.set("Job Details - No Job Selected")
        self.set_job_details(None)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self.log_source_var.set("Waiting for selection")
        job_list = list(jobs)
        items_by_job_key: dict[JobSelectionKey, str] = {}
        visible_ids = {job.job_id for job in job_list if job.control_source == "cloud"}
        group_for_job: dict[str, str] = {}
        groups = sorted(self.all_job_groups, key=lambda group: (group.name.casefold(), group.group_id),
                        reverse=self.job_sort_column == "job_name" and self.job_sort_descending)
        for group in groups:
            members = visible_ids.intersection(group.job_ids)
            if not members and self.project_var.get() != PROJECT_CHOICES[0]:
                continue
            item = self.job_tree.insert(
                "", "end", iid=f"group:{group.group_id}", text=group.name,
                image=self._job_folder_image,
                values=(group.name, "", "", f"{len(members)} jobs", "", "", "", "", ""),
                open=group.group_id in self._open_job_groups, tags=("job_group",),
            )
            self._groups_by_item[item] = group
            for job_id in members:
                group_for_job[job_id] = item

        for job in job_list:
            worker = job.worker if job.status.casefold() == "rendering" else ""
            user = job.submitted_user or job.submitted_by
            values = (
                job.job_name,
                worker,
                user,
                job.status.title(),
                format_render_time(
                    job.render_started_utc,
                    job.render_finished_utc,
                    running=job.status.casefold() == "rendering",
                ),
                job.error_count,
                format_cloud_render_progress(job),
                format_submitted_pacific(job.submitted_utc),
                format_submitted_pacific(job.render_finished_utc),
            )
            tag = self._status_tag(job.status)
            item_id = self.job_tree.insert(
                group_for_job.get(job.job_id, "") if job.control_source == "cloud" else "",
                "end",
                text=job.job_name,
                values=values,
                tags=(tag,) if tag else (),
            )
            self._jobs_by_item[item_id] = job
            items_by_job_key[(job.project.casefold(), job.job_id)] = item_id

        self._update_summary(job_list)
        restored_items = [
            items_by_job_key[key]
            for key in selected_job_keys
            if key in items_by_job_key
            and self._job_item_is_visible(items_by_job_key[key])
        ]
        restored_items.extend(
            item for item, group in self._groups_by_item.items()
            if group.group_id in selected_group_ids
        )
        if restored_items:
            self.job_tree.selection_set(restored_items)
            self.job_tree.focus(restored_items[0])
            self._on_job_selected(None)
        if previous_yview:
            self.job_tree.yview_moveto(previous_yview[0])

    def _job_item_is_visible(self, item: str) -> bool:
        parent = self.job_tree.parent(item)
        return not parent or parent not in self._groups_by_item or bool(self.job_tree.item(parent, "open"))

    def _save_job_group_view(self) -> None:
        try:
            save_open_job_groups(self._open_job_groups, self.settings_path)
        except (OSError, ValueError) as error:
            self.status_var.set(f"Could not remember expanded folders: {error}")

    def _on_job_group_opened(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        group = self._groups_by_item.get(self.job_tree.focus())
        if group is not None:
            self._open_job_groups.add(group.group_id)
            self._save_job_group_view()

    def _on_job_group_closed(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        item = self.job_tree.focus()
        group = self._groups_by_item.get(item)
        if group is not None:
            self._open_job_groups.discard(group.group_id)
            children = self.job_tree.get_children(item)
            selected_children = set(children).intersection(self.job_tree.selection())
            if selected_children:
                self.job_tree.selection_remove(*selected_children)
                self.job_tree.selection_add(item)
            self._save_job_group_view()

    def set_workers(
        self,
        workers: Iterable[WorkerRecord],
        selected_worker_keys: tuple[WorkerSelectionKey, ...] = (),
    ) -> None:
        self.worker_tree.delete(*self.worker_tree.get_children())
        self._workers_by_item.clear()
        self.details_title_var.set("Worker Details - No Worker Selected")
        self.set_worker_details(None)
        self._set_log_text("", "Waiting for selection")
        # An auto-refresh already in flight may still contain the deleted row.
        # Suppress only that check-in; a returning worker must appear normally.
        removed_checkins = self._removed_worker_checkins
        worker_list = [
            worker for worker in workers
            if (worker.worker_name, worker.last_heartbeat_utc) not in removed_checkins
        ]
        items_by_worker_key: dict[WorkerSelectionKey, str] = {}

        for worker in worker_list:
            values = (
                worker.worker_name,
                _format_gpu_summary(get_worker_gpus(worker)),
                worker.project,
                worker.status_label,
                worker.current_job_label,
                worker.last_seen_label,
                worker.worker_git_commit[:8] or "Unknown",
            )
            item_id = self.worker_tree.insert(
                "",
                "end",
                values=values,
                tags=(self._worker_status_tag(worker),),
            )
            self._workers_by_item[item_id] = worker
            key = (
                worker.project.casefold(),
                worker.worker_name.casefold(),
                worker.session_id,
            )
            items_by_worker_key[key] = item_id

        self._update_worker_summary(worker_list)
        restored_items = [
            items_by_worker_key[key]
            for key in selected_worker_keys
            if key in items_by_worker_key
        ]
        if restored_items:
            selected_item = restored_items[0]
            self.worker_tree.selection_set(selected_item)
            self.worker_tree.focus(selected_item)
            self.worker_tree.see(selected_item)
            self._on_worker_selected(None)

    def set_worker_details(self, worker: WorkerRecord | None) -> None:
        self.job_detail_tree.delete(*self.job_detail_tree.get_children())
        if worker is None:
            self.detail_count_var.set("0 properties")
            return

        gpu_details = tuple(
            (f"GPU {number}", f"{model} · {vram_mib:,} MiB")
            for number, (model, vram_mib) in enumerate(get_worker_gpus(worker), 1)
        )
        sections = (
            (
                "Worker",
                (
                    ("Worker Name", worker.worker_name),
                    ("Machine Name", worker.machine_name or "Unknown"),
                    ("Project", worker.project),
                    ("Status", worker.status_label),
                    ("Last Seen", worker.last_seen_label),
                    ("Stop Requested", "Yes" if worker.stop_requested else "No"),
                    *gpu_details,
                ),
            ),
            (
                "Current Job",
                (
                    ("Job ID", worker.current_job_id or "—"),
                    ("Shot", worker.shot_name or "—"),
                    ("Version", worker.render_version or "—"),
                    ("Render Setting", worker.render_setting or "—"),
                ),
            ),
            (
                "Session",
                (
                    ("Session ID", worker.session_id or "Unknown"),
                    ("Process ID", str(worker.process_id or "Unknown")),
                    ("Started UTC", worker.started_utc or "Unknown"),
                    ("Last Heartbeat UTC", worker.last_heartbeat_utc or "Unknown"),
                    ("Git Branch", worker.worker_git_branch or "Unknown"),
                    ("Git Commit", worker.worker_git_commit or "Unknown"),
                    (
                        "Status Source",
                        "Cloudflare D1"
                        if worker.raw_data.get("control_source") == "cloud"
                        else str(worker.status_file),
                    ),
                    (
                        "STOP Source",
                        "Cloudflare D1"
                        if worker.raw_data.get("control_source") == "cloud"
                        else str(worker.stop_file),
                    ),
                ),
            ),
        )

        property_count = 0
        for section_name, details in sections:
            section_item = self.job_detail_tree.insert(
                "",
                "end",
                text=section_name,
                values=("",),
                tags=("section",),
                open=True,
            )
            for property_name, value in details:
                status_tag = (
                    self._worker_status_tag(worker)
                    if property_name == "Status"
                    else ""
                )
                self.job_detail_tree.insert(
                    section_item,
                    "end",
                    text=property_name,
                    values=(value,),
                    tags=(status_tag,) if status_tag else (),
                )
                property_count += 1

        suffix = "property" if property_count == 1 else "properties"
        self.detail_count_var.set(f"{property_count} {suffix}")

    def _update_worker_summary(self, workers: list[WorkerRecord]) -> None:
        online = sum(not worker.stale for worker in workers)
        rendering = sum(
            not worker.stale and worker.status == "rendering"
            for worker in workers
        )
        stopping = sum(
            not worker.stale
            and (
                worker.stop_requested
                or worker.status == "stopping_after_current_job"
            )
            for worker in workers
        )
        stale = sum(worker.stale for worker in workers)
        self.summary_var.set(
            f"Workers: {len(workers)}    Online: {online}    "
            f"Rendering: {rendering}    Stopping: {stopping}    Stale: {stale}"
        )

    @staticmethod
    def _worker_status_tag(worker: WorkerRecord) -> str:
        if worker.stale:
            return "stale"
        if worker.stop_requested or worker.status == "stopping_after_current_job":
            return "stopping"
        if worker.status == "rendering":
            return "rendering"
        return "waiting"

    def _set_log_text(self, text: str, source: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        if text:
            self.log_text.insert("1.0", text)
        self.log_text.configure(state="disabled")
        self.log_source_var.set(source)

    def set_job_details(self, job: RenderJob | None) -> None:
        """Display grouped property rows for the selected render job."""
        self.job_detail_tree.delete(*self.job_detail_tree.get_children())
        if job is None:
            self.detail_count_var.set("0 properties")
            return

        property_count = 0
        for section in get_render_job_details(job):
            section_item = self.job_detail_tree.insert(
                "",
                "end",
                text=section.name,
                values=("",),
                tags=("section",),
                open=True,
            )
            for detail in section.details:
                status_tag = ""
                if detail.property_name in {"Status", "Result Status"}:
                    status_tag = self._status_tag(detail.value)
                self.job_detail_tree.insert(
                    section_item,
                    "end",
                    text=detail.property_name,
                    values=(detail.value,),
                    tags=(status_tag,) if status_tag else (),
                )
                property_count += 1

        suffix = "property" if property_count == 1 else "properties"
        self.detail_count_var.set(f"{property_count} {suffix}")

    def _update_summary(self, jobs: list[RenderJob]) -> None:
        counts = Counter(self._status_tag(job.status) for job in jobs)
        self.summary_var.set(
            f"Jobs: {len(jobs)}    Queued: {counts['queued']}    "
            f"Rendering: {counts['rendering']}    Completed: {counts['done']}    "
            f"Failed: {counts['failed']}"
        )

    @staticmethod
    def _status_tag(status: str) -> str:
        normalized = status.strip().lower()
        if normalized in {"submitting", "queue", "queued", "pending"}:
            return "queued"
        if normalized in {"rendering", "running", "active"}:
            return "rendering"
        if normalized in {"done", "complete", "completed", "success"}:
            return "done"
        if normalized in {"failed", "failure", "error"}:
            return "failed"
        return ""

    def _on_job_selected(self, _event: tk.Event[tk.Misc]) -> None:
        if self.view_mode != JOBS_VIEW:
            return
        selection = self.job_tree.selection()
        if not selection:
            return
        selected_jobs = self._selected_jobs()
        job = selected_jobs[0] if selected_jobs else None
        if job is None:
            group = self._groups_by_item.get(selection[0])
            if group is not None:
                self.details_title_var.set(f"Group - {group.name}")
                self.set_job_details(None)
                for name, value in (("Group Name", group.name), ("Render Jobs", len(group.job_ids)),
                                    ("Shared", "All Managers")):
                    self.job_detail_tree.insert("", "end", text=name, values=(value,))
                self.detail_count_var.set("3 properties")
                self._set_log_text("", f"{group.name} ({len(group.job_ids)} jobs)")
                self.status_var.set(f"Selected group: {group.name}")
            return
        job_item = next(item for item in selection if self._jobs_by_item.get(item) is job)
        dispatcher_read_client = getattr(
            self,
            "dispatcher_read_client",
            getattr(self, "dispatcher_client", None),
        )
        if job.control_source == "cloud" and dispatcher_read_client is not None:
            try:
                job = hydrate_cloud_render_job(
                    job,
                    dispatcher_read_client,
                    self.repository_path or Path("."),
                )
            except Exception as error:
                self.status_var.set(
                    f"Could not load complete D1 details for {job.job_name}: {error}"
                )
            else:
                self._jobs_by_item[job_item] = job
        name = job.job_name or "Unnamed Job"
        selection_count = len(selected_jobs)
        suffix = f" (+{selection_count - 1} selected)" if selection_count > 1 else ""
        self.details_title_var.set(f"Job Details - {name}{suffix}")
        self.set_job_details(job)
        try:
            log_text = get_render_log(job)
        except Exception as error:
            log_text = f"Could not load render log for {name}:\n{error}"
            self.status_var.set(f"Could not load render log: {error}")
        else:
            self.status_var.set(f"Selected job: {name}")

        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.insert("1.0", log_text)
        self.log_text.configure(state="disabled")
        self.log_text.see("end")
        self.log_text.yview_moveto(1.0)
        self.log_source_var.set(f"{name}{suffix}")

    def _show_job_context_menu(self, event: tk.Event[tk.Misc]) -> str:
        row_id = self.job_tree.identify_row(event.y)
        if not row_id:
            return "break"
        if row_id not in self.job_tree.selection():
            self.job_tree.selection_set(row_id)
        self.job_tree.focus(row_id)
        if row_id in self._groups_by_item:
            can_edit = (
                len(self.job_tree.selection()) == 1
                and getattr(self, "dispatcher_client", None) is not None
                and not self._group_busy
                and not self._rerender_busy
            )
            for index in (0, 1):
                self.group_context_menu.entryconfigure(index, state="normal" if can_edit else "disabled")
            self.group_context_menu.entryconfigure(
                self._rerender_group_menu_index,
                state="normal" if can_edit and self.repository_path is not None
                and bool(self._groups_by_item[row_id].job_ids) else "disabled",
            )
            self.group_context_menu.entryconfigure(
                self._schedule_group_menu_index,
                state="normal" if can_edit and not self._schedule_busy else "disabled",
            )
            try:
                self.group_context_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.group_context_menu.grab_release()
            return "break"
        selected_jobs = self._selected_jobs()
        can_control = (
            bool(selected_jobs)
            and getattr(self, "dispatcher_client", None) is not None
            and all(job.control_source == "cloud" for job in selected_jobs)
        )
        self.job_context_menu.entryconfigure(
            self._stop_job_menu_index,
            state="normal" if can_control and all(
                job.status in {"queued", "rendering"} for job in selected_jobs
            ) else "disabled",
        )
        self.job_context_menu.entryconfigure(
            self._requeue_job_menu_index,
            state="normal" if can_control and all(
                job.status in {"queued", "rendering", "failed", "canceled"}
                for job in selected_jobs
            ) else "disabled",
        )
        self.job_context_menu.entryconfigure(
            self._rerender_job_menu_index,
            state="normal" if (
                can_control
                and len(selected_jobs) == 1
                and selected_jobs[0].status == "complete"
                and selected_jobs[0].job_data.get("job_type")
                == "unreal_movie_render_graph"
                and self.repository_path is not None
                and not self._rerender_busy
                and not self._group_busy
            ) else "disabled",
        )
        can_recover_stalled = (
            bool(selected_jobs)
            and getattr(self, "dispatcher_client", None) is not None
            and all(
                job.control_source != "cloud"
                and job.queue_name == IS_RENDERING_FOLDER
                and str(
                    job.job_data.get(DISPATCHER_COORDINATION_FIELD) or ""
                ).casefold()
                == CLOUD_DISPATCHER_COORDINATION
                for job in selected_jobs
            )
        )
        can_resubmit = bool(selected_jobs) and all(
            job.queue_name == RENDER_FAILED_FOLDER for job in selected_jobs
        )
        can_clear_blacklist = (
            bool(selected_jobs)
            and all(job.queue_name != IS_RENDERING_FOLDER for job in selected_jobs)
            and any(
                bool(job.job_data.get(BLACKLISTED_WORKERS_FIELD))
                for job in selected_jobs
            )
        )
        only_jobs = len(selected_jobs) == len(self.job_tree.selection())
        self.job_context_menu.entryconfigure(
            self._group_jobs_menu_index,
            state="normal" if can_control and only_jobs and len(selected_jobs) >= 2
            and not self._group_busy and not self._rerender_busy else "disabled",
        )
        grouped_ids = {job_id for group in self.all_job_groups for job_id in group.job_ids}
        self.job_context_menu.entryconfigure(
            self._remove_from_group_menu_index,
            state="normal" if can_control and only_jobs and not self._group_busy and not self._rerender_busy
            and any(job.job_id in grouped_ids for job in selected_jobs) else "disabled",
        )
        self.job_context_menu.entryconfigure(
            self._recover_stalled_job_menu_index,
            state="normal" if can_recover_stalled else "disabled",
        )
        self.job_context_menu.entryconfigure(
            self._resubmit_job_menu_index,
            state="normal" if can_resubmit else "disabled",
        )
        self.job_context_menu.entryconfigure(
            self._clear_blacklist_menu_index,
            state="normal" if can_clear_blacklist else "disabled",
        )
        try:
            self.job_context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.job_context_menu.grab_release()
        return "break"

    def _on_worker_selected(self, _event: tk.Event[tk.Misc] | None) -> None:
        selection = self.worker_tree.selection()
        if not selection:
            return
        worker = self._workers_by_item.get(selection[0])
        if worker is None:
            return

        self.details_title_var.set(f"Worker Details - {worker.worker_name}")
        self.set_worker_details(worker)
        heartbeat_text = json.dumps(worker.raw_data, indent=4, ensure_ascii=False)
        if worker.load_error:
            heartbeat_text = (
                f"Could not read worker status:\n{worker.load_error}\n\n"
                f"Status file: {worker.status_file}"
            )
        self._set_log_text(heartbeat_text, worker.worker_name)
        self.status_var.set(
            f"Selected worker: {worker.worker_name} ({worker.status_label})"
        )

    def _show_worker_context_menu(self, event: tk.Event[tk.Misc]) -> str:
        row_id = self.worker_tree.identify_row(event.y)
        if not row_id:
            return "break"
        self.worker_tree.selection_set(row_id)
        self.worker_tree.focus(row_id)
        self._on_worker_selected(None)
        worker = self._workers_by_item.get(row_id)
        menu_state = (
            "disabled"
            if worker is None or worker.stop_requested
            else "normal"
        )
        self.worker_context_menu.entryconfigure(0, state=menu_state)
        self.worker_context_menu.entryconfigure(
            self._remove_worker_menu_index,
            state="normal" if self._can_remove_stale_worker(worker) else "disabled",
        )
        try:
            self.worker_context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.worker_context_menu.grab_release()
        return "break"

    def _can_remove_stale_worker(self, worker: WorkerRecord | None) -> bool:
        return (
            worker is not None
            and worker.stale
            and worker.raw_data.get("control_source") == "cloud"
            and self.dispatcher_client is not None
        )

    def _remove_selected_stale_worker(self) -> None:
        selection = self.worker_tree.selection()
        if not selection:
            return
        worker = self._workers_by_item.get(selection[0])
        if not self._can_remove_stale_worker(worker):
            return
        assert worker is not None
        assert self.dispatcher_client is not None
        try:
            self.dispatcher_client.remove_stale_worker(
                worker.worker_name,
                expected_last_seen_at=worker.last_heartbeat_utc,
            )
        except Exception as error:
            messagebox.showerror(
                "Remove Stale Worker",
                f"Could not remove {worker.worker_name}:\n{error}",
                parent=self.root,
            )
            self.status_var.set(f"Could not remove {worker.worker_name}: {error}")
            return

        self._removed_worker_checkins.add(
            (worker.worker_name, worker.last_heartbeat_utc)
        )
        self.all_workers = [
            candidate for candidate in self.all_workers
            if (candidate.worker_name, candidate.last_heartbeat_utc)
            not in self._removed_worker_checkins
        ]
        self._apply_project_filter()
        self.status_var.set(
            f"Removed stale worker {worker.worker_name}. "
            "It will reappear if it checks in again."
        )

    def _stop_selected_worker(self) -> None:
        selection = self.worker_tree.selection()
        if not selection:
            return
        worker = self._workers_by_item.get(selection[0])
        if worker is None:
            return

        active_job_note = (
            "\n\nThe worker will interrupt its current render, return the job "
            "to the queue, and then stop."
            if worker.current_job_id or worker.status == "rendering"
            else "\n\nThe waiting worker will stop without claiming another job."
        )
        if worker.stale:
            active_job_note = (
                "\n\nThis worker is stale. The STOP request will remain pending "
                "and will be honored if that worker returns."
            )
        confirmed = messagebox.askyesno(
            "STOP Render Worker",
            f'Request that "{worker.worker_name}" stop?'
            f"{active_job_note}",
            icon="warning",
            default="no",
            parent=self.root,
        )
        if not confirmed:
            return

        cloud_error: Exception | None = None
        cloud_stop_confirmed = False
        dispatcher_client = getattr(self, "dispatcher_client", None)
        if dispatcher_client is not None:
            try:
                dispatcher_client.request_worker_stop(worker.worker_name)
                cloud_stop_confirmed = True
            except Exception as error:
                cloud_error = error

        if cloud_stop_confirmed:
            self.status_var.set(
                f"STOP requested for {worker.worker_name} through the Cloud "
                "Dispatcher"
            )
            self._refresh_jobs()
            return

        if getattr(worker, "raw_data", {}).get("control_source") == "cloud":
            messagebox.showerror(
                "STOP Render Worker",
                "The Cloud Dispatcher did not accept the STOP request. No "
                "Dropbox STOP marker was created because D1 is authoritative.\n\n"
                f"Cloud error: {cloud_error}",
                parent=self.root,
            )
            self.status_var.set(
                f"Could not stop {worker.worker_name} through D1: {cloud_error}"
            )
            return

        try:
            stop_file = create_worker_stop_request(
                worker.farm_root,
                worker.worker_name,
            )
        except Exception as error:
            messagebox.showerror(
                "STOP Render Worker",
                f"Could not create the STOP marker:\n{error}",
                parent=self.root,
            )
            self.status_var.set(f"Could not stop {worker.worker_name}: {error}")
            return

        if dispatcher_client is None:
            self.status_var.set(
                f"STOP marker created for legacy worker {worker.worker_name}: "
                f"{stop_file.name}"
            )
        else:
            self.status_var.set(
                f"Cloud STOP failed for {worker.worker_name}; fallback marker "
                f"created: {stop_file.name}. Cloud error: {cloud_error}"
            )
        self._refresh_jobs()

    def _select_all_jobs(
        self,
        _event: tk.Event[tk.Misc] | None = None,
    ) -> str:
        if self.view_mode != JOBS_VIEW:
            return "break"
        items = [item for item in self._jobs_by_item if self._job_item_is_visible(item)]
        if items:
            self.job_tree.selection_set(items)
            self.job_tree.focus(items[0])
            self._on_job_selected(None)
        return "break"

    def _clear_job_selection(self) -> None:
        if self.view_mode == SCHEDULES_VIEW:
            self.schedule_tree.selection_remove(self.schedule_tree.selection())
            self._on_schedule_selected()
            return
        if self.view_mode == WORKERS_VIEW:
            self.worker_tree.selection_remove(self.worker_tree.selection())
            self.details_title_var.set("Worker Details - No Worker Selected")
            self.set_worker_details(None)
            self._set_log_text("", "Waiting for selection")
            return
        self.job_tree.selection_remove(self.job_tree.selection())
        self.details_title_var.set("Job Details - No Job Selected")
        self.set_job_details(None)
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self.log_source_var.set("Waiting for selection")

    def _on_delete_key(self, _event: tk.Event[tk.Misc]) -> str:
        if self.view_mode == JOBS_VIEW:
            self._delete_selected_jobs()
        return "break"

    def _recover_selected_stalled_jobs(self) -> None:
        selected_jobs = self._selected_jobs()
        if not selected_jobs:
            return
        if any(
            job.queue_name != IS_RENDERING_FOLDER
            or str(
                job.job_data.get(DISPATCHER_COORDINATION_FIELD) or ""
            ).casefold()
            != CLOUD_DISPATCHER_COORDINATION
            for job in selected_jobs
        ):
            messagebox.showerror(
                "Recover Stalled Render Job",
                "Only Cloud-coordinated jobs in 02_IsRendering can be recovered.",
                parent=self.root,
            )
            return
        if getattr(self, "dispatcher_client", None) is None:
            messagebox.showerror(
                "Recover Stalled Render Job",
                "The Manager Cloud Dispatcher key is not configured.",
                parent=self.root,
            )
            return

        if len(selected_jobs) == 1:
            prompt = (
                f'Recover stalled render job "{selected_jobs[0].job_name}"?'
            )
        else:
            prompt = f"Recover {len(selected_jobs)} stalled render jobs?"
        prompt += (
            "\n\nRecovery is allowed only when D1 confirms that the old worker "
            "lease has expired and no worker currently owns the job. The original "
            "job ID, version, blacklist, logs, and render outputs are preserved."
            "\n\nOnce returned to 01_NeedsRendering, an eligible worker may claim "
            "the job immediately."
        )
        if not messagebox.askyesno(
            "Recover Stalled Render Job",
            prompt,
            icon="warning",
            default="no",
            parent=self.root,
        ):
            return

        auto_refresh_was_running = self.auto_refresh_worker.running
        if auto_refresh_was_running:
            self.auto_refresh_worker.stop()
        self.status_var.set("Recovering selected stalled render jobs...")
        self.root.update_idletasks()

        destinations: list[Path] = []
        errors: list[str] = []
        for job in selected_jobs:
            try:
                destinations.append(
                    recover_stalled_render_job(job, self.dispatcher_client)
                )
            except Exception as error:
                errors.append(f"{job.job_name}: {error}")

        self._refresh_jobs()
        if auto_refresh_was_running and self.auto_refresh_var.get():
            self.auto_refresh_worker.start()

        if errors:
            messagebox.showerror(
                "Recover Stalled Render Job",
                "\n".join(errors),
                parent=self.root,
            )
            self.status_var.set(
                f"Recovered {len(destinations)} stalled jobs with "
                f"{len(errors)} errors"
            )
            return

        suffix = "job" if len(destinations) == 1 else "jobs"
        self.status_var.set(
            f"Recovered {len(destinations)} stalled render {suffix} to "
            "01_NeedsRendering"
        )

    def _selected_jobs(self) -> list[RenderJob]:
        if getattr(self, "view_mode", JOBS_VIEW) != JOBS_VIEW:
            return []
        return [
            job
            for item_id in self.job_tree.selection()
            if (job := self._jobs_by_item.get(item_id)) is not None
            and (not getattr(self, "_groups_by_item", None) or self._job_item_is_visible(item_id))
        ]

    def _stop_selected_jobs(self) -> None:
        self._control_selected_jobs(action="stop")

    def _requeue_selected_jobs(self) -> None:
        self._control_selected_jobs(action="requeue")

    def _control_selected_jobs(self, *, action: str) -> None:
        selected_jobs = self._selected_jobs()
        if not selected_jobs:
            return
        title = "Stop Job" if action == "stop" else "Requeue Job"
        allowed = (
            {"queued", "rendering"} if action == "stop"
            else {"queued", "rendering", "failed", "canceled"}
        )
        if (
            getattr(self, "dispatcher_client", None) is None
            or any(
                job.control_source != "cloud" or job.status not in allowed
                for job in selected_jobs
            )
        ):
            messagebox.showerror(
                title,
                "Select eligible D1 jobs and configure the Manager Cloud "
                "Dispatcher key, then try again.",
                parent=self.root,
            )
            return
        subject = (
            f'"{selected_jobs[0].job_name}"' if len(selected_jobs) == 1
            else f"{len(selected_jobs)} selected jobs"
        )
        prompt = f"{title.replace(' Job', '')} {subject}?"
        prompt += (
            "\n\nEvery currently active farm worker will be added to each "
            "selected job's black list."
            if action == "stop" else
            "\n\nEach selected job's entire black list will be cleared. "
            "Any eligible worker can claim the requeued job once the previous "
            "render has stopped."
        )
        prompt += (
            "\n\nWorkers running a selected job will stop that job at their "
            "next control check and continue listening for jobs."
            "\n\nJob IDs, render versions, history, and existing outputs are preserved."
        )
        prompt += (
            "\n\nStopped jobs appear as canceled in Render Failed and stay held "
            "until you requeue or resubmit them."
            if action == "stop" else
            "\n\nJobs return to Needs Rendering with an empty black list."
        )
        if not messagebox.askyesno(
            title, prompt, icon="warning", default="no", parent=self.root
        ):
            return
        auto_refresh_was_running = self.auto_refresh_worker.running
        if auto_refresh_was_running:
            self.auto_refresh_worker.stop()
        self.status_var.set(f"{title}: updating selected jobs...")
        self.root.update_idletasks()
        changed = 0
        errors: list[str] = []
        try:
            for job in selected_jobs:
                try:
                    control_cloud_render_job(
                        job, self.dispatcher_client, action=action
                    )
                    changed += 1
                except Exception as error:
                    errors.append(f"{job.job_name}: {error}")
            self._refresh_jobs()
        finally:
            if auto_refresh_was_running and self.auto_refresh_var.get():
                self.auto_refresh_worker.start()
        verb = "Stopped" if action == "stop" else "Requeued"
        self.status_var.set(
            f"{verb} {changed} render job(s)"
            + (
                ("; all active farm workers blacklisted for those jobs"
                 if action == "stop" else "; black lists cleared")
                if changed else ""
            )
            + (f"; {len(errors)} error(s)" if errors else "")
        )
        if errors:
            messagebox.showerror(title, "\n".join(errors), parent=self.root)

    def _clear_selected_job_blacklists(self) -> None:
        selected_jobs = [
            job
            for job in self._selected_jobs()
            if job.queue_name != IS_RENDERING_FOLDER
            and bool(job.job_data.get(BLACKLISTED_WORKERS_FIELD))
        ]
        if not selected_jobs:
            return

        worker_count = sum(
            len(job.job_data.get(BLACKLISTED_WORKERS_FIELD, []))
            for job in selected_jobs
        )
        if len(selected_jobs) == 1:
            prompt = (
                f'Clear {worker_count} blacklisted worker(s) from '
                f'"{selected_jobs[0].job_name}"?'
            )
        else:
            prompt = (
                f"Clear {worker_count} blacklisted worker entries from "
                f"{len(selected_jobs)} selected jobs?"
            )
        prompt += (
            "\n\nAn active render worker may claim an eligible queued job "
            "immediately."
        )
        confirmed = messagebox.askyesno(
            "Clear Render Job Black List",
            prompt,
            icon="warning",
            default="no",
            parent=self.root,
        )
        if not confirmed:
            return

        auto_refresh_was_running = self.auto_refresh_worker.running
        if auto_refresh_was_running:
            self.auto_refresh_worker.stop()
        self.status_var.set("Clearing selected render-job black lists...")
        self.root.update_idletasks()

        changed_count = 0
        errors: list[str] = []
        for job in selected_jobs:
            try:
                changed_count += int(
                    clear_render_job_blacklist(
                        job,
                        getattr(self, "dispatcher_client", None),
                    )
                )
            except Exception as error:
                errors.append(f"{job.job_name}: {error}")

        self._refresh_jobs()
        if auto_refresh_was_running and self.auto_refresh_var.get():
            self.auto_refresh_worker.start()

        if errors:
            messagebox.showerror(
                "Clear Render Job Black List",
                "\n".join(errors),
                parent=self.root,
            )
            self.status_var.set(
                f"Cleared {changed_count} black lists with {len(errors)} errors"
            )
            return

        suffix = "job" if changed_count == 1 else "jobs"
        self.status_var.set(f"Cleared the black list for {changed_count} render {suffix}")

    def _group_selected_jobs(self) -> None:
        if self._group_busy or self._rerender_busy:
            return
        jobs = self._selected_jobs()
        dispatcher = self.dispatcher_client
        if (dispatcher is None or len(jobs) < 2
                or len(jobs) != len(self.job_tree.selection())
                or any(job.control_source != "cloud" for job in jobs)):
            return
        # Capture the IDs before the modal's nested event loop can refresh rows.
        job_ids = tuple(job.job_id for job in jobs)
        name = simpledialog.askstring("Group Render Jobs", "Group name:", parent=self.root)
        if name is None:
            return
        self.status_var.set("Creating shared render job group...")
        self._run_group_task(
            lambda: create_job_group(dispatcher, name, job_ids), self._job_group_created
        )

    def _selected_group(self) -> JobGroup | None:
        selection = self.job_tree.selection()
        return self._groups_by_item.get(selection[0]) if len(selection) == 1 else None

    def _rename_selected_group(self) -> None:
        group, dispatcher = self._selected_group(), self.dispatcher_client
        if group is None or dispatcher is None or self._group_busy or self._rerender_busy:
            return
        name = simpledialog.askstring(
            "Rename Group", "Group name:", initialvalue=group.name, parent=self.root
        )
        if name is None or name.strip() == group.name:
            return
        self.status_var.set(f"Renaming group {group.name}...")
        self._run_group_task(
            lambda: rename_job_group(dispatcher, group, name),
            lambda updated: self._job_group_changed(f"Renamed group to {updated.name}"),
        )

    def _dissolve_selected_group(self) -> None:
        group, dispatcher = self._selected_group(), self.dispatcher_client
        if group is None or dispatcher is None or self._group_busy or self._rerender_busy:
            return
        self.status_var.set(f"Ungrouping {group.name}...")
        self._run_group_task(
            lambda: dissolve_job_group(dispatcher, group),
            lambda _: self._job_group_changed(f"Ungrouped {group.name}; render jobs preserved"),
        )

    def _remove_selected_jobs_from_groups(self) -> None:
        jobs, dispatcher = self._selected_jobs(), self.dispatcher_client
        if not jobs or dispatcher is None or self._group_busy or self._rerender_busy:
            return
        if any(job.control_source != "cloud" for job in jobs):
            return
        job_ids = tuple(job.job_id for job in jobs)
        self.status_var.set("Removing selected jobs from their groups...")
        self._run_group_task(
            lambda: remove_jobs_from_groups(dispatcher, job_ids),
            lambda _: self._job_group_changed(f"Removed {len(job_ids)} jobs from their groups"),
        )

    def _run_group_task(self, operation: Callable[[], Any], on_success: Callable[[Any], None]) -> None:
        self._group_busy = True

        def run() -> None:
            try:
                self._group_results.put((operation(), None))
            except Exception as error:
                self._group_results.put((None, error))

        Thread(target=run, name="FarmRenderManagerGroups", daemon=True).start()
        self._group_after_id = self.root.after(100, lambda: self._poll_group_result(on_success))

    def _poll_group_result(self, on_success: Callable[[Any], None]) -> None:
        self._group_after_id = None
        if self._closing:
            return
        try:
            result, error = self._group_results.get_nowait()
        except Empty:
            self._group_after_id = self.root.after(100, lambda: self._poll_group_result(on_success))
            return
        # An older background snapshot must never undo a just-saved folder edit.
        self._job_groups_generation += 1
        try:
            if error is not None:
                self.status_var.set(f"Could not update render job groups: {error}")
                messagebox.showerror("Render Job Groups", str(error), parent=self.root)
            else:
                on_success(result)
        finally:
            self._group_busy = False

    def _job_group_created(self, group: JobGroup) -> None:
        self._open_job_groups.discard(group.group_id)
        self._save_job_group_view()
        self._refresh_jobs()
        item = f"group:{group.group_id}"
        if item in self._groups_by_item:
            self.job_tree.selection_set(item)
            self.job_tree.focus(item)
            self.job_tree.see(item)
            self._on_job_selected(None)
        self.status_var.set(f"Created shared group {group.name} with {len(group.job_ids)} jobs")

    def _job_group_changed(self, message: str) -> None:
        self._refresh_jobs()
        self.status_var.set(message)

    def _rerender_selected_group(self) -> None:
        group, dispatcher, repository = self._selected_group(), self.dispatcher_client, self.repository_path
        if (group is None or not group.job_ids or dispatcher is None or repository is None
                or self._group_busy or self._rerender_busy):
            return
        pending = self._pending_group_rerenders.get(group.group_id)
        if pending is not None:
            self._confirm_group_rerender_plan(pending[0], pending[1])
            return
        self.status_var.set(f"Checking next versions for every job in {group.name}...")
        self._run_rerender_task(
            lambda: prepare_group_next_version_rerender(group, dispatcher, repository),
            self._confirm_group_rerender_plan,
            error_title="Render Group Again as Next Version",
        )

    def _confirm_group_rerender_plan(
        self, plan: GroupRerenderPlan, previous_result: GroupRerenderResult | None = None
    ) -> None:
        completed_ids = {item.source_job_id for item in previous_result.submitted} if previous_result else set()
        remaining = [item for item in plan.plans if item.source_job_id not in completed_ids]
        preview = "\n".join(
            f"{item.source_job_name} -> {item.source_data['shot_name']}_v{item.next_version:03d}"
            for item in remaining[:12]
        )
        if len(remaining) > 12:
            preview += f"\n... and {len(remaining) - 12} more jobs."
        prompt = (
            f'Render {len(remaining)} jobs in "{plan.group.name}" as their next versions?\n\n'
            f"{preview}\n\n"
            "Each new job replaces its original inside this same group. "
            "The old job record is deleted only after its replacement is safely queued.\n\n"
            "Existing Dropbox renders are preserved. Workers update the project to latest. "
            "Versions can advance if another submission takes them first."
        )
        if completed_ids:
            prompt += f"\n\n{len(completed_ids)} jobs were already replaced and will not be submitted again."
        if not messagebox.askyesno(
            "Render Group Again as Next Version", prompt,
            icon="warning", default="no", parent=self.root,
        ):
            self.status_var.set("Group rerender canceled; previously accepted replacements are preserved")
            return
        dispatcher = self.dispatcher_client
        self._group_rerender_active = True
        self.status_var.set(f"Queuing next versions for {plan.group.name}...")
        self._run_rerender_task(
            lambda: submit_group_next_version_rerender(
                plan, dispatcher, previous_result=previous_result,
                on_progress=self._rerender_progress.put,
            ),
            lambda result: self._group_rerender_submitted(plan, result),
            error_title="Render Group Again as Next Version",
        )

    def _group_rerender_submitted(self, plan: GroupRerenderPlan, result: GroupRerenderResult) -> None:
        self._group_rerender_active = False
        self._job_groups_generation += 1
        if result.errors:
            self._pending_group_rerenders[plan.group.group_id] = (plan, result)
        else:
            self._pending_group_rerenders.pop(plan.group.group_id, None)
        self._refresh_jobs()
        folder = f"group:{plan.group.group_id}"
        if folder in self._groups_by_item:
            self.job_tree.selection_set(folder)
            self.job_tree.focus(folder)
            self.job_tree.see(folder)
            self._on_job_selected(None)
        summary = f"Replaced {len(result.submitted)} of {len(plan.plans)} jobs in {plan.group.name}"
        self.status_var.set(summary)
        if result.errors:
            details = "\n".join(f"{item.source_job_name}: {item.message}" for item in result.errors[:10])
            if len(result.errors) > 10:
                details += f"\n... and {len(result.errors) - 10} more errors."
            if messagebox.askretrycancel(
                "Render Group Again as Next Version",
                f"{summary}.\n\n{details}\n\n"
                "Retry only the failed or unconfirmed replacements? "
                "Already accepted jobs will not be repeated. You can also retry later "
                "from this group's menu while this Manager stays open.",
                parent=self.root,
            ):
                dispatcher = self.dispatcher_client
                self._group_rerender_active = True
                self._run_rerender_task(
                    lambda: submit_group_next_version_rerender(
                        plan, dispatcher, previous_result=result,
                        on_progress=self._rerender_progress.put,
                    ),
                    lambda retried: self._group_rerender_submitted(plan, retried),
                    error_title="Render Group Again as Next Version",
                )
        elif any(not item.group_member for item in result.submitted):
            messagebox.showinfo(
                "Render Group Again as Next Version",
                "The replacements were queued. Some were subsequently moved out of "
                "this group by another Manager; their current placement was preserved.",
                parent=self.root,
            )

    def _rerender_selected_job(self) -> None:
        if self._rerender_busy or getattr(self, "_group_busy", False):
            return
        selected = self._selected_jobs()
        if (
            len(selected) != 1
            or selected[0].control_source != "cloud"
            or selected[0].status != "complete"
            or selected[0].job_data.get("job_type") != "unreal_movie_render_graph"
            or self.dispatcher_client is None
            or self.repository_path is None
        ):
            messagebox.showinfo(
                "Render Again as Next Version",
                "Select one completed Unreal render job and connect the "
                "Manager to its Dropbox repository.",
                parent=self.root,
            )
            return
        job, dispatcher, repository = (
            selected[0], self.dispatcher_client, self.repository_path
        )
        self.status_var.set(f"Checking output versions for {job.shot_name}...")
        self._run_rerender_task(
            lambda: prepare_next_version_rerender(job, dispatcher, repository),
            self._confirm_rerender_plan,
        )

    def _run_rerender_task(
        self, operation: Callable[[], Any], on_success: Callable[[Any], None],
        *, error_title: str = "Render Again as Next Version",
    ) -> None:
        """Keep Dropbox scans and network requests off Tk's event thread."""
        self._rerender_busy = True
        progress = getattr(self, "_rerender_progress", None)
        if progress is not None:
            while True:
                try:
                    progress.get_nowait()
                except Empty:
                    break

        def run() -> None:
            try:
                result = operation()
            except Exception as error:
                self._rerender_results.put((None, error))
            else:
                self._rerender_results.put((result, None))

        Thread(target=run, name="FarmRenderManagerRerender", daemon=True).start()
        self._rerender_after_id = self.root.after(
            100, lambda: self._poll_rerender_result(on_success, error_title=error_title)
        )

    def _poll_rerender_result(
        self, on_success: Callable[[Any], None], *, error_title: str = "Render Again as Next Version"
    ) -> None:
        self._rerender_after_id = None
        if self._closing:
            return
        progress = getattr(self, "_rerender_progress", None)
        if progress is not None:
            while True:
                try:
                    self.status_var.set(progress.get_nowait())
                except Empty:
                    break
        try:
            result, error = self._rerender_results.get_nowait()
        except Empty:
            self._rerender_after_id = self.root.after(
                100, lambda: self._poll_rerender_result(on_success, error_title=error_title)
            )
            return
        if error is not None:
            self._rerender_busy = False
            self._group_rerender_active = False
            self.status_var.set(f"Next-version render failed: {error}")
            messagebox.showerror(
                error_title, str(error), parent=self.root
            )
            return
        try:
            on_success(result)
        finally:
            if self._rerender_after_id is None:
                self._rerender_busy = False

    def _confirm_rerender_plan(self, plan: RerenderPlan) -> None:
        name = f"{plan.source_data['shot_name']}_v{plan.next_version:03d}"
        if not messagebox.askyesno(
            "Render Again as Next Version",
            f"Queue {name} using the saved settings from "
            f"{plan.source_job_name}?\n\n"
            f"Output folder: {plan.output_directory}\n\n"
            "The worker will update the project to latest before rendering. "
            "The completed job stays in history.\n\n"
            "The version will advance further if another submission takes it first.",
            parent=self.root,
        ):
            self.status_var.set("Next-version render canceled")
            return
        dispatcher = self.dispatcher_client
        self.status_var.set(f"Queuing the next version of {plan.source_job_name}...")
        self._run_rerender_task(
            lambda: submit_next_version_rerender(plan, dispatcher),
            self._rerender_submitted,
        )

    def _rerender_submitted(self, payload: dict[str, Any]) -> None:
        name = f"{payload['shot_name']}_v{payload['render_version']:03d}"
        self._refresh_jobs()
        for item_id, job in self._jobs_by_item.items():
            if job.job_id == payload["job_id"]:
                self.job_tree.selection_set(item_id)
                self.job_tree.focus(item_id)
                self.job_tree.see(item_id)
                break
        self.status_var.set(f"Queued {name} using the saved render settings")

    def _resubmit_selected_jobs(self) -> None:
        selected_jobs = self._selected_jobs()
        if not selected_jobs:
            return
        if any(job.queue_name != RENDER_FAILED_FOLDER for job in selected_jobs):
            messagebox.showerror(
                "Resubmit Render Job",
                f"Only jobs in {RENDER_FAILED_FOLDER} can be resubmitted.",
                parent=self.root,
            )
            return

        if len(selected_jobs) == 1:
            prompt = (
                f'Resubmit failed render job "{selected_jobs[0].job_name}" as a '
                "brand-new queued job?"
            )
        else:
            prompt = (
                f"Resubmit {len(selected_jobs)} failed render jobs as brand-new "
                "queued jobs?"
            )
        prompt += (
            "\n\nEach replacement will receive a new job ID, a fresh submission "
            "time, zero attempts, and an empty black list. After the replacement "
            "is safely queued in D1, the original failed D1 job will be permanently "
            "deleted."
            "\n\nThe shot, render version, and output paths do not change. If output "
            "already exists for that version, the worker will replace the matching "
            "MP4 and EXR version folder before rendering."
        )
        confirmed = messagebox.askyesno(
            "Resubmit Render Job",
            prompt,
            icon="warning",
            default="no",
            parent=self.root,
        )
        if not confirmed:
            return

        auto_refresh_was_running = self.auto_refresh_worker.running
        if auto_refresh_was_running:
            self.auto_refresh_worker.stop()
        self.status_var.set("Resubmitting selected render jobs...")
        self.root.update_idletasks()

        destinations: list[Path | str] = []
        errors: list[str] = []
        for job in selected_jobs:
            try:
                destinations.append(
                    resubmit_failed_render_job(
                        job,
                        getattr(self, "dispatcher_client", None),
                    )
                )
            except Exception as error:
                errors.append(f"{job.job_name}: {error}")

        self._refresh_jobs()
        if auto_refresh_was_running and self.auto_refresh_var.get():
            self.auto_refresh_worker.start()

        if errors:
            messagebox.showerror(
                "Resubmit Render Job",
                "\n".join(errors),
                parent=self.root,
            )
            self.status_var.set(
                f"Resubmitted {len(destinations)} render jobs with "
                f"{len(errors)} errors"
            )
            return

        suffix = "job" if len(destinations) == 1 else "jobs"
        self.status_var.set(
            f"Resubmitted {len(destinations)} render {suffix} to D1 and "
            f"deleted the old failed {suffix}"
        )

    def _delete_selected_jobs(self) -> None:
        selected_jobs = self._selected_jobs()
        if not selected_jobs:
            return

        if len(selected_jobs) == 1:
            prompt = (
                f'Permanently delete render job "{selected_jobs[0].job_name}"?'
            )
        else:
            prompt = (
                f"Permanently delete {len(selected_jobs)} selected render jobs?"
            )
        if any(job.status == "rendering" for job in selected_jobs):
            prompt += (
                "\n\nWARNING: A selected job is currently rendering. "
                "Deleting it may interrupt active work."
            )
        prompt += (
            "\n\nThis removes the job from the Cloud Dispatcher. Any legacy "
            "Dropbox control package is also removed when present. "
            "Rendered MP4 and EXR outputs are preserved."
            "\n\nThis cannot be undone."
        )

        confirmed = messagebox.askyesno(
            "Delete Render Job",
            prompt,
            icon="warning",
            default="no",
            parent=self.root,
        )
        if not confirmed:
            return

        auto_refresh_was_running = self.auto_refresh_worker.running
        if auto_refresh_was_running:
            self.auto_refresh_worker.stop()
        self.status_var.set("Deleting selected render jobs...")
        self.root.update_idletasks()
        result = delete_render_jobs_with_dispatcher(
            selected_jobs,
            getattr(self, "dispatcher_client", None),
        )
        self._refresh_jobs()
        if auto_refresh_was_running and self.auto_refresh_var.get():
            self.auto_refresh_worker.start()

        deleted_count = len(result.deleted_job_ids)
        if result.errors:
            messagebox.showerror(
                "Delete Render Job",
                "\n".join(result.errors),
                parent=self.root,
            )
            self.status_var.set(
                f"Deleted {deleted_count} render jobs with "
                f"{len(result.errors)} errors"
            )
        else:
            suffix = "job" if deleted_count == 1 else "jobs"
            self.status_var.set(f"Deleted {deleted_count} render {suffix}")

    def _on_close(self) -> None:
        if self._closing:
            return
        if getattr(self, "_group_rerender_active", False) and self._rerender_busy:
            messagebox.showinfo(
                "Group Render Submission In Progress",
                "Please wait for this group submission to finish before closing the Manager. "
                "Once the jobs are queued, their renders continue independently on the farm.",
                parent=self.root,
            )
            return
        self._closing = True
        if self._schedule_after_id is not None:
            self.root.after_cancel(self._schedule_after_id)
            self._schedule_after_id = None
        if self._auto_refresh_after_id is not None:
            self.root.after_cancel(self._auto_refresh_after_id)
            self._auto_refresh_after_id = None
        if self._refresh_feedback_after_id is not None:
            self.root.after_cancel(self._refresh_feedback_after_id)
            self._refresh_feedback_after_id = None
        if self._render_time_after_id is not None:
            self.root.after_cancel(self._render_time_after_id)
            self._render_time_after_id = None
        if self._rerender_after_id is not None:
            self.root.after_cancel(self._rerender_after_id)
            self._rerender_after_id = None
        if self._group_after_id is not None:
            self.root.after_cancel(self._group_after_id)
            self._group_after_id = None
        self.auto_refresh_worker.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    app = FarmRenderManagerApp()
    app.run()


if __name__ == "__main__":
    main()
