from __future__ import annotations

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.apps.farm_render_manager_app import FarmRenderManagerApp
from portable_pipe_tools.render_farm.cloud_manager import _render_job_from_cloud_payload
from portable_pipe_tools.render_farm.job_groups import JobGroup
from portable_pipe_tools.render_farm.manager_settings import save_auto_refresh_enabled
from portable_pipe_tools.render_farm.group_rerender import (
    GroupRerenderFailure, GroupRerenderPlan, GroupRerenderResult, GroupRerenderSuccess,
)
from portable_pipe_tools.render_farm.rerender import RerenderPlan


MODULE = "portable_pipe_tools.apps.farm_render_manager_app."
ACTION = "Render Group Again as Next Version"


class GroupRerenderAppTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="group-rerender-ui-")
        self.addCleanup(self.temporary.cleanup)
        self.repository = Path(self.temporary.name)
        settings = self.repository / "manager.json"
        save_auto_refresh_enabled(False, settings)
        connection = patch(MODULE + "load_dispatcher_connection", return_value=None)
        connection.start()
        self.addCleanup(connection.stop)
        for name in ("showinfo", "showwarning", "showerror", "askyesno", "askretrycancel"):
            dialog = patch(MODULE + "messagebox." + name, return_value=False)
            dialog.start()
            self.addCleanup(dialog.stop)
        self.app = FarmRenderManagerApp(settings_path=settings, prompt_on_startup=False)
        self.app.root.withdraw()
        self.addCleanup(self.app._on_close)
        self.app.repository_path = self.repository
        self.app.dispatcher_client = Mock()
        self.group = JobGroup("source-group", "Nightly", ("shot-a", "shot-b"), 4)
        self.jobs = [self.make_job("shot-a", "show"), self.make_job("shot-b", "other")]
        self.app.all_jobs = self.jobs
        self.app.all_job_groups = [self.group]
        self.app.set_jobs(self.jobs)
        self.folder = "group:" + self.group.group_id
        self.app.job_tree.selection_set(self.folder)

    def make_job(self, job_id, project):
        return _render_job_from_cloud_payload({
            "job_id": job_id, "project": project, "shot_name": job_id,
            "render_version": 2, "status": "complete", "job_type": "unreal_movie_render_graph",
            "submitted_utc": "2026-12-08T12:00:00Z",
        }, self.repository)

    def action_index(self):
        menu = self.app.group_context_menu
        labels = [(index, menu.entrycget(index, "label"))
                  for index in range(int(menu.index("end")) + 1)
                  if menu.type(index) == "command"]
        matches = [index for index, label in labels if label == ACTION]
        self.assertEqual(1, len(matches), labels)
        return matches[0]

    def update_context(self):
        with patch.object(self.app.job_tree, "identify_row", return_value=self.folder), patch.object(
            self.app.group_context_menu, "tk_popup"
        ):
            self.app._show_job_context_menu(SimpleNamespace(y=5, x_root=0, y_root=0))

    def batch_plan(self):
        plans = tuple(RerenderPlan(
            job.job_id, 3, job.job_name, 3, self.repository / job.project / "_output",
            {"shot_name": job.shot_name}, f"{job.shot_name}_beauty", f"request-{job.job_id}",
        ) for job in self.jobs)
        return GroupRerenderPlan(self.group, plans, "stable-batch-id")

    def test_collapsed_group_exposes_the_requested_menu_action(self):
        self.assertFalse(self.app.job_tree.item(self.folder, "open"))
        self.update_context()
        self.assertEqual("normal", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_readonly_manager_cannot_rerender_a_group(self):
        self.app.dispatcher_client = None
        self.update_context()
        self.assertEqual("disabled", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_group_render_is_disabled_during_another_rerender(self):
        self.app._rerender_busy = True
        self.update_context()
        self.assertEqual("disabled", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_group_render_is_disabled_during_a_folder_mutation(self):
        self.app._group_busy = True
        self.update_context()
        self.assertEqual("disabled", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_group_render_requires_the_dropbox_repository(self):
        self.app.repository_path = None
        self.update_context()
        self.assertEqual("disabled", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_project_filter_does_not_disable_a_group_with_hidden_members(self):
        self.app.project_var.set("show")
        self.app._apply_project_filter()
        self.app.job_tree.selection_set(self.folder)
        self.assertEqual({"shot-a"}, {job.job_id for job in self.app._jobs_by_item.values()})
        self.update_context()
        self.assertEqual("normal", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_empty_group_cannot_start_a_batch(self):
        self.app.all_job_groups = [JobGroup(self.group.group_id, self.group.name, (), 5)]
        self.app.set_jobs(self.jobs)
        self.app.job_tree.selection_set(self.folder)
        self.update_context()
        self.assertEqual("disabled", self.app.group_context_menu.entrycget(self.action_index(), "state"))

    def test_group_preflight_uses_full_membership_when_project_filter_hides_a_member(self):
        self.app.project_var.set("show")
        self.app._apply_project_filter()
        self.app.job_tree.selection_set(self.folder)
        plan = self.batch_plan()
        with patch.object(self.app, "_run_rerender_task") as run, patch(
            MODULE + "prepare_group_next_version_rerender", return_value=plan
        ) as prepare:
            self.app._rerender_selected_group()
            self.assertIs(plan, run.call_args.args[0]())
        self.assertEqual(self.group, prepare.call_args.args[0])
        self.assertEqual(("shot-a", "shot-b"), prepare.call_args.args[0].job_ids)

    def test_cancel_batch_preview_does_not_submit_or_delete_any_jobs(self):
        with patch(MODULE + "messagebox.askyesno", return_value=False), patch.object(
            self.app, "_run_rerender_task"
        ) as run, patch(MODULE + "delete_render_jobs_with_dispatcher") as delete:
            self.app._confirm_group_rerender_plan(self.batch_plan())
        run.assert_not_called()
        delete.assert_not_called()

    def test_batch_preview_discloses_mapping_and_original_job_deletion(self):
        with patch(MODULE + "messagebox.askyesno", return_value=False) as prompt:
            self.app._confirm_group_rerender_plan(self.batch_plan())
        text = prompt.call_args.args[1]
        for job in self.jobs:
            self.assertIn(job.job_name, text)
            self.assertIn(f"{job.shot_name}_v003", text)
        self.assertIn("2", text)
        self.assertIn("delet", text.lower())
        self.assertIn("dropbox", text.lower())

    def test_confirmed_preview_submits_the_prepared_full_group(self):
        plan = self.batch_plan()
        with patch(MODULE + "messagebox.askyesno", return_value=True), patch.object(
            self.app, "_run_rerender_task"
        ) as run, patch(MODULE + "submit_group_next_version_rerender", return_value=Mock()) as submit:
            self.app._confirm_group_rerender_plan(plan)
            operation = run.call_args.args[0]
            operation()
        self.assertEqual(plan, submit.call_args.args[0])
        self.assertEqual(self.app.dispatcher_client, submit.call_args.args[1])

    def test_partial_submission_retains_receipts_for_safe_retry(self):
        plan = self.batch_plan()
        accepted = GroupRerenderSuccess("shot-a", self.jobs[0].job_name,
            {"job_id": "new-shot-a", "shot_name": "shot-a", "render_version": 3})
        failed = GroupRerenderFailure("shot-b", self.jobs[1].job_name, "Connection timed out")
        result = GroupRerenderResult(plan.batch_id, (accepted,), (failed,))
        with patch.object(self.app, "_refresh_jobs", return_value=True):
            self.app._group_rerender_submitted(plan, result)
        retained_plan, retained_result = self.app._pending_group_rerenders[self.group.group_id]
        self.assertIs(plan, retained_plan)
        self.assertIs(result, retained_result)

    def test_retry_confirmation_reuses_the_original_batch_and_receipts(self):
        plan = self.batch_plan()
        previous = GroupRerenderResult(plan.batch_id, (), (
            GroupRerenderFailure("shot-a", self.jobs[0].job_name, "Connection timed out"),
            GroupRerenderFailure("shot-b", self.jobs[1].job_name, "Connection timed out"),
        ))
        with patch(MODULE + "messagebox.askyesno", return_value=True), patch.object(
            self.app, "_run_rerender_task"
        ) as run, patch(MODULE + "submit_group_next_version_rerender", return_value=Mock()) as submit:
            self.app._confirm_group_rerender_plan(plan, previous)
            run.call_args.args[0]()
        self.assertIs(plan, submit.call_args.args[0])
        args, kwargs = submit.call_args
        receipt = args[2] if len(args) > 2 else kwargs.get("previous_result")
        self.assertIs(previous, receipt)

    def test_successful_submission_clears_the_pending_batch(self):
        plan = self.batch_plan()
        result = GroupRerenderResult(plan.batch_id, tuple(
            GroupRerenderSuccess(job.job_id, job.job_name,
                {"job_id": "new-" + job.job_id, "shot_name": job.shot_name, "render_version": 3})
            for job in self.jobs
        ))
        self.app._pending_group_rerenders[self.group.group_id] = (plan, result)
        with patch.object(self.app, "_refresh_jobs", return_value=True):
            self.app._group_rerender_submitted(plan, result)
        self.assertNotIn(self.group.group_id, self.app._pending_group_rerenders)

    def test_pending_group_action_resumes_its_original_plan(self):
        plan = self.batch_plan()
        previous = GroupRerenderResult(plan.batch_id, (), (
            GroupRerenderFailure("shot-a", self.jobs[0].job_name, "offline"),
        ))
        self.app._pending_group_rerenders[self.group.group_id] = (plan, previous)
        with patch.object(self.app, "_confirm_group_rerender_plan") as confirm, patch.object(
            self.app, "_run_rerender_task"
        ) as run:
            self.app._rerender_selected_group()
        confirm.assert_called_once_with(plan, previous)
        run.assert_not_called()

    def test_single_job_rerender_cannot_start_while_group_mutation_is_active(self):
        self.app._group_busy = True
        self.app.job_tree.item(self.folder, open=True)
        self.app.job_tree.selection_set(self.app.job_tree.get_children(self.folder)[0])
        with patch.object(self.app, "_run_rerender_task") as run:
            self.app._rerender_selected_job()
        run.assert_not_called()

    def test_folder_edit_cannot_start_while_group_rerender_is_active(self):
        self.app._rerender_busy = True
        with patch(MODULE + "simpledialog.askstring", return_value="Changed") as prompt, patch.object(
            self.app, "_run_group_task"
        ) as run:
            self.app._rename_selected_group()
        prompt.assert_not_called()
        run.assert_not_called()

    def test_manager_stays_open_while_group_replacements_are_being_submitted(self):
        self.app._group_rerender_active = True
        self.app._rerender_busy = True
        try:
            with patch.object(self.app.root, "destroy") as destroy:
                self.app._on_close()
            destroy.assert_not_called()
            self.assertFalse(self.app._closing)
        finally:
            self.app._group_rerender_active = False
            self.app._rerender_busy = False

    def test_readonly_group_preflight_does_not_prevent_closing(self):
        self.app._group_rerender_active = False
        self.app._rerender_busy = True
        self.app._on_close()
        self.assertTrue(self.app._closing)


if __name__ == "__main__":
    unittest.main()
