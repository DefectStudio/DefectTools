"""Quick Widget Tools: capture final SkeletalMeshActor poses during Simulate in Editor."""

import math
import re
import time
import traceback

import unreal as u

import bake_physics_playback as playback


L = u.LevelSequenceEditorBlueprintLibrary
TITLE = "Bake Selected Physics"
_active = None


def _log(text):
    u.log(f"[{TITLE}] {text}")


def _selection(source):
    # Resolve by binding GUID, never by actor label. Respect the focused
    # sequence even if another instance of it exists elsewhere in the master.
    ids = {}
    for binding in L.get_selected_bindings():
        while binding.get_parent().is_valid():
            binding = binding.get_parent()
        if binding.sequence == source:
            ids[binding.get_id().to_string()] = None
    if not ids:
        selected = list(u.get_editor_subsystem(u.EditorActorSubsystem).get_selected_level_actors())
        if selected:
            for binding in source.get_bindings():
                if not binding.get_parent().is_valid() and any(
                        a in selected for a in L.get_bound_objects(source.get_binding_id(binding))):
                    ids[binding.get_id().to_string()] = None
    if not ids:
        raise ValueError("Select the spawnable Skeletal Mesh Actor rows in the focused sequence.")
    return playback.preflight(source, ids)


def _destination(source):
    path = playback.next_version_path(source)
    while True:
        parent, name = path.rsplit("/", 1)
        folder = parent + "/Physics/" + name
        if not u.EditorAssetLibrary.does_directory_exist(folder):
            return path, folder
        # An interrupted save may have left clips without a sequence.
        stem, version = name.rsplit("_v", 1)
        path = f"{parent}/{stem}_v{int(version)+1:0{len(version)}d}"


def _write_clip(folder, name, mesh, bones, poses, rate):
    factory = u.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", mesh.get_editor_property("skeleton"))
    factory.set_editor_property("preview_skeletal_mesh", mesh)
    expected = f"{folder}/{name}"
    if u.EditorAssetLibrary.does_asset_exist(expected):
        raise RuntimeError(f"Already exists: {expected}")
    clip = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.AnimSequence, factory)
    if not clip or clip.get_path_name().split(".")[0] != expected:
        raise RuntimeError(f"Could not create {expected}")
    count = len(poses)
    controller = clip.get_editor_property("controller")
    model = controller.get_model_interface()
    controller.open_bracket(TITLE, False)
    try:
        controller.remove_all_bone_tracks(False)
        old = model.get_frame_rate()
        if (old.numerator, old.denominator) != (rate.numerator, rate.denominator):
            # UE's controller requires an exact multiple or divisor for
            # rate changes. Pass through a common rate, e.g. 30 -> 120 -> 24.
            common = math.lcm(old.numerator, rate.numerator)
            controller.set_frame_rate(u.FrameRate(common, 1), False)
            controller.set_number_of_frames(u.FrameNumber(common * rate.denominator // rate.numerator), False)
            controller.set_frame_rate(rate, False)
        controller.set_number_of_frames(u.FrameNumber(count), False)
        actual = model.get_frame_rate()
        if (actual.numerator * rate.denominator != actual.denominator * rate.numerator
                or model.get_number_of_frames() != count or model.get_number_of_keys() != count + 1):
            raise RuntimeError(f"Unexpected animation frame rate or duration for {name}")
        # The model and the compressed playback rate are independent.
        # Edit the existing per-platform struct so UE cannot resample to 30.
        clip.get_editor_property("platform_target_frame_rate").set_editor_property("default", rate)
        for i, bone in enumerate(bones):
            # An AnimSequence has one more key than intervals. Hold the last
            # display frame through the exclusive out point to prevent a loop.
            keys = [row[i] for row in poses]
            keys.append(keys[-1])
            if not (controller.add_bone_curve(bone, False) and controller.set_bone_track_keys(
                    bone, [k.translation for k in keys], [k.rotation for k in keys],
                    [k.scale3d for k in keys], False)):
                raise RuntimeError(f"Failed to key {bone} on {name}")
    finally:
        controller.close_bracket(False)
    if (model.get_num_bone_tracks() != len(bones)
            or u.AnimationLibrary.get_num_keys(clip) != count + 1
            or not math.isclose(clip.get_play_length(), count * rate.denominator / rate.numerator,
                                abs_tol=0.0001)):
        raise RuntimeError(f"Unexpected track count or duration on {name}")
    if not u.EditorAssetLibrary.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {expected}")
    return clip


def _set_frame(frame):
    L.set_local_position(u.MovieSceneSequencePlaybackParams(
        frame=u.FrameTime(frame_number=u.FrameNumber(frame))))


def _time():
    frame = L.get_local_position().frame
    return frame.frame_number.value + frame.sub_frame


def _configure(component):
    # SIE copies only. Off-camera and occluded actors must still evaluate.
    component.set_forced_lod(1)
    component.set_editor_property("visibility_based_anim_tick_option",
                                  u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    component.set_editor_property("enable_update_rate_optimizations", False)


def _pose(component, placement):
    pose = component.snapshot_pose(u.PoseSnapshot())
    if not pose.is_valid:
        raise RuntimeError(f"No evaluated pose on {component.get_owner().get_actor_label()}")
    # SnapshotPose is parent-local. Rebase the root on one fixed placement
    # so that actor motion and physics-driven changes of mesh origin both survive.
    root = component.get_bone_transform(component.get_bone_name(0)).make_relative(placement)
    return pose, root


def _local(sample):
    pose, root = sample
    row = list(pose.local_transforms)
    row[0] = root
    return row


class _Bake:
    def __init__(self, interactive):
        self.interactive = interactive
        self.editor = u.get_editor_subsystem(u.LevelEditorSubsystem)
        self.worlds = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        if self.editor.is_in_play_in_editor() or self.worlds.get_game_world():
            raise ValueError("Stop Play or Simulate before starting a bake.")
        self.source = L.get_focused_level_sequence()
        self.master = L.get_current_level_sequence()
        if not self.source or not self.source.get_path_name().startswith("/Game/"):
            raise ValueError("Open a saved shot and focus the sequence that owns the actors.")
        if L.is_playing():
            raise ValueError("Pause Sequencer before starting a bake.")
        self.targets = _selection(self.source)
        self.section = playback.focused_section(self.source)
        self.parent = playback.parent_for(self.section)
        self.save_parent = self.parent is not None and playback.is_clean(self.parent)
        self.applied = ""
        self.start = self.source.get_playback_start()
        self.end = self.source.get_playback_end()
        self.rate = self.source.get_display_rate()
        if self.end <= self.start or self.rate.numerator <= 0 or self.rate.denominator <= 0:
            raise ValueError("The focused sequence needs a valid frame range and frame rate.")
        self.path, self.folder = _destination(self.source)
        self.poses = {key: [] for key in self.targets}
        self.bones, self.placements, self.first_sim = {}, {}, {}
        self.components, self.clips, self.root_children = {}, {}, {}
        self.output = self.error = None
        self.done = self.busy = self.started = False

    def _focused(self):
        return L.get_current_level_sequence() == self.master and L.get_focused_level_sequence() == self.source

    def _bind(self):
        world = self.worlds.get_game_world()
        if not world or not self._focused():
            return False
        found = {}
        for guid, (binding, _, template) in self.targets.items():
            actors = [obj for obj in L.get_bound_objects(self.source.get_binding_id(binding))
                      if isinstance(obj, u.SkeletalMeshActor) and obj.get_world() == world]
            if len(actors) != 1:
                return False
            mesh = actors[0].get_component_by_class(u.SkeletalMeshComponent)
            if mesh.get_skeletal_mesh_asset() != template.get_skeletal_mesh_asset():
                raise RuntimeError(f"Different mesh during simulation on {binding.get_display_name()}")
            found[guid] = mesh
        self.components = found
        return True

    def _sample(self, position):
        samples = {}
        for key, c in self.components.items():
            if c.is_any_simulating_physics():
                self.first_sim.setdefault(key, position)
            samples[key] = _pose(c, self.placements[key])
        return samples

    def _record(self, previous, current, weight):
        for key in self.targets:
            row = _local(current[key])
            if len(row) != len(self.bones[key]):
                raise RuntimeError("The skeletal mesh changed during capture.")
            if weight < 0.99999:
                before = _local(previous[key])
                after = row
                row = [a.lerp(b, weight) for a, b in zip(before, after)]
                # A ragdoll root can swing hundreds of cm away from its
                # pelvis. Interpolate direct children in placement space to
                # avoid an arc from the moving origin. Keep limbs parent-local.
                for index in self.root_children[key]:
                    start = before[index] * before[0]
                    stop = after[index] * after[0]
                    row[index] = start.lerp(stop, weight).make_relative(row[0])
            self.poses[key].append(row)

    def _simulate(self):
        self.editor.editor_play_simulate()
        self.started = True
        deadline = time.monotonic() + 180
        seen_simulation = False
        while time.monotonic() < deadline:
            yield
            if self.editor.is_in_play_in_editor():
                seen_simulation = True
                if self._bind():
                    break
            elif seen_simulation:
                raise RuntimeError("Simulation stopped before the selected actors spawned.")
        else:
            raise RuntimeError("Could not resolve all selected actors in Simulate. "
                               "Check that they spawn at the start and Sequencer is bound to PIE.")
        # A streaming map can expose PIE bindings before the first world
        # tick. Sequencer can advance independently and record a frozen pose.
        world = self.worlds.get_game_world()
        started_at = u.GameplayStatics.get_time_seconds(world)
        while u.GameplayStatics.get_time_seconds(world) <= started_at:
            if time.monotonic() > deadline:
                raise RuntimeError("The simulation world is not ticking. Check level streaming and pause state.")
            yield
            if self.worlds.get_game_world() != world or not self._focused():
                raise RuntimeError("Simulation ended before capture started.")
        if not self._bind():
            raise RuntimeError("The selected actors did not remain bound when simulation started.")
        for c in self.components.values():
            _configure(c)
        _set_frame(self.start)
        yield
        yield
        if self.worlds.get_game_world() != world or not self._focused():
            raise RuntimeError("Simulation stopped before recording.")
        for key, c in self.components.items():
            self.placements[key] = c.get_owner().get_actor_transform()
            names = list(c.snapshot_pose(u.PoseSnapshot()).bone_names)
            self.bones[key] = names
            self.root_children[key] = [i for i, bone in enumerate(names) if i and c.get_parent_bone(bone) == names[0]]
        last = _time()
        if abs(last - self.start) > 0.001:
            raise RuntimeError("Sequencer did not start at the focused playback range.")
        previous = self._sample(last)
        self._record(previous, previous, 1.0)
        target = self.start + 1
        L.play()
        game_time = u.GameplayStatics.get_time_seconds(world)
        progress = time.monotonic()
        while target < self.end:
            yield
            if not self.editor.is_in_play_in_editor() or not self.worlds.get_game_world() or not self._focused():
                raise RuntimeError("Simulation stopped or the focused sequence changed.")
            now = _time()
            if now < last - 0.0001 or now - last > 1.001:
                raise RuntimeError(f"Sequencer skipped frames near {last:.3f}. Check time scaling and frame locks.")
            if now > last:
                next_time = u.GameplayStatics.get_time_seconds(world)
                if next_time <= game_time:
                    raise RuntimeError(f"Simulation stopped advancing at frame {now:.3f}.")
                game_time = next_time
                current = self._sample(now)
                # Sample on *local* display-frame boundaries, including during
                # slomo ramps. Wall-clock sampling distorts the resulting clip.
                if now >= target - 0.00001:
                    self._record(previous, current, min(1.0, (target - last) / (now - last)))
                    target += 1
                previous, last = current, now
                progress = time.monotonic()
            if target < self.end and (not L.is_playing() or time.monotonic() - progress > 15):
                raise RuntimeError(f"Sequencer stopped early at frame {last:.3f}.")
        missing = [str(v[0].get_display_name()) for k, v in self.targets.items() if k not in self.first_sim]
        if missing:
            raise RuntimeError("No skeletal physics was detected on " + ", ".join(missing))

    def _run(self):
        old_position, old_speed = L.get_local_position(), L.get_playback_speed()
        old_fps = u.SystemLibrary.get_console_variable_float_value("t.OverrideFPS")
        old_throttle = u.SystemLibrary.get_console_variable_int_value("Slate.bAllowThrottling")

        def set_cvar(name, value):
            u.SystemLibrary.execute_console_command(self.worlds.get_editor_world(), f"{name} {value}")

        try:
            L.set_playback_speed(1.0)
            _set_frame(self.start)
            set_cvar("Slate.bAllowThrottling", 0)
            set_cvar("t.OverrideFPS", max(48, 2 * self.rate.numerator / self.rate.denominator))
            _log(f"Simulating {len(self.targets)} actors in {self.source.get_name()}")
            yield from self._simulate()
        finally:
            self.components.clear()
            try:
                if self._focused():
                    L.pause()
                if self.started and self.editor.is_in_play_in_editor():
                    self.editor.editor_request_end_play()
                    deadline = time.monotonic() + 120
                    while time.monotonic() < deadline:
                        yield
                        if not self.editor.is_in_play_in_editor() and not self.worlds.get_game_world():
                            break
                    else:
                        raise RuntimeError("Simulate did not stop. Stop it manually before retrying.")
            finally:
                set_cvar("t.OverrideFPS", old_fps)
                set_cvar("Slate.bAllowThrottling", old_throttle)
                if self._focused():
                    L.set_playback_speed(old_speed)
                    L.set_local_position(old_position)
        yield
        if not self._focused() or self.editor.is_in_play_in_editor():
            raise RuntimeError("The active sequence or play session changed before saving.")
        if _destination(self.source) != (self.path, self.folder):
            raise RuntimeError("The output version was taken during recording. Run the bake again.")
        for key, (binding, _, template) in self.targets.items():
            label = re.sub(r"[^a-zA-Z0-9_]", "_", str(binding.get_display_name())).strip("_")
            name = f"AS_{label[:60]}_{key[:8]}"
            _log(f"Saving {name} ({len(self.clips)+1}/{len(self.targets)})")
            self.clips[key] = _write_clip(self.folder, name, template.get_skeletal_mesh_asset(),
                                          self.bones[key], self.poses[key], self.rate)
            yield
        self.output = playback.create_playback(self.source, self.clips, self.path, start=self.start,
                                              end=self.end, transforms=self.placements)
        _log(f"Saved {len(self.clips)} animations and {self.path}")
        if not self._focused() or self.editor.is_in_play_in_editor() or L.is_playing():
            raise RuntimeError("The editor changed during saving. The new take was left separate.")
        save_parent = self.save_parent and playback.is_clean(self.parent)
        parent = playback.activate_playback(self.source, self.output, self.section)
        if parent is None:
            self.applied = "Opened the baked sequence in Sequencer."
        else:
            self.applied = f"Applied to {parent.get_name()}. Save that sequence to keep the change."
            # Never auto-save unrelated work that was already in the parent.
            if save_parent and u.EditorAssetLibrary.save_loaded_asset(parent, only_if_is_dirty=False):
                self.applied = f"Applied to {parent.get_name()} and saved the updated sequence."
        _log(self.applied)
        L.select_bindings([b for b in self.output.get_bindings() if b.get_id().to_string() in self.clips])

    def tick(self, _dt):
        global _active
        if self.busy or self.done:
            return
        self.busy = True
        try:
            next(self.steps)
            return
        except StopIteration:
            pass
        except Exception as exc:
            self.error = str(exc)
            u.log_error(f"[{TITLE}] {traceback.format_exc()}")
        finally:
            self.busy = False
        self.done = True
        u.unregister_slate_post_tick_callback(self.handle)
        _active = None
        if self.interactive:
            if self.output:
                u.EditorAssetLibrary.sync_browser_to_objects([self.output.get_path_name()])
                status = self.applied
                if self.error:
                    status += f"\nCheck the playback version in Sequencer. {self.error}"
                message = f"Saved {len(self.clips)} animations and {self.path}.\n\n{status}"
            else:
                message = f"Bake stopped. {self.error}"
                if self.clips:
                    message += f"\n{len(self.clips)} clips were saved in {self.folder}."
            u.EditorDialog.show_message(TITLE, message, u.AppMsgType.OK)


def run(interactive=True):
    """Start a single editor bake. Returns the asynchronous job for scripting."""
    global _active
    try:
        if _active:
            raise ValueError("A bake is already running.")
        job = _Bake(interactive)
        if interactive:
            action = "The new version will open in Sequencer."
            if job.parent:
                action = f"This will switch the focused section in {job.parent.get_name()} to the bake."
                if job.save_parent:
                    action += " The shot will be saved if it has no other edits."
                else:
                    action += " The shot has unsaved edits, so you can save it after review."
            prompt = (f"Simulate {len(job.targets)} actors over frames {job.start}-{job.end-1} "
                      f"at {job.rate.numerator/job.rate.denominator:g} fps?\n\n"
                      f"New playback version\n{job.path}\n\n{action}\n\n"
                      "Leave Sequencer running. Stop Simulate to cancel capture.")
            if u.EditorDialog.show_message(TITLE, prompt, u.AppMsgType.YES_NO) != u.AppReturnType.YES:
                return None
        job.steps = job._run()
        job.handle = u.register_slate_post_tick_callback(job.tick)
        _active = job
        return job
    except Exception as exc:
        if not interactive:
            raise
        u.EditorDialog.show_message(TITLE, str(exc), u.AppMsgType.OK)
        return None
