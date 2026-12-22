# Tools

[All scripts](README.md) · 12 files · Static review at `35d50d4` · 21 December 2026

## [auto_comp_natron.bat](../../tools/auto_comp_natron.bat)

`tools/auto_comp_natron.bat` · BAT

Launch Auto Comp for Natron without keeping a console open.

**How it works**  
Sets the repository source path and starts pyw.exe -3 with portable_pipe_tools.apps.auto_comp_natron_app. Missing pyw triggers a Windows message.

**Effects and checks**  
A successful launcher exit only confirms dispatch. Verify the application opens and check Natron paths, selected project and output settings before creating or rendering a comp.

## [defect_doctor.bat](../../tools/defect_doctor.bat)

`tools/defect_doctor.bat` · BAT

Start Defect Doctor directly from the checkout.

**How it works**  
Finds launch_defect_doctor.py, checks Python 3.11 or newer with Tkinter via py -3 then python, and passes through arguments.

**Effects and checks**  
Reports missing source or interpreter and propagates application errors. This build stores local conversations and ships a disconnected support adapter.

## [ManualRenderHeroChooser.bat](../../tools/ManualRenderHeroChooser.bat)

`tools/ManualRenderHeroChooser.bat` · BAT

Open the standalone Unreal EXR hero chooser.

**How it works**  
Requires Python via py -3 and the hard-coded I:\AICache root. It sets TEMP and TMP, then launches manual_render_hero_chooser from the repository’s src directory.

**Effects and checks**  
Stops if the cache path is unavailable. Confirm the version and preserve the previous hero before promotion. The tool can clear and repopulate _hero.

## [natron_with_portable_plugins.bat](../../tools/natron_with_portable_plugins.bat)

`tools/natron_with_portable_plugins.bat` · BAT

Start Natron with the repository’s portable PyPlugs.

**How it works**  
Prepends natron_plugins to the child process’s NATRON_PLUGIN_PATH, retains existing entries and passes arguments to the configured F:\Natron\bin\Natron.exe.

**Effects and checks**  
A different installation path causes startup failure. Verify Smart Read and Smart Write appear in that Natron instance. This launcher does not permanently install plugins.

## [render_worker_v2.bat](../../tools/render_worker_v2.bat)

`tools/render_worker_v2.bat` · BAT

Start the company Render Worker V2 from source.

**How it works**  
Prefers the worker .venv, then py -3 or python. Requires Python 3.11+ with Tkinter, sets the worker source path and launches apps.worker_v2_launcher.

**Effects and checks**  
An update can restart the worker and start listening with Override Local Changes checked. Use dedicated checkouts. The worker can discard local edits, commits and untracked files without backup.

## [run_manager_v2.bat](../../tools/run_manager_v2.bat)

`tools/run_manager_v2.bat` · BAT

Open the company Render Manager V2.

**How it works**  
Uses the manager .venv, py -3 or python with Python 3.11+ and Tkinter. Runs render_v2\manager\tools\manager_v2_company.py from the manager directory with supplied arguments.

**Effects and checks**  
Check startup errors in the console or manager logs. Verify project, job and version before stopping, requeuing or rendering again.

## [shot_manager.bat](../../tools/shot_manager.bat)

`tools/shot_manager.bat` · BAT

Open desktop Shot Manager for sequence metadata and Resolve comparisons.

**How it works**  
Sets PYTHONPATH to repository src and launches show_manager.shot_manager_core with py -3. Choose the show, one sequence and its canonical export before importing FCP 7 XML.

**Effects and checks**  
XML proposals replace _updated.json. Manual order and activity tools can write the original manifest immediately. Unreal and ftrack updates are separate.

## [show_manager.bat](../../tools/show_manager.bat)

`tools/show_manager.bat` · BAT

Open desktop Show Manager for the shared show directory tree.

**How it works**  
Starts apps.show_manager_app via py -3 with the local src path. Select the Dropbox root and enter a show name. Check the preview before creating folders.

**Effects and checks**  
Create writes folders and a show manifest. Validate checks the expected structure. Use Shot Manager for shot order, activity and edit comparison.

## [UpdateQuickWidgetTools.bat](../../tools/UpdateQuickWidgetTools.bat)

`tools/UpdateQuickWidgetTools.bat` · BAT

Review or install Quick Widget Tools in an Unreal project.

**How it works**  
Passes -ProjectFile and -Hero Auto, 5.8 or 5.9 to the updater under src. Auto matches the project. -ValidateSource checks source without installation.

**Effects and checks**  
INSTALL backs up and replaces the plugin, then commits and pushes. Check the selected project, engine and repository first. Use -Help to inspect options.

## [github_activity_estimator.py](../../tools/github_activity_estimator.py)

`tools/github_activity_estimator.py` · Python

Estimate GitHub-visible activity by local date.

**How it works**  
Searches commits by organization, author and optional email aliases, deduplicates commits and groups times by timezone. Uses a weekday start and weekend session rules.

**Effects and checks**  
Prints estimates and can write --csv. Default-branch history omits uncommitted work. Commit timestamps cannot establish hours worked or artist availability.

**Source symbols**  
[`Commit`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L38) · [`parse_date`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L44) · [`parse_clock`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L51) · [`git_credential_token`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L61) · [`github_json`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L86) · [`search_commits`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L110) · [`merge_commits`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L171) · [`activity_minutes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/github_activity_estimator.py#L177)

## [create_worker_v2_smoke_fixture.py](../../tools/unreal/create_worker_v2_smoke_fixture.py)

`tools/unreal/create_worker_v2_smoke_fixture.py` · Python

Create a three-frame Unreal worker test fixture.

**How it works**  
The Unreal Python commandlet requires RENDER_WORKER_V2_VALIDATION_ROOT, a validation marker and the exact runtime-smoke project. It builds a lit cube, camera, 24 fps sequence and graph.

**Effects and checks**  
Saves isolated map, sequence and graph assets plus job/job.json. No production callbacks are configured. Use a disposable checkout only.

**Source symbols**  
[`create_fixture`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/unreal/create_worker_v2_smoke_fixture.py#L19)

## [run_worker_v2_smoke.py](../../tools/unreal/run_worker_v2_smoke.py)

`tools/unreal/run_worker_v2_smoke.py` · Python

Validate then render the isolated worker smoke job.

**How it works**  
Checks --root, marker, project, asset prefix and output path before launching Unreal. This copy imports unreal_runner from the repository’s root src tree despite the V2 name.

**Effects and checks**  
Refuses an existing output folder. Inspect smoke-result.json for three EXRs with valid headers and the launcher result. This does not test hosted queue claiming.

**Source symbols**  
[`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/unreal/run_worker_v2_smoke.py#L22)
