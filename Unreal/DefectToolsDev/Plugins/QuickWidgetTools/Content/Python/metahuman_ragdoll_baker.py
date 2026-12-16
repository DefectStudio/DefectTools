"""Record live body ragdolls and bake their motion to editable Bone FK controls.

Unreal Engine 5.8 editor only. The recording is retained; baking creates a copy.
Public automation API: configure, record_selected, stop_and_bake,
bake_last_recording, status, show_settings, shutdown.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
import traceback

import unreal


def _cache_root():
    override = os.environ.get("MHRB_CACHE_ROOT")
    if override:
        return Path(override).expanduser()
    shared = os.environ.get("QUICKWIDGET_CACHE_ROOT")
    if shared:
        return Path(shared).expanduser() / "RagdollBaker"
    # Runtime user preferences stay outside both the plugin and content repository.
    local = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME")
    base = Path(local).expanduser() if local else Path.home() / ".cache"
    return base / "QuickWidgetTools" / "RagdollBaker"


CACHE_ROOT = _cache_root()
TEMPLATE_PATH = "/QuickWidgetTools/Misc/RagdollBaker/LS_RagdollCaptureTemplate"
BONE_FK_RIG = "/Script/ControlRig.FKControlRig"
BONE_FK_MODE = "BoneFK"
METAHUMAN_MODE = "MetaHumanApproximate"
DEFAULTS = {
    "body_component_name": "Body",
    "bake_mode": BONE_FK_MODE,
    "rig_path": "/Game/MetaHumans/Common/Common/MetaHuman_ControlRig",
    "output_directory": "/Game/RagdollBaker",
    "fps": 60,
    "duration_seconds": 5.0,
    "countdown_seconds": 1.0,
    "automatic_ragdoll": True,
    "impulse": [0.0, 0.0, 0.0],
    "impulse_bone": "pelvis",
    "prefer_fk": True,
    "reduce_keys": False,
    "tolerance": 0.001,
}


def _log(message):
    unreal.log("[MetaHuman Ragdoll Baker] " + str(message))


def _error(message):
    unreal.log_error("[MetaHuman Ragdoll Baker] " + str(message))


def _cache_dir():
    # Per-user runtime settings stay outside the project and plugin.
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    directory = CACHE_ROOT / "UserSettings"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _settings_file():
    project = unreal.Paths.get_project_file_path() or unreal.Paths.project_dir()
    key = hashlib.sha256(str(project).lower().encode("utf-8")).hexdigest()[:16]
    return _cache_dir() / ("settings-" + key + ".json")


def _validate(settings):
    result = dict(DEFAULTS)
    result.update(settings)
    # Older settings files have no mode. They inherit the safe Bone FK default;
    # the retained rig_path is used only after an explicit approximate-mode choice.
    if result["bake_mode"] not in (BONE_FK_MODE, METAHUMAN_MODE):
        raise ValueError("Bake Mode must be BoneFK or MetaHumanApproximate.")
    if not str(result["body_component_name"]).strip():
        raise ValueError("Body Component Name must name one skeletal mesh component, normally Body.")
    for name in ("output_directory", "rig_path"):
        value = str(result[name]).rstrip("/")
        if name == "rig_path" and not value and result["bake_mode"] == BONE_FK_MODE:
            result[name] = ""
            continue
        valid_prefix = value.startswith("/Game/") if name == "output_directory" else bool(re.match(r"^/[A-Za-z0-9_]+/", value))
        if not valid_prefix or not re.fullmatch(r"/[A-Za-z0-9_/\.]+", value) or ".." in value:
            raise ValueError(name + " must be a valid asset path without spaces or '..'. Output Directory must start with /Game/.")
        result[name] = value
    if isinstance(result["fps"], bool):
        raise ValueError("FPS must be an integer between 1 and 240.")
    fps = int(result["fps"])
    if fps != float(result["fps"]) or not 1 <= fps <= 240:
        raise ValueError("FPS must be an integer between 1 and 240.")
    result["fps"] = fps
    for name in ("duration_seconds", "countdown_seconds", "tolerance"):
        result[name] = float(result[name])
        if not math.isfinite(result[name]) or result[name] < 0:
            raise ValueError(name + " must be a finite non-negative value.")
    if result["countdown_seconds"] > 60:
        raise ValueError("Countdown cannot exceed 60 seconds.")
    impulse = result["impulse"]
    if isinstance(impulse, unreal.Vector):
        impulse = [impulse.x, impulse.y, impulse.z]
    if len(impulse) != 3 or not all(math.isfinite(float(x)) for x in impulse):
        raise ValueError("Impulse must contain three finite numbers.")
    result["impulse"] = [float(x) for x in impulse]
    for name in ("automatic_ragdoll", "prefer_fk", "reduce_keys"):
        if not isinstance(result[name], bool):
            raise ValueError(name + " must be a boolean.")
    return result


def effective_rig_path(settings=None):
    """Resolve the output rig without requiring a MetaHuman asset for Bone FK."""
    settings = _validate(_get().settings if settings is None else settings)
    return BONE_FK_RIG if settings["bake_mode"] == BONE_FK_MODE else settings["rig_path"]


def bake_mode_label(settings=None):
    settings = _validate(_get().settings if settings is None else settings)
    return "Bone FK" if settings["bake_mode"] == BONE_FK_MODE else "MetaHuman (Approximate)"


def bake_output_directory(settings=None):
    settings = _validate(_get().settings if settings is None else settings)
    return settings["output_directory"] + "/Bakes/" + settings["bake_mode"]


@unreal.uclass()
class MHRBSettings(unreal.Object):
    body_component_name = unreal.uproperty(str, meta={"Category": "MetaHuman", "ToolTip": "Exact skeletal mesh component name, normally Body. Face is not used."})
    # The details dialog uses a simple checkbox; public settings/JSON keep the
    # explicit mode tokens through the conversion in show_settings().
    bake_mode = unreal.uproperty(bool, meta={"Category": "Bake", "DisplayName": "Use Bone FK (Recommended)", "ToolTip": "On uses one FK control per recorded body bone. Off selects approximate MetaHuman output using Rig Path; it can change internal joint twist. The raw take is retained."})
    rig_path = unreal.uproperty(str, meta={"Category": "MetaHuman", "DisplayName": "Approximate MetaHuman Rig Path", "ToolTip": "Used only when Use Bone FK is off. Body Control Rig Blueprint with Backwards Solve; its result can approximate internal bone twist. Not needed for Bone FK output."})
    output_directory = unreal.uproperty(str, meta={"Category": "Output", "ToolTip": "Content Browser folder under /Game. Raw takes and editable bakes are saved separately."})
    fps = unreal.uproperty(int, meta={"Category": "Capture", "ClampMin": "1", "ClampMax": "240", "DisplayName": "Frames Per Second"})
    duration_seconds = unreal.uproperty(float, meta={"Category": "Capture", "ClampMin": "0", "ToolTip": "Recording seconds after countdown; 0 records until Stop & Bake or End Play. A timed recording ends Play/Simulate before baking."})
    countdown_seconds = unreal.uproperty(float, meta={"Category": "Capture", "ClampMin": "0", "ClampMax": "60"})
    automatic_ragdoll = unreal.uproperty(bool, meta={"Category": "Ragdoll", "ToolTip": "Enable body physics once recording starts. Disable to use your existing gameplay ragdoll trigger."})
    impulse = unreal.uproperty(unreal.Vector, meta={"Category": "Ragdoll", "ToolTip": "Optional world-space velocity change in cm/s, applied to Impulse Bone after ragdoll starts. Zero means gravity only."})
    impulse_bone = unreal.uproperty(str, meta={"Category": "Ragdoll", "ToolTip": "Physics body bone receiving the impulse, normally pelvis."})
    prefer_fk = unreal.uproperty(bool, meta={"Category": "Bake", "DisplayName": "Prefer MetaHuman FK Switches", "ToolTip": "Only affects approximate MetaHuman mode. Prefer the rig's arm, leg, spine and neck FK branches. Bone FK always uses independent bone controls."})
    reduce_keys = unreal.uproperty(bool, meta={"Category": "Bake", "ToolTip": "Reduce baked control keys. Off retains a key per sampled frame for better fidelity."})
    tolerance = unreal.uproperty(float, meta={"Category": "Bake", "ClampMin": "0"})


def _game_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


def _canonical_path(obj):
    return re.sub(r"UEDPIE_\d+_", "", obj.get_path_name())


def _live_actor(actor=None):
    worlds = list(unreal.EditorLevelLibrary.get_pie_worlds(False))
    if len(worlds) != 1:
        raise RuntimeError("Start Play or Simulate with one local PIE world before recording. Multiple PIE clients are not supported.")
    world = worlds[0]
    if actor is None:
        selected = list(unreal.EditorUtilityLibrary.get_selection_set())
        if len(selected) != 1:
            raise RuntimeError("Select exactly one MetaHuman actor in the editor before entering Play/Simulate, then click Record Selected in Anim Tools > Ragdoll Baker.")
        actor = selected[0]
    if actor.get_world() == world:
        return actor, world
    matches = [candidate for candidate in unreal.GameplayStatics.get_all_actors_of_class(world, actor.get_class())
               if _canonical_path(candidate) == _canonical_path(actor)]
    if len(matches) != 1:
        raise RuntimeError("The selected actor has no unique live counterpart. Select a placed MetaHuman actor in this level and enter Play/Simulate.")
    return matches[0], world


def _body(actor, component_name):
    meshes = list(actor.get_components_by_class(unreal.SkeletalMeshComponent))
    matches = [component for component in meshes if component.get_name().lower() == component_name.lower()]
    if len(matches) != 1:
        names = ", ".join(component.get_name() for component in meshes) or "none"
        raise RuntimeError("Expected exactly one skeletal mesh named '%s'; found components: %s. Set Body Component Name in Settings." % (component_name, names))
    if matches[0].get_skeletal_mesh_asset() is None:
        raise RuntimeError("The chosen body component has no skeletal mesh asset.")
    return matches[0]


def _preserve_recorded_root(source):
    # ActorSource owns one settings instance per recorder factory. Enumerating its
    # public UObject instances avoids reading the protected FactorySettings array.
    settings = [item for item in unreal.ObjectIterator(unreal.MovieSceneAnimationTrackRecorderSettings)
                if item.get_outer() == source]
    if len(settings) != 1:
        raise RuntimeError("Expected one source-owned animation recorder settings object; found %d. Recording was not started." % len(settings))
    settings[0].set_editor_property("remove_root_animation", False)


def _save_finalized_recording(sequence, force_sequence_save):
    """Persist the flat raw take after PIE, before any editable copy is baked."""
    if _game_world() is not None:
        raise RuntimeError("The raw take cannot be saved until Play/Simulate has ended.")
    animations = {}
    recorded_ranges = []
    for binding in sequence.get_bindings():
        for track in binding.get_tracks():
            if isinstance(track, unreal.MovieSceneSkeletalAnimationTrack):
                for section in track.get_sections():
                    animation = section.get_editor_property("params").animation
                    if animation is not None:
                        animations[animation.get_path_name()] = animation
                        if section.has_start_frame() and section.has_end_frame():
                            start, end = section.get_start_frame(), section.get_end_frame()
                            if end > start:
                                recorded_ranges.append((start, end))
    # Recording without an open Sequencer can leave the root playback range empty
    # even though its animation sections contain the complete sampled take.
    if force_sequence_save or sequence.get_playback_end() <= sequence.get_playback_start():
        if not recorded_ranges:
            raise RuntimeError("The raw take has no nonempty recorded skeletal animation sections. Record some physics frames before stopping, then retry.")
        start = min(item[0] for item in recorded_ranges)
        end = max(item[1] for item in recorded_ranges)
        sequence.set_playback_end(end)
        sequence.set_playback_start(start)
        _log("Finalized raw take playback range: %d to %d frames (end exclusive)." % (start, end))
    for animation in animations.values():
        if not unreal.EditorAssetLibrary.save_loaded_asset(animation, only_if_is_dirty=True):
            raise RuntimeError("Could not save the recorded skeletal animation: " + animation.get_path_name() + ". The take remains loaded; resolve the save error and retry Bake Last Recording before closing the editor.")
    if not unreal.EditorAssetLibrary.save_loaded_asset(sequence, only_if_is_dirty=not force_sequence_save):
        raise RuntimeError("Could not save the finalized raw take: " + sequence.get_path_name() + ". The take remains loaded; resolve the save error and retry Bake Last Recording before closing the editor.")
    return max((animation.get_play_length() for animation in animations.values()), default=0.0)


class _Controller:
    def __init__(self):
        self.settings = dict(DEFAULTS)
        self.last_recording = ""
        self.last_bake = ""
        self.last_error = ""
        self.state = "idle"
        self.recorder = None
        self.sources = None
        self.metadata = None
        self.template = None
        self.actor = None
        self.body = None
        self.world = None
        self.capture_settings = None
        self.pending_sequence = None
        self.sequence_path = ""
        self.start_time = None
        self.capture_elapsed = 0.0
        self.trigger_ticks = None
        self.end_play_requested = False
        self.ready_ticks = 0
        self.tick_handle = None
        self._delegates = []
        self._read()

    def _read(self):
        path = _settings_file()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.settings = _validate(data.get("settings", {}))
                self.last_recording = str(data.get("last_recording", ""))
                self.last_bake = str(data.get("last_bake", ""))
            except Exception as exc:
                unreal.log_warning("[MetaHuman Ragdoll Baker] Could not load settings: " + str(exc))

    def _write(self):
        path = _settings_file()
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"settings": self.settings, "last_recording": self.last_recording,
                                        "last_bake": self.last_bake}, indent=2), encoding="utf-8")
        temporary.replace(path)

    def configure(self, **kwargs):
        if self.state not in ("idle", "complete", "error", "cancelled"):
            raise RuntimeError("Wait for the current recording/bake before changing settings.")
        unknown = set(kwargs) - set(DEFAULTS)
        if unknown:
            raise ValueError("Unknown settings: " + ", ".join(sorted(unknown)))
        candidate = dict(self.settings)
        candidate.update(kwargs)
        self.settings = _validate(candidate)
        self._write()
        return dict(self.settings)

    def _bind(self):
        subsystem = unreal.get_engine_subsystem(unreal.TakeRecorderSubsystem)
        for name, callback in (("take_recorder_finished", self._on_finished),
                               ("take_recorder_cancelled", self._on_cancelled)):
            delegate = getattr(subsystem, name)
            delegate.add_callable(callback)
            self._delegates.append((delegate, callback))
        if self.tick_handle is None:
            self.tick_handle = unreal.register_slate_post_tick_callback(self._tick)

    def _unbind(self):
        for delegate, callback in self._delegates:
            try:
                delegate.remove_callable(callback)
            except Exception as exc:
                unreal.log_warning("[MetaHuman Ragdoll Baker] Delegate cleanup: " + str(exc))
        self._delegates.clear()

    def _release(self):
        self._unbind()
        self.recorder = self.sources = self.metadata = self.template = None
        self.actor = self.body = self.world = None
        self.start_time = self.trigger_ticks = None

    def _fail(self, exc):
        self.last_error = str(exc)
        self.state = "error"
        _error(str(exc))
        _error(traceback.format_exc())
        self.pending_sequence = None
        self._release()

    def record_selected(self, actor=None):
        if self.state not in ("idle", "complete", "error", "cancelled"):
            raise RuntimeError("This tool already owns an active recording or pending bake.")
        if unreal.TakeRecorderBlueprintLibrary.get_active_recorder() is not None:
            raise RuntimeError("Take Recorder already has an active session. Finish or cancel it first.")
        settings = _validate(self.settings)
        live_actor, world = _live_actor(actor)
        body = _body(live_actor, settings["body_component_name"])
        physics_asset = body.get_editor_property("physics_asset_override") or body.get_skeletal_mesh_asset().get_physics_asset()
        if settings["automatic_ragdoll"] and physics_asset is None:
            raise RuntimeError("Automatic ragdoll requires a Physics Asset on the body mesh. Assign one, or disable Automatic Ragdoll to record existing gameplay physics.")
        if any(settings["impulse"]) and settings["automatic_ragdoll"] and body.get_bone_index(settings["impulse_bone"]) < 0:
            raise RuntimeError("Impulse Bone does not exist on the body skeleton.")
        import mhrb_bake
        # Validate the actual output class before arming a recorder. Native FK is
        # a stock engine class, not a project Content Browser asset.
        mhrb_bake._rig_class(effective_rig_path(settings))
        self.capture_settings = settings
        self.actor, self.body, self.world = live_actor, body, world
        self.pending_sequence = None
        self.end_play_requested = False
        self.ready_ticks = 0
        self.last_error = ""
        self.sequence_path = ""
        self.capture_elapsed = 0.0
        self.state = "starting"
        try:
            # Initialize Take Recorder's engine subsystem before using its events.
            unreal.get_engine_subsystem(unreal.TakeRecorderSubsystem).set_target_sequence()
            # This intentionally authored blank asset ships with the plugin. Native
            # Take Recorder duplicates it before applying metadata rates and ranges.
            # Never modify the shared template or create per-recording scratch assets.
            self.template = unreal.load_asset(TEMPLATE_PATH)
            if not isinstance(self.template, unreal.LevelSequence):
                raise RuntimeError("The QuickWidgetTools ragdoll capture template is missing. Update the complete plugin, including Misc/RagdollBaker.")
            self.sources = unreal.TakeRecorderSources()
            source = unreal.TakeRecorderActorSource.add_source_for_actor(live_actor, self.sources)
            source.set_editor_property("record_type", unreal.TakeRecorderActorRecordType.SPAWNABLE)
            source.set_editor_property("reduce_keys", False)
            source.set_editor_property("include_animation_names", [])
            source.set_editor_property("exclude_animation_names", [])
            _preserve_recorded_root(source)

            self.metadata = unreal.TakeMetaData()
            self.metadata.set_slate("Ragdoll_" + re.sub(r"[^A-Za-z0-9_]", "_", live_actor.get_actor_label()) + "_" + time.strftime("%Y%m%d_%H%M%S"))
            self.metadata.set_take_number(1)
            self.metadata.set_frame_rate(unreal.FrameRate(settings["fps"], 1))
            self.metadata.set_frame_rate_from_timecode(False)
            parameters = unreal.TakeRecorderBlueprintLibrary.get_default_parameters()
            parameters.take_recorder_mode = unreal.TakeRecorderMode.RECORD_NEW_SEQUENCE
            parameters.open_sequencer = True
            parameters.start_frame = unreal.FrameNumber(0)
            user = parameters.user
            user.countdown_seconds = settings["countdown_seconds"]
            user.maximize_viewport = False
            user.stop_at_playback_end = False
            user.stop_on_rollover = False
            user.save_recorded_assets = False
            user.auto_lock = False
            user.auto_serialize = False
            user.remove_redundant_tracks = False
            user.engine_time_dilation = 1.0
            parameters.user = user
            project = parameters.project
            project.root_take_save_dir = unreal.DirectoryPath(settings["output_directory"] + "/Takes")
            project.take_save_dir = "{slate}_{take}"
            project.record_sources_into_sub_sequences = False
            project.start_at_current_timecode = False
            project.recording_clock_source = unreal.UpdateClockSource.TICK
            project.record_to_possessable = False
            parameters.project = project
            self._bind()
            self.recorder = unreal.TakeRecorderBlueprintLibrary.start_recording(self.template, self.sources, self.metadata, parameters)
            if self.recorder is None:
                raise RuntimeError("Take Recorder failed to initialize. See the Output Log for its error.")
            self.sequence_path = self.recorder.get_sequence().get_path_name()
            _log("Recording armed for " + live_actor.get_actor_label() + ". Stop & Bake ends Play/Simulate and creates editable controls.")
            return self.recorder
        except Exception as exc:
            # Initialization can succeed before later setup/logging raises. Do not
            # leave a live native recorder after releasing our ownership references.
            if self.recorder is not None and unreal.TakeRecorderBlueprintLibrary.get_active_recorder() == self.recorder:
                unreal.TakeRecorderBlueprintLibrary.cancel_recording()
            self._fail(exc)
            raise

    def _on_started(self):
        if self.state != "starting" or self.recorder is None or self.recorder.get_state() != unreal.TakeRecorderState.STARTED:
            return
        self.state = "recording"
        self.start_time = unreal.GameplayStatics.get_time_seconds(self.world)
        # Let Take Recorder capture the initial pose before enabling physics.
        self.trigger_ticks = 2 if self.capture_settings["automatic_ragdoll"] else None
        _log("Capturing skeletal animation and actor/component transforms.")

    def _trigger_ragdoll(self):
        body = self.body
        body.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        body.set_editor_property("enable_update_rate_optimizations", False)
        body.set_forced_lod(1)
        body.set_collision_profile_name("Ragdoll")
        body.set_simulate_physics(True)
        body.set_all_bodies_simulate_physics(True)
        body.set_all_bodies_physics_blend_weight(1.0)
        body.wake_all_rigid_bodies()
        impulse = self.capture_settings["impulse"]
        if any(impulse):
            body.add_impulse(unreal.Vector(*impulse), self.capture_settings["impulse_bone"], True)
        _log("Ragdoll physics enabled on live component " + body.get_name() + ".")

    def _on_finished(self, sequence_asset):
        if self.state not in ("starting", "recording", "stopping"):
            return
        if self.sequence_path and sequence_asset.get_path_name() != self.sequence_path:
            return
        self.last_recording = sequence_asset.get_path_name()
        self.pending_sequence = sequence_asset
        self.state = "waiting_for_end_play"
        self.ready_ticks = 0
        self._write()
        self._release()
        _log("Capture finalized; raw assets will be saved after Play/Simulate ends. Recording: " + self.last_recording)

    def _on_cancelled(self):
        if self.state not in ("starting", "recording", "stopping"):
            return
        self.state = "cancelled"
        self.pending_sequence = None
        self._release()
        _log("Recording cancelled; no bake was requested.")

    def stop_and_bake(self):
        if self.state not in ("starting", "recording") or self.recorder is None:
            raise RuntimeError("This tool has no active recording to stop. Use Bake Last Recording for a completed take.")
        if unreal.TakeRecorderBlueprintLibrary.get_active_recorder() != self.recorder:
            raise RuntimeError("The active Take Recorder session belongs to another tool.")
        self.state = "stopping"
        # Stop first so the complete take is available before PIE teardown.
        unreal.TakeRecorderBlueprintLibrary.stop_recording()
        self.end_play_requested = True
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
        return self.last_recording

    def bake_last_recording(self):
        if self.state not in ("idle", "complete", "error", "cancelled", "waiting_for_end_play"):
            raise RuntimeError("Finish this tool's active recording first.")
        if _game_world() is not None:
            raise RuntimeError("End Play/Simulate before choosing Bake Last Recording.")
        if not self.last_recording:
            raise RuntimeError("There is no completed ragdoll recording for this project yet.")
        sequence = unreal.load_asset(self.last_recording)
        if sequence is None:
            raise RuntimeError("The last recording could not be loaded: " + self.last_recording)
        self.capture_settings = _validate(self.settings)
        return self._bake(sequence)

    def _bake(self, sequence, save_new_recording=False):
        settings = self.capture_settings or self.settings
        self.pending_sequence = None
        self.state = "baking"
        try:
            recorded_seconds = _save_finalized_recording(sequence, force_sequence_save=save_new_recording)
            _log("Raw take saved: " + sequence.get_path_name())
            if save_new_recording and self.capture_elapsed > 2.0 / settings["fps"]:
                tolerance_seconds = max(0.1, 2.0 / settings["fps"])
                if recorded_seconds <= 1.5 / settings["fps"] or abs(recorded_seconds - self.capture_elapsed) > tolerance_seconds:
                    raise RuntimeError("The raw take was saved, but its recorded timing (%.3f seconds) differs from simulation (%.3f seconds). Baking stopped to prevent a change in playback speed. Warm up and record again, or inspect the raw take." % (recorded_seconds, self.capture_elapsed))
            import mhrb_bake
            result = mhrb_bake.bake_recording(sequence, component_name=settings["body_component_name"],
                                             rig_path=effective_rig_path(settings),
                                             output_dir=bake_output_directory(settings),
                                             reduce_keys=settings["reduce_keys"], tolerance=settings["tolerance"],
                                             prefer_fk=settings["prefer_fk"] if settings["bake_mode"] == METAHUMAN_MODE else False)
            if result is None:
                raise RuntimeError("Bake did not return a Level Sequence. The raw recording is retained.")
            self.last_bake = result.get_path_name()
            self.last_error = ""
            self.state = "complete"
            self._write()
            _log(bake_mode_label(settings) + " bake saved: " + self.last_bake)
            _log("Raw recording retained separately for comparison: " + self.last_recording)
            return result
        except Exception as exc:
            self._fail(exc)
            raise

    def _tick(self, delta_seconds):
        try:
            # Direct BlueprintLibrary recording does not broadcast the engine
            # subsystem Started event. Poll the native recorder after countdown.
            if self.state == "starting" and self.recorder is not None:
                if self.recorder.get_state() == unreal.TakeRecorderState.STARTED:
                    self._on_started()
            if self.state == "recording":
                if self.trigger_ticks is not None:
                    self.trigger_ticks -= 1
                    if self.trigger_ticks <= 0:
                        self.trigger_ticks = None
                        self._trigger_ragdoll()
                duration = self.capture_settings["duration_seconds"]
                if self.start_time is not None and self.world is not None:
                    self.capture_elapsed = max(0.0, unreal.GameplayStatics.get_time_seconds(self.world) - self.start_time)
                    if duration > 0 and self.capture_elapsed >= duration:
                        self.stop_and_bake()
            elif self.state == "waiting_for_end_play":
                if _game_world() is None and not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
                    self.ready_ticks += 1
                    if self.ready_ticks >= 3:
                        self._bake(self.pending_sequence, save_new_recording=True)
                else:
                    self.ready_ticks = 0
        except Exception as exc:
            # A background callback must never open a modal dialog.
            if self.recorder is not None and unreal.TakeRecorderBlueprintLibrary.get_active_recorder() == self.recorder:
                unreal.TakeRecorderBlueprintLibrary.cancel_recording()
            self._fail(exc)

    def status(self):
        return {"state": self.state, "last_recording": self.last_recording, "last_bake": self.last_bake,
                "last_error": self.last_error, "settings": dict(self.settings), "cache_root": str(CACHE_ROOT)}

    def shutdown(self):
        if self.recorder is not None and unreal.TakeRecorderBlueprintLibrary.get_active_recorder() == self.recorder:
            unreal.TakeRecorderBlueprintLibrary.cancel_recording()
        self.pending_sequence = None
        self._release()
        if self.tick_handle is not None:
            unreal.unregister_slate_post_tick_callback(self.tick_handle)
            self.tick_handle = None
        self.state = "idle"


_controller = None


def _get():
    global _controller
    if _controller is None:
        _controller = _Controller()
    return _controller


def configure(**kwargs):
    """Update validated settings; JSON is stored under MHRB_CACHE_ROOT/UserSettings."""
    return _get().configure(**kwargs)


def record_selected(actor=None):
    """Record the selected placed actor's live PIE counterpart, or a supplied live actor."""
    return _get().record_selected(actor)


def stop_and_bake():
    """Finish this tool's take, end PIE/SIE, then defer the bake until teardown completes."""
    return _get().stop_and_bake()


def bake_last_recording():
    """Bake another editable copy of this project's most recent tool recording."""
    return _get().bake_last_recording()


def status():
    """Return a JSON-compatible snapshot for automation and diagnostics."""
    return _get().status()


def show_settings():
    controller = _get()
    settings_object = MHRBSettings()
    for name, value in controller.settings.items():
        if name == "bake_mode":
            value = value == BONE_FK_MODE
        settings_object.set_editor_property(name, unreal.Vector(*value) if name == "impulse" else value)
    options = unreal.EditorDialogLibraryObjectDetailsViewOptions()
    options.allow_resizing = True
    options.min_width = 760
    options.min_height = 680
    if unreal.EditorDialog.show_object_details_view("MetaHuman Ragdoll Baker Settings", settings_object, options):
        values = {name: settings_object.get_editor_property(name) for name in DEFAULTS}
        values["bake_mode"] = BONE_FK_MODE if values["bake_mode"] else METAHUMAN_MODE
        controller.configure(**values)
        _log("Settings saved.")


def shutdown():
    """Release this tool's controller and callbacks; never stop unrelated recording."""
    global _controller
    if _controller is not None:
        _controller.shutdown()
        _controller = None
