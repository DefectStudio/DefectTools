from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "Content" / "Python" / "sequence_fps_retimer_ui.py"
SETUP_PATH = SCRIPT_PATH.with_name("sequence_fps_retimer_widget_setup.py")


class TextControl:
    def __init__(self, text=""):
        self.text = text

    def get_text(self):
        return self.text

    def set_text(self, text):
        self.text = str(text)


class ClickDelegate:
    def __init__(self):
        self.callbacks = []

    def add_callable(self, callback):
        self.callbacks.append(callback)

    def remove_callable(self, callback):
        if callback in self.callbacks:
            self.callbacks.remove(callback)

    def click(self):
        for callback in list(self.callbacks):
            callback()


class Widget:
    def __init__(self, fps="24", pivot="0", object_path="/Temp/AnimTools_0"):
        self.object_path = object_path
        self.controls = {
            "FramePivotPoint": TextControl(pivot),
            "TargetFPS": TextControl(fps),
            "ConvertFPSButton": SimpleNamespace(on_clicked=ClickDelegate()),
            "SequenceFPSStatus": TextControl(),
        }

    def get_path_name(self):
        return self.object_path

    def get_editor_property(self, name):
        return self.controls[name]


class GraphPin:
    def __init__(self, owner, valid=True):
        self.owner = owner
        self.valid = valid
        self.links = []

    def is_valid(self):
        return self.valid

    def list_connected_pins(self):
        return self.links

    def get_owning_node(self):
        return self.owner

    def try_create_connection(self, other):
        self.links.append(other)
        other.links.append(self)
        return True


class GraphNode:
    def __init__(self, name, then_valid=True):
        self.name = name
        self.then = GraphPin(self, valid=then_valid)
        self.execute = GraphPin(self)

    def get_path_name(self):
        return self.name

    def find_then_pin(self):
        return self.then

    def find_execute_pin(self):
        return self.execute


class SequenceFPSTimerWidgetTests(unittest.TestCase):
    def setUp(self):
        self.unreal = ModuleType("unreal")
        self.unreal.log = lambda _message: None
        self.unreal.log_warning = lambda _message: None
        self.objects = {}
        self.unreal.find_object = lambda _outer, path: self.objects.get(path)
        self.core = ModuleType("sequence_fps_retimer")
        self.calls = []
        self.core.run = lambda fps, pivot: self.calls.append((fps, pivot)) or "Converted. Use Undo to revert."
        patcher = patch.dict(sys.modules, {"unreal": self.unreal, "sequence_fps_retimer": self.core})
        patcher.start()
        self.addCleanup(patcher.stop)
        spec = importlib.util.spec_from_file_location("sequence_fps_retimer_ui_under_test", SCRIPT_PATH)
        self.ui = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.ui)
        spec = importlib.util.spec_from_file_location("sequence_fps_retimer_setup_under_test", SETUP_PATH)
        self.setup = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.setup)

    def test_initializer_appends_to_empty_construct(self):
        construct = GraphNode("Construct")
        initializer = GraphNode("Initialize")
        self.setup._append_initializer(construct, initializer)
        self.assertEqual([initializer.execute], construct.then.links)

    def test_initializer_preserves_existing_construct_chain(self):
        construct = GraphNode("Construct")
        first = GraphNode("UserInitialization1")
        second = GraphNode("UserInitialization2")
        initializer = GraphNode("RetimerInitialize")
        construct.then.try_create_connection(first.execute)
        first.then.try_create_connection(second.execute)
        self.setup._append_initializer(construct, initializer)
        self.assertEqual([first.execute], construct.then.links)
        self.assertEqual([second.execute], first.then.links)
        self.assertEqual([initializer.execute], second.then.links)

    def test_initializer_append_is_repeatable(self):
        construct = GraphNode("Construct")
        initializer = GraphNode("Initialize")
        self.setup._append_initializer(construct, initializer)
        self.setup._append_initializer(construct, initializer)
        self.assertEqual([initializer.execute], construct.then.links)

    def test_initializer_refuses_branch_without_changing_user_links(self):
        construct = GraphNode("Construct")
        first = GraphNode("FirstBranch")
        second = GraphNode("SecondBranch")
        initializer = GraphNode("Initialize")
        construct.then.try_create_connection(first.execute)
        construct.then.try_create_connection(second.execute)
        with self.assertRaisesRegex(RuntimeError, "branching"):
            self.setup._append_initializer(construct, initializer)
        self.assertEqual([first.execute, second.execute], construct.then.links)
        self.assertEqual([], initializer.execute.links)

    def test_initializer_refuses_cycle_without_changing_user_links(self):
        construct = GraphNode("Construct")
        first = GraphNode("First")
        initializer = GraphNode("Initialize")
        construct.then.try_create_connection(first.execute)
        first.then.try_create_connection(construct.execute)
        with self.assertRaisesRegex(RuntimeError, "cycle"):
            self.setup._append_initializer(construct, initializer)
        self.assertEqual([first.execute], construct.then.links)
        self.assertEqual([construct.execute], first.then.links)
        self.assertEqual([], initializer.execute.links)

    def test_initialize_script_passes_path_resolved_widget_and_reloads_modules(self):
        widget = Widget()
        self.objects[widget.get_path_name()] = widget
        ui = ModuleType("sequence_fps_retimer_ui")
        events = []
        ui.initialize = lambda instance: events.append(instance)
        with patch.dict(sys.modules, {"sequence_fps_retimer_ui": ui}):
            with patch.object(importlib, "reload", side_effect=lambda module: events.append(module.__name__) or module):
                exec(self.setup.INITIALIZE_SCRIPT, {"widget_path": widget.get_path_name()})
        self.assertEqual(["sequence_fps_retimer", "sequence_fps_retimer_ui", widget], events)

    def test_convert_passes_default_controls_to_core(self):
        widget = Widget()
        result = self.ui.convert_fps(widget)
        self.assertEqual([("24", "0")], self.calls)
        self.assertEqual(result, widget.controls["SequenceFPSStatus"].text)
        self.assertFalse(self.ui._BUSY)

    def test_rational_fps_and_negative_fractional_pivot_preserve_precision(self):
        result = self.ui.convert_fps(Widget(fps=" 24000/1001 ", pivot=" -3/2 "))
        self.assertEqual([("24000/1001", "-3/2")], self.calls)
        self.assertIn("Converted", result)

    def test_invalid_target_fps_never_calls_core(self):
        for value in ("", "0", "-24", "nan", "inf", "1/0", "twenty-four"):
            with self.subTest(value=value):
                result = self.ui.convert_fps(Widget(fps=value))
                self.assertIn("FPS conversion failed", result)
        self.assertEqual([], self.calls)

    def test_invalid_pivot_never_calls_core(self):
        result = self.ui.convert_fps(Widget(pivot="frame one"))
        self.assertIn("Frame Pivot Point", result)
        self.assertEqual([], self.calls)

    def test_core_failure_clears_busy_and_updates_status(self):
        def fail(_fps, _pivot):
            raise RuntimeError("Open a sequence first")

        self.core.run = fail
        result = self.ui.convert_fps(Widget())
        self.assertEqual("FPS conversion failed: Open a sequence first", result)
        self.assertFalse(self.ui._BUSY)

    def test_busy_rejects_reentrant_conversion(self):
        self.ui._BUSY = True
        result = self.ui.convert_fps(Widget())
        self.assertIn("already running", result)
        self.assertEqual([], self.calls)

    def test_initialize_replaces_previous_binding(self):
        widget = Widget()
        self.objects[widget.get_path_name()] = widget
        self.ui.initialize(widget)
        self.ui.initialize(widget)
        delegate = widget.controls["ConvertFPSButton"].on_clicked
        self.assertEqual(1, len(delegate.callbacks))
        delegate.click()
        self.assertEqual([("24", "0")], self.calls)

    def test_callback_uses_its_own_widget_instance(self):
        first = Widget(fps="24", object_path="/Temp/AnimTools_0")
        second = Widget(fps="25", object_path="/Temp/AnimTools_1")
        for widget in (first, second):
            self.objects[widget.get_path_name()] = widget
            self.ui.initialize(widget)
        first.controls["ConvertFPSButton"].on_clicked.click()
        second.controls["ConvertFPSButton"].on_clicked.click()
        self.assertEqual([("24", "0"), ("25", "0")], self.calls)

    def test_closed_widget_callback_does_not_convert(self):
        widget = Widget()
        self.objects[widget.get_path_name()] = widget
        self.ui.initialize(widget)
        del self.objects[widget.get_path_name()]
        widget.controls["ConvertFPSButton"].on_clicked.click()
        self.assertEqual([], self.calls)
        self.assertNotIn(widget.get_path_name(), self.ui._CONVERT_BINDINGS)

    def test_garbage_collected_widget_bindings_are_pruned(self):
        first = Widget(object_path="/Temp/AnimTools_0")
        self.objects[first.get_path_name()] = first
        self.ui.initialize(first)
        del self.objects[first.get_path_name()]
        second = Widget(object_path="/Temp/AnimTools_1")
        self.objects[second.get_path_name()] = second
        self.ui.initialize(second)
        self.assertEqual({second.get_path_name()}, set(self.ui._CONVERT_BINDINGS))


if __name__ == "__main__":
    unittest.main()
