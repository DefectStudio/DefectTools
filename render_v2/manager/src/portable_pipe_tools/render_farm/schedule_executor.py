"""Worker-key execution of leased schedules, independent of the render process.

Plans and replacement receipts live in D1. No local file is authoritative, so
another registered Worker can resume an interrupted batch on another machine.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Thread
from time import time
from typing import Any, Callable

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherError
from portable_pipe_tools.render_farm.group_rerender import prepare_group_next_version_rerender
from portable_pipe_tools.render_farm.job_groups import get_job_groups
from portable_pipe_tools.render_farm.rerender import (
    RerenderPlan, _manager_output_directory, submit_next_version_rerender_receipt,
)


class ScheduleInterrupted(RuntimeError):
    """Leave durable work resumable rather than reporting a false final result."""


def serialize_plan(plan: RerenderPlan, repository_root: Path) -> dict[str, Any]:
    root = repository_root.resolve(strict=True)
    output = plan.output_directory.resolve(strict=True)
    if not output.is_relative_to(root):
        raise ValueError("Scheduled output escapes the registered Dropbox root.")
    return dict(schema_version=1, source_job_id=plan.source_job_id,
                source_revision=plan.source_revision, source_job_name=plan.source_job_name,
                next_version=plan.next_version, output_relative_directory=output.relative_to(root).as_posix(),
                source_data=deepcopy(plan.source_data), stem_prefix=plan.stem_prefix,
                request_id=plan.request_id)


def deserialize_plan(value: dict[str, Any], source: dict[str, Any], repository_root: Path) -> RerenderPlan:
    """Rebind the immutable portable plan to this Worker's Dropbox mapping."""
    if (value.get("schema_version") != 1
            or value.get("source_job_id") != source.get("source_job_id")
            or value.get("source_revision") != source.get("source_revision")
            or value.get("request_id") != source.get("request_id")
            or not isinstance(value.get("source_data"), dict)
            or value["source_data"].get("job_id") != source.get("source_job_id")
            or value["source_data"].get("revision") != source.get("source_revision")
            or str(value["source_data"].get("project") or "").casefold() != str(source.get("project") or "").casefold()
            or type(value.get("next_version")) is not int or value["next_version"] < 1
            or not isinstance(value.get("stem_prefix"), str) or not value["stem_prefix"]):
        raise ValueError("The saved scheduled-render plan is invalid or belongs to another source.")
    output = _manager_output_directory(value["source_data"], repository_root)
    relative = output.relative_to(repository_root.resolve(strict=True)).as_posix()
    if relative.casefold() != str(value.get("output_relative_directory") or "").casefold():
        raise ValueError("The saved scheduled-render output mapping disagrees with its source.")
    return RerenderPlan(value["source_job_id"], value["source_revision"],
                        str(value.get("source_job_name") or value["source_job_id"]),
                        value["next_version"], output, deepcopy(value["source_data"]),
                        value["stem_prefix"], value["request_id"])


def _expiry(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value) / (1000 if value > 10_000_000_000 else 1)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).timestamp()
        except ValueError:
            pass
    raise ValueError("The schedule service returned no valid lease expiration.")


class _Lease:
    def __init__(self, dispatcher: DispatcherClient, run: dict[str, Any], worker_id: str,
                 stopped: Callable[[], bool], progress: Callable[[str], None], interval: float):
        self.dispatcher, self.run, self.worker_id = dispatcher, run, worker_id
        self.stopped, self.progress, self.interval = stopped, progress, interval
        self.closed, self.lost = Event(), Event()
        self.expires_at = _expiry(run["lease_expires_at"])
        self.thread = Thread(target=self._heartbeat, name="schedule-lease", daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.closed.set()
        self.thread.join(timeout=1)

    def check(self) -> None:
        if self.stopped():
            raise ScheduleInterrupted("Worker stopped; scheduled work remains resumable.")
        if self.lost.is_set() or time() >= self.expires_at - 5:
            raise ScheduleInterrupted("Scheduled-render lease expired or was withdrawn; stopped submitting.")

    def _heartbeat(self) -> None:
        delay = min(self.interval, max(0.1, self.expires_at - time() - 10))
        while not self.closed.wait(delay):
            if self.stopped():
                return
            try:
                response = self.dispatcher.heartbeat_schedule_run(
                    self.run["run_id"], self.worker_id, self.run["lease_token"])
                self.expires_at = _expiry(response["lease_expires_at"])
                delay = self.interval
            except DispatcherError as error:
                if error.code == "schedule_lease_lost" or error.status in (401, 403):
                    self.lost.set()
                    return
                self.progress(f"Schedule lease heartbeat warning: {error}")
                delay = min(3, self.interval)
            except Exception as error:
                self.progress(f"Schedule lease heartbeat warning: {error}")
                delay = min(3, self.interval)


class _ScopedDispatcher:
    def __init__(self, dispatcher: DispatcherClient, run: dict[str, Any], worker_id: str, lease: _Lease):
        self.dispatcher, self.run, self.worker_id, self.lease = dispatcher, run, worker_id, lease

    def __getattr__(self, name: str):
        return getattr(self.dispatcher, name)

    def rerender_job(self, source_job_id: str, job: dict[str, Any], *, expected_revision: int,
                     request_id: str, replace_source_group_id: str | None = None) -> dict[str, Any]:
        self.lease.check()
        if replace_source_group_id != self.run["group_id"]:
            raise ValueError("Scheduled replacement must stay in its original group.")
        return self.dispatcher.rerender_schedule_run_job(
            self.run["run_id"], source_job_id, worker_id=self.worker_id,
            lease_token=self.run["lease_token"], job=job, expected_revision=expected_revision,
            request_id=request_id, replace_source_group_id=replace_source_group_id)


def execute_schedule_run(dispatcher: DispatcherClient, run: dict[str, Any], *, worker_id: str,
                         repository_root: Path, projects: list[str],
                         stopped: Callable[[], bool] = lambda: False,
                         progress: Callable[[str], None] = print,
                         heartbeat_interval: float = 30,
                         attempts: int = 3) -> bool:
    """Submit one leased group, or leave interrupted/network-failed work resumable.

    Returning True means submissions were accepted, not that rendering finished.
    Completion is recorded centrally from the replacement jobs' actual results.
    """
    sources = run.get("source_jobs")
    if not isinstance(sources, list) or not sources:
        raise ValueError("Scheduled run contains no source jobs.")
    allowed = {project.casefold() for project in projects}
    if any(str(source.get("project") or "").casefold() not in allowed
           for source in sources if not source.get("receipt")):
        raise ValueError("Scheduled group needs a project unavailable on this registered Worker.")
    with _Lease(dispatcher, run, worker_id, stopped, progress, heartbeat_interval) as lease:
        scoped = _ScopedDispatcher(dispatcher, run, worker_id, lease)
        lease.check()
        missing = [source for source in sources if not source.get("plan") and not source.get("receipt")]
        if missing:
            # No source can have been removed until every plan is durable.
            if any(source.get("receipt") for source in sources):
                raise ValueError("Scheduled run has receipts but is missing its durable source plans.")
            progress(f"Preflighting scheduled group {run['group_name']} ({len(sources)} jobs)")
            try:
                group = next((g for g in get_job_groups(scoped) if g.group_id == run["group_id"]), None)
                if group is None or set(group.job_ids) != {s["source_job_id"] for s in sources}:
                    raise ValueError("Scheduled group membership changed before preparation.")
                prepared = prepare_group_next_version_rerender(group, scoped, repository_root)
                by_id = {p.source_job_id: p for p in prepared.plans}
                for source in sources:
                    lease.check()
                    plan = by_id[source["source_job_id"]]
                    if plan.source_revision != source["source_revision"]:
                        raise ValueError("A scheduled source job changed before preparation.")
                    if not source.get("plan"):
                        portable = serialize_plan(replace(plan, request_id=source["request_id"]), repository_root)
                        dispatcher.save_schedule_run_plan(
                            run["run_id"], worker_id=worker_id, lease_token=run["lease_token"],
                            source_job_id=source["source_job_id"], plan=portable)
                        source["plan"] = portable
            except (ValueError, OSError) as error:
                lease.check()
                dispatcher.finish_schedule_run(run["run_id"], worker_id=worker_id,
                    lease_token=run["lease_token"], outcome="failed", message=str(error))
                progress(f"Scheduled group not submitted: {error}")
                return False
        # Validate all durable plans before the first replacement.
        try:
            plans = {s["source_job_id"]: deserialize_plan(s["plan"], s, repository_root)
                     for s in sources if not s.get("receipt")}
        except (ValueError, OSError) as error:
            lease.check()
            dispatcher.finish_schedule_run(run["run_id"], worker_id=worker_id,
                lease_token=run["lease_token"], outcome="failed", message=str(error))
            progress(f"Scheduled group cannot resume: {error}")
            return False
        for index, source in enumerate(sources, 1):
            lease.check()
            if source.get("receipt"):
                continue
            for attempt in range(max(1, attempts)):
                lease.check()
                try:
                    receipt = submit_next_version_rerender_receipt(
                        plans[source["source_job_id"]], scoped, replace_source_group_id=run["group_id"])
                    source["receipt"] = receipt
                    progress(f"Scheduled group {run['group_name']}: submitted {index}/{len(sources)}")
                    break
                except DispatcherError as error:
                    if error.code == "schedule_lease_lost" or error.status in (401, 403):
                        raise ScheduleInterrupted("Scheduled-render authorization was withdrawn.") from error
                    if error.status is not None and error.status < 500 and error.status != 429:
                        progress(f"Scheduled source cannot be replaced: {source['source_job_id']}: {error}")
                        dispatcher.finish_schedule_run(run["run_id"], worker_id=worker_id,
                            lease_token=run["lease_token"], outcome="failed", message=str(error))
                        return False
                    if attempt + 1 >= attempts:
                        raise ScheduleInterrupted(f"Submission interrupted; durable batch will resume: {error}") from error
                    # Short cooperative backoff; heartbeats run on their own thread.
                    deadline = time() + 2 ** attempt
                    while time() < deadline:
                        lease.check()
                        if lease.closed.wait(0.1):
                            break
        lease.check()
        dispatcher.finish_schedule_run(run["run_id"], worker_id=worker_id,
            lease_token=run["lease_token"], outcome="submitted", message="All group replacements queued.")
        progress(f"Scheduled group {run['group_name']}: all jobs queued; waiting for render completion.")
        return True
