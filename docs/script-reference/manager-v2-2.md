# Manager V2 · part 2

[All scripts](README.md) · 70 files · Static review at `35d50d4` · 21 December 2026

## [schedules.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py` · Python

Defines and edits shared recurring group schedules.

**How it works**  
Validates weekdays and clock time, formats Pacific timestamps and calls the dispatcher for enrollment, activation, pause, removal and history.

**Effects and checks**  
Enrollment creates a draft. Submit activates it. Removing recurrence leaves the group and render jobs intact.

**Source symbols**  
[`RenderSchedule`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L30) · [`ScheduleRunJob`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L50) · [`ScheduleRun`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L61) · [`validate_schedule_time`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L80) · [`validate_schedule_weekdays`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L90) · [`format_schedule_weekdays`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L103) · [`pacific_timezone_for_utc`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L108) · [`format_pacific_timestamp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/schedules.py#L121)

## [self_update.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/self_update.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/self_update.py` · Python

Updates the checkout for the older bundled worker.

**How it works**  
Resolves the source root from the configured environment or module location and invokes the Git fast-forward helper.

**Effects and checks**  
A successful update changes installed source. Check the resolved root and pull result before relaunching.

**Source symbols**  
[`RenderWorkerUpdateResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/self_update.py#L21) · [`resolve_render_worker_repository_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/self_update.py#L33) · [`update_render_worker_checkout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/self_update.py#L51)

## [settings.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/settings.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/settings.py` · Python

Saves configuration for this tree’s older worker UI.

**How it works**  
Reads and updates the farm root, editor executable, project file, polling interval and render timeout.

**Effects and checks**  
Changes local preferences. Check executable and project paths when moving the setup to another machine.

**Source symbols**  
[`get_default_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L16) · [`load_local_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L21) · [`update_local_settings`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L29) · [`load_saved_render_farm_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L44) · [`load_saved_unreal_editor_cmd`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L49) · [`load_saved_local_uproject`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L54) · [`load_saved_poll_interval_seconds`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L59) · [`load_saved_render_timeout_hours`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/settings.py#L64)

## [sort_render_jobs.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/sort_render_jobs.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/sort_render_jobs.py` · Python

Sorts the Manager Jobs panel.

**How it works**  
Validates a selected column, derives appropriate numeric, text or timestamp keys, and keeps empty values at the end.

**Effects and checks**  
Returns a reordered view. Clicking a heading changes presentation without changing dispatch priority.

**Source symbols**  
[`default_sort_descending`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/sort_render_jobs.py#L28) · [`sort_render_jobs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/sort_render_jobs.py#L34)

## [unreal_runner.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py` · Python

Launches Unreal from a validated job package.

**How it works**  
Resolves project and editor, maps paths, builds the command, captures stdout and watches timeout and result files.

**Effects and checks**  
Can run a real render and write media. Inspect render_command.txt, unreal.log and unreal_result.json together on failure.

**Source symbols**  
[`UnrealExecutionResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py#L51) · [`resolve_unreal_editor_cmd`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py#L105) · [`resolve_unreal_project`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py#L145) · [`validate_real_render_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py#L169) · [`build_unreal_command`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py#L208) · [`execute_unreal_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/unreal_runner.py#L454)

## [worker.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/worker.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/worker.py` · Python

Processes one job through the compatibility worker.

**How it works**  
run_once claims a job from the configured queue, prepares the checkout and output mapping, runs the appropriate stages and records the result.

**Effects and checks**  
Use a disposable filesystem queue. CLI defaults can mark work complete without rendering. --init-only prepares folders without claiming. --render-with-unreal requests a real render.

**Source symbols**  
[`WorkerStage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/worker.py#L70) · [`WorkerResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/worker.py#L92) · [`run_once`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/worker.py#L172) · [`build_argument_parser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/worker.py#L629) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/worker.py#L685)

## [workers.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/workers.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/workers.py` · Python

Tracks named worker sessions and stop requests.

**How it works**  
WorkerHeartbeat publishes status files, checks for conflicting fresh sessions and observes stop markers. Readers calculate heartbeat age and staleness.

**Effects and checks**  
Writes worker status and control files. A stale marker alone cannot establish that a remote process has ended.

**Source symbols**  
[`WorkerAlreadyActiveError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L35) · [`WorkerStopRequestedError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L39) · [`WorkerPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L44) · [`WorkerRecord`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L66) · [`ensure_workers_folder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L131) · [`create_worker_stop_request`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L137) · [`clear_worker_stop_request`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L150) · [`read_worker_record`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/workers.py#L197)

## [__init__.py](../../render_v2/manager/src/portable_pipe_tools/show_manager/__init__.py)

`render_v2/manager/src/portable_pipe_tools/show_manager/__init__.py` · Python

Defines the manager tree’s show management namespace.

**How it works**  
Python resolves shot_manager_core and show_manager_core through this empty package initializer.

**Effects and checks**  
Importing opens no panel. Confirm which source tree the chosen launcher selects before comparing XML behavior.

## [shot_manager_core.py](../../render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py)

`render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py` · Python

Runs the Manager tree’s alternate desktop Shot Manager.

**How it works**  
Reads manifests or shot folders, supports active and order edits and gathers, and proposes XML changes using the most recognizable picture track.

**Effects and checks**  
Manual edits can change the baseline. Export replaces _updated.json. Use the root Shot Manager workflow for the current multi-track comparison.

**Source symbols**  
[`ShowFolderInfo`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L54) · [`ShotRow`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L68) · [`SequenceManifestError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L88) · [`EdlShotOccurrence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L95) · [`ResolveEdlImport`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L107) · [`EdlComparisonSummary`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L115) · [`SequenceManifestExportResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L126) · [`Mp4GatherResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/shot_manager_core.py#L132)

## [show_manager_core.py](../../render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py)

`render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py` · Python

Plans, creates and checks a show folder structure.

**How it works**  
Sanitizes the show name, generates expected relative folders and builds a manifest. Preview and validation report what exists or is missing.

**Effects and checks**  
Create writes folders and manifest data under the chosen root. Inspect the preview and validate the resulting structure.

**Source symbols**  
[`ShowManagerResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L106) · [`sanitize_show_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L115) · [`get_all_relative_folders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L135) · [`get_show_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L163) · [`get_manifest_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L169) · [`build_manifest`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L173) · [`get_expected_folder_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L184) · [`preview_show`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/show_manager/show_manager_core.py#L188)

## [manager_v2_company.py](../../render_v2/manager/tools/manager_v2_company.py)

`render_v2/manager/tools/manager_v2_company.py` · Python

Boots the hosted Manager V2 application.

**How it works**  
Resolves an explicit profile, then per-user or bundled configuration. Initializes per-user settings and logging before starting FarmRenderManagerApp.

**Effects and checks**  
Normal launches expose shared controls. The --self-test REPORT option checks GUI and hosted reads and writes a diagnostic report without submitting jobs.

**Source symbols**  
[`bundled_profile_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L16) · [`default_profile_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L20) · [`data_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L28) · [`configure_company_environment`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L32) · [`manager_settings_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L43) · [`self_test`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L52) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_company.py#L79)

## [manager_v2_local.py](../../render_v2/manager/tools/manager_v2_local.py)

`render_v2/manager/tools/manager_v2_local.py` · Python

Opens a local Manager V2 demonstration.

**How it works**  
Sets process-local development connection details, disables auto-refresh in demo settings and starts FarmRenderManagerApp with the Local title.

**Effects and checks**  
Writes local preferences and talks to the local backend. Verify the intended Dropbox folder before exercising any file actions.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/manager_v2_local.py#L13)

## [prepare_unreal_v2_submission.py](../../render_v2/manager/tools/prepare_unreal_v2_submission.py)

`render_v2/manager/tools/prepare_unreal_v2_submission.py` · Python

Prepares a supervised Unreal submission test.

**How it works**  
In the editor, checks whether the publisher already offers V2 selection. The older path validates one specific test sequence and checks the hosted submitter profile.

**Effects and checks**  
May change connection variables for this editor session. Submits no job. Restart Unreal to discard legacy overrides.

**Source symbols**  
[`read_json`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/prepare_unreal_v2_submission.py#L18) · [`prepare_connection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/prepare_unreal_v2_submission.py#L26) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/prepare_unreal_v2_submission.py#L51)

## [provision_company_profiles.py](../../render_v2/manager/tools/provision_company_profiles.py)

`render_v2/manager/tools/provision_company_profiles.py` · Python

Provisions role-specific V2 service profiles for administrators.

**How it works**  
Creates or reuses private service material and optionally writes separate local profiles after validating the supplied service address.

**Effects and checks**  
Writes sensitive files with restricted Windows permissions. Keep them private and outside source control. Normal operator startup uses the company launcher.

**Source symbols**  
[`private_json`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/provision_company_profiles.py#L12) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/provision_company_profiles.py#L21)

## [scheduled_render_agent.py](../../render_v2/manager/tools/scheduled_render_agent.py)

`render_v2/manager/tools/scheduled_render_agent.py` · Python

Executes recurring group submissions on behalf of a listening worker.

**How it works**  
Runs under Manager Python with worker-scoped access. Checks registered projects, claims due runs and delegates saved plans and receipts to schedule_executor.

**Effects and checks**  
Can queue shared replacement jobs while a GPU is busy. Check companion errors, worker coverage and schedule history before retrying.

**Source symbols**  
[`registered_projects`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/scheduled_render_agent.py#L19) · [`run_agent`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/scheduled_render_agent.py#L45) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/scheduled_render_agent.py#L74)

## [verify_smart_write_render_contract.py](../../render_v2/manager/tools/verify_smart_write_render_contract.py)

`render_v2/manager/tools/verify_smart_write_render_contract.py` · Python

Verifies the Natron Smart Write render contract.

**How it works**  
A temporary on-load script probes output choices and underlying writers in the supplied comp using NatronRenderer and a sentinel writer.

**Effects and checks**  
Runs a real external process and checks completion markers rather than rendering a deliverable. Use a test comp and review diagnostic output.

**Source symbols**  
[`verify_render_contract`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/verify_smart_write_render_contract.py#L239) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/verify_smart_write_render_contract.py#L297)

## [verify_smart_write_roundtrip.py](../../render_v2/manager/tools/verify_smart_write_roundtrip.py)

`render_v2/manager/tools/verify_smart_write_roundtrip.py` · Python

Checks whether Smart Write options survive saving and reopening.

**How it works**  
Runs generated save and reload scripts in NatronRenderer using a supplied project, plugin folder and temporary workspace.

**Effects and checks**  
Creates test artifacts and verifies settings, output folders and version markers. This does not establish production picture quality.

**Source symbols**  
[`verify_roundtrip`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/verify_smart_write_roundtrip.py#L253) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tools/verify_smart_write_roundtrip.py#L360)

## [test_job.py](../../render_v2/manager/src/portable_pipe_tools/render_farm/test_job.py)

`render_v2/manager/src/portable_pipe_tools/render_farm/test_job.py` · Test

Publishes one synthetic filesystem job.

**How it works**  
The CLI takes a farm root plus optional shot, version, priority and frame bounds, then creates a test package and moves it into the queue.

**Effects and checks**  
Prints the queued path. Use an isolated farm because a listening compatibility worker can claim the package.

**Source symbols**  
[`create_test_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/test_job.py#L23) · [`build_argument_parser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/test_job.py#L86) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/src/portable_pipe_tools/render_farm/test_job.py#L99)

## [test_auto_comp_diagnostic_logging.py](../../render_v2/manager/tests/test_auto_comp_diagnostic_logging.py)

`render_v2/manager/tests/test_auto_comp_diagnostic_logging.py` · Test

Tests Auto Comp diagnostic logging.

**How it works**  
Exercises verbose and disabled modes, machine identity fallbacks, daily rotation and shared Natron output.

**Effects and checks**  
Checks file content, captured exceptions and date boundaries in fixtures. Real Dropbox access still needs a separate check.

**Source symbols**  
[`VerboseDiagnosticLogTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_diagnostic_logging.py#L16)

## [test_auto_comp_natron_app.py](../../render_v2/manager/tests/test_auto_comp_natron_app.py)

`render_v2/manager/tests/test_auto_comp_natron_app.py` · Test

Tests the Auto Comp GUI’s interaction with its helpers.

**How it works**  
Simulates startup, executable selection, user callbacks, logging and browser operations.

**Effects and checks**  
Checks retained preferences, dispatched actions and error reporting. Actual Natron renders and workstation configuration remain separate checks.

**Source symbols**  
[`AutoCompNatronAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_natron_app.py#L87)

## [test_auto_comp_natron_launcher.py](../../render_v2/manager/tests/test_auto_comp_natron_launcher.py)

`render_v2/manager/tests/test_auto_comp_natron_launcher.py` · Test

Checks Auto Comp’s Windows launch mode.

**How it works**  
Inspects the launcher for detached execution through the windowed Python binary.

**Effects and checks**  
Detects a console-launch regression. Passing cannot establish that the required local binary or Natron is installed.

**Source symbols**  
[`AutoCompNatronLauncherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_natron_launcher.py#L7)

## [test_auto_comp_natron_settings.py](../../render_v2/manager/tests/test_auto_comp_natron_settings.py)

`render_v2/manager/tests/test_auto_comp_natron_settings.py` · Test

Tests Auto Comp preference persistence.

**How it works**  
Round-trips repository, browser, executable and diagnostic settings and supplies malformed data.

**Effects and checks**  
Checks unrelated values survive updates and invalid input falls back safely. Real profile permissions are outside the fixture.

**Source symbols**  
[`AutoCompNatronSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_natron_settings.py#L24)

## [test_auto_comp_natron_source_media.py](../../render_v2/manager/tests/test_auto_comp_natron_source_media.py)

`render_v2/manager/tests/test_auto_comp_natron_source_media.py` · Test

Tests source plate discovery and hydration.

**How it works**  
Builds candidate beauty versions and simulates placeholder status and download failures.

**Effects and checks**  
Checks that only placeholders are hydrated and failures identify the source path. Network sync still requires verification.

**Source symbols**  
[`test_find_latest_source_sequence_uses_latest_beauty_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_natron_source_media.py#L33) · [`test_hydrate_latest_source_sequence_downloads_only_placeholders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_natron_source_media.py#L52) · [`test_hydrate_placeholder_reports_source_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_comp_natron_source_media.py#L93)

## [test_auto_refresh_interval.py](../../render_v2/manager/tests/test_auto_refresh_interval.py)

`render_v2/manager/tests/test_auto_refresh_interval.py` · Test

Tests the Manager refresh interval menu.

**How it works**  
Converts supported minute choices to labels and back, then supplies an unsupported interval.

**Effects and checks**  
Checks round-trip values and rejection of invalid choices. Background polling behavior has a separate suite.

**Source symbols**  
[`AutoRefreshIntervalTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_refresh_interval.py#L12)

## [test_auto_refresh_worker.py](../../render_v2/manager/tests/test_auto_refresh_worker.py)

`render_v2/manager/tests/test_auto_refresh_worker.py` · Test

Tests background Manager refresh behavior.

**How it works**  
Exercises interval changes, absent repositories and group-load failures during snapshot creation.

**Effects and checks**  
Checks generation handling and suppression of partial results. Local test scans do not measure hosted refresh latency.

**Source symbols**  
[`AutoRefreshWorkerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_auto_refresh_worker.py#L20)

## [test_cloud_dispatch_viewer.py](../../render_v2/manager/tests/test_cloud_dispatch_viewer.py)

`render_v2/manager/tests/test_cloud_dispatch_viewer.py` · Test

Checks the default viewer connection.

**How it works**  
Exercises viewer loading without a configured local profile.

**Effects and checks**  
Checks that the fallback connection is available. This provides no evidence of operator write privileges or live dispatcher availability.

**Source symbols**  
[`BuiltInViewerConnectionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_dispatch_viewer.py#L14)

## [test_cloud_manager.py](../../render_v2/manager/tests/test_cloud_manager.py)

`render_v2/manager/tests/test_cloud_manager.py` · Test

Tests reconciliation between dispatcher rows and older packages.

**How it works**  
Exercises blacklist clearing, replacement, failed deletes and recovery of stranded packages.

**Effects and checks**  
Checks preservation of the original package when remote success is uncertain. Verify production records independently.

**Source symbols**  
[`FakeManagerDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L32) · [`FailingReplaceDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L51) · [`UnconfirmedReplaceDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L60) · [`LegacyAwareDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L70) · [`RecoveryDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L79) · [`D1ListingDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L112) · [`CloudManagerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_manager.py#L187)

## [test_cloud_worker.py](../../render_v2/manager/tests/test_cloud_worker.py)

`render_v2/manager/tests/test_cloud_worker.py` · Test

Tests the Manager tree’s compatibility worker lease flow.

**How it works**  
Exercises package staging, log publication, completion and Git preflight failure against simulated dispatcher responses.

**Effects and checks**  
Checks correct lease release and local recovery when work fails. A real worker claim is a separate acceptance test.

**Source symbols**  
[`FakeDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_worker.py#L32) · [`CloudWorkerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_cloud_worker.py#L110)

## [test_company_manager_launcher.py](../../render_v2/manager/tests/test_company_manager_launcher.py)

`render_v2/manager/tests/test_company_manager_launcher.py` · Test

Tests the company Manager launcher.

**How it works**  
Supplies bundled, per-user and explicit profiles plus missing, wrong-role and incompatible profiles.

**Effects and checks**  
Checks precedence, per-user logging and actionable startup errors. Passing does not authenticate a real operator.

**Source symbols**  
[`CompanyManagerLauncherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_company_manager_launcher.py#L17)

## [test_create_comp.py](../../render_v2/manager/tests/test_create_comp.py)

`render_v2/manager/tests/test_create_comp.py` · Test

Tests comp creation and template precedence.

**How it works**  
Exercises sequence, fallback and bundled templates, an existing target, project path rewriting and Smart Write settings.

**Effects and checks**  
Checks the target comp and preservation of existing files. Confirm picture and writer settings separately in Natron.

**Source symbols**  
[`CreateCompTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_create_comp.py#L19)

## [test_create_development_test_jobs.py](../../render_v2/manager/tests/test_create_development_test_jobs.py)

`render_v2/manager/tests/test_create_development_test_jobs.py` · Test

Tests development job seeding.

**How it works**  
Calls the fixture generator with valid and invalid job counts in an isolated repository.

**Effects and checks**  
Checks completed package placement, creation of the queue folders and rejection of nonpositive counts. No production job is rendered.

**Source symbols**  
[`CreateDevelopmentTestJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_create_development_test_jobs.py#L19)

## [test_delete_render_jobs.py](../../render_v2/manager/tests/test_delete_render_jobs.py)

`render_v2/manager/tests/test_delete_render_jobs.py` · Test

Tests deletion boundaries for job records and packages.

**How it works**  
Exercises valid and out-of-scope directories, cloud-only rows and failed or unconfirmed dispatcher deletion.

**Effects and checks**  
Checks local data survives unsafe requests. This suite uses test records and grants no authority to delete real jobs.

**Source symbols**  
[`RecordingDeleteDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_delete_render_jobs.py#L24) · [`FailingDeleteDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_delete_render_jobs.py#L40) · [`DeleteRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_delete_render_jobs.py#L49)

## [test_dropbox_projects.py](../../render_v2/manager/tests/test_dropbox_projects.py)

`render_v2/manager/tests/test_dropbox_projects.py` · Test

Tests Dropbox project enumeration.

**How it works**  
Builds temporary roots with immediate show folders, absent farm directories and missing or empty roots.

**Effects and checks**  
Checks exact names and absence of unwanted folder creation. A returned project still needs availability checks before claiming.

**Source symbols**  
[`DropboxProjectTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_dropbox_projects.py#L8)

## [test_farm_render_manager_app.py](../../render_v2/manager/tests/test_farm_render_manager_app.py)

`render_v2/manager/tests/test_farm_render_manager_app.py` · Test

Tests the Manager GUI and display conventions.

**How it works**  
Exercises Pacific time conversion, invalid timestamps, fallback read access and Jobs menu structure.

**Effects and checks**  
Checks displayed state and available controls under simulated access levels. Live farm permissions must be confirmed separately.

**Source symbols**  
[`FarmRenderManagerAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_farm_render_manager_app.py#L47)

## [test_farm_render_manager_icon.py](../../render_v2/manager/tests/test_farm_render_manager_icon.py)

`render_v2/manager/tests/test_farm_render_manager_icon.py` · Test

Checks packaged Manager icon assets.

**How it works**  
Locates the expected PNG and Windows icon in the source tree.

**Effects and checks**  
Detects a missing resource. This file-presence test does not verify the icon rendered on a particular desktop.

**Source symbols**  
[`FarmRenderManagerIconTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_farm_render_manager_icon.py#L11)

## [test_farm_render_manager_settings.py](../../render_v2/manager/tests/test_farm_render_manager_settings.py)

`render_v2/manager/tests/test_farm_render_manager_settings.py` · Test

Tests Manager settings recovery and persistence.

**How it works**  
Uses missing or damaged configurations and changes Dropbox and refresh preferences independently.

**Effects and checks**  
Checks the enabled one-minute refresh default and that updating one setting preserves others. Existing user settings may differ.

**Source symbols**  
[`FarmRenderManagerSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_farm_render_manager_settings.py#L19)

## [test_get_all_render_jobs.py](../../render_v2/manager/tests/test_get_all_render_jobs.py)

`render_v2/manager/tests/test_get_all_render_jobs.py` · Test

Tests the filesystem job inventory.

**How it works**  
Creates project fixtures covering all five queue states, missing job metadata and shows without farm folders.

**Effects and checks**  
Checks visible package records and exclusions. This covers local enumeration, independently of hosted row loading.

**Source symbols**  
[`GetAllRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_get_all_render_jobs.py#L18)

## [test_get_render_job_details.py](../../render_v2/manager/tests/test_get_render_job_details.py)

`render_v2/manager/tests/test_get_render_job_details.py` · Test

Tests the selected job details representation.

**How it works**  
Builds property sections from sample job and result records with complete and missing fields.

**Effects and checks**  
Checks grouped labels and consistent placeholders. It does not recover metadata absent from the input.

**Source symbols**  
[`GetRenderJobDetailsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_get_render_job_details.py#L25)

## [test_get_render_log.py](../../render_v2/manager/tests/test_get_render_log.py)

`render_v2/manager/tests/test_get_render_log.py` · Test

Tests render log fallback selection.

**How it works**  
Supplies an Unreal log, stdout alone or only a failure reason.

**Effects and checks**  
Checks which diagnostic appears in each case. Cloud log retention and actual worker logging require separate verification.

**Source symbols**  
[`GetRenderLogTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_get_render_log.py#L17)

## [test_group_rerender_app.py](../../render_v2/manager/tests/test_group_rerender_app.py)

`render_v2/manager/tests/test_group_rerender_app.py` · Test

Tests the Manager group rerender controls.

**How it works**  
Exercises collapsed folders, project filters, missing Dropbox roots, read-only access and overlapping UI operations.

**Effects and checks**  
Checks when rerender is enabled or blocked, including hidden members. No production group is submitted.

**Source symbols**  
[`GroupRerenderAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_group_rerender_app.py#L23)

## [test_group_rerender_receipts.py](../../render_v2/manager/tests/test_group_rerender_receipts.py)

`render_v2/manager/tests/test_group_rerender_receipts.py` · Test

Tests group replacement receipts.

**How it works**  
Supplies responses with missing deletion confirmation, mismatched group identity and retried version reservations.

**Effects and checks**  
Checks how accepted replacements are recognized after membership changes and how ordinary single-job requests differ. Use live receipts for reconciliation.

**Source symbols**  
[`GroupRerenderReceiptTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_group_rerender_receipts.py#L16)

## [test_group_rerender.py](../../render_v2/manager/tests/test_group_rerender.py)

`render_v2/manager/tests/test_group_rerender.py` · Test

Tests complete-group next-version preparation.

**How it works**  
Simulates hidden members, changing membership, invalid jobs, shared outputs and replacement responses.

**Effects and checks**  
Checks that preflight covers every member and rejects unsafe batches before writing. Live contention remains a separate operational check.

**Source symbols**  
[`source`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_group_rerender.py#L21) · [`AtomicMemoryFarm`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_group_rerender.py#L47) · [`GroupRerenderTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_group_rerender.py#L130)

## [test_job_controls.py](../../render_v2/manager/tests/test_job_controls.py)

`render_v2/manager/tests/test_job_controls.py` · Test

Tests Stop Job and Requeue Job requests.

**How it works**  
Exercises selected attempt numbers, stale selections, invalid control sources and repeated requests across transport failures.

**Effects and checks**  
Checks stable retry identities and rejection of invalid mutations. Worker shutdown behavior requires a separate integration check.

**Source symbols**  
[`cloud_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_controls.py#L29) · [`JobControlClientTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_controls.py#L45) · [`JobControlHelperTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_controls.py#L85) · [`JobControlMenuTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_controls.py#L135) · [`JobControlActionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_controls.py#L191)

## [test_job_group_app.py](../../render_v2/manager/tests/test_job_group_app.py)

`render_v2/manager/tests/test_job_group_app.py` · Test

Tests job folder selection and filtering.

**How it works**  
Simulates expansion, multi-selection, right-clicks, project filters and collapsed children in the Manager tree.

**Effects and checks**  
Checks visible-job targeting and protection of grouped jobs from folder deletion. Whole-group rerender has distinct coverage.

**Source symbols**  
[`JobGroupAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_group_app.py#L22)

## [test_job_groups.py](../../render_v2/manager/tests/test_job_groups.py)

`render_v2/manager/tests/test_job_groups.py` · Test

Tests shared job group records and mutations.

**How it works**  
Parses membership, rejects overlapping groups, normalizes selections and checks revision handling for rename and dissolve operations.

**Effects and checks**  
Checks identity stability and independence from render controls. Real concurrent edits still require a fresh group read.

**Source symbols**  
[`group_payload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_groups.py#L22) · [`JobGroupModelTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_groups.py#L27) · [`JobGroupDispatcherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_groups.py#L88) · [`JobGroupViewSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_job_groups.py#L124)

## [test_manage_render_jobs.py](../../render_v2/manager/tests/test_manage_render_jobs.py)

`render_v2/manager/tests/test_manage_render_jobs.py` · Test

Tests legacy package recovery operations.

**How it works**  
Clears a sample job’s worker blacklist and resubmits a failed package in a test queue.

**Effects and checks**  
Checks updated JSON and replacement placement. Hosted dispatcher behavior has separate coverage.

**Source symbols**  
[`ManageRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_manage_render_jobs.py#L19)

## [test_manager_dropbox_projects.py](../../render_v2/manager/tests/test_manager_dropbox_projects.py)

`render_v2/manager/tests/test_manager_dropbox_projects.py` · Test

Tests project visibility in Manager.

**How it works**  
Provides an empty Dropbox show folder without registry or job data.

**Effects and checks**  
Checks that the show can appear in the project list. Visibility does not demonstrate a usable registered worker.

**Source symbols**  
[`ManagerDropboxTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_manager_dropbox_projects.py#L10)

## [test_next_version_rerender.py](../../render_v2/manager/tests/test_next_version_rerender.py)

`render_v2/manager/tests/test_next_version_rerender.py` · Test

Tests single-job next-version planning.

**How it works**  
Combines numbered MP4s, EXR folders and reserved versions, then simulates conflicts and inaccessible storage.

**Effects and checks**  
Checks naming, settings preservation, repeated request identity and refusal to guess a version on failed access. No real render is queued.

**Source symbols**  
[`source_payload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_next_version_rerender.py#L17) · [`MemoryDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_next_version_rerender.py#L62) · [`NextVersionRerenderTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_next_version_rerender.py#L86)

## [test_open_comp.py](../../render_v2/manager/tests/test_open_comp.py)

`render_v2/manager/tests/test_open_comp.py` · Test

Tests Natron comp launch preparation.

**How it works**  
Exercises executable selection, plug-in path deduplication, source hydration and captured application output.

**Effects and checks**  
Checks that the intended project opens through the configured command. Actual viewer output requires a Natron session.

**Source symbols**  
[`OpenCompTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_open_comp.py#L33)

## [test_project_registry_client.py](../../render_v2/manager/tests/test_project_registry_client.py)

`render_v2/manager/tests/test_project_registry_client.py` · Test

Tests project registry client requests.

**How it works**  
Checks active-only worker queries, optional inactive Manager results and explicit project identity during create and update requests.

**Effects and checks**  
Verifies revision fields and malformed-response handling. Registry results alone do not prove a machine has a local registration.

**Source symbols**  
[`ProjectRegistryClientTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_project_registry_client.py#L7)

## [test_render_comp.py](../../render_v2/manager/tests/test_render_comp.py)

`render_v2/manager/tests/test_render_comp.py` · Test

Tests background comp rendering and process control.

**How it works**  
Exercises renderer resolution, missing projects or Smart Write nodes, polling and pause, resume and termination helpers.

**Effects and checks**  
Checks command preparation and failure handling in fixtures. Full rendered media still needs inspection.

**Source symbols**  
[`RenderCompTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_comp.py#L45)

## [test_render_farm.py](../../render_v2/manager/tests/test_render_farm.py)

`render_v2/manager/tests/test_render_farm.py` · Test

Tests filesystem queue behavior using synthetic jobs.

**How it works**  
Exercises publication, priority and age ordering, concurrent claims, worker blacklists and simulated completion.

**Effects and checks**  
Checks that one worker owns a package and the correct files move between states. Hosted scheduling uses different ownership rules.

**Source symbols**  
[`RenderFarmPrototypeTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_farm.py#L32)

## [test_render_worker_animations.py](../../render_v2/manager/tests/test_render_worker_animations.py)

`render_v2/manager/tests/test_render_worker_animations.py` · Test

Tests worker animation sheets.

**How it works**  
Inspects supplied assets and constructs image fixtures with valid transparency, incorrect frame heights or missing alpha.

**Effects and checks**  
Checks reported frame count and rejection of invalid sheets. These tests concern the status animation only.

**Source symbols**  
[`RenderWorkerAnimationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_animations.py#L17)

## [test_render_worker_app.py](../../render_v2/manager/tests/test_render_worker_app.py)

`render_v2/manager/tests/test_render_worker_app.py` · Test

Tests the older worker panel’s startup and listener behavior.

**How it works**  
Mocks the GUI log queue, update checks, automatic startup and shutdown during operations.

**Effects and checks**  
Checks callback timing and restrictions while busy. These tests target render_worker_app, whose update timing differs from the registered V2 panel.

**Source symbols**  
[`QueueLogHandlerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_app.py#L22) · [`RenderWorkerAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_app.py#L42)

## [test_render_worker_git_sync.py](../../render_v2/manager/tests/test_render_worker_git_sync.py)

`render_v2/manager/tests/test_render_worker_git_sync.py` · Test

Tests clean Git update requirements.

**How it works**  
Simulates a clean checkout, local changes and a failed fast-forward operation.

**Effects and checks**  
Checks verification against upstream, refusal to pull dirty files and actionable Git failure reporting. Destructive override uses a separate implementation.

**Source symbols**  
[`GitPullTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_git_sync.py#L15)

## [test_render_worker_listener.py](../../render_v2/manager/tests/test_render_worker_listener.py)

`render_v2/manager/tests/test_render_worker_listener.py` · Test

Tests worker polling and stop decisions.

**How it works**  
Exercises repeated start, empty queue, completed work, a mid-job stop request and adaptive polling.

**Effects and checks**  
Checks immediate retry versus idle waits and rejects invalid intervals. Actual dispatcher timing remains environment-dependent.

**Source symbols**  
[`ContinuousWorkerStateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_listener.py#L14) · [`PollIntervalTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_listener.py#L64)

## [test_render_worker_local_paths.py](../../render_v2/manager/tests/test_render_worker_local_paths.py)

`render_v2/manager/tests/test_render_worker_local_paths.py` · Test

Tests compatibility worker output mapping.

**How it works**  
Supplies explicit and inferred paths, existing movie files and differing overwrite permissions.

**Effects and checks**  
Checks the mapped show path and protects unapproved outputs in test directories. Verify actual production targets separately.

**Source symbols**  
[`RenderWorkerLocalPathTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_local_paths.py#L17)

## [test_render_worker_self_update.py](../../render_v2/manager/tests/test_render_worker_self_update.py)

`render_v2/manager/tests/test_render_worker_self_update.py` · Test

Tests the worker software update handoff.

**How it works**  
Supplies explicit and inferred repository paths and simulates unchanged and changed commits.

**Effects and checks**  
Checks the restart decision and launcher exit-code handling. A real Git update and GUI restart require separate verification.

**Source symbols**  
[`RenderWorkerSelfUpdateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_self_update.py#L16)

## [test_render_worker_settings.py](../../render_v2/manager/tests/test_render_worker_settings.py)

`render_v2/manager/tests/test_render_worker_settings.py` · Test

Tests persistence for the older worker settings.

**How it works**  
Round-trips the farm root, editor executable, local project path and poll and render timeouts, including corrupted settings.

**Effects and checks**  
Checks fallback behavior and restoration of saved values. Registered project settings have a separate suite.

**Source symbols**  
[`RenderWorkerSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_worker_settings.py#L21)

## [test_render_workers.py](../../render_v2/manager/tests/test_render_workers.py)

`render_v2/manager/tests/test_render_workers.py` · Test

Tests file-based worker heartbeats and control markers.

**How it works**  
Creates temporary worker records, concurrent name collisions, stale timestamps and empty stop markers.

**Effects and checks**  
Checks activity publication, duplicate protection and stop acknowledgment. Shared SQL worker state must be checked separately.

**Source symbols**  
[`RenderWorkersTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_render_workers.py#L36)

## [test_rerender_app.py](../../render_v2/manager/tests/test_rerender_app.py)

`render_v2/manager/tests/test_rerender_app.py` · Test

Tests single-job next-version commands in the Manager.

**How it works**  
Simulates eligible and ineligible selections, preview cancellation, preflight errors and a competing version reservation.

**Effects and checks**  
Checks that confirmation submits once and displays the accepted version. No live version is reserved by these cases.

**Source symbols**  
[`RerenderAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_rerender_app.py#L17)

## [test_rerender_dispatcher.py](../../render_v2/manager/tests/test_rerender_dispatcher.py)

`render_v2/manager/tests/test_rerender_dispatcher.py` · Test

Tests dispatcher requests for rerenders.

**How it works**  
Exercises source revision and stable request identity plus a distinct group replacement route.

**Effects and checks**  
Checks that malformed requests fail before transport and that replacements carry an explicit group. Live authorization is outside these checks.

**Source symbols**  
[`RerenderDispatcherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_rerender_dispatcher.py#L9)

## [test_same_shot_render_versions.py](../../render_v2/manager/tests/test_same_shot_render_versions.py)

`render_v2/manager/tests/test_same_shot_render_versions.py` · Test

Tests independent handling of multiple versions of the same shot.

**How it works**  
Creates rows with separate job IDs and output paths, restores selection and retries one version.

**Effects and checks**  
Checks that the correct details and output settings follow the selected job. Matching a shot name alone is insufficient.

**Source symbols**  
[`VersionedJobDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_same_shot_render_versions.py#L19) · [`SameShotRenderVersionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_same_shot_render_versions.py#L70)

## [test_schedule_agent_cli.py](../../render_v2/manager/tests/test_schedule_agent_cli.py)

`render_v2/manager/tests/test_schedule_agent_cli.py` · Test

Tests eligibility in the scheduling companion CLI.

**How it works**  
Provides available and mismatched registrations, parent shutdown and a worker-specific connection.

**Effects and checks**  
Checks that only valid projects are advertised, a stopped parent prevents claims and manager settings do not supply worker access.

**Source symbols**  
[`ScheduleAgentCliTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedule_agent_cli.py#L16)

## [test_schedule_app.py](../../render_v2/manager/tests/test_schedule_app.py)

`render_v2/manager/tests/test_schedule_app.py` · Test

Tests the shared Schedule interface.

**How it works**  
Exercises view switching, group enrollment, validation and refresh or selection changes while editing drafts.

**Effects and checks**  
Checks preservation of unsaved changes and source revisions. Enrollment alone must leave jobs unsubmitted. Timing execution has separate tests.

**Source symbols**  
[`schedule_record`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedule_app.py#L21) · [`ScheduleAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedule_app.py#L29)

## [test_schedule_executor.py](../../render_v2/manager/tests/test_schedule_executor.py)

`render_v2/manager/tests/test_schedule_executor.py` · Test

Tests scheduled group recovery and lease handling.

**How it works**  
Simulates invalid members, saved plans, lost responses, partial acceptance and interrupted or expired leases.

**Effects and checks**  
Checks that all plans are saved before any replacement, accepted jobs can resume without duplication and lost ownership stops submissions. No GPU render is required.

**Source symbols**  
[`ScheduledMemoryFarm`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedule_executor.py#L15) · [`ScheduleExecutorTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedule_executor.py#L58)

## [test_schedules.py](../../render_v2/manager/tests/test_schedules.py)

`render_v2/manager/tests/test_schedules.py` · Test

Tests recurring schedule validation and Pacific time display.

**How it works**  
Exercises invalid time and weekday input, daylight-saving transitions, UTC date crossings and host time zone differences.

**Effects and checks**  
Checks local calendar labels and parsed records. An active worker is still required for real submissions.

**Source symbols**  
[`schedule_payload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedules.py#L16) · [`run_payload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedules.py#L25) · [`ScheduleClockTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedules.py#L37) · [`ScheduleModelTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedules.py#L90) · [`ScheduleDispatcherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_schedules.py#L178)

## [test_shot_manager_edl.py](../../render_v2/manager/tests/test_shot_manager_edl.py)

`render_v2/manager/tests/test_shot_manager_edl.py` · Test

Tests the Manager tree’s XML comparison implementation.

**How it works**  
Parses sample Resolve edits and exercises active ordering, metadata preservation, independent change flags and range proposals.

**Effects and checks**  
Checks generated values in this implementation. The root desktop importer has different visibility rules. Verify the picture in Resolve.

**Source symbols**  
[`ShotManagerEdlTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_shot_manager_edl.py#L39)

## [test_smart_read_core.py](../../render_v2/manager/tests/test_smart_read_core.py)

`render_v2/manager/tests/test_smart_read_core.py` · Test

Tests Smart Read version discovery.

**How it works**  
Constructs expected and invalid Natron project layouts and multiple EXR elements with numeric versions.

**Effects and checks**  
Checks root resolution, sorting and element filtering. The software can locate a sequence without validating its image content.

**Source symbols**  
[`test_project_directory_is_read_from_natron_project_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_core.py#L32) · [`test_shot_root_requires_comp_natron_layout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_core.py#L40) · [`test_exr_versions_are_scanned_relative_to_project_and_sorted`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_core.py#L46) · [`test_exr_versions_are_filtered_by_element`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_core.py#L66)

## [test_smart_read_pyplug.py](../../render_v2/manager/tests/test_smart_read_pyplug.py)

`render_v2/manager/tests/test_smart_read_pyplug.py` · Test

Tests Smart Read PyPlug construction and refresh.

**How it works**  
Uses simulated Natron controls to build the reader graph, load a template and change the selected stream.

**Effects and checks**  
Checks latest selection, version menu visibility and deferred GUI callbacks. Real host behavior still needs a Natron session.

**Source symbols**  
[`FakeParam`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L13) · [`FakePage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L82) · [`FakeEffect`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L91) · [`FakeGroup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L147) · [`FakeProjectPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L227) · [`FakeApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L237) · [`FakeViewer`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L268) · [`FakeGuiApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_read_pyplug.py#L285)
