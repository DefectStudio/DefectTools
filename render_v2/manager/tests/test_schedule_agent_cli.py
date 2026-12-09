import importlib.util
import json
from pathlib import Path
from threading import Event
import tempfile
import unittest
from unittest.mock import Mock, patch


SPEC = importlib.util.spec_from_file_location(
    "schedule_agent_cli", Path(__file__).resolve().parents[1] / "tools" / "scheduled_render_agent.py")
agent = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agent)


class ScheduleAgentCliTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="schedule-cli-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "Dropbox"
        self.farm = self.root / "show" / "RenderFarm"
        self.farm.mkdir(parents=True)
        self.project = self.base / "Show.uproject"
        self.project.write_text("{}", encoding="utf-8")
        self.settings = self.base / "worker.json"
        self.data = {"dropbox_root": str(self.root), "registered_projects": [
            dict(project_id="show", local_uproject=str(self.project), render_farm_root=str(self.farm)),
            dict(project_id="missing", local_uproject=str(self.project), render_farm_root=str(self.farm)),
            dict(project_id="../outside", local_uproject=str(self.project), render_farm_root=str(self.farm))]}
        self.settings.write_text(json.dumps(self.data), encoding="utf-8")

    def test_only_matching_registered_local_paths_are_eligible(self):
        root, projects = agent.registered_projects(self.settings)
        self.assertEqual(self.root, root)
        self.assertEqual(["show"], projects)

    def test_stopped_parent_does_not_claim(self):
        stop, dispatcher = Event(), Mock()
        stop.set()
        agent.run_agent(dispatcher, settings_path=self.settings, worker_id="worker", stop=stop, progress=Mock())
        dispatcher.claim_schedule_run.assert_not_called()

    def test_agent_claims_only_available_registrations(self):
        stop, dispatcher = Event(), Mock()
        def claim(worker_id, projects):
            stop.set()
            return {"run_available": False, "run": None}
        dispatcher.claim_schedule_run.side_effect = claim
        agent.run_agent(dispatcher, settings_path=self.settings, worker_id="worker", stop=stop, progress=Mock())
        dispatcher.claim_schedule_run.assert_called_once_with("worker", ["show"])

    def test_cli_explicitly_loads_worker_key_without_manager_environment(self):
        connection = self.base / "worker_company_connection.json"
        connection.write_text(json.dumps({"api_url": "http://127.0.0.1:9999", "worker_token": "worker-key",
                                           "manager_token": "must-never-be-used"}), encoding="utf-8")
        with patch.object(agent, "DispatcherClient") as client, patch.object(agent, "run_agent"), \
             patch.object(agent.signal, "signal"):
            self.assertEqual(0, agent.main(["--settings", str(self.settings), "--worker-id", "worker",
                                           "--worker-connection", str(connection)]))
        profile = client.call_args.args[0]
        self.assertEqual("worker", profile.role)
        self.assertEqual("worker-key", profile.token)


if __name__ == "__main__":
    unittest.main()
