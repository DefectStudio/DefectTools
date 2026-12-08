"""Keep rerender EXR validation aligned with the latest saved sequence."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


RUNTIME_SOURCE = (
    Path(__file__).resolve().parents[1]
    / "unreal/RenderWorkerRuntime/Content/Python/render_worker_runtime_executor.py"
)


class RuntimeRerenderFrameTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        unreal = types.ModuleType("unreal")
        for name in ("log", "log_warning", "log_error"):
            setattr(unreal, name, Mock())
        unreal.uclass = lambda **kwargs: lambda cls: cls
        unreal.ufunction = lambda **kwargs: lambda function: function
        unreal.uproperty = lambda value: None
        unreal.MoviePipelinePythonHostExecutor = type("HostExecutor", (), {
            "on_executor_finished_impl": lambda self: None,
        })
        unreal.MoviePipelineBase = object
        unreal.MoviePipelineQueue = object
        unreal.MoviePipelineOutputData = object
        self.sequence = types.SimpleNamespace(
            get_playback_start=Mock(return_value=1001),
            get_playback_end=Mock(return_value=1004),
        )
        unreal.load_object = Mock(return_value=self.sequence)
        self.unreal = unreal
        self.enterContext(patch.dict(sys.modules, {"unreal": unreal}))
        self.runtime = {"__file__": str(RUNTIME_SOURCE)}
        exec(compile(RUNTIME_SOURCE.read_text(encoding="utf-8"), str(RUNTIME_SOURCE), "exec"), self.runtime)

    def job(self):
        return {
            "schema_version": 1, "job_type": "unreal_movie_render_graph",
            "job_id": "EVO_000_0010_v016", "status": "rendering", "attempt": 1,
            "level": "/Game/Map.Map", "sequence": "/Game/EVO.EVO",
            "render_config": "/Game/beauty.beauty", "graph_variable_overrides": {},
            "frame_start": 1001, "frame_end": 1006, "frame_count": 5,
            "frame_end_semantics": "exclusive", "frame_range_source": "level_sequence_playback_range",
            "refresh_sequence_playback_range": True,
            "output_directory": str(self.root / "output"),
            "output_file_name_format": "EVO_beauty_v016/EVO_beauty_v016.{frame_number}",
            "mp4_file_name_format": "EVO_beauty_v016", "outputs": {"exr": True, "mp4": False},
        }

    def exr_files(self, count=3):
        folder = self.root / "output/EVO_beauty_v016"
        folder.mkdir(parents=True)
        for frame in range(1001, 1001 + count):
            (folder / f"EVO_beauty_v016.{frame}.exr").write_bytes(b"test")

    def executor(self, job):
        path = self.root / "job.json"
        path.write_text(json.dumps(job), encoding="utf-8")
        executor = self.runtime["RenderWorkerV2Executor"]()
        executor._post_init()
        executor.job_json_path = str(path)
        executor.job_identifier = job["job_id"]
        return executor

    def test_regular_jobs_do_not_load_sequence_or_change_metadata(self):
        for flag in (None, False, "true", 1):
            job = self.job()
            job["refresh_sequence_playback_range"] = flag
            original = deepcopy(job)
            self.assertIsNone(self.runtime["_refresh_rerender_frame_metadata"](job))
            self.assertEqual(original, job)
        self.unreal.load_object.assert_not_called()

    def test_shorter_latest_sequence_uses_new_count_for_exr_validation(self):
        job = self.job()
        self.exr_files()
        validate = self.runtime["_validate_render_outputs"]
        self.assertFalse(validate(job, [])[1]["success"])
        metadata = self.runtime["_refresh_rerender_frame_metadata"](job)
        self.assertEqual(5, metadata["submitted"]["frame_count"])
        self.assertEqual((1001, 1004, 3), (job["frame_start"], job["frame_end"], job["frame_count"]))
        self.assertTrue(validate(job, [])[1]["success"])
        self.sequence.get_playback_start.assert_called_once_with()
        self.sequence.get_playback_end.assert_called_once_with()

    def test_frame_number_values_and_longer_sequence_are_supported(self):
        self.sequence.get_playback_start.return_value = types.SimpleNamespace(value=998)
        self.sequence.get_playback_end.return_value = types.SimpleNamespace(value=1008)
        job = self.job()
        self.runtime["_refresh_rerender_frame_metadata"](job)
        self.assertEqual((998, 1008, 10), (job["frame_start"], job["frame_end"], job["frame_count"]))
        self.assertEqual("exclusive", job["frame_end_semantics"])

    def test_invalid_latest_bounds_fail_without_changing_source_metadata(self):
        for start, end in ((5, 5), (6, 5), (True, 5), (1.2, 5)):
            job = self.job()
            original = deepcopy(job)
            self.sequence.get_playback_start.return_value = start
            self.sequence.get_playback_end.return_value = end
            with self.assertRaisesRegex(ValueError, "nonempty integer playback"):
                self.runtime["_refresh_rerender_frame_metadata"](job)
            self.assertEqual(original, job)

    def test_missing_latest_sequence_fails_clearly(self):
        self.unreal.load_object.return_value = None
        with self.assertRaisesRegex(FileNotFoundError, "Level Sequence"):
            self.runtime["_refresh_rerender_frame_metadata"](self.job())

    def test_mp4_validation_does_not_require_original_frame_count(self):
        job = self.job()
        job["outputs"] = {"mp4": True, "exr": False}
        output = Path(job["output_directory"])
        output.mkdir()
        (output / "EVO_beauty_v016.mp4").write_bytes(b"test")
        self.assertTrue(self.runtime["_validate_render_outputs"](job, [])[1]["success"])

    def test_setup_refreshes_progress_and_records_ranges_without_rewriting_job(self):
        job = self.job()
        executor = self.executor(job)
        build = Mock(return_value=object())
        self.runtime["_command_line_parameters"] = lambda: {
            "renderfarmjob": executor.job_json_path, "renderfarmvalidateonly": "true",
        }
        self.runtime["_build_pipeline_job"] = build
        executor.execute_delayed(None)
        self.assertEqual(3, executor.progress_expected_frames)
        self.assertEqual(3, build.call_args.args[1]["frame_count"])
        self.assertEqual(job, json.loads(Path(executor.job_json_path).read_text()))
        result = json.loads((self.root / "unreal_result.json").read_text())
        self.assertTrue(result["success"])
        self.assertEqual(5, result["rerender_frame_range"]["submitted"]["frame_count"])
        self.assertEqual(3, result["rerender_frame_range"]["effective"]["frame_count"])

    def test_completion_uses_effective_range_after_rereading_original_job(self):
        job = self.job()
        self.exr_files()
        executor = self.executor(job)
        effective_job = deepcopy(job)
        metadata = self.runtime["_refresh_rerender_frame_metadata"](effective_job)
        executor.rerender_frame_range_json = json.dumps(metadata)
        executor._publish_progress = Mock()
        self.runtime["_collect_output_files"] = lambda results: []
        executor.on_movie_pipeline_finished(types.SimpleNamespace(success=True))
        result = json.loads((self.root / "unreal_result.json").read_text())
        self.assertTrue(result["success"])
        self.assertEqual(3, result["output_validation"]["expected_exr_file_count"])
        self.assertEqual(job, json.loads(Path(executor.job_json_path).read_text()))


if __name__ == "__main__":
    unittest.main()
