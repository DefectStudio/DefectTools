"""Prepare a new version of a completed Unreal render without opening Unreal."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import getpass
import hashlib
import json
import ntpath
import os
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherError
from portable_pipe_tools.render_farm.queue import default_worker_name, safe_name, utc_now
from portable_pipe_tools.render_farm.render_job import RenderJob


_VERSION_STEM = re.compile(r"^(.+)_v(\d+)$", re.IGNORECASE)
_FILENAME_FIELDS = {"filenameformat": "output_file_name_format",
                    "mp4filenameformat": "mp4_file_name_format"}
_RUNTIME_FIELDS = {
    "revision", "updated_utc", "lease_token", "lease_expires_at", "stop_requested",
    "git_branch", "git_upstream", "git_commit_after_pull", "git_commit_before_pull",
    "git_pull_completed_utc", "git_pull_summary", "git_sync_status",
    "prepared_git_commit", "rendered_git_commit", "submitted_git_commit",
    "worker_output_directory", "worker_show_file_server_path", "worker_sync_policy",
    "worker_uproject", "worker_runtime_version", "worker_adapter", "worker_render_adapter",
    "resubmitted_from_job_id", "resubmitted_utc", "resubmitted_by", "resubmitted_user",
    "rerendered_from_job_id", "rerender_request_id", "rerendered_utc",
    "rerender_group_id", "rerender_replaced_source",
}
_FINGERPRINT_FIELDS = (
    "project", "uproject", "level", "sequence", "render_config", "frame_start",
    "frame_end", "frame_end_semantics", "output_directory", "output_file_name_format",
    "mp4_file_name_format", "overwrite_existing_mp4", "overwrite_existing_exr",
    "graph_variable_overrides",
)


@dataclass(frozen=True)
class RerenderPlan:
    source_job_id: str
    source_revision: int
    source_job_name: str
    next_version: int
    output_directory: Path
    source_data: dict[str, Any] = field(repr=False)
    stem_prefix: str
    request_id: str


def _relative_parts(value: Any) -> tuple[str, ...]:
    text = str(value or "").strip().replace("\\", "/")
    if not text or text.startswith("/") or ntpath.splitdrive(text)[0]:
        raise ValueError("The job needs a portable output-relative directory.")
    parts = tuple(part for part in text.split("/") if part not in ("", "."))
    if not parts or any(part == ".." or ":" in part or "\0" in part for part in parts):
        raise ValueError("The job's output-relative directory escapes its show folder.")
    return parts


def _output_layout(data: dict[str, Any]) -> tuple[str, int]:
    """Use the same <shot>_<render-name>_vNNN layout as the Unreal queue tool."""
    version = data.get("render_version")
    if type(version) is not int or version < 0:
        raise ValueError("The completed job has no valid render version.")
    outputs = data.get("outputs")
    if not isinstance(outputs, dict) or not any(outputs.get(key) is True for key in ("exr", "mp4")):
        raise ValueError("The job has no enabled EXR or MP4 output.")
    stems: list[str] = []
    for output, key in (("exr", "output_file_name_format"), ("mp4", "mp4_file_name_format")):
        if outputs.get(output) is not True:
            continue
        value = str(data.get(key) or "").replace("\\", "/")
        parts = _relative_parts(value)
        match = _VERSION_STEM.fullmatch(parts[0])
        if match is None or match[2] != f"{version:03d}":
            raise ValueError(f"{key} must use the job's versioned output stem (for example shot_beauty_v015).")
        if output == "mp4" and len(parts) != 1:
            raise ValueError("The MP4 output must use a versioned filename in the output parent folder.")
        if output == "exr" and len(parts) < 2:
            raise ValueError("The EXR output must use a versioned folder and frame filename.")
        stems.append(match[1])
    if any(stem.casefold() != stems[0].casefold() for stem in stems):
        raise ValueError("Enabled EXR and MP4 outputs must use the same version stem.")
    return stems[0], version


def _scope(data: dict[str, Any]) -> tuple[str, str, str]:
    stem, _ = _output_layout(data)
    return (str(data.get("project") or "").casefold(),
            "/".join(_relative_parts(data.get("output_relative_directory"))).casefold(),
            stem.casefold())


def _manager_output_directory(data: dict[str, Any], repository_root: str | Path) -> Path:
    root = Path(repository_root).expanduser().resolve(strict=True)
    project = str(data.get("project") or "").strip()
    if not project or project in {".", ".."} or any(char in project for char in "/\\:\0"):
        raise ValueError("The job has an invalid project folder name.")
    show_root = (root / project).resolve(strict=True)
    output = show_root.joinpath(*_relative_parts(data.get("output_relative_directory"))).resolve(strict=True)
    if not show_root.is_relative_to(root) or not output.is_relative_to(show_root):
        raise ValueError("The local render output folder escapes the configured repository.")
    if not output.is_dir():
        raise NotADirectoryError(f"The render output parent is not a directory: {output}")
    return output


def _highest_disk_version(output_directory: Path, stem_prefix: str) -> int:
    # MP4-only renders have no version directories. They must count too.
    folders = re.compile(rf"^{re.escape(stem_prefix)}_v(\d+)$", re.IGNORECASE)
    movies = re.compile(rf"^{re.escape(stem_prefix)}_v(\d+)\.mp4$", re.IGNORECASE)
    highest = 0
    with os.scandir(output_directory) as entries:
        for entry in entries:
            match = folders.fullmatch(entry.name)
            if match is not None and entry.is_dir():
                highest = max(highest, int(match[1]))
                continue
            match = movies.fullmatch(entry.name)
            if match is not None and entry.is_file():
                highest = max(highest, int(match[1]))
    return highest


def _load_job(dispatcher: DispatcherClient, job_id: str) -> dict[str, Any]:
    response = dispatcher.get_job(job_id)
    payload = response.get("job")
    if not isinstance(payload, dict) or payload.get("job_id") != job_id:
        raise DispatcherError("The dispatcher returned an incomplete render configuration.",
                              code="invalid_dispatcher_response", response=response)
    return deepcopy(payload)


def _validate_configuration(data: dict[str, Any]) -> None:
    if data.get("schema_version") != 1 or data.get("job_type") != "unreal_movie_render_graph":
        raise ValueError("Next-version rendering currently requires an Unreal Movie Render Graph job.")
    if data.get("status") != "complete":
        raise ValueError("Only a completed job can be rendered again as a new version. Refresh the Manager.")
    for key in ("project", "shot_name", "uproject", "level", "sequence", "render_config"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"The completed job is missing its {key} setting.")
    if type(data.get("revision")) is not int or data["revision"] < 0:
        raise ValueError("The completed job has no current dispatcher revision. Refresh the Manager.")
    stem, version = _output_layout(data)
    old_stem = f"{stem}_v{version:03d}".casefold()
    if any(part.casefold() == old_stem for part in _relative_parts(data.get("output_relative_directory"))):
        raise ValueError("The job's output-relative directory must be the unversioned output parent folder.")
    overrides = data.get("graph_variable_overrides")
    if not isinstance(overrides, dict):
        raise ValueError("The job has no reusable graph variable overrides.")
    by_name = {str(name).casefold(): value for name, value in overrides.items()}
    for output, name in (("exr", "filenameformat"), ("mp4", "mp4filenameformat")):
        if data["outputs"].get(output) is not True:
            continue
        override = by_name.get(name)
        expected = data[_FILENAME_FIELDS[name]]
        if (not isinstance(override, dict) or override.get("enabled") is not True
                or override.get("value") != expected or override.get("serialized_value") != expected):
            raise ValueError(f"The enabled {output.upper()} filename override disagrees with the saved output path.")


def prepare_next_version_rerender(
    job: RenderJob,
    dispatcher: DispatcherClient | None,
    repository_root: str | Path,
) -> RerenderPlan:
    """Read D1 and the local Dropbox view; make no queue or filesystem changes."""
    if job.control_source != "cloud":
        raise ValueError("Next-version rendering requires a D1-controlled job.")
    if dispatcher is None:
        raise DispatcherError("Next-version rendering requires the Manager Cloud Dispatcher key.",
                              code="dispatcher_not_configured")
    # Never use hydrate_cloud_render_job's worker-mutated terminal snapshot.
    source = _load_job(dispatcher, job.job_id)
    _validate_configuration(source)
    stem, old_version = _output_layout(source)
    output = _manager_output_directory(source, repository_root)
    highest = max(old_version, _highest_disk_version(output, stem))
    scope = _scope(source)
    offset = 0
    while True:
        page = dispatcher.list_jobs(project=source["project"], limit=100, offset=offset)
        for summary in page:
            version = summary.get("render_version")
            if (type(version) is not int or version <= highest
                    or str(summary.get("project") or "").casefold() != scope[0]
                    or summary.get("shot_name") != source["shot_name"]):
                continue
            other = summary
            if not all(key in other for key in ("output_relative_directory", "outputs")):
                other = _load_job(dispatcher, str(summary.get("job_id") or ""))
            try:
                other_scope = _scope(other)
            except ValueError:
                continue
            if other_scope == scope:
                highest = max(highest, version)
        if len(page) < 100:
            break
        offset += len(page)
    return RerenderPlan(job.job_id, source["revision"], job.job_name, highest + 1,
                        output, source, stem, uuid4().hex)


def _replace_stem(value: str, old_stem: str, new_stem: str) -> str:
    return re.sub(re.escape(old_stem) + r"(?=$|[./\\])", lambda _: new_stem,
                  value, flags=re.IGNORECASE)


def _update_snapshot(node: Any, replacements: dict[str, tuple[str, str]]) -> None:
    """Keep diagnostic queue snapshots truthful without touching asset versions."""
    if isinstance(node, dict):
        name = str(node.get("name") or "").casefold()
        pair = replacements.get(name)
        if pair:
            for key in ("value", "serialized_value"):
                if node.get(key) == pair[0]:
                    node[key] = pair[1]
        for child in node.values():
            _update_snapshot(child, replacements)
    elif isinstance(node, list):
        for child in node:
            _update_snapshot(child, replacements)


def _build_candidate(plan: RerenderPlan, version: int) -> dict[str, Any]:
    data = deepcopy(plan.source_data)
    old_version = data["render_version"]
    old_stem = f"{plan.stem_prefix}_v{old_version:03d}"
    new_stem = f"{plan.stem_prefix}_v{version:03d}"
    replacements: dict[str, tuple[str, str]] = {}
    for name, key in _FILENAME_FIELDS.items():
        old = str(data.get(key) or "")
        new = _replace_stem(old, old_stem, new_stem)
        data[key] = new
        replacements[name] = (old, new)
    for name, override in data["graph_variable_overrides"].items():
        pair = replacements.get(str(name).casefold())
        if pair and isinstance(override, dict):
            for key in ("value", "serialized_value"):
                if override.get(key) == pair[0]:
                    override[key] = pair[1]
    _update_snapshot(data.get("mrq_snapshot"), replacements)
    for key in _RUNTIME_FIELDS:
        data.pop(key, None)
    timestamp = utc_now()
    compact = re.sub(r"[^0-9TZ]", "", timestamp)
    shot = safe_name(data["shot_name"], "render_job")
    data.update({
        "job_id": f"{shot}_v{version:03d}_{compact}_{plan.request_id[:12]}",
        "batch_id": f"{safe_name(data['project'], 'project')}_manager_rerender_{plan.request_id}",
        "render_version": version,
        "status": "queued", "attempt": 0, "worker": None,
        "claimed_utc": None, "render_started_utc": None, "render_finished_utc": None,
        "result": None, "last_failure": None, "blacklisted_workers": [],
        "progress": 0, "progress_details": None,
        "submitted_utc": timestamp, "submitted_by": default_worker_name(),
        "submitted_user": getpass.getuser(), "sync_policy": "latest",
        "refresh_sequence_playback_range": True,
        "dispatcher_coordination": "cloud", "rerendered_from_job_id": plan.source_job_id,
        "rerender_request_id": plan.request_id,
    })
    if data.get("submitted_output_directory"):
        data["output_directory"] = data["submitted_output_directory"]
    fingerprint = {key: data.get(key) for key in _FINGERPRINT_FIELDS}
    if data.get("requires_vram_plus") is True:
        fingerprint["requires_vram_plus"] = True
    canonical = json.dumps(fingerprint, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    data["submission_fingerprint"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return data


def submit_next_version_rerender_receipt(
    plan: RerenderPlan,
    dispatcher: DispatcherClient,
    *,
    replace_source_group_id: str | None = None,
) -> dict[str, Any]:
    """Return a durable submission receipt, preserving stable retry identity."""
    version = max(plan.next_version, _highest_disk_version(plan.output_directory, plan.stem_prefix) + 1)
    for _ in range(10):
        candidate = _build_candidate(plan, version)
        try:
            response = dispatcher.rerender_job(
                plan.source_job_id, candidate, expected_revision=plan.source_revision,
                request_id=plan.request_id,
                **({"replace_source_group_id": replace_source_group_id}
                   if replace_source_group_id is not None else {}),
            )
        except DispatcherError as error:
            if error.code != "render_version_conflict":
                raise
            error_data = (error.response or {}).get("error")
            details = error_data.get("details") if isinstance(error_data, dict) else None
            next_version = details.get("next_render_version") if isinstance(details, dict) else None
            if type(next_version) is not int or next_version <= version:
                raise
            version = max(next_version, _highest_disk_version(plan.output_directory, plan.stem_prefix) + 1)
            continue
        payload = response.get("job")
        if not isinstance(payload, dict) or not payload.get("job_id"):
            raise DispatcherError("The dispatcher did not confirm the new render job.",
                                  code="invalid_dispatcher_response", response=response)
        if replace_source_group_id is not None and (
            response.get("source_deleted") is not True
            or response.get("group_id") != replace_source_group_id
        ):
            raise DispatcherError("The dispatcher did not confirm the old job was replaced in its group.",
                                  code="invalid_dispatcher_response", response=response)
        return response
    raise DispatcherError("Other submissions repeatedly claimed the next render version. Refresh and try again.",
                          code="render_version_contention")


def submit_next_version_rerender(
    plan: RerenderPlan,
    dispatcher: DispatcherClient,
    *,
    replace_source_group_id: str | None = None,
) -> dict[str, Any]:
    """Create a fresh job, advancing safely if another submission won a version."""
    return submit_next_version_rerender_receipt(
        plan, dispatcher, replace_source_group_id=replace_source_group_id
    )["job"]
