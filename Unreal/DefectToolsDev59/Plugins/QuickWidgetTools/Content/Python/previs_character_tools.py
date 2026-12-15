"""Copy selected character binding hierarchies into the shot's ANM sequence.

Uses the same native clipboard and saved deactivate controls as Cam To Cam Seq.
Blueprint actors, skeletal-mesh actors and their component animation stay
together. Possessables retain their existing level actors. Nothing is saved.
"""

from __future__ import annotations

from collections import Counter
import re

import unreal

import previs_camera_tools as _sequence


LOG_PREFIX = "[PrevisTools]"
_BUSY = globals().get("_BUSY", False)


def _root(binding):
    seen = set()
    while binding and binding.is_valid():
        guid = _sequence._guid(binding)
        if guid in seen:
            raise RuntimeError("The selected binding hierarchy contains a cycle.")
        seen.add(guid)
        parent = binding.get_parent()
        if not parent.is_valid():
            return binding
        binding = parent
    return None


def _hierarchy(root):
    result, seen = [], set()

    def visit(binding):
        guid = _sequence._guid(binding)
        if guid in seen:
            raise RuntimeError("The character binding hierarchy contains a cycle.")
        seen.add(guid)
        result.append(binding)
        for child in binding.get_child_possessables():
            visit(child)

    visit(root)
    return result


def _binding_object(binding):
    template = binding.get_object_template()
    if template is not None:
        return template
    cls = binding.get_possessed_object_class()
    return unreal.get_default_object(cls) if cls else None


def _is_character(binding):
    obj = _binding_object(binding)
    if isinstance(obj, (unreal.CameraActor, unreal.Light, unreal.Volume)):
        return False
    if isinstance(obj, (unreal.SkeletalMeshActor, unreal.SkeletalMeshComponent)):
        return True
    if not isinstance(obj, unreal.Actor):
        return False
    if obj.get_components_by_class(unreal.SkeletalMeshComponent):
        return True
    # Blueprint SCS components are not always constructed in actor templates.
    for child in _hierarchy(binding)[1:]:
        if isinstance(_binding_object(child), unreal.SkeletalMeshComponent):
            return True
    # Selected Blueprint actors can also be animated through ordinary keyed
    # components, rather than a skeletal mesh. Selection identifies the rig.
    return obj.get_class().get_path_name().endswith("_C")


def _bound_objects(sequence, binding):
    return list(unreal.LevelSequenceEditorBlueprintLibrary.get_bound_objects(sequence.get_binding_id(binding)))


def _selected_characters(source):
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    selected = list(editor.get_selected_bindings())
    roots = {}
    for binding in selected:
        if binding.sequence == source:
            root = _root(binding)
            if root and _is_character(root):
                roots[_sequence._guid(root)] = root
    if not selected:
        actors = list(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_selected_level_actors())
        for binding in source.get_bindings():
            if not binding.get_parent().is_valid() and _is_character(binding):
                for obj in _bound_objects(source, binding):
                    owner = obj.get_owner() if isinstance(obj, unreal.ActorComponent) else obj
                    if owner in actors:
                        roots[_sequence._guid(binding)] = binding
    if not roots:
        raise RuntimeError("Select one or more character actors or their component tracks in the focused sequence.")
    return list(roots.values())


def _context(source, master):
    if not all(isinstance(seq, unreal.LevelSequence) for seq in (source, master)):
        raise RuntimeError("Open the shot's PREVIS Level Sequence first.")
    source_sections = [sec for sec in _sequence._subsections(master)
                       if sec.is_active() and sec.get_sequence() == source]
    if len(source_sections) != 1:
        raise RuntimeError("The shot master must reference the source exactly once as an active subsection.")
    pattern = re.compile(re.escape(master.get_name()) + r"_ANM_v\d+", re.IGNORECASE)
    targets = [sec for sec in _sequence._subsections(master)
               if sec.is_active() and sec.get_sequence() and pattern.fullmatch(sec.get_sequence().get_name())]
    if len(targets) != 1:
        raise RuntimeError("The shot master must reference exactly one active same-shot ANM sequence.")
    target = targets[0].get_sequence()
    if target == source:
        raise RuntimeError("The selected characters are already in this shot's ANM sequence.")
    for seq in (source, target):
        if seq.is_read_only():
            raise RuntimeError(seq.get_name() + " is read-only in Sequencer.")
    try:
        signatures = (_sequence._time_signature(source, source_sections[0]),
                      _sequence._time_signature(target, targets[0]))
    except RuntimeError as error:
        raise RuntimeError(str(error).replace("camera transfer", "character transfer")) from error
    if signatures[0] != signatures[1]:
        raise RuntimeError("Source and ANM timing differ. Align their frame rates, playback starts and subsection timing first.")
    return dict(source=source, master=master, target=target,
                source_section=source_sections[0], target_section=targets[0])


def _class_path(binding):
    obj = _binding_object(binding)
    return obj.get_class().get_path_name() if obj else ""


def _shape(root):
    tracks = []
    for track in root.get_tracks():
        sections = tuple((sec.get_class().get_path_name(),
                          sec.get_start_frame() if sec.has_start_frame() else None,
                          sec.get_end_frame() if sec.has_end_frame() else None,
                          sec.get_row_index(), sec.is_active()) for sec in track.get_sections())
        tracks.append((track.get_class().get_path_name(), str(track.get_display_name()), sections))
    children = tuple(sorted((_shape(child) for child in root.get_child_possessables()), key=repr))
    return root.get_name(), _class_path(root), tuple(sorted(tracks, key=repr)), children


def _validate_attachment_targets(source, bindings):
    ids = {_sequence._guid(binding) for binding in bindings}
    for binding in bindings:
        for track in binding.get_tracks():
            for section in track.get_sections():
                if isinstance(section, unreal.MovieScene3DConstraintSection) and section.is_active():
                    target = source.resolve_binding_id(section.get_constraint_binding_id())
                    if target.is_valid() and (target.sequence != source or _sequence._guid(target) not in ids):
                        raise RuntimeError("Select the attachment target '" + str(target.get_display_name())
                                           + "' too, or bake that attachment before transferring.")


def _rollback_added(target, before_ids, before_tracks, before_sections):
    # Remove binding-reference entries as well as MovieScene bindings. Native
    # binding.remove() alone leaves possessable/custom references behind.
    subsystem = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem)
    for binding in list(target.get_bindings()):
        if _sequence._guid(binding) not in before_ids:
            subsystem.remove_all_bindings(binding)
    _sequence._restore_added(target, before_ids, before_tracks, before_sections)


def transfer_characters(source, characters, master):
    """Copy a batch atomically, then deactivate just its source tracks."""
    plan = _context(source, master)
    roots = {}
    for binding in characters:
        if binding.sequence != source:
            raise RuntimeError("Every selected character must belong to the focused source sequence.")
        root = _root(binding)
        if not root or not _is_character(root):
            raise RuntimeError("Select Blueprint character actors or skeletal-mesh actors/components.")
        roots[_sequence._guid(root)] = root
    characters = list(roots.values())
    if not characters:
        raise RuntimeError("Select at least one character to transfer.")
    target = plan["target"]
    destination_roots = [b for b in target.get_bindings() if not b.get_parent().is_valid()]
    for root in characters:
        if any(b.get_name() == root.get_name() and _class_path(b) == _class_path(root) for b in destination_roots):
            raise RuntimeError("ANM already contains '" + str(root.get_display_name()) + "'. Review that existing character first.")
    bindings = [b for root in characters for b in _hierarchy(root)]
    tracks = [track for binding in bindings for track in binding.get_tracks()]
    if not tracks:
        raise RuntimeError("The selected characters have no tracks to transfer.")
    for track in tracks:
        if any(section.is_locked() for section in track.get_sections()):
            raise RuntimeError("Unlock the selected character sections before transferring them.")
    _validate_attachment_targets(source, bindings)
    _sequence._focus(plan)
    original_states = [(track, _sequence._track_deactivated(track)) for track in tracks]
    for root in characters:
        root_tracks = [t for b in _hierarchy(root) for t in b.get_tracks()]
        if not root_tracks or all(disabled for track, disabled in original_states if track in root_tracks):
            raise RuntimeError("'" + str(root.get_display_name()) + "' is already deactivated or has no tracks.")
    # A possessable must stay on the same existing world object; never clone
    # level actors as a side effect of moving their Sequencer animation.
    original_objects = set()
    possessable_objects = {}
    for root in characters:
        if root.get_object_template() is None:
            objects = set(_bound_objects(source, root))
            if not objects:
                raise RuntimeError("Could not resolve the existing level object for '" + str(root.get_display_name()) + "'.")
            if objects & original_objects:
                raise RuntimeError("Several selected bindings drive the same level object. Select one binding per character.")
            possessable_objects[_sequence._guid(root)] = objects
            original_objects.update(objects)
    expected = Counter(_shape(root) for root in characters)
    subsystem = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem)
    text = subsystem.copy_bindings(bindings)
    if not text:
        raise RuntimeError("Unreal could not serialize the selected characters.")
    if _sequence._has_binding_tags(text):
        raise RuntimeError("The selection has Sequencer binding tags. Remove those tags before transferring.")
    before_ids = {_sequence._guid(b) for b in target.get_bindings()}
    before_tracks = _sequence._all_tracks(target)
    before_sections = [s for t in before_tracks for s in t.get_sections()]
    original_templates = {b.get_object_template() for b in characters if b.get_object_template() is not None}
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    transaction = unreal.ScopedEditorTransaction("Chr to Anim Seq")
    try:
        with transaction:
            try:
                for seq in (source, target):
                    seq.modify()
                    seq.get_movie_scene().modify()
                _sequence._focus(plan, target=True)
                pasted = list(subsystem.paste_bindings(
                    text, unreal.MovieScenePasteBindingsParams(bindings=[], duplicate_existing_actors=False)) or [])
                new_bindings = [b for b in target.get_bindings() if _sequence._guid(b) not in before_ids]
                copied_roots = [b for b in new_bindings if not b.get_parent().is_valid()]
                if not pasted or len(new_bindings) != len(bindings) or len(copied_roots) != len(characters):
                    raise RuntimeError("Unreal did not paste the complete character/component track hierarchies.")
                copied_objects = set()
                for root in copied_roots:
                    template = root.get_object_template()
                    if template is not None:
                        if template in original_templates:
                            raise RuntimeError("The pasted spawnable did not receive an independent actor template.")
                    else:
                        objects = set(_bound_objects(target, root))
                        if not objects:
                            raise RuntimeError("A pasted character could not be bound to its existing level object.")
                        matches = [original for original in characters
                                   if possessable_objects.get(_sequence._guid(original)) == objects]
                        if len(matches) != 1:
                            raise RuntimeError("A pasted character resolved to an unexpected level object.")
                        # Native paste names possessables after the resolved
                        # actor label. Retain the artist's Sequencer names.
                        root.set_name(matches[0].get_name())
                        root.set_display_name(matches[0].get_display_name())
                        copied_objects.update(objects)
                if copied_objects != original_objects:
                    raise RuntimeError("The pasted level characters did not resolve to the original world objects.")
                if Counter(_shape(b) for b in copied_roots) != expected:
                    raise RuntimeError("The pasted character/component tracks did not match the originals.")
                _validate_attachment_targets(target, new_bindings)
                for track, _ in original_states:
                    _sequence._set_track_deactivated(track, True)
                # Construct/evaluate pasted Control Rigs after native paste
                # repairs their component bindings. A queued refresh would
                # let their "Post Construct" edits become a separate Undo.
                editor.force_update()
                editor.select_bindings(copied_roots)
            except Exception:
                for track, disabled in original_states:
                    _sequence._set_track_deactivated(track, disabled)
                _rollback_added(target, before_ids, before_tracks, before_sections)
                transaction.cancel()
                raise
    except Exception:
        _sequence._focus(plan)
        editor.select_bindings(characters)
        editor.refresh_current_level_sequence()
        raise
    names = [str(b.get_display_name()) for b in copied_roots]
    return dict(success=True, source_path=source.get_path_name(), target_path=target.get_path_name(),
                character_count=len(copied_roots), binding_count=len(new_bindings), character_names=names, saved=False,
                message="Copied " + str(len(copied_roots)) + " character(s) to " + target.get_name()
                + "; source tracks deactivated with their circle-slash controls. Unsaved; review and Save, or Undo.")


def chr_to_anim_seq():
    """Editable Blueprint button entry point using the live selection."""
    global _BUSY
    if _BUSY:
        return dict(success=False, message="A character transfer is already running. Please wait.")
    _BUSY = True
    try:
        editor = unreal.LevelSequenceEditorBlueprintLibrary
        source = editor.get_focused_level_sequence() or editor.get_current_level_sequence()
        if not isinstance(source, unreal.LevelSequence):
            raise RuntimeError("Open and focus the shot's PREVIS sequence first.")
        result = transfer_characters(source, _selected_characters(source), _sequence._master_for(source))
        unreal.log(LOG_PREFIX + " " + result["message"])
        return result
    except Exception as error:
        message = "Character transfer failed: " + str(error)
        unreal.log_warning(LOG_PREFIX + " " + message)
        return dict(success=False, message=message)
    finally:
        _BUSY = False
