"""Exercise real Unreal controls and the test-button delegate without changing projects."""

from unittest.mock import patch

import unreal
import initialize_show
import initialize_project_widget
import show_file_server_path


def verify():
    field = unreal.new_object(unreal.EditorUtilityEditableTextBox)
    folder = unreal.new_object(unreal.EditorUtilityEditableTextBox)
    status = unreal.new_object(unreal.TextBlock)
    button = unreal.new_object(unreal.EditorUtilityButton)
    result = {"show_name": "CallbackFixture", "show_folder": "F:/Fixture/defect/callbackfixture", "auto_initialized": True}
    with patch.object(initialize_show, "auto_initialize_if_needed", return_value=result) as automatic:
        initialize_project_widget.initialize(field, status, button, folder)
        assert str(field.get_text()) == "CallbackFixture"
        assert str(folder.get_text()) == result["show_folder"]
        assert str(status.get_text()) == "\u2713 Project auto-initialized"
        automatic.assert_called_once()
    with patch.object(initialize_project_widget, "test_auto_initialize") as reset_and_test:
        button.on_clicked.broadcast()
        reset_and_test.assert_called_once_with(field, status, folder)
    # Construct can repeat on one instance: a click must still invoke one reset.
    with patch.object(initialize_show, "auto_initialize_if_needed", return_value=result):
        initialize_project_widget.initialize(field, status, button, folder)
    with patch.object(initialize_project_widget, "test_auto_initialize") as reset_and_test:
        button.on_clicked.broadcast()
        reset_and_test.assert_called_once_with(field, status, folder)
    with patch.object(show_file_server_path, "run", return_value="true") as save:
        with patch.object(initialize_show, "get_saved_show_file_server_path", return_value="F:/Manual/override"):
            assert initialize_project_widget.save_folder(folder, status)
        save.assert_called_once_with(result["show_folder"])
        assert str(folder.get_text()) == "F:/Manual/override"
    unreal.log("[InitializeProjectCallbacks] PASS: actual Unreal name/folder/status controls, manual Save and one reset per test-button click")


if __name__ == "__main__":
    verify()
