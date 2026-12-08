from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.render_farm.cloud_dispatch import (
    DispatcherClient, DispatcherConnection, DispatcherError,
)
from portable_pipe_tools.render_farm.job_groups import (
    JobGroup, create_job_group, dissolve_job_group, get_job_groups,
    parse_job_group, remove_jobs_from_groups, rename_job_group,
)
from portable_pipe_tools.render_farm.manager_settings import (
    load_saved_auto_refresh_enabled, load_saved_dropbox_folder,
    load_saved_open_job_groups, save_auto_refresh_enabled,
    save_dropbox_folder, save_open_job_groups,
)


def group_payload(**changes):
    return {"group_id": "group-1", "name": "Nightlies", "job_ids": ["job-1", "job-2"],
            "revision": 3, "created_utc": "2026-12-08T00:00:00Z", **changes}


class JobGroupModelTests(unittest.TestCase):
    def test_group_is_a_flat_immutable_folder_record(self):
        group = parse_job_group(group_payload())
        self.assertEqual(JobGroup("group-1", "Nightlies", ("job-1", "job-2"), 3,
                                  "2026-12-08T00:00:00Z"), group)
        self.assertEqual((), parse_job_group(group_payload(job_ids=[])).job_ids)

    def test_invalid_group_and_overlapping_membership_are_rejected(self):
        for changes in ({"revision": True}, {"job_ids": "job-1"}, {"name": " "},
                        {"group_id": None}, {"job_ids": ["job-1", "job-1"]}):
            with self.subTest(changes=changes), self.assertRaises(DispatcherError):
                parse_job_group(group_payload(**changes))
        dispatcher = Mock()
        dispatcher.list_job_groups.return_value = [group_payload(), group_payload(group_id="group-2")]
        with self.assertRaises(DispatcherError):
            get_job_groups(dispatcher)

    def test_create_trims_name_and_deduplicates_selected_ids(self):
        dispatcher = Mock()
        dispatcher.create_job_group.return_value = {"group": group_payload()}
        self.assertEqual("Nightlies", create_job_group(
            dispatcher, "  Nightlies  ", ["job-1", "job-2", "job-1"], group_id="group-1"
        ).name)
        dispatcher.create_job_group.assert_called_once_with("group-1", "Nightlies", ["job-1", "job-2"])

    def test_invalid_name_or_empty_selection_stops_before_network(self):
        dispatcher = Mock()
        for name, jobs in ((" ", ["job-1"]), ("x" * 121, ["job-1"]),
                           ("Two\nlines", ["job-1"]), ("Nightlies", [])):
            with self.subTest(name=name, jobs=jobs), self.assertRaises(ValueError):
                create_job_group(dispatcher, name, jobs)
        dispatcher.create_job_group.assert_not_called()

    def test_create_generates_one_stable_identity(self):
        dispatcher = Mock()
        dispatcher.create_job_group.return_value = {"group": group_payload()}
        with patch("portable_pipe_tools.render_farm.job_groups.uuid4", return_value="group-1") as generate:
            create_job_group(dispatcher, "Nightlies", ["job-1", "job-2"])
        generate.assert_called_once_with()
        self.assertEqual("group-1", dispatcher.create_job_group.call_args.args[0])

    def test_rename_and_dissolve_use_current_folder_revision_without_job_controls(self):
        dispatcher = Mock()
        group = parse_job_group(group_payload())
        dispatcher.rename_job_group.return_value = {"group": group_payload(name="Finals", revision=4)}
        renamed = rename_job_group(dispatcher, group, " Finals ")
        self.assertEqual("Finals", renamed.name)
        dispatcher.rename_job_group.assert_called_once_with("group-1", "Finals", expected_revision=3)
        dissolve_job_group(dispatcher, renamed)
        dispatcher.delete_job_group.assert_called_once_with("group-1", expected_revision=4)
        dispatcher.delete_job.assert_not_called()
        dispatcher.requeue_job.assert_not_called()

    def test_remove_members_does_not_delete_or_control_render_jobs(self):
        dispatcher = Mock()
        remove_jobs_from_groups(dispatcher, ["job-1", "job-1", "job-2"])
        dispatcher.remove_jobs_from_groups.assert_called_once_with(["job-1", "job-2"])
        dispatcher.delete_job.assert_not_called()
        dispatcher.stop_job.assert_not_called()


class JobGroupDispatcherTests(unittest.TestCase):
    def client(self):
        return DispatcherClient(DispatcherConnection("http://127.0.0.1:8795", "manager", "test-manager"))

    def test_group_routes_have_stable_ids_and_revision_guards(self):
        client = self.client()
        with patch.object(client, "_request", return_value={"groups": []}) as request:
            self.assertEqual([], client.list_job_groups())
            request.assert_called_once_with("GET", "/api/v1/job-groups")
        with patch.object(client, "_request", return_value={}) as request:
            client.create_job_group("stable-id", "Nightlies", ["job-1"])
            request.assert_called_once_with("POST", "/api/v1/job-groups", body={
                "group_id": "stable-id", "name": "Nightlies", "job_ids": ["job-1"]})
        with patch.object(client, "_request", return_value={}) as request:
            client.rename_job_group("group with space", "Finals", expected_revision=2)
            request.assert_called_once_with("PUT", "/api/v1/job-groups/group%20with%20space",
                body={"name": "Finals", "expected_revision": 2})
        with patch.object(client, "_request", return_value={}) as request:
            client.delete_job_group("group-1", expected_revision=3)
            request.assert_called_once_with("DELETE", "/api/v1/job-groups/group-1",
                body={"expected_revision": 3})
        with patch.object(client, "_request", return_value={}) as request:
            client.remove_jobs_from_groups(["job-1"])
            request.assert_called_once_with("POST", "/api/v1/job-groups/remove-jobs", body={"job_ids": ["job-1"]})

    def test_bad_list_response_and_missing_stable_create_id_are_errors(self):
        client = self.client()
        with patch.object(client, "_request", return_value={"groups": {}}):
            with self.assertRaises(DispatcherError):
                client.list_job_groups()
        with patch.object(client, "_request") as request:
            with self.assertRaises(ValueError):
                client.create_job_group(" ", "Nightlies", ["job-1"])
            request.assert_not_called()


class JobGroupViewSettingsTests(unittest.TestCase):
    def test_folders_default_collapsed_and_open_state_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "manager.json"
            self.assertEqual(set(), load_saved_open_job_groups(path))
            save_dropbox_folder("K:/Dropbox/defect", path)
            save_auto_refresh_enabled(False, path)
            save_open_job_groups({"group-2", "group-1"}, path)
            self.assertEqual({"group-1", "group-2"}, load_saved_open_job_groups(path))
            self.assertEqual("K:/Dropbox/defect", load_saved_dropbox_folder(path))
            self.assertFalse(load_saved_auto_refresh_enabled(path))
            save_open_job_groups(set(), path)
            self.assertEqual(set(), load_saved_open_job_groups(path))

    def test_invalid_saved_open_state_falls_back_to_collapsed(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "manager.json"
            path.write_text('{"open_job_groups":"group-1"}')
            self.assertEqual(set(), load_saved_open_job_groups(path))
            path.write_text('{"open_job_groups":["group-1",null, false," "]}')
            self.assertEqual({"group-1"}, load_saved_open_job_groups(path))


if __name__ == "__main__":
    unittest.main()
