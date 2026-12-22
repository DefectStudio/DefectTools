# Manager V2 · part 1

[All scripts](README.md) · 70 files · Static review at `35d50d4` · 21 December 2026

## [build_shot_manager.bat](../../render_v2/manager/build_scripts/build_shot_manager.bat)

`render_v2/manager/build_scripts/build_shot_manager.bat` · BAT

Packages this source tree’s Shot Manager for Windows.

**How it works**  
The batch file creates a Python 3.12 build environment, installs dependencies and generates a PyInstaller launcher for shot_manager_core.main.

**Effects and checks**  
Deletes the previous build tree and dist/ShotManager. Preserve needed artifacts first and distribute the whole rebuilt folder.

## [configure_cloud_dispatcher.bat](../../render_v2/manager/configure_cloud_dispatcher.bat)

`render_v2/manager/configure_cloud_dispatcher.bat` · BAT

Opens the manager tree’s manual dispatcher setup.

**How it works**  
The batch file selects the manager source path and starts the role verification dialog through py -3.

**Effects and checks**  
Verify and Save stores local access details. Use the regular company launcher for normal Manager startup and keep role credentials private.

## [run_manager_v2_company.bat](../../render_v2/manager/run_manager_v2_company.bat)

`render_v2/manager/run_manager_v2_company.bat` · BAT

Provides a company-specific alias for Manager V2.

**How it works**  
Calls the same top-level tools/run_manager_v2.bat with the supplied arguments, including any profile override.

**Effects and checks**  
Opens the shared farm. Use the separate local launcher for isolated dispatcher development.

## [run_manager_v2_local.bat](../../render_v2/manager/run_manager_v2_local.bat)

`render_v2/manager/run_manager_v2_local.bat` · BAT

Opens Manager V2 against the local development dispatcher.

**How it works**  
Starts tools/manager_v2_local.py with the windowed Python launcher and manager source path.

**Effects and checks**  
Uses a separate demo settings file. Start the local backend first and confirm the Local window title.

## [run_manager_v2.bat](../../render_v2/manager/run_manager_v2.bat)

`render_v2/manager/run_manager_v2.bat` · BAT

Opens the company Manager from inside the manager source tree.

**How it works**  
Forwards arguments to the repository’s tools/run_manager_v2.bat so Python loads the correct package.

**Effects and checks**  
Starts the hosted GUI. Check the selected project before using any job controls.

## [run_v2_backend.bat](../../render_v2/manager/run_v2_backend.bat)

`render_v2/manager/run_v2_backend.bat` · BAT

Runs the isolated development backend from the Manager source tree.

**How it works**  
Invokes the project’s local Wrangler installation to apply local D1 migrations, then starts the development service with persistent local storage.

**Effects and checks**  
Updates local database state. Requires installed Node dependencies and a free development port. Keep production configuration separate.

## [auto_comp_natron.bat](../../render_v2/manager/tools/auto_comp_natron.bat)

`render_v2/manager/tools/auto_comp_natron.bat` · BAT

Launches this tree’s Natron Auto Comp browser.

**How it works**  
Resolves the source path, checks for the Windows pyw launcher and starts auto_comp_natron_app in the background with forwarded arguments.

**Effects and checks**  
A successful batch exit only confirms launch. Check the actual Tk panel before selecting comps or queuing renders.

## [create_test_render_job.bat](../../render_v2/manager/tools/create_test_render_job.bat)

`render_v2/manager/tools/create_test_render_job.bat` · BAT

Submits a synthetic package to a filesystem queue.

**How it works**  
Forwards the farm root and optional shot, priority, version and range to render_farm.test_job through py -3.

**Effects and checks**  
Creates a claimable test job and prints its path. Never target a shared production queue for a smoke test.

## [farm_render_manager.bat](../../render_v2/manager/tools/farm_render_manager.bat)

`render_v2/manager/tools/farm_render_manager.bat` · BAT

Opens the underlying farm interface directly.

**How it works**  
Sets this manager source root and passes arguments to portable_pipe_tools.apps.farm_render_manager_app via the Python launcher.

**Effects and checks**  
Bypasses the company bootstrap. Verify connection and project scope before using controls. The normal hosted entry is tools/run_manager_v2.bat at repository root.

## [hello_world.bat](../../render_v2/manager/tools/hello_world.bat)

`render_v2/manager/tools/hello_world.bat` · BAT

Runs a minimal Python and Tk launch check.

**How it works**  
Starts portable_pipe_tools.apps.hello_world through the Windows Python launcher with the manager source path.

**Effects and checks**  
Expect a small Hello World window. Closing it tests GUI startup only, without using the dispatcher.

## [natron_with_portable_plugins.bat](../../render_v2/manager/tools/natron_with_portable_plugins.bat)

`render_v2/manager/tools/natron_with_portable_plugins.bat` · BAT

Starts Natron with the portable node collection.

**How it works**  
Resolves this copy of natron_plugins, prepends it to NATRON_PLUGIN_PATH and launches the configured Natron executable with supplied arguments.

**Effects and checks**  
Changes the plugin search path for the launched session. Check the hard-coded executable location and availability of Smart Read and Smart Write.

## [project_registry_local_demo.bat](../../render_v2/manager/tools/project_registry_local_demo.bat)

`render_v2/manager/tools/project_registry_local_demo.bat` · BAT

Launches the project registry demonstration interface.

**How it works**  
Starts manager_v2_local.py through the windowed Python launcher against the local development environment.

**Effects and checks**  
Opens the Local Manager and writes demo preferences. The local backend must be running for dispatcher checks.

## [render_worker_gui.bat](../../render_v2/manager/tools/render_worker_gui.bat)

`render_v2/manager/tools/render_worker_gui.bat` · BAT

Starts the older worker GUI packaged with the Manager.

**How it works**  
Checks for Git, starts apps.render_worker_app with the manager source path and loops on update exit code 75.

**Effects and checks**  
Check saved settings before launch. A successful startup check can start listening and claim work without confirmation. For the registered V2 worker use tools/render_worker_v2.bat.

## [render_worker.bat](../../render_v2/manager/tools/render_worker.bat)

`render_v2/manager/tools/render_worker.bat` · BAT

Runs one compatibility worker operation from the manager tree.

**How it works**  
Passes the selected farm root and options to render_farm.worker via py -3 using manager-local modules.

**Effects and checks**  
Use a disposable filesystem queue. CLI defaults can mark work complete without rendering. --init-only prepares folders without claiming. --render-with-unreal requests a real render.

## [shot_manager.bat](../../render_v2/manager/tools/shot_manager.bat)

`render_v2/manager/tools/shot_manager.bat` · BAT

Opens the manager copy of desktop Shot Manager.

**How it works**  
Resolves the manager tree’s show_manager.shot_manager_core. This version selects a single recognizable XML picture track.

**Effects and checks**  
Can edit metadata and export proposals. Use the repository-level tools/shot_manager.bat for the current editorial comparison and verify overlaps in Resolve.

## [show_manager.bat](../../render_v2/manager/tools/show_manager.bat)

`render_v2/manager/tools/show_manager.bat` · BAT

Opens the manager copy of Show Manager.

**How it works**  
Uses the manager package root and launches apps.show_manager_app through py -3.

**Effects and checks**  
Preview or validate the proposed show tree first. Create can write directories and manifest files to the selected root.

## [build_farm_render_manager_icon.py](../../render_v2/manager/build_scripts/build_farm_render_manager_icon.py)

`render_v2/manager/build_scripts/build_farm_render_manager_icon.py` · Python

Builds the Manager icon assets.

**How it works**  
Run main in a Windows build environment with Pillow and Segoe UI Emoji. It draws the camera badge on a transparent canvas.

**Effects and checks**  
Overwrites the packaged PNG and multi-resolution ICO. Inspect small taskbar sizes before distribution.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/build_scripts/build_farm_render_manager_icon.py#L18)

## [smart_read_core.py](../../render_v2/manager/natron_plugins/smart_read_core.py)

`render_v2/manager/natron_plugins/smart_read_core.py` · Python

Discovers versioned EXR inputs for Smart Read.

**How it works**  
Derives the shot root from the comp location, scans candidate version folders for matching frame sequences and sorts numeric versions.

**Effects and checks**  
Returns version records or no match. Check shot and element naming before assuming a newer plate is missing.

**Source symbols**  
[`ExrVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_read_core.py#L15) · [`project_directory_from_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_read_core.py#L24) · [`shot_root_from_project_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_read_core.py#L36) · [`find_exr_versions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_read_core.py#L90) · [`latest_exr_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_read_core.py#L120)

## [smart_write_core.py](../../render_v2/manager/natron_plugins/smart_write_core.py)

`render_v2/manager/natron_plugins/smart_write_core.py` · Python

Plans Smart Write filenames independently of Natron.

**How it works**  
Scans existing version numbers and builds EXR frame patterns, MP4 and MOV names plus a stable _hero sequence for the shot.

**Effects and checks**  
Returns paths without rendering. A new numbered output can still share its Hero target with older renders.

**Source symbols**  
[`SmartWritePaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_write_core.py#L17) · [`existing_output_versions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_write_core.py#L25) · [`next_output_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_write_core.py#L60) · [`build_output_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/smart_write_core.py#L70)

## [SmartRead.py](../../render_v2/manager/natron_plugins/SmartRead.py)

`render_v2/manager/natron_plugins/SmartRead.py` · Python

Defines the Smart Read node for Natron.

**How it works**  
Natron calls createInstance to construct a native reader, connect its output and expose the version controls. SmartReadExt installs the callbacks.

**Effects and checks**  
Adds a grouped node. If the controls appear but versions stay empty, check the extension and the shot path.

**Source symbols**  
[`getPluginID`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartRead.py#L18) · [`getLabel`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartRead.py#L22) · [`getVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartRead.py#L26) · [`getGrouping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartRead.py#L30) · [`getPluginDescription`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartRead.py#L34) · [`createInstance`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartRead.py#L38)

## [SmartReadExt.py](../../render_v2/manager/natron_plugins/SmartReadExt.py)

`render_v2/manager/natron_plugins/SmartReadExt.py` · Python

Keeps a Smart Read node linked to its selected EXR version.

**How it works**  
Parameter and project-load callbacks discover versions, update the menu and label, replace or reload the internal reader and schedule viewer refreshes.

**Effects and checks**  
Changes the loaded graph. Verify the selected version and actual picture after reopening a comp.

**Source symbols**  
[`refreshVersions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartReadExt.py#L204) · [`onParamChanged`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartReadExt.py#L273) · [`afterProjectLoaded`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartReadExt.py#L323) · [`scheduleGuiRefresh`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartReadExt.py#L335) · [`createInstanceExt`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartReadExt.py#L382)

## [SmartReadOnLoad.py](../../render_v2/manager/natron_plugins/SmartReadOnLoad.py)

`render_v2/manager/natron_plugins/SmartReadOnLoad.py` · Python

Refreshes portable Natron nodes when a saved comp opens.

**How it works**  
Natron supplies the app. The script calls SmartReadExt and SmartWriteExt directly in background mode or schedules GUI refreshes.

**Effects and checks**  
Updates the restored readers and writers in memory. Confirm both extensions are on the plug-in path.

## [SmartWrite.py](../../render_v2/manager/natron_plugins/SmartWrite.py)

`render_v2/manager/natron_plugins/SmartWrite.py` · Python

Defines the Natron Smart Write group and its controls.

**How it works**  
createInstance builds the pass-through graph with output checkboxes and render buttons. SmartWriteExt supplies path and writer behavior.

**Effects and checks**  
Creates the node. Verify each output choice before rendering, especially the shared Hero destination.

**Source symbols**  
[`getPluginID`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWrite.py#L17) · [`getLabel`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWrite.py#L21) · [`getVersion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWrite.py#L25) · [`getGrouping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWrite.py#L29) · [`getPluginDescription`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWrite.py#L33) · [`createInstance`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWrite.py#L55)

## [SmartWriteExt.py](../../render_v2/manager/natron_plugins/SmartWriteExt.py)

`render_v2/manager/natron_plugins/SmartWriteExt.py` · Python

Implements Smart Write output selection, writer configuration and rendering.

**How it works**  
Natron callbacks resolve versioned paths, create concrete internal writers, synchronize exposed format settings and select enabled targets.

**Effects and checks**  
Can create output directories and render files. Inspect version, formats and Hero settings before using shared media.

**Source symbols**  
[`refreshOutputs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteExt.py#L862) · [`onParamChanged`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteExt.py#L915) · [`afterProjectLoaded`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteExt.py#L962) · [`scheduleGuiRefresh`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteExt.py#L973) · [`createInstanceExt`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteExt.py#L989)

## [SmartWriteRenderAll.py](../../render_v2/manager/natron_plugins/SmartWriteRenderAll.py)

`render_v2/manager/natron_plugins/SmartWriteRenderAll.py` · Python

Renders enabled Smart Write outputs for an open background comp.

**How it works**  
The Natron command script walks groups, collects enabled writers and uses SmartWriteRenderProgress to track the render.

**Effects and checks**  
Writes selected outputs and closes the project to prevent a second full-range render. Check the status report and actual files.

## [SmartWriteRenderProgress.py](../../render_v2/manager/natron_plugins/SmartWriteRenderProgress.py)

`render_v2/manager/natron_plugins/SmartWriteRenderProgress.py` · Python

Reports Smart Write render progress to the calling process.

**How it works**  
configure maps writer names, output paths and frame ranges. afterFrameRender updates locked state and output scans check expected files.

**Effects and checks**  
Writes status and completion or error details. Check missing frames even when a writer reports progress.

**Source symbols**  
[`log_event`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteRenderProgress.py#L33) · [`configure`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteRenderProgress.py#L287) · [`validate_outputs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteRenderProgress.py#L362) · [`afterFrameRender`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteRenderProgress.py#L390) · [`complete`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteRenderProgress.py#L434) · [`failed`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/natron_plugins/SmartWriteRenderProgress.py#L455)

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/__init__.py)

`render_v2/manager/src/portable_pipe_tools/__init__.py` · Python

Identifies the manager tree’s portable_pipe_tools package.

**How it works**  
Python reads its __version__ constant when importing this source root.

**Effects and checks**  
Exposes a package version without launching a GUI. Use the checkout revision to distinguish similarly named Manager and Worker modules.

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/apps/__init__.py)

`render_v2/manager/src/portable_pipe_tools/apps/__init__.py` · Python

Marks the manager tree’s applications namespace.

**How it works**  
Python resolves the individual GUI modules through portable_pipe_tools.apps when the manager source root is active.

**Effects and checks**  
Importing this empty initializer launches nothing. Choose the matching batch launcher to open a tool.

## [auto_comp_natron_app.py](../../render_v2/manager/src/portable_pipe_tools/apps/auto_comp_natron_app.py)

`render_v2/manager/src/portable_pipe_tools/apps/auto_comp_natron_app.py` · Python

Runs the Natron Auto Comp desktop panel.

**How it works**  
Browse the show and shots, choose a template and output options, then create, open or queue comps. The app coordinates source hydration and render progress.

**Effects and checks**  
Can download plates, create comps and launch Natron renders. Check the selected shots and output destinations.

**Source symbols**  
[`RenderQueueJob`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/auto_comp_natron_app.py#L73) · [`AutoCompNatronApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/auto_comp_natron_app.py#L80) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/auto_comp_natron_app.py#L2677)

## [cloud_dispatcher_setup_app.py](../../render_v2/manager/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py)

`render_v2/manager/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py` · Python

Verifies dispatcher access for a selected machine role.

**How it works**  
The Tk dialog checks the supplied connection against the dispatcher, compares the returned role and saves settings only on success.

**Effects and checks**  
Updates local connection settings. A failed verification warrants checking role and environment with the farm administrator.

**Source symbols**  
[`CloudDispatcherSetupApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py#L22) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py#L151)

## [farm_render_manager_app.py](../../render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_app.py)

`render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_app.py` · Python

Implements the Manager V2 Jobs, Workers and Schedule views.

**How it works**  
The company launcher creates FarmRenderManagerApp. It polls dispatcher state, filters jobs and routes context menus to job, group, schedule and worker handlers.

**Effects and checks**  
Refresh reads shared state. Control actions change the farm. Verify the selected job IDs and review schedule history separately.

**Source symbols**  
[`ListColumn`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_app.py#L122) · [`format_submitted_pacific`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_app.py#L200) · [`FarmRenderManagerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_app.py#L236) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_app.py#L3440)

## [farm_render_manager_icon.py](../../render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_icon.py)

`render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_icon.py` · Python

Applies the Manager window and taskbar identity.

**How it works**  
Startup helpers configure the Windows application identity and load the packaged icon for the Tk window.

**Effects and checks**  
Changes window presentation only. Check packaged assets if the icon is missing.

**Source symbols**  
[`configure_windows_app_identity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_icon.py#L15) · [`apply_farm_render_manager_icon`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/farm_render_manager_icon.py#L24)

## [hello_world.py](../../render_v2/manager/src/portable_pipe_tools/apps/hello_world.py)

`render_v2/manager/src/portable_pipe_tools/apps/hello_world.py` · Python

Checks whether the local Python GUI stack opens.

**How it works**  
main creates a small Tk window with a Hello World label and an OK button.

**Effects and checks**  
OK closes the window. Success confirms basic Tk support only, without testing farm or Unreal access.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/hello_world.py#L5)

## [render_worker_app.py](../../render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py)

`render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py` · Python

Runs the older worker interface bundled with the manager tree.

**How it works**  
RenderWorkerApp manages farm path, engine settings, polling, timeouts, heartbeats and background processing through this tree’s worker modules.

**Effects and checks**  
Check saved settings before launch. A successful startup check can start listening and claim work without confirmation. For the registered V2 worker use tools/render_worker_v2.bat.

**Source symbols**  
[`parse_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L102) · [`format_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L120) · [`format_job_activity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L125) · [`QueueLogHandler`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L148) · [`BackgroundCompletion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L163) · [`ListenerConfiguration`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L172) · [`RenderWorkerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L183) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/render_worker_app.py#L1846)

## [show_manager_app.py](../../render_v2/manager/src/portable_pipe_tools/apps/show_manager_app.py)

`render_v2/manager/src/portable_pipe_tools/apps/show_manager_app.py` · Python

Provides the show folder setup window.

**How it works**  
Choose a repository root and show name. The Tk panel delegates Preview, Create and Validate to show_manager_core and displays the resulting log.

**Effects and checks**  
Create writes the show structure. Preview the destination before committing any folder changes.

**Source symbols**  
[`ShowManagerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/show_manager_app.py#L14) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/apps/show_manager_app.py#L223)

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/__init__.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/__init__.py` · Python

Declares the Natron auto-comp support package.

**How it works**  
The application imports its creation, opening, rendering and settings helpers through this namespace.

**Effects and checks**  
This initializer contains documentation only. Use the Auto Comp launcher for the interactive workflow.

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/__init__.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/__init__.py` · Python

Exposes the public comp creation helpers.

**How it works**  
Imports create_comp, template and destination lookup functions, SmartWriteOutputOptions and creation errors into the package namespace.

**Effects and checks**  
Importing does not copy a template. Callers can check the target and handle an existing comp explicitly.

## [create_comp.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py` · Python

Creates a shot-specific Natron project from a template.

**How it works**  
create_comp validates the selection, finds a candidate template, copies it without overwriting, then sets project paths and Smart Write output choices.

**Effects and checks**  
Writes a comp file. Check the template match, output switches and any existing-file warning.

**Source symbols**  
[`CompAlreadyExistsError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L31) · [`CompTemplateNotFoundError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L37) · [`CreateCompResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L45) · [`SmartWriteOutputOptions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L52) · [`get_comp_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L67) · [`get_bundled_template_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L83) · [`get_template_candidates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L87) · [`create_comp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/create_comp/create_comp.py#L202)

## [diagnostic_logging.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py` · Python

Collects optional diagnostics for Natron Auto Comp.

**How it works**  
Resolves Dropbox information and an appropriate log directory, sanitizes user folder names and records verbose operation details.

**Effects and checks**  
Can write diagnostic files in a shared location. Review log contents before distributing them.

**Source symbols**  
[`get_dropbox_info_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L27) · [`get_dropbox_host_id`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L48) · [`get_shared_diagnostic_log_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L90) · [`get_default_diagnostic_log_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L127) · [`VerboseDiagnosticLog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/diagnostic_logging.py#L138)

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/__init__.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/__init__.py` · Python

Exposes the Natron launch interface to callers.

**How it works**  
Re-exports executable lookup, environment preparation, open_comp and create_and_open_comp along with result and error types.

**Effects and checks**  
Importing is passive. Choose open_comp to open an existing project without requesting template creation.

## [open_comp.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py` · Python

Opens a shot comp with the portable Natron plug-ins.

**How it works**  
Resolves the executable and comp path, prepares the plug-in environment and adds the Smart Read on-load script to the launch.

**Effects and checks**  
Starts Natron. The combined creation helper can also write a new comp. Check executable selection and source paths on failure.

**Source symbols**  
[`CompNotFoundError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L33) · [`CompOpenError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L39) · [`OpenCompResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L47) · [`get_portable_natron_plugins_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L55) · [`get_smart_read_onload_script_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L59) · [`get_natron_executable`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L63) · [`build_natron_environment`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L69) · [`open_comp_in_natron`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/open_comp/open_comp.py#L94)

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/__init__.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/__init__.py` · Python

Exposes the Auto Comp background rendering interface.

**How it works**  
Imports render, progress, completion, error and process-control helpers from the implementation module.

**Effects and checks**  
Importing starts no render. Callers should keep the returned process and status information to diagnose failures.

## [render_comp.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py` · Python

Launches and monitors background Smart Write rendering.

**How it works**  
Checks for Smart Write, resolves NatronRenderer, starts the render script and polls status files and expected outputs. Includes pause, resume and termination controls.

**Effects and checks**  
Writes media and diagnostics. Inspect the failure artifacts and verify completed frame counts.

**Source symbols**  
[`SmartWriteNotFoundError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L47) · [`CompRenderInspectionError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L53) · [`CompRenderLaunchError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L60) · [`CompRenderFailedError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L76) · [`RenderCompResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L81) · [`RenderCompCompletion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L105) · [`RenderCompProgress`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L112) · [`get_smart_write_render_script_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/render_comp/render_comp.py#L122)

## [settings.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py` · Python

Persists Auto Comp preferences between sessions.

**How it works**  
Loads and updates the saved repository, Natron executable, verbose logging, log user and browser selection.

**Effects and checks**  
Writes a settings file. Recheck saved show and shot selection before acting on a reopened panel.

**Source symbols**  
[`get_default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L11) · [`load_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L16) · [`load_saved_repository_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L25) · [`load_saved_natron_executable`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L30) · [`load_verbose_logging_enabled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L35) · [`load_log_username`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L40) · [`load_saved_browser_selection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L45) · [`save_repository_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/settings.py#L68)

## [source_media.py](../../render_v2/manager/src/portable_pipe_tools/auto_comp_natron/source_media.py)

`render_v2/manager/src/portable_pipe_tools/auto_comp_natron/source_media.py` · Python

Brings requested EXR source media onto the machine.

**How it works**  
Finds the latest matching sequence, checks Windows placeholder attributes and reads cloud-only files to request local hydration.

**Effects and checks**  
Can consume bandwidth and disk space. Check hydration errors and local availability before rendering.

**Source symbols**  
[`SourceHydrationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/source_media.py#L21) · [`SourceHydrationResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/source_media.py#L28) · [`find_latest_source_sequence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/source_media.py#L53) · [`hydrate_latest_source_sequence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/auto_comp_natron/source_media.py#L118)

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/__init__.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/__init__.py` · Python

Provides the filesystem queue package API.

**How it works**  
Imports QueuePaths, QUEUE_FOLDER_NAMES and create_queue_folders from the local queue implementation.

**Effects and checks**  
Importing defines helpers. Calling the creation function makes directories. Hosted V2 scheduling and claims use the dispatcher.

## [animations.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/animations.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/animations.py` · Python

Validates worker animation assets.

**How it works**  
inspect_sprite_sheet checks PNG dimensions, frame alignment and alpha. get_stage_sprite_paths maps process stages to sprite filenames.

**Effects and checks**  
Returns frame metadata and paths for the UI. A malformed sprite affects display rather than job completion.

**Source symbols**  
[`SpriteSheetInfo`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/animations.py#L30) · [`inspect_sprite_sheet`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/animations.py#L38) · [`get_stage_sprite_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/animations.py#L74)

## [auto_refresh_interval.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_interval.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_interval.py` · Python

Converts Manager refresh choices to minute intervals.

**How it works**  
Maps displayed labels to supported 1, 2, 5 or 10 minute settings and formats stored values for the menu.

**Effects and checks**  
Returns an interval for automatic refresh. This changes how often the Manager looks for updates, independently of render scheduling.

**Source symbols**  
[`format_auto_refresh_interval`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_interval.py#L12) · [`parse_auto_refresh_interval`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_interval.py#L18)

## [auto_refresh_worker.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_worker.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_worker.py` · Python

Keeps the Manager responsive during periodic job scans.

**How it works**  
AutoRefreshWorker runs the supplied scan off the Tk thread and returns AutoRefreshResult records for UI processing.

**Effects and checks**  
Produces job results or errors. Check whether refresh is running and whether the latest scan actually succeeded.

**Source symbols**  
[`AutoRefreshResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_worker.py#L29) · [`AutoRefreshWorker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/auto_refresh_worker.py#L39)

## [cloud_dispatch.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py` · Python

Connects Manager code to the V2 dispatcher.

**How it works**  
DispatcherClient loads role-specific settings and performs authenticated requests with timeouts, retry handling and lease checks for jobs, workers, groups and schedules.

**Effects and checks**  
Reads shared state and can mutate it through separate control methods. Check the environment, role and selected IDs before writing.

**Source symbols**  
[`DispatcherError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L35) · [`DispatcherConnectionError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L50) · [`DispatcherConfigurationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L54) · [`DispatcherConnection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L59) · [`CloudJobLease`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L79) · [`CloudClaimResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L94) · [`get_default_cloud_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L99) · [`load_cloud_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L108)

## [cloud_manager.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py` · Python

Converts hosted database results into Manager rows.

**How it works**  
Loads job summaries and worker check-ins, extracts GPU details, then hydrates a selected job for details and its log tail.

**Effects and checks**  
Returns display records without reading Dropbox queue folders. Reported frame progress alone cannot confirm complete output.

**Source symbols**  
[`format_cloud_render_progress`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py#L94) · [`get_cloud_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py#L184) · [`hydrate_cloud_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py#L205) · [`get_worker_gpus`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py#L254) · [`get_cloud_render_workers`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_manager.py#L292)

## [cloud_queue.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py` · Python

Bridges a dispatcher lease to a local worker package.

**How it works**  
Materializes the payload in a private spool, records pending completions, retries interrupted reports and quarantines stale updates.

**Effects and checks**  
Writes local control files, can copy small logs to Dropbox and reports terminal state. Inspect pending updates before retrying work.

**Source symbols**  
[`get_default_cloud_spool_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py#L46) · [`materialize_cloud_job_package`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py#L62) · [`publish_cloud_render_logs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py#L209) · [`finish_cloud_claimed_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py#L346) · [`finish_invalid_cloud_claim`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py#L412) · [`reconcile_pending_cloud_updates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/cloud_queue.py#L459)

## [create_development_test_jobs.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/create_development_test_jobs.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/create_development_test_jobs.py` · Python

Seeds completed jobs for deletion testing.

**How it works**  
create_development_test_jobs validates a repository folder and positive count, then creates dummy job and result records under Development.

**Effects and checks**  
Writes real test packages. Use an isolated fixture and confirm the target before deletion tests.

**Source symbols**  
[`create_development_test_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/create_development_test_jobs.py#L19)

## [delete_render_jobs.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/delete_render_jobs.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/delete_render_jobs.py` · Python

Removes selected job records or legacy packages.

**How it works**  
Validates targets and distinguishes dispatcher-controlled jobs from filesystem-backed folders before deleting them.

**Effects and checks**  
Deletion can permanently remove job history or entire package directories. Check control source, selected IDs and any per-job failures.

**Source symbols**  
[`DeleteRenderJobsResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/delete_render_jobs.py#L24) · [`delete_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/delete_render_jobs.py#L47) · [`delete_render_jobs_with_dispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/delete_render_jobs.py#L82)

## [dropbox_projects.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/dropbox_projects.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/dropbox_projects.py` · Python

Lists show names under a user-selected Dropbox root.

**How it works**  
Enumerates immediate subfolders and resolves each existing or expected renderFarm path, checking for conflicting matches.

**Effects and checks**  
Returns a name-to-path map without creating folders. Presence in the picker alone cannot prove that a usable farm folder exists.

**Source symbols**  
[`list_dropbox_projects`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/dropbox_projects.py#L10)

## [get_all_render_jobs.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/get_all_render_jobs.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/get_all_render_jobs.py` · Python

Reads jobs from the filesystem queue layout.

**How it works**  
Walks immediate project folders and five queue states, parsing job and result JSON into RenderJob rows.

**Effects and checks**  
Returns progress and error information for local packages. Use dispatcher data for the current hosted queue.

**Source symbols**  
[`get_all_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/get_all_render_jobs.py#L28)

## [get_render_job_details.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/get_render_job_details.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/get_render_job_details.py` · Python

Assembles the selected job’s details panel.

**How it works**  
Groups a RenderJob’s metadata and formats versions, frame spans, worker lists, times, flags and path availability.

**Effects and checks**  
Returns labeled property sections. Check missing paths and source timestamps before diagnosing a timing discrepancy.

**Source symbols**  
[`JobDetail`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/get_render_job_details.py#L16) · [`JobDetailSection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/get_render_job_details.py#L22) · [`get_render_job_details`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/get_render_job_details.py#L27)

## [get_render_log.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/get_render_log.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/get_render_log.py` · Python

Retrieves the most useful available render log.

**How it works**  
Prefers the dispatcher’s saved log tail, then checks package log files with retries for temporary Windows locks.

**Effects and checks**  
Returns log text or an availability message. A truncated tail omits earlier startup errors, so check archived logs when needed.

**Source symbols**  
[`get_render_log`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/get_render_log.py#L13)

## [git_sync.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/git_sync.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/git_sync.py` · Python

Updates a clean Git checkout from its tracked upstream.

**How it works**  
pull_latest_branch validates the repository and current branch, checks changes and runs a fast-forward-only pull while recording the command transcript.

**Effects and checks**  
Changes the checkout on success. Inspect git_pull.log when local changes, divergence or missing upstream block the update.

**Source symbols**  
[`GitPullError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/git_sync.py#L23) · [`GitPullResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/git_sync.py#L28) · [`pull_latest_branch`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/git_sync.py#L129) · [`write_git_pull_log`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/git_sync.py#L341)

## [group_rerender.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py` · Python

Prepares and repeats every job in a shared group.

**How it works**  
Fetches current membership including filtered-out jobs, preflights each next version and retains per-source submission identities and receipts.

**Effects and checks**  
Each confirmed replacement takes its predecessor’s place. Accepted jobs survive partial failure. Retry only unresolved replacements.

**Source symbols**  
[`GroupRerenderFailure`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L21) · [`GroupRerenderPreflightError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L28) · [`GroupRerenderPlan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L38) · [`GroupRerenderSuccess`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L45) · [`GroupRerenderResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L54) · [`prepare_group_next_version_rerender`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L105) · [`submit_group_next_version_rerender`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/group_rerender.py#L156)

## [job_groups.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py` · Python

Manages shared job folders in the Manager.

**How it works**  
Parses group records, validates names and job IDs, and dispatches create, rename, dissolve or remove-members operations.

**Effects and checks**  
Changes shared organization while preserving the jobs. Removing a member from a folder leaves its queue status intact.

**Source symbols**  
[`JobGroup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L16) · [`parse_job_group`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L61) · [`get_job_groups`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L84) · [`create_job_group`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L96) · [`rename_job_group`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L109) · [`dissolve_job_group`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L116) · [`remove_jobs_from_groups`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/job_groups.py#L121)

## [listener.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/listener.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/listener.py` · Python

Controls worker listening and idle polling.

**How it works**  
ContinuousWorkerState interprets listener events, validates polling settings and backs off idle checks with small randomized delays.

**Effects and checks**  
Returns wait and action decisions for the GUI. A longer idle interval can delay visible claim checks.

**Source symbols**  
[`ListenerAction`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/listener.py#L15) · [`parse_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/listener.py#L22) · [`adaptive_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/listener.py#L38) · [`waiting_status`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/listener.py#L75) · [`ContinuousWorkerState`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/listener.py#L81)

## [local_paths.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py` · Python

Maps submitted output locations to local show storage.

**How it works**  
Maps relative output paths into the local show. For enabled formats, missing overwrite_existing_mp4 or overwrite_existing_exr flags default to true.

**Effects and checks**  
May remove a previous movie or whole EXR folder when all collisions are replaceable. Verify both flags or choose a new version.

**Source symbols**  
[`WorkerOutputMapping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L22) · [`derive_show_file_server_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L34) · [`output_relative_parts`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L117) · [`resolve_worker_output_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L124) · [`mp4_output_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L156) · [`exr_output_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L171) · [`find_existing_output_targets`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L201) · [`prepare_worker_output_mapping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/local_paths.py#L224)

## [manage_render_jobs.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/manage_render_jobs.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/manage_render_jobs.py` · Python

Applies job recovery and queue controls.

**How it works**  
Validates control source and state before Stop Job, Requeue Job, blacklist clearing, stranded package recovery or failed-job resubmission.

**Effects and checks**  
Stop cancels an attempt while the worker remains available. Requeue clears its blacklist while preserving ID and version. Resubmit creates a replacement. Verify the resulting state.

**Source symbols**  
[`control_cloud_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L53) · [`clear_render_job_blacklist`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L92) · [`recover_stalled_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L136) · [`resubmit_failed_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manage_render_jobs.py#L212)

## [manager_settings.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py` · Python

Stores Manager preferences across sessions.

**How it works**  
Reads and writes the Dropbox root, automatic refresh switch and interval, and IDs of expanded job groups.

**Effects and checks**  
Changes local settings only. Group membership is shared even when another operator sees different expanded folders.

**Source symbols**  
[`get_default_manager_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L21) · [`load_manager_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L26) · [`load_saved_dropbox_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L34) · [`load_saved_auto_refresh_enabled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L39) · [`load_saved_auto_refresh_interval_minutes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L54) · [`save_dropbox_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L73) · [`save_auto_refresh_enabled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L87) · [`save_auto_refresh_interval_minutes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/manager_settings.py#L101)

## [queue.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/queue.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/queue.py` · Python

Implements package storage and transitions for filesystem jobs.

**How it works**  
Builds queue paths, validates JSON and blacklists, retries transient locks and claims packages by same-volume rename. Also supports a specific dispatcher lease.

**Effects and checks**  
Writes and moves package folders. Keep filesystem tests isolated from the company SQL queue.

**Source symbols**  
[`QueuePaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L58) · [`JobCandidate`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L92) · [`utc_now`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L102) · [`safe_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L110) · [`default_worker_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L115) · [`create_queue_folders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L119) · [`retry_transient_windows_lock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L128) · [`create_directory_with_retry`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/queue.py#L173)

## [render_job.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/render_job.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/render_job.py` · Python

Defines the job data record used by Manager views.

**How it works**  
RenderJob holds identity, status, frame bounds, progress, paths, worker data, raw payloads and control source from the selected loader.

**Effects and checks**  
Carries data for display and control validation. Inspect load_error and control_source before treating a row as actionable.

**Source symbols**  
[`RenderJob`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/render_job.py#L9)

## [render_time.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/render_time.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/render_time.py` · Python

Calculates elapsed render time.

**How it works**  
Parses UTC start and finish timestamps, using the current clock for jobs still running, and formats the duration in hours, minutes and seconds.

**Effects and checks**  
Returns display values. Submission time and actual rendering duration measure different events.

**Source symbols**  
[`render_duration_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/render_time.py#L7) · [`format_render_time`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/render_time.py#L30)

## [rerender.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/rerender.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/rerender.py` · Python

Builds the next version of a completed Unreal job.

**How it works**  
Loads the shared job, checks output folders and previous submissions, updates versioned names and submits a candidate without opening Unreal.

**Effects and checks**  
Queues a new version. Concurrent submissions can increase the reserved version beyond the preview. Verify the response before retrying.

**Source symbols**  
[`RerenderPlan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/rerender.py#L44) · [`prepare_next_version_rerender`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/rerender.py#L167) · [`submit_next_version_rerender_receipt`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/rerender.py#L278) · [`submit_next_version_rerender`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/rerender.py#L320)

## [schedule_executor.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/schedule_executor.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/schedule_executor.py` · Python

Executes a scheduled group under a worker lease.

**How it works**  
Renews the lease, saves portable source plans centrally and records replacement receipts so another eligible worker can resume an interruption.

**Effects and checks**  
Queues replacement jobs without launching Unreal. Check per-job receipts and distinguish successful submission from completed rendering.

**Source symbols**  
[`ScheduleInterrupted`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedule_executor.py#L24) · [`serialize_plan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedule_executor.py#L28) · [`deserialize_plan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedule_executor.py#L40) · [`execute_schedule_run`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedule_executor.py#L137)
