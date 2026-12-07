from __future__ import annotations

from dataclasses import replace
from io import BytesIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from portable_pipe_tools.apps.farm_render_manager_app import FarmRenderManagerApp
from portable_pipe_tools.render_farm.cloud_dispatch import (
    DispatcherClient,
    DispatcherConnection,
    DispatcherError,
)
from portable_pipe_tools.render_farm.manager_settings import save_auto_refresh_enabled
from portable_pipe_tools.render_farm.workers import WorkerRecord


APP_MODULE = "portable_pipe_tools.apps.farm_render_manager_app."
DISPATCH_MODULE = "portable_pipe_tools.render_farm.cloud_dispatch."


def worker(name: str, *, stale: bool) -> WorkerRecord:
    farm_root = Path(tempfile.gettempdir()) / "stale-worker-fixtures" / "show" / "renderFarm"
    return WorkerRecord(
        project="show",
        farm_root=farm_root,
        status_file=farm_root / "Workers" / f"{name}_STATUS.json",
        stop_file=farm_root / "Workers" / f"{name}_STOP.json",
        worker_name=name,
        machine_name=name,
        session_id="",
        status="waiting",
        started_utc="2026-12-01T00:00:00Z",
        last_heartbeat_utc="2026-12-01T01:00:00Z",
        heartbeat_age_seconds=600 if stale else 10,
        stale=stale,
        stop_requested=False,
        current_job_id="",
        shot_name="",
        render_version="",
        render_setting="",
        worker_git_branch="",
        worker_git_commit="",
        process_id=None,
        raw_data={"control_source": "cloud"},
    )


class StaleWorkerClientTests(unittest.TestCase):
    def test_delete_encodes_worker_id_and_sends_selected_checkin(self) -> None:
        client = DispatcherClient(
            DispatcherConnection("https://dispatcher.example.test", "manager", "test-token")
        )
        with patch(
            DISPATCH_MODULE + "urlopen", return_value=BytesIO(b'{"ok": true, "removed": true}')
        ) as transport:
            result = client.remove_stale_worker(
                "OLD/WORKER #1", expected_last_seen_at="2026-12-01T01:00:00Z"
            )

        request = transport.call_args.args[0]
        self.assertEqual("DELETE", request.method)
        self.assertEqual(
            "https://dispatcher.example.test/api/v1/workers/OLD%2FWORKER%20%231",
            request.full_url,
        )
        self.assertEqual(
            {"expected_last_seen_at": "2026-12-01T01:00:00Z"}, json.loads(request.data)
        )
        self.assertTrue(result["removed"])


class StaleWorkerMenuTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        settings = Path(temporary.name) / "manager.json"
        save_auto_refresh_enabled(False, settings)
        with patch(APP_MODULE + "load_dispatcher_connection", return_value=None):
            self.app = FarmRenderManagerApp(settings_path=settings, prompt_on_startup=False)
        self.addCleanup(self.app._on_close)
        self.app.root.withdraw()
        self.app.dispatcher_client = Mock()
        self.old_worker = worker("OLD-WORKER", stale=True)
        self.live_worker = worker("LIVE-WORKER", stale=False)
        self.app.all_workers = [self.old_worker, self.live_worker]
        self.app._toggle_list_view()
        self.app.worker_context_menu.tk_popup = Mock()
        self.app.worker_context_menu.grab_release = Mock()

    def row_for(self, name: str) -> str:
        return next(
            row for row, record in self.app._workers_by_item.items()
            if record.worker_name == name
        )

    def open_menu_for(self, name: str) -> None:
        # Keep the real Treeview selection and menu state, without opening a
        # blocking native popup during the test run.
        row = self.row_for(name)
        with patch.object(self.app.worker_tree, "identify_row", return_value=row):
            result = self.app._show_worker_context_menu(
                SimpleNamespace(y=30, x_root=0, y_root=0)
            )
        self.assertEqual("break", result)
        self.assertEqual((row,), self.app.worker_tree.selection())

    def test_right_click_removes_target_updates_counts_and_allows_return(self) -> None:
        app = self.app
        app.worker_tree.selection_set(self.row_for("LIVE-WORKER"))
        self.open_menu_for("OLD-WORKER")
        self.assertEqual(
            "Remove Stale Worker",
            app.worker_context_menu.entrycget(app._remove_worker_menu_index, "label"),
        )
        self.assertEqual(
            "normal", str(app.worker_context_menu.entrycget(app._remove_worker_menu_index, "state"))
        )

        app.worker_context_menu.invoke(app._remove_worker_menu_index)

        app.dispatcher_client.remove_stale_worker.assert_called_once_with(
            "OLD-WORKER", expected_last_seen_at=self.old_worker.last_heartbeat_utc
        )
        self.assertEqual(["LIVE-WORKER"], [record.worker_name for record in app.all_workers])
        self.assertEqual(["LIVE-WORKER"], [record.worker_name for record in app._workers_by_item.values()])
        self.assertIn("Workers: 1", app.summary_var.get())
        self.assertIn("Stale: 0", app.summary_var.get())
        self.assertEqual("Worker Details - No Worker Selected", app.details_title_var.get())
        self.assertEqual("0 properties", app.detail_count_var.get())
        self.assertEqual("", app.log_text.get("1.0", "end-1c"))

        # A snapshot requested before DELETE must not restore the same ghost.
        app.all_workers = [self.old_worker, self.live_worker]
        app._apply_project_filter()
        self.assertEqual(["LIVE-WORKER"], [record.worker_name for record in app._workers_by_item.values()])
        self.assertIn("Workers: 1", app.summary_var.get())

        returned_worker = replace(
            self.old_worker,
            last_heartbeat_utc="2026-12-06T01:00:00Z",
            heartbeat_age_seconds=0,
            stale=False,
        )
        app.all_workers = [returned_worker, self.live_worker]
        app._apply_project_filter()
        self.assertEqual(2, len(app.worker_tree.get_children()))
        self.assertIn("OLD-WORKER", [record.worker_name for record in app._workers_by_item.values()])
        self.assertIn("Online: 2", app.summary_var.get())

    def test_active_readonly_and_filesystem_workers_cannot_be_removed(self) -> None:
        app = self.app
        dispatcher = app.dispatcher_client
        for selected, writable in (
            (self.live_worker, True),
            (self.old_worker, False),
            (replace(self.old_worker, raw_data={"control_source": "filesystem"}), True),
        ):
            with self.subTest(stale=selected.stale, writable=writable, source=selected.raw_data):
                app.dispatcher_client = dispatcher if writable else None
                app.all_workers = [selected]
                app._apply_project_filter()
                self.open_menu_for(selected.worker_name)
                self.assertEqual(
                    "disabled",
                    str(app.worker_context_menu.entrycget(app._remove_worker_menu_index, "state")),
                )
                app._remove_selected_stale_worker()
                self.assertEqual(1, len(app.worker_tree.get_children()))
        dispatcher.remove_stale_worker.assert_not_called()

    def test_server_rejection_preserves_worker_and_reports_reason(self) -> None:
        app = self.app
        app.dispatcher_client.remove_stale_worker.side_effect = DispatcherError(
            "The worker has checked in again. Refresh the worker list.",
            status=409,
            code="worker_state_changed",
        )
        self.open_menu_for("OLD-WORKER")
        with patch(APP_MODULE + "messagebox.showerror") as showerror:
            app.worker_context_menu.invoke(app._remove_worker_menu_index)

        self.assertEqual(2, len(app.worker_tree.get_children()))
        self.assertEqual([self.old_worker, self.live_worker], app.all_workers)
        self.assertIn("Worker Details - OLD-WORKER", app.details_title_var.get())
        self.assertIn("checked in again", showerror.call_args.args[1])
        self.assertIn("Could not remove OLD-WORKER", app.status_var.get())
        app._apply_project_filter()
        self.assertEqual(2, len(app.worker_tree.get_children()))


if __name__ == "__main__":
    unittest.main()
