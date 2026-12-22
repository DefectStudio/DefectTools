# Desktop tests

[All scripts](README.md) · 49 files · Static review at `35d50d4` · 21 December 2026

## [test_auto_comp_diagnostic_logging.py](../../tests/test_auto_comp_diagnostic_logging.py)

`tests/test_auto_comp_diagnostic_logging.py` · Test

Test Auto Comp’s optional diagnostic logging.

**How it works**  
Fixtures exercise enable and disable behavior, exception traces, Dropbox or workstation identity selection, midnight rotation and sharing a daily log with Natron.

**Effects and checks**  
Checks the resulting files and path structure. Shared-folder permissions and synchronization remain machine-specific.

**Source symbols**  
[`VerboseDiagnosticLogTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_diagnostic_logging.py#L16)

## [test_auto_comp_natron_app.py](../../tests/test_auto_comp_natron_app.py)

`tests/test_auto_comp_natron_app.py` · Test

Exercise the Natron Auto Comp user interface.

**How it works**  
Tests cover executable selection, saved preferences, browser startup, action logging, queue interaction, cancellation and missing Smart Write or comp errors.

**Effects and checks**  
Checks expected callbacks and visible state. Successful UI logic alone cannot establish that Natron rendered the chosen shot.

**Source symbols**  
[`AutoCompNatronAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_natron_app.py#L87)

## [test_auto_comp_natron_launcher.py](../../tests/test_auto_comp_natron_launcher.py)

`tests/test_auto_comp_natron_launcher.py` · Test

Protect Auto Comp’s intended Windows launch behavior.

**How it works**  
Inspects the Auto Comp batch wrapper for a detached launch through windowed Python.

**Effects and checks**  
Catches a console-bound launcher regression. It does not open Natron or check that pyw.exe is installed.

**Source symbols**  
[`AutoCompNatronLauncherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_natron_launcher.py#L7)

## [test_auto_comp_natron_settings.py](../../tests/test_auto_comp_natron_settings.py)

`tests/test_auto_comp_natron_settings.py` · Test

Verify Auto Comp preferences survive editing and restart.

**How it works**  
Round-trips root, browser choices, executable, logging preference and user label. Supplies invalid, missing and malformed configuration.

**Effects and checks**  
Checks fallback behavior and preservation of unrelated settings. A valid saved path can still point to missing media.

**Source symbols**  
[`AutoCompNatronSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_natron_settings.py#L24)

## [test_auto_comp_natron_source_media.py](../../tests/test_auto_comp_natron_source_media.py)

`tests/test_auto_comp_natron_source_media.py` · Test

Check source sequence discovery and cloud-file hydration.

**How it works**  
Fixtures supply several beauty versions and simulated placeholders. Tests expect the newest matching sequence and downloads only for files needing hydration.

**Effects and checks**  
Verifies errors identify the failing source. Live network speed and Dropbox account access are outside this test.

**Source symbols**  
[`test_find_latest_source_sequence_uses_latest_beauty_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_natron_source_media.py#L33) · [`test_hydrate_latest_source_sequence_downloads_only_placeholders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_natron_source_media.py#L52) · [`test_hydrate_placeholder_reports_source_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_comp_natron_source_media.py#L93)

## [test_auto_refresh_interval.py](../../tests/test_auto_refresh_interval.py)

`tests/test_auto_refresh_interval.py` · Test

Verify the legacy manager’s refresh choices.

**How it works**  
Tests compare the toolbar labels with the allowed minute values, check both conversion directions and try unsupported input.

**Effects and checks**  
Detects a mismatch between displayed labels and saved intervals. Actual timed refresh behavior is tested separately.

**Source symbols**  
[`AutoRefreshIntervalTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_refresh_interval.py#L12)

## [test_auto_refresh_worker.py](../../tests/test_auto_refresh_worker.py)

`tests/test_auto_refresh_worker.py` · Test

Exercise periodic loading in the original manager.

**How it works**  
Tests give the refresh worker connected and disconnected repository states, then vary the interval and check for returned snapshots.

**Effects and checks**  
Verifies disconnected state stays quiet and nonpositive values are rejected. The tests do not validate a production queue.

**Source symbols**  
[`AutoRefreshWorkerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_auto_refresh_worker.py#L19)

## [test_cloud_dispatch_viewer.py](../../tests/test_cloud_dispatch_viewer.py)

`tests/test_cloud_dispatch_viewer.py` · Test

Check the original dispatcher’s built-in viewer fallback.

**How it works**  
Loads the viewer connection without a saved local configuration and checks the expected role and configuration values.

**Effects and checks**  
Confirms fallback construction. It provides no evidence of live access or management rights. Keep connection details out of logs.

**Source symbols**  
[`BuiltInViewerConnectionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_dispatch_viewer.py#L14)

## [test_cloud_manager.py](../../tests/test_cloud_manager.py)

`tests/test_cloud_manager.py` · Test

Test original manager coordination between cloud records and local packages.

**How it works**  
Simulated dispatcher cases exercise blacklist changes, replacement, deletion confirmation, stalled leases and records available only in the cloud.

**Effects and checks**  
Checks failed or unconfirmed actions preserve old packages and that an active lease blocks recovery. Hosted permissions are outside this suite.

**Source symbols**  
[`FakeManagerDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L30) · [`FailingReplaceDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L49) · [`UnconfirmedReplaceDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L58) · [`LegacyAwareDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L68) · [`RecoveryDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L77) · [`D1ListingDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L110) · [`CloudManagerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_manager.py#L184)

## [test_cloud_worker.py](../../tests/test_cloud_worker.py)

`tests/test_cloud_worker.py` · Test

Test the original worker’s cloud lease and recovery paths.

**How it works**  
A fake dispatcher and local packages simulate claims, staging interruptions, Git failures, heartbeat outages, stop requests, log publishing and delayed completion receipts.

**Effects and checks**  
Verifies release, retry, quarantine and cancellation decisions without using live dispatcher leases or rendering a real shot.

**Source symbols**  
[`FakeDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_worker.py#L32) · [`CloudWorkerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_cloud_worker.py#L110)

## [test_create_comp.py](../../tests/test_create_comp.py)

`tests/test_create_comp.py` · Test

Check Natron comp creation safeguards.

**How it works**  
Creates fixture templates at sequence, ZZZ and bundled locations. Tests priority, project path rewriting, Smart Write options, shot membership and missing templates.

**Effects and checks**  
Verifies existing comps keep their content. Follow up in Natron to check the resulting project’s image and plugin behavior.

**Source symbols**  
[`CreateCompTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_create_comp.py#L19)

## [test_create_development_test_jobs.py](../../tests/test_create_development_test_jobs.py)

`tests/test_create_development_test_jobs.py` · Test

Check development job fixture generation.

**How it works**  
Creates dummy completed jobs and expected queue folders in test storage and supplies an invalid count.

**Effects and checks**  
Confirms completed packages appear where deletion tests expect them and the count must be positive. No actual frames are generated.

**Source symbols**  
[`CreateDevelopmentTestJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_create_development_test_jobs.py#L19)

## [test_delete_render_jobs.py](../../tests/test_delete_render_jobs.py)

`tests/test_delete_render_jobs.py` · Test

Test legacy package deletion safeguards.

**How it works**  
Disposable folders and dispatcher doubles cover valid deletion, out-of-scope paths, cloud-only jobs and missing or failed manager confirmation.

**Effects and checks**  
Checks that a blocked cloud operation preserves the local package. The production deletion action remains irreversible.

**Source symbols**  
[`RecordingDeleteDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_delete_render_jobs.py#L24) · [`FailingDeleteDispatcher`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_delete_render_jobs.py#L40) · [`DeleteRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_delete_render_jobs.py#L49)

## [test_farm_render_manager_app.py](../../tests/test_farm_render_manager_app.py)

`tests/test_farm_render_manager_app.py` · Test

Check the legacy manager’s job and worker controls.

**How it works**  
Exercises column ordering, Pacific submission times, read-only access, stalled-job recovery, heartbeat views, stop fallback and bulk-delete confirmation.

**Effects and checks**  
Verifies UI decisions and fallback markers. Confirm target selection and permissions separately before making any real queue change.

**Source symbols**  
[`FarmRenderManagerAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_farm_render_manager_app.py#L45)

## [test_farm_render_manager_icon.py](../../tests/test_farm_render_manager_icon.py)

`tests/test_farm_render_manager_icon.py` · Test

Check that legacy manager icon assets ship with the package.

**How it works**  
The test locates the packaged PNG and Windows icon and verifies the expected artwork files are present.

**Effects and checks**  
A failure points to missing assets or packaging. Passing does not establish how Windows renders or caches the icon.

**Source symbols**  
[`FarmRenderManagerIconTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_farm_render_manager_icon.py#L11)

## [test_farm_render_manager_settings.py](../../tests/test_farm_render_manager_settings.py)

`tests/test_farm_render_manager_settings.py` · Test

Test original manager settings persistence.

**How it works**  
Writes and reloads Dropbox root, auto-refresh choice and interval, including missing or broken settings and unsupported values.

**Effects and checks**  
Checks that unrelated settings survive and the default interval is one minute. The suite does not test network availability.

**Source symbols**  
[`FarmRenderManagerSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_farm_render_manager_settings.py#L19)

## [test_get_all_render_jobs.py](../../tests/test_get_all_render_jobs.py)

`tests/test_get_all_render_jobs.py` · Test

Check the original manager’s filesystem job inventory.

**How it works**  
Builds fixture projects across all five queue folders, including missing job.json and projects without a renderFarm directory.

**Effects and checks**  
Checks visible packages remain represented and unrelated projects are skipped. This covers the filesystem loader only.

**Source symbols**  
[`GetAllRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_get_all_render_jobs.py#L18)

## [test_get_render_job_details.py](../../tests/test_get_render_job_details.py)

`tests/test_get_render_job_details.py` · Test

Check how legacy job details are assembled.

**How it works**  
Supplies job and result JSON and verifies the manager groups information into sections, including placeholders for missing optional values.

**Effects and checks**  
Validates display formatting. An empty field in a real job may still need a fresh payload or worker log.

**Source symbols**  
[`GetRenderJobDetailsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_get_render_job_details.py#L25)

## [test_get_render_log.py](../../tests/test_get_render_log.py)

`tests/test_get_render_log.py` · Test

Verify fallback behavior for missing Unreal render logs.

**How it works**  
Test packages supply a primary Unreal log, stdout only or a failure reason without any log.

**Effects and checks**  
Checks the legacy viewer chooses the available evidence. Actual worker failures and distributed log availability require separate investigation.

**Source symbols**  
[`GetRenderLogTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_get_render_log.py#L17)

## [test_github_activity_estimator.py](../../tests/test_github_activity_estimator.py)

`tests/test_github_activity_estimator.py` · Test

Exercise GitHub activity estimate calculations.

**How it works**  
Simulates author searches, aliases, duplicate commits, daylight-saving changes, local midnight, weekend sessions and weekday assumptions.

**Effects and checks**  
Checks query shape, deduplication and timing rules. Passing tests validate the heuristic only. Commits cannot establish actual work hours.

**Source symbols**  
[`ActivityEstimateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_github_activity_estimator.py#L18)

## [test_manage_render_jobs.py](../../tests/test_manage_render_jobs.py)

`tests/test_manage_render_jobs.py` · Test

Verify legacy job repair writes.

**How it works**  
Test packages exercise clearing a blacklist in job.json and replacing a failed package with a newly queued job.

**Effects and checks**  
Checks the updated record and changed queue state in fixtures. A real retry may remove the old failure package, so preserve its logs first.

**Source symbols**  
[`ManageRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_manage_render_jobs.py#L19)

## [test_open_comp.py](../../tests/test_open_comp.py)

`tests/test_open_comp.py` · Test

Check Natron launch configuration and preflight.

**How it works**  
Tests plugin-path precedence, executable overrides, output capture, hydration and existing or absent projects. A download failure should stop creation.

**Effects and checks**  
Checks the opening path preserves existing comps. The actual Natron build and installed plugins still determine whether the project opens correctly.

**Source symbols**  
[`OpenCompTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_open_comp.py#L33)

## [test_render_comp.py](../../tests/test_render_comp.py)

`tests/test_render_comp.py` · Test

Test supervision of Natron background renders.

**How it works**  
Exercises preflight errors, renderer selection, launch script, frame progress, pause, resume, cancellation, timeouts and completion status.

**Effects and checks**  
Checks that validated completion can survive a nonzero close exit and reported failures remain visible. Inspect real output separately.

**Source symbols**  
[`RenderCompTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_comp.py#L45)

## [test_render_farm.py](../../tests/test_render_farm.py)

`tests/test_render_farm.py` · Test

Test the legacy filesystem render queue lifecycle.

**How it works**  
Simulated jobs exercise priorities, claim races, worker exclusions, reconciliation delays, result moves and retries for transient file locks.

**Effects and checks**  
Checks ownership and state transitions in test folders. These filesystem results cannot establish hosted V2 lease behavior.

**Source symbols**  
[`RenderFarmPrototypeTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_farm.py#L32)

## [test_render_hero.py](../../tests/test_render_hero.py)

`tests/test_render_hero.py` · Test

Check EXR hero promotion and failure handling.

**How it works**  
Test renders exercise numeric discovery, naming parity with Unreal, invalid scopes, empty frames, links, collisions and a mid-copy error.

**Effects and checks**  
Verifies numbered sources survive and bad input stops before replacement. A mid-copy failure leaves a partial new hero instead of restoring the previous set.

**Source symbols**  
[`contents`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_hero.py#L19) · [`RenderHeroTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_hero.py#L24)

## [test_render_worker_animations.py](../../tests/test_render_worker_animations.py)

`tests/test_render_worker_animations.py` · Test

Validate the original worker’s animation assets.

**How it works**  
Checks shipped sprite sheets and generated fixture PNGs for the expected 48-pixel height, transparency and readable frame count.

**Effects and checks**  
Flags missing artwork or malformed sheets. These checks cover the worker display and have no bearing on rendered output.

**Source symbols**  
[`RenderWorkerAnimationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_animations.py#L17)

## [test_render_worker_app.py](../../tests/test_render_worker_app.py)

`tests/test_render_worker_app.py` · Test

Exercise the legacy render worker GUI’s event handling.

**How it works**  
Tests log forwarding, startup, idle update checks, restart timing, stop precedence, timeout parsing and labels for render jobs.

**Effects and checks**  
Verifies the original GUI’s scheduling rules. Use V2-specific tests when checking the current company worker’s startup or automatic resume behavior.

**Source symbols**  
[`QueueLogHandlerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_app.py#L22) · [`RenderWorkerAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_app.py#L42)

## [test_render_worker_engine_discovery.py](../../tests/test_render_worker_engine_discovery.py)

`tests/test_render_worker_engine_discovery.py` · Test

Check how the original runner selects Unreal installations.

**How it works**  
Simulates nonstandard drives, stale launcher records, registry entries, named custom builds, engine metadata and explicit executable overrides.

**Effects and checks**  
Checks that requested versions match and a missing custom build cannot silently fall back to another engine. No editor launch is needed.

**Source symbols**  
[`EngineDiscoveryTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_engine_discovery.py#L13)

## [test_render_worker_git_sync.py](../../tests/test_render_worker_git_sync.py)

`tests/test_render_worker_git_sync.py` · Test

Verify legacy worker Git preflight.

**How it works**  
Exercises a clean fast-forward with upstream verification, a dirty checkout and a failed fast-forward.

**Effects and checks**  
Checks that unsafe updates stop with a diagnostic. This test does not cover V2’s separate Override Local Changes mode.

**Source symbols**  
[`GitPullTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_git_sync.py#L15)

## [test_render_worker_listener.py](../../tests/test_render_worker_listener.py)

`tests/test_render_worker_listener.py` · Test

Test the original worker’s polling state machine.

**How it works**  
Exercises duplicate starts, graceful stop, immediate rechecks, idle delays, interval validation, jitter and error recovery.

**Effects and checks**  
Checks backoff limits and operator settings. A waiting worker may be between polls. The tests do not establish live queue availability.

**Source symbols**  
[`ContinuousWorkerStateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_listener.py#L14) · [`PollIntervalTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_listener.py#L64)

## [test_render_worker_local_paths.py](../../tests/test_render_worker_local_paths.py)

`tests/test_render_worker_local_paths.py` · Test

Check legacy worker output mapping and overwrite behavior.

**How it works**  
Exercises explicit and inferred paths, attempts to escape the show root, conflicting EXRs and MP4s, and jobs missing overwrite flags.

**Effects and checks**  
Tests deletion in fixture folders, including permissive legacy defaults. Inspect both overwrite flags before using an old job package.

**Source symbols**  
[`RenderWorkerLocalPathTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_local_paths.py#L17)

## [test_render_worker_self_update.py](../../tests/test_render_worker_self_update.py)

`tests/test_render_worker_self_update.py` · Test

Test how the original worker updates its own checkout.

**How it works**  
Exercises launcher root overrides, fallback source paths, changed and unchanged commits and the GUI wrapper’s exit-code loop.

**Effects and checks**  
Checks that only a changed commit requests an update restart. Live branch state and connectivity are separate prerequisites.

**Source symbols**  
[`RenderWorkerSelfUpdateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_self_update.py#L16)

## [test_render_worker_settings.py](../../tests/test_render_worker_settings.py)

`tests/test_render_worker_settings.py` · Test

Verify the legacy worker’s saved preferences.

**How it works**  
Round-trips the farm root, Unreal executable, local project, polling interval and timeout while also testing malformed settings.

**Effects and checks**  
Confirms broken settings are tolerated and valid values persist. Saved paths still need checking on the target machine.

**Source symbols**  
[`RenderWorkerSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_worker_settings.py#L21)

## [test_render_workers.py](../../tests/test_render_workers.py)

`tests/test_render_workers.py` · Test

Check original worker heartbeat and stop-marker coordination.

**How it works**  
Creates fixture worker folders, publishes activity, requests a stop, simulates a duplicate name and ages a heartbeat.

**Effects and checks**  
Verifies existence-only stop markers, startup refusal and stale detection. This suite concerns filesystem worker records.

**Source symbols**  
[`RenderWorkersTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_render_workers.py#L36)

## [test_shot_manager_edl.py](../../tests/test_shot_manager_edl.py)

`tests/test_shot_manager_edl.py` · Test

Exercise the desktop Resolve XML comparison and proposal export.

**How it works**  
Fixture XML covers edit limits, gaps, multiple sections with matching suffixes, overlapping picture, repeats, rate differences, held trims and stale source rejection.

**Effects and checks**  
Checks order, activity, handles and replacement of the sibling proposal. Automated coverage cannot establish the final visible composite in Resolve.

**Source symbols**  
[`ShotManagerEdlTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_shot_manager_edl.py#L88)

## [test_smart_read_core.py](../../tests/test_smart_read_core.py)

`tests/test_smart_read_core.py` · Test

Check Natron Smart Read’s sequence search.

**How it works**  
Tests project path extraction, the required comp/natron layout, element filtering and numerical version sorting against fixture EXR folders.

**Effects and checks**  
Verifies the chosen source path and version order. It does not decode or assess EXR images.

**Source symbols**  
[`test_project_directory_is_read_from_natron_project_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_core.py#L32) · [`test_shot_root_requires_comp_natron_layout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_core.py#L40) · [`test_exr_versions_are_scanned_relative_to_project_and_sorted`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_core.py#L46) · [`test_exr_versions_are_filtered_by_element`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_core.py#L66)

## [test_smart_read_pyplug.py](../../tests/test_smart_read_pyplug.py)

`tests/test_smart_read_pyplug.py` · Test

Verify Smart Read’s Natron controls and refresh callbacks.

**How it works**  
A simulated node graph exercises creation, automatic latest selection, delayed GUI refresh, project restoration and recovery after a missing element.

**Effects and checks**  
Checks version choices and reader updates. Actual Natron cache invalidation and viewer playback still merit an in-app check.

**Source symbols**  
[`FakeParam`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L13) · [`FakePage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L82) · [`FakeEffect`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L91) · [`FakeGroup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L147) · [`FakeProjectPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L227) · [`FakeApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L237) · [`FakeViewer`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L268) · [`FakeGuiApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_read_pyplug.py#L285)

## [test_smart_write_core.py](../../tests/test_smart_write_core.py)

`tests/test_smart_write_core.py` · Test

Verify Smart Write path and version conventions.

**How it works**  
Fixtures cover the expected comp/natron project location, output paths and next shared version across existing output types.

**Effects and checks**  
Checks calculated filenames and rejection of a misplaced project. No output reservation or encode is tested.

**Source symbols**  
[`test_build_output_paths_matches_pipeline_layout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_core.py#L17) · [`test_versioned_outputs_share_the_next_highest_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_core.py#L41) · [`test_build_output_paths_requires_comp_natron_project_location`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_core.py#L66)

## [test_smart_write_natron_roundtrip.py](../../tests/test_smart_write_natron_roundtrip.py)

`tests/test_smart_write_natron_roundtrip.py` · Test

Optionally run a real Natron Smart Write save and reload check.

**How it works**  
The test skips unless SMARTWRITE_NATRON_ROUNDTRIP_PROJECT is set. It invokes the verifier with that project, the renderer selection and repository plugins.

**Effects and checks**  
Requires a disposable compatible project and a real renderer. Check the test result for a skip before treating this as integration evidence.

**Source symbols**  
[`test_smart_write_survives_real_natron_save_reload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_natron_roundtrip.py#L27)

## [test_smart_write_pyplug.py](../../tests/test_smart_write_pyplug.py)

`tests/test_smart_write_pyplug.py` · Test

Check the Smart Write group and exposed settings.

**How it works**  
Simulated Natron nodes test button behavior, enabled outputs, reader versus project frame ranges, legacy layout migration, version selection and synchronization to native writers.

**Effects and checks**  
Verifies the exact submission structure and writer options. Media quality and installed codec behavior need a real render check.

**Source symbols**  
[`FakeParam`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L13) · [`FakePage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L77) · [`FakeNode`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L86) · [`FakeGroup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L195) · [`FakeProjectPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L289) · [`FakeApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L297) · [`test_submit_render_tasks_uses_natrons_python_task_sequence_contract`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L354) · [`test_smart_write_metadata_and_initial_scaffold`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_pyplug.py#L376)

## [test_smart_write_render_all_script.py](../../tests/test_smart_write_render_all_script.py)

`tests/test_smart_write_render_all_script.py` · Test

Check background rendering of nested Smart Write groups.

**How it works**  
Runs the render-all script against a simulated project containing nested writers and another without a Smart Write node.

**Effects and checks**  
Verifies enabled tasks are submitted, successful completion is reported and a missing group produces failure. No production render is performed.

**Source symbols**  
[`SmartWriteRenderAllScriptTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_render_all_script.py#L27)

## [test_smart_write_render_contract_verifier.py](../../tests/test_smart_write_render_contract_verifier.py)

`tests/test_smart_write_render_contract_verifier.py` · Test

Test the Smart Write submission-contract verifier itself.

**How it works**  
Simulates the verifier’s project copy and submission interception and removes the expected completion marker in a failure case.

**Effects and checks**  
Checks source isolation and false-success prevention. Running these tests alone does not validate a particular Natron installation.

**Source symbols**  
[`test_render_contract_verifier_uses_a_copy_and_intercepts_all_submissions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_render_contract_verifier.py#L28) · [`test_render_contract_verifier_rejects_missing_completion_marker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_render_contract_verifier.py#L78)

## [test_smart_write_render_progress.py](../../tests/test_smart_write_render_progress.py)

`tests/test_smart_write_render_progress.py` · Test

Test Smart Write progress accounting and output validation.

**How it works**  
Exercises callback signatures, duplicate frame reports, renamed nodes, missing frames, tiny videos, silent callbacks and failure before setup.

**Effects and checks**  
Verifies status and log records and filesystem reconciliation. File validation cannot detect the wrong picture or an unwanted grade.

**Source symbols**  
[`SmartWriteRenderProgressTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_render_progress.py#L62)

## [test_smart_write_roundtrip_verifier.py](../../tests/test_smart_write_roundtrip_verifier.py)

`tests/test_smart_write_roundtrip_verifier.py` · Test

Check safeguards in the Natron round-trip verifier.

**How it works**  
Exercises persisted settings, recreated directories, a sentinel writer and timeout handling before and after load completion.

**Effects and checks**  
Validates that incomplete runs fail and a late shutdown can be bounded. Use the separate opt-in integration test for real Natron evidence.

**Source symbols**  
[`test_roundtrip_verifier_checks_persisted_state_and_recreated_outputs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_roundtrip_verifier.py#L18) · [`test_natron_runner_can_only_target_the_nonexistent_sentinel_writer`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_roundtrip_verifier.py#L83) · [`test_natron_runner_accepts_a_bounded_exit_after_onload_completion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_roundtrip_verifier.py#L124) · [`test_natron_runner_rejects_a_timeout_before_onload_completion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_smart_write_roundtrip_verifier.py#L153)

## [test_sort_render_jobs.py](../../tests/test_sort_render_jobs.py)

`tests/test_sort_render_jobs.py` · Test

Verify the original farm manager’s column sorting.

**How it works**  
Supplies mixed numeric and text values, timestamps, missing values, elapsed durations and workers on jobs in different states.

**Effects and checks**  
Checks direction defaults, blank placement and invalid column rejection. Display sorting leaves queue priorities unchanged.

**Source symbols**  
[`SortRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_sort_render_jobs.py#L55)

## [test_unreal_farm_publisher_versions.py](../../tests/test_unreal_farm_publisher_versions.py)

`tests/test_unreal_farm_publisher_versions.py` · Test

Test Quick Widget Tools farm submission and queue cleanup.

**How it works**  
Uses simulated Unreal and dispatcher responses to check same-shot versions, EXR and MP4 collisions, VRAM+ requirements and exact queue identity before removal.

**Effects and checks**  
Checks that partial failures or changed queue rows preserve editor jobs for retry. This covers the DefectToolsDev plugin and does not submit a live batch.

**Source symbols**  
[`UnrealFarmPublisherVersionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_unreal_farm_publisher_versions.py#L67)

## [test_unreal_render_queue_versions.py](../../tests/test_unreal_render_queue_versions.py)

`tests/test_unreal_render_queue_versions.py` · Test

Test Unreal render version allocation in DefectToolsDev.

**How it works**  
Simulates on-disk output and queued jobs across graph defaults, overrides, disabled entries, matching path variants and VRAM+ selections.

**Effects and checks**  
Verifies numbering across the three-digit boundary and collision handling. Queue access or stale input failures must stop allocation. No actual render is produced.

**Source symbols**  
[`UnrealRenderQueueVersionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_unreal_render_queue_versions.py#L189)

## [test_unreal_runner.py](../../tests/test_unreal_runner.py)

`tests/test_unreal_runner.py` · Test

Verify original worker launch and result interpretation.

**How it works**  
Tests editor and project choice, exact package arguments, cancellation, timeout and conflicting process exit and Unreal result states.

**Effects and checks**  
Checks that a zero exit without valid result data fails and verified success can survive a shutdown error. The tests cannot confirm a real job’s picture.

**Source symbols**  
[`UnrealRunnerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_unreal_runner.py#L24)

## [test_widget_frame_range.py](../../tests/test_widget_frame_range.py)

`tests/test_widget_frame_range.py` · Test

Check Shot Manager frame-range staging and writes in DefectToolsDev.

**How it works**  
Mock Unreal assets and widget rows exercise full IDs, stale manifests, invalid or filtered rows, inclusive-to-exclusive conversion, camera cuts, lock restoration and repeated Apply.

**Effects and checks**  
Verifies targeted updates and failure handling. Reopen real saved master and child playback ranges after an authorized production change.

**Source symbols**  
[`Sequence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_widget_frame_range.py#L20) · [`subsection`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_widget_frame_range.py#L56) · [`WidgetRow`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_widget_frame_range.py#L74) · [`FrameRangeTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tests/test_widget_frame_range.py#L104)
