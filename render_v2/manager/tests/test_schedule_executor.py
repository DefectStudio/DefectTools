from copy import deepcopy
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherError
from portable_pipe_tools.render_farm.schedule_executor import (
    ScheduleInterrupted, deserialize_plan, execute_schedule_run,
)
from test_group_rerender import AtomicMemoryFarm, source


class ScheduledMemoryFarm(AtomicMemoryFarm):
    def __init__(self, jobs):
        super().__init__(jobs)
        self.run = dict(run_id="run-one", group_id=self.group.group_id, group_name="Nightly",
                        lease_token="scoped-lease", lease_expires_at=time.time() + 300,
                        source_jobs=[dict(source_job_id=j["job_id"], source_revision=j["revision"],
                                          project=j["project"], request_id="stable-" + j["job_id"],
                                          plan=None, receipt=None) for j in jobs])
        self.events = []
        self.heartbeats = 0
        self.lost = False

    def heartbeat_schedule_run(self, *_):
        self.heartbeats += 1
        if self.lost:
            raise DispatcherError("Lost", status=409, code="schedule_lease_lost")
        return {"lease_expires_at": time.time() + 300}

    def save_schedule_run_plan(self, run_id, **fields):
        assert fields["lease_token"] == "scoped-lease"
        self.events.append(("plan", fields["source_job_id"]))
        for item in self.run["source_jobs"]:
            if item["source_job_id"] == fields["source_job_id"]:
                item["plan"] = deepcopy(fields["plan"])
        return {"plan": fields["plan"]}

    def rerender_schedule_run_job(self, run_id, source_job_id, **fields):
        assert all(s["plan"] for s in self.run["source_jobs"]), "write occurred before all durable plans"
        assert fields.pop("worker_id") == "worker"
        assert fields.pop("lease_token") == "scoped-lease"
        self.events.append(("replace", source_job_id))
        try:
            return self.rerender_job(source_job_id, fields.pop("job"), **fields)
        finally:
            for item in self.run["source_jobs"]:
                if item["request_id"] in self.receipts:
                    item["receipt"] = deepcopy(self.receipts[item["request_id"]])

    def finish_schedule_run(self, run_id, **fields):
        self.events.append(("finish", fields["outcome"]))
        return {"run": deepcopy(self.run)}


class ScheduleExecutorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="scheduled-executor-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.jobs = [source("a", "SHOT_A"), source("b", "SHOT_B")]
        for job in self.jobs:
            (self.root / job["project"] / job["output_relative_directory"]).mkdir(parents=True)
        self.farm = ScheduledMemoryFarm(self.jobs)

    def execute(self, run=None, **kwargs):
        return execute_schedule_run(self.farm, deepcopy(run or self.farm.run), worker_id="worker",
                                    repository_root=self.root, projects=["show"], progress=lambda _: None,
                                    **kwargs)

    def test_all_plans_saved_before_replacements_and_worker_key_scoped(self):
        self.assertTrue(self.execute())
        self.assertEqual(["plan", "plan", "replace", "replace", "finish"],
                         [event[0] for event in self.farm.events])
        self.assertEqual("submitted", self.farm.events[-1][1])
        self.assertNotIn("a", self.farm.jobs)
        self.assertTrue(all(job["sync_policy"] == "latest" for job in self.farm.jobs.values()))

    def test_bad_member_prevents_every_replacement(self):
        self.farm.jobs["b"]["status"] = "rendering"
        self.assertFalse(self.execute())
        self.assertEqual([("finish", "failed")], self.farm.events)
        self.assertIn("a", self.farm.jobs)

    def test_lost_response_after_source_deleted_resumes_on_another_mapping(self):
        self.farm.fail_after.add("a")
        with self.assertRaises(ScheduleInterrupted):
            self.execute(attempts=1)
        self.assertNotIn("a", self.farm.jobs)
        self.assertIn("b", self.farm.jobs)
        # Simulate a different Worker's Dropbox root and an unknown receipt.
        other = self.root / "other-worker"
        for job in self.jobs:
            (other / job["project"] / job["output_relative_directory"]).mkdir(parents=True)
        self.root = other
        resumed = deepcopy(self.farm.run)
        resumed["source_jobs"][0]["receipt"] = None
        self.assertTrue(self.execute(resumed))
        self.assertEqual(2, len(self.farm.jobs))
        self.assertEqual(2, sum(s[0] == "a" for s in self.farm.calls))

    def test_stop_after_first_accept_leaves_second_source_and_durable_plan(self):
        with self.assertRaises(ScheduleInterrupted):
            self.execute(stopped=lambda: "a" not in self.farm.jobs)
        self.assertIn("b", self.farm.jobs)
        self.assertTrue(all(s["plan"] for s in self.farm.run["source_jobs"]))
        self.assertFalse(any(e[0] == "finish" for e in self.farm.events))

    def test_heartbeat_runs_during_slow_preflight_and_lease_loss_stops_writes(self):
        from portable_pipe_tools.render_farm import schedule_executor as module
        original = module.prepare_group_next_version_rerender
        def slow(*args):
            self.farm.lost = True
            time.sleep(.05)
            return original(*args)
        with patch.object(module, "prepare_group_next_version_rerender", slow):
            with self.assertRaises(ScheduleInterrupted):
                self.execute(heartbeat_interval=.005)
        self.assertGreater(self.farm.heartbeats, 0)
        self.assertEqual([], self.farm.events)

    def test_unregistered_project_never_preflights_or_writes(self):
        self.farm.run["source_jobs"][0]["project"] = "other-show"
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.execute()
        self.assertEqual([], self.farm.events)

    def test_saved_plan_cannot_redirect_output_outside_its_source(self):
        self.execute()
        item = deepcopy(self.farm.run["source_jobs"][0])
        item["plan"]["output_relative_directory"] = "../escape"
        with self.assertRaisesRegex(ValueError, "disagrees"):
            deserialize_plan(item["plan"], item, self.root)


if __name__ == "__main__":
    unittest.main()
