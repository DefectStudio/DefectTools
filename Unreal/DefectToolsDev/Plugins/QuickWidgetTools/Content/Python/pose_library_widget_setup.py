"""Offline authoring of the Python-only pose-library panel.

Artists use the saved panel. No installation, DLL change or asset authoring runs
when the panel opens. The authoring process uses the existing UMGToolSet helpers.
"""
from __future__ import annotations
import json
import unreal

ASSET_PATH = '/QuickWidgetTools/Misc/PoseLibrary/WBP_Pose_Library'
MODULE = 'pose_library'
NATIVE_TAG = 'QuickWidgetTools.PoseLibrary.NativeButtons'
TILE_COUNT = 9
BUTTONS = (
    ('PLRootApply', 'Use Library Folder', 'set_library_root'),
    ('PLHands', 'Hands', 'choose_hands'), ('PLFaces', 'Faces', 'choose_faces'),
    ('PLBody', 'Body', 'choose_body'), ('PLRefresh', 'Refresh', 'refresh'),
    ('PLPrevious', 'Previous', 'previous_page'), ('PLNext', 'Next', 'next_page'),
    ('PLPreview', 'Preview', 'preview'), ('PLCancel', 'Cancel Preview', 'cancel_preview'),
    ('PLApplyPose', 'Apply Pose', 'apply_pose'), ('PLApplyKey', 'Apply & Key', 'apply_and_key'),
    ('PLInsert', 'Insert', 'choose_insert'), ('PLMerge', 'Merge', 'choose_merge'),
    ('PLReplace', 'Replace', 'choose_replace'),
    ('PLApplyAnimation', 'Apply Animation', 'apply_animation'),
    ('PLRetake', 'Retake Thumbnail', 'retake_thumbnail'),
    ('PLSave', 'Save New Item', 'save_item'),
) + tuple(('PLTile' + str(i), '', 'select_tile_' + str(i)) for i in range(TILE_COUNT))
VARIABLES = {'PLProject', 'PLLibraryRoot', 'PLSearch', 'PLTypeFilter', 'PLRig',
             'PLSelected', 'PLCompatibility', 'PLStrength', 'PLStrengthText',
             'PLName', 'PLKind', 'PLSelectedOnly', 'PLStart', 'PLEnd', 'PLPage',
             'PLStatus', 'PLRangeRow'}
VARIABLES.update(name for name, _, _ in BUTTONS)
VARIABLES.update('PLTileImage' + str(i) for i in range(TILE_COUNT))
VARIABLES.update('PLTileLabel' + str(i) for i in range(TILE_COUNT))


def _helpers():
    import world_space_motion_widget_setup as widgets
    return widgets


def _add(bp, cls, name, parent, variable=False):
    widgets = _helpers()
    obj = widgets._add(bp, cls, name, parent)
    if variable or name in VARIABLES:
        widgets._variable(obj)
    return obj


def _text(bp, name, parent, text, size=11):
    return _helpers()._text(bp, name, parent, text, size, name in VARIABLES)


def _button(bp, name, parent, text, hint=''):
    return _helpers()._button(bp, name, parent, text, hint)


def _edit(bp, name, parent, hint):
    return _helpers()._edit(bp, name, parent, hint)


def _combo(bp, name, parent, options):
    widget = _add(bp, unreal.ComboBoxString, name, parent, True)
    widget.clear_options()
    for text in options:
        widget.add_option(text)
    if options:
        widget.set_selected_option(options[0])
    _helpers()._pad(widget, top=3, bottom=5)
    return widget


def _size(bp, name, parent, width=None, height=None):
    widget = _add(bp, unreal.SizeBox, name, parent)
    if width is not None:
        widget.set_width_override(width)
    if height is not None:
        widget.set_height_override(height)
    return widget


def _layout(bp):
    widgets = _helpers()
    root = None
    for name in ('PLRootBox', 'CanvasPanel_0', 'CanvasPanel'):
        candidate = widgets._find(bp, name)
        if candidate is not None and candidate.get_parent() is None:
            root = candidate
            break
    if root is None:
        root = widgets._add(bp, unreal.SizeBox, 'PLRootBox')
    if isinstance(root, unreal.CanvasPanel):
        box = _size(bp, 'PLCanvasBox', root.get_name(), 1120, 730)
        slot = box.get_editor_property('slot')
        slot.set_position(unreal.Vector2D(8, 8))
        slot.set_size(unreal.Vector2D(1120, 730))
    elif isinstance(root, unreal.SizeBox):
        box = root
        box.set_width_override(1120)
        box.set_height_override(730)
    else:
        raise RuntimeError('The existing Pose Library root was retained because its layout is unexpected.')
    scroll = _add(bp, unreal.ScrollBox, 'PLWholeScroll', box.get_name())
    outer = _add(bp, unreal.VerticalBox, 'PLRoot', scroll.get_name())
    _text(bp, 'PLTitle', outer.get_name(), 'Anim Pose Library', 17)
    body = _add(bp, unreal.HorizontalBox, 'PLBrowser', outer.get_name())
    # Left: explicit project-owned root and category navigation.
    left_box = _size(bp, 'PLLeftSize', body.get_name(), 175)
    left = _add(bp, unreal.VerticalBox, 'PLLeft', left_box.get_name())
    _text(bp, 'PLProjectsTitle', left.get_name(), 'Shows / Projects', 13)
    _text(bp, 'PLProject', left.get_name(), '', 11)
    _text(bp, 'PLRootCaption', left.get_name(), 'Shared library folder', 10)
    _edit(bp, 'PLLibraryRoot', left.get_name(), '/Game/PoseLibrary')
    _button(bp, 'PLRootApply', left.get_name(), 'Use Library Folder')
    widgets._separator(bp, 'PLCategoryLine', left.get_name())
    for name, label in [('PLHands', 'Hands'), ('PLFaces', 'Faces'), ('PLBody', 'Body')]:
        _button(bp, name, left.get_name(), label)
    _button(bp, 'PLRefresh', left.get_name(), 'Refresh')
    _text(bp, 'PLSharedHint', left.get_name(), 'Poses, clips and their thumbnail textures are project assets. Share them together through Anchorpoint.', 10)
    left_box.get_editor_property('slot').set_padding(unreal.Margin(4, 0, 12, 0))
    # Center: searchable paginated image browser, nine items per page.
    center_box = _size(bp, 'PLCenterSize', body.get_name(), 555)
    center = _add(bp, unreal.VerticalBox, 'PLCenter', center_box.get_name())
    _edit(bp, 'PLSearch', center.get_name(), 'Search saved poses and clips')
    _combo(bp, 'PLTypeFilter', center.get_name(), ['All items', 'Poses', 'Animation'])
    grid = _add(bp, unreal.GridPanel, 'PLTiles', center.get_name())
    for i in range(TILE_COUNT):
        tile_box = _size(bp, 'PLTileSize' + str(i), grid.get_name(), 175, 160)
        slot = tile_box.get_editor_property('slot')
        slot.set_row(i // 3)
        slot.set_column(i % 3)
        slot.set_padding(unreal.Margin(3, 3, 3, 3))
        button = _add(bp, unreal.EditorUtilityButton, 'PLTile' + str(i), tile_box.get_name(), True)
        widgets._grey_button(button)
        tile = _add(bp, unreal.VerticalBox, 'PLTileContents' + str(i), button.get_name())
        image_box = _size(bp, 'PLTileImageSize' + str(i), tile.get_name(), 155, 112)
        _add(bp, unreal.Image, 'PLTileImage' + str(i), image_box.get_name(), True)
        _text(bp, 'PLTileLabel' + str(i), tile.get_name(), '', 10)
    pages = _add(bp, unreal.HorizontalBox, 'PLPages', center.get_name())
    _button(bp, 'PLPrevious', pages.get_name(), 'Previous')
    _text(bp, 'PLPage', pages.get_name(), 'Page 1 / 1', 10)
    _button(bp, 'PLNext', pages.get_name(), 'Next')
    center_box.get_editor_property('slot').set_padding(unreal.Margin(0, 0, 12, 0))
    # Right: explicit destination, type-specific apply and authoring controls.
    right_box = _size(bp, 'PLRightSize', body.get_name(), 335)
    right = _add(bp, unreal.VerticalBox, 'PLRight', right_box.get_name())
    _text(bp, 'PLTargetCaption', right.get_name(), 'Character / Rig', 12)
    _combo(bp, 'PLRig', right.get_name(), ['Choose character / rig...'])
    _text(bp, 'PLSelected', right.get_name(), 'Select an item.', 12)
    _text(bp, 'PLCompatibility', right.get_name(), '', 10)
    _button(bp, 'PLPreview', right.get_name(), 'Preview')
    _text(bp, 'PLStrengthText', right.get_name(), 'Strength 100%', 10)
    slider = _add(bp, unreal.Slider, 'PLStrength', right.get_name(), True)
    slider.set_min_value(0.0)
    slider.set_max_value(1.0)
    slider.set_value(1.0)
    _button(bp, 'PLCancel', right.get_name(), 'Cancel Preview')
    pose_row = _add(bp, unreal.HorizontalBox, 'PLPoseActions', right.get_name())
    _button(bp, 'PLApplyPose', pose_row.get_name(), 'Apply Pose')
    _button(bp, 'PLApplyKey', pose_row.get_name(), 'Apply & Key')
    _text(bp, 'PLCurvesCaption', right.get_name(), 'Animation curves', 11)
    mode_row = _add(bp, unreal.HorizontalBox, 'PLCurveModes', right.get_name())
    for name, label in [('PLInsert', 'Insert'), ('PLMerge', 'Merge'), ('PLReplace', 'Replace')]:
        _button(bp, name, mode_row.get_name(), label)
    _button(bp, 'PLApplyAnimation', right.get_name(), 'Apply Animation')
    _button(bp, 'PLRetake', right.get_name(), 'Retake Thumbnail')
    widgets._separator(bp, 'PLSaveLine', right.get_name())
    _text(bp, 'PLSaveCaption', right.get_name(), 'Save New Item', 13)
    _edit(bp, 'PLName', right.get_name(), 'A readable pose or clip name')
    _combo(bp, 'PLKind', right.get_name(), ['Pose', 'Animation'])
    selected = _add(bp, unreal.CheckBox, 'PLSelectedOnly', right.get_name(), True)
    widgets._neutral_checkbox(selected)
    _text(bp, 'PLSelectedOnlyLabel', selected.get_name(), 'Selected controls only', 10)
    range_row = _add(bp, unreal.HorizontalBox, 'PLRangeRow', right.get_name(), True)
    _edit(bp, 'PLStart', range_row.get_name(), 'Start frame')
    _edit(bp, 'PLEnd', range_row.get_name(), 'End frame')
    _button(bp, 'PLSave', right.get_name(), 'Save New Item')
    _text(bp, 'PLStatus', outer.get_name(), 'Ready. Choose a category and character / rig.', 10)


def _wire_destruct(bp, graph, shared):
    event = graph.find_event_node('Destruct')
    if event is None:
        event = unreal.BlueprintEditorLibrary.add_event_override(bp, 'Destruct', unreal.IntPoint(0, 11000))
    if event is None:
        raise RuntimeError('Could not author the Pose Library close handler.')
    links = list(event.find_then_pin().list_connected_pins())
    expected = 'import pose_library\npose_library.close_tool()'
    if links:
        if len(links) != 1 or not links[0].get_owning_node().find_input_pin('PythonCommand').is_valid():
            raise RuntimeError('The existing Pose Library close handler was retained.')
        return
    call = graph.add_call_function_node(shared.COMMAND_FUNCTION)
    call.find_input_pin('PythonCommand').set_pin_value(expected)
    shared._connect(event.find_then_pin(), call.find_execute_pin())


def apply(save=True):
    import animation_library_tools_widget_setup as shared
    widgets = _helpers()
    bp = unreal.load_asset(ASSET_PATH)
    if bp is None:
        factory = unreal.EditorUtilityWidgetBlueprintFactory()
        factory.set_editor_property('parent_class', unreal.EditorUtilityWidget)
        folder, name = ASSET_PATH.rsplit('/', 1)
        bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.EditorUtilityWidgetBlueprint, factory)
    if not isinstance(bp, unreal.EditorUtilityWidgetBlueprint):
        raise RuntimeError('Could not create the Python Pose Library panel.')
    _layout(bp)
    widgets._compile_save(bp, False)
    previous_module, previous_tag = widgets.MODULE, widgets.NATIVE_TAG
    try:
        widgets.MODULE, widgets.NATIVE_TAG = MODULE, NATIVE_TAG
        graph = widgets._initializer(bp, 'initialize')
        for index, (name, _, action) in enumerate(BUTTONS):
            shared._wire_click(bp, graph, name, 'import pose_library\npose_library.' + action + '()', index)
        unreal.EditorAssetLibrary.set_metadata_tag(bp, NATIVE_TAG, json.dumps([name for name, _, _ in BUTTONS]))
        _wire_destruct(bp, graph, shared)
        widgets._compile_save(bp, save)
    finally:
        widgets.MODULE, widgets.NATIVE_TAG = previous_module, previous_tag
    return {'success': True, 'changed_assets': [bp.get_path_name()], 'native_buttons': len(BUTTONS)}
