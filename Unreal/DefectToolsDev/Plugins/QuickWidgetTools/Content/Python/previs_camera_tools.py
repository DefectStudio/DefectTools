"""Copy a selected shot camera into its CAM department sequence.

Uses Sequencer's binding serializer so camera templates, component tracks,
curve tangents and template animation remain intact. Changes are transactional
and intentionally left unsaved for artist review.
"""

from __future__ import annotations

import math
import re

import unreal


LOG_PREFIX = "[PrevisTools]"
_BUSY = globals().get("_BUSY", False)


def _key(asset):
    return asset.get_path_name().split(".", 1)[0]


def _guid(binding):
    return binding.get_id().to_string()


def _rate(rate):
    return rate.numerator, rate.denominator


def _subsections(sequence):
    return [section for track in sequence.get_tracks()
            for section in track.get_sections()
            if isinstance(section, unreal.MovieSceneSubSection)]


def _camera_template(binding):
    template = binding.get_object_template()
    return template if isinstance(template, unreal.CameraActor) else None


def _is_camera_binding(binding):
    if _camera_template(binding):
        return True
    possessed_class = binding.get_possessed_object_class()
    return possessed_class is not None and isinstance(unreal.get_default_object(possessed_class), unreal.CameraActor)


def _actor_binding(binding):
    """Normalize a selected camera component to its actor binding."""
    seen = set()
    while binding and binding.is_valid() and _guid(binding) not in seen:
        seen.add(_guid(binding))
        if _camera_template(binding):
            return binding
        binding = binding.get_parent()
    return None


def _selected_camera(source):
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    cameras = {}
    for binding in editor.get_selected_bindings():
        if binding.sequence != source:
            continue
        camera = _actor_binding(binding)
        if camera:
            cameras[_guid(camera)] = camera
    if not cameras:
        actors = list(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_selected_level_actors())
        selected = [actor for actor in actors if isinstance(actor, unreal.CameraActor)]
        if selected:
            for binding in source.get_bindings():
                if _camera_template(binding) and any(
                        actor in editor.get_bound_objects(source.get_binding_id(binding)) for actor in selected):
                    cameras[_guid(binding)] = binding
    if len(cameras) != 1:
        raise RuntimeError("Select exactly one spawnable camera (or its CameraComponent) in the focused sequence.")
    return next(iter(cameras.values()))


def _master_for(source):
    # The live hierarchy is authoritative, including unsaved sequences or a
    # shot opened from another editor context. Use the naming path as fallback
    # when PREVIS itself was opened as the root asset.
    current = unreal.LevelSequenceEditorBlueprintLibrary.get_current_level_sequence()
    if current and current != source and any(sec.get_sequence() == source for sec in _subsections(current)):
        return current
    path = _key(source)
    if "/SubSequences/" not in path:
        raise RuntimeError("Focus the shot's PREVIS subsequence in Sequencer first.")
    master = unreal.load_asset(path.split("/SubSequences/", 1)[0])
    if not isinstance(master, unreal.LevelSequence):
        raise RuntimeError("Could not find the owning shot master sequence.")
    return master


def _hierarchy(camera):
    result, seen = [], set()

    def visit(binding):
        if _guid(binding) in seen:
            raise RuntimeError("The camera binding hierarchy contains a cycle.")
        seen.add(_guid(binding))
        result.append(binding)
        for child in binding.get_child_possessables():
            visit(child)

    visit(camera)
    return result


def _track_deactivated(track):
    """Read the saved Deactivate flag through Sequencer's native serializer.

    UE 5.8 protects bIsEvalDisabled from Python property reads. CopyTracks
    exports the saved value without changing the track; omitted means False.
    Restrict the read to the track object, excluding nested section objects.
    """
    subsystem = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem)
    text = subsystem.copy_tracks([track])
    if not text or track.get_class().get_path_name() not in text:
        raise RuntimeError("Could not inspect the saved deactivate state of " + track.get_name() + ".")
    depth = 0
    for line in text.splitlines():
        if re.match(r"\s*Begin Object\b", line):
            depth += 1
        elif re.match(r"\s*End Object\b", line):
            depth -= 1
        elif depth == 2:
            value = re.fullmatch(r"\s*bIsEvalDisabled=(True|False)\s*", line)
            if value:
                return value.group(1) == "True"
    return False


def _set_track_deactivated(track, deactivated):
    """Use the same saved field as Sequencer's circle-slash control."""
    track.modify()
    # UMovieSceneTrack::SetEvalDisabled is a plain assignment to this bool.
    # The reflected setter avoids a native rebuild for its protected field.
    unreal.get_default_object(unreal.SystemLibrary).call_method(
        "SetBoolPropertyByName", (track, "bIsEvalDisabled", bool(deactivated))
    )
    if _track_deactivated(track) != bool(deactivated):
        raise RuntimeError("Could not update the saved deactivate state of " + track.get_name() + ".")


def _time_signature(sequence, subsection):
    params = subsection.get_editor_property("parameters")
    if params.get_editor_property("can_loop"):
        raise RuntimeError("Looping department subsequences need their timing aligned before camera transfer.")
    speed = float(unreal.MovieSceneTimeWarpExtensions.break_time_warp(params.get_editor_property("time_scale")))
    if not math.isfinite(speed) or speed <= 0:
        raise RuntimeError("Animated, frozen or reversed department timing is not supported by this transfer.")
    return (_rate(sequence.get_display_rate()), _rate(sequence.get_tick_resolution()),
            sequence.get_playback_start(), subsection.get_start_frame(), subsection.get_end_frame(), speed,
            params.get_editor_property("start_frame_offset").value,
            params.get_editor_property("end_frame_offset").value,
            params.get_editor_property("first_loop_start_frame_offset").value)


def _plan(source, camera, master):
    if not all(isinstance(seq, unreal.LevelSequence) for seq in (source, master)):
        raise RuntimeError("Open a shot Level Sequence first.")
    if camera.sequence != source or not _camera_template(camera):
        raise RuntimeError("The selected camera must be a spawnable in the focused sequence.")
    source_sections = [sec for sec in _subsections(master) if sec.get_sequence() == source and sec.is_active()]
    if len(source_sections) != 1:
        raise RuntimeError("The shot master must reference the source sequence exactly once as an active subsection.")
    pattern = re.compile(re.escape(master.get_name()) + r"_CAM_v\d+", re.IGNORECASE)
    targets = [sec for sec in _subsections(master)
               if sec.is_active() and sec.get_sequence() and pattern.fullmatch(sec.get_sequence().get_name())]
    if len(targets) != 1:
        raise RuntimeError("The shot master must reference exactly one active same-shot CAM sequence.")
    target_section = targets[0]
    target = target_section.get_sequence()
    if target == source:
        raise RuntimeError("The camera is already in this shot's CAM sequence.")
    for seq in (source, target):
        if seq.is_read_only():
            raise RuntimeError(seq.get_name() + " is read-only in Sequencer.")
    if _time_signature(source, source_sections[0]) != _time_signature(target, target_section):
        raise RuntimeError("Source and CAM timing differ. Align their frame rates, playback starts and subsection timing first.")
    bindings = _hierarchy(camera)
    camera_tracks = [track for binding in bindings for track in binding.get_tracks()]
    camera_sections = [sec for track in camera_tracks for sec in track.get_sections()]
    if not camera_sections or not any(sec.is_active() for sec in camera_sections):
        raise RuntimeError("The selected source camera is already disabled.")
    cut_tracks = list(source.find_tracks_by_type(unreal.MovieSceneCameraCutTrack))
    source_cuts = [sec for track in cut_tracks for sec in track.get_sections()]
    matching_cuts = [sec for sec in source_cuts if sec.is_active()
                     and _actor_binding(source.resolve_binding_id(sec.get_camera_binding_id())) == camera]
    if any(sec.is_active() and sec not in matching_cuts for sec in source_cuts):
        raise RuntimeError("PREVIS has active cuts to other cameras. Transfer a single-camera source sequence first.")
    target_cuts = list(target.find_tracks_by_type(unreal.MovieSceneCameraCutTrack))
    if len(target_cuts) > 1 or any(track.get_sections() for track in target_cuts):
        raise RuntimeError("The CAM sequence already contains camera cuts. Review that existing camera setup first.")
    if any(_is_camera_binding(binding) for binding in target.get_bindings()):
        raise RuntimeError("The CAM sequence already contains a camera. Review that existing camera first.")
    start, end = target.get_playback_start(), target.get_playback_end()
    ranges = [(max(start, sec.get_start_frame() if sec.has_start_frame() else start),
               min(end, sec.get_end_frame() if sec.has_end_frame() else end)) for sec in matching_cuts]
    ranges = [(a, b) for a, b in ranges if b > a] if matching_cuts else [(start, end)]
    if not ranges or any(b <= a for a, b in ranges):
        raise RuntimeError("The selected camera has no valid cut range inside CAM playback.")
    for sec in camera_sections + source_cuts:
        if sec.is_locked():
            raise RuntimeError("Unlock the source camera and camera-cut sections before transferring.")
        if isinstance(sec, unreal.MovieScene3DAttachSection):
            raise RuntimeError("The camera uses an attachment track. Bake its attachment motion before transferring.")
    return dict(source=source, camera=camera, master=master, target=target,
                source_section=source_sections[0], target_section=target_section,
                bindings=bindings, camera_tracks=camera_tracks,
                disable_tracks=camera_tracks + cut_tracks, ranges=ranges)


def _focus(plan, target=False):
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    expected = plan["target"] if target else plan["source"]
    if editor.get_current_level_sequence() == plan["master"] and editor.get_focused_level_sequence() == expected:
        return
    if editor.get_current_level_sequence() != plan["master"]:
        editor.open_level_sequence(plan["master"])
    editor.focus_level_sequence(plan["target_section"] if target else plan["source_section"])
    if editor.get_focused_level_sequence() != expected:
        raise RuntimeError("Could not focus " + expected.get_name() + " in Sequencer.")


def _all_tracks(sequence):
    return list(sequence.get_tracks()) + [track for binding in sequence.get_bindings() for track in binding.get_tracks()]


def _restore_added(target, binding_ids, tracks, sections):
    """Remove only objects added by this operation after a failed paste."""
    for track in list(_all_tracks(target)):
        if track in tracks:
            for section in list(track.get_sections()):
                if section not in sections:
                    track.remove_section(section)
    for track in list(target.get_tracks()):
        if track not in tracks:
            target.remove_track(track)
    for binding in reversed(list(target.get_bindings())):
        if _guid(binding) not in binding_ids:
            binding.remove()


def _has_binding_tags(text):
    """Detect root binding tags without confusing them with actor Tags."""
    depth, binding_block = 0, False
    for line in text.splitlines():
        if re.match(r"\s*Begin Object\b", line):
            if depth == 0:
                binding_block = "MovieSceneCopyableBinding" in line
            depth += 1
        elif re.match(r"\s*End Object\b", line):
            depth -= 1
        elif binding_block and depth == 1 and re.match(r"\s*Tags(?:\(\d+\))?\s*=", line):
            return True
    return False


def transfer_camera(source, camera, master):
    """Transfer an explicit camera; the button resolves these arguments live."""
    plan = _plan(source, camera, master)
    target = plan["target"]
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    subsystem = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem)
    # The clipboard serializer uses the active source Sequencer to resolve
    # spawnable templates. Include every child binding explicitly.
    _focus(plan)
    source_states = [(track, _track_deactivated(track)) for track in plan["disable_tracks"]]
    if all(disabled for track, disabled in source_states if track in plan["camera_tracks"]):
        raise RuntimeError("The selected source camera is already deactivated.")
    target_cut_states = [(track, _track_deactivated(track))
                         for track in target.find_tracks_by_type(unreal.MovieSceneCameraCutTrack)]
    # Track-state inspection also uses the clipboard, so copy the complete
    # camera last and retain its text explicitly for the destination paste.
    text = subsystem.copy_bindings(plan["bindings"])
    if not text:
        raise RuntimeError("Unreal could not serialize the selected camera.")
    # Native paste also changes the master's protected binding-tag map, which
    # Python cannot restore after a failed paste. Refuse that uncommon case
    # before editing either sequence. Ordinary actor Tags remain supported.
    if _has_binding_tags(text):
        raise RuntimeError("The camera has Sequencer binding tags. Remove those tags before transferring it.")
    before_bindings = {_guid(binding) for binding in target.get_bindings()}
    before_tracks = _all_tracks(target)
    before_sections = [sec for track in before_tracks for sec in track.get_sections()]
    transaction = unreal.ScopedEditorTransaction("Cam To Cam Seq")
    try:
        with transaction:
            try:
                for sequence in (source, target):
                    sequence.modify()
                    sequence.get_movie_scene().modify()
                _focus(plan, target=True)
                pasted = list(subsystem.paste_bindings(text, unreal.MovieScenePasteBindingsParams(bindings=[])) or [])
                new_bindings = [b for b in target.get_bindings() if _guid(b) not in before_bindings]
                copied = [binding for binding in new_bindings if _camera_template(binding)]
                if len(copied) != 1 or len(new_bindings) != len(plan["bindings"]):
                    raise RuntimeError("Unreal did not paste the complete camera binding hierarchy.")
                copied_camera = copied[0]
                copied_hierarchy = _hierarchy(copied_camera)
                expected = sorted((b.get_name(), len(b.get_tracks())) for b in plan["bindings"])
                actual = sorted((b.get_name(), len(b.get_tracks())) for b in copied_hierarchy)
                if actual != expected or not pasted:
                    raise RuntimeError("Camera/component track validation failed after paste.")
                # Native paste can auto-create cuts. Only empty cuts existed
                # before this operation, so all sections here belong to us.
                cuts = list(target.find_tracks_by_type(unreal.MovieSceneCameraCutTrack))
                track = cuts[0] if cuts else target.add_track(unreal.MovieSceneCameraCutTrack)
                for cut_track in cuts:
                    cut_track.modify()
                    for section in list(cut_track.get_sections()):
                        cut_track.remove_section(section)
                    if cut_track != track:
                        target.remove_track(cut_track)
                track.modify()
                _set_track_deactivated(track, False)
                for start, end in plan["ranges"]:
                    cut = track.add_section()
                    cut.set_range(start, end)
                    cut.set_camera_binding_id(target.get_binding_id(copied_camera))
                    if target.resolve_binding_id(cut.get_camera_binding_id()) != copied_camera:
                        raise RuntimeError("The CAM cut could not be bound to the copied camera.")
                # Use the saved circle-slash track controls, exactly as the
                # Sequencer outliner does. Keep every section's state intact
                # so an artist can re-enable the camera using those controls.
                for track, _ in source_states:
                    _set_track_deactivated(track, True)
                editor.refresh_current_level_sequence()
                # Sequencer can transact actor selection. Keep that selection
                # in this scope so the first Undo reverts the transfer itself.
                editor.select_bindings([copied_camera])
            except Exception:
                for track, disabled in source_states:
                    _set_track_deactivated(track, disabled)
                _restore_added(target, before_bindings, before_tracks, before_sections)
                for track, disabled in target_cut_states:
                    _set_track_deactivated(track, disabled)
                transaction.cancel()
                raise
    except Exception:
        _focus(plan)
        editor.select_bindings([camera])
        editor.refresh_current_level_sequence()
        raise
    return dict(success=True, source_path=source.get_path_name(), target_path=target.get_path_name(),
                camera_name=str(copied_camera.get_display_name()), binding_count=len(copied_hierarchy),
                cut_count=len(plan["ranges"]), saved=False,
                message="Copied " + str(camera.get_display_name()) + " to " + target.get_name()
                + "; PREVIS camera and Camera Cuts deactivated with their circle-slash controls. "
                + "Unsaved; review and Save, or Undo.")


def cam_to_cam_seq():
    """Anim Tools entry point: use the focused sequence and current selection."""
    global _BUSY
    if _BUSY:
        return dict(success=False, message="Camera transfer is already running. Please wait.")
    _BUSY = True
    try:
        editor = unreal.LevelSequenceEditorBlueprintLibrary
        source = editor.get_focused_level_sequence() or editor.get_current_level_sequence()
        if not isinstance(source, unreal.LevelSequence):
            raise RuntimeError("Open and focus the shot's PREVIS sequence first.")
        result = transfer_camera(source, _selected_camera(source), _master_for(source))
        unreal.log(LOG_PREFIX + " " + result["message"])
        return result
    except Exception as error:
        message = "Camera transfer failed: " + str(error)
        unreal.log_warning(LOG_PREFIX + " " + message)
        return dict(success=False, message=message)
    finally:
        _BUSY = False
