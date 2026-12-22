# Desktop source · part 2

[All scripts](README.md) · 4 files · Static review at `35d50d4` · 21 December 2026

## [shot_manager_core.py](../../src/portable_pipe_tools/show_manager/shot_manager_core.py)

`src/portable_pipe_tools/show_manager/shot_manager_core.py` · Python

Compare a Resolve cut against Unreal shot metadata.

**How it works**  
Reads FCP 7 XML and a sequence manifest, filters the agreed edit interval, considers visibility and repeats, and proposes order, activity and optional handled ranges.

**Effects and checks**  
Export Sequence JSON replaces the sibling _updated.json proposal. Manual order or activity saves can change baseline manifests. Confirm visible overlaps in Resolve and review the staged result in Unreal.

**Source symbols**  
[`ShowFolderInfo`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L60) · [`ShotRow`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L74) · [`SequenceManifestError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L96) · [`EdlShotOccurrence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L103) · [`ResolveEdlImport`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L117) · [`ResolveTimelineSelectionRequired`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L132) · [`EdlComparisonSummary`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L159) · [`SequenceManifestExportResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/shot_manager_core.py#L170)

## [show_manager_core.py](../../src/portable_pipe_tools/show_manager/show_manager_core.py)

`src/portable_pipe_tools/show_manager/show_manager_core.py` · Python

Define and maintain the shared show folder structure.

**How it works**  
Sanitizes the entered name to a lowercase folder key, builds department and software paths, then previews, creates or validates the tree under the selected root.

**Effects and checks**  
create_show adds missing directories and _show_manifest.json without replacing an existing manifest. Validate reports missing folders and manifest presence. Review naming before creating the tree.

**Source symbols**  
[`ShowManagerResult`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L111) · [`sanitize_show_name`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L120) · [`get_all_relative_folders`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L140) · [`get_show_root`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L168) · [`get_manifest_path`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L174) · [`build_manifest`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L178) · [`get_expected_folder_paths`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L189) · [`preview_show`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/show_manager/show_manager_core.py#L193)

## [test_defect_doctor.py](../../src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py)

`src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py` · Test

Check Defect Doctor persistence and GUI recovery.

**How it works**  
Tests exercise Unicode drafts, corrupted history, safe paths, lock contention, failed saves, session switching and replies from injected agents.

**Effects and checks**  
Uses test history and real Tk interaction. A pass verifies local behavior and cannot establish that a remote agent is connected.

**Source symbols**  
[`test_history_round_trip_preserves_unicode_drafts_and_sessions`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L14) · [`test_failed_atomic_replace_keeps_original_and_removes_temporary`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L30) · [`test_corrupt_history_is_skipped_and_never_overwritten`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L48) · [`test_history_ids_cannot_escape_storage_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L60) · [`test_unknown_format_is_left_untouched`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L66) · [`test_second_instance_cannot_overwrite_same_history`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L79) · [`test_data_directory_override`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L90) · [`app`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/defect_doctor/tests/test_defect_doctor.py#L96)

## [test_job.py](../../src/portable_pipe_tools/render_farm/test_job.py)

`src/portable_pipe_tools/render_farm/test_job.py` · Test

Create a claimable synthetic job for the original queue.

**How it works**  
Validates version and frame limits, constructs a unique job ID and writes job.json under 00_Submitting. A folder rename publishes it to 01_NeedsRendering.

**Effects and checks**  
This helper actively submits a synthetic package despite its test filename. Use a separate fixture farm and verify the final queue path.

**Source symbols**  
[`create_test_job`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/test_job.py#L23) · [`build_argument_parser`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/test_job.py#L86) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/src/portable_pipe_tools/render_farm/test_job.py#L99)
