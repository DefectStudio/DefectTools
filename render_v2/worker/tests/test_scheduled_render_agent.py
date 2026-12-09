import io
import os
from pathlib import Path
from queue import Queue
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.render_farm.scheduled_render_agent import ScheduledRenderAgent
from portable_pipe_tools.render_farm.listener import ContinuousWorkerState
from portable_pipe_tools.apps.render_worker_v2_app import RenderWorkerV2App


class FakeProcess:
    def __init__(self):
        self.stdout, self.stdin = io.StringIO("companion ready\n"), io.StringIO()
        self.exitcode = None
    def poll(self):
        return self.exitcode
    def wait(self, **_):
        self.exitcode = 0
        return 0


class ScheduledRenderAgentTests(unittest.TestCase):
    def test_child_uses_manager_namespace_and_worker_profile_only(self):
        with tempfile.TemporaryDirectory(prefix="schedule-companion-") as temporary:
            base = Path(temporary)
            worker = base / "worker"
            manager = base / "manager"
            worker.mkdir()
            (worker / "worker_company_connection.json").write_text("{}")
            (manager / "src" / "portable_pipe_tools").mkdir(parents=True)
            (manager / "tools").mkdir()
            (manager / "tools" / "scheduled_render_agent.py").touch()
            agent = ScheduledRenderAgent(base / "settings.json", "TEST", worker_root=worker,
                                         progress=Mock())
            with patch.dict(os.environ, {"PYTHONPATH": "worker/source", "DEFECT_MANAGER_TOKEN": "private"}), \
                 patch("portable_pipe_tools.render_farm.scheduled_render_agent.subprocess.Popen", return_value=FakeProcess()) as launch:
                agent.start()
            command = launch.call_args.args[0]
            options = launch.call_args.kwargs
            self.assertEqual(str(manager / "src"), options["env"]["PYTHONPATH"])
            self.assertNotIn("DEFECT_MANAGER_TOKEN", options["env"])
            self.assertNotIn("private", " ".join(command))
            self.assertIn(str(worker / "worker_company_connection.json"), command)
            self.assertIn("--watch-stdin", command)
            self.assertTrue(options["close_fds"])

    def test_missing_sibling_helper_fails_with_actionable_message(self):
        with tempfile.TemporaryDirectory(prefix="missing-companion-") as temporary:
            agent = ScheduledRenderAgent(Path(temporary) / "settings.json", "TEST",
                worker_root=Path(temporary) / "worker", progress=Mock())
            with self.assertRaisesRegex(FileNotFoundError, "complete Defect Tools"):
                agent.start()

    def app(self):
        app = RenderWorkerV2App.__new__(RenderWorkerV2App)
        app._listener_state = ContinuousWorkerState()
        app._listener_configuration = SimpleNamespace(worker_name="TEST")
        app._schedule_agent = None
        app._closing = app._restart_pending = False
        app.settings_path = Path("settings.json")
        app._log_queue = Queue()
        return app

    def test_schedule_companion_does_not_start_before_listener(self):
        app = self.app()
        with patch("portable_pipe_tools.apps.render_worker_v2_app.ScheduledRenderAgent") as factory:
            app._start_schedule_agent()
            # The controller may be constructed, but it cannot start before listening.
            factory.return_value.start.assert_not_called()

    def test_stop_signals_companion_without_waiting_for_gpu_render(self):
        app = self.app()
        app._listener_state.start()
        app._listener_state.begin_job_check()
        agent = Mock()
        app._schedule_agent = agent
        app._worker_heartbeat = Mock()
        app._cancel_listener_countdown = Mock()
        app._refresh_control_states = Mock()
        app.status_var, app._log = Mock(), Mock()
        app._request_worker_stop(remotely=False)
        agent.stop.assert_called_once_with()
        self.assertIsNone(app._schedule_agent)
        self.assertTrue(app._listener_state.stop_requested)


if __name__ == "__main__":
    unittest.main()
