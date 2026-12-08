from __future__ import annotations

from pathlib import Path
from queue import Queue
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.apps.farm_render_manager_app import FarmRenderManagerApp
from portable_pipe_tools.render_farm.manager_settings import save_auto_refresh_enabled


MODULE = "portable_pipe_tools.apps.farm_render_manager_app."


class RerenderAppTests(unittest.TestCase):
    def make_app(self):
        app = FarmRenderManagerApp.__new__(FarmRenderManagerApp)
        app.root = Mock()
        app.status_var = Mock()
        app._closing = False
        app._rerender_busy = False
        app._rerender_after_id = None
        app._rerender_results = Queue()
        app.dispatcher_client = Mock()
        app.repository_path = Path("Dropbox")
        app._selected_jobs = Mock(return_value=[SimpleNamespace(
            control_source="cloud", status="complete", shot_name="EVO_000_0010",
            job_data={"job_type": "unreal_movie_render_graph"},
        )])
        return app

    def plan(self):
        return SimpleNamespace(
            source_data={"shot_name": "EVO_000_0010"},
            next_version=20, source_job_name="EVO_000_0010_v015",
            output_directory=Path("Dropbox/pvplaunch/sequences/EVO/_output"),
        )

    def test_context_action_is_available_only_for_one_completed_cloud_job(self):
        with tempfile.TemporaryDirectory() as temporary, patch(
            MODULE + "load_dispatcher_connection", return_value=None
        ):
            settings = Path(temporary) / "manager.json"
            save_auto_refresh_enabled(False, settings)
            app = FarmRenderManagerApp(settings_path=settings, prompt_on_startup=False)
            app.root.withdraw()
            try:
                self.assertEqual("Render Again as Next Version...",
                    app.job_context_menu.entrycget(app._rerender_job_menu_index, "label"))
                app.dispatcher_client = Mock()
                app.repository_path = Path(temporary)
                job = SimpleNamespace(control_source="cloud", status="complete",
                    job_id="completed-render-job",
                    queue_name="RenderComplete", job_data={"job_type": "unreal_movie_render_graph"})
                # Exercise the actual menu state logic without displaying a popup.
                app.job_tree = Mock()
                app.job_tree.identify_row.return_value = "job"
                app.job_tree.selection.return_value = ("job",)
                app._selected_jobs = Mock(return_value=[job])
                with patch.object(app.job_context_menu, "tk_popup"):
                    event = SimpleNamespace(y=5, x_root=0, y_root=0)
                    app._show_job_context_menu(event)
                    self.assertEqual("normal", app.job_context_menu.entrycget(
                        app._rerender_job_menu_index, "state"))
                    for status in ("queued", "rendering", "failed"):
                        job.status = status
                        app._show_job_context_menu(event)
                        self.assertEqual("disabled", app.job_context_menu.entrycget(
                            app._rerender_job_menu_index, "state"))
                    job.status = "complete"
                    app._selected_jobs.return_value = [job, job]
                    app._show_job_context_menu(event)
                    self.assertEqual("disabled", app.job_context_menu.entrycget(
                        app._rerender_job_menu_index, "state"))
            finally:
                app._on_close()

    def test_cancel_preview_never_submits(self):
        app = self.make_app()
        app._run_rerender_task = Mock()
        with patch(MODULE + "messagebox.askyesno", return_value=False) as prompt:
            app._confirm_rerender_plan(self.plan())
        app._run_rerender_task.assert_not_called()
        self.assertIn("EVO_000_0010_v020", prompt.call_args.args[1])

    def test_confirm_preview_submits_that_prepared_plan(self):
        app = self.make_app()
        app._run_rerender_task = Mock()
        plan = self.plan()
        with patch(MODULE + "messagebox.askyesno", return_value=True), patch(
            MODULE + "submit_next_version_rerender", return_value={"job_id": "new"}
        ) as submit:
            app._confirm_rerender_plan(plan)
            operation, on_success = app._run_rerender_task.call_args.args
            self.assertEqual({"job_id": "new"}, operation())
        submit.assert_called_once_with(plan, app.dispatcher_client)
        self.assertEqual(app._rerender_submitted, on_success)

    def test_preflight_errors_are_reported_without_submission(self):
        app = self.make_app()
        callback = Mock()
        app._rerender_busy = True
        app._rerender_results.put((None, PermissionError("Dropbox unavailable")))
        with patch(MODULE + "messagebox.showerror") as show:
            app._poll_rerender_result(callback)
        callback.assert_not_called()
        self.assertFalse(app._rerender_busy)
        self.assertIn("Dropbox unavailable", show.call_args.args[1])

    def test_busy_action_cannot_start_a_second_submission(self):
        app = self.make_app()
        app._rerender_busy = True
        app._run_rerender_task = Mock()
        app._rerender_selected_job()
        app._run_rerender_task.assert_not_called()

    def test_accepted_version_and_new_job_are_shown_after_a_race(self):
        app = self.make_app()
        app._refresh_jobs = Mock()
        app.job_tree = Mock()
        app._jobs_by_item = {"old": SimpleNamespace(job_id="old-id"),
                             "new": SimpleNamespace(job_id="new-id")}
        app._rerender_submitted({"job_id": "new-id", "shot_name": "EVO_000_0010",
                                "render_version": 21})
        app.job_tree.selection_set.assert_called_once_with("new")
        self.assertIn("EVO_000_0010_v021", app.status_var.set.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
