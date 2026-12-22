# DefectTools script reference

Find a launcher, follow its implementation and check what it changes before using it. Each entry links to the source in this checkout. Symbol links point to lines in the reviewed revision.

**Studio context · 21 December 2026**  
Reviewed [35d50d4](https://github.com/DefectStudio/DefectTools/tree/35d50d42333db3ba766b32e45b7119d2b07bd140). Covers all 869 tracked scripts, including tests, old tools and dependencies. The [shared catalog](https://docs.google.com/spreadsheets/d/178xkRP8QwWgGZh_pwovOW1l1jgpobAjE-xw6Mn9Oj2M/edit#gid=350000236) lists two additional local runtime files outside Git. This is a source review. A documented entry does not establish that a tool is deployed or safe to run in a live project.

## Start with a task

- **Launch an application.** Begin with [tools](tools.md). Follow the Python module named by the BAT. A detached process may still fail after the launcher exits.
- **Trace an Unreal button.** Search [Widget events](https://docs.google.com/spreadsheets/d/178xkRP8QwWgGZh_pwovOW1l1jgpobAjE-xw6Mn9Oj2M/edit#gid=1675556802) for the internal button name, then find its module below. The observed callers come from pvplaunch UE 5.8 and include one named function hop. Review Blueprint pins and arguments in the installed project.
- **Plan a nightly.** Check active shots and the entire staged queue before submission. Confirm accepted IDs before retrying. Review [Rendering Tool](https://docs.google.com/document/d/11uDaJfD_ux94Q8R2qcQDoLxjTLb54OP4m6n5TuPlKKQ) and [Manager V2](https://docs.google.com/document/d/1JKOrsI2FbUS2lf2nMm12lKWgMrNAAJLJ4BIDc4BGayE).
- **Build a new control.** Follow [the grid and Python examples](https://docs.google.com/document/d/1WiaCysAJsjHSCzeUOP1gI3YKnxOjJ0RE33ZOWJ75Ci8). Inspect editor test and migration scripts before importing them. Some save packages or close Unreal.

## Browse by directory and role

| Area | Files | First and last filename in this section |
| --- | ---: | --- |
| [Tools](tools.md) | 12 | `auto_comp_natron.bat` to `run_worker_v2_smoke.py` |
| [Root](root.md) | 7 | `configure_cloud_dispatcher.bat` to `launch_shot_manager.py` |
| [ShotGather](shotgather.md) | 15 | `ShotGather.bat` to `test_ftrack_order.py` |
| [Legacy tools](legacy-tools.md) | 5 | `create_test_render_job.bat` to `render_worker.bat` |
| [QWT 5.8 · part 1](qwt-5-8-1.md) | 70 | `add_to_render_queue_impl.py` to `get_mrg_list.py` |
| [QWT 5.8 · part 2](qwt-5-8-2.md) | 70 | `get_next_shot_number.py` to `send_clickup_post_render.py` |
| [QWT 5.8 · part 3](qwt-5-8-3.md) | 70 | `sequence_fps_retimer_ui.py` to `apply_render_farm_job_status_colors.py` |
| [QWT 5.8 · part 4](qwt-5-8-4.md) | 17 | `apply_render_farm_v2_only.py` to `verify_shot_creator_widget.py` |
| [QWT 5.9 · part 1](qwt-5-9-1.md) | 70 | `add_to_render_queue_impl.py` to `get_next_shot_number.py` |
| [QWT 5.9 · part 2](qwt-5-9-2.md) | 70 | `get_outputFolder.py` to `set_rendering_tool_selected_sequence.py` |
| [QWT 5.9 · part 3](qwt-5-9-3.md) | 70 | `set_savedScrollOffset.py` to `verify_render_farm_viewer_level_switch.py` |
| [QWT 5.9 · part 4](qwt-5-9-4.md) | 2 | `verify_render_farm_viewer_widget.py` to `verify_shot_creator_widget.py` |
| [Manager V2 · part 1](manager-v2-1.md) | 70 | `build_shot_manager.bat` to `schedule_executor.py` |
| [Manager V2 · part 2](manager-v2-2.md) | 70 | `schedules.py` to `test_smart_read_pyplug.py` |
| [Manager V2 · part 3](manager-v2-3.md) | 11 | `test_smart_write_core.py` to `test_v2_service_isolation.py` |
| [Worker V2 · part 1](worker-v2-1.md) | 70 | `configure_cloud_dispatcher.bat` to `test_project_workspace.py` |
| [Worker V2 · part 2](worker-v2-2.md) | 30 | `test_registered_claims.py` to `test_worker_v2_updates.py` |
| [Desktop source · part 1](desktop-source-1.md) | 70 | `build_shot_manager.bat` to `__init__.py` |
| [Desktop source · part 2](desktop-source-2.md) | 4 | `shot_manager_core.py` to `test_job.py` |
| [Desktop tests](desktop-tests.md) | 49 | `test_auto_comp_diagnostic_logging.py` to `test_widget_frame_range.py` |
| [Krita archive](krita-archive.md) | 5 | `__init__.py` to `live_preview.py` |
| [ShotGather vendor](shotgather-vendor.md) | 12 | `__init__.py` to `generate_copyright.py` |

## Maintain this reference

From the repository root, compare `git ls-files -- '*.bat' '*.py'` with the paths in these sections. After a change, trace imports and calls, update behavior and effects, and check the corresponding Studio guide and catalog. Label test evidence with the engine and scope. Keep credentials, private logs and live staffing data outside the reference.
