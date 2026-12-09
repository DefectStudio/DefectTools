from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherConnection, DispatcherError
from portable_pipe_tools.render_farm.schedules import (
    enroll_group_schedule, format_pacific_timestamp, format_pst_timestamp, format_schedule_weekdays, get_schedule_runs,
    get_schedules, parse_schedule, parse_schedule_run, remove_schedule, set_schedule_enabled,
    submit_schedule, validate_schedule_time, validate_schedule_weekdays,
)


def schedule_payload(**changes):
    return {
        "schedule_id": "schedule-1", "group_id": "group-1", "group_name": "Nightlies",
        "group_job_count": 3, "enabled": True, "draft": False,
        "time": "22:30", "weekdays": [0, 2, 6], "timezone": "America/Los_Angeles", "utc_offset_minutes": -480,
        "revision": 4, "next_run_utc": "2026-12-09T06:30:00Z", **changes,
    }


def run_payload(**changes):
    return {
        "run_id": "run-1", "schedule_id": "schedule-1", "group_id": "group-1",
        "group_name": "Nightlies", "status": "complete", "scheduled_for_utc": "2026-12-09T06:30:00Z",
        "submitted_utc": "2026-12-09T06:31:00Z", "rendered_utc": "2026-12-09T07:00:00Z",
        "source_job_count": 1, "submitted_job_count": 1, "completed_job_count": 1,
        "jobs": [{"source_job_id": "source-1", "project": "show", "new_job_id": "new-1",
                  "request_id": "stable-request", "status": "complete", "render_finished_utc": "2026-12-09T07:00:00Z"}],
        **changes,
    }


class ScheduleClockTests(unittest.TestCase):
    def test_clock_rejects_ambiguous_or_out_of_range_input(self):
        self.assertEqual("00:00", validate_schedule_time(" 00:00 "))
        self.assertEqual("23:59", validate_schedule_time("23:59"))
        for value in ("9:00", "24:00", "12:60", "12:00 PM", "22:30:00", "", None, 9):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_schedule_time(value)

    def test_days_are_monday_based_and_reject_boolean_or_empty_days(self):
        self.assertEqual((0, 2, 6), validate_schedule_weekdays([6, 0, 2, 2]))
        self.assertEqual("Mon, Wed, Sun", format_schedule_weekdays([6, 0, 2]))
        self.assertEqual("--", format_schedule_weekdays([]))
        for value in ([], [True], [7], [-1], ["0"], "Mon", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_schedule_weekdays(value)

    def test_pacific_uses_pdt_in_summer_and_pst_in_winter(self):
        self.assertEqual("2026-07-01 11:00:00 PDT", format_pacific_timestamp("2026-07-01T18:00:00Z"))
        self.assertEqual("2026-12-01 10:00:00 PST", format_pacific_timestamp("2026-12-01T18:00:00Z"))
        self.assertEqual("2026-07-01 11:00:00 PDT", format_pacific_timestamp("2026-07-01T11:00:00-07:00"))
        self.assertIs(format_pst_timestamp, format_pacific_timestamp)

    def test_pacific_labels_exact_dst_boundaries_and_both_fall_clock_occurrences(self):
        cases = {
            "2026-03-08T09:59:59Z": "2026-03-08 01:59:59 PST",
            "2026-03-08T10:00:00Z": "2026-03-08 03:00:00 PDT",
            "2026-11-01T08:30:00Z": "2026-11-01 01:30:00 PDT",
            "2026-11-01T08:59:59Z": "2026-11-01 01:59:59 PDT",
            "2026-11-01T09:00:00Z": "2026-11-01 01:00:00 PST",
            "2026-11-01T09:30:00Z": "2026-11-01 01:30:00 PST",
        }
        for stamp, expected in cases.items():
            with self.subTest(stamp=stamp):
                self.assertEqual(expected, format_pacific_timestamp(stamp))
            with self.subTest(stamp=stamp, windows_without_tzdata=True), patch(
                "portable_pipe_tools.render_farm.schedules._PACIFIC_ZONE", None,
            ):
                self.assertEqual(expected, format_pacific_timestamp(stamp))

    def test_pst_converts_across_utc_date_year_and_weekday_boundaries(self):
        self.assertEqual("2026-12-31 23:59:00 PST", format_pst_timestamp("2027-01-01T07:59:00Z"))
        self.assertEqual("2026-12-06 23:00:00 PST", format_pst_timestamp("2026-12-07T07:00:00Z"))
        self.assertEqual("2026-12-07 00:00:00 PST", format_pst_timestamp("2026-12-07T08:00:00Z"))
        self.assertEqual("2026-07-06 23:59:00 PDT", format_pacific_timestamp("2026-07-07T06:59:00Z"))
        self.assertEqual("2026-07-07 00:00:00 PDT", format_pacific_timestamp("2026-07-07T07:00:00Z"))

    def test_display_is_independent_of_host_timezone_and_handles_missing_history(self):
        self.assertEqual("2026-12-08 00:00:00 PST", format_pst_timestamp(datetime(2026, 12, 8, 8, tzinfo=timezone.utc)))
        self.assertEqual("2026-12-08 00:00:00 PST", format_pst_timestamp("2026-12-08T08:00:00"))
        for value in (None, "", "bad timestamp", 12):
            self.assertEqual("--", format_pst_timestamp(value))


class ScheduleModelTests(unittest.TestCase):
    def test_saved_schedule_is_immutable_and_draft_enrollment_is_inactive(self):
        schedule = parse_schedule(schedule_payload())
        self.assertEqual((0, 2, 6), schedule.weekdays)
        self.assertEqual("22:30", schedule.time_pst)
        with self.assertRaises(FrozenInstanceError):
            schedule.time_pst = "23:00"
        draft = parse_schedule(schedule_payload(enabled=False, draft=True, time=None, weekdays=[]))
        self.assertTrue(draft.draft)
        self.assertFalse(draft.enabled)
        self.assertEqual("", draft.time_pst)

    def test_invalid_protocol_data_cannot_silently_enable_wrong_schedule(self):
        for changes in (
            {"enabled": 1}, {"draft": "false"}, {"timezone": "UTC"},
            {"utc_offset_minutes": -360}, {"utc_offset_minutes": -480.0}, {"utc_offset_minutes": True},
            {"timezone": "PST", "utc_offset_minutes": -420}, {"revision": True}, {"group_job_count": -1},
            {"weekdays": [0, 0]}, {"weekdays": [True]}, {"time": "24:00"},
            {"draft": True}, {"group_id": ""}, {"next_run_utc": 3},
        ):
            with self.subTest(changes=changes), self.assertRaises(DispatcherError):
                parse_schedule(schedule_payload(**changes))

    def test_named_pacific_offsets_and_legacy_pst_are_accepted_during_rollout(self):
        for changes in (
            {"utc_offset_minutes": -480},
            {"utc_offset_minutes": -420, "next_run_utc": "2026-07-02T05:30:00Z"},
            {"timezone": "PST", "utc_offset_minutes": -480},
        ):
            with self.subTest(changes=changes):
                self.assertEqual("22:30", parse_schedule(schedule_payload(**changes)).time_pst)

    def test_schedule_list_rejects_duplicate_groups_and_ids(self):
        dispatcher = Mock()
        for second in (schedule_payload(), schedule_payload(schedule_id="other")):
            dispatcher.list_schedules.return_value = [schedule_payload(), second]
            with self.assertRaises(DispatcherError):
                get_schedules(dispatcher)

    def test_submit_validates_before_network_and_uses_current_revision(self):
        dispatcher = Mock()
        dispatcher.update_schedule.return_value = {"schedule": schedule_payload(revision=5)}
        schedule = parse_schedule(schedule_payload())
        for time, days in (("24:00", [0]), ("22:30", [])):
            with self.assertRaises(ValueError):
                submit_schedule(dispatcher, schedule, time_pst=time, weekdays=days)
        dispatcher.update_schedule.assert_not_called()
        result = submit_schedule(dispatcher, schedule, time_pst=" 22:30 ", weekdays=[6, 0, 2])
        self.assertEqual(5, result.revision)
        dispatcher.update_schedule.assert_called_once_with(
            "schedule-1", expected_revision=4, time_pst="22:30", weekdays=[0, 2, 6], enabled=True,
        )

    def test_enrollment_pause_resume_and_remove_do_not_mutate_group_jobs(self):
        dispatcher = Mock()
        draft = schedule_payload(enabled=False, draft=True, time=None, weekdays=[])
        dispatcher.enroll_group_schedule.return_value = {"schedule": draft}
        enrolled = enroll_group_schedule(dispatcher, "group-1")
        with self.assertRaises(ValueError):
            set_schedule_enabled(dispatcher, enrolled, True)
        dispatcher.update_schedule.assert_not_called()
        dispatcher.update_schedule.return_value = {"schedule": schedule_payload(enabled=False)}
        schedule = parse_schedule(schedule_payload())
        set_schedule_enabled(dispatcher, schedule, False)
        dispatcher.update_schedule.assert_called_once_with("schedule-1", expected_revision=4, enabled=False)
        remove_schedule(dispatcher, schedule)
        dispatcher.delete_schedule.assert_called_once_with("schedule-1", expected_revision=4)
        dispatcher.delete_job.assert_not_called()
        dispatcher.delete_job_group.assert_not_called()

    def test_history_keeps_submission_separate_from_actual_rendered_time(self):
        run = parse_schedule_run(run_payload())
        self.assertNotEqual(run.submitted_utc, run.rendered_utc)
        self.assertEqual("source-1", run.jobs[0].source_job_id)
        self.assertEqual("new-1", run.jobs[0].new_job_id)
        self.assertEqual("", parse_schedule_run(run_payload(status="submitted", rendered_utc=None)).rendered_utc)
        dispatcher = Mock()
        dispatcher.list_schedule_runs.return_value = [run_payload()]
        self.assertEqual([run], get_schedule_runs(dispatcher, "schedule-1", limit=5))
        dispatcher.list_schedule_runs.assert_called_once_with("schedule-1", limit=5)

    def test_invalid_run_shape_is_rejected(self):
        for changes in ({"status": "complete-ish"}, {"jobs": {}}, {"jobs": [None]},
                        {"completed_job_count": True}, {"scheduled_for_utc": None}):
            with self.subTest(changes=changes), self.assertRaises(DispatcherError):
                parse_schedule_run(run_payload(**changes))


class ScheduleDispatcherTests(unittest.TestCase):
    def client(self, role="manager"):
        return DispatcherClient(DispatcherConnection("http://127.0.0.1:8795", role, "test-key"))

    def test_manager_schedule_routes_encode_ids_and_retain_revision_guards(self):
        client = self.client()
        with patch.object(client, "_request", return_value={"schedules": []}) as request:
            self.assertEqual([], client.list_schedules())
            request.assert_called_once_with("GET", "/api/v1/group-schedules")
        with patch.object(client, "_request", return_value={}) as request:
            client.enroll_group_schedule("group-1")
            request.assert_called_once_with("POST", "/api/v1/group-schedules", body={"group_id": "group-1"})
        with patch.object(client, "_request", return_value={}) as request:
            client.update_schedule("schedule /1", expected_revision=3, time_pst="22:30", weekdays=[0, 6], enabled=True)
            request.assert_called_once_with("PUT", "/api/v1/group-schedules/schedule%20%2F1", body={
                "expected_revision": 3, "time": "22:30", "weekdays": [0, 6], "enabled": True,
            })
        with patch.object(client, "_request", return_value={}) as request:
            client.update_schedule("s", expected_revision=4, enabled=False)
            request.assert_called_once_with("PUT", "/api/v1/group-schedules/s", body={"expected_revision": 4, "enabled": False})
        with patch.object(client, "_request", return_value={}) as request:
            client.delete_schedule("s", expected_revision=5)
            request.assert_called_once_with("DELETE", "/api/v1/group-schedules/s", body={"expected_revision": 5})
        with patch.object(client, "_request", return_value={"runs": []}) as request:
            self.assertEqual([], client.list_schedule_runs("s", limit=25))
            request.assert_called_once_with("GET", "/api/v1/group-schedules/s/runs", query={"limit": 25})

    def test_missing_or_malformed_lists_are_not_silently_displayed_as_empty(self):
        client = self.client()
        for payload in ({}, {"schedules": {}}, {"schedules": [None]}):
            with patch.object(client, "_request", return_value=payload), self.assertRaises(DispatcherError):
                client.list_schedules()
        with patch.object(client, "_request", return_value={"runs": {}}), self.assertRaises(DispatcherError):
            client.list_schedule_runs("s")

    def test_worker_actions_are_run_scoped_and_do_not_require_manager_token(self):
        client = self.client("worker")
        with patch.object(client, "_request", return_value={}) as request:
            client.claim_schedule_run("worker-1", ["show"])
            request.assert_called_once_with("POST", "/api/v1/schedule-runs/claim", body={"worker_id": "worker-1", "projects": ["show"]})
        with patch.object(client, "_request", return_value={}) as request:
            client.heartbeat_schedule_run("run /1", "worker-1", "lease")
            request.assert_called_once_with("POST", "/api/v1/schedule-runs/run%20%2F1/heartbeat", body={"worker_id": "worker-1", "lease_token": "lease"})
        with patch.object(client, "_request", return_value={}) as request:
            client.save_schedule_run_plan("r", worker_id="w", lease_token="lease", source_job_id="s", plan={"request_id": "stable"})
            request.assert_called_once_with("POST", "/api/v1/schedule-runs/r/plans", body={
                "worker_id": "w", "lease_token": "lease", "source_job_id": "s", "plan": {"request_id": "stable"}})
        with patch.object(client, "_request", return_value={}) as request:
            client.get_schedule_run("r", worker_id="w", lease_token="lease")
            request.assert_called_once_with("GET", "/api/v1/schedule-runs/r", query={"worker_id": "w", "lease_token": "lease"})
        with patch.object(client, "_request", return_value={}) as request:
            client.rerender_schedule_run_job("r", "source/1", worker_id="w", lease_token="lease", job={"job_id": "new"},
                                             request_id="stable", expected_revision=6, replace_source_group_id="g")
            request.assert_called_once_with("POST", "/api/v1/schedule-runs/r/jobs/source%2F1/rerender", body={
                "worker_id": "w", "lease_token": "lease", "job": {"job_id": "new"}, "request_id": "stable",
                "expected_revision": 6, "replace_source_group_id": "g"})
        with patch.object(client, "_request", return_value={}) as request:
            client.finish_schedule_run("r", worker_id="w", lease_token="lease", outcome="submitted", message="Done")
            request.assert_called_once_with("POST", "/api/v1/schedule-runs/r/finish", body={
                "worker_id": "w", "lease_token": "lease", "outcome": "submitted", "message": "Done"})


if __name__ == "__main__":
    unittest.main()
