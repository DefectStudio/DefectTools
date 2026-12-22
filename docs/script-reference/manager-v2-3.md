# Manager V2 · part 3

[All scripts](README.md) · 11 files · Static review at `35d50d4` · 21 December 2026

## [test_smart_write_core.py](../../render_v2/manager/tests/test_smart_write_core.py)

`render_v2/manager/tests/test_smart_write_core.py` · Test

Tests Smart Write path conventions.

**How it works**  
Provides different project locations and existing output versions to the path builder.

**Effects and checks**  
Checks shared version advancement across formats and rejects a project outside the expected comp layout. It does not render files.

**Source symbols**  
[`test_build_output_paths_matches_pipeline_layout`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_core.py#L17) · [`test_versioned_outputs_share_the_next_highest_version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_core.py#L41) · [`test_build_output_paths_requires_comp_natron_project_location`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_core.py#L66)

## [test_smart_write_natron_roundtrip.py](../../render_v2/manager/tests/test_smart_write_natron_roundtrip.py)

`render_v2/manager/tests/test_smart_write_natron_roundtrip.py` · Test

Runs an optional real Natron save and reload test.

**How it works**  
With SMARTWRITE_NATRON_ROUNDTRIP_PROJECT configured, pytest invokes the roundtrip verifier against a project and the packaged plugins.

**Effects and checks**  
Launches NatronRenderer. The test skips without the explicit project, so a green suite alone cannot prove host compatibility.

**Source symbols**  
[`test_smart_write_survives_real_natron_save_reload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_natron_roundtrip.py#L25)

## [test_smart_write_pyplug.py](../../render_v2/manager/tests/test_smart_write_pyplug.py)

`render_v2/manager/tests/test_smart_write_pyplug.py` · Test

Tests Smart Write controls and render task construction.

**How it works**  
Uses simulated Natron writers and frame ranges to exercise output switches, writer settings and task submission.

**Effects and checks**  
Checks that only selected outputs and intended ranges reach the renderer. Encoded media quality is outside the simulation.

**Source symbols**  
[`FakeParam`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L13) · [`FakePage`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L77) · [`FakeNode`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L86) · [`FakeGroup`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L195) · [`FakeProjectPaths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L289) · [`FakeApp`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L297) · [`test_submit_render_tasks_uses_natrons_python_task_sequence_contract`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L354) · [`test_smart_write_metadata_and_initial_scaffold`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_pyplug.py#L376)

## [test_smart_write_render_all_script.py](../../render_v2/manager/tests/test_smart_write_render_all_script.py)

`render_v2/manager/tests/test_smart_write_render_all_script.py` · Test

Tests whole-project Smart Write dispatch.

**How it works**  
Supplies nested groups containing Smart Write nodes and a fixture containing none.

**Effects and checks**  
Checks that enabled nested writers report completion and a missing Smart Write produces failure. Actual rendering needs a host check.

**Source symbols**  
[`SmartWriteRenderAllScriptTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_render_all_script.py#L27)

## [test_smart_write_render_contract_verifier.py](../../render_v2/manager/tests/test_smart_write_render_contract_verifier.py)

`render_v2/manager/tests/test_smart_write_render_contract_verifier.py` · Test

Tests safeguards in the Smart Write contract verifier.

**How it works**  
Simulates intercepted submissions and absent completion markers against a project copy.

**Effects and checks**  
Checks that submission interception and success markers are required. The verifier’s harness test alone does not establish Natron compatibility.

**Source symbols**  
[`test_render_contract_verifier_uses_a_copy_and_intercepts_all_submissions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_render_contract_verifier.py#L26) · [`test_render_contract_verifier_rejects_missing_completion_marker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_render_contract_verifier.py#L76)

## [test_smart_write_render_progress.py](../../render_v2/manager/tests/test_smart_write_render_progress.py)

`render_v2/manager/tests/test_smart_write_render_progress.py` · Test

Tests Smart Write progress and output validation.

**How it works**  
Exercises duplicate frame events, renamed writers, missing callbacks, absent frames and undersized movie files.

**Effects and checks**  
Checks unique frame accounting and reconciliation against files. A complete progress report still needs a picture review.

**Source symbols**  
[`SmartWriteRenderProgressTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_render_progress.py#L62)

## [test_smart_write_roundtrip_verifier.py](../../render_v2/manager/tests/test_smart_write_roundtrip_verifier.py)

`render_v2/manager/tests/test_smart_write_roundtrip_verifier.py` · Test

Tests the save and reload verifier’s success criteria.

**How it works**  
Simulates restored settings, recreated output paths, sentinel writer selection and timeouts around the completion marker.

**Effects and checks**  
Checks recognition of safe exit and rejection of premature timeout. Use the optional host test for actual persistence.

**Source symbols**  
[`test_roundtrip_verifier_checks_persisted_state_and_recreated_outputs`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_roundtrip_verifier.py#L16) · [`test_natron_runner_can_only_target_the_nonexistent_sentinel_writer`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_roundtrip_verifier.py#L81) · [`test_natron_runner_accepts_a_bounded_exit_after_onload_completion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_roundtrip_verifier.py#L122) · [`test_natron_runner_rejects_a_timeout_before_onload_completion`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_smart_write_roundtrip_verifier.py#L151)

## [test_sort_render_jobs.py](../../render_v2/manager/tests/test_sort_render_jobs.py)

`render_v2/manager/tests/test_sort_render_jobs.py` · Test

Tests Manager column ordering.

**How it works**  
Sorts fixtures with numeric errors, mixed-case names, worker states, missing timestamps and different durations.

**Effects and checks**  
Checks sort direction and placement of blanks. These assertions cover display ordering only.

**Source symbols**  
[`SortRenderJobsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_sort_render_jobs.py#L55)

## [test_stale_worker_removal.py](../../render_v2/manager/tests/test_stale_worker_removal.py)

`render_v2/manager/tests/test_stale_worker_removal.py` · Test

Tests removal of stale shared worker records.

**How it works**  
Simulates a selected check-in, unsupported worker types, read-only access and a server rejection.

**Effects and checks**  
Checks that a rejected removal retains the row and a returning worker can reappear. It does not stop a live worker.

**Source symbols**  
[`worker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_stale_worker_removal.py#L26) · [`StaleWorkerClientTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_stale_worker_removal.py#L53) · [`StaleWorkerMenuTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_stale_worker_removal.py#L77)

## [test_unreal_runner.py](../../render_v2/manager/tests/test_unreal_runner.py)

`render_v2/manager/tests/test_unreal_runner.py` · Test

Tests the manager copy of Unreal launch handling.

**How it works**  
Builds commands with local and submitted project paths, expected executor arguments, timeout values and varied process results.

**Effects and checks**  
Checks project identity and failure on a missing result even after exit code zero. Real rendering requires an engine test.

**Source symbols**  
[`UnrealRunnerTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_unreal_runner.py#L24)

## [test_v2_service_isolation.py](../../render_v2/manager/tests/test_v2_service_isolation.py)

`render_v2/manager/tests/test_v2_service_isolation.py` · Test

Tests isolation of V2 dispatcher configurations.

**How it works**  
Exercises separate role settings and validation against known V1 and isolated local configurations.

**Effects and checks**  
Checks that V1 connections are rejected and local development remains possible. This does not authorize or test a production deployment.

**Source symbols**  
[`V2ServiceIsolationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/render_v2/manager/tests/test_v2_service_isolation.py#L8)
