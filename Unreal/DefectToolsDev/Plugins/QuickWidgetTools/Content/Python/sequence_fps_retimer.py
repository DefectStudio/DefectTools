"""Retime the focused LevelSequence in one Undo step, without saving it.

Frame numbers in the playback range are preserved. Authored timing is stretched
by source FPS / target FPS in the existing tick resolution. The pivot is a frame
number in the target-FPS timeline, matching 'set FPS, then scale time' ordering.
Native QuickWidgetTools helpers include masked channels and Control Rig channels.
Referenced child sequences and animation assets are never recursively edited.
"""

from fractions import Fraction
import json
import math
import uuid

import unreal


LOG_PREFIX = "[SequenceFPSRetimer]"
_MIN_TICK, _MAX_TICK = -(2 ** 31), 2 ** 31 - 1
_BUSY = globals().get("_BUSY", False)
_CHANNEL_TYPES = {
    "MovieSceneBoolChannel", "MovieSceneByteChannel", "MovieSceneFloatChannel",
    "MovieSceneDoubleChannel", "MovieSceneIntegerChannel", "MovieSceneStringChannel",
    "MovieSceneTextChannel", "MovieSceneEventChannel", "MovieSceneActorReferenceChannel",
    "MovieSceneObjectPathChannel", "MovieSceneParticleChannel",
    "MovieSceneControlRigSpaceChannel", "MovieSceneConstraintChannel",
}
_SECTION_MODULES = {"MovieScene", "MovieSceneTracks", "ControlRig"}
_UNSUPPORTED_SECTION_NAMES = (
    "Audio", "Media", "Cache", "CameraShake", "CameraAnim", "TimeWarp",
    "NiagaraSystem", "NiagaraSim", "Chaos", "GeometryCollection", "Groom",
)


def _number(value, label):
    if isinstance(value, bool):
        raise ValueError(label + " must be a number.")
    try:
        result = Fraction(str(value).strip())
    except (ValueError, ZeroDivisionError):
        raise ValueError(label + " must be a finite number, or a rate such as 24000/1001.")
    if not math.isfinite(float(result)):
        raise ValueError(label + " must be finite.")
    return result


def _rate_fraction(rate):
    return Fraction(int(rate.numerator), int(rate.denominator))


def _rate_label(rate):
    return str(rate.numerator) if rate.denominator == 1 else f"{rate.numerator}/{rate.denominator}"


def _round_tick(value):
    value = Fraction(value)
    return (value + Fraction(1, 2)).numerator // (value + Fraction(1, 2)).denominator


def _ceil_tick(value):
    value = Fraction(value)
    return -((-value.numerator) // value.denominator)


def _checked_tick(value, label):
    result = _round_tick(value)
    if result < _MIN_TICK or result > _MAX_TICK:
        raise ValueError(label + " exceeds Unreal's supported tick range.")
    return result


def _mapped_tick(tick, scale, pivot):
    return _checked_tick(pivot + (int(tick) - pivot) * scale, "Retimed frame")


def _native_library():
    library = getattr(unreal, "QuickWidgetToolsSequenceRetimerLibrary", None)
    required = ("inspect_section", "validate_section_transform", "transform_section", "set_playback_range_ticks", "rollback_last_transaction")
    if library is None or any(not hasattr(library, name) for name in required):
        raise RuntimeError("QuickWidgetTools native retimer support is not loaded. Update the plugin and restart Unreal.")
    return library


def _all_tracks(sequence):
    tracks, seen = [], set()
    candidates = list(sequence.get_tracks())
    for binding in sequence.get_bindings():
        candidates.extend(binding.get_tracks())
    for track in candidates:
        identity = track.get_path_name()
        if identity not in seen:
            seen.add(identity)
            tracks.append(track)
    return tracks


def _class_path(obj):
    return str(obj.get_class().get_path_name())


def _preflight_section_type(section, info):
    name = info["section_class"]
    if any(token in name for token in _UNSUPPORTED_SECTION_NAMES):
        raise ValueError(f"{name} contains timed media, simulation, cache, or time-warp content that this retimer cannot safely stretch. No changes made.")
    path = _class_path(section)
    module = path.split("/Script/", 1)[-1].split(".", 1)[0] if path.startswith("/Script/") else ""
    if module not in _SECTION_MODULES:
        raise ValueError(f"{name} is a custom section whose timing model is not supported. No changes made.")


def _preflight_channels(info, scale, pivot, sequence_package):
    key_count = 0
    disabled_count = 0
    for channel in info["channels"]:
        name = channel["name"]
        channel_type = channel["type"]
        if channel_type not in _CHANNEL_TYPES:
            raise ValueError(f"Unsupported native channel {channel_type} ({name}). No changes made.")
        keys = channel["keys"]
        if len(keys) != int(channel["key_count"]):
            raise ValueError(f"Unreal could not enumerate every key in {name}. No changes made.")
        owner_package = channel.get("owner_package", "")
        if owner_package and owner_package != sequence_package and owner_package != "/Engine/Transient":
            raise ValueError(f"Channel {name} owns data outside the current sequence ({owner_package}). No changes made.")
        local_pivot = 0 if channel["relative_to_section"] and info["start_tick"] is not None else pivot
        mapped = [_mapped_tick(tick, scale, local_pivot) for tick in keys]
        if len(set(mapped)) != len(mapped):
            raise ValueError(f"The requested FPS would merge keys in {name}. No changes made.")
        key_count += len(keys)
        disabled_count += not channel["enabled"]
    return key_count, disabled_count


def _fixed_rate(section, parameter_name, field_name, scale):
    parameters = section.get_editor_property(parameter_name)
    variant = parameters.get_editor_property(field_name)
    if not variant.export_text().startswith("EMovieSceneTimeWarpType::FixedPlayRate"):
        raise ValueError(f"{section.get_name()} uses a nonconstant playback/time-warp rate. No changes made.")
    old_rate = float(variant.to_fixed_play_rate())
    new_rate = old_rate / float(scale)
    if not math.isfinite(old_rate) or not math.isfinite(new_rate):
        raise ValueError("A clip playback rate is not finite. No changes made.")
    return {"parameter": parameter_name, "field": field_name, "old": old_rate, "new": new_rate}


def _clip_rate_plan(sequence, section, info, scale):
    name = info["section_class"]
    if name == "MovieSceneSkeletalAnimationSection":
        return _fixed_rate(section, "Params", "PlayRate", scale)
    if name in {"MovieSceneSubSection", "MovieSceneCinematicShotSection"}:
        child = section.get_sequence()
        if child == sequence:
            raise ValueError("The sequence contains a reference to itself. No changes made.")
        if child is not None and child.get_custom_clock() is not None:
            raise ValueError("A child sequence uses a custom clock whose time mapping cannot be safely stretched. No changes made.")
        return _fixed_rate(section, "Parameters", "TimeScale", scale)
    return None


def _markers(sequence):
    return list(unreal.MovieSceneSequenceExtensions.get_marked_frames_from_sequence(
        sequence, unreal.MovieSceneTimeUnit.TICK_RESOLUTION
    ))


def _plan(sequence, target_fps, pivot_frame):
    if sequence is None or not isinstance(sequence, unreal.LevelSequence):
        raise ValueError("Open the animated Level Sequence to convert in Sequencer first.")
    target = _number(target_fps, "Target FPS")
    pivot_frame = _number(pivot_frame, "Frame Pivot Point")
    if target <= 0 or target.numerator > _MAX_TICK or target.denominator > _MAX_TICK:
        raise ValueError("Target FPS must be positive and fit an Unreal FrameRate.")
    source = _rate_fraction(sequence.get_display_rate())
    ticks = _rate_fraction(sequence.get_tick_resolution())
    if source <= 0 or ticks <= 0:
        raise ValueError("The sequence has an invalid display rate or tick resolution.")
    if target > ticks:
        raise ValueError("Target FPS exceeds the sequence tick resolution. No changes made.")
    scale = source / target
    pivot_tick = _checked_tick(pivot_frame * ticks / target, "Frame Pivot Point")
    start, end = int(sequence.get_playback_start()), int(sequence.get_playback_end())
    if end <= start:
        raise ValueError("The sequence playback range is empty or invalid.")
    start_tick = _ceil_tick(Fraction(start) * ticks / target)
    end_tick = _ceil_tick(Fraction(end) * ticks / target)
    _checked_tick(start_tick, "Playback start")
    _checked_tick(end_tick, "Playback end")
    plan = dict(sequence=sequence, source=source, target=target, ticks=ticks, scale=scale,
                pivot_frame=pivot_frame, pivot_tick=pivot_tick, playback=(start, end),
                playback_ticks=(start_tick, end_tick), sections=[], tracks=[], markers=[],
                key_count=0, channel_count=0, disabled_channel_count=0, clip_count=0)
    if source == target:
        return plan
    if sequence.is_read_only() or sequence.is_playback_range_locked():
        raise ValueError("The sequence or its playback range is locked/read-only. No changes made.")
    if sequence.get_custom_clock() is not None:
        raise ValueError("The sequence uses a custom clock whose time mapping cannot be safely stretched. No changes made.")
    native = _native_library()
    plan["native"] = native
    package = sequence.get_outermost().get_name()
    seen_sections = set()
    for track in _all_tracks(sequence):
        plan["tracks"].append(track)
        for section in track.get_sections():
            path = section.get_path_name()
            if path in seen_sections:
                continue
            seen_sections.add(path)
            info = json.loads(native.inspect_section(section))
            if "error" in info:
                raise ValueError(info["error"])
            if info["locked"] or info["read_only"]:
                raise ValueError(f"Section {section.get_name()} is locked/read-only. No changes made.")
            _preflight_section_type(section, info)
            lower, upper = info["start_tick"], info["end_tick"]
            mapped_lower = None if lower is None else _mapped_tick(lower, scale, pivot_tick)
            mapped_upper = None if upper is None else _mapped_tick(upper, scale, pivot_tick)
            if lower is not None and upper is not None and upper > lower and mapped_upper <= mapped_lower:
                raise ValueError("The requested FPS would collapse a section. No changes made.")
            durations = [info["pre_roll_ticks"], info["post_roll_ticks"], *info["easing"].values()]
            for duration in durations:
                _checked_tick(int(duration) * scale, "Roll/easing duration")
            count, disabled = _preflight_channels(info, scale, pivot_tick, package)
            rate = _clip_rate_plan(sequence, section, info, scale)
            if not native.validate_section_transform(section, float(scale), pivot_tick):
                raise ValueError(f"Unreal rejected the timing/tangents in {section.get_name()}. No changes made; see Output Log.")
            plan["sections"].append(dict(section=section, info=info, rate=rate))
            plan["key_count"] += count
            plan["channel_count"] += len(info["channels"])
            plan["disabled_channel_count"] += disabled
            plan["clip_count"] += rate is not None
    marks = _markers(sequence)
    if marks and sequence.are_marked_frames_locked():
        raise ValueError("Marked frames are locked. No changes made.")
    plan["markers"] = [(index, _mapped_tick(mark.frame_number.value, scale, pivot_tick)) for index, mark in enumerate(marks)]
    pivot_seconds = Fraction(pivot_tick) / ticks
    plan["editor_ranges"] = {}
    for name in ("view", "work"):
        getter_start, getter_end = getattr(sequence, f"get_{name}_range_start"), getattr(sequence, f"get_{name}_range_end")
        old_start, old_end = float(getter_start()), float(getter_end())
        new_start = float(pivot_seconds) + (old_start - float(pivot_seconds)) * float(scale)
        new_end = float(pivot_seconds) + (old_end - float(pivot_seconds)) * float(scale)
        if not all(math.isfinite(value) for value in (old_start, old_end, new_start, new_end)):
            raise ValueError("The sequence view/work range is not finite. No changes made.")
        plan["editor_ranges"][name] = (new_start, new_end)
    return plan


def _summary(plan, status):
    return dict(status=status, sequence=plan["sequence"].get_path_name(), source_fps=_rate_label(plan["source"]),
                target_fps=_rate_label(plan["target"]), scale=float(plan["scale"]),
                pivot_frame=str(plan["pivot_frame"]), pivot_tick=plan["pivot_tick"],
                playback_start=plan["playback"][0], playback_end=plan["playback"][1],
                section_count=len(plan["sections"]), track_count=len(plan["tracks"]),
                key_count=plan["key_count"], channel_count=plan["channel_count"],
                disabled_channel_count=plan["disabled_channel_count"], clip_count=plan["clip_count"],
                tick_resolution=_rate_label(plan["ticks"]), saved=False)


def convert_sequence(sequence, target_fps=24, pivot_frame=0):
    """Preflight then retime one sequence; leave the artist's asset unsaved."""
    global _BUSY
    if _BUSY:
        raise RuntimeError("A sequence FPS conversion is already running.")
    _BUSY = True
    try:
        plan = _plan(sequence, target_fps, pivot_frame)
        if plan["source"] == plan["target"]:
            return _summary(plan, "unchanged")
        native = plan["native"]
        changed = False
        title = f"Convert sequence FPS: {sequence.get_name()} [{uuid.uuid4().hex[:8]}]"
        try:
            with unreal.ScopedEditorTransaction(title):
                changed = True
                sequence.modify()
                sequence.get_movie_scene().modify()
                for track in plan["tracks"]:
                    track.modify()
                for entry in plan["sections"]:
                    changed = True
                    if not native.transform_section(entry["section"], float(plan["scale"]), plan["pivot_tick"]):
                        raise RuntimeError("Unreal could not apply the preflighted section transform.")
                    rate = entry["rate"]
                    if rate is not None:
                        # Fetch live parameters AFTER native retiming. A preflight
                        # struct copy would overwrite retimed skeletal Weight keys.
                        parameters = entry["section"].get_editor_property(rate["parameter"])
                        parameters.set_editor_property(rate["field"], unreal.MovieSceneTimeWarpExtensions.make_time_warp(rate["new"]))
                        entry["section"].set_editor_property(rate["parameter"], parameters)
                for index, tick in plan["markers"]:
                    unreal.MovieSceneSequenceExtensions.set_marked_frame_in_sequence(
                        sequence, index, unreal.FrameNumber(tick), unreal.MovieSceneTimeUnit.TICK_RESOLUTION
                    )
                if plan["markers"]:
                    sequence.sort_marked_frames()
                for name, (start, end) in plan["editor_ranges"].items():
                    getattr(sequence, f"set_{name}_range_start")(start)
                    getattr(sequence, f"set_{name}_range_end")(end)
                changed = True
                sequence.set_display_rate(unreal.FrameRate(plan["target"].numerator, plan["target"].denominator))
                if not native.set_playback_range_ticks(sequence, *plan["playback_ticks"]):
                    raise RuntimeError("Unreal could not preserve the sequence playback range.")
                if (sequence.get_playback_start(), sequence.get_playback_end()) != plan["playback"]:
                    raise RuntimeError("Unreal did not preserve the requested playback frame numbers.")
                if _rate_fraction(sequence.get_tick_resolution()) != plan["ticks"]:
                    raise RuntimeError("The sequence tick resolution changed unexpectedly.")
        except Exception as error:
            if changed:
                # The transaction has ended here. The native guard checks this
                # unique title before Undo, so it cannot undo earlier artist work
                # if Unreal discarded an empty/failed transaction.
                try:
                    rolled_back = bool(native.rollback_last_transaction(title))
                except Exception:
                    rolled_back = False
                if rolled_back:
                    try:
                        editor = unreal.LevelSequenceEditorBlueprintLibrary
                        if editor.get_focused_level_sequence() == sequence:
                            editor.refresh_current_level_sequence()
                    except Exception:
                        pass
                    raise RuntimeError("Conversion failed and its changes were undone. Nothing was saved. " + str(error)) from error
                raise RuntimeError("Conversion stopped after editing began. Nothing was saved, but automatic Undo could not be confirmed. Undo the FPS conversion to restore the sequence. " + str(error)) from error
            raise
        return _summary(plan, "converted")
    finally:
        _BUSY = False


def convert_current_sequence(target_fps=24, pivot_frame=0):
    """Convert the focused animated sequence, including when editing a child."""
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    sequence = editor.get_focused_level_sequence() or editor.get_current_level_sequence()
    result = convert_sequence(sequence, target_fps, pivot_frame)
    if result["status"] == "converted":
        editor.refresh_current_level_sequence()
    return result


def run(target_fps=24, pivot_frame=0):
    """Blueprint-friendly result string. The conversion never saves assets."""
    try:
        result = convert_current_sequence(target_fps, pivot_frame)
        if result["status"] == "unchanged":
            message = f"Already {result['target_fps']} FPS. No changes made."
        else:
            message = (f"Converted {result['source_fps']} to {result['target_fps']} FPS; "
                       f"retimed {result['key_count']} keys in {result['section_count']} sections. "
                       f"Playback remains {result['playback_start']}–{result['playback_end']}. "
                       "Unsaved; review and Save, or Undo.")
        unreal.log(LOG_PREFIX + " " + message)
        return message
    except Exception as error:
        message = "FPS conversion failed: " + str(error)
        unreal.log_error(LOG_PREFIX + " " + message)
        return message
