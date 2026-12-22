# Worker V2 · part 1

[All scripts](README.md) · 70 files · Static review at `35d50d4` · 21 December 2026

## [configure_cloud_dispatcher.bat](../../render_v2/worker/configure_cloud_dispatcher.bat)

`render_v2/worker/configure_cloud_dispatcher.bat` · BAT

Opens the worker tree’s manual dispatcher setup.

**How it works**  
The batch file selects the worker source path and starts the role verification dialog through py -3.

**Effects and checks**  
Verify and Save stores local access details. Use the regular company launcher for normal Worker startup and keep role credentials private.

## [render_project.bat](../../render_v2/worker/render_project.bat)

`render_v2/worker/render_project.bat` · BAT

Invokes the catalog-based standalone project worker.

**How it works**  
Passes list, prepare or render plus project, catalog, workspace and shot arguments to render_farm.project_worker.

**Effects and checks**  
Prepare may fetch or change checkouts. Render runs Unreal. For normal farm work use the registered-project GUI.

## [render_registered_job.bat](../../render_v2/worker/render_registered_job.bat)

`render_v2/worker/render_registered_job.bat` · BAT

Renders one explicit job file against a registered local project.

**How it works**  
Forwards --project and --job plus optional settings, destination and timeout arguments to registered_render.

**Effects and checks**  
Updates the checkout and renders without claiming a hosted job. Graph callbacks can still copy files or report externally. Verify output and result.json in the run folder.

## [run_worker_v2_gui.bat](../../render_v2/worker/run_worker_v2_gui.bat)

`render_v2/worker/run_worker_v2_gui.bat` · BAT

Provides a worker-side shortcut to the standard V2 launcher.

**How it works**  
Calls the repository-level tools/render_worker_v2.bat and forwards arguments to its source-based startup checks.

**Effects and checks**  
An update can restart the worker and start listening with Override Local Changes checked. Use dedicated checkouts. The worker can discard local edits, commits and untracked files without backup.

## [run_worker.bat](../../render_v2/worker/run_worker.bat)

`render_v2/worker/run_worker.bat` · BAT

Opens the older catalog-driven project worker UI.

**How it works**  
Adds common Windows Git locations to the search path, then starts apps.project_worker_app with worker source modules.

**Effects and checks**  
Preparing a project can download source and assets. This window serves the standalone workflow. Use the main V2 launcher for shared queue listening.

## [test_worker.bat](../../render_v2/worker/test_worker.bat)

`render_v2/worker/test_worker.bat` · BAT

Runs the Worker source unit tests.

**How it works**  
Sets the worker import path and calls verbose unittest discovery on test_\*.py. The --no-pause switch allows unattended completion.

**Effects and checks**  
Returns the suite exit code. Tests can create temporary Git/LFS projects and launch and stop an owned subprocess. No production readiness claim follows.

## [render_worker_gui.bat](../../render_v2/worker/tools/render_worker_gui.bat)

`render_v2/worker/tools/render_worker_gui.bat` · BAT

Starts the older worker GUI packaged with Worker V2.

**How it works**  
Checks for Git, starts apps.render_worker_app with the worker source path and loops on update exit code 75.

**Effects and checks**  
Check saved settings before launch. A successful startup check can start listening and claim work without confirmation. For the registered V2 worker use tools/render_worker_v2.bat.

## [render_worker.bat](../../render_v2/worker/tools/render_worker.bat)

`render_v2/worker/tools/render_worker.bat` · BAT

Runs one compatibility worker operation from the worker tree.

**How it works**  
Passes the selected farm root and options to render_farm.worker via py -3 using worker-local modules.

**Effects and checks**  
Use a disposable filesystem queue. CLI defaults can mark work complete without rendering. --init-only prepares folders without claiming. --render-with-unreal requests a real render.

## [__init__.py](../../render_v2/worker/src/portable_pipe_tools/__init__.py)

`render_v2/worker/src/portable_pipe_tools/__init__.py` · Python

Identifies the worker tree’s portable_pipe_tools package.

**How it works**  
Its initializer sets the worker development version when the worker source path is first on Python’s import path.

**Effects and checks**  
Importing starts no listener. Verify the launcher and checkout revision when Manager and Worker package names overlap.

## [app_runtime.py](../../render_v2/worker/src/portable_pipe_tools/app_runtime.py)

`render_v2/worker/src/portable_pipe_tools/app_runtime.py` · Python

Resolves worker resources and persistent user settings.

**How it works**  
Locates source or packaged resources, selects settings and workspace paths, migrates older preferences and prepares Git and other external tools.

**Effects and checks**  
Can copy legacy settings and change process search paths. Check the per-user RenderWorkerV2 folder after migration.

**Source symbols**  
[`is_frozen`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L11) · [`resource_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L15) · [`settings_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L21) · [`migrate_legacy_source_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L26) · [`default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L38) · [`default_catalog_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L42) · [`default_workspace`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L50) · [`prepare_external_programs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/app_runtime.py#L54)

## [__init__.py](../../render_v2/worker/src/portable_pipe_tools/apps/__init__.py)

`render_v2/worker/src/portable_pipe_tools/apps/__init__.py` · Python

Marks the worker tree’s applications namespace.

**How it works**  
Python resolves the individual GUI modules through portable_pipe_tools.apps when the worker source root is active.

**Effects and checks**  
Importing this empty initializer launches nothing. Choose the matching batch launcher to open a tool.

## [cloud_dispatcher_setup_app.py](../../render_v2/worker/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py)

`render_v2/worker/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py` · Python

Verifies dispatcher access for a selected machine role.

**How it works**  
The Tk dialog checks the supplied connection against the dispatcher, compares the returned role and saves settings only on success.

**Effects and checks**  
Updates local connection settings. A failed verification warrants checking role and environment with the farm administrator.

**Source symbols**  
[`CloudDispatcherSetupApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py#L22) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/cloud_dispatcher_setup_app.py#L151)

## [project_worker_app.py](../../render_v2/worker/src/portable_pipe_tools/apps/project_worker_app.py)

`render_v2/worker/src/portable_pipe_tools/apps/project_worker_app.py` · Python

Runs the standalone project preparation and rendering panel.

**How it works**  
Loads catalog entries and launches background operations for a selected workspace, project and shot, reporting progress and accepting stop requests.

**Effects and checks**  
Can prepare checkouts or launch Unreal. Verify the exact workspace before use. Normal registered claims use render_worker_v2_app.

**Source symbols**  
[`ProjectWorkerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/project_worker_app.py#L20) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/project_worker_app.py#L188)

## [render_worker_app.py](../../render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py)

`render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py` · Python

Implements the older Worker GUI shipped alongside V2.

**How it works**  
RenderWorkerApp coordinates farm paths, editor settings, self-update, polling and worker heartbeats through background tasks.

**Effects and checks**  
Check saved settings before launch. A successful startup check can start listening and claim work without confirmation. For the registered V2 worker use tools/render_worker_v2.bat.

**Source symbols**  
[`parse_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L102) · [`format_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L120) · [`format_job_activity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L125) · [`QueueLogHandler`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L148) · [`BackgroundCompletion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L163) · [`ListenerConfiguration`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L172) · [`RenderWorkerApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L183) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_app.py#L1846)

## [render_worker_v2_app.py](../../render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py)

`render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py` · Python

Runs the registered-project Worker V2 GUI.

**How it works**  
Choose Dropbox, UnrealEditor-Cmd and explicit project mappings. Start Worker starts eligible claims and the scheduling companion. Manual job files use the selected registration.

**Effects and checks**  
An update can restart the worker and start listening with Override Local Changes checked. Use dedicated checkouts. The worker can discard local edits, commits and untracked files without backup.

**Source symbols**  
[`parse_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L114) · [`format_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L132) · [`parse_progress_timeout_minutes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L137) · [`format_job_activity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L147) · [`QueueLogHandler`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L170) · [`BackgroundCompletion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L185) · [`ListenerConfiguration`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L194) · [`RenderWorkerV2App`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/render_worker_v2_app.py#L208)

## [worker_connection_dialog.py](../../render_v2/worker/src/portable_pipe_tools/apps/worker_connection_dialog.py)

`render_v2/worker/src/portable_pipe_tools/apps/worker_connection_dialog.py` · Python

Provides a worker-only connection settings dialog.

**How it works**  
The portable interface loads previous connection details, validates the entered connection structure and invokes its save callback.

**Effects and checks**  
Writes local worker settings. Saving alone does not prove hosted access. The company workflow normally uses its bundled worker connection.

**Source symbols**  
[`WorkerConnectionDialog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_connection_dialog.py#L11)

## [worker_project_list.py](../../render_v2/worker/src/portable_pipe_tools/apps/worker_project_list.py)

`render_v2/worker/src/portable_pipe_tools/apps/worker_project_list.py` · Python

Edits explicit project registrations in Worker V2.

**How it works**  
The project list reads shows under the selected Dropbox root. Its modal editor links a show to a local .uproject and related settings.

**Effects and checks**  
Saves local mappings. Verify both paths. Allow project downloads does not replace registration or disable pre-render sync.

**Source symbols**  
[`ProjectDialog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_project_list.py#L14) · [`WorkerProjectList`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_project_list.py#L120)

## [worker_v2_launcher.py](../../render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py)

`render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py` · Python

Routes Worker V2 startup and command-line diagnostics.

**How it works**  
Without arguments starts the GUI with logging and update handling. --self-test and check-setup produce reports. render accepts an explicit job file.

**Effects and checks**  
claim-once can take a live shared job and render can launch Unreal. Choose a diagnostic command for setup checks.

**Source symbols**  
[`LogStream`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py#L39) · [`self_test`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py#L50) · [`check_setup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py#L158) · [`claim_once`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py#L175) · [`run_gui`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py#L204) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/apps/worker_v2_launcher.py#L220)

## [__init__.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/__init__.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/__init__.py` · Python

Provides the filesystem queue package API.

**How it works**  
Imports QueuePaths, QUEUE_FOLDER_NAMES and create_queue_folders from the local queue implementation.

**Effects and checks**  
Importing defines helpers. Calling the creation function makes directories. Hosted V2 scheduling and claims use the dispatcher.

## [animations.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/animations.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/animations.py` · Python

Locates and checks worker stage icons.

**How it works**  
Reads sprite metadata, validates frame dimensions and transparency, then maps the worker’s stage identifiers to resource paths.

**Effects and checks**  
Supplies animation data to the worker UI. Check the resource root and sprite format if a stage fails to display.

**Source symbols**  
[`SpriteSheetInfo`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/animations.py#L30) · [`inspect_sprite_sheet`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/animations.py#L38) · [`get_stage_sprite_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/animations.py#L74)

## [cloud_dispatch.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py` · Python

Handles V2 dispatcher requests from the worker package.

**How it works**  
Loads connection settings and uses DispatcherClient for authenticated job claims, lease heartbeats, control requests and terminal updates.

**Effects and checks**  
Calls can change real queue state. Keep role credentials private and check for lost leases before retrying.

**Source symbols**  
[`DispatcherError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L35) · [`DispatcherConnectionError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L50) · [`DispatcherConfigurationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L54) · [`DispatcherConnection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L59) · [`CloudJobLease`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L82) · [`CloudClaimResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L97) · [`get_default_cloud_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L102) · [`load_cloud_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_dispatch.py#L111)

## [cloud_queue.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py` · Python

Maintains worker-local files for leased jobs.

**How it works**  
Stages dispatcher payloads, records pending terminal updates and reconciles interrupted deliveries. Handles revoked leases and archives small logs when available.

**Effects and checks**  
Writes spool records and sends results upstream. Check pending and quarantined updates before treating a retry as a new render.

**Source symbols**  
[`get_default_cloud_spool_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L52) · [`materialize_cloud_job_package`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L68) · [`publish_cloud_render_logs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L215) · [`is_revoked_cloud_lease`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L358) · [`finish_interrupted_cloud_claim`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L362) · [`finish_cloud_claimed_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L383) · [`finish_invalid_cloud_claim`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L490) · [`reconcile_pending_cloud_updates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/cloud_queue.py#L545)

## [company_connection.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/company_connection.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/company_connection.py` · Python

Loads the company Worker V2 dispatcher connection.

**How it works**  
Reads the packaged worker configuration from the application resource root and constructs a worker-scoped connection.

**Effects and checks**  
An invalid bundle blocks startup. Restore a complete authorized distribution rather than substituting another role’s settings.

**Source symbols**  
[`load_company_worker_connection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/company_connection.py#L10)

## [dropbox_projects.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/dropbox_projects.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/dropbox_projects.py` · Python

Lists show names under a user-selected Dropbox root.

**How it works**  
Enumerates immediate subfolders and resolves each existing or expected renderFarm path, checking for conflicting matches.

**Effects and checks**  
Returns a name-to-path map without creating folders. Presence in the picker alone cannot prove that a usable farm folder exists.

**Source symbols**  
[`list_dropbox_projects`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/dropbox_projects.py#L10)

## [engine_discovery.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/engine_discovery.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/engine_discovery.py` · Python

Locates the requested Unreal editor build.

**How it works**  
Checks installed engine metadata and Windows registry entries, matching supported versions before resolving the editor command executable.

**Effects and checks**  
Returns an installation or no match. Validate the chosen engine against the project. Engine lookup does not register projects.

**Source symbols**  
[`EngineInstallation`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/engine_discovery.py#L17) · [`path_engine_matches_versions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/engine_discovery.py#L116) · [`find_installed_unreal_editor`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/engine_discovery.py#L126)

## [git_sync.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/git_sync.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/git_sync.py` · Python

Updates a clean Git checkout from its tracked upstream.

**How it works**  
pull_latest_branch validates the repository and current branch, checks changes and runs a fast-forward-only pull while recording the command transcript.

**Effects and checks**  
Changes the checkout on success. Inspect git_pull.log when local changes, divergence or missing upstream block the update.

**Source symbols**  
[`GitPullError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/git_sync.py#L23) · [`GitPullResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/git_sync.py#L28) · [`pull_latest_branch`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/git_sync.py#L129) · [`write_git_pull_log`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/git_sync.py#L341)

## [gpu_inventory.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/gpu_inventory.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/gpu_inventory.py` · Python

Reports installed GPUs and selects a VRAM+ adapter.

**How it works**  
Combines NVIDIA and Windows DXGI inventory. VRAM+ selects the supported D3D12 adapter with the largest dedicated memory and checks its ordinal again.

**Effects and checks**  
Returns inventory and binding information. Confirm the adapter reported by Unreal before relying on the selected hardware.

**Source symbols**  
[`DxgiRenderAdapter`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/gpu_inventory.py#L25) · [`select_vram_plus_adapter`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/gpu_inventory.py#L186) · [`vram_plus_adapter_is_current`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/gpu_inventory.py#L191) · [`detect_gpus`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/gpu_inventory.py#L196)

## [lfs_hydration.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/lfs_hydration.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/lfs_hydration.py` · Python

Restores required Git LFS content for registered projects.

**How it works**  
Uses index and LFS metadata to identify absent or suspect files, checks disk headroom, fetches missing objects and verifies replacements.

**Effects and checks**  
Writes verified files into the checkout. An insufficient-space failure requires freeing storage and restarting listening. Avoid unnecessary full-cache downloads.

**Source symbols**  
[`registered_git_config`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/lfs_hydration.py#L22) · [`check_disk_space`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/lfs_hydration.py#L39) · [`Asset`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/lfs_hydration.py#L85) · [`hydrate_registered_assets`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/lfs_hydration.py#L172)

## [lfs_pointer_filter.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/lfs_pointer_filter.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/lfs_pointer_filter.py` · Python

Compares LFS content without rebuilding the full local cache.

**How it works**  
Implements Git’s filter packet protocol, streaming file contents to derive pointer metadata without the normal clean-filter cache write.

**Effects and checks**  
Returns comparison data to Git. It does not download missing assets. Use the hydration helper for restoration.

**Source symbols**  
[`pointer_for_chunks`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/lfs_pointer_filter.py#L20) · [`process_filter`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/lfs_pointer_filter.py#L68)

## [listener.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/listener.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/listener.py` · Python

Controls worker listening and idle polling.

**How it works**  
ContinuousWorkerState interprets listener events, validates polling settings and backs off idle checks with small randomized delays.

**Effects and checks**  
Returns wait and action decisions for the GUI. A longer idle interval can delay visible claim checks.

**Source symbols**  
[`ListenerAction`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/listener.py#L15) · [`parse_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/listener.py#L22) · [`adaptive_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/listener.py#L38) · [`waiting_status`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/listener.py#L75) · [`ContinuousWorkerState`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/listener.py#L81)

## [local_paths.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py` · Python

Maps a submitted render to the worker’s local output tree.

**How it works**  
Maps relative output paths into the local show. For enabled formats, missing overwrite_existing_mp4 or overwrite_existing_exr flags default to true.

**Effects and checks**  
May remove a previous movie or whole EXR folder when all collisions are replaceable. Verify both flags or choose a new version.

**Source symbols**  
[`WorkerOutputMapping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L22) · [`derive_show_file_server_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L34) · [`output_relative_parts`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L117) · [`resolve_worker_output_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L124) · [`mp4_output_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L156) · [`exr_output_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L171) · [`find_existing_output_targets`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L201) · [`prepare_worker_output_mapping`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/local_paths.py#L231)

## [preparation_errors.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/preparation_errors.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/preparation_errors.py` · Python

Classifies project preparation and storage errors.

**How it works**  
Defines cancellation and disk-space exceptions and identifies low-space failures reported through operating-system errors.

**Effects and checks**  
Allows the GUI to stop listening on storage failures rather than retry repeatedly. Free space before starting the worker again.

**Source symbols**  
[`PreparationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/preparation_errors.py#L6) · [`PreparationCancelled`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/preparation_errors.py#L10) · [`InsufficientDiskSpace`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/preparation_errors.py#L14) · [`is_disk_space_error`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/preparation_errors.py#L21)

## [project_catalog.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/project_catalog.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/project_catalog.py` · Python

Defines portable project catalog entries.

**How it works**  
Validates repository location, relative paths and project definitions when loading a versioned catalog into memory.

**Effects and checks**  
Returns metadata for standalone provisioning. A catalog entry alone supplies no machine registration or permission to claim a job.

**Source symbols**  
[`relative_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_catalog.py#L13) · [`repository_location`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_catalog.py#L23) · [`ProjectDefinition`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_catalog.py#L39) · [`load_catalog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_catalog.py#L84)

## [project_discovery.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/project_discovery.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/project_discovery.py` · Python

Finds possible existing Unreal repositories for the older workspace flow.

**How it works**  
Looks for editor metadata and candidate roots and normalizes repository identity before considering a checkout for reuse.

**Effects and checks**  
Returns candidates only. The registered company flow requires explicit local project paths. Avoid using discovery to infer queue eligibility.

**Source symbols**  
[`editor_project_candidates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_discovery.py#L60) · [`repository_identity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_discovery.py#L109) · [`default_search_roots`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_discovery.py#L121) · [`repository_candidates`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_discovery.py#L138)

## [project_registration.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/project_registration.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/project_registration.py` · Python

Validates one machine’s project registration.

**How it works**  
ProjectRegistration checks the project ID, absolute .uproject path, farm folder and optional download settings. It serializes the mapping and reports location status.

**Effects and checks**  
Produces a registration record. Recheck unavailable paths before listening. A saved mapping alone does not confirm a clean checkout.

**Source symbols**  
[`ProjectRegistration`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_registration.py#L11)

## [project_render.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/project_render.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/project_render.py` · Python

Installs the managed Unreal runtime and prepares a standalone shot render.

**How it works**  
Copies the marked runtime under the project Plugins folder, updates local Git exclusions and launches Unreal preparation for the selected shot.

**Effects and checks**  
Changes the local checkout and writes job receipts, logs and rendered files. Existing unmanaged runtime folders require investigation.

**Source symbols**  
[`install_runtime`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_render.py#L20) · [`render_project_shot`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_render.py#L54)

## [project_worker.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/project_worker.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/project_worker.py` · Python

Implements command-line project catalog operations.

**How it works**  
list reads available definitions. prepare obtains a locked workspace. render passes the prepared project and requested shot to the rendering helper.

**Effects and checks**  
May clone or update a repository, fetch assets and launch Unreal. Check the selected workspace and printed result before retrying.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_worker.py#L16)

## [project_workspace.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/project_workspace.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/project_workspace.py` · Python

Prepares standalone project workspaces safely across processes.

**How it works**  
Uses a project lock, checks compatible repositories or stages a managed clone, updates pinned submodules and hydrates LFS content.

**Effects and checks**  
Can download substantial data and change a checkout. Review workspace markers and disk capacity. Registered rendering follows its own explicit mapping.

**Source symbols**  
[`PreparedProject`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_workspace.py#L31) · [`project_lock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_workspace.py#L40) · [`ProjectWorkspace`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/project_workspace.py#L67)

## [queue.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/queue.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/queue.py` · Python

Stores job packages and supports compatibility queue transitions.

**How it works**  
Creates control directories, writes JSON atomically and validates or moves job packages with bounded retries for transient Windows locks.

**Effects and checks**  
Changes local files. The registered listener relies on V2 dispatcher leases for ownership even when local package files exist.

**Source symbols**  
[`QueuePaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L58) · [`JobCandidate`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L92) · [`utc_now`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L102) · [`safe_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L110) · [`default_worker_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L115) · [`create_queue_folders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L119) · [`retry_transient_windows_lock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L128) · [`create_directory_with_retry`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/queue.py#L173)

## [registered_claims.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/registered_claims.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/registered_claims.py` · Python

Claims hosted jobs only for available registered projects.

**How it works**  
RegisteredQueueWorker checks editor, .uproject and farm paths, advertises project and GPU capabilities and resolves the returned job to its exact registration.

**Effects and checks**  
Claims shared work, synchronizes the project under lock and launches Unreal. Check skipped registrations and sync policy if jobs remain idle.

**Source symbols**  
[`RegisteredQueueWorker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/registered_claims.py#L21)

## [registered_render.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/registered_render.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/registered_render.py` · Python

Renders a saved job against one registered checkout.

**How it works**  
Validates project and job, removes old machine-specific paths from the replay, synchronizes under lock and writes a dedicated run with fresh output names.

**Effects and checks**  
Updates the checkout and renders without claiming a hosted job. Graph callbacks can still copy files or report externally. Verify output and result.json in the run folder.

**Source symbols**  
[`local_project_lock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/registered_render.py#L34) · [`prepare_registered_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/registered_render.py#L46) · [`render_registered_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/registered_render.py#L84) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/registered_render.py#L171)

## [registered_sync.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/registered_sync.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/registered_sync.py` · Python

Synchronizes a registered checkout before a render.

**How it works**  
Uses the current branch and upstream, pinned submodules and LFS hydration. With override off it requires a clean fast-forward update.

**Effects and checks**  
Override can discard commits, edits, untracked files and obsolete managed plugin trees. Register dedicated checkouts only. Check branch, upstream and submodules before use.

**Source symbols**  
[`sync_registered_project`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/registered_sync.py#L245)

## [render_progress.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/render_progress.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/render_progress.py` · Python

Detects stalled Unreal renders.

**How it works**  
Validates attempt-specific progress reports and watches advancing frames and outputs across startup, rendering and finalization.

**Effects and checks**  
Returns a stall reason to the runner. Defaults allow 30 minutes for startup, 10 without render progress and 30 for finalization. A heartbeat alone cannot reset the watchdog.

**Source symbols**  
[`validate_progress`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/render_progress.py#L26) · [`RenderProgressMonitor`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/render_progress.py#L52)

## [scheduled_render_agent.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/scheduled_render_agent.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/scheduled_render_agent.py` · Python

Starts and stops the separate schedule companion.

**How it works**  
Launches Manager’s scheduled_render_agent.py with its own Python path and worker access, monitors output and stops the child when listening ends.

**Effects and checks**  
Enables scheduled submissions while the GPU is busy. Keep both source trees installed. Check companion startup errors separately from render errors.

**Source symbols**  
[`ScheduledRenderAgent`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/scheduled_render_agent.py#L12)

## [self_update.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/self_update.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/self_update.py` · Python

Checks for updates to the worker software itself.

**How it works**  
Resolves the worker repository, invokes the Git update helper and compares the previous and current commit.

**Effects and checks**  
A changed checkout can trigger a restart through the launcher. Recheck session-only controls. Project sync occurs separately before each render.

**Source symbols**  
[`RenderWorkerUpdateResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/self_update.py#L23) · [`resolve_render_worker_repository_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/self_update.py#L35) · [`update_render_worker_checkout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/self_update.py#L53)

## [settings.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/settings.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/settings.py` · Python

Stores local preferences for the older worker interface.

**How it works**  
Loads and updates the farm root, editor, local project, listener polling and timeout fields.

**Effects and checks**  
Writes saved preferences. Use v2_gui_settings to diagnose registered projects in the current Worker V2 interface.

**Source symbols**  
[`get_default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L17) · [`load_local_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L21) · [`update_local_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L29) · [`load_saved_render_farm_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L44) · [`load_saved_unreal_editor_cmd`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L49) · [`load_saved_local_uproject`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L54) · [`load_saved_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L59) · [`load_saved_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/settings.py#L64)

## [unreal_runner.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py` · Python

Builds, runs and supervises Unreal worker processes.

**How it works**  
Validates the job, selects the editor and project, prepares command arguments, captures output and monitors cancellation, progress and terminal result files.

**Effects and checks**  
Can launch or terminate Unreal and write media. Check the command, progress, process logs and final result together.

**Source symbols**  
[`UnrealExecutionResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L67) · [`resolve_unreal_editor_cmd`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L125) · [`resolve_unreal_project`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L166) · [`validate_real_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L190) · [`build_unreal_command`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L229) · [`UnrealProcessTerminationError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L341) · [`execute_unreal_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/unreal_runner.py#L530)

## [v2_gui_settings.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py` · Python

Persists the registered Worker V2 interface configuration.

**How it works**  
Loads or detects an editor, validates registered projects and stores Dropbox paths and listener preferences in the V2 settings file.

**Effects and checks**  
Writes local settings. Confirm project IDs and paths after migration or restarting. Session-only destructive overrides require separate review.

**Source symbols**  
[`load_listener_preferences`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L18) · [`save_listener_preferences`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L23) · [`load_or_detect_unreal_editor`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L31) · [`save_unreal_editor_preference`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L43) · [`load_registered_projects`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L51) · [`load_dropbox_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L56) · [`save_dropbox_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L60) · [`save_registered_projects`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/v2_gui_settings.py#L77)

## [worker_setup.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/worker_setup.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/worker_setup.py` · Python

Checks whether a registered worker is ready.

**How it works**  
Validates editor and project compatibility, writable paths, free space and optional dispatcher access. Returns errors and warnings without installing the runtime.

**Effects and checks**  
May create temporary write probes. No job is claimed. A passing setup check cannot verify output quality or a full render.

**Source symbols**  
[`SetupReport`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker_setup.py#L14) · [`check_worker_setup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker_setup.py#L40)

## [worker.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/worker.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/worker.py` · Python

Runs the claim-to-completion lifecycle for a worker operation.

**How it works**  
run_once resolves eligible work, stages local control files, checks lease and cancellation state, runs the selected executor and reports progress and terminal status.

**Effects and checks**  
Use a disposable filesystem queue. CLI defaults can mark work complete without rendering. --init-only prepares folders without claiming. --render-with-unreal requests a real render.

**Source symbols**  
[`WorkerStage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker.py#L78) · [`WorkerResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker.py#L100) · [`run_once`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker.py#L180) · [`build_argument_parser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker.py#L751) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/worker.py#L807)

## [workers.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/workers.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/workers.py` · Python

Tracks named worker sessions and stop requests.

**How it works**  
WorkerHeartbeat publishes status files, checks for conflicting fresh sessions and observes stop markers. Readers calculate heartbeat age and staleness.

**Effects and checks**  
Writes worker status and control files. A stale marker alone cannot establish that a remote process has ended.

**Source symbols**  
[`WorkerAlreadyActiveError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L35) · [`WorkerStopRequestedError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L39) · [`WorkerPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L44) · [`WorkerRecord`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L66) · [`ensure_workers_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L131) · [`create_worker_stop_request`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L137) · [`clear_worker_stop_request`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L150) · [`read_worker_record`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/workers.py#L197)

## [create_worker_v2_smoke_fixture.py](../../render_v2/worker/tools/unreal/create_worker_v2_smoke_fixture.py)

`render_v2/worker/tools/unreal/create_worker_v2_smoke_fixture.py` · Python

Builds an isolated three-frame Unreal render fixture.

**How it works**  
Checks the explicit validation root, marker and runtime-smoke checkout before creating a unique map, camera, sequence, graph and job.

**Effects and checks**  
Saves assets and overwrites job/job.json on reuse. Give each run a fresh, marked validation root in an isolated test checkout.

**Source symbols**  
[`create_fixture`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tools/unreal/create_worker_v2_smoke_fixture.py#L19)

## [run_worker_v2_smoke.py](../../render_v2/worker/tools/unreal/run_worker_v2_smoke.py)

`render_v2/worker/tools/unreal/run_worker_v2_smoke.py` · Python

Validates and renders the isolated worker smoke scene.

**How it works**  
Accepts --root, reads the prepared fixture, launches Unreal validation and runs the real worker execution path. Checks for three EXRs with valid headers.

**Effects and checks**  
Writes logs and smoke-result.json. Passing checks basic output integrity, without establishing artistic correctness.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tools/unreal/run_worker_v2_smoke.py#L22)

## [validate_portable_worker.py](../../render_v2/worker/tools/validate_portable_worker.py)

`render_v2/worker/tools/validate_portable_worker.py` · Python

Tests an older packaged Worker executable away from its source tree.

**How it works**  
Copies the supplied EXE to a new destination, runs its self-test before and after replacement and can use explicit project fixtures for a real render.

**Effects and checks**  
Writes test reports and optional media. This historical check does not verify the current Python distribution.

**Source symbols**  
[`write_json`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tools/validate_portable_worker.py#L12) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tools/validate_portable_worker.py#L17)

## [prepare_project_job.py](../../render_v2/worker/unreal/prepare_project_job.py)

`render_v2/worker/unreal/prepare_project_job.py` · Python

Prepares a project-specific shot job inside Unreal.

**How it works**  
Confirms the active checkout, resolves the requested Level Sequence, graph and explicit level or Shot Data reference, then gathers render metadata.

**Effects and checks**  
Writes job and preparation receipts without editing source assets. Investigate failed asset or map resolution before launching the render.

**Source symbols**  
[`object_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/unreal/prepare_project_job.py#L13) · [`prepare`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/unreal/prepare_project_job.py#L24)

## [init_unreal.py](../../render_v2/worker/unreal/RenderWorkerRuntime/Content/Python/init_unreal.py)

`render_v2/worker/unreal/RenderWorkerRuntime/Content/Python/init_unreal.py` · Python

Registers the Unreal worker executor at editor startup.

**How it works**  
Unreal loads this initializer from the managed runtime and imports render_worker_runtime_executor before command-line pipeline setup.

**Effects and checks**  
Makes the Python executor class discoverable. Check plugin installation and Python startup errors if Unreal cannot resolve the executor.

## [render_worker_runtime_executor.py](../../render_v2/worker/unreal/RenderWorkerRuntime/Content/Python/render_worker_runtime_executor.py)

`render_v2/worker/unreal/RenderWorkerRuntime/Content/Python/render_worker_runtime_executor.py` · Python

Implements the command-line Movie Render Graph executor in Unreal.

**How it works**  
Loads the job and graph, applies worker settings, checks adapter binding, refreshes rerender frame metadata and emits progress while rendering.

**Effects and checks**  
Writes media and result records. Check output validation and the actual GPU log. Frame progress alone is insufficient.

**Source symbols**  
[`RenderWorkerV2Executor`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/unreal/RenderWorkerRuntime/Content/Python/render_worker_runtime_executor.py#L677)

## [test_job.py](../../render_v2/worker/src/portable_pipe_tools/render_farm/test_job.py)

`render_v2/worker/src/portable_pipe_tools/render_farm/test_job.py` · Test

Publishes one synthetic filesystem job.

**How it works**  
The CLI takes a farm root plus optional shot, version, priority and frame bounds, then creates a test package and moves it into the queue.

**Effects and checks**  
Prints the queued path. Use an isolated farm because a listening compatibility worker can claim the package.

**Source symbols**  
[`create_test_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/test_job.py#L23) · [`build_argument_parser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/test_job.py#L86) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/src/portable_pipe_tools/render_farm/test_job.py#L99)

## [test_app_runtime.py](../../render_v2/worker/tests/test_app_runtime.py)

`render_v2/worker/tests/test_app_runtime.py` · Test

Tests Worker V2 resource and settings locations.

**How it works**  
Simulates source and bundled layouts and migrates legacy settings into a user profile containing existing files.

**Effects and checks**  
Checks separation of persistent data from packaged resources and protection against overwriting preferences. Existing workstation paths still need inspection.

**Source symbols**  
[`AppRuntimeTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_app_runtime.py#L11)

## [test_cloud_worker.py](../../render_v2/worker/tests/test_cloud_worker.py)

`render_v2/worker/tests/test_cloud_worker.py` · Test

Tests worker-side dispatcher reconciliation.

**How it works**  
Exercises exact lease completion, package reconstruction without Dropbox, log archival failures, interrupted staging and Git preflight rejection.

**Effects and checks**  
Checks authoritative result reporting and safe lease release in simulated failures. A successful test cannot prove that a live claim is still valid.

**Source symbols**  
[`FakeDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_cloud_worker.py#L34) · [`CloudWorkerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_cloud_worker.py#L114)

## [test_company_connection.py](../../render_v2/worker/tests/test_company_connection.py)

`render_v2/worker/tests/test_company_connection.py` · Test

Tests the bundled worker connection policy.

**How it works**  
Provides valid, missing and V1-targeting profiles alongside conflicting local configuration.

**Effects and checks**  
Checks that company startup uses the authorized worker bundle and fails without a valid connection. No filesystem claim fallback is expected.

**Source symbols**  
[`CompanyConnectionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_company_connection.py#L13)

## [test_disk_space_safety.py](../../render_v2/worker/tests/test_disk_space_safety.py)

`render_v2/worker/tests/test_disk_space_safety.py` · Test

Tests worker behavior on low disk space.

**How it works**  
Simulates full project or log volumes, interrupted downloads, Git errors and inability to write failure receipts.

**Effects and checks**  
Checks classification, cancellation and stop behavior. Free disk space and restart listening on a real affected machine.

**Source symbols**  
[`DiskSpaceErrorTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_disk_space_safety.py#L24) · [`DiskFullCloudFinalizationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_disk_space_safety.py#L94) · [`DiskFullListenerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_disk_space_safety.py#L141)

## [test_dropbox_projects.py](../../render_v2/worker/tests/test_dropbox_projects.py)

`render_v2/worker/tests/test_dropbox_projects.py` · Test

Tests Dropbox project enumeration.

**How it works**  
Builds temporary roots with immediate show folders, absent farm directories and missing or empty roots.

**Effects and checks**  
Checks exact names and absence of unwanted folder creation. A returned project still needs availability checks before claiming.

**Source symbols**  
[`DropboxProjectTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_dropbox_projects.py#L8)

## [test_gpu_inventory.py](../../render_v2/worker/tests/test_gpu_inventory.py)

`render_v2/worker/tests/test_gpu_inventory.py` · Test

Tests Windows GPU enumeration and VRAM+ selection.

**How it works**  
Provides sample NVIDIA and DXGI adapters with unavailable tools, malformed rows, ties and changed hardware.

**Effects and checks**  
Checks inventory fallback, largest compatible dedicated VRAM and stable adapter identity. Unreal must still confirm its actual device.

**Source symbols**  
[`GpuInventoryTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_gpu_inventory.py#L9)

## [test_lfs_hydration.py](../../render_v2/worker/tests/test_lfs_hydration.py)

`render_v2/worker/tests/test_lfs_hydration.py` · Test

Tests efficient and safe Git LFS hydration.

**How it works**  
Uses complete, flagged, missing and suspect files, varying index and cache state to exercise selective verification and restoration.

**Effects and checks**  
Checks that verified assets avoid redundant transfers while changed files require extra verification. Live bandwidth and remote availability remain untested.

**Source symbols**  
[`LfsHydrationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_lfs_hydration.py#L23) · [`CacheFreeFilterTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_lfs_hydration.py#L311)

## [test_multiversion_unreal_jobs.py](../../render_v2/worker/tests/test_multiversion_unreal_jobs.py)

`render_v2/worker/tests/test_multiversion_unreal_jobs.py` · Test

Tests parallel versions of a single Unreal shot.

**How it works**  
Stages distinct job packages and supplies version-specific graph overrides, MP4 and EXR layers and prior output files.

**Effects and checks**  
Checks separation of outputs and rejects using an old version to satisfy a new job. Actual media needs separate validation.

**Source symbols**  
[`MultiversionWorkerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_multiversion_unreal_jobs.py#L75)

## [test_project_discovery.py](../../render_v2/worker/tests/test_project_discovery.py)

`render_v2/worker/tests/test_project_discovery.py` · Test

Tests the older workspace’s discovery helpers.

**How it works**  
Simulates recent-project entries, multiple engine versions, nested repositories and invalid or removed metadata.

**Effects and checks**  
Checks candidate filtering and priority. The registered Worker V2 workflow requires explicit mappings and does not rely on this discovery.

**Source symbols**  
[`EditorProjectDiscoveryTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_project_discovery.py#L8)

## [test_project_registration.py](../../render_v2/worker/tests/test_project_registration.py)

`render_v2/worker/tests/test_project_registration.py` · Test

Tests manual registration persistence.

**How it works**  
Adds, edits and removes mappings with case variants, missing paths, duplicate IDs and optional repository settings.

**Effects and checks**  
Checks that project files stay untouched, invalid entries cannot replace saved state and download permission defaults off.

**Source symbols**  
[`ProjectRegistrationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_project_registration.py#L12)

## [test_project_worker_app.py](../../render_v2/worker/tests/test_project_worker_app.py)

`render_v2/worker/tests/test_project_worker_app.py` · Test

Tests standalone project catalog startup.

**How it works**  
Opens the catalog-driven worker panel with no prepared project or farm connection.

**Effects and checks**  
Checks catalog loading independently of checkout availability. This does not establish that a project can render.

**Source symbols**  
[`ProjectWorkerAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_project_worker_app.py#L11)

## [test_project_workspace.py](../../render_v2/worker/tests/test_project_workspace.py)

`render_v2/worker/tests/test_project_workspace.py` · Test

Tests catalog workspace preparation and recovery.

**How it works**  
Exercises cloning into an empty workspace, updating a suitable existing copy, project switching and handling dirty checkouts.

**Effects and checks**  
Checks separate workspace state, preservation of tracked edits and valid timeout values. Registered worker synchronization has different tests.

**Source symbols**  
[`ProjectWorkspaceTimeoutTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_project_workspace.py#L17) · [`ProjectWorkspaceTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_project_workspace.py#L24)
