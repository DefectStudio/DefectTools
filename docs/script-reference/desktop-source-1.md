# Desktop source · part 1

[All scripts](README.md) · 70 files · Static review at `35d50d4` · 21 December 2026

## [build_shot_manager.bat](../../build_scripts/build_shot_manager.bat)

`build_scripts/build_shot_manager.bat` · BAT

Build the desktop Shot Manager distribution on Windows.

**How it works**  
Uses py -3.12, creates or reuses .venv_build, installs PyInstaller and the editable project, then generates a windowed launcher for shot_manager_core.main.

**Effects and checks**  
Clears build and dist\ShotManager before rebuilding. Preserve earlier artifacts first. Verify the new one-directory distribution with its dependencies intact.

## [UpdateQuickWidgetTools.bat](../../src/portable_pipe_tools/unreal_plugin_updater/UpdateQuickWidgetTools.bat)

`src/portable_pipe_tools/unreal_plugin_updater/UpdateQuickWidgetTools.bat` · BAT

Bridge the Windows updater shortcut to its PowerShell implementation.

**How it works**  
Checks for the adjacent UpdateQuickWidgetTools.ps1 and invokes it in a hidden, single-threaded apartment with all options from the public launcher.

**Effects and checks**  
Returns the updater’s exit code and pauses on failure. Inspect the updater log and repository status before retrying a partially completed installation.

## [build_farm_render_manager_icon.py](../../build_scripts/build_farm_render_manager_icon.py)

`build_scripts/build_farm_render_manager_icon.py` · Python

Rebuild the legacy Farm Render Manager icons.

**How it works**  
main uses Pillow, the Windows Segoe UI Emoji font and a 256-pixel source canvas to rasterize the artwork.

**Effects and checks**  
Regenerates farm_render_manager.png and the multiresolution ICO in the package assets folder. Inspect both before distributing a changed icon.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/build_scripts/build_farm_render_manager_icon.py#L18)

## [smart_read_core.py](../../natron_plugins/smart_read_core.py)

`natron_plugins/smart_read_core.py` · Python

Find numbered Unreal EXR inputs for Smart Read.

**How it works**  
Resolves the shot from the Natron project and scans lite/unreal/_output for matching shot and element folders. Parses frame padding and sequence bounds.

**Effects and checks**  
Returns numerically sorted versions. Latest chooses the largest version number. First and last frame values alone cannot prove every intervening frame exists.

**Source symbols**  
[`ExrVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_read_core.py#L15) · [`project_directory_from_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_read_core.py#L24) · [`shot_root_from_project_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_read_core.py#L36) · [`find_exr_versions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_read_core.py#L90) · [`latest_exr_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_read_core.py#L120)

## [smart_write_core.py](../../natron_plugins/smart_write_core.py)

`natron_plugins/smart_write_core.py` · Python

Calculate Smart Write destinations independently of Natron.

**How it works**  
Reads existing comp/_output version names and selects the requested version or the next integer after the maximum. Builds frame patterns for EXR and movie paths.

**Effects and checks**  
Returns versioned EXR, MP4 and MOV targets plus a stable _hero sequence. This calculation reserves no version. Check for competing renders before submission.

**Source symbols**  
[`SmartWritePaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_write_core.py#L17) · [`existing_output_versions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_write_core.py#L25) · [`next_output_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_write_core.py#L60) · [`build_output_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/smart_write_core.py#L70)

## [SmartRead.py](../../natron_plugins/SmartRead.py)

`natron_plugins/SmartRead.py` · Python

Define the Smart Read node in Natron.

**How it works**  
createInstance builds a Read1-to-Output1 group and exposes element, refresh, latest and version controls. Beauty and automatic latest are the defaults.

**Effects and checks**  
Creates the node structure. SmartReadExt handles the actual version selection. Confirm that the project is saved in the expected shot directory.

**Source symbols**  
[`getPluginID`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartRead.py#L18) · [`getLabel`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartRead.py#L22) · [`getVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartRead.py#L26) · [`getGrouping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartRead.py#L30) · [`getPluginDescription`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartRead.py#L34) · [`createInstance`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartRead.py#L38)

## [SmartReadExt.py](../../natron_plugins/SmartReadExt.py)

`natron_plugins/SmartReadExt.py` · Python

Keep a Smart Read node pointed at the intended source sequence.

**How it works**  
On parameter changes, initialization or project load, callbacks rescan EXRs, rebuild the version control, update the reader and schedule viewer refresh.

**Effects and checks**  
Changing Latest can switch the picture. Check the selected version and displayed frame after refresh, especially when the cache held an older sequence.

**Source symbols**  
[`refreshVersions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartReadExt.py#L204) · [`onParamChanged`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartReadExt.py#L273) · [`afterProjectLoaded`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartReadExt.py#L323) · [`scheduleGuiRefresh`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartReadExt.py#L335) · [`createInstanceExt`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartReadExt.py#L382)

## [SmartReadOnLoad.py](../../natron_plugins/SmartReadOnLoad.py)

`natron_plugins/SmartReadOnLoad.py` · Python

Refresh Smart Read and Smart Write after Natron restores a project.

**How it works**  
The load script uses immediate callbacks in background mode and schedules deferred GUI refreshes for both plugin extensions in an interactive session.

**Effects and checks**  
Recomputes node references and controls in the loaded project. Check both input and output paths before rendering a relocated comp.

## [SmartWrite.py](../../natron_plugins/SmartWrite.py)

`natron_plugins/SmartWrite.py` · Python

Define Natron’s multi-output Smart Write group.

**How it works**  
createInstance builds a grouped input, native EXR, MP4, MOV and Hero writers, output switches and render buttons. Delegates path and behavior logic to SmartWriteExt.

**Effects and checks**  
Adds the group and its UI. Check which outputs are enabled before selecting a render action, particularly the shared Hero destination.

**Source symbols**  
[`getPluginID`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWrite.py#L17) · [`getLabel`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWrite.py#L21) · [`getVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWrite.py#L25) · [`getGrouping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWrite.py#L29) · [`getPluginDescription`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWrite.py#L33) · [`createInstance`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWrite.py#L55)

## [SmartWriteExt.py](../../natron_plugins/SmartWriteExt.py)

`natron_plugins/SmartWriteExt.py` · Python

Drive Smart Write controls, file targets and rendering.

**How it works**  
The callbacks map exposed settings to native writers, update cached paths and enabled tasks, and submit selected outputs using the project and frame settings.

**Effects and checks**  
Can create output directories and launch renders. Verify each enabled writer’s concrete settings, file path, version and frame range before rendering.

**Source symbols**  
[`refreshOutputs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteExt.py#L862) · [`onParamChanged`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteExt.py#L915) · [`afterProjectLoaded`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteExt.py#L962) · [`scheduleGuiRefresh`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteExt.py#L973) · [`createInstanceExt`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteExt.py#L989)

## [SmartWriteRenderAll.py](../../natron_plugins/SmartWriteRenderAll.py)

`natron_plugins/SmartWriteRenderAll.py` · Python

Render all enabled Smart Write outputs in a Natron background project.

**How it works**  
Finds Smart Write groups recursively, builds a task batch per enabled group, configures progress and submits the batches.

**Effects and checks**  
Checks output files, records success or failure and closes the project to prevent a second background render. Missing groups or no enabled outputs fail the run.

## [SmartWriteRenderProgress.py](../../natron_plugins/SmartWriteRenderProgress.py)

`natron_plugins/SmartWriteRenderProgress.py` · Python

Report Smart Write progress and validate outputs.

**How it works**  
configure registers expected tasks and frame counts. afterFrameRender tracks completion, while filesystem checks inspect image sequences and videos.

**Effects and checks**  
Writes the status payload used by Auto Comp. Check failed output names and files even after a full progress bar. Existence checks cannot establish visual quality.

**Source symbols**  
[`log_event`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteRenderProgress.py#L33) · [`configure`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteRenderProgress.py#L287) · [`validate_outputs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteRenderProgress.py#L362) · [`afterFrameRender`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteRenderProgress.py#L390) · [`complete`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteRenderProgress.py#L434) · [`failed`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/natron_plugins/SmartWriteRenderProgress.py#L455)

## [__init__.py](../../src/portable_pipe_tools/__init__.py)

`src/portable_pipe_tools/__init__.py` · Python

Declare the original portable_pipe_tools package version.

**How it works**  
Importing the root src package exposes __version__ for the desktop tools and the legacy farm code.

**Effects and checks**  
The manager and worker V2 trees reuse the package name. Check the source directory selected by the launcher before diagnosing a version mismatch.

## [__init__.py](../../src/portable_pipe_tools/apps/__init__.py)

`src/portable_pipe_tools/apps/__init__.py` · Python

Define the original desktop application package.

**How it works**  
This empty initializer groups the modules addressed by py -3 -m portable_pipe_tools.apps.&lt;module&gt; in the Windows wrappers.

**Effects and checks**  
Importing the package opens no window. Locate the specific app module named by the launcher to inspect startup or UI behavior.

## [auto_comp_natron_app.py](../../src/portable_pipe_tools/apps/auto_comp_natron_app.py)

`src/portable_pipe_tools/apps/auto_comp_natron_app.py` · Python

Run Auto Comp’s Natron browser and render queue.

**How it works**  
AutoCompNatronApp loads saved root and executable settings, browses shots and delegates template creation, source hydration, comp opening and queued rendering to the helper packages.

**Effects and checks**  
Can download source frames, create project files and launch Natron renders. Check per-job progress and logs. A selected shot in the browser alone does not start a render.

**Source symbols**  
[`RenderQueueJob`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/auto_comp_natron_app.py#L73) · [`AutoCompNatronApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/auto_comp_natron_app.py#L80) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/auto_comp_natron_app.py#L2677)

## [cloud_dispatcher_setup_app.py](../../src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py)

`src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py` · Python

Configure access to the legacy cloud dispatcher.

**How it works**  
The Tk setup form takes the service address, selected role and masked key. Verify and Save calls check_auth and compares the returned role before persisting settings.

**Effects and checks**  
A mismatch blocks saving. Keep role values private. This form configures the original dispatcher independently of the V2 company launchers.

**Source symbols**  
[`CloudDispatcherSetupApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py#L22) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py#L151)

## [farm_render_manager_app.py](../../src/portable_pipe_tools/apps/farm_render_manager_app.py)

`src/portable_pipe_tools/apps/farm_render_manager_app.py` · Python

Inspect and operate the original farm’s jobs and workers.

**How it works**  
FarmRenderManagerApp loads a queue snapshot, filters projects and refreshes job, worker, detail and log views. Context menus expose worker and job actions.

**Effects and checks**  
Resubmission, deletion and blacklist changes can modify live records. Confirm the queue and selected rows. The current company V2 manager has its own source tree.

**Source symbols**  
[`ListColumn`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/farm_render_manager_app.py#L90) · [`format_submitted_pacific`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/farm_render_manager_app.py#L158) · [`FarmRenderManagerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/farm_render_manager_app.py#L180) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/farm_render_manager_app.py#L2228)

## [farm_render_manager_icon.py](../../src/portable_pipe_tools/apps/farm_render_manager_icon.py)

`src/portable_pipe_tools/apps/farm_render_manager_icon.py` · Python

Apply Windows identity and window artwork to the original farm manager.

**How it works**  
configure_windows_app_identity sets the application identifier. apply_farm_render_manager_icon loads the packaged ICO and PNG assets for Tk.

**Effects and checks**  
Affects window and taskbar appearance only. When artwork is missing, check the package assets and build_farm_render_manager_icon.py.

**Source symbols**  
[`configure_windows_app_identity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/farm_render_manager_icon.py#L15) · [`apply_farm_render_manager_icon`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/farm_render_manager_icon.py#L24)

## [hello_world.py](../../src/portable_pipe_tools/apps/hello_world.py)

`src/portable_pipe_tools/apps/hello_world.py` · Python

Provide a minimal Tkinter GUI smoke check.

**How it works**  
main starts a fixed-size PortablePipeTools window with a Hello World label, an OK button and the Tk event loop.

**Effects and checks**  
OK closes the window. Success indicates the interpreter can load Tk and process events, with no Unreal or queue dependency.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/hello_world.py#L5)

## [manual_render_hero_chooser.py](../../src/portable_pipe_tools/apps/manual_render_hero_chooser.py)

`src/portable_pipe_tools/apps/manual_render_hero_chooser.py` · Python

Select a numbered Unreal EXR render to promote per shot.

**How it works**  
Choose a Dropbox root, show, sequence and version. The Hero action delegates to render_hero.promote_render and reports progress. Local settings remember the selection.

**Effects and checks**  
Treat Hero as an immediate replacement. Preserve the current _hero first and verify frame counts after completion. No Unreal session is required.

**Source symbols**  
[`default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/manual_render_hero_chooser.py#L33) · [`load_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/manual_render_hero_chooser.py#L37) · [`ShotControls`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/manual_render_hero_chooser.py#L46) · [`ManualRenderHeroChooser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/manual_render_hero_chooser.py#L55) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/manual_render_hero_chooser.py#L399)

## [render_worker_app.py](../../src/portable_pipe_tools/apps/render_worker_app.py)

`src/portable_pipe_tools/apps/render_worker_app.py` · Python

Configure and operate the legacy render worker from a GUI.

**How it works**  
RenderWorkerApp handles startup updates, farm root, Unreal paths, dispatcher choice, timeout, single jobs and a background listener. It reports stages and errors on the UI thread.

**Effects and checks**  
Can create test jobs, claim work, launch Unreal and update local settings. Verify the intended queue and simulation versus real-render action before starting.

**Source symbols**  
[`parse_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L102) · [`format_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L120) · [`format_job_activity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L125) · [`QueueLogHandler`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L148) · [`BackgroundCompletion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L163) · [`ListenerConfiguration`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L172) · [`RenderWorkerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L183) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/render_worker_app.py#L1846)

## [show_manager_app.py](../../src/portable_pipe_tools/apps/show_manager_app.py)

`src/portable_pipe_tools/apps/show_manager_app.py` · Python

Preview, create or validate a studio show tree.

**How it works**  
ShowManagerApp reads the selected file-server root and show name, displays the predicted paths and delegates actions to show_manager_core.

**Effects and checks**  
Preview and validation report paths. Create adds directories and a manifest where missing. Read the result log for existing and missing folders before handoff.

**Source symbols**  
[`ShowManagerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/show_manager_app.py#L14) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/apps/show_manager_app.py#L223)

## [__init__.py](../../src/portable_pipe_tools/auto_comp_natron/__init__.py)

`src/portable_pipe_tools/auto_comp_natron/__init__.py` · Python

Group the original Natron Auto Comp helpers.

**How it works**  
The package initializer identifies the integration. Its create_comp, open_comp and render_comp subpackages expose separate operation-specific APIs.

**Effects and checks**  
Import alone performs no shot scan or render. Trace the operation selected by auto_comp_natron_app to the appropriate subpackage.

## [__init__.py](../../src/portable_pipe_tools/auto_comp_natron/create_comp/__init__.py)

`src/portable_pipe_tools/auto_comp_natron/create_comp/__init__.py` · Python

Expose the public Auto Comp creation API.

**How it works**  
Re-exports create_comp, template and target lookup helpers, SmartWriteOutputOptions, result and error types from the nested implementation.

**Effects and checks**  
Import leaves projects untouched. Inspect the returned template and destination when diagnosing an existing-comp or missing-template warning.

## [create_comp.py](../../src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py)

`src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py` · Python

Create the initial Natron comp for a shot.

**How it works**  
Validates the shot selection, chooses an available template or the bundled fallback, copies without overwrite and adjusts the project directory and Smart Write options.

**Effects and checks**  
Creates a shot-specific _comp_v001.ntp. Existing projects are protected. Verify the selected template and enabled outputs before rendering.

**Source symbols**  
[`CompAlreadyExistsError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L31) · [`CompTemplateNotFoundError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L37) · [`CreateCompResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L45) · [`SmartWriteOutputOptions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L52) · [`get_comp_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L67) · [`get_bundled_template_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L83) · [`get_template_candidates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L87) · [`create_comp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L202)

## [diagnostic_logging.py](../../src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py)

`src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py` · Python

Record optional verbose Auto Comp diagnostics.

**How it works**  
VerboseDiagnosticLog chooses daily per-user Dropbox logs or a local log path, adds event details and handles log rotation or exception reporting.

**Effects and checks**  
Can record paths and workstation information in a shared location. Check the selected log identity and remove sensitive details before sharing excerpts.

**Source symbols**  
[`get_dropbox_info_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L27) · [`get_dropbox_host_id`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L48) · [`get_shared_diagnostic_log_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L90) · [`get_default_diagnostic_log_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L127) · [`VerboseDiagnosticLog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L138)

## [__init__.py](../../src/portable_pipe_tools/auto_comp_natron/open_comp/__init__.py)

`src/portable_pipe_tools/auto_comp_natron/open_comp/__init__.py` · Python

Expose the public comp-opening helpers.

**How it works**  
Re-exports executable lookup, portable plugin paths, launch environment, open_comp, create_and_open_comp and typed launch errors.

**Effects and checks**  
Import itself does not open Natron. Choose the creation path only when a new comp is intended. Check the returned launch result.

## [open_comp.py](../../src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py)

`src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py` · Python

Launch Natron with the selected comp and portable callbacks.

**How it works**  
Resolves the executable and comp path, constructs a child environment with the portable plugin directory and supplies the Smart Read load script.

**Effects and checks**  
Starts Natron. Missing projects and launch failures have separate errors. create_and_open_comp also creates a file, so check the destination before retrying.

**Source symbols**  
[`CompNotFoundError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L33) · [`CompOpenError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L39) · [`OpenCompResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L47) · [`get_portable_natron_plugins_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L55) · [`get_smart_read_onload_script_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L59) · [`get_natron_executable`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L63) · [`build_natron_environment`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L69) · [`open_comp_in_natron`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L94)

## [__init__.py](../../src/portable_pipe_tools/auto_comp_natron/render_comp/__init__.py)

`src/portable_pipe_tools/auto_comp_natron/render_comp/__init__.py` · Python

Expose the Auto Comp render process API.

**How it works**  
Re-exports the renderer and script lookup helpers, progress and completion types, pause, resume, polling and rendering functions.

**Effects and checks**  
Use the returned process handle to inspect the appropriate render. Importing these names alone performs no image writes or process control.

## [render_comp.py](../../src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py)

`src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py` · Python

Run and supervise a Natron Smart Write render.

**How it works**  
Inspects the project for Smart Write, resolves NatronRenderer and the render-all script, then starts the process with a status file and captured output.

**Effects and checks**  
Can pause, resume or terminate a renderer. Check completion, log and actual output files. Distinguish inspection errors, launch errors and failed renders.

**Source symbols**  
[`SmartWriteNotFoundError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L47) · [`CompRenderInspectionError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L53) · [`CompRenderLaunchError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L60) · [`CompRenderFailedError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L76) · [`RenderCompResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L81) · [`RenderCompCompletion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L105) · [`RenderCompProgress`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L112) · [`get_smart_write_render_script_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L122)

## [settings.py](../../src/portable_pipe_tools/auto_comp_natron/settings.py)

`src/portable_pipe_tools/auto_comp_natron/settings.py` · Python

Persist Auto Comp’s desktop preferences.

**How it works**  
Load and save helpers manage repository folder, Natron executable, verbose logging, log identity and browser selection in LocalSaveFiles/auto_comp_natron_local_save.json.

**Effects and checks**  
Changes workstation preferences. Missing or unreadable JSON loads as empty settings. Verify the selected paths when opening a different checkout.

**Source symbols**  
[`get_default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L11) · [`load_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L16) · [`load_saved_repository_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L25) · [`load_saved_natron_executable`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L30) · [`load_verbose_logging_enabled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L35) · [`load_log_username`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L40) · [`load_saved_browser_selection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L45) · [`save_repository_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/settings.py#L68)

## [source_media.py](../../src/portable_pipe_tools/auto_comp_natron/source_media.py)

`src/portable_pipe_tools/auto_comp_natron/source_media.py` · Python

Make the latest source EXRs available locally before compositing.

**How it works**  
find_latest_source_sequence locates the sequence. hydrate_latest_source_sequence checks file placeholder attributes and reads cloud-only inputs to trigger download.

**Effects and checks**  
Consumes network and disk space. Check the reported hydration result and failed paths before rendering. A visible filename alone does not confirm local availability.

**Source symbols**  
[`SourceHydrationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/source_media.py#L21) · [`SourceHydrationResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/source_media.py#L28) · [`find_latest_source_sequence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/source_media.py#L53) · [`hydrate_latest_source_sequence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/source_media.py#L118)

## [verify_smart_write_render_contract.py](../../src/portable_pipe_tools/auto_comp_natron/verify_smart_write_render_contract.py)

`src/portable_pipe_tools/auto_comp_natron/verify_smart_write_render_contract.py` · Python

Verify how Smart Write passes artist settings into render tasks.

**How it works**  
The verifier copies a test project, runs Natron with the supplied plugin path and captures submissions while checking native writers against exposed settings.

**Effects and checks**  
Reports contract markers or raises on mismatch. This is a renderer-driven settings test. Use a disposable project and check rendered pixels separately.

**Source symbols**  
[`verify_render_contract`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/verify_smart_write_render_contract.py#L239) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/verify_smart_write_render_contract.py#L297)

## [verify_smart_write_roundtrip.py](../../src/portable_pipe_tools/auto_comp_natron/verify_smart_write_roundtrip.py)

`src/portable_pipe_tools/auto_comp_natron/verify_smart_write_roundtrip.py` · Python

Check Smart Write persistence across a real Natron save and reload.

**How it works**  
verify_roundtrip stages a project copy and isolated profile, launches Natron with generated save and reload scripts and checks expected markers and directories.

**Effects and checks**  
Requires compatible Natron binaries and plugins. Validates restored settings and paths. Keep the test isolated from working artist projects.

**Source symbols**  
[`verify_roundtrip`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/verify_smart_write_roundtrip.py#L253) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/auto_comp_natron/verify_smart_write_roundtrip.py#L360)

## [__init__.py](../../src/portable_pipe_tools/defect_doctor/__init__.py)

`src/portable_pipe_tools/defect_doctor/__init__.py` · Python

Identify the Defect Doctor client package.

**How it works**  
The initializer declares the local desktop client and exposes its version. Application startup lives in __main__ or launch_defect_doctor.

**Effects and checks**  
Import alone does not open history or contact support. Check agent.py for the actual backend capability in this build.

## [__main__.py](../../src/portable_pipe_tools/defect_doctor/__main__.py)

`src/portable_pipe_tools/defect_doctor/__main__.py` · Python

Start Defect Doctor via Python module execution.

**How it works**  
Running the defect_doctor package imports app.main and calls it immediately. The package must already be on Python’s search path.

**Effects and checks**  
Opens the local desktop client and its history store. The direct checkout shortcut handles the source path automatically.

## [agent.py](../../src/portable_pipe_tools/defect_doctor/agent.py)

`src/portable_pipe_tools/defect_doctor/agent.py` · Python

Define the support-agent adapter boundary.

**How it works**  
AgentClient describes a reply stream. This checkout supplies DisconnectedAgent as the default implementation and allows a client to be injected.

**Effects and checks**  
The shipped adapter offers no remote support service. A locally saved conversation does not indicate that anyone received it.

**Source symbols**  
[`AgentClient`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/agent.py#L16) · [`DisconnectedAgent`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/agent.py#L23)

## [app.py](../../src/portable_pipe_tools/defect_doctor/app.py)

`src/portable_pipe_tools/defect_doctor/app.py` · Python

Run Defect Doctor’s Tk conversation interface.

**How it works**  
DoctorApp manages sessions, search, drafts, transcript export and preferences. Agent replies are handled in a worker while Tk updates remain on the UI thread.

**Effects and checks**  
Writes local history and can export transcripts. Check disclosures before sharing files. The default adapter is disconnected.

**Source symbols**  
[`label`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/app.py#L32) · [`button`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/app.py#L37) · [`ScrollPanel`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/app.py#L51) · [`DoctorApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/app.py#L72) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/app.py#L549)

## [defect_doctor_review.py](../../src/portable_pipe_tools/defect_doctor/dev/defect_doctor_review.py)

`src/portable_pipe_tools/defect_doctor/dev/defect_doctor_review.py` · Python

Capture the Defect Doctor layout for developer review.

**How it works**  
Opens a topmost Tk window with temporary history and invokes a workstation-specific screenshot helper after startup.

**Effects and checks**  
Writes defect_doctor_updated.png under LocalSaveFiles and closes the app. The external helper path limits portability. Avoid exposing private windows during capture.

## [launch_defect_doctor.py](../../src/portable_pipe_tools/defect_doctor/launch_defect_doctor.py)

`src/portable_pipe_tools/defect_doctor/launch_defect_doctor.py` · Python

Launch Defect Doctor without a package installation.

**How it works**  
Prepends the checkout’s src directory to sys.path and calls app.main when executed directly by the Windows wrapper.

**Effects and checks**  
Starts the local app using this checkout. Check Python and Tkinter availability if the main window never appears.

## [storage.py](../../src/portable_pipe_tools/defect_doctor/storage.py)

`src/portable_pipe_tools/defect_doctor/storage.py` · Python

Store Defect Doctor sessions, messages and preferences locally.

**How it works**  
Store uses validated session IDs and atomic JSON replacement. InstanceLock prevents competing writers. DEFECT_DOCTOR_DATA_DIR can override the local data folder.

**Effects and checks**  
History persists as readable files. Protect local conversations, preserve corrupt originals for diagnosis and avoid sharing the directory inadvertently.

**Source symbols**  
[`timestamp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/storage.py#L14) · [`default_data_dir`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/storage.py#L18) · [`Message`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/storage.py#L27) · [`Session`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/storage.py#L35) · [`Store`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/storage.py#L53) · [`InstanceLock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/storage.py#L132)

## [__init__.py](../../src/portable_pipe_tools/render_farm/__init__.py)

`src/portable_pipe_tools/render_farm/__init__.py` · Python

Expose the original filesystem farm’s queue utilities.

**How it works**  
Re-exports QueuePaths, QUEUE_FOLDER_NAMES and create_queue_folders from the root render_farm.queue module.

**Effects and checks**  
Import is passive. Calling the creation helper writes folders. Do not use this package’s filesystem queue model to infer current V2 dispatch state.

## [animations.py](../../src/portable_pipe_tools/render_farm/animations.py)

`src/portable_pipe_tools/render_farm/animations.py` · Python

Check the worker stage animations used in the original GUI.

**How it works**  
inspect_sprite_sheet reads the PNG header and validates dimensions and alpha against the 48-pixel frame layout. get_stage_sprite_paths finds the stage files.

**Effects and checks**  
Returns frame metadata or an error for invalid artwork. Missing sprites are a display issue and do not diagnose the renderer.

**Source symbols**  
[`SpriteSheetInfo`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/animations.py#L30) · [`inspect_sprite_sheet`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/animations.py#L38) · [`get_stage_sprite_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/animations.py#L74)

## [auto_refresh_interval.py](../../src/portable_pipe_tools/render_farm/auto_refresh_interval.py)

`src/portable_pipe_tools/render_farm/auto_refresh_interval.py` · Python

Translate legacy manager refresh settings to and from UI labels.

**How it works**  
format_auto_refresh_interval and parse_auto_refresh_interval handle the supported 1, 2, 5 and 10 minute choices and singular or plural labels.

**Effects and checks**  
Rejects unsupported values. The default is one minute. This governs the manager display, independently of worker queue polling.

**Source symbols**  
[`format_auto_refresh_interval`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/auto_refresh_interval.py#L12) · [`parse_auto_refresh_interval`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/auto_refresh_interval.py#L18)

## [auto_refresh_worker.py](../../src/portable_pipe_tools/render_farm/auto_refresh_worker.py)

`src/portable_pipe_tools/render_farm/auto_refresh_worker.py` · Python

Refresh the original manager display without blocking Tk.

**How it works**  
AutoRefreshWorker periodically asks for the current repository path and loads jobs and workers or invokes an injected snapshot loader.

**Effects and checks**  
Delivers snapshots or errors to the receiving queue. Check the selected root and refresh interval before interpreting an old display as a stopped worker.

**Source symbols**  
[`AutoRefreshResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/auto_refresh_worker.py#L27) · [`AutoRefreshWorker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/auto_refresh_worker.py#L34)

## [cloud_dispatch.py](../../src/portable_pipe_tools/render_farm/cloud_dispatch.py)

`src/portable_pipe_tools/render_farm/cloud_dispatch.py` · Python

Connect original farm clients to their dispatcher.

**How it works**  
DispatcherClient uses the configured role to check access, list jobs, obtain and renew leases, report outcomes or issue authorized management requests.

**Effects and checks**  
Connection settings are local and sensitive. Listing is read-only. Submission, completion, deletion, replacement and worker stop calls change shared state. Use the correct farm generation.

**Source symbols**  
[`DispatcherError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L35) · [`DispatcherConnectionError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L50) · [`DispatcherConfigurationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L54) · [`DispatcherConnection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L59) · [`CloudJobLease`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L77) · [`CloudClaimResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L92) · [`get_default_cloud_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L97) · [`load_cloud_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L106)

## [cloud_manager.py](../../src/portable_pipe_tools/render_farm/cloud_manager.py)

`src/portable_pipe_tools/render_farm/cloud_manager.py` · Python

Adapt original cloud queue records for the manager UI.

**How it works**  
Pages through dispatcher summaries and builds RenderJob and WorkerRecord values. hydrate_cloud_render_job fetches one complete payload, including available failure details and log tail.

**Effects and checks**  
Reads service data without claiming jobs. Load the detail record before assuming an absent field in a summary is missing at source.

**Source symbols**  
[`get_cloud_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_manager.py#L168) · [`hydrate_cloud_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_manager.py#L189) · [`get_cloud_render_workers`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_manager.py#L251)

## [cloud_queue.py](../../src/portable_pipe_tools/render_farm/cloud_queue.py)

`src/portable_pipe_tools/render_farm/cloud_queue.py` · Python

Track a leased legacy cloud job through local execution and recovery.

**How it works**  
Materializes its package in the worker spool, stores pending completion updates, sends result details and retries unsent records after an interruption.

**Effects and checks**  
Can report terminal status, archive logs to Dropbox and quarantine stale updates. Check pending records and service state before resubmitting an apparently stranded job.

**Source symbols**  
[`get_default_cloud_spool_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_queue.py#L46) · [`materialize_cloud_job_package`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_queue.py#L62) · [`publish_cloud_render_logs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_queue.py#L209) · [`finish_cloud_claimed_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_queue.py#L346) · [`finish_invalid_cloud_claim`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_queue.py#L412) · [`reconcile_pending_cloud_updates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/cloud_queue.py#L459)

## [create_development_test_jobs.py](../../src/portable_pipe_tools/render_farm/create_development_test_jobs.py)

`src/portable_pipe_tools/render_farm/create_development_test_jobs.py` · Python

Create dummy completed jobs for testing manager deletion.

**How it works**  
create_development_test_jobs accepts an existing repository root and a positive count, defaulting to five. It builds packages under Development/renderFarm.

**Effects and checks**  
Writes real job.json and result.json files to the completed queue. Use an isolated fixture root. These packages contain simulated results and no rendered media.

**Source symbols**  
[`create_development_test_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/create_development_test_jobs.py#L19)

## [delete_render_jobs.py](../../src/portable_pipe_tools/render_farm/delete_render_jobs.py)

`src/portable_pipe_tools/render_farm/delete_render_jobs.py` · Python

Permanently remove selected original farm jobs.

**How it works**  
Validates local package locations and distinguishes cloud-controlled rows from legacy packages. The dispatcher variant coordinates service deletion with eligible local removal.

**Effects and checks**  
Can delete dispatcher records and complete job directories. Confirm selection, preserve necessary logs and inspect per-job errors for partial completion before retrying.

**Source symbols**  
[`DeleteRenderJobsResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/delete_render_jobs.py#L24) · [`delete_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/delete_render_jobs.py#L47) · [`delete_render_jobs_with_dispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/delete_render_jobs.py#L82)

## [engine_discovery.py](../../src/portable_pipe_tools/render_farm/engine_discovery.py)

`src/portable_pipe_tools/render_farm/engine_discovery.py` · Python

Resolve an installed Unreal Editor for an original worker job.

**How it works**  
Reads launcher installation records, registry associations and known install locations. Tries the project association and checks applicable versions against engine build metadata.

**Effects and checks**  
Returns the editor command executable or a lookup failure. Verify custom associations explicitly. This legacy discovery code does not register V2 projects.

**Source symbols**  
[`EngineInstallation`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/engine_discovery.py#L17) · [`path_engine_matches_versions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/engine_discovery.py#L116) · [`find_installed_unreal_editor`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/engine_discovery.py#L126)

## [get_all_render_jobs.py](../../src/portable_pipe_tools/render_farm/get_all_render_jobs.py)

`src/portable_pipe_tools/render_farm/get_all_render_jobs.py` · Python

Build a manager inventory from filesystem queue packages.

**How it works**  
get_all_render_jobs walks each project’s renderFarm and its five queue states, reading job.json and result.json where available.

**Effects and checks**  
Returns normalized jobs and load errors. Check the folder state and JSON before trusting a partial record. It does not query the hosted V2 service.

**Source symbols**  
[`get_all_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/get_all_render_jobs.py#L28)

## [get_render_job_details.py](../../src/portable_pipe_tools/render_farm/get_render_job_details.py)

`src/portable_pipe_tools/render_farm/get_render_job_details.py` · Python

Present a selected original farm job as readable sections.

**How it works**  
get_render_job_details formats submission, render settings, worker timing, outputs, results and advanced fields from a RenderJob.

**Effects and checks**  
Returns display data without changing the job. Compare submitted and resolved output paths, warnings and time values when diagnosing a failed delivery.

**Source symbols**  
[`JobDetail`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/get_render_job_details.py#L15) · [`JobDetailSection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/get_render_job_details.py#L21) · [`get_render_job_details`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/get_render_job_details.py#L26)

## [get_render_log.py](../../src/portable_pipe_tools/render_farm/get_render_log.py)

`src/portable_pipe_tools/render_farm/get_render_log.py` · Python

Read the best available log for a selected legacy job.

**How it works**  
Prefers a saved cloud log tail, then tries the packaged Unreal log and captured stdout with bounded file-lock retries.

**Effects and checks**  
Returns log text or a diagnostic with status and failure details. Truncated cloud output may omit the first error. Check the rendering machine’s spool for the full log.

**Source symbols**  
[`get_render_log`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/get_render_log.py#L13)

## [git_sync.py](../../src/portable_pipe_tools/render_farm/git_sync.py)

`src/portable_pipe_tools/render_farm/git_sync.py` · Python

Fast-forward a clean legacy worker or project checkout.

**How it works**  
pull_latest_branch determines the repository root, current branch and upstream, checks for tracked and untracked changes, performs a fast-forward-only pull and verifies upstream parity.

**Effects and checks**  
Changes the checkout on success. Inspect git_pull.log and the resulting commit. Resolve dirty, detached or divergent work with the owner before retrying.

**Source symbols**  
[`GitPullError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/git_sync.py#L23) · [`GitPullResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/git_sync.py#L28) · [`pull_latest_branch`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/git_sync.py#L129) · [`write_git_pull_log`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/git_sync.py#L341)

## [listener.py](../../src/portable_pipe_tools/render_farm/listener.py)

`src/portable_pipe_tools/render_farm/listener.py` · Python

Control the legacy worker’s continuous polling state.

**How it works**  
ContinuousWorkerState tracks active checks, stop requests and completion. The interval helper validates input and adds exponential backoff and jitter during idle periods.

**Effects and checks**  
Returns the next action and wait timing. A stop request can mean finish the current operation. Confirm status before assuming a job was interrupted.

**Source symbols**  
[`ListenerAction`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/listener.py#L15) · [`parse_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/listener.py#L22) · [`adaptive_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/listener.py#L38) · [`waiting_status`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/listener.py#L75) · [`ContinuousWorkerState`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/listener.py#L81)

## [local_paths.py](../../src/portable_pipe_tools/render_farm/local_paths.py)

`src/portable_pipe_tools/render_farm/local_paths.py` · Python

Map legacy worker outputs to the local show root.

**How it works**  
Validates relative components, confines targets to the output tree and checks conflicts. Missing overwrite flags default to true for enabled outputs in this original worker.

**Effects and checks**  
Can delete the old EXR folder and MP4 before rendering when every conflict is replaceable. Verify both flags and paths or choose a fresh version.

**Source symbols**  
[`WorkerOutputMapping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L22) · [`derive_show_file_server_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L34) · [`output_relative_parts`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L117) · [`resolve_worker_output_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L124) · [`mp4_output_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L156) · [`exr_output_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L171) · [`find_existing_output_targets`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L201) · [`prepare_worker_output_mapping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/local_paths.py#L224)

## [manage_render_jobs.py](../../src/portable_pipe_tools/render_farm/manage_render_jobs.py)

`src/portable_pipe_tools/render_farm/manage_render_jobs.py` · Python

Manage legacy job recovery, blacklists and failed retries.

**How it works**  
Checks local and dispatcher state before clearing blacklists, moving a stranded package back to the queue or creating a replacement job with fresh runtime fields.

**Effects and checks**  
Resubmission can remove the failed source. Preserve evidence and verify the replacement ID. If cleanup fails, check whether the new job is already queued before retrying.

**Source symbols**  
[`clear_render_job_blacklist`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L53) · [`recover_stalled_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L97) · [`resubmit_failed_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L173)

## [manager_settings.py](../../src/portable_pipe_tools/render_farm/manager_settings.py)

`src/portable_pipe_tools/render_farm/manager_settings.py` · Python

Remember the original manager’s repository and refresh choices.

**How it works**  
Load and save helpers read farm_render_manager_local_save.json under LocalSaveFiles, validate the refresh choices and update the stored JSON atomically.

**Effects and checks**  
Changes local UI preferences. Confirm the saved Dropbox root and interval after moving a checkout. These values do not change worker polling.

**Source symbols**  
[`get_default_manager_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L20) · [`load_manager_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L25) · [`load_saved_dropbox_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L33) · [`load_saved_auto_refresh_enabled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L38) · [`load_saved_auto_refresh_interval_minutes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L53) · [`save_dropbox_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L72) · [`save_auto_refresh_enabled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L86) · [`save_auto_refresh_interval_minutes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/manager_settings.py#L100)

## [queue.py](../../src/portable_pipe_tools/render_farm/queue.py)

`src/portable_pipe_tools/render_farm/queue.py` · Python

Coordinate the original five-folder job lifecycle.

**How it works**  
Discovers eligible candidates, checks blacklists and claims by renaming packages. Writes atomic job and result JSON, retries transient locks and reconciles interrupted transitions.

**Effects and checks**  
Moves jobs among submission, waiting, rendering, complete and failed states. Inspect both path and JSON after a conflict. Hosted V2 has its own dispatch mechanism.

**Source symbols**  
[`QueuePaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L58) · [`JobCandidate`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L92) · [`utc_now`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L102) · [`safe_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L110) · [`default_worker_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L115) · [`create_queue_folders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L119) · [`retry_transient_windows_lock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L128) · [`create_directory_with_retry`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/queue.py#L173)

## [render_job.py](../../src/portable_pipe_tools/render_farm/render_job.py)

`src/portable_pipe_tools/render_farm/render_job.py` · Python

Represent one job in the original manager.

**How it works**  
The frozen RenderJob dataclass groups identity, queue state, timing, frame counts, worker, control source, payloads and any load error.

**Effects and checks**  
It is a snapshot assembled by loaders. Refresh before acting on a stale or incomplete record. Constructing the object does not change the queue.

**Source symbols**  
[`RenderJob`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/render_job.py#L9)

## [render_time.py](../../src/portable_pipe_tools/render_farm/render_time.py)

`src/portable_pipe_tools/render_farm/render_time.py` · Python

Calculate legacy job runtime for display and sorting.

**How it works**  
Parses timestamps in UTC, uses the finish time for terminal jobs and the current time for an active render, then formats hours, minutes and seconds.

**Effects and checks**  
Provides elapsed render time. Queue wait time and artist effort are separate measures. Check the source timestamps if a duration is missing.

**Source symbols**  
[`render_duration_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/render_time.py#L7) · [`format_render_time`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/render_time.py#L30)

## [self_update.py](../../src/portable_pipe_tools/render_farm/self_update.py)

`src/portable_pipe_tools/render_farm/self_update.py` · Python

Update the original worker application checkout.

**How it works**  
Resolves the repository root from launcher configuration or the installed module path and calls the Git pull helper. The result records whether the checkout changed.

**Effects and checks**  
A changed checkout can trigger wrapper restart code 75. Check the selected repository, clean status and new commit before diagnosing startup behavior.

**Source symbols**  
[`RenderWorkerUpdateResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/self_update.py#L21) · [`resolve_render_worker_repository_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/self_update.py#L33) · [`update_render_worker_checkout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/self_update.py#L51)

## [settings.py](../../src/portable_pipe_tools/render_farm/settings.py)

`src/portable_pipe_tools/render_farm/settings.py` · Python

Store the original worker’s local launch configuration.

**How it works**  
Read and update helpers persist farm root, editor executable, local project, polling interval and timeout in LocalSaveFiles/render_worker_local_save.json.

**Effects and checks**  
Writes local JSON, separate from project and dispatcher data. Confirm paths and timeout units when moving a workstation or checkout.

**Source symbols**  
[`get_default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L16) · [`load_local_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L21) · [`update_local_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L29) · [`load_saved_render_farm_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L44) · [`load_saved_unreal_editor_cmd`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L49) · [`load_saved_local_uproject`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L54) · [`load_saved_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L59) · [`load_saved_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/settings.py#L64)

## [sort_render_jobs.py](../../src/portable_pipe_tools/render_farm/sort_render_jobs.py)

`src/portable_pipe_tools/render_farm/sort_render_jobs.py` · Python

Sort jobs in the original manager’s table.

**How it works**  
Validates the selected column and converts timestamps, numbers and text into appropriate sort keys. Keeps blank values at the end.

**Effects and checks**  
Returns reordered display rows. Sorting the table does not change dispatch priority, assignment or the order in which workers claim jobs.

**Source symbols**  
[`default_sort_descending`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/sort_render_jobs.py#L28) · [`sort_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/sort_render_jobs.py#L34)

## [unreal_runner.py](../../src/portable_pipe_tools/render_farm/unreal_runner.py)

`src/portable_pipe_tools/render_farm/unreal_runner.py` · Python

Launch and supervise an Unreal Movie Render Graph job from the original worker.

**How it works**  
Resolves editor and project, validates the payload, builds a command, captures output and monitors timeout or cancellation. Interprets the returned Unreal result.

**Effects and checks**  
Can launch Unreal and write real media. Inspect unreal.log, unreal_stdout.log and unreal_result.json for the same job and attempt, then verify output files.

**Source symbols**  
[`UnrealExecutionResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/unreal_runner.py#L55) · [`resolve_unreal_editor_cmd`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/unreal_runner.py#L109) · [`resolve_unreal_project`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/unreal_runner.py#L150) · [`validate_real_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/unreal_runner.py#L174) · [`build_unreal_command`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/unreal_runner.py#L213) · [`execute_unreal_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/unreal_runner.py#L459)

## [worker.py](../../src/portable_pipe_tools/render_farm/worker.py)

`src/portable_pipe_tools/render_farm/worker.py` · Python

Process one legacy farm job from claim to completion.

**How it works**  
run_once handles queue reconciliation, job selection, optional dispatcher leases, project preparation, simulation or Unreal execution and reporting. The CLI accepts a farm root and optional --init-only.

**Effects and checks**  
Can change queue status even in simulation. CLI rendering requires --render-with-unreal. Check the result package and any pending cloud update before claiming success.

**Source symbols**  
[`WorkerStage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/worker.py#L70) · [`WorkerResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/worker.py#L92) · [`run_once`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/worker.py#L172) · [`build_argument_parser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/worker.py#L629) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/worker.py#L685)

## [workers.py](../../src/portable_pipe_tools/render_farm/workers.py)

`src/portable_pipe_tools/render_farm/workers.py` · Python

Advertise original workers and convey stop requests.

**How it works**  
WorkerHeartbeat writes per-worker status and progress under Workers. Readers calculate heartbeat age. STOP markers request shutdown and protect against competing local instances.

**Effects and checks**  
Writes or removes status and stop files. A stale record can reflect delayed synchronization. Confirm worker activity before reassigning anything.

**Source symbols**  
[`WorkerAlreadyActiveError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L35) · [`WorkerStopRequestedError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L39) · [`WorkerPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L44) · [`WorkerRecord`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L66) · [`ensure_workers_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L131) · [`create_worker_stop_request`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L137) · [`clear_worker_stop_request`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L150) · [`read_worker_record`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/workers.py#L197)

## [render_hero.py](../../src/portable_pipe_tools/render_hero.py)

`src/portable_pipe_tools/render_hero.py` · Python

Promote a selected version of Unreal EXR frames to _hero.

**How it works**  
Checks the shot’s lite/unreal/_output hierarchy, rejects redirects, empty frames and filename collisions, then copies frames with stable shot-and-frame names and verifies source and destination signatures.

**Effects and checks**  
Clears _hero first. A failure can leave a partial set. Preserve prior media before promotion and verify all expected frames. Numbered sources stay intact.

**Source symbols**  
[`RenderVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L25) · [`ShotRenders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L36) · [`PromotionResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L47) · [`discover_shows`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L80) · [`discover_sequences`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L88) · [`discover_shots`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L121) · [`make_hero_filename`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L135) · [`promote_render`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_hero.py#L189)

## [__init__.py](../../src/portable_pipe_tools/show_manager/__init__.py)

`src/portable_pipe_tools/show_manager/__init__.py` · Python

Group the original desktop Show Manager and Shot Manager modules.

**How it works**  
Launchers select the appropriate submodule under portable_pipe_tools.show_manager. Show structure and sequence-level edit comparison have independent entry points.

**Effects and checks**  
Use show_manager_core for folder creation and shot_manager_core for editorial work. Package import alone cannot synchronize Unreal or ftrack.
