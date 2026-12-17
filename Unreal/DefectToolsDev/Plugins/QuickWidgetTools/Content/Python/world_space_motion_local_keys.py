"""Solve Control Rig world targets into focused-sequence local curve keys.

Sequencer's batch global setter feeds root time to its track editor. Script
channels accept focused-sequence ticks directly. Use the live hierarchy for
transform conversion so parent spaces, offsets and control limits are applied.
"""

import math

import unreal


_TICKS = unreal.MovieSceneTimeUnit.TICK_RESOLUTION
_INTERPOLATION = unreal.MovieSceneKeyInterpolation.LINEAR
_CURVE_GROUPS = {
    "POSITION": ("Location",),
    "ROTATOR": ("Rotation",),
    "SCALE": ("Scale",),
    "TRANSFORM_NO_SCALE": ("Location", "Rotation"),
    "TRANSFORM": ("Location", "Rotation", "Scale"),
    "EULER_TRANSFORM": ("Location", "Rotation", "Scale"),
}
_GROUP_ALIASES = {"translation": "Location", "location": "Location",
                  "rotation": "Rotation", "scale": "Scale"}
_AXIS_ALIASES = {"x": 0, "y": 1, "z": 2, "roll": 0, "pitch": 1, "yaw": 2}


class LocalKeyError(RuntimeError):
    """The selected rig, section or sampled motion cannot be written safely."""


def _require(condition, message):
    if not condition:
        raise LocalKeyError(message)


def require_bound(sequence, binding, rig, control_name, tick):
    """Validate the current focus and native provider, and return its component."""
    editor = unreal.LevelSequenceEditorBlueprintLibrary
    _require(editor.get_focused_level_sequence() == sequence,
             "Focus the captured animation sequence before continuing.")
    objects = editor.get_bound_objects(sequence.get_binding_id(binding))
    components = []
    for obj in objects:
        if isinstance(obj, unreal.SceneComponent):
            components.append(obj)
        elif isinstance(obj, unreal.Actor):
            components.extend(obj.get_components_by_class(unreal.SkeletalMeshComponent))
    _require(len(components) == 1 and components[0].get_owner() is not None,
             f"Character binding is unresolved at focused tick {tick}. "
             "Check that the capture range is active in the parent sequence.")
    values = unreal.ControlRigSequencerLibrary.get_control_rig_world_transforms(
        sequence, rig, control_name, [unreal.FrameNumber(tick)], _TICKS
    )
    _require(len(values) == 1,
             f"Control Rig is unbound at focused tick {tick}. "
             "Check that the character and shot are active over the capture range.")
    return components[0]


def _xyz(vector):
    return (float(vector.x), float(vector.y), float(vector.z))


def _roll_pitch_yaw(rotator):
    return (float(rotator.roll), float(rotator.pitch), float(rotator.yaw))


def _channel_slot(suffix, groups):
    parts = suffix.lower().split(".")
    axis = _AXIS_ALIASES.get(parts[-1])
    if axis is None:
        return None
    group = _GROUP_ALIASES.get(parts[0]) if len(parts) == 2 else None
    if len(parts) == 1 and len(groups) == 1:
        group = groups[0]
    return (group, axis) if group in groups else None


def _wind(angles, reference):
    return tuple(angle + 360.0 * round((prior - angle) / 360.0)
                 for angle, prior in zip(angles, reference))


class _Control:
    def __init__(self, hierarchy, key):
        self.key = key
        self.name = str(key.name)
        settings = hierarchy.get_control_settings(key)
        kind = settings.control_type
        self.kind = kind.name
        self.groups = _CURVE_GROUPS.get(self.kind)
        _require(self.groups is not None, f"Unsupported rig control type for {self.name}.")
        self.order = hierarchy.get_control_preferred_euler_rotation_order(key, True)
        self.use_preferred_order = kind != unreal.RigControlType.ROTATOR and bool(settings.use_preferred_rotation_order)
        self.channels = {}
        self.previous_angles = None

    def angles(self, hierarchy):
        if self.use_preferred_order:
            return _xyz(hierarchy.get_control_preferred_euler_angles(self.key, self.order, False))
        return _roll_pitch_yaw(hierarchy.get_control_preferred_rotator(self.key, False))

    def values(self, hierarchy, reference):
        local = hierarchy.get_local_transform(self.key, False)
        values = {"Location": _xyz(local.translation), "Scale": _xyz(local.scale3d)}
        if "Rotation" in self.groups:
            angles = _wind(self.angles(hierarchy), self.previous_angles or reference)
            self.previous_angles = angles
            values["Rotation"] = angles
        return {(group, axis): values[group][axis] for group, axis in self.channels}


class LocalKeyWriter:
    """Preflight one destination section, sample sorted controls, then write."""

    def __init__(self, rig, section, names):
        self.rig = rig
        self.editor = unreal.LevelSequenceEditorBlueprintLibrary
        self.sequence = self.editor.get_focused_level_sequence()
        hierarchy = rig.get_hierarchy()
        keys = {str(key.name): key for key in hierarchy.get_controls()}
        names = tuple(names)
        _require(names and len(names) == len(set(names)) and all(name in keys for name in names),
                 "Select distinct transform controls on the active rig.")
        dependencies = {name: {str(parent.name) for parent in hierarchy.get_parents(keys[name], True)
                               if parent.type == unreal.RigElementType.CONTROL}
                        for name in names}
        remaining = list(names)
        self.controls = {}
        while remaining:
            name = next((name for name in remaining
                         if dependencies[name].isdisjoint(remaining)), None)
            _require(name is not None, "Selected Control Rig parents form a cycle.")
            remaining.remove(name)
            self.controls[name] = _Control(hierarchy, keys[name])
        self.samples = {}

        for channel in section.get_all_channels():
            name, _, suffix = str(channel.channel_name).partition(".")
            control = self.controls.get(name)
            if control is None:
                continue
            # Some no-scale controls still expose inert scale proxy channels.
            if control.kind == "TRANSFORM_NO_SCALE" and suffix.lower() in ("scale.x", "scale.y", "scale.z"):
                continue
            slot = _channel_slot(suffix, control.groups)
            _require(slot is not None and slot not in control.channels and
                     isinstance(channel, (unreal.MovieSceneScriptingFloatChannel,
                                          unreal.MovieSceneScriptingDoubleChannel)),
                     f"Unsupported or duplicate destination channel {channel.channel_name}.")
            control.channels[slot] = channel
        for name, control in self.controls.items():
            _require(len(control.channels) == 3 * len(control.groups),
                     f"Destination section is missing transform channels for {name}.")
            _require(unreal.ControlRigSequencerLibrary.get_controls_mask(section, name),
                     f"Destination section masks {name}. Enable the control before applying.")

    def sample(self, tick, targets):
        """Pass rig-global transforms for one freshly evaluated focused tick."""
        _require(not self.samples or tick > next(reversed(self.samples)),
                 "Control Rig samples must be submitted in ascending focused tick order.")
        _require(targets.keys() == self.controls.keys(), "Missing sampled Control Rig targets.")
        _require(self.editor.get_focused_level_sequence() == self.sequence,
                 "Focused sequence changed during the Control Rig solve.")
        position = self.editor.get_local_position(_TICKS)
        _require(position.frame.frame_number.value == tick and not position.frame.sub_frame,
                 f"Evaluate focused tick {tick} before solving its Control Rig targets.")
        hierarchy = self.rig.get_hierarchy()
        references = {name: control.angles(hierarchy)
                      for name, control in self.controls.items() if "Rotation" in control.groups}
        row = {}
        try:
            for name, control in self.controls.items():
                hierarchy.set_global_transform(control.key, targets[name], False, True, False)
                row[name] = control.values(hierarchy, references.get(name))
                # Unreal's native transform setter runs the forwards solve after
                # each control. Rig-driven spaces used by later pole vectors and
                # other descendants need the updated VM pose.
                _require(self.rig.execute("Forwards Solve"),
                         f"Control Rig forwards solve failed for {name} at focused tick {tick}.")
            _require(all(math.isfinite(value) for axes in row.values() for value in axes.values()),
                     f"Non-finite Control Rig solve at focused tick {tick}.")
        finally:
            # Setting the unchanged tick forces a synchronous Sequencer
            # evaluation, restoring driven controls and bones as well.
            _require(self.editor.get_focused_level_sequence() == self.sequence,
                     "Focused sequence changed during the Control Rig solve.")
            self.editor.set_local_position(position, _TICKS)
        self.samples[tick] = row

    def hold(self, tick):
        """Hold the last solved values at the inactive end of a nested shot."""
        _require(self.samples and tick > next(reversed(self.samples)),
                 "The end guard must follow every live Control Rig sample.")
        self.samples[tick] = self.samples[next(reversed(self.samples))]

    def write(self):
        """Replace keys over the sampled interval inside the caller's transaction."""
        _require(self.samples, "No Control Rig transforms were sampled.")
        start, end = next(iter(self.samples)), next(reversed(self.samples))
        for name, control in self.controls.items():
            for slot, channel in control.channels.items():
                for key in list(channel.get_keys()):
                    time = key.get_time(time_unit=_TICKS)
                    if start <= time.frame_number.value + time.sub_frame <= end:
                        channel.remove_key(key)
                for tick, row in self.samples.items():
                    channel.add_key(unreal.FrameNumber(tick), row[name][slot],
                                    time_unit=_TICKS, interpolation=_INTERPOLATION)
