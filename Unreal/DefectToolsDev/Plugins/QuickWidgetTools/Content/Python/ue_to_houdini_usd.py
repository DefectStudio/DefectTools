"""Export only selected cameras or characters over the focused shot range."""
from datetime import date
from getpass import getuser
from hashlib import file_digest
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import unreal
from pxr import Sdf, Usd, UsdGeom, UsdShade

ROOT = Path("D:/AI_Cache/UE_to_Houdini_USD")
DEFAULT_OUTPUT_DIR = Path('G:\\DEFECT_Dropbox\\Defect Dropbox\\defect\\pvplaunch\\assets\\msc_usd_Exports\\_output')
SEQ = unreal.LevelSequenceEditorBlueprintLibrary
EXT = unreal.MovieSceneSequenceExtensions


def _sequences(sequence):
    yield sequence
    for track in sequence.get_tracks():
        if isinstance(track, unreal.MovieSceneSubTrack):
            for section in track.get_sections():
                child = section.get_sequence()
                if child and section.is_active():
                    yield from _sequences(child)


def _actor(obj):
    return obj if isinstance(obj, unreal.Actor) else obj.get_owner() if isinstance(obj, unreal.ActorComponent) else None


def _binding_objects(sequence, root_sequence=None):
    root_sequence = root_sequence or sequence
    for child in _sequences(sequence):
        for binding in child.get_bindings():
            binding_id = EXT.get_portable_binding_id(root_sequence, sequence, binding)
            yield binding, binding_id, SEQ.get_bound_objects(binding_id)


def _capture_targets(kind, focused, root, actor_selection, binding_selection, tracks, sections):
    # Sequencer resolves selected tracks, sections and keys to their object bindings.
    # Prefer that explicit selection; never merge in unrelated Outliner actors.
    explicit = bool(binding_selection or tracks or sections)
    rows = list(_binding_objects(focused, root))
    selected = set()
    if explicit:
        for binding in binding_selection:
            binding_id = EXT.get_portable_binding_id(root, focused, binding)
            resolved = {_actor(obj) for obj in SEQ.get_bound_objects(binding_id) if _actor(obj)}
            if not resolved:
                raise RuntimeError("Cannot resolve selected binding: " + binding.get_name())
            selected.update(resolved)
        if actor_selection and selected:
            if not set(actor_selection).issubset(selected):
                raise RuntimeError("Outliner and Sequencer selections differ; clear one selection.")
            selected = set(actor_selection)
    else:
        selected.update(actor_selection)
    if not selected:
        raise RuntimeError("Select a camera first." if kind == "camera" else
                           "Select the character or its animation track first.")
    for actor in selected:
        camera = bool(actor.get_components_by_class(unreal.CameraComponent))
        valid = camera if kind == "camera" else (not isinstance(actor, unreal.CameraActor)
                                                 and bool(actor.get_components_by_class(unreal.MeshComponent)))
        if not valid:
            raise RuntimeError("Selected actor is not a camera: " + actor.get_actor_label() if kind == "camera" else
                               "Selected actor has no exportable character/mesh: " + actor.get_actor_label())
    targets = [(actor, [binding for binding, _, objects in rows
                        if any(_actor(obj) == actor for obj in objects)]) for actor in selected]
    restore_targets = [(actor, [binding for binding, _, objects in rows
                                if any(_actor(obj) == actor for obj in objects)]) for actor in actor_selection]
    return targets, restore_targets


def _resolve_targets(targets, focused, root_sequence=None, strict=True):
    root_sequence = root_sequence or focused
    selected = set()
    for previous, bindings in targets:
        resolved = set()
        for binding in bindings:
            binding_id = EXT.get_portable_binding_id(root_sequence, focused, binding)
            resolved.update(_actor(obj) for obj in SEQ.get_bound_objects(binding_id) if _actor(obj))
        if unreal.SystemLibrary.is_valid(previous) and (not strict or not bindings or previous in resolved):
            selected.add(previous)
        elif len(resolved) == 1:
            selected.update(resolved)
        elif strict:
            raise RuntimeError("Cannot uniquely resolve a selected actor after opening the focused shot.")
    return list(selected)


def _validate_skeletal_materials(selected, targets):
    # Unreal bakes the mesh using asset slots, which can differ from component overrides.
    sources = list(selected)
    for _, bindings in targets:
        for binding in bindings:
            template = binding.get_object_template()
            if isinstance(template, unreal.Actor):
                sources.append(template)

    checked_meshes = set()
    for actor in sources:
        for component in actor.get_components_by_class(unreal.SkinnedMeshComponent):
            mesh = component.get_skinned_asset()
            if not isinstance(mesh, unreal.SkeletalMesh) or mesh in checked_meshes:
                continue
            checked_meshes.add(mesh)
            empty_slots = [
                f"{index + 1} ({slot.get_editor_property('material_slot_name')})"
                for index, slot in enumerate(mesh.get_editor_property("materials"))
                if not unreal.SystemLibrary.is_valid(slot.get_editor_property("material_interface"))
            ]
            if empty_slots:
                raise RuntimeError(
                    f"Assign a material to skeletal mesh {mesh.get_path_name()} "
                    f"in slots {', '.join(empty_slots)}, then retry."
                )


def _publish_character_stage(stage, final):
    textures = final.with_name(final.stem + "_textures")
    localized = {}
    unreal_shaders = []
    with TemporaryDirectory(dir=final.parent, prefix=".usd-") as staging_folder:
        staging = Path(staging_folder)
        for prim in stage.TraverseAll():
            # The Houdini handoff uses the baked surface and the published texture files.
            if prim.HasAuthoredAssetInfoKey("identifier"):
                prim.ClearAssetInfoByKey("identifier")
            if prim.HasProperty("outputs:unreal:surface"):
                prim.RemoveProperty("outputs:unreal:surface")
            if prim.HasAttribute("info:unreal:sourceAsset"):
                unreal_shaders.append(prim.GetPath())
                continue
            shader = UsdShade.Shader(prim)
            if not shader or shader.GetIdAttr().Get() != "UsdUVTexture":
                continue
            file_input = shader.GetInput("file")
            asset = file_input.Get() if file_input else None
            if not asset or not asset.path:
                raise RuntimeError(f"No baked texture was authored for {prim.GetPath()}.")
            source = Path(asset.resolvedPath or asset.path)
            if source not in localized:
                if not source.is_file():
                    raise RuntimeError(f"Could not find baked texture {asset.path}.")
                with source.open("rb") as stream:
                    digest = file_digest(stream, "sha256").hexdigest()[:16]
                # Keep textures referenced by an earlier export valid while publishing.
                target = textures / f"{source.stem}_{digest}{source.suffix}"
                if not target.is_file():
                    textures.mkdir(exist_ok=True)
                    staged_texture = staging / target.name
                    copyfile(source, staged_texture)
                    staged_texture.replace(target)
                localized[source] = Sdf.AssetPath(f"./{textures.name}/{target.name}")
            file_input.Set(localized[source])

        for path in reversed(unreal_shaders):
            stage.RemovePrim(path)

        staged_usd = staging / final.name
        if not stage.GetRootLayer().Export(str(staged_usd)):
            raise RuntimeError("Could not write the final USD.")
        staged_usd.replace(final)


def _export(kind, output_dir=None):
    focused = SEQ.get_focused_level_sequence()
    if not focused:
        raise RuntimeError("Open a shot in Sequencer first.")
    root = SEQ.get_current_level_sequence()
    hierarchy = list(SEQ.get_sub_sequence_hierarchy())
    position = SEQ.get_local_position()
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    previous_selection = list(actors.get_selected_level_actors())
    binding_selection = list(SEQ.get_selected_bindings())
    track_selection = list(SEQ.get_selected_tracks())
    section_selection = list(SEQ.get_selected_sections())
    targets, restore_targets = _capture_targets(kind, focused, root, previous_selection,
                                                 binding_selection, track_selection, section_selection)
    output_root = Path(output_dir) if output_dir is not None else DEFAULT_OUTPUT_DIR
    output = output_root / f"{date.today():%Y-%m-%d}_{getuser()}"
    scratch = ROOT / "_work" / focused.get_name() / kind
    final = output / (focused.get_name() + "_" + kind + ".usd")
    bake_materials = kind == "characters"
    material_work = None
    try:
        # Make the focused shot the temporary root so spawnable IDs stay local.
        SEQ.open_level_sequence(focused)
        start = focused.get_playback_start()
        end = focused.get_playback_end() - 1
        # Resolve the same selected spawnables at the user's current local frame.
        SEQ.set_local_position(position)
        selected = _resolve_targets(targets, focused)
        _validate_skeletal_materials(selected, targets)
        actors.set_selected_level_actors(selected)
        output.mkdir(parents=True, exist_ok=True)
        scratch.mkdir(parents=True, exist_ok=True)
        if bake_materials:
            material_work = TemporaryDirectory(dir=scratch, ignore_cleanup_errors=True)
            scratch = Path(material_work.name)
        rate = focused.get_display_rate()
        options = unreal.LevelSequenceExporterUsdOptions()
        options.level = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        options.selection_only = True
        options.export_level = True
        options.use_exported_level_as_sublayer = True
        options.export_subsequences_as_layers = False
        options.override_export_range = True
        options.start_frame = start
        options.end_frame = end
        options.time_codes_per_second = rate.numerator / rate.denominator
        options.re_export_identical_assets = True
        options.re_export_identical_levels_and_sequences = True
        level = options.level_export_options
        level.selection_only = True
        level.export_actor_folders = False
        level.export_sublayers = False
        level.asset_folder = unreal.DirectoryPath(path=str(scratch / "assets"))
        mesh = level.asset_options
        mesh.convert_skeletal_to_non_skeletal = True
        mesh.bake_materials = bake_materials
        if bake_materials:
            baking = mesh.material_baking_options
            baking.default_texture_size = unreal.IntPoint(1024, 1024)
            mesh.material_baking_options = baking
        mesh.use_payload = False
        mesh.lowest_mesh_lod = 0
        mesh.highest_mesh_lod = 0
        level.asset_options = mesh
        options.level_export_options = level
        task = unreal.AssetExportTask()
        task.object = focused
        task.exporter = unreal.LevelSequenceExporterUsd()
        task.options = options
        task.filename = str(scratch / (focused.get_name() + ".usd"))
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        task.write_empty_files = False
        unreal.log(f"[UE to Houdini USD] Starting {kind} export for {focused.get_name()} "
                   f"({len(selected)} selected) in Unreal {unreal.SystemLibrary.get_engine_version()}.")
        if not unreal.Exporter.run_asset_export_task(task):
            raise RuntimeError("Unreal USD export failed; check Output Log.")
        stage = Usd.Stage.Open(task.filename)
        if not stage:
            raise RuntimeError("Could not open the exported USD.")
        stage = Usd.Stage.Open(stage.Flatten(addSourceFileComment=False))
        if not bake_materials:
            materials = [prim.GetPath() for prim in stage.Traverse()
                         if prim.GetTypeName() in ("Material", "Shader")]
            for path in reversed(materials):
                stage.RemovePrim(path)
        for prim in stage.Traverse():
            if not bake_materials:
                for relationship in prim.GetRelationships():
                    if relationship.GetName().startswith("material:binding"):
                        prim.RemoveProperty(relationship.GetName())
            if prim.IsA(UsdGeom.Mesh):
                mesh = UsdGeom.Mesh(prim)
                points = mesh.GetPointsAttr()
                extent = mesh.CreateExtentAttr()
                extent.Clear()
                for time in points.GetTimeSamples() or [Usd.TimeCode.Default()]:
                    extent.Set(UsdGeom.PointBased.ComputeExtent(points.Get(time)), time)
            # USDView reads standard fStop; UE 5.8 also authors exposure:fStop.
            if prim.IsA(UsdGeom.Camera):
                aperture = prim.GetAttribute("exposure:fStop")
                if aperture and aperture.HasAuthoredValueOpinion():
                    target = UsdGeom.Camera(prim).CreateFStopAttr()
                    times = aperture.GetTimeSamples()
                    if not times:
                        target.Set(aperture.Get())
                    for time in times:
                        target.Set(aperture.Get(time), time)
        if bake_materials:
            _publish_character_stage(stage, final)
        elif not stage.GetRootLayer().Export(str(final)):
            raise RuntimeError("Could not write the final USD.")
        unreal.log("USD export: " + str(final))
        return str(final)
    finally:
        if material_work is not None:
            material_work.cleanup()
        SEQ.open_level_sequence(root)
        while SEQ.get_sub_sequence_hierarchy():
            SEQ.focus_parent_sequence()
        for section in hierarchy:
            SEQ.focus_level_sequence(section)
        SEQ.set_local_position(position)
        restored = _resolve_targets(restore_targets, focused, root, strict=False)
        binding_actors = set()
        for binding in binding_selection:
            binding_id = EXT.get_portable_binding_id(root, focused, binding)
            binding_actors.update(_actor(obj) for obj in SEQ.get_bound_objects(binding_id) if _actor(obj))
        # Actor selection synchronizes Sequencer back to parent actor rows.
        # Restore component rows last only if doing so cannot select extra actors.
        binding_rows_last = (bool(binding_selection) and not track_selection and not section_selection
                             and binding_actors == set(restored))
        if binding_rows_last:
            actors.set_selected_level_actors(restored)
        if binding_selection or track_selection or section_selection:
            SEQ.empty_selection()
            if track_selection or section_selection:
                SEQ.select_tracks(track_selection)
                SEQ.select_sections(section_selection)
            else:
                SEQ.select_bindings(binding_selection)
        if not binding_rows_last:
            actors.set_selected_level_actors(restored)


def export_camera(output_dir=None):
    return _export("camera", output_dir)


def export_anim(output_dir=None):
    return _export("characters", output_dir)


_window = None
_tick = None
_busy = False


def show():
    """Open the export path and two buttons without blocking Unreal's UI."""
    import tkinter as tk
    global _window, _tick
    if _window is not None:
        _window.lift()
        return
    _window = tk.Tk()
    _window.title("UE to Houdini USD")
    _window.resizable(False, False)

    def close():
        global _window, _tick
        if _tick is not None:
            unreal.unregister_slate_post_tick_callback(_tick)
            _tick = None
        _window.destroy()
        _window = None

    pending = None

    def run(export, value):
        global _busy
        _busy = True
        try:
            value = value.strip()
            if not value:
                raise RuntimeError("Enter an export folder.")
            folder = Path(value).expanduser()
            if not folder.is_absolute():
                raise RuntimeError("Enter a full export folder path, such as C:\\Exports.")
            export(folder)
        except Exception as error:
            unreal.log_error(str(error))
            unreal.EditorDialog.show_message("USD export failed", str(error), unreal.AppMsgType.OK)
        finally:
            _busy = False

    def queue(export):
        nonlocal pending
        if not _busy and pending is None:
            pending = export, output_path.get()

    def tick(delta_time):
        nonlocal pending
        if _window is None or _busy:
            return
        if pending is None:
            _window.update()
            return
        # Let the Tk callback and event pump return before entering the native exporter.
        export, value = pending
        pending = None
        run(export, value)

    tk.Label(_window, text="Export folder (adds date and username)").grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 0))
    output_path = tk.Entry(_window, width=90)
    output_path.insert(0, str(DEFAULT_OUTPUT_DIR))
    output_path.grid(row=1, column=0, columnspan=2, padx=8, pady=(4, 0))
    tk.Button(_window, text="Camera", width=12, command=lambda: queue(export_camera)).grid(row=2, column=0, padx=8, pady=12)
    tk.Button(_window, text="Anim", width=12, command=lambda: queue(export_anim)).grid(row=2, column=1, padx=8, pady=12)
    _window.protocol("WM_DELETE_WINDOW", close)
    _tick = unreal.register_slate_post_tick_callback(tick)


if __name__ == "__main__":
    show()
