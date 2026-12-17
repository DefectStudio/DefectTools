"""Create a baked take and activate it without overwriting the source version."""

import math
import re

import unreal


def _id(binding):
    return binding.get_id().to_string()


def _owned(obj, sequence):
    while obj is not None and obj != sequence:
        obj = obj.get_outer()
    return obj is not None


def next_version_path(source):
    """Find the next sibling package, including versions newer than the open one."""
    folder, name = source.get_path_name().split(".", 1)[0].rsplit("/", 1)
    match = re.fullmatch(r"(.+)_v(\d+)", name, re.I)
    stem = match[1] if match else name + "_Physics"
    high, width = (int(match[2]), len(match[2])) if match else (0, 3)
    version = re.compile(re.escape(stem) + r"_v(\d+)", re.I)
    for path in unreal.EditorAssetLibrary.list_assets(folder, recursive=False, include_folder=False):
        candidate = version.fullmatch(str(path).rsplit("/", 1)[-1].split(".", 1)[0])
        if candidate and int(candidate[1]) > high:
            high, width = int(candidate[1]), len(candidate[1])
    return f"{folder}/{stem}_v{high + 1:0{width}d}"


def preflight(source, binding_ids):
    """Resolve selected root GUIDs and their native mesh children in this sequence only."""
    if not isinstance(source, unreal.LevelSequence):
        raise ValueError("Expected the focused Level Sequence.")
    requested = list(binding_ids)
    if not requested or len(set(requested)) != len(requested):
        raise ValueError("Select distinct skeletal actor bindings to bake.")
    bindings = {_id(binding): binding for binding in source.get_bindings()}
    targets = {}
    for guid in requested:
        actor = bindings.get(guid)
        if actor is None or actor.get_parent().is_valid():
            raise ValueError(f"No root actor binding for {guid} in {source.get_name()}.")
        template = actor.get_object_template()
        if not isinstance(template, unreal.SkeletalMeshActor) or not _owned(template, source):
            raise ValueError(f"{actor.get_display_name()} must be a spawnable Skeletal Mesh Actor.")
        component = template.get_editor_property("skeletal_mesh_component")
        if component is None or not _owned(component, template) or not component.get_skeletal_mesh_asset():
            raise ValueError(f"Missing skeletal mesh on {actor.get_display_name()}.")
        children = [b for b in actor.get_child_possessables()
                    if str(b.get_name()).casefold() == component.get_name().casefold()]
        if len(children) > 1:
            raise ValueError(f"Ambiguous mesh binding under {actor.get_display_name()}.")
        targets[guid] = (actor, children, component)
    return targets


def _values(samples, count):
    if isinstance(samples, unreal.Transform):
        samples = [samples]
    if len(samples) not in (1, count):
        raise ValueError(f"Expected one placement or {count} sampled transforms.")
    rows = []
    for transform in samples:
        location = transform.translation
        rotation = transform.rotation.rotator()
        scale = transform.scale3d
        angles = (rotation.roll, rotation.pitch, rotation.yaw)
        if rows:
            # Prevent a full turn between adjacent frames at the +/-180 degree seam.
            angles = tuple(a + 360 * round((p - a) / 360) for a, p in zip(angles, rows[-1][3:6]))
        row = (location.x, location.y, location.z, *angles, scale.x, scale.y, scale.z)
        if not all(map(math.isfinite, row)):
            raise ValueError("A sampled actor placement contains a non-finite value.")
        rows.append(row)
    return rows


def _placement(actor, rows, start, end):
    section = actor.add_track(unreal.MovieScene3DTransformTrack).add_section()
    section.set_range(start, end)
    channels = list(section.get_all_channels())[:9]
    if len(channels) != 9:
        raise RuntimeError(f"Missing transform channels for {actor.get_display_name()}.")
    if len(rows) == 1:
        for channel, value in zip(channels, rows[0]):
            channel.set_default(value)
    else:
        for frame, row in enumerate(rows, start):
            for channel, value in zip(channels, row):
                channel.add_key(unreal.FrameNumber(frame), value,
                                interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


def _replaced(track):
    if isinstance(track, (unreal.MovieSceneSkeletalAnimationTrack, unreal.MovieScene3DTransformTrack)):
        return True
    if track.get_class().get_name() in ("MovieSceneControlRigParameterTrack",
                                         "MovieScene3DAttachTrack", "MovieScene3DPathTrack"):
        return True
    return (isinstance(track, unreal.MovieSceneBoolTrack)
            and str(track.get_property_name()).casefold() == "bsimulatephysics")


def _replace(actor, children, component, clip, rows, start, end):
    # The source tracks are preserved in the original version. Remove competing
    # tracks only on the copied actor and its bound native mesh, never its siblings.
    for binding in [actor, *children]:
        for track in list(binding.get_tracks()):
            if _replaced(track):
                binding.remove_track(track)
    component.modify()
    instance = component.get_editor_property("body_instance")
    instance.set_editor_property("simulate_physics", False)
    component.set_editor_property("body_instance", instance)
    _placement(actor, rows, start, end)
    animation = actor.add_track(unreal.MovieSceneSkeletalAnimationTrack).add_section()
    params = animation.get_editor_property("params")
    params.set_editor_property("animation", clip)
    params.set_editor_property("force_custom_mode", True)
    animation.set_editor_property("params", params)
    animation.set_range(start, end)
    if (animation.get_editor_property("params").get_editor_property("animation") != clip
            or animation.get_start_frame() != start or animation.get_end_frame() != end):
        raise RuntimeError(f"Failed to assign {clip.get_name()} on {actor.get_display_name()}.")


def create_playback(source, clips, output_path=None, *, start=None, end=None, transforms=None):
    """Return a saved LevelSequence copy with selected actors playing saved clips.

    clips maps root binding GUID strings to AnimSequence objects. transforms maps
    the same IDs to an actor Transform or one Transform per display frame. Omit it
    only for world-space clips. The end frame is exclusive.
    """
    original = preflight(source, clips)
    start = source.get_playback_start() if start is None else start
    end = source.get_playback_end() if end is None else end
    if end <= start:
        raise ValueError("Expected a nonempty display-frame range.")
    if transforms is not None and set(transforms) != set(clips):
        raise ValueError("Every selected actor needs exactly one matching placement entry.")
    rows = {}
    for guid, (actor, _, component) in original.items():
        clip = clips[guid]
        mesh = component.get_skeletal_mesh_asset()
        if (not isinstance(clip, unreal.AnimSequence) or not clip.get_editor_property("skeleton")
                or clip.get_editor_property("skeleton") != mesh.get_editor_property("skeleton")):
            raise ValueError(f"Clip skeleton does not match {actor.get_display_name()}.")
        rows[guid] = _values(unreal.Transform() if transforms is None else transforms[guid], end - start)

    path = output_path or next_version_path(source)
    assets = unreal.EditorAssetLibrary
    if (not path.startswith("/Game/") or "." in path or assets.does_asset_exist(path)
            or source.get_path_name().split(".", 1)[0].casefold() == path.casefold()):
        raise ValueError(f"Expected a new, unused /Game package path. Received {path}.")
    output = assets.duplicate_loaded_asset(source, path)
    if (not isinstance(output, unreal.LevelSequence) or output == source
            or output.get_path_name().split(".", 1)[0].casefold() != path.casefold()):
        raise RuntimeError(f"Failed to duplicate {source.get_name()} to {path}.")
    targets = preflight(output, clips)
    output.modify()
    if output.is_read_only():
        output.set_read_only(False)
    for guid, (actor, children, component) in targets.items():
        _replace(actor, children, component, clips[guid], rows[guid], start, end)
    if not assets.save_loaded_asset(output, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save the new playback sequence {path}.")
    return output


def focused_section(source):
    """Identify the exact occurrence, even if the same asset is used twice."""
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    if editor.get_focused_level_sequence() != source:
        raise RuntimeError("The focused sequence has changed.")
    hierarchy = list(editor.get_sub_sequence_hierarchy())
    if not hierarchy and editor.get_current_level_sequence() == source:
        return None
    section = hierarchy[-1] if hierarchy else None
    if not section or section.get_sequence() != source:
        raise RuntimeError("Could not identify the focused subsection in the shot.")
    return section


def parent_for(section):
    if section is None:
        return None
    parent = section.get_typed_outer(unreal.LevelSequence)
    if not parent:
        raise RuntimeError("Could not identify the parent Level Sequence.")
    if parent.is_read_only() or (hasattr(section, "is_locked") and section.is_locked()):
        raise RuntimeError(f"Unlock {parent.get_name()} and its subsection before replacing the take.")
    return parent


def is_clean(sequence):
    return sequence.get_outermost() not in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()


def activate_playback(source, output, section):
    """Switch the focused instance in one undo step. Keep the source version intact."""
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    if not isinstance(output, unreal.LevelSequence) or source == output:
        raise ValueError("Expected a separate, saved playback sequence.")
    if focused_section(source) != section:
        raise RuntimeError("The active subsection changed. The saved take was left separate.")
    position = editor.get_local_position()
    parent = parent_for(section)
    if parent is None:
        if not editor.open_level_sequence(output):
            raise RuntimeError(f"Open {output.get_name()} to review the saved bake.")
    else:
        # Leave the source instance before changing the hierarchy. Rebuilding
        # the sequence tree while focused inside the old instance loses focus.
        editor.focus_parent_sequence()
        if editor.get_focused_level_sequence() != parent or section.get_sequence() != source:
            raise RuntimeError("The parent or source changed. The saved take was left separate.")
        with unreal.ScopedEditorTransaction("Apply baked physics to shot"):
            section.modify()
            section.set_sequence(output)
        editor.refresh_current_level_sequence()
        editor.force_update()
        editor.focus_level_sequence(section)
    if editor.get_focused_level_sequence() != output:
        raise RuntimeError(f"Could not focus {output.get_name()}. Check the shot's subsection.")
    editor.set_local_position(position)
    editor.force_update()
    return parent
