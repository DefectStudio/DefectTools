"""Preflight and repeat a shared folder using the normal per-job version rules."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherError
from portable_pipe_tools.render_farm.cloud_manager import _render_job_from_cloud_payload
from portable_pipe_tools.render_farm.job_groups import JobGroup, get_job_groups
from portable_pipe_tools.render_farm.rerender import (
    RerenderPlan,
    prepare_next_version_rerender,
    submit_next_version_rerender_receipt,
)


@dataclass(frozen=True)
class GroupRerenderFailure:
    source_job_id: str
    source_job_name: str
    message: str
    code: str | None = None


class GroupRerenderPreflightError(ValueError):
    def __init__(self, failures: tuple[GroupRerenderFailure, ...]):
        self.failures = failures
        super().__init__(
            "No jobs were submitted. Fix these group jobs before rendering again:\n\n"
            + "\n".join(f"{item.source_job_name}: {item.message}" for item in failures)
        )


@dataclass(frozen=True)
class GroupRerenderPlan:
    group: JobGroup
    plans: tuple[RerenderPlan, ...]
    batch_id: str = field(default_factory=lambda: str(uuid4()))


@dataclass(frozen=True)
class GroupRerenderSuccess:
    source_job_id: str
    source_job_name: str
    payload: dict[str, Any] = field(repr=False)
    source_deleted: bool = True
    group_member: bool = True


@dataclass(frozen=True)
class GroupRerenderResult:
    plan_id: str
    submitted: tuple[GroupRerenderSuccess, ...] = ()
    errors: tuple[GroupRerenderFailure, ...] = ()
    warnings: tuple[str, ...] = ()
    started: bool = False


class _PreparationReader:
    """One read snapshot; actual writes always use the real dispatcher client."""

    def __init__(self, dispatcher: DispatcherClient):
        self.dispatcher = dispatcher
        self.jobs: dict[str, dict[str, Any]] = {}
        self.pages: dict[tuple[tuple[str, Any], ...], list[dict[str, Any]]] = {}

    def get_job(self, job_id: str) -> dict[str, Any]:
        if job_id not in self.jobs:
            self.jobs[job_id] = self.dispatcher.get_job(job_id)
        return deepcopy(self.jobs[job_id])

    def list_jobs(self, **kwargs: Any) -> list[dict[str, Any]]:
        key = tuple(sorted(kwargs.items()))
        if key not in self.pages:
            self.pages[key] = self.dispatcher.list_jobs(**kwargs)
        return deepcopy(self.pages[key])


def _fresh_group(group_id: str, dispatcher: DispatcherClient) -> JobGroup:
    for group in get_job_groups(dispatcher):
        if group.group_id == group_id:
            return group
    raise ValueError("This render job group no longer exists. Refresh the Manager.")


def _check_group_unchanged(expected: JobGroup, dispatcher: DispatcherClient) -> None:
    current = _fresh_group(expected.group_id, dispatcher)
    if (current.revision != expected.revision or current.name != expected.name
            or set(current.job_ids) != set(expected.job_ids)):
        raise ValueError("The group changed in another Manager. Refresh and preview it again before submitting.")


def _require_group_replacement(dispatcher: DispatcherClient) -> None:
    features = dispatcher.health().get("features")
    if not isinstance(features, dict) or features.get("group_rerender_replace") is not True:
        raise DispatcherError(
            "The farm service needs the group-render replacement update before this action can run.",
            code="unsupported_group_rerender",
        )


def prepare_group_next_version_rerender(
    group: JobGroup,
    dispatcher: DispatcherClient,
    repository_root: str | Path,
) -> GroupRerenderPlan:
    """Preflight every current member, regardless of the UI's visible filter."""
    _require_group_replacement(dispatcher)
    current = _fresh_group(group.group_id, dispatcher)
    if not current.job_ids:
        raise ValueError("This group contains no render jobs.")
    reader = _PreparationReader(dispatcher)
    plans: list[RerenderPlan] = []
    failures: list[GroupRerenderFailure] = []
    reserved: dict[tuple[str, str], int] = {}
    for job_id in current.job_ids:
        name = job_id
        try:
            response = reader.get_job(job_id)
            payload = response.get("job")
            if not isinstance(payload, dict) or payload.get("job_id") != job_id:
                raise ValueError("The dispatcher returned no complete render configuration.")
            job = _render_job_from_cloud_payload(payload, Path(repository_root))
            name = job.job_name
            plan = prepare_next_version_rerender(job, reader, repository_root)
            scope = (str(plan.output_directory).casefold(), plan.stem_prefix.casefold())
            version = max(plan.next_version, reserved.get(scope, 0) + 1)
            reserved[scope] = version
            plans.append(replace(plan, next_version=version))
        except Exception as error:
            failures.append(GroupRerenderFailure(job_id, name, str(error), getattr(error, "code", None)))
    if failures:
        raise GroupRerenderPreflightError(tuple(failures))
    # A long scan must not quietly approve a membership change mid-preview.
    _check_group_unchanged(current, dispatcher)
    return GroupRerenderPlan(current, tuple(plans))


def _batch_result(
    plan: GroupRerenderPlan,
    accepted: dict[str, GroupRerenderSuccess],
    failures: tuple[GroupRerenderFailure, ...],
    started: bool,
) -> GroupRerenderResult:
    submitted = tuple(accepted[item.source_job_id] for item in plan.plans if item.source_job_id in accepted)
    warnings = tuple(
        f"{item.source_job_name}: replacement was accepted but is no longer in the source group."
        for item in submitted if not item.group_member
    )
    return GroupRerenderResult(plan.batch_id, submitted, failures, warnings, started)


def submit_group_next_version_rerender(
    plan: GroupRerenderPlan,
    dispatcher: DispatcherClient,
    previous_result: GroupRerenderResult | None = None,
    *,
    on_progress: Callable[[str], None] | None = None,
) -> GroupRerenderResult:
    """Replace each source atomically and retain receipts across partial retries."""
    if previous_result is not None and previous_result.plan_id != plan.batch_id:
        raise ValueError("These retry results belong to a different group render request.")
    source_ids = {item.source_job_id for item in plan.plans}
    accepted = {item.source_job_id: item for item in previous_result.submitted} if previous_result else {}
    started = previous_result.started if previous_result else False
    if not set(accepted).issubset(source_ids):
        raise ValueError("The group render retry contains an unrelated job receipt.")
    pending = [item for item in plan.plans if item.source_job_id not in accepted]
    # The first submission must match its preview. Later attempts reuse receipts:
    # our own replacements (including a lost-response commit) changed membership.
    if pending:
        try:
            _require_group_replacement(dispatcher)
            if not started:
                _check_group_unchanged(plan.group, dispatcher)
        except Exception as error:
            failures = tuple(GroupRerenderFailure(
                item.source_job_id, item.source_job_name, str(error), getattr(error, "code", None)
            ) for item in pending)
            return _batch_result(plan, accepted, failures, started)
    failures: list[GroupRerenderFailure] = []
    processed = len(accepted)
    for item in pending:
        try:
            started = True
            receipt = submit_next_version_rerender_receipt(
                item, dispatcher, replace_source_group_id=plan.group.group_id
            )
            accepted[item.source_job_id] = GroupRerenderSuccess(
                item.source_job_id, item.source_job_name, receipt["job"],
                source_deleted=True, group_member=receipt.get("group_member") is True,
            )
        except Exception as error:
            failures.append(GroupRerenderFailure(
                item.source_job_id, item.source_job_name, str(error), getattr(error, "code", None)
            ))
        processed += 1
        if on_progress is not None:
            try:
                on_progress(f"Processed {processed}/{len(plan.plans)}: {item.source_job_name}")
            except Exception:
                # Status feedback cannot discard a replacement receipt.
                pass
    return _batch_result(plan, accepted, tuple(failures), started)
