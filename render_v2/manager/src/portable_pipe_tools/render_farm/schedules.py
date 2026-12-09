"""Shared group schedules follow Pacific local time, including daylight saving."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherError


PST = timezone(timedelta(hours=-8), name="PST")
PDT = timezone(timedelta(hours=-7), name="PDT")
PACIFIC_TIMEZONE = "America/Los_Angeles"
try:
    _PACIFIC_ZONE = ZoneInfo(PACIFIC_TIMEZONE)
except ZoneInfoNotFoundError:
    # Standard Windows Python installations often have no IANA database.
    # Current US rules cover every date in this feature's render history.
    _PACIFIC_ZONE = None
WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
RUN_STATUSES = frozenset({
    "pending", "executing", "submitted", "rendering", "complete", "failed", "skipped", "canceled",
})


@dataclass(frozen=True)
class RenderSchedule:
    schedule_id: str
    group_id: str
    group_name: str
    group_job_count: int
    enabled: bool
    draft: bool
    time_pst: str
    weekdays: tuple[int, ...]
    revision: int
    next_run_utc: str = ""
    created_utc: str = ""
    updated_utc: str = ""
    last_submitted_utc: str = ""
    last_rendered_utc: str = ""
    last_run_status: str = ""
    last_message: str = ""


@dataclass(frozen=True)
class ScheduleRunJob:
    source_job_id: str
    project: str = ""
    request_id: str = ""
    new_job_id: str = ""
    status: str = ""
    render_finished_utc: str = ""
    message: str = ""


@dataclass(frozen=True)
class ScheduleRun:
    run_id: str
    schedule_id: str
    group_id: str
    group_name: str
    status: str
    scheduled_for_utc: str
    started_utc: str = ""
    submitted_utc: str = ""
    rendered_utc: str = ""
    finished_utc: str = ""
    message: str = ""
    source_job_count: int = 0
    submitted_job_count: int = 0
    completed_job_count: int = 0
    failed_job_count: int = 0
    jobs: tuple[ScheduleRunJob, ...] = ()


def validate_schedule_time(value: str) -> str:
    """Accept a 24-hour local clock time without allowing ambiguous AM/PM input."""
    if not isinstance(value, str):
        raise ValueError("Enter the render time in 24-hour HH:MM format, for example 22:30.")
    value = value.strip()
    if not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError("Enter the render time in 24-hour HH:MM format, for example 22:30.")
    return value


def validate_schedule_weekdays(values: Iterable[int]) -> tuple[int, ...]:
    """Weekdays are Monday=0 through Sunday=6, independent of the Windows locale."""
    if isinstance(values, (str, bytes)):
        raise ValueError("Select at least one day of the week.")
    try:
        days = tuple(values)
    except TypeError as error:
        raise ValueError("Select at least one day of the week.") from error
    if not days or any(type(day) is not int or not 0 <= day <= 6 for day in days):
        raise ValueError("Select at least one valid day of the week (Monday through Sunday).")
    return tuple(sorted(set(days)))


def format_schedule_weekdays(values: Iterable[int]) -> str:
    days = tuple(values)
    return ", ".join(WEEKDAY_NAMES[day] for day in validate_schedule_weekdays(days)) if days else "--"


def pacific_timezone_for_utc(value: datetime):
    """Return Pacific's offset at a UTC instant without using the host's zone."""
    if _PACIFIC_ZONE is not None:
        return _PACIFIC_ZONE
    value = value.astimezone(timezone.utc)
    year = value.year
    march_sunday = 1 + (6 - datetime(year, 3, 1).weekday()) % 7 + 7
    november_sunday = 1 + (6 - datetime(year, 11, 1).weekday()) % 7
    daylight_start = datetime(year, 3, march_sunday, 10, tzinfo=timezone.utc)
    daylight_end = datetime(year, 11, november_sunday, 9, tzinfo=timezone.utc)
    return PDT if daylight_start <= value < daylight_end else PST


def format_pacific_timestamp(value: str | datetime | None) -> str:
    """Display a UTC/offset-aware timestamp as PST in winter or PDT in summer."""
    if not value:
        return "--"
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        utc_value = parsed.astimezone(timezone.utc)
        return utc_value.astimezone(pacific_timezone_for_utc(utc_value)).strftime("%Y-%m-%d %H:%M:%S %Z")
    except (TypeError, ValueError, OverflowError, AttributeError):
        return "--"


# Retain the old import name for callers updating independently of the Manager.
format_pst_timestamp = format_pacific_timestamp


def _invalid_schedule() -> DispatcherError:
    return DispatcherError("The dispatcher returned invalid scheduled rendering data.", code="invalid_dispatcher_response")


def _string(payload: dict[str, Any], key: str, *, required: bool = False) -> str:
    value = payload.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise _invalid_schedule()
    return value


def _count(payload: dict[str, Any], key: str, *, default: int | None = None) -> int:
    value = payload.get(key, default)
    if type(value) is not int or value < 0:
        raise _invalid_schedule()
    return value


def parse_schedule(payload: Any) -> RenderSchedule:
    if not isinstance(payload, dict):
        raise _invalid_schedule()
    zone, offset = payload.get("timezone"), payload.get("utc_offset_minutes")
    if (type(payload.get("enabled")) is not bool or type(payload.get("draft")) is not bool
            or type(offset) is not int
            or not ((zone == PACIFIC_TIMEZONE and offset in (-480, -420))
                    or (zone == "PST" and offset == -480))):
        raise _invalid_schedule()
    enabled, draft = payload["enabled"], payload["draft"]
    time_pst, weekdays = payload.get("time"), payload.get("weekdays")
    if not isinstance(weekdays, list):
        raise _invalid_schedule()
    try:
        if time_pst is None and draft and not enabled and not weekdays:
            time_pst, days = "", ()
        else:
            time_pst = validate_schedule_time(time_pst)
            days = validate_schedule_weekdays(weekdays)
            if len(days) != len(weekdays) or draft:
                raise ValueError("Invalid saved schedule.")
    except ValueError as error:
        raise _invalid_schedule() from error
    return RenderSchedule(
        schedule_id=_string(payload, "schedule_id", required=True),
        group_id=_string(payload, "group_id", required=True),
        group_name=_string(payload, "group_name", required=True),
        group_job_count=_count(payload, "group_job_count"),
        enabled=enabled, draft=draft, time_pst=time_pst, weekdays=days,
        revision=_count(payload, "revision"),
        **{key: _string(payload, key) for key in (
            "next_run_utc", "created_utc", "updated_utc", "last_submitted_utc",
            "last_rendered_utc", "last_run_status", "last_message",
        )},
    )


def parse_schedule_run(payload: Any) -> ScheduleRun:
    if not isinstance(payload, dict) or payload.get("status") not in RUN_STATUSES:
        raise _invalid_schedule()
    jobs = payload.get("jobs", [])
    if not isinstance(jobs, list):
        raise _invalid_schedule()
    parsed_jobs = []
    for job in jobs:
        if not isinstance(job, dict):
            raise _invalid_schedule()
        parsed_jobs.append(ScheduleRunJob(
            source_job_id=_string(job, "source_job_id", required=True),
            **{key: _string(job, key) for key in (
                "project", "request_id", "new_job_id", "status", "render_finished_utc", "message",
            )},
        ))
    return ScheduleRun(
        **{key: _string(payload, key, required=True) for key in (
            "run_id", "schedule_id", "group_id", "group_name", "status", "scheduled_for_utc",
        )},
        **{key: _string(payload, key) for key in (
            "started_utc", "submitted_utc", "rendered_utc", "finished_utc", "message",
        )},
        **{key: _count(payload, key, default=0) for key in (
            "source_job_count", "submitted_job_count", "completed_job_count", "failed_job_count",
        )},
        jobs=tuple(parsed_jobs),
    )


def get_schedules(dispatcher: DispatcherClient) -> list[RenderSchedule]:
    schedules = [parse_schedule(payload) for payload in dispatcher.list_schedules()]
    if (len({schedule.schedule_id for schedule in schedules}) != len(schedules)
            or len({schedule.group_id for schedule in schedules}) != len(schedules)):
        raise _invalid_schedule()
    return schedules


def enroll_group_schedule(dispatcher: DispatcherClient, group_id: str) -> RenderSchedule:
    """Enrollment only creates an inactive draft; Submit supplies and enables its clock."""
    return parse_schedule(dispatcher.enroll_group_schedule(group_id).get("schedule"))


def submit_schedule(
    dispatcher: DispatcherClient, schedule: RenderSchedule, *, time_pst: str, weekdays: Iterable[int],
) -> RenderSchedule:
    time_pst, days = validate_schedule_time(time_pst), validate_schedule_weekdays(weekdays)
    return parse_schedule(dispatcher.update_schedule(
        schedule.schedule_id, expected_revision=schedule.revision,
        time_pst=time_pst, weekdays=list(days), enabled=True,
    ).get("schedule"))


def set_schedule_enabled(
    dispatcher: DispatcherClient, schedule: RenderSchedule, enabled: bool,
) -> RenderSchedule:
    if type(enabled) is not bool:
        raise ValueError("Enabled must be true or false.")
    if enabled and schedule.draft:
        raise ValueError("Submit a time and days before enabling this schedule.")
    return parse_schedule(dispatcher.update_schedule(
        schedule.schedule_id, expected_revision=schedule.revision, enabled=enabled,
    ).get("schedule"))


def remove_schedule(dispatcher: DispatcherClient, schedule: RenderSchedule) -> None:
    """Remove the recurrence, retaining its group and render jobs."""
    dispatcher.delete_schedule(schedule.schedule_id, expected_revision=schedule.revision)


def get_schedule_runs(dispatcher: DispatcherClient, schedule_id: str, *, limit: int = 50) -> list[ScheduleRun]:
    return [parse_schedule_run(payload) for payload in dispatcher.list_schedule_runs(schedule_id, limit=limit)]
