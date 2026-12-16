"""Bake recorded body animation onto stock Bone FK or an optional body Control Rig.

Runs inside the Unreal Editor with Python, Editor Scripting Utilities,
Sequencer Scripting and Control Rig enabled. The input must already contain
recorded skeletal animation; this module does not run a Chaos simulation.
"""

import math
import re

import unreal


BONE_FK_RIG = "/Script/ControlRig.FKControlRig"


class BakeError(RuntimeError):
    """A bake failed; the raw recording has not been changed."""


def _sequence(value):
    if isinstance(value, str):
        value = unreal.load_asset(value)
    if not isinstance(value, unreal.LevelSequence):
        raise BakeError("Expected a LevelSequence asset or its /Game asset path.")
    return value


def _all_tracks(sequence):
    tracks = list(sequence.get_tracks())
    for binding in sequence.get_bindings():
        tracks.extend(binding.get_tracks())
    return tracks


def _subsections(sequence):
    for track in _all_tracks(sequence):
        for section in track.get_sections():
            if isinstance(section, unreal.MovieSceneSubSection):
                yield section


def _walk(sequence, seen=None):
    if seen is None:
        seen = set()
    path = sequence.get_path_name()
    if path in seen:
        return
    seen.add(path)
    yield sequence
    for section in _subsections(sequence):
        child = section.get_sequence()
        if isinstance(child, unreal.LevelSequence):
            yield from _walk(child, seen)


def _animation_sections(binding, active_only=True):
    for track in binding.get_tracks():
        if not isinstance(track, unreal.MovieSceneSkeletalAnimationTrack):
            continue
        for section in track.get_sections():
            if active_only and not section.is_active():
                continue
            animation = section.get_editor_property("params").get_editor_property("animation")
            if animation is not None:
                yield section, animation


def _body_binding(binding, component_name):
    wanted = component_name.casefold()
    names = {str(binding.get_name()).casefold(), str(binding.get_display_name()).casefold()}
    if wanted not in names:
        return False
    # Never allow an actor named Body to choose an arbitrary first mesh.
    possessed_class = binding.get_possessed_object_class()
    if possessed_class:
        default = unreal.get_default_object(possessed_class)
        if isinstance(default, unreal.SkeletalMeshComponent):
            return True
        if isinstance(default, unreal.Actor):
            return False
    return binding.get_parent().is_valid()


def _candidates(sequence, component_name):
    return [binding for binding in sequence.get_bindings()
            if _body_binding(binding, component_name)
            and any(_animation_sections(binding))]


def _channel_keys(section, controls_only=False):
    total = 0
    for channel in section.get_all_channels():
        if controls_only:
            if not isinstance(channel, (unreal.MovieSceneScriptingFloatChannel,
                                        unreal.MovieSceneScriptingDoubleChannel)):
                continue
            name = str(channel.get_editor_property("channel_name")).casefold()
            if name in {"weight", "sectionweight", "section_weight"}:
                continue
        total += len(channel.get_keys())
    return total


def control_key_count(binding):
    """Count numeric control keys, excluding a rig section's blend weight."""
    return sum(_channel_keys(section, controls_only=True)
               for track in binding.get_tracks()
               if isinstance(track, unreal.MovieSceneControlRigParameterTrack)
               for section in track.get_sections())


METAHUMAN_FK_SWITCHES = frozenset({
    "arm_l_fk_ik_switch", "arm_r_fk_ik_switch",
    "leg_l_fk_ik_switch", "leg_r_fk_ik_switch",
    "spine_fk_ik_switch", "neck_fk_ik_switch",
})


def _prefer_metahuman_fk(binding):
    """Use the native bake's FK controls without changing a shared rig asset.

    MetaHuman Backwards Solve keys both FK and IK branches. FK preserves the
    recorded limb bend more accurately than reconstructing it with IK. Only
    these six known boolean switches are changed on the new sequence's track.
    """
    changed = set()
    for track in binding.get_tracks():
        if not isinstance(track, unreal.MovieSceneControlRigParameterTrack):
            continue
        for section in track.get_sections():
            for channel in section.get_all_channels():
                if not isinstance(channel, unreal.MovieSceneScriptingBoolChannel):
                    continue
                name = str(channel.get_editor_property("channel_name"))
                if name not in METAHUMAN_FK_SWITCHES:
                    continue
                channel.set_default(False)
                for key in channel.get_keys():
                    key.set_value(False)
                changed.add(name)
    return sorted(changed)


def inventory(sequence=None, component_name="Body", recursive=True):
    """Return a serializable report of recorded body bindings and rig key counts.

    This is read only and does not open or save any assets. None uses the focused
    sequence. Subsequence entries use each child's local timeline.
    """
    if sequence is None:
        sequence = unreal.LevelSequenceEditorBlueprintLibrary.get_focused_level_sequence()
    sequence = _sequence(sequence)
    sequences = _walk(sequence) if recursive else [sequence]
    report = []
    for item in sequences:
        bindings = []
        for binding in item.get_bindings():
            if not _body_binding(binding, component_name):
                continue
            animations = [animation.get_path_name()
                          for _, animation in _animation_sections(binding, active_only=False)]
            bindings.append({
                "name": str(binding.get_name()),
                "id": binding.get_id().to_string(),
                "parent": str(binding.get_parent().get_name()) if binding.get_parent().is_valid() else "",
                "animation_assets": animations,
                "active_animation_sections": sum(1 for _ in _animation_sections(binding)),
                "control_keys": control_key_count(binding),
            })
        report.append({
            "sequence": item.get_path_name(),
            "start_frame": item.get_playback_start(),
            "end_frame_exclusive": item.get_playback_end(),
            "bindings": bindings,
        })
    return report


def _rig_class(rig_path):
    if not isinstance(rig_path, str) or not rig_path.strip():
        raise BakeError("Control Rig must be a blueprint asset or generated/native class path.")
    path = rig_path.strip()
    # Accept Copy Reference text as well as ordinary package/object paths.
    if "'" in path and path.endswith("'"):
        path = path.split("'", 1)[1][:-1]
    if path.startswith("/Script/") or path.endswith("_C"):
        cls = unreal.load_class(None, path)
    else:
        asset = unreal.load_asset(path)
        if asset is None:
            raise BakeError("Control Rig asset was not found: " + path)
        if hasattr(asset, "get_control_rig_class"):
            cls = asset.get_control_rig_class()
        elif hasattr(asset, "generated_class"):
            cls = asset.generated_class()
        else:
            raise BakeError("Asset is not a Control Rig blueprint: " + path)
    if cls is None:
        raise BakeError("Cannot load the generated Control Rig class: " + path)
    default = unreal.get_default_object(cls)
    if not isinstance(default, unreal.ControlRig):
        raise BakeError("Selected class is not derived from ControlRig: " + path)
    if "face_controlboard" in path.casefold():
        raise BakeError("Select the MetaHuman body Control Rig. Facial baking is not supported.")
    # UE's BakeToControlRig explicitly exempts this exact stock class from the
    # named backwards-event gate: FK reconstructs its per-bone controls natively.
    # Other classes still require the original inverse-solve preflight.
    if cls.get_path_name() == BONE_FK_RIG:
        return cls
    if hasattr(default, "supports_event"):
        if not (default.supports_event("Backwards Solve") or default.supports_event("Inverse")):
            raise BakeError("The Control Rig has no Backwards Solve event: " + path)
    else:
        unreal.log_warning("[Ragdoll Baker] Rig event preflight unavailable; native bake will validate Backwards Solve.")
    return cls


def _output_directory(value):
    value = value.rstrip("/")
    if not re.fullmatch(r"/Game(?:/[A-Za-z0-9_]+)+", value):
        raise BakeError("Output folder must be a /Game path containing letters, digits and underscores.")
    return value


def _duplicate_tree(source, output_dir, created, clones):
    source_path = source.get_path_name()
    if source_path in clones:
        return clones[source_path]
    desired = output_dir + "/" + source.get_name() + "_ControlRig"
    package_path, _ = unreal.AssetToolsHelpers.get_asset_tools().create_unique_asset_name(desired, "")
    duplicate = unreal.EditorAssetLibrary.duplicate_asset(source_path, package_path)
    if not isinstance(duplicate, unreal.LevelSequence):
        raise BakeError("Could not duplicate recording to " + package_path)
    created.append(duplicate)
    clones[source_path] = duplicate
    # A shallow root duplicate would still reference the raw take's children.
    # Clone and relink every child before any Control Rig tracks are changed.
    for section in _subsections(duplicate):
        child = section.get_sequence()
        if isinstance(child, unreal.LevelSequence):
            section.set_sequence(_duplicate_tree(child, output_dir, created, clones))
    return duplicate


def _open_exact(sequence):
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    editor.close_level_sequence()
    if not editor.open_level_sequence(sequence):
        raise BakeError("Could not open output sequence " + sequence.get_path_name())
    editor.set_current_time(sequence.get_playback_start())
    editor.refresh_current_level_sequence()
    if editor.get_focused_level_sequence() != sequence:
        raise BakeError("Sequencer did not focus the output sequence; bake stopped to protect other assets.")


def _owned_by_sequence(obj, sequence):
    """Check ownership before touching a template; a shared blueprint is forbidden."""
    current = obj
    while current is not None:
        if current == sequence:
            return True
        current = current.get_outer()
    return False


def _set_kinematic(component):
    component.modify()
    component.set_all_bodies_simulate_physics(False)
    component.set_simulate_physics(False)
    component.set_all_bodies_physics_blend_weight(0.0, False)
    component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)


def _prepare_duplicate_template(sequence, binding, component_name):
    """Disable simulation only inside a spawnable template owned by this output.

    A possessable refers to a live level actor; it is never changed here.
    """
    current = binding
    template = None
    while current.is_valid():
        template = current.get_object_template()
        if template is not None:
            break
        current = current.get_parent()
    if template is None:
        return False
    if not _owned_by_sequence(template, sequence):
        raise BakeError("Spawnable template is not owned by the output sequence; refusing to change it.")
    if isinstance(template, unreal.SkeletalMeshComponent):
        components = [template]
    elif isinstance(template, unreal.Actor):
        possible = list(template.get_components_by_class(unreal.SkeletalMeshComponent))
        if isinstance(template, unreal.SkeletalMeshActor):
            native_component = template.get_editor_property("skeletal_mesh_component")
            if native_component is not None and native_component not in possible:
                possible.append(native_component)
        # Unregistered actor templates need not populate Actor.OwnedComponents.
        # ObjectIterator(type) is native PythonScriptPlugin API in UE 5.8.
        if not any(component.get_name().casefold() == component_name.casefold() for component in possible):
            possible.extend(component for component in unreal.ObjectIterator(unreal.SkeletalMeshComponent)
                            if _owned_by_sequence(component, template) and component not in possible)
        components = [component for component in possible
                      if component.get_name().casefold() == component_name.casefold()]
    else:
        raise BakeError("Unsupported spawnable template type for body binding: " + str(binding.get_name()))
    if len(components) != 1:
        raise BakeError("Could not find exactly one body component in the duplicated spawnable template: "
                        + str(binding.get_name()))
    sequence.modify()
    _set_kinematic(components[0])
    return True


def _resolved_body(sequence, binding, is_duplicate_spawnable=False):
    binding_id = sequence.get_binding_id(binding)
    objects = list(unreal.LevelSequenceEditorBlueprintLibrary.get_bound_objects(binding_id))
    if len(objects) != 1 or not isinstance(objects[0], unreal.SkeletalMeshComponent):
        raise BakeError("Body binding must resolve to exactly one skeletal mesh component: "
                        + str(binding.get_name()) + " in " + sequence.get_path_name())
    component = objects[0]
    if component.get_skeletal_mesh_asset() is None:
        raise BakeError("Body component has no Skeletal Mesh asset: " + component.get_name())
    if is_duplicate_spawnable:
        # The evaluated actor is a transient copy of the output's owned template.
        # Disabling the template alone may not affect an already spawned actor.
        _set_kinematic(component)
        editor = unreal.LevelSequenceEditorBlueprintLibrary
        editor.refresh_current_level_sequence()
        editor.set_current_time(sequence.get_playback_start())
    elif component.is_simulating_physics():
        raise BakeError("The recorded Body is a possessable that still simulates physics. "
                        "Stop physics on the level actor, or record to a spawnable. The live actor was not changed.")
    if component.is_simulating_physics():
        raise BakeError("Physics remains enabled on the output body; animation bake stopped.")
    return component


def _transform_snapshot(sequence):
    # Native bake must preserve both actor and component transform tracks.
    result = []
    for binding in sequence.get_bindings():
        for track in binding.get_tracks():
            if isinstance(track, unreal.MovieScene3DTransformTrack):
                result.append((binding.get_id().to_string(), track.get_path_name(),
                               tuple(_channel_keys(section) for section in track.get_sections())))
    return tuple(result)


def _cleanup_created(created, reopen):
    failures = []
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    try:
        editor.close_level_sequence()
    except Exception as error:
        failures.append("close output: " + str(error))
    for asset in created:
        path = asset.get_path_name()
        try:
            if not unreal.EditorAssetLibrary.delete_asset(path):
                failures.append("delete " + path)
        except Exception as error:
            failures.append("delete " + path + ": " + str(error))
    if reopen:
        try:
            if not editor.open_level_sequence(reopen):
                failures.append("reopen " + reopen.get_path_name())
        except Exception as error:
            failures.append("reopen source: " + str(error))
    return failures


def bake_recording(sequence, component_name="Body",
                   rig_path=BONE_FK_RIG,
                   output_dir=None, reduce_keys=False,
                   tolerance=0.001, prefer_fk=True):
    """Return a saved output LevelSequence, or raise BakeError with details.

    The raw take and every raw child sequence remain untouched. The entire
    hierarchy is duplicated before baking body component bindings. Recorded
    actor/component transforms and face tracks are preserved. New rig keys use
    component space so world transforms are applied once. Duplicated spawnable
    bodies have physics/collision disabled for animation playback; live possessed
    actors are never changed. Stock Bone FK is the default and creates one
    independent control per recorded body bone. Keep key reduction off to retain
    every sampled frame. With a MetaHuman rig_path and prefer_fk enabled, the six
    known FK/IK switches prefer FK, but that optional output can approximate
    internal spine/forearm twist. The original raw take remains available.
    """
    source = _sequence(sequence)
    if source.get_playback_end() <= source.get_playback_start():
        raise BakeError("The source recording has an empty playback range. Record at least two frames before baking.")
    component_name = str(component_name).strip()
    if not component_name or component_name.casefold() in {"face", "facemesh"}:
        raise BakeError("Choose a body skeletal mesh component; facial baking is not supported.")
    tolerance = float(tolerance)
    if not math.isfinite(tolerance) or tolerance < 0:
        raise BakeError("Key reduction tolerance must be a finite nonnegative value.")
    rig_class = _rig_class(rig_path)
    is_bone_fk = rig_class.get_path_name() == BONE_FK_RIG
    if output_dir is None:
        output_dir = "/Game/RagdollBaker/Bakes/" + ("BoneFK" if is_bone_fk else "MetaHumanApproximate")
    output_dir = _output_directory(output_dir)
    source_sequences = list(_walk(source))
    for item in source_sequences:
        if _candidates(item, component_name) and item.get_playback_end() <= item.get_playback_start():
            raise BakeError("A recorded body subsequence has an empty playback range: " + item.get_path_name())
    if not any(_candidates(item, component_name) for item in source_sequences):
        raise BakeError("No active recorded skeletal animation was found on component '"
                        + component_name + "'. Use the raw Take Recorder sequence, not an existing Control Rig bake.")
    created, clones = [], {}
    output = None
    try:
        output = _duplicate_tree(source, output_dir, created, clones)
        options = unreal.AnimSeqExportOption()
        options.set_editor_property("export_transforms", True)
        options.set_editor_property("export_morph_targets", False)
        options.set_editor_property("export_attribute_curves", False)
        options.set_editor_property("export_material_curves", False)
        options.set_editor_property("record_in_world_space", False)
        options.set_editor_property("evaluate_all_skeletal_mesh_components", True)
        options.set_editor_property("use_custom_time_range", False)
        options.set_editor_property("use_custom_frame_rate", False)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if world is None:
            raise BakeError("No editor world is loaded.")
        baked = 0
        for item in created:
            bindings = _candidates(item, component_name)
            if not bindings:
                continue
            spawnable_bodies = {binding.get_id().to_string(): _prepare_duplicate_template(item, binding, component_name)
                                for binding in bindings}
            _open_exact(item)
            transforms = _transform_snapshot(item)
            for binding in bindings:
                _resolved_body(item, binding, spawnable_bodies[binding.get_id().to_string()])
                result = unreal.ControlRigSequencerLibrary.bake_to_control_rig(
                    world, item, rig_class, options, bool(reduce_keys), tolerance, binding, True)
                if not result:
                    raise BakeError("Unreal could not bake Body to Control Rig in " + item.get_path_name())
                if prefer_fk and not is_bone_fk:
                    switches = _prefer_metahuman_fk(binding)
                    if switches:
                        unreal.log("[Ragdoll Baker] Preserved recorded limb bends using FK: " + ", ".join(switches))
                unreal.LevelSequenceEditorBlueprintLibrary.refresh_current_level_sequence()
                key_count = control_key_count(binding)
                if key_count <= 0:
                    raise BakeError("Unreal created no numeric Control Rig keys in " + item.get_path_name())
                if _transform_snapshot(item) != transforms:
                    raise BakeError("Actor/component transform tracks changed unexpectedly; output discarded.")
                unreal.log("[Ragdoll Baker] Baked " + str(key_count) + " control keys in " + item.get_path_name())
                baked += 1
        if not baked:
            raise BakeError("No recorded body binding was baked.")
        if not is_bone_fk:
            unreal.log_warning("Standard MetaHuman rig may approximate internal spine/forearm twist; raw take retained.")
        # Save children first, then the root containing the relinked children.
        for item in reversed(created):
            if not unreal.EditorAssetLibrary.save_loaded_asset(item, False):
                raise BakeError("Could not save output sequence " + item.get_path_name())
        _open_exact(output)
        unreal.log("[Ragdoll Baker] Saved " + output.get_path_name())
        return output
    except Exception as error:
        failures = _cleanup_created(created, source)
        message = "Bake failed; the raw recording is unchanged. " + str(error)
        if failures:
            message += " Cleanup requires attention: " + "; ".join(failures)
        raise BakeError(message) from error
