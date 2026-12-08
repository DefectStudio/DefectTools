from __future__ import annotations

import unittest
from unittest.mock import patch

from portable_pipe_tools.render_farm.cloud_dispatch import DispatcherClient, DispatcherConnection


class RerenderDispatcherTests(unittest.TestCase):
    def test_rerender_uses_source_revision_and_stable_request_identity(self) -> None:
        client = DispatcherClient(DispatcherConnection("http://127.0.0.1:8795", "manager", "test-manager"))
        payload = {"job_id": "new-job", "render_version": 20}
        response = {"created": True, "job": payload}
        with patch.object(client, "_request", return_value=response) as request:
            self.assertEqual(response, client.rerender_job("source job", payload, expected_revision=7, request_id="stable-id"))
        request.assert_called_once_with(
            "POST", "/api/v1/jobs/source%20job/rerender",
            body={"request_id": "stable-id", "expected_revision": 7, "job": payload},
        )

    def test_missing_request_identity_is_rejected_before_network(self) -> None:
        client = DispatcherClient(DispatcherConnection("http://127.0.0.1:8795", "manager", "test-manager"))
        with patch.object(client, "_request") as request:
            with self.assertRaises(ValueError):
                client.rerender_job("source", {}, expected_revision=1, request_id=" ")
        request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
