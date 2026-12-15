"""Exercise the saved Blueprint test-button click without changing project data."""

from pathlib import Path
import runpy
from unittest.mock import patch

import unreal
import initialize_show
import initialize_project_widget


def verify():
    setup = runpy.run_path(str(Path(__file__).with_name("apply_initialize_project_auto_setup.py")))
    setup["verify"]()
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if world is None:
        world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    widget_class = unreal.load_class(None, setup["ASSET_PATH"] + ".WBP_00_InitializeProject_C")
    factory_class = unreal.load_class(None, "/Script/UMG.WidgetBlueprintLibrary")
    factory = unreal.get_default_object(factory_class)
    result = {
        "show_name": "CallbackFixture",
        "show_folder": "F:/Fixture/defect/callbackfixture",
        "auto_initialized": True,
        "initialized_now": True,
    }
    with (
        patch("importlib.reload", side_effect=lambda module: module),
        patch.object(initialize_show, "clear_initialization_state_for_test") as reset,
        patch.object(initialize_show, "auto_initialize_if_needed") as automatic,
        patch.object(initialize_show, "get_initialization_state", return_value={"show_name": "CallbackFixture"}),
        patch.object(initialize_project_widget, "_notify_result") as notify,
        patch.object(unreal, "log_error"),
    ):
        automatic.return_value = result
        widget = factory.call_method("Create", args=(world, widget_class, None))
        if widget is None:
            raise AssertionError("Could not instantiate the Initialize Project Blueprint")
        field = widget.find_child_widget_by_name("ShowName")
        folder = widget.find_child_widget_by_name("ShowFolderTextBox")
        status = widget.find_child_widget_by_name("AutoInitializeStatus")
        button = widget.find_child_widget_by_name("TestAutoInitializeButton")
        assert all((field, folder, status, button))

        def initialize_blank_name(name):
            assert name == "" and str(folder.get_text()) == ""
            return result

        automatic.side_effect = initialize_blank_name
        for _ in range(2):
            field.set_text("PreviousName")
            folder.set_text("F:/Fixture/previous")
            reset.reset_mock()
            automatic.reset_mock()
            notify.reset_mock()
            button.on_clicked.broadcast()
            reset.assert_called_once_with()
            automatic.assert_called_once_with("")
            notify.assert_called_once_with(True, "Project auto-initialized", "Show: CallbackFixture")
            assert str(field.get_text()) == result["show_name"]
            assert str(folder.get_text()) == result["show_folder"]
            assert str(status.get_text()) == "\u2713 Project auto-initialized"

        reset.reset_mock()
        automatic.reset_mock()
        notify.reset_mock()
        automatic.side_effect = RuntimeError("Fixture automatic failure")
        button.on_clicked.broadcast()
        reset.assert_called_once_with()
        automatic.assert_called_once_with("")
        notify.assert_called_once_with(False, "Project auto-initialization failed", "Fixture automatic failure")

        field.set_text("PreservedName")
        folder.set_text("F:/Fixture/preserved")
        reset.reset_mock()
        automatic.reset_mock()
        notify.reset_mock()
        reset.side_effect = OSError("Fixture reset failure")
        button.on_clicked.broadcast()
        reset.assert_called_once_with()
        automatic.assert_not_called()
        notify.assert_called_once_with(False, "Initialization test could not start", "Fixture reset failure")
        assert str(field.get_text()) == "PreservedName"
        assert str(folder.get_text()) == "F:/Fixture/preserved"
    unreal.log("[InitializeProjectCallbacks] PASS: saved Blueprint OnClicked executes one Python reset per click; success/failure and preserved fields verified")


if __name__ == "__main__":
    verify()
