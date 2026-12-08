from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherError
from portable_pipe_tools.render_farm.rerender import (
    submit_next_version_rerender,
    submit_next_version_rerender_receipt,
)


MODULE = "portable_pipe_tools.render_farm.rerender."


class GroupRerenderReceiptTests(unittest.TestCase):
    def setUp(self):
        self.plan = SimpleNamespace(next_version=2, output_directory=Path("unused"),
            stem_prefix="SHOT_beauty", source_job_id="old-job", source_revision=7,
            request_id="stable-operation")
        self.payload = {"job_id": "new-job", "render_version": 2}
        for name, value in (("_highest_disk_version", 1), ("_build_candidate", self.payload)):
            patcher = patch(MODULE + name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.dispatcher = Mock()

    def test_group_receipt_requires_explicit_source_deletion_confirmation(self):
        for confirmation in (None, False):
            with self.subTest(confirmation=confirmation):
                self.dispatcher.rerender_job.return_value = {
                    "job": self.payload, "source_deleted": confirmation, "group_id": "group-one"
                }
                with self.assertRaises(DispatcherError) as raised:
                    submit_next_version_rerender_receipt(self.plan, self.dispatcher,
                        replace_source_group_id="group-one")
                self.assertEqual("invalid_dispatcher_response", raised.exception.code)

    def test_group_receipt_requires_the_requested_group_identity(self):
        self.dispatcher.rerender_job.return_value = {
            "job": self.payload, "source_deleted": True, "group_id": "other-group"
        }
        with self.assertRaises(DispatcherError):
            submit_next_version_rerender_receipt(self.plan, self.dispatcher,
                replace_source_group_id="group-one")

    def test_committed_replacement_that_was_moved_later_still_counts_as_accepted(self):
        receipt = {"job": self.payload, "source_deleted": True,
                   "group_id": "group-one", "group_member": False, "created": False}
        self.dispatcher.rerender_job.return_value = receipt
        self.assertIs(receipt, submit_next_version_rerender_receipt(
            self.plan, self.dispatcher, replace_source_group_id="group-one"))

    def test_single_job_wrapper_keeps_payload_contract_and_omits_replacement_flag(self):
        self.dispatcher.rerender_job.return_value = {"job": self.payload}
        self.assertEqual(self.payload, submit_next_version_rerender(self.plan, self.dispatcher))
        self.dispatcher.rerender_job.assert_called_once_with(
            "old-job", self.payload, expected_revision=7, request_id="stable-operation")

    def test_group_identity_is_retained_when_version_conflict_retries(self):
        conflict = DispatcherError("reserved", status=409, code="render_version_conflict",
            response={"error": {"details": {"next_render_version": 5}}})
        receipt = {"job": self.payload, "source_deleted": True, "group_id": "group-one"}
        self.dispatcher.rerender_job.side_effect = [conflict, receipt]
        self.assertIs(receipt, submit_next_version_rerender_receipt(
            self.plan, self.dispatcher, replace_source_group_id="group-one"))
        self.assertEqual(2, self.dispatcher.rerender_job.call_count)
        for call in self.dispatcher.rerender_job.call_args_list:
            self.assertEqual("group-one", call.kwargs["replace_source_group_id"])
            self.assertEqual("stable-operation", call.kwargs["request_id"])


if __name__ == "__main__":
    unittest.main()
