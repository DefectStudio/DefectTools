from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from queue import Queue
from threading import Event, Lock, Thread, current_thread

from portable_pipe_tools.render_farm.get_all_render_jobs import (
    get_all_render_jobs,
)
from portable_pipe_tools.render_farm.render_job import RenderJob
from portable_pipe_tools.render_farm.job_groups import JobGroup
from portable_pipe_tools.render_farm.schedules import RenderSchedule
from portable_pipe_tools.render_farm.workers import (
    WorkerRecord,
    list_render_workers,
)


AUTO_REFRESH_INTERVAL_SECONDS = 60.0
SnapshotLoader = Callable[
    [Path],
    tuple[list[RenderJob], list[WorkerRecord]],
]


@dataclass(frozen=True)
class AutoRefreshResult:
    repository_path: Path
    jobs: tuple[RenderJob, ...] = ()
    workers: tuple[WorkerRecord, ...] = ()
    error: Exception | None = None
    groups: tuple[JobGroup, ...] | None = None
    generation: int | None = None
    schedules: tuple[RenderSchedule, ...] | None = None


class AutoRefreshWorker:
    """Periodically scan the current repository without blocking Tk's thread."""

    def __init__(
        self,
        repository_path_provider: Callable[[], Path | None],
        result_queue: Queue[AutoRefreshResult],
        interval_seconds: float = AUTO_REFRESH_INTERVAL_SECONDS,
        snapshot_loader: SnapshotLoader | None = None,
        groups_loader: Callable[[], list[JobGroup]] | None = None,
        generation_provider: Callable[[], int] | None = None,
        schedules_loader: Callable[[], list[RenderSchedule]] | None = None,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("Auto-refresh interval must be greater than zero")
        self.repository_path_provider = repository_path_provider
        self.result_queue = result_queue
        self.interval_seconds = interval_seconds
        self.snapshot_loader = snapshot_loader
        self.groups_loader = groups_loader
        self.generation_provider = generation_provider
        self.schedules_loader = schedules_loader
        self._stop_event = Event()
        self._state_lock = Lock()
        self._thread: Thread | None = None

    @property
    def running(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive()

    def start(self) -> None:
        with self._state_lock:
            if self.running:
                return
            self._stop_event = Event()
            self._thread = Thread(
                target=self._run,
                name="FarmRenderManagerAutoRefresh",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        with self._state_lock:
            thread = self._thread
            self._stop_event.set()
        if thread is not None and thread is not current_thread():
            thread.join(timeout=1.0)
        with self._state_lock:
            if self._thread is thread:
                self._thread = None

    def set_interval_seconds(self, interval_seconds: float) -> None:
        if interval_seconds <= 0:
            raise ValueError("Auto-refresh interval must be greater than zero")
        with self._state_lock:
            self.interval_seconds = interval_seconds

    def _run(self) -> None:
        while not self._stop_event.wait(self.interval_seconds):
            repository_path = self.repository_path_provider()
            if repository_path is None:
                continue
            generation = self.generation_provider() if self.generation_provider else None
            try:
                if self.snapshot_loader is None:
                    loaded_jobs = get_all_render_jobs(repository_path)
                    loaded_workers = list_render_workers(repository_path)
                else:
                    loaded_jobs, loaded_workers = self.snapshot_loader(repository_path)
                jobs = tuple(loaded_jobs)
                workers = tuple(loaded_workers)
                groups = tuple(self.groups_loader()) if self.groups_loader else None
                schedules = tuple(self.schedules_loader()) if self.schedules_loader else None
            except Exception as error:
                result = AutoRefreshResult(
                    repository_path=repository_path,
                    error=error,
                    generation=generation,
                )
            else:
                result = AutoRefreshResult(
                    repository_path=repository_path,
                    jobs=jobs,
                    workers=workers,
                    groups=groups,
                    generation=generation,
                    schedules=schedules,
                )
            self.result_queue.put(result)
