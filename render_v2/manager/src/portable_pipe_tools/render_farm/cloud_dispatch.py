from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import socket
import subprocess
import time
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen
from uuid import uuid4

from portable_pipe_tools.render_farm.queue import (
    create_directory_with_retry,
    read_json_object,
    write_json_atomic,
)


DispatcherRole = Literal["submit", "worker", "manager", "viewer"]
CLOUD_SETTINGS_SCHEMA_VERSION = 1
CLOUD_SETTINGS_FILENAME = "cloud_connection.json"
DEFAULT_REQUEST_TIMEOUT_SECONDS = 20.0
DEFAULT_RETRY_DELAYS_SECONDS = (0.25, 1.0)
USER_AGENT = "DefectRenderFarm/1.0"
BUILTIN_VIEWER_API_URL = (
    "http://127.0.0.1:8795"
)
BUILTIN_VIEWER_TOKEN = "defect_viewer_v1_ec3027609d1c5e4934ab5bf574f6cf231b02547d6d968ce45bc53092dc9499f8"


class DispatcherError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str = "dispatcher_error",
        response: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.response = response


class DispatcherConnectionError(DispatcherError):
    pass


class DispatcherConfigurationError(DispatcherError):
    pass


@dataclass(frozen=True)
class DispatcherConnection:
    api_url: str
    role: DispatcherRole
    token: str = field(repr=False)

    def __post_init__(self) -> None:
        normalized_url = self.api_url.strip().rstrip("/")
        if urlparse(normalized_url).hostname == "defect-farm-api.twilight-tooth-7b7c.workers.dev":
            raise DispatcherConfigurationError("V2 cannot connect to the V1 production dispatcher. Configure a separate V2 service.")
        if not normalized_url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
            raise DispatcherConfigurationError(
                "Dispatcher URL must use HTTPS (localhost HTTP is allowed for tests)."
            )
        if not self.token.strip():
            raise DispatcherConfigurationError("Dispatcher token cannot be empty.")
        object.__setattr__(self, "api_url", normalized_url)
        object.__setattr__(self, "token", self.token.strip())


@dataclass(frozen=True)
class CloudJobLease:
    job: dict[str, Any]
    lease_token: str
    lease_expires_at: int
    stop_requested: bool

    @property
    def job_id(self) -> str:
        value = self.job.get("job_id")
        if not isinstance(value, str) or not value.strip():
            raise DispatcherError("Claim response did not contain a valid job_id.")
        return value.strip()


@dataclass(frozen=True)
class CloudClaimResult:
    lease: CloudJobLease | None
    stop_requested: bool


def get_default_cloud_settings_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data)
    else:
        base = Path.home() / "AppData" / "Local"
    return base / "DefectStudio" / "RenderFarmV2" / CLOUD_SETTINGS_FILENAME


def load_cloud_settings(settings_path: Path | None = None) -> dict[str, Any]:
    path = settings_path or get_default_cloud_settings_path()
    try:
        return read_json_object(path)
    except (FileNotFoundError, OSError, ValueError):
        return {}


def save_cloud_settings(
    *,
    api_url: str,
    submit_token: str | None = None,
    worker_token: str | None = None,
    manager_token: str | None = None,
    settings_path: Path | None = None,
) -> Path:
    path = settings_path or get_default_cloud_settings_path()
    settings = load_cloud_settings(path)
    settings["schema_version"] = CLOUD_SETTINGS_SCHEMA_VERSION
    settings["api_url"] = api_url.strip().rstrip("/")
    for key, value in (
        ("submit_token", submit_token),
        ("worker_token", worker_token),
        ("manager_token", manager_token),
    ):
        if value is not None:
            cleaned = value.strip()
            if cleaned:
                settings[key] = cleaned
            else:
                settings.pop(key, None)
    create_directory_with_retry(path.parent, parents=True, exist_ok=True)
    write_json_atomic(path, settings)
    if os.name == "nt" and (username := os.environ.get("USERNAME")):
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(
            [
                "icacls.exe",
                str(path),
                "/inheritance:r",
                "/grant:r",
                f"{username}:(F)",
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
    return path


def load_dispatcher_connection(
    role: DispatcherRole,
    *,
    settings_path: Path | None = None,
    required: bool = False,
) -> DispatcherConnection | None:
    settings = load_cloud_settings(settings_path)
    api_url = str(
        os.environ.get("DEFECT_FARM_API_URL")
        or settings.get("api_url")
        or (BUILTIN_VIEWER_API_URL if role == "viewer" else "")
    ).strip()
    token_environment_name = f"DEFECT_FARM_{role.upper()}_TOKEN"
    token = str(
        os.environ.get(token_environment_name)
        or settings.get(f"{role}_token")
        or ("local-viewer-token-for-tests" if role == "viewer" else "")
        or ""
    ).strip()
    if not api_url and not token and not required:
        return None
    if not api_url:
        raise DispatcherConfigurationError(
            "The Cloud Dispatcher URL has not been configured."
        )
    if not token:
        raise DispatcherConfigurationError(
            f"The Cloud Dispatcher {role} token has not been configured."
        )
    return DispatcherConnection(api_url=api_url, role=role, token=token)


class DispatcherClient:
    def __init__(
        self,
        connection: DispatcherConnection,
        *,
        timeout_seconds: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
        retry_delays_seconds: tuple[float, ...] = DEFAULT_RETRY_DELAYS_SECONDS,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.connection = connection
        self.timeout_seconds = timeout_seconds
        self.retry_delays_seconds = retry_delays_seconds

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        query: dict[str, str | int | None] | None = None,
        headers: dict[str, str] | None = None,
        authenticated: bool = True,
    ) -> dict[str, Any]:
        url = f"{self.connection.api_url}{path}"
        if query:
            encoded_query = urlencode(
                {key: value for key, value in query.items() if value is not None}
            )
            if encoded_query:
                url = f"{url}?{encoded_query}"
        payload = None
        request_headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            **(headers or {}),
        }
        if authenticated:
            request_headers["Authorization"] = f"Bearer {self.connection.token}"
        if body is not None:
            payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers["Content-Type"] = "application/json"

        delays = (*self.retry_delays_seconds, None)
        for attempt, retry_delay in enumerate(delays, start=1):
            request = Request(
                url=url,
                data=payload,
                headers=request_headers,
                method=method,
            )
            try:
                with urlopen(request, timeout=self.timeout_seconds) as response:
                    raw_response = response.read()
                    parsed = json.loads(raw_response.decode("utf-8"))
                    if not isinstance(parsed, dict):
                        raise DispatcherError(
                            "Dispatcher returned JSON that was not an object."
                        )
                    return parsed
            except HTTPError as error:
                raw_error = error.read()
                parsed_error: dict[str, Any] | None = None
                try:
                    decoded_error = json.loads(raw_error.decode("utf-8"))
                    if isinstance(decoded_error, dict):
                        parsed_error = decoded_error
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass
                error_info = (
                    parsed_error.get("error")
                    if isinstance(parsed_error, dict)
                    else None
                )
                code = (
                    str(error_info.get("code") or "http_error")
                    if isinstance(error_info, dict)
                    else "http_error"
                )
                message = (
                    str(error_info.get("message") or error.reason)
                    if isinstance(error_info, dict)
                    else str(error.reason)
                )
                if error.code >= 500 and retry_delay is not None:
                    time.sleep(retry_delay)
                    continue
                raise DispatcherError(
                    message,
                    status=error.code,
                    code=code,
                    response=parsed_error,
                ) from error
            except (URLError, TimeoutError, socket.timeout, OSError) as error:
                if retry_delay is not None:
                    time.sleep(retry_delay)
                    continue
                reason = getattr(error, "reason", error)
                raise DispatcherConnectionError(
                    f"Could not reach the Cloud Dispatcher after {attempt} attempts: {reason}",
                    code="dispatcher_unavailable",
                ) from error
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise DispatcherError(
                    f"Dispatcher returned invalid JSON: {error}",
                    code="invalid_response",
                ) from error
        raise AssertionError("Dispatcher request retry loop exited unexpectedly")

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health", authenticated=False)

    def check_auth(self) -> DispatcherRole:
        response = self._request("GET", "/api/v1/auth/check")
        role = response.get("role")
        if role not in {"submit", "worker", "manager", "viewer"}:
            raise DispatcherError("Dispatcher authentication response was invalid.")
        return role

    def submit_job(self, job: dict[str, Any]) -> dict[str, Any]:
        job_id = str(job.get("job_id") or "").strip()
        if not job_id:
            raise ValueError("job must contain job_id")
        return self._request(
            "POST",
            "/api/v1/jobs",
            body=job,
            headers={"Idempotency-Key": job_id},
        )

    def claim_job(
        self,
        worker_id: str,
        *,
        app_version: str | None = None,
        capabilities: dict[str, Any] | None = None,
        claim_request_id: str | None = None,
    ) -> CloudClaimResult:
        response = self._request(
            "POST",
            "/api/v1/jobs/claim",
            body={
                "worker_id": worker_id,
                "claim_request_id": claim_request_id or str(uuid4()),
                "app_version": app_version,
                "capabilities": capabilities,
            },
        )
        stop_requested = bool(response.get("stop_requested"))
        if not response.get("job_available"):
            return CloudClaimResult(lease=None, stop_requested=stop_requested)
        job = response.get("job")
        lease_token = response.get("lease_token")
        lease_expires_at = response.get("lease_expires_at")
        if not isinstance(job, dict):
            raise DispatcherError("Claim response did not contain a job object.")
        if not isinstance(lease_token, str) or not lease_token:
            raise DispatcherError("Claim response did not contain a lease token.")
        if not isinstance(lease_expires_at, int):
            raise DispatcherError("Claim response did not contain a lease expiration.")
        return CloudClaimResult(
            lease=CloudJobLease(
                job=job,
                lease_token=lease_token,
                lease_expires_at=lease_expires_at,
                stop_requested=stop_requested,
            ),
            stop_requested=stop_requested,
        )

    @staticmethod
    def _lease_body(
        worker_id: str,
        lease_token: str,
        **values: Any,
    ) -> dict[str, Any]:
        return {
            "worker_id": worker_id,
            "lease_token": lease_token,
            **values,
        }

    def heartbeat_job(
        self,
        job_id: str,
        worker_id: str,
        lease_token: str,
        *,
        progress: float | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/heartbeat",
            body=self._lease_body(
                worker_id,
                lease_token,
                **({"progress": progress} if progress is not None else {}),
            ),
        )

    def release_job(
        self,
        job_id: str,
        worker_id: str,
        lease_token: str,
        *,
        reason: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/release",
            body=self._lease_body(worker_id, lease_token, reason=reason),
        )

    def complete_job(
        self,
        job_id: str,
        worker_id: str,
        lease_token: str,
        *,
        result: dict[str, Any] | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/complete",
            body=self._lease_body(
                worker_id,
                lease_token,
                result=result or {},
                **({"reason": reason} if reason else {}),
            ),
        )

    def fail_job(
        self,
        job_id: str,
        worker_id: str,
        lease_token: str,
        *,
        reason: str,
        retryable: bool = True,
        result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/fail",
            body=self._lease_body(
                worker_id,
                lease_token,
                reason=reason,
                retryable=retryable,
                result=result or {},
            ),
        )

    def list_jobs(
        self,
        *,
        status: str | None = None,
        project: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        response = self._request(
            "GET",
            "/api/v1/jobs",
            query={
                "status": status,
                "project": project,
                "limit": limit,
                "offset": offset,
            },
        )
        jobs = response.get("jobs")
        if not isinstance(jobs, list) or not all(isinstance(job, dict) for job in jobs):
            raise DispatcherError("Job list response was invalid.")
        return jobs

    def list_job_groups(self) -> list[dict[str, Any]]:
        response = self._request("GET", "/api/v1/job-groups")
        groups = response.get("groups")
        if not isinstance(groups, list) or not all(isinstance(group, dict) for group in groups):
            raise DispatcherError("Render job group list response was invalid.")
        return groups

    def create_job_group(
        self, group_id: str, name: str, job_ids: list[str]
    ) -> dict[str, Any]:
        """The caller retains a stable group ID throughout request retries."""
        if not group_id.strip():
            raise ValueError("A stable group_id is required")
        return self._request(
            "POST", "/api/v1/job-groups",
            body={"group_id": group_id, "name": name, "job_ids": job_ids},
        )

    def rename_job_group(
        self, group_id: str, name: str, *, expected_revision: int
    ) -> dict[str, Any]:
        return self._request(
            "PUT", f"/api/v1/job-groups/{quote(group_id, safe='')}",
            body={"name": name, "expected_revision": expected_revision},
        )

    def delete_job_group(
        self, group_id: str, *, expected_revision: int
    ) -> dict[str, Any]:
        return self._request(
            "DELETE", f"/api/v1/job-groups/{quote(group_id, safe='')}",
            body={"expected_revision": expected_revision},
        )

    def remove_jobs_from_groups(self, job_ids: list[str]) -> dict[str, Any]:
        return self._request(
            "POST", "/api/v1/job-groups/remove-jobs", body={"job_ids": job_ids}
        )

    def list_schedules(self) -> list[dict[str, Any]]:
        response = self._request("GET", "/api/v1/group-schedules")
        schedules = response.get("schedules")
        if not isinstance(schedules, list) or not all(isinstance(item, dict) for item in schedules):
            raise DispatcherError("Scheduled group list response was invalid.")
        return schedules

    def enroll_group_schedule(self, group_id: str) -> dict[str, Any]:
        if not isinstance(group_id, str) or not group_id.strip():
            raise ValueError("A render group ID is required")
        return self._request("POST", "/api/v1/group-schedules", body={"group_id": group_id})

    def update_schedule(
        self, schedule_id: str, *, expected_revision: int,
        time_pst: str | None = None, weekdays: list[int] | None = None,
        enabled: bool | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"expected_revision": expected_revision}
        if time_pst is not None:
            body["time"] = time_pst
        if weekdays is not None:
            body["weekdays"] = weekdays
        if enabled is not None:
            body["enabled"] = enabled
        return self._request(
            "PUT", f"/api/v1/group-schedules/{quote(schedule_id, safe='')}", body=body,
        )

    def delete_schedule(self, schedule_id: str, *, expected_revision: int) -> dict[str, Any]:
        return self._request(
            "DELETE", f"/api/v1/group-schedules/{quote(schedule_id, safe='')}",
            body={"expected_revision": expected_revision},
        )

    def list_schedule_runs(self, schedule_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        response = self._request(
            "GET", f"/api/v1/group-schedules/{quote(schedule_id, safe='')}/runs", query={"limit": limit},
        )
        runs = response.get("runs")
        if not isinstance(runs, list) or not all(isinstance(item, dict) for item in runs):
            raise DispatcherError("Scheduled rendering history response was invalid.")
        return runs

    def claim_schedule_run(self, worker_id: str, projects: list[str]) -> dict[str, Any]:
        return self._request(
            "POST", "/api/v1/schedule-runs/claim", body={"worker_id": worker_id, "projects": projects},
        )

    def heartbeat_schedule_run(self, run_id: str, worker_id: str, lease_token: str) -> dict[str, Any]:
        return self._request(
            "POST", f"/api/v1/schedule-runs/{quote(run_id, safe='')}/heartbeat",
            body=self._lease_body(worker_id, lease_token),
        )

    def save_schedule_run_plan(
        self, run_id: str, *, worker_id: str, lease_token: str,
        source_job_id: str, plan: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "POST", f"/api/v1/schedule-runs/{quote(run_id, safe='')}/plans",
            body=self._lease_body(worker_id, lease_token, source_job_id=source_job_id, plan=plan),
        )

    def get_schedule_run(self, run_id: str, *, worker_id: str, lease_token: str) -> dict[str, Any]:
        return self._request(
            "GET", f"/api/v1/schedule-runs/{quote(run_id, safe='')}",
            query={"worker_id": worker_id, "lease_token": lease_token},
        )

    def rerender_schedule_run_job(
        self, run_id: str, source_job_id: str, *, worker_id: str, lease_token: str,
        job: dict[str, Any], request_id: str, expected_revision: int,
        replace_source_group_id: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST", f"/api/v1/schedule-runs/{quote(run_id, safe='')}/jobs/{quote(source_job_id, safe='')}/rerender",
            body=self._lease_body(
                worker_id, lease_token, job=job, request_id=request_id,
                expected_revision=expected_revision, replace_source_group_id=replace_source_group_id,
            ),
        )

    def finish_schedule_run(
        self, run_id: str, *, worker_id: str, lease_token: str, outcome: str, message: str = "",
    ) -> dict[str, Any]:
        return self._request(
            "POST", f"/api/v1/schedule-runs/{quote(run_id, safe='')}/finish",
            body=self._lease_body(worker_id, lease_token, outcome=outcome, message=message),
        )

    def get_job(self, job_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/jobs/{quote(job_id, safe='')}")

    def delete_job(self, job_id: str) -> dict[str, Any]:
        return self._request(
            "DELETE",
            f"/api/v1/jobs/{quote(job_id, safe='')}",
        )

    def clear_blacklist(self, job_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/clear-blacklist",
            body={},
        )

    def stop_job(
        self,
        job_id: str,
        *,
        expected_attempt: int,
        expected_status: str,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/stop",
            body={
                "request_id": request_id or str(uuid4()),
                "expected_attempt": expected_attempt,
                "expected_status": expected_status,
            },
        )

    def requeue_job(
        self,
        job_id: str,
        *,
        expected_attempt: int,
        expected_status: str,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/requeue",
            body={
                "request_id": request_id or str(uuid4()),
                "expected_attempt": expected_attempt,
                "expected_status": expected_status,
            },
        )

    def resubmit_job(
        self,
        job_id: str,
        *,
        submitted_by: str,
        submitted_user: str,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(job_id, safe='')}/resubmit",
            body={
                "request_id": request_id or str(uuid4()),
                "submitted_by": submitted_by,
                "submitted_user": submitted_user,
            },
        )

    def replace_job(
        self,
        source_job_id: str,
        replacement_job: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(source_job_id, safe='')}/replace",
            body=replacement_job,
        )

    def rerender_job(
        self,
        source_job_id: str,
        job: dict[str, Any],
        *,
        expected_revision: int,
        request_id: str,
        replace_source_group_id: str | None = None,
    ) -> dict[str, Any]:
        """Atomically submit a new output version from a completed job."""
        if not request_id.strip():
            raise ValueError("A stable rerender request_id is required")
        if replace_source_group_id is not None and (
            not isinstance(replace_source_group_id, str) or not replace_source_group_id.strip()
        ):
            raise ValueError("A group ID is required for group replacement")
        action = "rerender-in-group" if replace_source_group_id is not None else "rerender"
        return self._request(
            "POST",
            f"/api/v1/jobs/{quote(source_job_id, safe='')}/{action}",
            body={
                "request_id": request_id,
                "expected_revision": expected_revision,
                "job": job,
                **({"replace_source_group_id": replace_source_group_id} if replace_source_group_id is not None else {}),
            },
        )

    def list_projects(self, *, include_inactive: bool = False) -> list[dict[str, Any]]:
        response = self._request("GET", "/api/v1/projects",
                                 query={"include_inactive": "true" if include_inactive else None})
        projects = response.get("projects")
        if not isinstance(projects, list) or not all(isinstance(project, dict) for project in projects):
            raise DispatcherError("Dispatcher returned an invalid project list.")
        return projects

    def create_project(self, project_id: str, display_name: str, *, active: bool = True) -> dict[str, Any]:
        response = self._request("POST", "/api/v1/projects", body={
            "project_id": project_id, "display_name": display_name, "active": active,
        })
        project = response.get("project")
        if not isinstance(project, dict):
            raise DispatcherError("Dispatcher returned an invalid project.")
        return project

    def update_project(self, project_id: str, display_name: str, *, active: bool, revision: int) -> dict[str, Any]:
        response = self._request("PUT", f"/api/v1/projects/{quote(project_id, safe='')}", body={
            "display_name": display_name, "active": active, "revision": revision,
        })
        project = response.get("project")
        if not isinstance(project, dict):
            raise DispatcherError("Dispatcher returned an invalid project.")
        return project

    def list_workers(self) -> list[dict[str, Any]]:
        response = self._request("GET", "/api/v1/workers")
        workers = response.get("workers")
        if not isinstance(workers, list) or not all(
            isinstance(worker, dict) for worker in workers
        ):
            raise DispatcherError("Worker list response was invalid.")
        return workers

    def request_worker_stop(self, worker_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/workers/{quote(worker_id, safe='')}/stop",
            body={},
        )

    def remove_stale_worker(
        self,
        worker_id: str,
        *,
        expected_last_seen_at: str,
    ) -> dict[str, Any]:
        return self._request(
            "DELETE",
            f"/api/v1/workers/{quote(worker_id, safe='')}",
            body={"expected_last_seen_at": expected_last_seen_at},
        )

    def acknowledge_worker_stop(self, worker_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/workers/{quote(worker_id, safe='')}/stop-ack",
            body={},
        )
