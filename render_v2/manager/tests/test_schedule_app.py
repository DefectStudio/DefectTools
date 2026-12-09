from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.apps.farm_render_manager_app import FarmRenderManagerApp, JOBS_VIEW, SCHEDULES_VIEW, WORKERS_VIEW
from portable_pipe_tools.render_farm.cloud_manager import _render_job_from_cloud_payload
from portable_pipe_tools.render_farm.job_groups import JobGroup
from portable_pipe_tools.render_farm.manager_settings import save_auto_refresh_enabled
from portable_pipe_tools.render_farm.schedules import parse_schedule, parse_schedule_run


MODULE = "portable_pipe_tools.apps.farm_render_manager_app."
ACTION = "Send Group to Scheduled Rendering"


def schedule_record(**changes):
    return parse_schedule({
        "schedule_id": "schedule-a", "group_id": "group-a", "group_name": "Nightlies A",
        "group_job_count": 1, "enabled": False, "draft": True, "time": None, "weekdays": [],
        "timezone": "America/Los_Angeles", "utc_offset_minutes": -480, "revision": 1, **changes,
    })


class ScheduleAppTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="schedule-ui-")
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
        self.app.dispatcher_read_client = None
        self.a = schedule_record()
        self.b = schedule_record(schedule_id="schedule-b", group_id="group-b", group_name="Nightlies B")
        self.app.all_schedules = [self.a, self.b]
        self.app.all_job_groups = [JobGroup("group-a", "Nightlies A", ("shot-a",), 1),
                                   JobGroup("group-b", "Nightlies B", ("shot-b",), 1)]
        self.app.all_jobs = [self.make_job("shot-a", "show-a"), self.make_job("shot-b", "show-b")]
        self.app.set_jobs(self.app.all_jobs)

    def make_job(self, job_id, project):
        return _render_job_from_cloud_payload({
            "job_id": job_id, "project": project, "shot_name": job_id,
            "render_version": 2, "status": "complete", "job_type": "unreal_movie_render_graph",
            "submitted_utc": "2026-12-08T12:00:00Z",
        }, self.repository)

    def select(self, schedule_id="schedule-a"):
        self.app._set_list_view(SCHEDULES_VIEW)
        self.app.schedule_tree.selection_set(schedule_id)
        self.app._on_schedule_selected()

    def set_days(self, days):
        for index, variable in enumerate(self.app.schedule_day_vars):
            variable.set(index in days)

    def chosen_days(self):
        return tuple(index for index, variable in enumerate(self.app.schedule_day_vars) if variable.get())

    def menu_index(self):
        menu = self.app.group_context_menu
        return next(index for index in range(int(menu.index("end")) + 1)
                    if menu.type(index) == "command" and menu.entrycget(index, "label") == ACTION)

    def test_permanent_jobs_schedule_workers_buttons_switch_to_their_named_views(self):
        self.assertLess(self.app.jobs_view_button.grid_info()["column"],
                        self.app.schedule_toggle_button.grid_info()["column"])
        self.assertLess(self.app.schedule_toggle_button.grid_info()["column"],
                        self.app.view_toggle_button.grid_info()["column"])
        for button, expected in (
            (self.app.schedule_toggle_button, SCHEDULES_VIEW),
            (self.app.view_toggle_button, WORKERS_VIEW),
            (self.app.schedule_toggle_button, SCHEDULES_VIEW),
            (self.app.schedule_toggle_button, SCHEDULES_VIEW),
            (self.app.jobs_view_button, JOBS_VIEW),
        ):
            button.invoke()
            self.assertEqual(expected, self.app.view_mode)
            self.assertEqual(("Jobs", "Schedule", "Workers"), tuple(
                control.cget("text") for control in (
                    self.app.jobs_view_button, self.app.schedule_toggle_button,
                    self.app.view_toggle_button,
                )
            ))

    def test_group_menu_enrolls_whole_shared_group_without_submitting_jobs(self):
        folder = "group:group-a"
        self.app.job_tree.selection_set(folder)
        with patch.object(self.app.job_tree, "identify_row", return_value=folder), patch.object(
            self.app.group_context_menu, "tk_popup",
        ):
            self.app._show_job_context_menu(SimpleNamespace(y=5, x_root=0, y_root=0))
        self.assertEqual("normal", self.app.group_context_menu.entrycget(self.menu_index(), "state"))
        with patch.object(self.app, "_run_schedule_task") as task, patch(MODULE + "enroll_group_schedule", return_value=self.a) as enroll:
            self.app._send_group_to_schedule()
            self.assertIs(self.a, task.call_args.args[1]())
        enroll.assert_called_once_with(self.app.dispatcher_client, "group-a")
        self.app.dispatcher_client.submit_job.assert_not_called()
        self.app._accept_schedule(self.a)
        self.assertEqual(SCHEDULES_VIEW, self.app.view_mode)
        self.assertEqual(("schedule-a",), self.app.schedule_tree.selection())
        self.assertIn("Draft", self.app.schedule_state_var.get())
        self.assertEqual("disabled", str(self.app.schedule_pause_button["state"]))

    def test_submit_passes_time_weekdays_and_base_schedule_only_after_validation(self):
        self.select()
        self.app.schedule_time_var.set("00:15")
        self.set_days((0, 6))
        with patch.object(self.app, "_run_schedule_task") as task, patch(MODULE + "submit_schedule", return_value=self.a) as submit:
            self.app._submit_schedule()
            task.call_args.args[1]()
        submit.assert_called_once_with(self.app.dispatcher_client, self.a, time_pst="00:15", weekdays=(0, 6))
        for invalid_time, days in (("24:00", (0,)), ("22:00", ())):
            self.app.schedule_time_var.set(invalid_time)
            self.set_days(days)
            with patch.object(self.app, "_run_schedule_task") as task:
                self.app._submit_schedule()
                task.assert_not_called()

    def test_refresh_does_not_overwrite_dirty_time_days_or_original_revision(self):
        self.select()
        self.app.schedule_time_var.set("21:17")
        self.set_days((1, 4))
        remote = replace(self.a, revision=2, time_pst="01:00", weekdays=(2,), draft=False, enabled=True)
        self.app.all_schedules = [remote, self.b]
        self.app._set_schedules(self.app.all_schedules)
        self.assertEqual("21:17", self.app.schedule_time_var.get())
        self.assertEqual((1, 4), self.chosen_days())
        self.assertEqual(1, self.app._editing_schedule.revision)
        self.assertTrue(self.app._schedule_editor_dirty)

    def test_switching_groups_retains_each_unsaved_editor_and_revision(self):
        self.select()
        self.app.schedule_time_var.set("21:17")
        self.set_days((1, 4))
        self.app.schedule_tree.selection_set("schedule-b")
        self.app._on_schedule_selected()
        self.app.schedule_time_var.set("04:07")
        self.set_days((6,))
        self.app.schedule_tree.selection_set("schedule-a")
        self.app._on_schedule_selected()
        self.assertEqual("21:17", self.app.schedule_time_var.get())
        self.assertEqual((1, 4), self.chosen_days())
        self.app.schedule_tree.selection_set("schedule-b")
        self.app._on_schedule_selected()
        self.assertEqual("04:07", self.app.schedule_time_var.get())
        self.assertEqual((6,), self.chosen_days())

    def test_project_filter_hide_return_preserves_unsaved_editor(self):
        self.select()
        self.app.schedule_time_var.set("21:17")
        self.set_days(())  # An unfinished edit is allowed to remain unfinished.
        self.app.project_var.set("show-b")
        self.app._apply_project_filter()
        self.assertEqual(("schedule-b",), self.app.schedule_tree.get_children())
        self.assertIsNone(self.app._editing_schedule)
        self.app.project_var.set("All Projects")
        self.app._apply_project_filter()
        self.assertEqual(("schedule-a",), self.app.schedule_tree.selection())
        self.assertEqual("21:17", self.app.schedule_time_var.get())
        self.assertEqual((), self.chosen_days())

    def test_saved_response_replaces_dirty_cache_and_removed_schedule_clears_it(self):
        self.select()
        self.app.schedule_time_var.set("21:17")
        self.set_days((1,))
        saved = replace(self.a, revision=2, time_pst="21:17", weekdays=(1,), draft=False, enabled=True)
        self.app._accept_schedule(saved)
        self.assertFalse(self.app._schedule_editor_dirty)
        self.assertNotIn("schedule-a", self.app._schedule_editor_drafts)
        self.assertEqual(2, self.app._editing_schedule.revision)
        self.app.schedule_time_var.set("22:00")
        self.app.all_schedules = [self.b]
        self.app._set_schedules([self.b])
        self.assertIsNone(self.app._editing_schedule)
        self.assertNotIn("schedule-a", self.app._schedule_editor_drafts)

    def test_viewer_and_busy_manager_cannot_submit_or_change_recurrence(self):
        self.select()
        for client, busy in ((None, False), (Mock(), True)):
            self.app.dispatcher_client, self.app._schedule_busy = client, busy
            self.app._update_schedule_controls()
            self.assertEqual("disabled", str(self.app.schedule_submit_button["state"]))
            with patch.object(self.app, "_run_schedule_task") as task:
                self.app._submit_schedule()
                self.app._remove_schedule()
                task.assert_not_called()

    def test_schedule_delete_key_does_not_delete_jobs_selected_in_hidden_jobs_view(self):
        self.app.job_tree.selection_set("group:group-a")
        self.select()
        with patch.object(self.app, "_delete_selected_jobs") as delete_jobs:
            self.app._on_delete_key(None)
        delete_jobs.assert_not_called()

    def test_history_reports_actual_completion_and_submission_separately_in_pacific_daylight_time(self):
        saved = replace(self.a, draft=False, enabled=True, time_pst="22:30", weekdays=(0,),
                        last_submitted_utc="2026-07-02T05:30:00Z", last_rendered_utc="2026-07-02T06:00:00Z")
        self.app.all_schedules = [saved]
        self.select()
        run = parse_schedule_run({
            "run_id": "r", "schedule_id": saved.schedule_id, "group_id": "group-a", "group_name": "Nightlies A",
            "status": "complete", "scheduled_for_utc": "2026-07-02T05:30:00Z",
            "submitted_utc": "2026-07-02T05:31:00Z", "rendered_utc": "2026-07-02T06:00:00Z",
            "source_job_count": 1, "submitted_job_count": 1, "completed_job_count": 1,
        })
        self.app._show_schedule_history([run])
        text = self.app.log_text.get("1.0", "end")
        self.assertIn("Last submitted: 2026-07-01 22:30:00 PDT", text)
        self.assertIn("Last rendered (all shots completed): 2026-07-01 23:00:00 PDT", text)
        self.assertIn("Submitted: 2026-07-01 22:31:00 PDT", text)
        self.assertIn("All times are Pacific local time (PST/PDT; daylight saving automatic).", text)
        self.assertIn("1/1 submitted, 1 completed, 0 failed", text)

    def test_repeated_list_refresh_does_not_generate_redundant_selection_events(self):
        self.select()
        with patch.object(self.app.schedule_tree, "selection_set", wraps=self.app.schedule_tree.selection_set) as selection:
            self.app._set_schedules(self.app.all_schedules)
        selection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
