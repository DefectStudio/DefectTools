# Worker V2 · part 2

[All scripts](README.md) · 30 files · Static review at `35d50d4` · 21 December 2026

## [test_registered_claims.py](../../render_v2/worker/tests/test_registered_claims.py)

`render_v2/worker/tests/test_registered_claims.py` · Test

Tests availability and claim eligibility for registered projects.

**How it works**  
Simulates missing SQL access, unavailable registrations, stop requests during GPU probing and cached capability reporting.

**Effects and checks**  
Checks that ineligible work is avoided and Dropbox files cannot replace a missing dispatcher connection. No production claim is needed.

**Source symbols**  
[`RegisteredClaimTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_registered_claims.py#L18)

## [test_registered_render_gui.py](../../render_v2/worker/tests/test_registered_render_gui.py)

`render_v2/worker/tests/test_registered_render_gui.py` · Test

Tests Worker V2 manual rendering and listener controls.

**How it works**  
Simulates registration selection, asynchronous setup, background execution, stop requests and capture of the session override checkbox.

**Effects and checks**  
Checks recovery of controls and preservation of registrations. Verify the visible override before using a real checkout.

**Source symbols**  
[`RegisteredRenderGuiTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_registered_render_gui.py#L18)

## [test_registered_render.py](../../render_v2/worker/tests/test_registered_render.py)

`render_v2/worker/tests/test_registered_render.py` · Test

Tests registered job-file replay.

**How it works**  
Exercises synchronization with downloads disabled, incorrect registrations, override propagation and errors before runtime installation.

**Effects and checks**  
Checks source-job preservation, checkout selection and prevention of Unreal startup after failed sync. A real render is a separate test.

**Source symbols**  
[`RegisteredRenderTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_registered_render.py#L16)

## [test_registered_sync_override.py](../../render_v2/worker/tests/test_registered_sync_override.py)

`render_v2/worker/tests/test_registered_sync_override.py` · Test

Tests destructive checkout override in isolated Git fixtures.

**How it works**  
Supplies staged edits, deleted files, local commits, rewritten upstream history and ignored output files.

**Effects and checks**  
Checks replacement with the fetched revision and preservation of ignored outputs. The helper’s default differs from the checked GUI option.

**Source symbols**  
[`RegisteredSyncOverrideTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_registered_sync_override.py#L16)

## [test_registered_sync.py](../../render_v2/worker/tests/test_registered_sync.py)

`render_v2/worker/tests/test_registered_sync.py` · Test

Tests protected pre-render synchronization.

**How it works**  
Exercises clean current-branch pulls, local edits, divergent or detached history, untracked files, cancellation and long downloads.

**Effects and checks**  
Checks that unsafe updates fail without destructive recovery. The GUI’s checked override can change that behavior and has separate tests.

**Source symbols**  
[`RegisteredSyncTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_registered_sync.py#L13)

## [test_render_farm.py](../../render_v2/worker/tests/test_render_farm.py)

`render_v2/worker/tests/test_render_farm.py` · Test

Tests filesystem queue behavior using synthetic jobs.

**How it works**  
Exercises publication, priority and age ordering, concurrent claims, worker blacklists and simulated completion.

**Effects and checks**  
Checks that one worker owns a package and the correct files move between states. Hosted scheduling uses different ownership rules.

**Source symbols**  
[`RenderFarmPrototypeTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_farm.py#L32)

## [test_render_progress.py](../../render_v2/worker/tests/test_render_progress.py)

`render_v2/worker/tests/test_render_progress.py` · Test

Tests the stalled-render watchdog.

**How it works**  
Feeds advancing frames, warmup samples, rewritten timestamps, invalid attempts and regressions through simulated deadlines.

**Effects and checks**  
Checks that actual progress can sustain long renders while heartbeats alone cannot hide a stall. A renderer can still fail output validation.

**Source symbols**  
[`RenderProgressTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_progress.py#L18)

## [test_render_worker_animations.py](../../render_v2/worker/tests/test_render_worker_animations.py)

`render_v2/worker/tests/test_render_worker_animations.py` · Test

Tests worker animation sheets.

**How it works**  
Inspects supplied assets and constructs image fixtures with valid transparency, incorrect frame heights or missing alpha.

**Effects and checks**  
Checks reported frame count and rejection of invalid sheets. These tests concern the status animation only.

**Source symbols**  
[`RenderWorkerAnimationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_animations.py#L17)

## [test_render_worker_app.py](../../render_v2/worker/tests/test_render_worker_app.py)

`render_v2/worker/tests/test_render_worker_app.py` · Test

Tests the older worker panel’s startup and listener behavior.

**How it works**  
Mocks the GUI log queue, update checks, automatic startup and shutdown during operations.

**Effects and checks**  
Checks callback timing and restrictions while busy. These tests target render_worker_app, whose update timing differs from the registered V2 panel.

**Source symbols**  
[`QueueLogHandlerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_app.py#L22) · [`RenderWorkerAppTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_app.py#L42)

## [test_render_worker_engine_discovery.py](../../render_v2/worker/tests/test_render_worker_engine_discovery.py)

`render_v2/worker/tests/test_render_worker_engine_discovery.py` · Test

Tests editor discovery across Unreal installations.

**How it works**  
Supplies alternative drives, conflicting project and submission versions, custom build names and broken launcher data.

**Effects and checks**  
Checks selection of compatible builds and fallback to registry metadata. Confirm the actual selected executable on each worker.

**Source symbols**  
[`EngineDiscoveryTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_engine_discovery.py#L13)

## [test_render_worker_git_sync.py](../../render_v2/worker/tests/test_render_worker_git_sync.py)

`render_v2/worker/tests/test_render_worker_git_sync.py` · Test

Tests clean Git update requirements.

**How it works**  
Simulates a clean checkout, local changes and a failed fast-forward operation.

**Effects and checks**  
Checks verification against upstream, refusal to pull dirty files and actionable Git failure reporting. Destructive override uses a separate implementation.

**Source symbols**  
[`GitPullTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_git_sync.py#L15)

## [test_render_worker_listener.py](../../render_v2/worker/tests/test_render_worker_listener.py)

`render_v2/worker/tests/test_render_worker_listener.py` · Test

Tests worker polling and stop decisions.

**How it works**  
Exercises repeated start, empty queue, completed work, a mid-job stop request and adaptive polling.

**Effects and checks**  
Checks immediate retry versus idle waits and rejects invalid intervals. Actual dispatcher timing remains environment-dependent.

**Source symbols**  
[`ContinuousWorkerStateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_listener.py#L14) · [`PollIntervalTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_listener.py#L64)

## [test_render_worker_local_paths.py](../../render_v2/worker/tests/test_render_worker_local_paths.py)

`render_v2/worker/tests/test_render_worker_local_paths.py` · Test

Tests registered worker output paths and replacement rules.

**How it works**  
Creates portable and legacy path examples with existing movies and image-sequence folders under test roots.

**Effects and checks**  
Checks that authorized replacements are scoped and unapproved collisions block preparation. Recheck both flags before touching real outputs.

**Source symbols**  
[`RenderWorkerLocalPathTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_local_paths.py#L17)

## [test_render_worker_self_update.py](../../render_v2/worker/tests/test_render_worker_self_update.py)

`render_v2/worker/tests/test_render_worker_self_update.py` · Test

Tests the worker software update handoff.

**How it works**  
Supplies explicit and inferred repository paths and simulates unchanged and changed commits.

**Effects and checks**  
Checks the restart decision and launcher exit-code handling. A real Git update and GUI restart require separate verification.

**Source symbols**  
[`RenderWorkerSelfUpdateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_self_update.py#L16)

## [test_render_worker_settings.py](../../render_v2/worker/tests/test_render_worker_settings.py)

`render_v2/worker/tests/test_render_worker_settings.py` · Test

Tests persistence for the older worker settings.

**How it works**  
Round-trips the farm root, editor executable, local project path and poll and render timeouts, including corrupted settings.

**Effects and checks**  
Checks fallback behavior and restoration of saved values. Registered project settings have a separate suite.

**Source symbols**  
[`RenderWorkerSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_worker_settings.py#L21)

## [test_render_workers.py](../../render_v2/worker/tests/test_render_workers.py)

`render_v2/worker/tests/test_render_workers.py` · Test

Tests file-based worker heartbeats and control markers.

**How it works**  
Creates temporary worker records, concurrent name collisions, stale timestamps and empty stop markers.

**Effects and checks**  
Checks activity publication, duplicate protection and stop acknowledgment. Shared SQL worker state must be checked separately.

**Source symbols**  
[`RenderWorkersTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_render_workers.py#L36)

## [test_runtime_progress.py](../../render_v2/worker/tests/test_runtime_progress.py)

`render_v2/worker/tests/test_runtime_progress.py` · Test

Tests the Unreal executor’s progress reporting.

**How it works**  
Simulates startup, warmup, distinct frame ordinals and sequence frame numbers, subsamples and repeated ticks.

**Effects and checks**  
Checks attempt identity, scaling and throttling while preserving meaningful advancement. Progress reports cannot prove final media validity.

**Source symbols**  
[`FakeHostExecutor`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_progress.py#L20) · [`RuntimeProgressTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_progress.py#L28)

## [test_runtime_project_scripts.py](../../render_v2/worker/tests/test_runtime_project_scripts.py)

`render_v2/worker/tests/test_runtime_project_scripts.py` · Test

Tests how worker runtime handles project render callbacks.

**How it works**  
Uses graphs with different script isolation flags, selected callback modes and missing dependencies. Also checks the Niagara workaround baseline.

**Effects and checks**  
Checks preservation of allowed callbacks. Whether a particular graph actually copied its latest MP4 requires a live output check.

**Source symbols**  
[`FakeScriptNode`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_project_scripts.py#L38) · [`FakeGraph`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_project_scripts.py#L65) · [`RuntimeProjectScriptsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_project_scripts.py#L89)

## [test_runtime_rerender_frames.py](../../render_v2/worker/tests/test_runtime_rerender_frames.py)

`render_v2/worker/tests/test_runtime_rerender_frames.py` · Test

Tests frame counts on next-version rerenders.

**How it works**  
Supplies shorter, longer, missing or invalid latest sequences and ordinary jobs with unchanged metadata.

**Effects and checks**  
Checks refreshed EXR count validation and independent MP4 behavior. A passing count still requires picture review.

**Source symbols**  
[`RuntimeRerenderFrameTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_rerender_frames.py#L19)

## [test_runtime_vram_plus.py](../../render_v2/worker/tests/test_runtime_vram_plus.py)

`render_v2/worker/tests/test_runtime_vram_plus.py` · Test

Tests VRAM+ enforcement inside Unreal.

**How it works**  
Supplies valid and mismatched adapter identities, memory thresholds, launch switches and stale or missing log evidence.

**Effects and checks**  
Checks refusal to proceed when the current D3D12 adapter cannot be verified. Actual GPU performance is outside the test.

**Source symbols**  
[`startup_log`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_vram_plus.py#L19) · [`RuntimeVRAMPlusTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_runtime_vram_plus.py#L37)

## [test_scheduled_render_agent.py](../../render_v2/worker/tests/test_scheduled_render_agent.py)

`render_v2/worker/tests/test_scheduled_render_agent.py` · Test

Tests the worker-side scheduling companion lifecycle.

**How it works**  
Simulates the sibling manager source, missing helper files and worker start and stop events.

**Effects and checks**  
Checks process isolation, worker-only access and prompt stop during GPU work. Recurrence execution has separate Manager tests.

**Source symbols**  
[`FakeProcess`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_scheduled_render_agent.py#L15) · [`ScheduledRenderAgentTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_scheduled_render_agent.py#L26)

## [test_unreal_runner.py](../../render_v2/worker/tests/test_unreal_runner.py)

`render_v2/worker/tests/test_unreal_runner.py` · Test

Tests the worker’s Unreal command and process handling.

**How it works**  
Exercises registered checkout changes, executor paths, local project overrides, managed runtime selection and VRAM+ binding.

**Effects and checks**  
Checks rejection of an altered checkout and correct process arguments. A command-level pass does not validate actual Unreal media.

**Source symbols**  
[`UnrealRunnerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_unreal_runner.py#L28)

## [test_v2_gui_settings.py](../../render_v2/worker/tests/test_v2_gui_settings.py)

`render_v2/worker/tests/test_v2_gui_settings.py` · Test

Tests Worker V2 preference updates.

**How it works**  
Exercises first-launch engine discovery, unsuccessful detection, explicit selection or clearing and partial timeout changes.

**Effects and checks**  
Checks that choices persist and unrelated settings survive edits. An executable path may become stale after installation changes.

**Source symbols**  
[`V2GuiSettingsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_v2_gui_settings.py#L15)

## [test_v2_service_isolation.py](../../render_v2/worker/tests/test_v2_service_isolation.py)

`render_v2/worker/tests/test_v2_service_isolation.py` · Test

Tests isolation of V2 dispatcher configurations.

**How it works**  
Exercises separate role settings and validation against known V1 and isolated local configurations.

**Effects and checks**  
Checks that V1 connections are rejected and local development remains possible. This does not authorize or test a production deployment.

**Source symbols**  
[`V2ServiceIsolationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_v2_service_isolation.py#L8)

## [test_worker_connection_dialog.py](../../render_v2/worker/tests/test_worker_connection_dialog.py)

`render_v2/worker/tests/test_worker_connection_dialog.py` · Test

Tests the optional worker connection dialog.

**How it works**  
Exercises a new configuration and the limited loopback exception for unencrypted local development.

**Effects and checks**  
Checks that remote plaintext connections are rejected and only worker access is saved. Live service authentication remains separate.

**Source symbols**  
[`WorkerConnectionTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_connection_dialog.py#L12)

## [test_worker_dropbox_projects.py](../../render_v2/worker/tests/test_worker_dropbox_projects.py)

`render_v2/worker/tests/test_worker_dropbox_projects.py` · Test

Tests Dropbox-backed project selection.

**How it works**  
Uses immediate show folders, missing farm folders and an offline catalog, then reloads saved registrations.

**Effects and checks**  
Checks selection persistence and prevents automatic registration. A saved show must still pass path checks before listening.

**Source symbols**  
[`WorkerDropboxTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_dropbox_projects.py#L12)

## [test_worker_first_setup.py](../../render_v2/worker/tests/test_worker_first_setup.py)

`render_v2/worker/tests/test_worker_first_setup.py` · Test

Tests Worker V2 setup order and control visibility.

**How it works**  
Simulates choosing or canceling the Dropbox root, selecting or clearing the engine, restarting and entering a busy state.

**Effects and checks**  
Checks that incomplete setup keeps dependent actions unavailable and valid selections restore access. No render is required.

**Source symbols**  
[`WorkerFirstSetupTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_first_setup.py#L13)

## [test_worker_setup.py](../../render_v2/worker/tests/test_worker_setup.py)

`render_v2/worker/tests/test_worker_setup.py` · Test

Tests setup diagnostics independently of claiming work.

**How it works**  
Supplies missing engine or project paths, connection failures, mismatched versions, unwritable folders and an unmanaged runtime plugin.

**Effects and checks**  
Checks actionable errors without claiming jobs or modifying an unmanaged plugin. A valid setup report alone cannot verify rendering.

**Source symbols**  
[`WorkerSetupTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_setup.py#L11)

## [test_worker_v2_launcher.py](../../render_v2/worker/tests/test_worker_v2_launcher.py)

`render_v2/worker/tests/test_worker_v2_launcher.py` · Test

Tests the explicit one-job command route.

**How it works**  
Exercises claim-once through the launcher with the registered queue worker interface substituted for live work.

**Effects and checks**  
Checks compatibility of command arguments. The real claim-once command can take a shared job.

**Source symbols**  
[`WorkerLauncherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_v2_launcher.py#L11)

## [test_worker_v2_updates.py](../../render_v2/worker/tests/test_worker_v2_updates.py)

`render_v2/worker/tests/test_worker_v2_updates.py` · Test

Tests worker software update timing and restart behavior.

**How it works**  
Simulates opening, unchanged and changed source, post-update startup, two-minute idle checks and active rendering.

**Effects and checks**  
Checks that ordinary startup stays stopped, update restarts can resume listening and busy operations defer updates. Live Git access remains separate.

**Source symbols**  
[`update_result`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_v2_updates.py#L24) · [`WorkerV2UpdateTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_v2_updates.py#L31) · [`WorkerV2RestartLauncherTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/worker/tests/test_worker_v2_updates.py#L191)
