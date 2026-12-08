"""Shared job folders are presentation metadata, separate from render controls."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherError


MAX_GROUP_NAME_LENGTH = 120


@dataclass(frozen=True)
class JobGroup:
    group_id: str
    name: str
    job_ids: tuple[str, ...]
    revision: int
    created_utc: str = ""
    updated_utc: str = ""


def _group_name(value: str) -> str:
    name = str(value or "").strip()
    if not name:
        raise ValueError("Enter a name for the render job group.")
    if len(name) > MAX_GROUP_NAME_LENGTH:
        raise ValueError(f"Group names can contain at most {MAX_GROUP_NAME_LENGTH} characters.")
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise ValueError("Group names cannot contain line breaks or control characters.")
    return name


def _job_ids(values: Iterable[str]) -> list[str]:
    if isinstance(values, (str, bytes)):
        raise ValueError("Select render jobs to group.")
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("A selected render job has no valid job ID.")
        identifier = value.strip()
        if identifier not in seen:
            seen.add(identifier)
            result.append(identifier)
    if not result:
        raise ValueError("Select at least one render job.")
    return result


def _invalid_group(response: dict[str, Any] | None = None) -> DispatcherError:
    return DispatcherError(
        "The dispatcher returned invalid render job folder data.",
        code="invalid_dispatcher_response",
        response=response,
    )


def parse_job_group(payload: Any) -> JobGroup:
    if not isinstance(payload, dict):
        raise _invalid_group()
    identifier, name = payload.get("group_id"), payload.get("name")
    job_ids, revision = payload.get("job_ids"), payload.get("revision")
    if (
        not isinstance(identifier, str) or not identifier.strip()
        or not isinstance(name, str) or not name.strip()
        or len(name.strip()) > MAX_GROUP_NAME_LENGTH
        or not isinstance(job_ids, list)
        or any(not isinstance(value, str) or not value.strip() for value in job_ids)
        or type(revision) is not int or revision < 0
    ):
        raise _invalid_group()
    normalized_ids = tuple(value.strip() for value in job_ids)
    if len(set(normalized_ids)) != len(normalized_ids):
        raise _invalid_group()
    return JobGroup(
        identifier.strip(), name.strip(), normalized_ids, revision,
        str(payload.get("created_utc") or ""), str(payload.get("updated_utc") or ""),
    )


def get_job_groups(dispatcher: DispatcherClient) -> list[JobGroup]:
    groups = [parse_job_group(payload) for payload in dispatcher.list_job_groups()]
    group_ids: set[str] = set()
    members: set[str] = set()
    for group in groups:
        if group.group_id in group_ids or members.intersection(group.job_ids):
            raise _invalid_group()
        group_ids.add(group.group_id)
        members.update(group.job_ids)
    return groups


def create_job_group(
    dispatcher: DispatcherClient,
    name: str,
    job_ids: Iterable[str],
    *,
    group_id: str | None = None,
) -> JobGroup:
    response = dispatcher.create_job_group(
        group_id or str(uuid4()), _group_name(name), _job_ids(job_ids)
    )
    return parse_job_group(response.get("group"))


def rename_job_group(dispatcher: DispatcherClient, group: JobGroup, name: str) -> JobGroup:
    response = dispatcher.rename_job_group(
        group.group_id, _group_name(name), expected_revision=group.revision
    )
    return parse_job_group(response.get("group"))


def dissolve_job_group(dispatcher: DispatcherClient, group: JobGroup) -> None:
    """Remove the folder while leaving all render jobs intact."""
    dispatcher.delete_job_group(group.group_id, expected_revision=group.revision)


def remove_jobs_from_groups(dispatcher: DispatcherClient, job_ids: Iterable[str]) -> None:
    dispatcher.remove_jobs_from_groups(_job_ids(job_ids))
