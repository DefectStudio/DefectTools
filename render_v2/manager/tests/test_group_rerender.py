from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherError
from portable_pipe_tools.render_farm.group_rerender import (
    GroupRerenderPreflightError,
    GroupRerenderResult,
    GroupRerenderSuccess,
    prepare_group_next_version_rerender,
    submit_group_next_version_rerender,
)
from portable_pipe_tools.render_farm.job_groups import JobGroup


def source(job_id: str, shot: str, project: str = "show", version: int = 15) -> dict:
    stem = f"{shot}_beauty_v{version:03d}"
    exr = f"{stem}/{stem}.{{frame_number}}"
    relative = f"sequences/{shot}/lite/unreal/_output"
    return {
        "schema_version": 1, "publisher_schema_version": 4,
        "job_id": job_id, "project": project, "job_type": "unreal_movie_render_graph",
        "shot_name": shot, "render_version": version, "revision": 4,
        "status": "complete", "priority": 50, "submitted_utc": "2026-12-08T00:00:00Z",
        "uproject": f"D:/{project}/{project}.uproject", "level": "/Game/Map.Map",
        "sequence": f"/Game/{shot}.{shot}", "render_config": "/Game/Beauty.Beauty",
        "frame_start": 1001, "frame_end": 1101, "frame_count": 100,
        "frame_end_semantics": "exclusive", "sync_policy": "latest",
        "output_relative_directory": relative, "output_directory": f"K:/{project}/{relative}",
        "submitted_output_directory": f"K:/{project}/{relative}",
        "output_file_name_format": exr, "mp4_file_name_format": stem,
        "outputs": {"exr": False, "mp4": True, "hero": True},
        "overwrite_existing_mp4": True, "overwrite_existing_exr": False,
        "graph_variable_overrides": {
            "FileNameFormat": {"enabled": True, "value": exr, "serialized_value": exr},
            "MP4FileNameFormat": {"enabled": True, "value": stem, "serialized_value": stem},
            "Hero": {"enabled": True, "value": True, "serialized_value": "True"},
        },
    }


class AtomicMemoryFarm:
    """A tiny replacement endpoint; the API suite tests the actual SQL boundary."""

    def __init__(self, jobs: list[dict]):
        self.jobs = {job["job_id"]: deepcopy(job) for job in jobs}
        self.group = JobGroup("folder-one", "Nightly", tuple(self.jobs), 1)
        self.enabled = True
        self.deleted = False
        self.reads = Counter()
        self.pages = Counter()
        self.calls: list[tuple[str, str]] = []
        self.receipts: dict[str, dict] = {}
        self.fail_before: set[str] = set()
        self.fail_after: set[str] = set()
        self.unconfirmed_once: set[str] = set()
        self.moved_receipts: set[str] = set()
        self.change_on_list = False

    def health(self):
        return {"features": {"group_rerender_replace": self.enabled}}

    def list_job_groups(self):
        if self.deleted:
            return []
        return [{"group_id": self.group.group_id, "name": self.group.name,
                 "job_ids": list(self.group.job_ids), "revision": self.group.revision}]

    def get_job(self, job_id):
        self.reads[job_id] += 1
        if job_id not in self.jobs:
            raise DispatcherError("Job missing", status=404, code="job_not_found")
        return {"job": deepcopy(self.jobs[job_id])}

    def list_jobs(self, *, project, limit, offset):
        self.pages[(project, offset)] += 1
        if self.change_on_list:
            self.group = replace(self.group, revision=self.group.revision + 1)
            self.change_on_list = False
        jobs = [deepcopy(job) for job in self.jobs.values() if job["project"] == project]
        return jobs[offset:offset + limit]

    def rerender_job(self, source_id, payload, *, expected_revision, request_id,
                     replace_source_group_id=None):
        self.calls.append((source_id, request_id))
        if request_id in self.receipts:
            receipt = deepcopy(self.receipts[request_id])
            receipt["group_member"] = request_id not in self.moved_receipts
            return receipt
        if source_id in self.fail_before:
            self.fail_before.remove(source_id)
            raise DispatcherError("Temporary connection outage", code="network_error")
        if self.deleted or replace_source_group_id != self.group.group_id:
            raise DispatcherError("Group no longer exists", status=409, code="group_changed")
        if source_id not in self.group.job_ids:
            raise DispatcherError("Source left the group", status=409, code="group_changed")
        original = self.jobs[source_id]
        if original["status"] != "complete" or original["revision"] != expected_revision:
            raise DispatcherError("Source changed", status=409, code="job_state_changed")
        version = payload["render_version"]
        same = [job["render_version"] for job in self.jobs.values()
                if job["project"] == payload["project"] and job["shot_name"] == payload["shot_name"]]
        if same and version <= max(same):
            raise DispatcherError("Version claimed", status=409, code="render_version_conflict",
                                  response={"error": {"details": {"next_render_version": max(same) + 1}}})
        self.jobs[payload["job_id"]] = deepcopy(payload)
        del self.jobs[source_id]
        self.group = replace(self.group, revision=self.group.revision + 1,
                             job_ids=tuple(payload["job_id"] if value == source_id else value
                                           for value in self.group.job_ids))
        receipt = {"job": deepcopy(payload), "source_deleted": True,
                   "group_id": self.group.group_id, "group_member": True}
        self.receipts[request_id] = receipt
        if source_id in self.fail_after:
            self.fail_after.remove(source_id)
            raise DispatcherError("Response lost after commit", code="network_error")
        if source_id in self.unconfirmed_once:
            self.unconfirmed_once.remove(source_id)
            unconfirmed = deepcopy(receipt)
            unconfirmed.pop("source_deleted")
            return unconfirmed
        return deepcopy(receipt)


class GroupRerenderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="group-rerender-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.sources = [source("source-a", "SHOT_A"), source("source-b", "SHOT_B")]
        self.farm = AtomicMemoryFarm(self.sources)
        self.make_outputs()

    def make_outputs(self):
        for job in self.farm.jobs.values():
            output = self.root / job["project"] / job["output_relative_directory"]
            output.mkdir(parents=True, exist_ok=True)

    def prepare(self):
        return prepare_group_next_version_rerender(self.farm.group, self.farm, self.root)

    def test_preflight_uses_fresh_all_project_members_and_caches_shared_reads(self):
        third = source("source-c", "SHOT_C", project="other-show")
        self.farm.jobs[third["job_id"]] = third
        stale = self.farm.group
        self.farm.group = replace(stale, job_ids=(*stale.job_ids, third["job_id"]), revision=2)
        self.make_outputs()
        output = self.root / self.sources[0]["project"] / self.sources[0]["output_relative_directory"]
        (output / "SHOT_A_beauty_v020.mp4").touch()
        plan = prepare_group_next_version_rerender(stale, self.farm, self.root)
        self.assertEqual(3, len(plan.plans))
        self.assertEqual(2, plan.group.revision)
        self.assertEqual([21, 16, 16], [item.next_version for item in plan.plans])
        self.assertEqual({"source-a": 1, "source-b": 1, "source-c": 1}, dict(self.farm.reads))
        self.assertEqual({("show", 0): 1, ("other-show", 0): 1}, dict(self.farm.pages))
        self.assertEqual([], self.farm.calls)

    def test_invalid_member_blocks_entire_preflight_and_collects_failures(self):
        self.farm.jobs["source-a"]["status"] = "rendering"
        self.farm.jobs["source-b"]["graph_variable_overrides"] = {}
        with self.assertRaises(GroupRerenderPreflightError) as raised:
            self.prepare()
        self.assertEqual({"source-a", "source-b"}, {failure.source_job_id for failure in raised.exception.failures})
        self.assertIn("No jobs were submitted", str(raised.exception))
        self.assertEqual([], self.farm.calls)

    def test_group_change_during_preflight_is_rejected_without_writes(self):
        self.farm.change_on_list = True
        with self.assertRaisesRegex(ValueError, "group changed"):
            self.prepare()
        self.assertEqual([], self.farm.calls)

    def test_same_output_multiple_sources_forecast_distinct_versions(self):
        self.farm = AtomicMemoryFarm([source("source-a", "SHOT_A", version=15),
                                     source("source-b", "SHOT_A", version=14)])
        self.make_outputs()
        plan = self.prepare()
        self.assertEqual([16, 17], [item.next_version for item in plan.plans])
        result = submit_group_next_version_rerender(plan, self.farm)
        self.assertEqual([16, 17], [item.payload["render_version"] for item in result.submitted])
        self.assertEqual(2, len(self.farm.group.job_ids))

    def test_replacements_keep_group_size_and_settings_and_confirm_old_deletion(self):
        plan = self.prepare()
        progress = []
        result = submit_group_next_version_rerender(plan, self.farm, on_progress=progress.append)
        self.assertEqual(2, len(result.submitted))
        self.assertEqual((), result.errors)
        self.assertTrue(result.started)
        self.assertTrue(all(item.source_deleted and item.group_member for item in result.submitted))
        self.assertEqual(2, len(self.farm.jobs))
        self.assertEqual("folder-one", self.farm.group.group_id)
        self.assertTrue(all(old["job_id"] not in self.farm.jobs for old in self.sources))
        self.assertEqual({item.payload["job_id"] for item in result.submitted}, set(self.farm.group.job_ids))
        for item, old in zip(result.submitted, self.sources):
            for field in ("sequence", "render_config", "outputs", "frame_start", "frame_end"):
                self.assertEqual(old[field], item.payload[field])
            self.assertIn("v016", item.payload["graph_variable_overrides"]["MP4FileNameFormat"]["serialized_value"])
        self.assertEqual(2, len(progress))
        self.assertIn("Processed 2/2", progress[-1])

    def test_changed_preview_is_rejected_and_cannot_be_bypassed_by_retry(self):
        plan = self.prepare()
        self.farm.group = replace(self.farm.group, revision=3)
        result = submit_group_next_version_rerender(plan, self.farm)
        self.assertEqual((), result.submitted)
        self.assertEqual(2, len(result.errors))
        self.assertFalse(result.started)
        again = submit_group_next_version_rerender(plan, self.farm, result)
        self.assertEqual(2, len(again.errors))
        self.assertEqual([], self.farm.calls)

    def test_partial_failure_retry_skips_confirmed_replacements(self):
        plan = self.prepare()
        self.farm.fail_before.add("source-b")
        first = submit_group_next_version_rerender(plan, self.farm)
        self.assertEqual(1, len(first.submitted))
        self.assertEqual(["source-b"], [item.source_job_id for item in first.errors])
        self.assertIn("source-b", self.farm.jobs)
        second = submit_group_next_version_rerender(plan, self.farm, first)
        self.assertEqual(2, len(second.submitted))
        self.assertEqual((), second.errors)
        self.assertEqual(1, Counter(value[0] for value in self.farm.calls)["source-a"])
        self.assertEqual(2, Counter(value[0] for value in self.farm.calls)["source-b"])
        self.assertEqual(self.farm.calls[1][1], self.farm.calls[2][1])

    def test_lost_response_replay_recovers_receipt_after_source_was_deleted(self):
        plan = self.prepare()
        self.farm.fail_after.add("source-a")
        first = submit_group_next_version_rerender(plan, self.farm)
        self.assertEqual(1, len(first.submitted))
        self.assertNotIn("source-a", self.farm.jobs)
        committed_ids = set(self.farm.jobs)
        second = submit_group_next_version_rerender(plan, self.farm, first)
        self.assertEqual(2, len(second.submitted))
        self.assertEqual((), second.errors)
        self.assertEqual(committed_ids, set(self.farm.jobs))
        self.assertEqual(2, len(self.farm.receipts))

    def test_unknown_commit_moved_elsewhere_is_accepted_with_warning_not_repeated(self):
        plan = self.prepare()
        self.farm.fail_after.add("source-a")
        first = submit_group_next_version_rerender(plan, self.farm)
        self.farm.moved_receipts.add(plan.plans[0].request_id)
        second = submit_group_next_version_rerender(plan, self.farm, first)
        self.assertEqual(2, len(second.submitted))
        self.assertEqual(1, len(second.warnings))
        self.assertFalse(second.submitted[0].group_member)
        calls = len(self.farm.calls)
        submit_group_next_version_rerender(plan, self.farm, second)
        self.assertEqual(calls, len(self.farm.calls))

    def test_missing_deletion_confirmation_is_not_reported_as_success(self):
        plan = self.prepare()
        self.farm.unconfirmed_once.add("source-a")
        first = submit_group_next_version_rerender(plan, self.farm)
        self.assertEqual(["source-b"], [item.source_job_id for item in first.submitted])
        self.assertEqual(["source-a"], [item.source_job_id for item in first.errors])
        self.assertEqual("invalid_dispatcher_response", first.errors[0].code)
        committed_ids = set(self.farm.jobs)
        recovered = submit_group_next_version_rerender(plan, self.farm, first)
        self.assertEqual(2, len(recovered.submitted))
        self.assertEqual((), recovered.errors)
        self.assertEqual(committed_ids, set(self.farm.jobs))

    def test_dissolved_group_during_partial_retry_preserves_success_receipts(self):
        plan = self.prepare()
        self.farm.fail_before.add("source-b")
        first = submit_group_next_version_rerender(plan, self.farm)
        self.farm.deleted = True
        second = submit_group_next_version_rerender(plan, self.farm, first)
        self.assertEqual(first.submitted, second.submitted)
        self.assertEqual(1, len(second.errors))
        self.assertIn("source-b", self.farm.jobs)

    def test_old_backend_is_blocked_before_preflight_or_submission(self):
        self.farm.enabled = False
        with self.assertRaises(DispatcherError):
            self.prepare()
        self.assertEqual({}, dict(self.farm.reads))
        self.farm.enabled = True
        plan = self.prepare()
        self.farm.enabled = False
        result = submit_group_next_version_rerender(plan, self.farm)
        self.assertEqual(2, len(result.errors))
        self.assertFalse(result.started)
        self.assertEqual([], self.farm.calls)

    def test_status_callback_failure_cannot_lose_receipts(self):
        def broken_status(_):
            raise RuntimeError("Window closed")

        result = submit_group_next_version_rerender(self.prepare(), self.farm, on_progress=broken_status)
        self.assertEqual(2, len(result.submitted))
        self.assertEqual((), result.errors)

    def test_receipts_cannot_be_applied_to_another_plan(self):
        plan = self.prepare()
        with self.assertRaises(ValueError):
            submit_group_next_version_rerender(plan, self.farm, GroupRerenderResult("other-plan"))
        receipt = GroupRerenderSuccess("not-a-member", "wrong", {"job_id": "wrong"})
        with self.assertRaises(ValueError):
            submit_group_next_version_rerender(plan, self.farm,
                                               GroupRerenderResult(plan.batch_id, (receipt,)))
        self.assertEqual([], self.farm.calls)


if __name__ == "__main__":
    unittest.main()
