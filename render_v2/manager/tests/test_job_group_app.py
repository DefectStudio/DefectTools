from __future__ import annotations

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.apps.farm_render_manager_app import FarmRenderManagerApp
from portable_pipe_tools.render_farm.auto_refresh_worker import AutoRefreshResult
from portable_pipe_tools.render_farm.cloud_manager import _render_job_from_cloud_payload
from portable_pipe_tools.render_farm.job_groups import JobGroup
from portable_pipe_tools.render_farm.manager_settings import (
    load_saved_open_job_groups,
    save_auto_refresh_enabled,
)


MODULE = "portable_pipe_tools.apps.farm_render_manager_app."


class JobGroupAppTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="manager-job-groups-")
        self.addCleanup(self.temporary.cleanup)
        self.root_path = Path(self.temporary.name)
        self.settings_path = self.root_path / "manager.json"
        save_auto_refresh_enabled(False, self.settings_path)
        connection = patch(MODULE + "load_dispatcher_connection", return_value=None)
        connection.start()
        self.addCleanup(connection.stop)
        for dialog in ("messagebox.showinfo", "messagebox.showerror"):
            patcher = patch(MODULE + dialog)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.jobs = [self.make_job("shot-a", "show"), self.make_job("shot-b", "other"),
                     self.make_job("shot-c", "show")]
        self.group = JobGroup("group-one", "Nightly Review", ("shot-a", "shot-b"), 1)
        self.app = self.make_app()
        self.addCleanup(lambda: self.app._on_close())

    def make_job(self, job_id, project):
        return _render_job_from_cloud_payload({
            "job_id": job_id, "project": project, "shot_name": job_id.upper(),
            "render_version": 1, "status": "complete", "job_type": "unreal_movie_render_graph",
            "submitted_user": "artist", "submitted_utc": "2026-12-08T12:00:00Z",
        }, self.root_path)

    def make_app(self):
        app = FarmRenderManagerApp(settings_path=self.settings_path, prompt_on_startup=False)
        app.root.withdraw()
        app.repository_path = self.root_path
        app.all_jobs = self.jobs
        app.all_job_groups = [self.group]
        app.set_jobs(self.jobs)
        return app

    def folder(self):
        return "group:" + self.group.group_id

    def job_item(self, job_id):
        return next(item for item, job in self.app._jobs_by_item.items() if job.job_id == job_id)

    def selected_ids(self):
        return {job.job_id for job in self.app._selected_jobs()}

    def test_folder_is_collapsed_and_jobs_are_nested_without_duplicate_rows(self):
        folder = self.folder()
        self.assertFalse(self.app.job_tree.item(folder, "open"))
        children = self.app.job_tree.get_children(folder)
        self.assertEqual({"shot-a", "shot-b"},
                         {self.app._jobs_by_item[item].job_id for item in children})
        self.assertEqual(2, len(self.app.job_tree.get_children()))
        self.assertEqual(3, len(self.app._jobs_by_item))
        self.assertNotIn(folder, self.app._jobs_by_item)
        self.assertIn(folder, self.app._groups_by_item)
        self.assertNotIn("job_name", tuple(self.app.job_tree["displaycolumns"]))
        self.assertEqual("SHOT-A_v001", self.app.job_tree.item(self.job_item("shot-a"), "text"))

    def test_folder_delete_never_deletes_its_render_jobs(self):
        self.app.job_tree.selection_set(self.folder())
        with patch(MODULE + "delete_render_jobs_with_dispatcher") as delete, patch(
            MODULE + "messagebox.askyesno", return_value=True
        ):
            self.assertEqual("break", self.app._on_delete_key(None))
        delete.assert_not_called()
        self.assertEqual(set(), self.selected_ids())
        self.assertEqual(3, len(self.app._jobs_by_item))

    def test_select_all_targets_visible_jobs_and_excludes_collapsed_children(self):
        self.app._select_all_jobs()
        self.assertEqual({"shot-c"}, self.selected_ids())
        self.assertNotIn(self.folder(), self.app.job_tree.selection())
        self.app.job_tree.item(self.folder(), open=True)
        self.app._select_all_jobs()
        self.assertEqual({"shot-a", "shot-b", "shot-c"}, self.selected_ids())
        self.assertNotIn(self.folder(), self.app.job_tree.selection())

    def test_hidden_selected_children_are_excluded_from_render_controls(self):
        self.app.job_tree.selection_set((self.folder(), self.job_item("shot-a"), self.job_item("shot-c")))
        self.assertEqual({"shot-c"}, self.selected_ids())
        self.app.job_tree.item(self.folder(), open=True)
        self.assertEqual({"shot-a", "shot-c"}, self.selected_ids())

    def test_right_click_on_selected_child_preserves_multi_selection(self):
        self.app.job_tree.item(self.folder(), open=True)
        selected = self.app.job_tree.get_children(self.folder())
        self.app.job_tree.selection_set(selected)
        event = SimpleNamespace(y=5, x_root=0, y_root=0)
        with patch.object(self.app.job_tree, "identify_row", return_value=selected[1]), patch.object(
            self.app.job_context_menu, "tk_popup"
        ):
            self.app._show_job_context_menu(event)
        self.assertEqual(set(selected), set(self.app.job_tree.selection()))

    def test_project_filter_rebuilds_only_matching_group_children(self):
        self.app.project_var.set("other")
        self.app._apply_project_filter()
        children = self.app.job_tree.get_children(self.folder())
        self.assertEqual(["shot-b"], [self.app._jobs_by_item[item].job_id for item in children])
        self.assertEqual(1, len(self.app._jobs_by_item))
        self.app.project_var.set("All Projects")
        self.app._apply_project_filter()
        self.assertEqual(3, len(self.app._jobs_by_item))
        self.assertEqual(2, len(self.app.job_tree.get_children(self.folder())))

    def test_refresh_does_not_reopen_a_collapsed_group_for_hidden_selection(self):
        self.app.set_jobs(self.jobs, (("show", "shot-a"),))
        self.assertFalse(self.app.job_tree.item(self.folder(), "open"))
        self.assertEqual(set(), self.selected_ids())

    def test_sort_retains_the_selected_folder_and_its_collapsed_state(self):
        self.app.job_tree.selection_set(self.folder())
        self.app._sort_jobs_by_column("job_name")
        self.assertIn(self.folder(), self.app.job_tree.selection())
        self.assertFalse(self.app.job_tree.item(self.folder(), "open"))
        children = self.app.job_tree.get_children(self.folder())
        names = [self.app._jobs_by_item[item].job_name for item in children]
        self.assertEqual(sorted(names), names)

    def test_open_state_is_saved_and_restored_after_restart(self):
        self.app.job_tree.focus(self.folder())
        self.app.job_tree.item(self.folder(), open=True)
        self.app.job_tree.event_generate("<<TreeviewOpen>>")
        self.app.root.update()
        self.assertIn(self.group.group_id, load_saved_open_job_groups(self.settings_path))
        self.app._on_close()
        self.app = self.make_app()
        self.assertTrue(self.app.job_tree.item(self.folder(), "open"))

    def select_group_children(self):
        self.app.dispatcher_client = Mock()
        self.app.job_tree.item(self.folder(), open=True)
        self.app.job_tree.selection_set(self.app.job_tree.get_children(self.folder()))

    def test_canceling_group_name_does_not_start_a_mutation(self):
        self.select_group_children()
        with patch(MODULE + "simpledialog.askstring", return_value=None), patch.object(
            self.app, "_run_group_task"
        ) as run:
            self.app._group_selected_jobs()
        run.assert_not_called()
        self.assertEqual({"shot-a", "shot-b"}, self.selected_ids())

    def test_group_action_captures_selected_jobs_and_submits_the_name(self):
        self.select_group_children()
        created = JobGroup("new-group", "Daily Review", ("shot-a", "shot-b"), 1)
        with patch(MODULE + "simpledialog.askstring", return_value="Daily Review"), patch.object(
            self.app, "_run_group_task"
        ) as run, patch(MODULE + "create_job_group", return_value=created) as create:
            self.app._group_selected_jobs()
            operation, on_success = run.call_args.args
            self.assertEqual(created, operation())
        self.assertEqual(self.app.dispatcher_client, create.call_args.args[0])
        self.assertEqual("Daily Review", create.call_args.args[1])
        self.assertEqual({"shot-a", "shot-b"}, set(create.call_args.args[2]))
        self.assertEqual(self.app._job_group_created, on_success)

    def test_folder_rename_uses_group_api_without_touching_render_controls(self):
        self.app.dispatcher_client = Mock()
        self.app.job_tree.selection_set(self.folder())
        renamed = JobGroup(self.group.group_id, "Approved", self.group.job_ids, 2)
        with patch(MODULE + "simpledialog.askstring", return_value="Approved"), patch.object(
            self.app, "_run_group_task"
        ) as run, patch(MODULE + "rename_job_group", return_value=renamed) as rename:
            self.app._rename_selected_group()
            operation = run.call_args.args[0]
            operation()
        rename.assert_called_once_with(self.app.dispatcher_client, self.group, "Approved")
        self.assertEqual(set(), self.selected_ids())

    def test_ungroup_dissolves_only_the_folder(self):
        self.app.dispatcher_client = Mock()
        self.app.job_tree.selection_set(self.folder())
        with patch.object(self.app, "_run_group_task") as run, patch(
            MODULE + "messagebox.askyesno", return_value=True
        ), patch(MODULE + "dissolve_job_group") as dissolve, patch(
            MODULE + "delete_render_jobs_with_dispatcher"
        ) as delete:
            self.app._dissolve_selected_group()
            run.call_args.args[0]()
        dissolve.assert_called_once_with(self.app.dispatcher_client, self.group)
        delete.assert_not_called()

    def test_remove_selected_jobs_from_group_preserves_the_render_jobs(self):
        self.select_group_children()
        with patch.object(self.app, "_run_group_task") as run, patch(
            MODULE + "remove_jobs_from_groups"
        ) as remove, patch(MODULE + "delete_render_jobs_with_dispatcher") as delete:
            self.app._remove_selected_jobs_from_groups()
            run.call_args.args[0]()
        self.assertEqual(self.app.dispatcher_client, remove.call_args.args[0])
        self.assertEqual({"shot-a", "shot-b"}, set(remove.call_args.args[1]))
        delete.assert_not_called()

    def test_failed_group_request_does_not_replace_the_tree(self):
        original_items = dict(self.app._jobs_by_item)
        callback = Mock()
        self.app._group_busy = True
        self.app._group_results.put((None, ConnectionError("Group service unavailable")))
        with patch(MODULE + "messagebox.showerror") as show:
            self.app._poll_group_result(callback)
        callback.assert_not_called()
        self.assertFalse(self.app._group_busy)
        self.assertEqual(original_items, self.app._jobs_by_item)
        self.assertIn("Group service unavailable", show.call_args.args[1])

    def test_mutation_completion_invalidates_snapshots_started_during_the_request(self):
        self.app.auto_refresh_var.set(True)
        before_generation = self.app._job_groups_generation
        old_group = JobGroup(self.group.group_id, "Stale Name", self.group.job_ids, 1)
        self.app._group_busy = True
        self.app._group_results.put((self.group, None))
        self.app._poll_group_result(Mock())
        self.assertGreater(self.app._job_groups_generation, before_generation)
        self.app._auto_refresh_results.put(AutoRefreshResult(
            repository_path=self.root_path, jobs=tuple(self.jobs), workers=(),
            groups=(old_group,), generation=before_generation,
        ))
        with patch.object(self.app, "_apply_project_filter") as apply:
            self.app._poll_auto_refresh_results()
        apply.assert_not_called()
        self.assertEqual([self.group], self.app.all_job_groups)

    def test_matching_snapshot_loads_shared_group_edits_from_another_manager(self):
        self.app.auto_refresh_var.set(True)
        renamed = JobGroup(self.group.group_id, "Renamed Elsewhere", self.group.job_ids, 2)
        self.app._auto_refresh_results.put(AutoRefreshResult(
            repository_path=self.root_path, jobs=tuple(self.jobs), workers=(),
            groups=(renamed,), generation=self.app._job_groups_generation,
        ))
        with patch.object(self.app, "_update_project_choices"):
            self.app._poll_auto_refresh_results()
        self.assertEqual("Renamed Elsewhere", self.app.job_tree.item(self.folder(), "text"))
        self.assertFalse(self.app.job_tree.item(self.folder(), "open"))


if __name__ == "__main__":
    unittest.main()
