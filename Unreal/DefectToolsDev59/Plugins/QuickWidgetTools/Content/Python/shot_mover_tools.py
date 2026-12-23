"""Move a shot using persistent Sequencer attachments and a level pivot.

The three entry points are intentionally called by editable Python Command
nodes in Anim Tools. Operations are transactional and leave assets unsaved.
Only the mover's constant transform is baked; authored animation is untouched.
"""

from __future__ import annotations

import json
import re
import uuid
import warnings

import unreal

from previs_camera_tools import _guid, _subsections, _track_deactivated, _set_track_deactivated


EDITOR = unreal.LevelSequenceEditorBlueprintLibrary
ASSETS = unreal.EditorAssetLibrary
MOVER_ASSETS = ("/Game/BluePrints/Tools/WorldMover/BP_WorldMover",
                "/QuickWidgetTools/Misc/BP_WorldMover")
BASE_TAG = "QuickWidgetTools.ShotMover.Base"
SHOT_TAG = "QuickWidgetTools.ShotMover.Shot="
SESSION_TAG = "QuickWidgetTools.ShotMover.Session="
DATA_TAG = "QuickWidgetTools.ShotMover.Data="
SEQUENCE_TAG = "QuickWidgetTools.ShotMover.Sequence="
ATTACHED_TAG = "QuickWidgetTools.ShotMover.Attached"
MOVER_KEY = "QuickWidgetTools.ShotMover.Binding"
SESSION_KEY = "QuickWidgetTools.ShotMover.Session"
_BUSY = globals().get("_BUSY", False)


def _world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def _actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def _capture_pilot(master, sequences, discarded_actor=None):
    """Remember the existing pilot by binding, not a respawnable actor name."""
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor = level.get_pilot_level_actor()
    if actor is None or actor == discarded_actor:
        return None
    bindings, seen = [], set()
    for sequence in [master, *sequences]:
        if sequence.get_path_name() in seen:
            continue
        seen.add(sequence.get_path_name())
        for binding in sequence.get_bindings():
            # GetBoundObjects resolves from the focused sequence. All mover
            # operations require master focus, so make IDs relative to root.
            binding_id = master.get_portable_binding_id(master, binding)
            if actor in EDITOR.get_bound_objects(binding_id):
                bindings.append(binding_id)
    return {"master": master, "actor": actor, "bindings": bindings}


def _restore_pilot(state):
    if state is None:
        return
    if (EDITOR.get_current_level_sequence() != state["master"]
            or EDITOR.get_focused_level_sequence() != state["master"]):
        raise RuntimeError("The shot changed while restoring its viewport pilot.")
    actors = []
    for binding_id in state["bindings"]:
        for actor in EDITOR.get_bound_objects(binding_id):
            if isinstance(actor, unreal.Actor) and actor not in actors:
                actors.append(actor)
    old_actor = state["actor"]
    if len(actors) == 1:
        target = actors[0]
    elif unreal.SystemLibrary.is_valid(old_actor) and (not actors or old_actor in actors):
        target = old_actor
    else:
        raise RuntimeError("The shot operation finished, but its original viewport pilot could not be resolved uniquely. Re-pilot the shot camera.")
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if level.get_pilot_level_actor() != target:
        level.pilot_level_actor(target)
        if level.get_pilot_level_actor() != target:
            raise RuntimeError("The shot operation finished, but Unreal could not restore its original viewport pilot.")


def _master():
    master = EDITOR.get_current_level_sequence()
    if master is None or EDITOR.get_focused_level_sequence() != master:
        raise RuntimeError("Open and focus the shot master sequence first.")
    if EDITOR.is_playing():
        raise RuntimeError("Pause Sequencer before using Shot Mover.")
    if master.is_read_only():
        raise RuntimeError("The shot master is read-only.")
    if not _subsections(master):
        raise RuntimeError("The open sequence has no subsequences. Open the shot master.")
    return master


def _read(sequence, key):
    # Actor tags are serialized and transactional. Package metadata in UE 5.8
    # is FMetaData, so it cannot provide reliable editor Undo for session state.
    if key == SESSION_KEY:
        base = _base(sequence, required=False)
        tags = [str(x) for x in base.tags] if base else []
        return {"version": 1, "session": _session(base),
                "sequences": [x[len(SEQUENCE_TAG):] for x in tags if x.startswith(SEQUENCE_TAG)]} if ATTACHED_TAG in tags else None
    found = []
    for binding in sequence.get_bindings():
        template = binding.get_object_template()
        if isinstance(template, unreal.Actor):
            found.extend(json.loads(str(t)[len(DATA_TAG):]) for t in template.tags if str(t).startswith(DATA_TAG))
    if len(found) > 1:
        raise RuntimeError("Multiple sequence movers exist in " + sequence.get_name() + ".")
    return found[0] if found else None


def _write(sequence, key, value):
    if key == SESSION_KEY:
        base = _base(sequence)
        base.modify()
        tags = [str(x) for x in base.tags if str(x) != ATTACHED_TAG and not str(x).startswith(SEQUENCE_TAG)]
        if value:
            tags += [ATTACHED_TAG] + [SEQUENCE_TAG + p for p in value["sequences"]]
        base.tags = tags
        return
    for binding in sequence.get_bindings():
        template = binding.get_object_template()
        if not isinstance(template, unreal.Actor):
            continue
        old = [x for x in template.tags if str(x).startswith(DATA_TAG)]
        if old or (value and _guid(binding) == value["mover"]):
            template.modify()
            template.tags = [str(x) for x in template.tags if not str(x).startswith(DATA_TAG)] + ([DATA_TAG + json.dumps(value, separators=(",", ":"))] if value else [])


def _binding(sequence, guid):
    matches = [b for b in sequence.get_bindings() if _guid(b) == guid]
    if len(matches) != 1:
        raise RuntimeError("A Shot Mover binding was edited or removed in " + sequence.get_name() + ".")
    return matches[0]


def _base(master, required=True):
    tag = SHOT_TAG + master.get_path_name()
    matches = [a for a in _actors().get_all_level_actors()
               if BASE_TAG in [str(x) for x in a.tags] and tag in [str(x) for x in a.tags]]
    if len(matches) > 1:
        raise RuntimeError("Multiple base movers belong to this shot. Keep just one before continuing.")
    if not matches and required:
        raise RuntimeError("Use Spawn Shot Mover first. The base must be in the current level.")
    return matches[0] if matches else None


def _session(base):
    values = [str(x)[len(SESSION_TAG):] for x in base.tags if str(x).startswith(SESSION_TAG)]
    if len(values) != 1:
        raise RuntimeError("The base mover's session tag is missing or ambiguous.")
    return values[0]


def _unit_scale(transform):
    return all(abs(float(v) - 1.0) < 1e-6 for v in transform.scale3d.to_tuple())


def _check_instance_origins(sequences):
    """Reject level playback clients whose origin attachments would bypass."""
    paths = {sequence.get_path_name() for sequence in sequences}
    for actor in _actors().get_all_level_actors():
        if not isinstance(actor, unreal.LevelSequenceActor):
            continue
        sequence = actor.get_sequence()
        if sequence is None or sequence.get_path_name() not in paths:
            continue
        if not actor.get_editor_property("override_instance_data"):
            continue
        data = actor.get_editor_property("default_instance_data")
        if data is None:
            continue
        # Custom data can override the native transform-origin interface. Its
        # Blueprint event alone cannot tell us what an arbitrary native class
        # returns, so do not guess about its contribution to the shot.
        if data.get_class() != unreal.DefaultLevelSequenceInstanceData.static_class():
            raise RuntimeError(actor.get_actor_label() + " uses custom sequence instance data. Reset that override before adding Shot Mover.")
        origin_actor = data.get_editor_property("transform_origin_actor")
        origin = (origin_actor.get_actor_transform() if origin_actor is not None
                  else data.get_editor_property("transform_origin"))
        values = (*origin.translation.to_tuple(), *origin.rotation.rotator().to_tuple())
        # Native transform origins ignore scale, just as the mover does.
        if any(abs(float(value)) > 1e-6 for value in values):
            raise RuntimeError(actor.get_actor_label() + " uses a level sequence transform origin. Bake/reset that origin before adding Shot Mover.")


def _sequences(master):
    result, seen = [], set()

    def visit(sequence, stack):
        path = sequence.get_path_name()
        if path in stack:
            raise RuntimeError("The shot contains a recursive subsequence reference.")
        if path in seen:
            raise RuntimeError("The shot uses " + sequence.get_name() + " more than once. Make unique sequence instances first.")
        seen.add(path)
        if sequence.is_read_only():
            raise RuntimeError(sequence.get_name() + " is read-only.")
        if sequence != master:
            result.append(sequence)
        for section in _subsections(sequence):
            child = section.get_sequence()
            if child is not None:
                text = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem).copy_sections([section])
                mask = re.search(r"OriginOverrideMask=\(Mask=(\d+)\)", text)
                if mask and int(mask.group(1)):
                    channels = [c for c in section.get_all_channels() if str(c.get_name()).startswith("Override.")]
                    for index, channel in enumerate(channels):
                        if int(mask.group(1)) & (1 << index) and (channel.get_num_keys() or abs(channel.get_default()) > 1e-9):
                            raise RuntimeError(child.get_name() + " uses a subsequence transform origin. Bake/reset that origin before adding Shot Mover.")
                visit(child, stack | {path})

    visit(master, set())
    _check_instance_origins([master, *result])
    # Shot-level actor bindings move too, if present.
    if any(isinstance(b.get_object_template(), unreal.Actor) for b in master.get_bindings()):
        result.insert(0, master)
    return result


def _unbounded(section):
    section.set_start_frame_bounded(False)
    section.set_end_frame_bounded(False)
    section.set_completion_mode(unreal.MovieSceneCompletionMode.RESTORE_STATE)


def _attach(binding, target):
    old_tracks = list(binding.get_tracks())
    deactivated = bool(old_tracks) and all(_track_deactivated(t) for t in old_tracks)
    track = binding.add_track(unreal.MovieScene3DAttachTrack)
    section = track.add_section()
    _unbounded(section)
    section.set_constraint_binding_id(binding.sequence.get_binding_id(target))
    for prefix in ("attachment", "detachment"):
        rules = unreal.AttachmentRule if prefix == "attachment" else unreal.DetachmentRule
        for axis in ("location", "rotation", "scale"):
            section.set_editor_property(prefix + "_" + axis + "_rule", rules.KEEP_RELATIVE)
    if deactivated:
        _set_track_deactivated(track, True)
    return track


def _transform_section(binding):
    tracks = [t for t in binding.get_tracks() if isinstance(t, unreal.MovieScene3DTransformTrack)]
    if len(tracks) != 1 or len(tracks[0].get_sections()) != 1:
        raise RuntimeError("Keep the sequence mover's single constant Transform section intact.")
    section = tracks[0].get_sections()[0]
    if section.has_start_frame() or section.has_end_frame():
        raise RuntimeError("Keep the sequence mover Transform section unbounded.")
    channels = list(section.get_channels_by_type(unreal.MovieSceneScriptingDoubleChannel))
    if len(channels) != 9 or any(c.get_num_keys() for c in channels):
        raise RuntimeError("Sequence movers must use constant transforms. Move the base, without keying the movers.")
    if not section.is_active() or _track_deactivated(tracks[0]):
        raise RuntimeError("The sequence mover Transform track is deactivated.")
    blend = section.get_blend_type()
    if not blend.get_editor_property("is_valid") or blend.get_editor_property("blend_type") != unreal.MovieSceneBlendType.ABSOLUTE:
        raise RuntimeError("Keep the sequence mover Transform section on Absolute blending.")
    # The mask is private in 5.8. Native serialization exposes it without
    # changing the asset; omitted means the class default, all nine axes.
    text = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem).copy_sections([section])
    mask = re.search(r"(?m)^\s*TransformMask=\(Mask=(\d+)\)\s*$", text)
    if mask and int(mask.group(1)) != 0x1ff:
        raise RuntimeError("Keep all nine sequence mover Transform channels enabled, without a weight channel.")
    return section, channels


def _get_transform(binding):
    _, channels = _transform_section(binding)
    values = [float(c.get_default()) for c in channels]
    transform = unreal.Transform(location=unreal.Vector(*values[:3]),
                                 rotation=unreal.Rotator(pitch=values[4], yaw=values[5], roll=values[3]),
                                 scale=unreal.Vector(*values[6:]))
    if not _unit_scale(transform):
        raise RuntimeError("Keep sequence mover scale at 1,1,1. Translation and rotation are supported.")
    return transform


def _set_transform(binding, transform):
    section, channels = _transform_section(binding)
    rotation = transform.rotation.rotator()
    values = (*transform.translation.to_tuple(), rotation.roll, rotation.pitch, rotation.yaw,
              *transform.scale3d.to_tuple())
    section.modify()
    for channel, value in zip(channels, values):
        channel.set_default(value)
    template = binding.get_object_template()
    template.modify()
    if template.root_component is not None:
        template.root_component.modify()
    template.set_actor_transform(transform, False, True)


def _mover_class():
    for path in MOVER_ASSETS:
        blueprint = unreal.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if blueprint is not None:
            return blueprint.generated_class()
    raise RuntimeError("BP_WorldMover could not be found in the project or QuickWidgetTools.")


def _new_mover(sequence, cls):
    # The sequence extension works without changing focused sequence. In 5.8
    # the newer subsystem API requires every target sequence to be focused.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        binding = sequence.add_spawnable_from_class(cls)
    if not binding.is_valid() or not isinstance(binding.get_object_template(), unreal.Actor):
        raise RuntimeError("Could not create a sequence WorldMover in " + sequence.get_name() + ".")
    binding.set_name("ShotWorldMover")
    binding.set_display_name("ShotWorldMover")
    track = binding.add_track(unreal.MovieScene3DTransformTrack)
    _unbounded(track.add_section())
    template = binding.get_object_template()
    template.modify()
    template.set_actor_hidden_in_game(True)
    unreal.get_default_object(unreal.SystemLibrary).call_method("SetBoolPropertyByName", (template, "bHiddenEd", True))
    for component in template.get_components_by_class(unreal.PrimitiveComponent):
        component.modify()
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_cast_shadow(False)
        component.set_visibility(False, True)
    _set_transform(binding, unreal.Transform())
    return binding


def _attachment_tracks(binding):
    return [t for t in binding.get_tracks() if isinstance(t, unreal.MovieScene3DAttachTrack)]


def _check_tool_attachment(binding, track, target, allow_deactivated=False):
    """Validate the exact constant attachment authored by this tool."""
    sections = list(track.get_sections())
    if len(sections) != 1:
        raise RuntimeError("Keep the Shot Mover's single attachment section intact in " + binding.sequence.get_name() + ".")
    section = sections[0]
    if (not section.is_active() or (not allow_deactivated and _track_deactivated(track))
            or section.has_start_frame() or section.has_end_frame()):
        raise RuntimeError("The Shot Mover attachment must stay active and unbounded in " + binding.sequence.get_name() + ".")
    if binding.sequence.resolve_binding_id(section.get_constraint_binding_id()) != target:
        raise RuntimeError("A Shot Mover attachment was rebound to a different parent.")
    for prefix in ("attachment", "detachment"):
        rules = unreal.AttachmentRule if prefix == "attachment" else unreal.DetachmentRule
        for axis in ("location", "rotation", "scale"):
            if section.get_editor_property(prefix + "_" + axis + "_rule") != rules.KEEP_RELATIVE:
                raise RuntimeError("Keep Shot Mover attachment and detachment rules on Keep Relative.")
    if any(str(section.get_editor_property("attach_" + field + "_name")) not in ("", "None")
           for field in ("component", "socket")):
        raise RuntimeError("Keep Shot Mover attachments on the actor root, without a component or socket override.")


def _check_actor(template, name):
    components = list(template.get_components_by_class(unreal.SceneComponent))
    class_path = template.get_class().get_path_name()
    if not class_path.startswith("/Script/"):
        blueprint = unreal.load_asset(class_path.split(".", 1)[0])
        if isinstance(blueprint, unreal.Blueprint):
            subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
            library = unreal.SubobjectDataBlueprintFunctionLibrary
            for handle in subsystem.k2_gather_subobject_data_for_blueprint(blueprint):
                data = library.get_data(handle)
                component = library.get_associated_object(data)
                if isinstance(component, unreal.SceneComponent) and component not in components:
                    components.append(component)
    root = template.root_component
    if root is not None:
        # Absolute scale alone is safe because every tool mover is unit scale.
        if any(root.get_editor_property("absolute_" + p) for p in ("location", "rotation")):
            raise RuntimeError(name + " uses an absolute root transform; convert it to a relative transform first.")
    for component in components:
        if component.get_editor_property("absolute_location") or component.get_editor_property("absolute_rotation"):
            raise RuntimeError(name + " has a component with an absolute position/rotation. Use relative transforms before moving this shot.")
        if isinstance(component, unreal.PrimitiveComponent) and component.get_editor_property("body_instance").get_editor_property("simulate_physics"):
            raise RuntimeError(name + " simulates physics. Disable simulation before moving the shot.")


def _warn_attachment(binding, reason):
    unreal.log_warning(
        f"[ShotMover] {binding.sequence.get_name()} / {binding.get_name()} "
        f"kept its existing attachment ({reason}). No mover track added. "
        "Check that this actor follows the shot before saving.")


def _plan(sequence, master):
    data = _read(sequence, MOVER_KEY)
    if data and data["master"] != master.get_path_name():
        raise RuntimeError(sequence.get_name() + " already belongs to another shot's mover.")
    if data and data.get("base"):
        raise RuntimeError(sequence.get_name() + " is already attached. Use Detach Shot Mover first.")
    mover = _binding(sequence, data["mover"]) if data else None
    if mover:
        _get_transform(mover)
        if _attachment_tracks(mover):
            raise RuntimeError("The sequence mover already has an attachment. Inspect " + sequence.get_name() + ".")
    spawnables = {_guid(b): b for b in sequence.get_bindings()
                  if isinstance(b.get_object_template(), unreal.Actor) and b != mover}
    roots, edges = [], {}
    for guid, binding in spawnables.items():
        template = binding.get_object_template()
        _check_actor(template, binding.get_name())
        root = template.root_component
        has_parent = root is not None and root.get_attach_parent() is not None
        tracks = _attachment_tracks(binding)
        # Only unparented actors may get a new track. An authored attachment
        # remains the artist's even if its target is missing or it is muted.
        if not tracks and not has_parent:
            roots.append(binding)
            continue
        if mover and any(
                sequence.resolve_binding_id(s.get_constraint_binding_id()) == mover
                for track in tracks for s in track.get_sections()):
            if has_parent or len(tracks) != 1:
                raise RuntimeError(binding.get_name() + " has additional attachments alongside Shot Mover.")
            # Fully deactivated PREVIS actors keep their tool track disabled.
            # It is still the same persistent parent in the next move session.
            _check_tool_attachment(binding, tracks[0], mover, allow_deactivated=True)
            continue
        if has_parent:
            _warn_attachment(binding, "template parent outside Sequencer")
            continue
        active = [s for t in tracks if not _track_deactivated(t) for s in t.get_sections() if s.is_active()]
        if not active:
            _warn_attachment(binding, "no active attachment section")
            continue
        if (len(active) != 1
                or (active[0].has_start_frame() and active[0].get_start_frame() > sequence.get_playback_start())
                or (active[0].has_end_frame() and active[0].get_end_frame() < sequence.get_playback_end())):
            _warn_attachment(binding, "timed or changing parent")
            continue
        section = active[0]
        target = sequence.resolve_binding_id(section.get_constraint_binding_id())
        if not target.is_valid():
            _warn_attachment(binding, "parent binding does not resolve in this sequence")
        elif target.sequence != sequence:
            _warn_attachment(binding, "parent in " + target.sequence.get_name())
        elif _guid(target) not in spawnables:
            _warn_attachment(binding, target.get_name() + " is not a spawnable actor")
        else:
            edges[guid] = _guid(target)
    for guid in edges:
        seen, node = set(), guid
        while node in edges:
            if node in seen:
                raise RuntimeError("An attachment cycle exists in " + sequence.get_name() + ".")
            seen.add(node)
            node = edges[node]
    return sequence, data, mover, roots


def _needs_explicit_unbind():
    # Since UE 5.9 BindingProxy.remove() also clears the object's references.
    # RemoveAllBindings now requires a live possessable in the focused sequence.
    version = unreal.SystemLibrary.get_engine_version().split(".")
    return (int(version[0]), int(version[1])) < (5, 9)


def _remove_binding(binding):
    if _needs_explicit_unbind() and binding.get_object_template() is None:
        unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem).remove_all_bindings(binding)
    binding.remove()


def _refresh_preview(unbind=()):
    # Evaluation may destroy/recreate transient actors and construct Control
    # Rigs. Those preview changes must not be recorded in the artist's Undo:
    # resurrecting them leaves actors outside Sequencer's spawn register.
    preview = unreal.ScopedEditorTransaction("Refresh Shot Mover Preview")
    with preview:
        try:
            # RemoveAllBindings also globally restores preanimated actors.
            # The authored transaction already captured each Sequence before
            # removing its row; defer this cleanup to the discarded preview
            # transaction so Undo restores references without reviving actors.
            if unbind and _needs_explicit_unbind():
                subsystem = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem)
                for binding in unbind:
                    subsystem.remove_all_bindings(binding)
            EDITOR.force_update()
        finally:
            preview.cancel()


def _run(action):
    global _BUSY
    if _BUSY:
        raise RuntimeError("A Shot Mover operation is already running.")
    _BUSY = True
    try:
        return action()
    except Exception as exc:
        unreal.log_error("[ShotMover] " + str(exc))
        raise
    finally:
        _BUSY = False


def spawn_shot_mover():
    """Spawn the level pivot 300 Unreal units ahead of the viewport camera."""
    return _run(_spawn)


def _spawn():
    master = _master()
    if _read(master, SESSION_KEY):
        raise RuntimeError("This shot is already attached. Detach it before spawning another base.")
    existing = _base(master, required=False)
    if existing:
        _actors().set_selected_level_actors([existing])
        return existing
    info = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_level_viewport_camera_info()
    if info is None:
        raise RuntimeError("No level viewport camera is available.")
    location, rotation = info
    position = location + unreal.MathLibrary.get_forward_vector(rotation) * 300.0
    with unreal.ScopedEditorTransaction("Spawn Shot Mover"):
        base = _actors().spawn_actor_from_class(_mover_class(), position, unreal.Rotator())
        if base is None or base.root_component is None:
            raise RuntimeError("BP_WorldMover could not be spawned into the current level.")
        base.modify()
        base.set_actor_label("BaseWorldMover_" + master.get_name())
        base.tags = list(base.tags) + [BASE_TAG, SHOT_TAG + master.get_path_name(), SESSION_TAG + uuid.uuid4().hex]
        base.set_actor_hidden_in_game(True)
        for component in base.get_components_by_class(unreal.PrimitiveComponent):
            component.modify()
            component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            component.set_cast_shadow(False)
        _actors().set_selected_level_actors([base])
    unreal.log("[ShotMover] Spawned the base 300 units ahead of the viewport camera. Place the pivot, then attach.")
    return base


def attach_shot_to_mover():
    """Attach spawnable hierarchies without changing their authored animation."""
    return _run(_attach_shot)


def _attach_shot():
    master = _master()
    if _read(master, SESSION_KEY):
        raise RuntimeError("This shot is already attached to a base mover.")
    base = _base(master)
    if not _unit_scale(base.get_actor_transform()) or base.get_attach_parent_actor() is not None:
        raise RuntimeError("The base must be unparented with scale 1,1,1. Translation and rotation are supported.")
    plans = [_plan(sequence, master) for sequence in _sequences(master)]
    for sequence, _, _, _ in plans:
        for binding in sequence.get_bindings():
            if binding.get_object_template() is None and base in sequence.locate_bound_objects(binding, _world()):
                raise RuntimeError("The base is already bound in " + sequence.get_name() + ". Remove that manual binding before attaching the shot.")
    cls = _mover_class()
    session = _session(base)
    pilot = _capture_pilot(master, [s for s, _, _, _ in plans])
    created, added_tracks, old_transforms, old_metadata = [], [], [], []
    try:
        with unreal.ScopedEditorTransaction("Attach Shot To Mover"):
            for sequence, data, mover, roots in plans:
                sequence.modify()
                sequence.get_movie_scene().modify()
                old_metadata.append((sequence, data))
                if mover is None:
                    mover = _new_mover(sequence, cls)
                    created.append(mover)
                    data = {"version": 1, "master": master.get_path_name(), "mover": _guid(mover)}
                old_world = _get_transform(mover)
                old_transforms.append((mover, old_world))
                base_binding = sequence.add_possessable(base)
                base_binding.set_name("BaseWorldMover")
                created.append(base_binding)
                for root in roots:
                    added_tracks.append((root, _attach(root, mover)))
                added_tracks.append((mover, _attach(mover, base_binding)))
                _set_transform(mover, old_world.make_relative(base.get_actor_transform()))
                data = dict(data, base=_guid(base_binding), session=session)
                _write(sequence, MOVER_KEY, data)
            _write(master, SESSION_KEY, {"version": 1, "session": session,
                                         "sequences": [s.get_path_name() for s, _, _, _ in plans]})
            _actors().set_selected_level_actors([base])
        _refresh_preview()
    except Exception:
        # Restore additions explicitly; never undo a possibly unrelated editor transaction.
        for binding, track in reversed(added_tracks):
            if binding.is_valid():
                binding.remove_track(track)
        for binding, transform in old_transforms:
            if binding.is_valid():
                _set_transform(binding, transform)
        for binding in reversed(created):
            if binding.is_valid():
                _remove_binding(binding)
        for sequence, data in old_metadata:
            _write(sequence, MOVER_KEY, data)
        _write(master, SESSION_KEY, None)
        _refresh_preview()
        try:
            _restore_pilot(pilot)
        except Exception as pilot_error:
            # Preserve the original failure while still reporting view damage.
            unreal.log_warning("[ShotMover] Could not restore the viewport after rollback: " + str(pilot_error))
        raise
    _restore_pilot(pilot)
    unreal.log("[ShotMover] Attached " + str(len(plans)) + " sequences. Move or rotate the selected base; then Detach Shot Mover. Unsaved; Undo is available.")
    return {"base": base, "sequences": len(plans)}


def detach_shot_mover():
    """Bake the mover offset into each sequence and delete only the level base."""
    return _run(_detach_shot)


def _detach_shot():
    master = _master()
    base = _base(master)
    state = _read(master, SESSION_KEY)
    if not state:
        with unreal.ScopedEditorTransaction("Remove Unattached Shot Mover"):
            _actors().destroy_actor(base)
        return {"sequences": 0}
    if state["session"] != _session(base):
        raise RuntimeError("The base does not belong to this attachment session.")
    if not _unit_scale(base.get_actor_transform()):
        raise RuntimeError("Restore the base scale to 1,1,1 before detaching. Use translation and rotation only.")
    plans = []
    for path in state["sequences"]:
        sequence = unreal.find_object(None, path) or unreal.load_asset(path)
        if sequence is None or sequence.is_read_only():
            raise RuntimeError("An attached sequence is missing or read-only: " + path)
        data = _read(sequence, MOVER_KEY)
        if not data or data.get("session") != state["session"]:
            raise RuntimeError("The saved mover session was edited in " + sequence.get_name() + ".")
        mover, base_binding = _binding(sequence, data["mover"]), _binding(sequence, data["base"])
        tracks = _attachment_tracks(mover)
        if len(tracks) != 1 or len(tracks[0].get_sections()) != 1:
            raise RuntimeError("The sequence mover attachment was edited in " + sequence.get_name() + ".")
        _check_tool_attachment(mover, tracks[0], base_binding)
        world_transform = _get_transform(mover).multiply(base.get_actor_transform())
        plans.append((sequence, data, mover, base_binding, tracks[0], world_transform))
    pilot = _capture_pilot(master, [s for s, _, _, _, _, _ in plans], discarded_actor=base)
    with unreal.ScopedEditorTransaction("Detach Shot Mover"):
        for sequence, data, mover, base_binding, track, world_transform in plans:
            sequence.modify()
            sequence.get_movie_scene().modify()
            mover.remove_track(track)
            _set_transform(mover, world_transform)
            base_binding.remove()
            _write(sequence, MOVER_KEY, {k: v for k, v in data.items() if k not in ("base", "session")})
        _write(master, SESSION_KEY, None)
        if not _actors().destroy_actor(base):
            raise RuntimeError("Offsets were baked, but the base could not be deleted. Undo to restore the session.")
    _refresh_preview([b for _, _, _, b, _, _ in plans])
    _restore_pilot(pilot)
    unreal.log("[ShotMover] Baked the final shot offset and removed the base. Sequence movers remain. Unsaved; Undo is available.")
    return {"sequences": len(plans)}
