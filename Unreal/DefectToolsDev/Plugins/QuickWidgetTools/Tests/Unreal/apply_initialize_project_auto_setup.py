"""Apply and verify the Initialize Project name/status widget wiring in Unreal."""

import unreal


ASSET_PATH = "/QuickWidgetTools/EditorWidgets/WBP_00_InitializeProject"
STATUS_NAME = "AutoInitializeStatus"
TEST_BUTTON_NAME = "TestAutoInitializeButton"


def _script(callback, output=False):
    arguments = {
        "initialize": "name_field, status_text, test_button, show_folder_field",
        "submit": "name_field, status_text, show_folder_field",
        "save_folder": "show_folder_field, status_text",
    }[callback]
    call = f"initialize_project_widget.{callback}({arguments})"
    statement = f"success = 'true' if {call} else ''" if callback == "save_folder" else call
    code = (
        "import importlib\n"
        "import initialize_show\n"
        "import initialize_project_widget\n"
        "importlib.reload(initialize_show)\n"
        "importlib.reload(initialize_project_widget)\n"
        f"{statement}\n"
    )
    if output:
        code += "show_name = str(name_field.get_text())\n"
    return code


def _connect(source, target):
    if not source.try_create_connection(target):
        raise RuntimeError("Could not connect Initialize Project widget controls")


def apply():
    asset = unreal.load_asset(ASSET_PATH)
    if not asset:
        raise RuntimeError("Initialize Project widget is missing")
    asset.modify()
    tree = unreal.load_object(None, asset.get_path_name() + ":WidgetTree")
    tree.modify()
    prefix = tree.get_path_name() + "."
    name_field = unreal.find_object(None, prefix + "ShowName")
    if not name_field:
        raise RuntimeError("ShowName edit control is missing")
    name_field.modify()
    name_field.set_text("")
    name_field.set_hint_text("Project name")
    folder_field = unreal.find_object(None, prefix + "ShowFolderTextBox")
    if not folder_field:
        raise RuntimeError("ShowFolderTextBox edit control is missing")
    folder_field.modify()
    folder_field.set_text("")
    folder_field.set_hint_text("Show folder")

    status = unreal.find_object(None, prefix + STATUS_NAME)
    if not status:
        status = unreal.EditorUtilityLibrary.add_source_widget(
            asset, unreal.TextBlock, STATUS_NAME, "GridPanel_0"
        )
        if not status:
            raise RuntimeError("Could not add initialization status")
        widget_type = unreal.BlueprintEditorLibrary.get_object_reference_type(unreal.TextBlock)
        if not unreal.BlueprintEditorLibrary.add_member_variable(asset, STATUS_NAME, widget_type):
            raise RuntimeError("Could not expose initialization status to Blueprint")
    status.modify()
    status.set_text("")
    status.set_visibility(unreal.SlateVisibility.COLLAPSED)
    font = status.get_editor_property("font")
    font.set_editor_property("size", 12)
    status.set_editor_property("font", font)
    slot = status.get_editor_property("slot")
    slot.set_row(1)
    slot.set_column(2)
    slot.set_padding(unreal.Margin(left=8.0, top=0.0, right=8.0, bottom=0.0))
    slot.set_horizontal_alignment(unreal.HorizontalAlignment.H_ALIGN_LEFT)
    slot.set_vertical_alignment(unreal.VerticalAlignment.V_ALIGN_CENTER)

    test_button = unreal.find_object(None, prefix + TEST_BUTTON_NAME)
    if not test_button:
        test_button = unreal.EditorUtilityLibrary.add_source_widget(
            asset, unreal.EditorUtilityButton, TEST_BUTTON_NAME, "GridPanel_0"
        )
        if not test_button:
            raise RuntimeError("Could not add automatic initialization test button")
        button_type = unreal.BlueprintEditorLibrary.get_object_reference_type(unreal.EditorUtilityButton)
        if not unreal.BlueprintEditorLibrary.add_member_variable(asset, TEST_BUTTON_NAME, button_type):
            raise RuntimeError("Could not expose the initialization test button")
        label = unreal.EditorUtilityLibrary.add_source_widget(
            asset, unreal.TextBlock, "TestAutoInitializeLabel", TEST_BUTTON_NAME
        )
        label.set_text("Test Auto Initialization")
        font = label.get_editor_property("font")
        font.set_editor_property("size", 12)
        label.set_editor_property("font", font)
    test_button.modify()
    test_button.set_tool_tip_text(
        "Clear the saved show name, show folder and initialization status, then test automatic "
        "initialization. Existing project folders and assets are kept."
    )
    test_slot = test_button.get_editor_property("slot")
    test_slot.set_row(2)
    test_slot.set_column(1)
    test_slot.set_column_span(2)
    test_slot.set_padding(unreal.Margin(left=8.0, top=2.0, right=8.0, bottom=2.0))

    if not unreal.BlueprintEditorLibrary.compile_blueprint(asset):
        raise RuntimeError("Could not compile initialization status variable")
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(asset, "EventGraph")
    nodes = {node.get_name(): node for node in graph.list_all_nodes()}
    name_getter = nodes["K2Node_VariableGet_0"]
    folder_getter = nodes["K2Node_VariableGet_2"]
    status_getter = next(
        (node for node in nodes.values()
         if node.get_class().get_name() == "K2Node_VariableGet"
         and any(str(pin.get_pin_name()) == STATUS_NAME for pin in node.list_output_pins())),
        None,
    )
    if status_getter is None:
        status_getter = graph.add_get_member_variable_node(STATUS_NAME)
        status_getter.set_node_pos(unreal.IntPoint(-300, 900))
    test_getter = next(
        (node for node in nodes.values()
         if node.get_class().get_name() == "K2Node_VariableGet"
         and any(str(pin.get_pin_name()) == TEST_BUTTON_NAME for pin in node.list_output_pins())),
        None,
    )
    if test_getter is None:
        test_getter = graph.add_get_member_variable_node(TEST_BUTTON_NAME)
        test_getter.set_node_pos(unreal.IntPoint(-300, 1100))

    for node_name, callback, output in (
        ("K2Node_ExecutePythonScript_3", "initialize", True),
        ("K2Node_ExecutePythonScript_0", "submit", False),
        ("K2Node_ExecutePythonScript_1", "save_folder", False),
    ):
        node = nodes[node_name]
        node.modify()
        for old_input in node.get_editor_property("inputs"):
            node.find_input_pin(old_input).break_pin_links()
        inputs = ["status_text", "show_folder_field"]
        if callback != "save_folder":
            inputs.insert(0, "name_field")
        if output:
            inputs.append("test_button")
        node.set_editor_property("inputs", inputs)
        if not node.find_input_pin("PythonScript").set_pin_value(_script(callback, output)):
            raise RuntimeError("Could not update initialization widget Python callback")
        if callback != "save_folder":
            _connect(name_getter.find_output_pin("ShowName"), node.find_input_pin("name_field"))
        _connect(status_getter.find_output_pin(STATUS_NAME), node.find_input_pin("status_text"))
        _connect(folder_getter.find_output_pin("ShowFolderTextBox"), node.find_input_pin("show_folder_field"))
        if output:
            _connect(test_getter.find_output_pin(TEST_BUTTON_NAME), node.find_input_pin("test_button"))

    if not unreal.BlueprintEditorLibrary.compile_blueprint(asset):
        raise RuntimeError("Initialize Project widget failed compilation")
    if graph.list_nodes_with_errors():
        raise RuntimeError("Initialize Project widget has graph errors")
    verify()
    if not unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save Initialize Project widget")
    unreal.log("[InitializeProjectAutoSetup] PASS: automatic name/folder setup, manual Submit/Save, status and test button saved")


def verify():
    asset = unreal.load_asset(ASSET_PATH)
    tree = unreal.load_object(None, asset.get_path_name() + ":WidgetTree")
    prefix = tree.get_path_name() + "."
    for name in ("ShowName", "ShowNameButton", "ButtonSubmit", "ShowFolderTextBox", "SaveOutputFolderButton", STATUS_NAME, TEST_BUTTON_NAME):
        if not unreal.find_object(None, prefix + name):
            raise AssertionError("Missing widget control: " + name)
    status = unreal.find_object(None, prefix + STATUS_NAME)
    slot = status.get_editor_property("slot")
    assert slot.get_editor_property("row") == 1
    assert slot.get_editor_property("column") == 2
    test_slot = unreal.find_object(None, prefix + TEST_BUTTON_NAME).get_editor_property("slot")
    assert test_slot.get_editor_property("row") == 2
    assert test_slot.get_editor_property("column") == 1
    graph = unreal.BlueprintGraphEditor.get_graph_editor_by_name(asset, "EventGraph")
    nodes = {node.get_name(): node for node in graph.list_all_nodes()}
    for node_name, callback in (("K2Node_ExecutePythonScript_3", "initialize"), ("K2Node_ExecutePythonScript_0", "submit"), ("K2Node_ExecutePythonScript_1", "save_folder")):
        node = nodes[node_name]
        assert f"initialize_project_widget.{callback}" in node.find_input_pin("PythonScript").get_pin_value()
        assert node.find_execute_pin().list_connected_pins(), "Callback has no execution trigger"
        inputs = ["status_text", "show_folder_field"] + (["name_field"] if callback != "save_folder" else [])
        for pin_name in inputs:
            assert node.find_input_pin(pin_name).list_connected_pins(), "Missing control input: " + pin_name
    assert nodes["K2Node_ExecutePythonScript_3"].find_input_pin("test_button").list_connected_pins()
    assert not graph.list_nodes_with_errors()


if __name__ == "__main__":
    apply()
