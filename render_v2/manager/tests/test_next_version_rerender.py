from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherError
from portable_pipe_tools.render_farm.cloud_manager import _render_job_from_cloud_payload
from portable_pipe_tools.render_farm.rerender import (
    prepare_next_version_rerender,
    submit_next_version_rerender,
)


def source_payload() -> dict:
    exr = "EVO_000_0010_beauty_v015/EVO_000_0010_beauty_v015.{frame_number}"
    mp4 = "EVO_000_0010_beauty_v015"
    return {
        "schema_version": 1, "publisher_schema_version": 4,
        "job_id": "EVO_000_0010_v015_original", "project": "show",
        "job_type": "unreal_movie_render_graph", "shot_name": "EVO_000_0010",
        "render_version": 15, "revision": 8, "status": "complete", "priority": 50,
        "submitted_utc": "2026-12-07T00:00:00Z", "submitted_user": "original",
        "uproject": "D:/show/show.uproject", "sync_policy": "latest",
        "level": "/Game/Maps/Map_v015.Map_v015", "sequence": "/Game/EVO_000_0010.EVO_000_0010",
        "render_config": "/Game/Render/beauty_HDsRGB_TSR.beauty_HDsRGB_TSR",
        "frame_start": 1001, "frame_end": 1201, "frame_count": 200,
        "frame_end_semantics": "exclusive", "engine_version": "5.8",
        "output_directory": "K:/show/sequences/EVO/EVO_000_0010/lite/unreal/_output",
        "submitted_output_directory": "K:/show/sequences/EVO/EVO_000_0010/lite/unreal/_output",
        "output_relative_directory": "sequences/EVO/EVO_000_0010/lite/unreal/_output",
        "output_file_name_format": exr, "mp4_file_name_format": mp4,
        "outputs": {"exr": False, "mp4": True, "hero": True},
        "overwrite_existing_mp4": True, "overwrite_existing_exr": False,
        "requires_vram_plus": True,
        "graph_variable_overrides": {
            "FileNameFormat": {"name": "FileNameFormat", "enabled": True,
                               "value": exr, "serialized_value": exr},
            "MP4FileNameFormat": {"name": "MP4FileNameFormat", "enabled": True,
                                  "value": mp4, "serialized_value": mp4},
            "OutputDirectory": {"enabled": True, "value": "K:/show/renders",
                                "serialized_value": '(Path="K:/show/renders")'},
            "Resolution": {"enabled": True, "value": "1920,1080", "serialized_value": "1920,1080"},
            "VRAMPlus": {"enabled": True, "value": True, "serialized_value": "True"},
        },
        "mrq_snapshot": {"graph_variable_assignments": [{"variables": [
            {"name": "FileNameFormat", "serialized_value": exr},
            {"name": "MP4FileNameFormat", "serialized_value": mp4},
        ]}]},
        "result": {"job_snapshot": {"uproject": "Z:/wrong/wrong.uproject"}},
        "worker": "OLD-WORKER", "worker_output_directory": "Z:/old",
        "worker_uproject": "Z:/wrong/wrong.uproject", "attempt": 3,
        "progress": 100, "progress_details": {"current_frame": 200},
        "blacklisted_workers": ["BAD-WORKER"], "last_failure": {"reason": "old"},
        "rendered_git_commit": "oldcommit", "submitted_git_commit": "oldcommit",
        "submission_fingerprint": "oldfingerprint", "lease_token": "oldtoken",
    }


class MemoryDispatcher:
    def __init__(self, source: dict) -> None:
        self.payloads = {source["job_id"]: deepcopy(source)}
        self.calls: list[tuple] = []
        self.conflicts: list[int] = []
        self.receipts: dict[str, dict] = {}

    def get_job(self, job_id: str) -> dict:
        return {"job": deepcopy(self.payloads[job_id])}

    def list_jobs(self, *, project: str, limit: int, offset: int) -> list[dict]:
        return [deepcopy(item) for item in self.payloads.values()][offset:offset + limit]

    def rerender_job(self, source_id: str, payload: dict, *, expected_revision: int, request_id: str) -> dict:
        self.calls.append((source_id, deepcopy(payload), expected_revision, request_id))
        if request_id in self.receipts:
            return {"job": deepcopy(self.receipts[request_id]), "created": False, "idempotent_replay": True}
        if self.conflicts:
            raise DispatcherError("Version already claimed", status=409, code="render_version_conflict",
                                  response={"error": {"details": {"next_render_version": self.conflicts.pop(0)}}})
        self.receipts[request_id] = deepcopy(payload)
        return {"job": deepcopy(payload), "created": True}


class NextVersionRerenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="next-version-rerender-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = source_payload()
        self.output = self.root / "show" / self.source["output_relative_directory"]
        self.output.mkdir(parents=True)
        self.dispatcher = MemoryDispatcher(self.source)
        self.job = _render_job_from_cloud_payload(self.source, self.root)

    def prepare(self):
        return prepare_next_version_rerender(self.job, self.dispatcher, self.root)

    def test_mp4_only_outputs_count_numerically_and_ignore_other_stems(self) -> None:
        for name in ("EVO_000_0010_beauty_v009.mp4", "EVO_000_0010_beauty_v015.mp4",
                     "EVO_000_0010_beauty_v1000.mp4", "EVO_000_0010_depth_v2000.mp4",
                     "EVO_000_0010_beauty_v5000.mp4.partial"):
            (self.output / name).touch()
        before = sorted(self.output.iterdir())
        original = deepcopy(self.dispatcher.payloads)
        plan = self.prepare()
        self.assertEqual(1001, plan.next_version)
        self.assertEqual(self.output, plan.output_directory)
        self.assertEqual(before, sorted(self.output.iterdir()))
        self.assertEqual(original, self.dispatcher.payloads)
        self.assertEqual([], self.dispatcher.calls)

    def test_exr_folders_and_d1_jobs_both_reserve_versions(self) -> None:
        (self.output / "EVO_000_0010_beauty_v018").mkdir()
        other = deepcopy(self.source)
        other.update(job_id="queued-v020", status="queued", render_version=20)
        for key in ("output_file_name_format", "mp4_file_name_format"):
            other[key] = other[key].replace("v015", "v020")
        self.dispatcher.payloads[other["job_id"]] = other
        different = deepcopy(other)
        different.update(job_id="other-preset-v999", render_version=999)
        for key in ("output_file_name_format", "mp4_file_name_format"):
            different[key] = different[key].replace("beauty_v020", "depth_v999")
        self.dispatcher.payloads[different["job_id"]] = different
        self.assertEqual(21, self.prepare().next_version)

    def test_fresh_job_updates_serialized_names_and_preserves_render_settings(self) -> None:
        plan = self.prepare()
        result = submit_next_version_rerender(plan, self.dispatcher)
        self.assertEqual(16, result["render_version"])
        self.assertTrue(result["job_id"].startswith("EVO_000_0010_v016_"))
        for key in ("level", "sequence", "render_config", "frame_start", "frame_end", "frame_count",
                    "outputs", "priority", "requires_vram_plus", "engine_version", "uproject",
                    "output_relative_directory", "overwrite_existing_exr", "overwrite_existing_mp4"):
            self.assertEqual(self.source[key], result[key], key)
        self.assertEqual(self.source["graph_variable_overrides"]["Resolution"],
                         result["graph_variable_overrides"]["Resolution"])
        for name, key in (("FileNameFormat", "output_file_name_format"), ("MP4FileNameFormat", "mp4_file_name_format")):
            expected = self.source[key].replace("v015", "v016")
            self.assertEqual(expected, result[key])
            self.assertEqual(expected, result["graph_variable_overrides"][name]["value"])
            self.assertEqual(expected, result["graph_variable_overrides"][name]["serialized_value"])
        variables = result["mrq_snapshot"]["graph_variable_assignments"][0]["variables"]
        self.assertIn("v016", variables[0]["serialized_value"])
        self.assertEqual("/Game/Maps/Map_v015.Map_v015", result["level"])
        self.assertEqual("latest", result["sync_policy"])
        self.assertEqual("queued", result["status"])
        self.assertEqual(0, result["progress"])
        self.assertEqual(0, result["attempt"])
        self.assertIsNone(result["worker"])
        self.assertIsNone(result["result"])
        self.assertEqual([], result["blacklisted_workers"])
        for key in ("revision", "lease_token", "worker_output_directory", "worker_uproject",
                    "rendered_git_commit", "submitted_git_commit"):
            self.assertNotIn(key, result)
        self.assertNotEqual(self.source["submission_fingerprint"], result["submission_fingerprint"])
        self.assertEqual(self.source, self.dispatcher.payloads[self.source["job_id"]])

    def test_submit_rechecks_dropbox_after_preview(self) -> None:
        plan = self.prepare()
        (self.output / "EVO_000_0010_beauty_v021.mp4").touch()
        result = submit_next_version_rerender(plan, self.dispatcher)
        self.assertEqual(22, result["render_version"])

    def test_conflict_rebuilds_all_names_with_same_request_identity(self) -> None:
        self.dispatcher.conflicts = [19]
        plan = self.prepare()
        result = submit_next_version_rerender(plan, self.dispatcher)
        self.assertEqual(19, result["render_version"])
        self.assertEqual(2, len(self.dispatcher.calls))
        self.assertEqual(plan.request_id, self.dispatcher.calls[0][3])
        self.assertEqual(plan.request_id, self.dispatcher.calls[1][3])
        self.assertIn("v019", result["graph_variable_overrides"]["MP4FileNameFormat"]["serialized_value"])
        again = submit_next_version_rerender(plan, self.dispatcher)
        self.assertEqual(result["job_id"], again["job_id"])
        self.assertEqual(1, len(self.dispatcher.receipts))

    def test_inaccessible_dropbox_is_an_error_not_a_version_one_fallback(self) -> None:
        with patch("portable_pipe_tools.render_farm.rerender.os.scandir", side_effect=PermissionError("offline")):
            with self.assertRaises(PermissionError):
                self.prepare()
        self.assertEqual([], self.dispatcher.calls)

    def test_missing_output_parent_is_an_error(self) -> None:
        self.output.rmdir()
        with self.assertRaises(FileNotFoundError):
            self.prepare()

    def test_output_traversal_and_drive_relative_paths_are_rejected(self) -> None:
        for relative in ("../elsewhere", "C:renders", "/renders", "a/../../b"):
            with self.subTest(relative=relative):
                self.dispatcher.payloads[self.job.job_id]["output_relative_directory"] = relative
                with self.assertRaises(ValueError):
                    self.prepare()

    def test_live_status_and_enabled_override_mismatch_are_rejected(self) -> None:
        source = self.dispatcher.payloads[self.job.job_id]
        source["status"] = "queued"
        with self.assertRaises(ValueError):
            self.prepare()
        source["status"] = "complete"
        source["graph_variable_overrides"]["MP4FileNameFormat"]["serialized_value"] = "old_wrong_name"
        with self.assertRaises(ValueError):
            self.prepare()

    def test_summary_only_listing_loads_matching_job_configuration(self) -> None:
        other = deepcopy(self.source)
        other.update(job_id="queued-v023", status="queued", render_version=23)
        for key in ("output_file_name_format", "mp4_file_name_format"):
            other[key] = other[key].replace("v015", "v023")
        self.dispatcher.payloads[other["job_id"]] = other
        summaries = [{key: value for key, value in payload.items()
                      if key in {"job_id", "project", "shot_name", "render_version"}}
                     for payload in self.dispatcher.payloads.values()]
        with patch.object(self.dispatcher, "list_jobs", return_value=summaries):
            self.assertEqual(24, self.prepare().next_version)


if __name__ == "__main__":
    unittest.main()
