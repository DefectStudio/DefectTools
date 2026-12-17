"""Flatten one Sequencer Control Rig track through a transient animation."""

import math
import os
from pathlib import Path
import tempfile

import unreal
from world_space_motion_local_keys import _Control, _channel_slot

_EDITOR = unreal.LevelSequenceEditorBlueprintLibrary
_RIG = unreal.ControlRigSequencerLibrary
_TICKS = unreal.MovieSceneTimeUnit.TICK_RESOLUTION
_LINEAR = unreal.MovieSceneKeyInterpolation.LINEAR
_REAL_CHANNELS = (unreal.MovieSceneScriptingFloatChannel,
                  unreal.MovieSceneScriptingDoubleChannel)
_DISCRETE_CHANNELS = (unreal.MovieSceneScriptingBoolChannel,
                      unreal.MovieSceneScriptingByteChannel,
                      unreal.MovieSceneScriptingIntegerChannel)


def _require(condition, message):
    if not condition:
        raise LayerBakeError(message)


class LayerBakeError(RuntimeError):
    """The selected layer stack could not be flattened safely."""


def _time(key):
    time = key.get_time(time_unit=_TICKS)
    return int(time.frame_number.value) + float(time.sub_frame)


def _channels(section):
    result = {}
    for channel in section.get_all_channels():
        name = str(channel.channel_name)
        _require(name not in result, f"Duplicate Control Rig channel {name}.")
        result[name] = channel
    return result


def _outside_playback(originals, base, first, terminal):
    has_terminal = False
    has_after = False
    for section in originals:
        for channel in section.get_all_channels():
            for key in channel.get_keys():
                tick = _time(key)
                if tick < first or tick > terminal:
                    _require(section == base,
                             f"Additive layer key {channel.channel_name} at tick {tick:g} is outside "
                             "focused playback. Extend playback to cover it and Save again.")
                has_terminal |= tick == terminal
                has_after |= tick > terminal
    return has_terminal, has_after


def _export(sequence, binding, start, end):
    animation = unreal.AnimSequence()
    options = unreal.AnimSeqExportOption()
    settings = {
        "export_transforms": True,
        "export_morph_targets": False,
        "export_attribute_curves": False,
        "export_material_curves": False,
        "record_in_world_space": False,
        "evaluate_all_skeletal_mesh_components": True,
        "use_custom_time_range": True,
        "custom_start_frame": unreal.FrameNumber(start),
        "custom_end_frame": unreal.FrameNumber(end),
        "custom_display_rate": sequence.get_display_rate(),
        "use_custom_frame_rate": True,
        "custom_frame_rate": sequence.get_display_rate(),
    }
    for name, value in settings.items():
        options.set_editor_property(name, value)
    _require(_RIG.export_anim_sequence_from_sequencer(animation, options, binding, False),
             "Unreal could not export the evaluated layers to a transient animation.")
    count = unreal.AnimationLibrary.get_num_keys(animation)
    _require(count == end - start + 1,
             f"Unreal exported {count} samples for the expected {end - start + 1} frames.")
    return animation, count


def _clone_section(sequence, track, base):
    # The first section gets bool, enum and space curves. A new additive
    # section cannot acquire those merely by changing its blend type.
    configured = os.environ.get("QUICKWIDGET_CACHE_ROOT")
    root = Path(configured) if configured else Path(tempfile.gettempdir())
    if configured:
        root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="world_layer_", dir=root) as directory:
        task = unreal.AssetExportTask()
        path = Path(directory) / "base.copy"
        task.object = base
        task.exporter = unreal.ObjectExporterT3D()
        task.filename = str(path)
        task.automated = True
        task.prompt = False
        _require(unreal.Exporter.run_asset_export_task(task) and path.is_file(),
                 "Unreal could not stage the base Control Rig section for cloning.")
        raw = path.read_bytes()
        text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
    subsystem = unreal.get_editor_subsystem(unreal.LevelSequenceEditorSubsystem)
    params = unreal.MovieScenePasteSectionsParams()
    params.tracks = [track]
    params.track_row_indices = [base.get_row_index()]
    if base.has_start_frame():
        import world_space_motion as motion
        rate = motion._rate(sequence.get_tick_resolution())
        tick = motion._round(base.get_start_frame_seconds() * rate)
        params.time = unreal.FrameTime(frame_number=unreal.FrameNumber(tick))
    originals = set(track.get_sections())
    try:
        sections = subsystem.paste_sections(text, params)
        _require(sections and len(sections) == 1 and sections[0] not in originals,
                 "Unreal could not clone the base Control Rig section.")
        return sections[0]
    except BaseException:
        for section in track.get_sections():
            if section not in originals:
                track.remove_section(section)
        raise

def _projectors(rig, originals, stage):
    hierarchy = rig.get_hierarchy()
    keys = {str(key.name): key for key in hierarchy.get_controls()}
    channels = _channels(stage)
    for section in originals:
        for name, channel in _channels(section).items():
            if name == "Weight":
                continue
            if name not in channels or not isinstance(channel, _REAL_CHANNELS + _DISCRETE_CHANNELS):
                _require(not channel.get_keys(),
                         f"Layer channel {name} cannot be projected. Keyed control spaces or "
                         "constraints require an explicit Control Rig bake before Apply.")

    transforms, scalars = {}, {}
    for name, channel in channels.items():
        if name == "Weight":
            continue
        control_name, _, suffix = name.partition(".")
        key = keys.get(control_name)
        _require(key is not None, f"Layer channel {name} has no matching Control Rig control.")
        kind = hierarchy.get_control_settings(key).control_type
        if kind == unreal.RigControlType.BOOL:
            scalars[name] = (key, "bool", None)
        elif kind == unreal.RigControlType.INTEGER:
            scalars[name] = (key, "int", None)
        elif kind in (unreal.RigControlType.FLOAT, unreal.RigControlType.SCALE_FLOAT):
            scalars[name] = (key, "float", None)
        elif kind == unreal.RigControlType.VECTOR2D:
            axis = {"x": "x", "y": "y"}.get(suffix.rsplit(".", 1)[-1].lower())
            _require(axis is not None, f"Unsupported vector channel {name}.")
            scalars[name] = (key, "vector", axis)
        else:
            control = transforms.get(control_name)
            if control is None:
                control = transforms[control_name] = _Control(hierarchy, key)
            if kind == getattr(unreal.RigControlType, "TRANSFORM_NO_SCALE", None) and suffix.startswith("Scale."):
                continue
            slot = _channel_slot(suffix, control.groups)
            _require(slot is not None and slot not in control.channels,
                     f"Unsupported transform channel {name}.")
            control.channels[slot] = name
    return transforms, scalars


def _sample(ctx, ticks, projectors):
    import world_space_motion as motion

    sequence, rig = ctx["sequence"], ctx["rig"]
    controls = ctx["data"]["controls"]
    transforms, scalars = projectors
    names = ctx["data"].get("bone_names") or list(ctx.get("bone_samples", ()))
    _require(controls and names, "Layer verification requires captured controls and body bones.")
    hierarchy = rig.get_hierarchy()
    booleans = {}
    frames = [unreal.FrameNumber(tick) for tick in ticks]
    for name, (key, kind, _) in scalars.items():
        if kind == "bool":
            values = _RIG.get_local_control_rig_bools(sequence, rig, key.name, frames, _TICKS)
            _require(len(values) == len(ticks), f"Unreal could not evaluate boolean channel {name}.")
            booleans[name] = values
    values, evidence = [], []
    cancel = ctx.get("check_cancelled", lambda: None)
    component = ctx["component"]
    space = unreal.RelativeTransformSpace.RTS_WORLD
    for index, tick in enumerate(ticks):
        cancel()
        motion._evaluate(tick, ctx.get("evaluator"))
        evaluated = motion._read_world(rig, component, controls)
        evidence.append((evaluated, [motion._transform_data(component.get_socket_transform(name, space))
                                     for name in names]))
        row = {name: data[index] for name, data in booleans.items()}
        for name, (key, kind, axis) in scalars.items():
            if kind != "bool":
                value = hierarchy.get_control_value(key)
                if kind == "int":
                    row[name] = hierarchy.get_int_from_control_value(value)
                elif kind == "float":
                    row[name] = hierarchy.get_float_from_control_value(value)
                else:
                    row[name] = getattr(hierarchy.get_vector2d_from_control_value(value), axis)
        for control in transforms.values():
            reference = control.angles(hierarchy) if "Rotation" in control.groups else None
            for slot, value in control.values(hierarchy, reference).items():
                row[control.channels[slot]] = value
        _require(all(math.isfinite(value) for value in row.values()),
                 f"Nonfinite Control Rig channel at focused tick {tick}.")
        values.append(row)
    return values, evidence, names


def _record_handles(section, first, last):
    import world_space_motion as motion

    records = {}
    for name, channel in _channels(section).items():
        if isinstance(channel, _REAL_CHANNELS + _DISCRETE_CHANNELS):
            record = motion._channel_record(channel)
            record["keys"] = [key for key in record["keys"] if not first <= sum(key["time"]) <= last]
            records[name] = record
    return records


def _restore_handles(section, records, first, last):
    import world_space_motion as motion

    total = 0
    for name, channel in _channels(section).items():
        if name not in records:
            continue
        record = records[name]
        keys = {_time(key): key for key in channel.get_keys() if not first <= _time(key) <= last}
        _require(len(keys) == len(record["keys"]), f"Native rebake changed the handle keys for {name}.")
        saved_keys = []
        for saved in record["keys"]:
            tick = sum(saved["time"])
            key = keys.get(tick)
            _require(key is not None, f"Native rebake removed an authored {name} handle at tick {tick:g}.")
            if key.get_value() != saved["value"]:
                key.set_value(saved["value"])
            saved_keys.append((key, saved))
        for key, saved in saved_keys:
            for attr in motion._KEY_ATTRS:
                setter = getattr(key, "set_" + attr, None)
                if setter is not None and attr in saved["attrs"]:
                    setter(saved["attrs"][attr])
            total += 1
        if record["has_default"]:
            channel.set_default(record["default"])
        elif hasattr(channel, "remove_default"):
            channel.remove_default()
    _require(records == _record_handles(section, first, last),
             "The flattened section could not preserve the original curve handles.")
    return total


def _write_projection(section, ticks, rows):
    channels = _channels(section)
    counts = {"kept_inverse_keys": 0, "projected_keys": 0}
    valid_ticks = set(ticks)
    weight = "Weight" if "Weight" in channels else None
    for name in (*rows[0], *([weight] if weight else [])):
        channel = channels[name]
        existing = {}
        for key in list(channel.get_keys()):
            tick = _time(key)
            if tick in valid_ticks:
                existing[tick] = key
            elif ticks[0] <= tick <= ticks[-1]:
                channel.remove_key(key)
        interpolation = {"interpolation": _LINEAR} if isinstance(channel, _REAL_CHANNELS) else {}
        for tick, row in zip(ticks, rows):
            value = 1.0 if name == weight else row[name]
            prior = existing.get(tick)
            if prior is not None:
                if prior.get_value() == value:
                    counts["kept_inverse_keys"] += 1
                else:
                    prior.set_value(value)
                    counts["projected_keys"] += 1
                if isinstance(channel, _REAL_CHANNELS):
                    prior.set_interpolation_mode(unreal.RichCurveInterpMode.RCIM_LINEAR)
            else:
                channel.add_key(unreal.FrameNumber(tick), value, time_unit=_TICKS, **interpolation)
                counts["projected_keys"] += 1
    return counts


def _verify(ctx, ticks, evidence, bones):
    import world_space_motion as motion

    controls = ctx["data"]["controls"]
    component, rig = ctx["component"], ctx["rig"]
    tolerance = (ctx["position_tolerance"], ctx["rotation_tolerance"], ctx["scale_tolerance"])
    stats = {"control_samples": 0, "bone_samples": 0, "max_position_error_cm": 0.0,
             "max_rotation_error_degrees": 0.0, "max_scale_error": 0.0}
    cancel = ctx.get("check_cancelled", lambda: None)
    space = unreal.RelativeTransformSpace.RTS_WORLD

    def compare(name, kind, tick, saved, actual):
        delta = motion._delta(saved, actual)
        stats[kind + "_samples"] += 1
        for stat, error in zip(("max_position_error_cm", "max_rotation_error_degrees",
                               "max_scale_error"), delta):
            stats[stat] = max(stats[stat], error)
        _require(all(error <= limit for error, limit in zip(delta, tolerance)),
                 f"Layer rebake changed {kind} {name} at focused tick {tick} "
                 f"({delta[0]:.5f} cm, {delta[1]:.5f} degrees, {delta[2]:.6f} scale).")

    for tick, (saved_controls, saved_bones) in zip(ticks, evidence):
        cancel()
        motion._evaluate(tick, ctx.get("evaluator"))
        actual_controls = motion._read_world(rig, component, controls)
        for name in controls:
            compare(name, "control", tick, saved_controls[name], actual_controls[name])
        for name, saved in zip(bones, saved_bones):
            actual = motion._transform_data(component.get_socket_transform(name, space))
            compare(name, "bone", tick, saved, actual)
    return stats


def prepare(ctx):
    """Stage a verified single base section while retaining reversible originals."""
    import world_space_motion as motion

    sequence, rig, track, binding = (ctx[name] for name in ("sequence", "rig", "track", "binding"))
    originals = tuple(ctx["layer_sections"])
    base = ctx["section"]
    _require(base in originals and len(originals) >= 2, "No layered Control Rig stack to flatten.")
    _require(not any(section.is_locked() for section in originals),
             "Unlock the Control Rig sections before flattening.")
    start, terminal = sequence.get_playback_start(), sequence.get_playback_end()
    _, _, boundary = motion._range_ticks(sequence, start, terminal)
    apply_ticks = ctx["data"]["ticks"]
    has_terminal, has_after = _outside_playback(originals, base, boundary[0], boundary[-1])
    nested = _EDITOR.get_current_level_sequence() != sequence
    terminal_hold = nested and (has_terminal or has_after)
    end = terminal if not nested and (has_terminal or boundary[-1] in apply_ticks) else terminal - 1
    _require(end > start, "A layered Control Rig bake requires at least two display frames.")
    _, _, display_ticks = motion._range_ticks(sequence, start, end)
    ticks = sorted(set(display_ticks).union(apply_ticks))
    _require(display_ticks[0] <= ticks[0] and ticks[-1] <= display_ticks[-1],
             "The Apply range is outside the layered playback range.")
    states = [(section, section.is_active()) for section in originals]
    old_rows = [(section, section.get_row_index()) for section in track.get_sections()]
    state = {"ctx": ctx, "track": track, "originals": states, "base": base, "stage": None,
             "committed": False, "old_rows": old_rows}
    try:
        motion._evaluate(ticks[0], ctx.get("evaluator"))
        stage = _clone_section(sequence, track, base)
        _require(stage, "Unreal did not create a staging Control Rig section.")
        state["stage"] = stage
        stage.set_is_active(False)
        for section, row in old_rows:
            if section.get_row_index() != row:
                section.set_row_index(row)
        stage.set_blend_type(unreal.MovieSceneBlendType.ABSOLUTE)
        stage.set_start_frame_bounded(False)
        stage.set_end_frame_bounded(False)
        stage.set_row_index(base.get_row_index())
        if hasattr(stage, "set_row_name") and hasattr(base, "get_row_name"):
            stage.set_row_name(base.get_row_name())
        _EDITOR.force_update()
        projectors = _projectors(rig, originals, stage)
        rows, evidence, bone_names = _sample(ctx, ticks, projectors)
        write_ticks = ticks + [boundary[-1]] if terminal_hold else ticks
        write_rows = rows + [rows[-1]] if terminal_hold else rows
        handles = _record_handles(base, write_ticks[0], write_ticks[-1])
        motion._evaluate(ticks[0], ctx.get("evaluator"))
        animation, count = _export(sequence, binding, start, end)
        for section, _ in states:
            section.set_is_active(False)
        stage.set_is_active(True)
        _EDITOR.force_update()
        _require(_RIG.load_anim_sequence_into_control_rig_section_with_range(
            stage, animation, ctx["component"], unreal.FrameNumber(0), False,
            unreal.FrameNumber(0), unreal.FrameNumber(0), _TICKS, False, 0.001,
            _LINEAR, True, False),
            "Unreal could not rebake the transient animation onto one Control Rig section.")
        stats = _write_projection(stage, write_ticks, write_rows)
        stats["preserved_handle_keys"] = _restore_handles(stage, handles, write_ticks[0], write_ticks[-1])
        if terminal_hold:
            state["guard_tick"] = boundary[-1]
        _EDITOR.force_update()
        stats.update(_verify(ctx, ticks, evidence, bone_names))
        stats.update({"source_layers": len(originals), "exported_frames": count,
                      "playback_start": start, "playback_end_inclusive": end, "inactive_terminal_hold": terminal_hold})
        state["evidence"] = stats
        ctx["section"] = stage
        return state
    except BaseException:
        rollback(state)
        raise


def commit(state):
    """Remove original sections after the caller verifies the parent normalization."""
    track = state["track"]
    expected = [section for section, _ in state["originals"]]
    stage = state["stage"]
    sections = list(track.get_sections())
    _require(stage in sections and stage.is_active() and
             all(section in sections and not section.is_active() for section in expected),
             "Control Rig layer membership or activation changed during Apply.")
    for section in expected:
        track.remove_section(section)
    state["committed"] = True


def rollback(state):
    """Discard the staging section and reactivate every original layer."""
    if not state or state["committed"]:
        return
    stage, track = state["stage"], state["track"]
    if stage is not None and stage in track.get_sections():
        track.remove_section(stage)
    for section, row in state["old_rows"]:
        if section.get_row_index() != row:
            section.set_row_index(row)
    for section, active in state["originals"]:
        if section.is_active() != active:
            section.set_is_active(active)
    state["ctx"]["section"] = state["base"]
    _EDITOR.force_update()

