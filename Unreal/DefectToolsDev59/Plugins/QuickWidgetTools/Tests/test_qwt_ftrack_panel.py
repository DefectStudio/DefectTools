"""Publish opens from local state only. No editor, network or credentials required."""

from collections import defaultdict
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


_source = Path(__file__).resolve().parents[1] / "Content" / "Python"
_unreal = Mock(SlateVisibility=SimpleNamespace(VISIBLE=True, COLLAPSED=False))
with patch.object(sys, "path", [str(_source)] + sys.path), patch.dict(
        sys.modules, {"unreal": _unreal, "initialize_show": SimpleNamespace()}):
    import qwt_ftrack_publish as panel


class Control:
    text = ""
    visible = False

    def set_visibility(self, value):
        self.visible = value

    def set_text(self, text):
        self.text = text

    def get_text(self):
        return self.text

    def set_is_enabled(self, enabled):
        self.enabled = enabled

    def set_color_and_opacity(self, color):
        pass


class PublishPanelTests(unittest.TestCase):
    def setUp(self):
        self.controls = defaultdict(Control)
        self.widget = SimpleNamespace(get_editor_property=self.controls.__getitem__)
        self.project = (Path("SyntheticProject"), "Demo")
        self.saved = dict(username="artist@example.invalid", api_key="synthetic-only", project_id="demo-id")
        self.enterContext(patch.object(panel, "_widget", return_value=self.widget))
        self.enterContext(patch.object(panel, "_project", return_value=self.project))
        self.enterContext(patch.object(panel, "_context", None))
        self.enterContext(patch.object(panel, "_pending", None))
        self.load = self.enterContext(patch.object(panel.store, "load", return_value=None))
        self.begin = self.enterContext(patch.object(panel, "_begin"))
        for module, name in ((panel.store, "save"), (panel.store, "forget"), (panel.client, "verify")):
            stub = self.enterContext(patch.object(module, name))
            self.addCleanup(stub.assert_not_called)

    def assert_panel(self, editing):
        self.assertTrue(self.controls["FtrackContainer"].visible)
        self.assertEqual(self.controls["ShowValue"].text, "Demo")
        self.assertEqual(self.controls["LoginForm"].visible, editing)
        self.assertEqual(self.controls["LoginActions"].visible, editing)
        self.assertEqual(self.controls["SavedActions"].visible, not editing)
        self.assertEqual(self.controls["ApiKeyField"].text, "")
        self.assertNotIn(self.saved["api_key"], self.controls["ConnectionStatus"].text)

    def test_construct_before_registration_retries_once(self):
        with patch.object(panel, "_widget", return_value=None):
            panel.on_open()
        self.load.assert_not_called()
        register = _unreal.register_slate_post_tick_callback
        callback, = register.call_args.args
        callback(0.0)
        _unreal.unregister_slate_post_tick_callback.assert_called_with(register.return_value)
        self.assert_panel(True)
        self.begin.assert_not_called()

    def test_first_open_is_ready_for_setup(self):
        panel.on_open()
        self.load.assert_called_once_with(*self.project)
        self.assert_panel(True)
        self.begin.assert_not_called()
        self.assertEqual(panel._context, self.project)
        self.assertTrue(self.controls["TestAndSave"].enabled)

    def test_saved_account_is_visible_but_not_claimed_verified(self):
        self.load.return_value = self.saved
        panel.on_open()
        self.assert_panel(False)
        status = self.controls["ConnectionStatus"]
        self.assertTrue(status.visible)
        self.assertIn("Saved", status.text)
        self.assertIn(self.saved["username"], status.text)
        self.assertNotIn("Connected as", status.text)
        self.begin.assert_not_called()

    def test_unreadable_account_shows_recovery(self):
        self.load.side_effect = panel.store.StorageError("Cannot unlock saved account.")
        panel.on_open()
        self.assert_panel(False)
        self.assertTrue(self.controls["ConnectionStatus"].visible)
        self.assertIn("Cannot unlock", self.controls["ConnectionStatus"].text)
        self.begin.assert_not_called()

    def test_cancel_discards_edits_and_keeps_panel_open(self):
        for saved in (self.saved, None):
            with self.subTest(has_save=bool(saved)):
                self.load.return_value = saved
                panel.on_open()
                if saved:
                    panel.change_account()
                self.controls["UsernameField"].set_text("replacement")
                self.controls["ApiKeyField"].set_text("discard me")
                panel.cancel()
                self.assert_panel(saved is None)
                self.assertEqual(self.controls["UsernameField"].text, "")
                if saved:
                    self.assertIn(saved["username"], self.controls["ConnectionStatus"].text)
        self.begin.assert_not_called()

    def test_initialize_explicitly_rechecks_saved_account(self):
        self.load.return_value = self.saved
        panel.on_open()
        self.begin.assert_not_called()
        panel.initialize()
        self.begin.assert_called_once_with(self.widget, self.saved["username"],
                                           self.saved["api_key"], self.saved["project_id"])
