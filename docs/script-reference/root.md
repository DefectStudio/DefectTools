# Root

[All scripts](README.md) · 7 files · Static review at `35d50d4` · 21 December 2026

## [configure_cloud_dispatcher.bat](../../configure_cloud_dispatcher.bat)

`configure_cloud_dispatcher.bat` · BAT

Open the original farm’s Cloud Dispatcher account setup.

**How it works**  
Sets PYTHONPATH to root src and launches cloud_dispatcher_setup_app via py -3. The window verifies the selected role against the specified service.

**Effects and checks**  
Verify and Save stores that role locally. Use this for the original dispatcher only. Current V2 manager and worker use their own connection profiles.

## [install_defect_tools.bat](../../install_defect_tools.bat)

`install_defect_tools.bat` · BAT

Install or update a Windows DefectTools checkout.

**How it works**  
Runs a temporary installer, uses WinGet for Python Manager and Git, installs Python 3.12, configures Git LFS, then clones main or updates a clean checkout.

**Effects and checks**  
Can change origin, switch to main and pull large files. Check the final import test and branch status. Its closing examples point to legacy worker and manager launchers.

## [run_manager_v2.bat](../../run_manager_v2.bat)

`run_manager_v2.bat` · BAT

Forward the repository-root Manager V2 shortcut.

**How it works**  
Calls tools\run_manager_v2.bat with the original command-line arguments. That launcher selects Python, sets the V2 source path and opens the company manager.

**Effects and checks**  
Verify that the V2 manager opens against the intended project. Diagnose startup and interpreter errors in the tools launcher.

## [run_v2_backend.bat](../../run_v2_backend.bat)

`run_v2_backend.bat` · BAT

Start the developer’s local V2 dispatcher.

**How it works**  
Checks the V2 manager API folder for Wrangler and runs npm ci when missing. Delegates to render_v2\manager\run_v2_backend.bat for local migrations and startup.

**Effects and checks**  
Writes dependencies and local database state, then serves the development backend locally. Keep this separate from the hosted company queue.

## [run_worker_v2.bat](../../run_worker_v2.bat)

`run_worker_v2.bat` · BAT

Forward the repository-root Worker V2 shortcut.

**How it works**  
Calls tools\render_worker_v2.bat with all arguments. The tools launcher chooses the worker interpreter and handles restart requests.

**Effects and checks**  
An update can restart the worker and start listening with Override Local Changes checked. Use dedicated checkouts. The worker can discard local edits, commits and untracked files without backup.

## [test_render_v2.bat](../../test_render_v2.bat)

`test_render_v2.bat` · BAT

Run both V2 Python test suites from the repository root.

**How it works**  
Sets the manager source path, discovers its unittest cases, then calls the worker test wrapper with --no-pause. The outer wrapper accepts --no-pause too.

**Effects and checks**  
Returns failure if either suite fails. Review both summaries separately. These tests do not establish that a real render completed on the hosted farm.

## [launch_shot_manager.py](../../launch_shot_manager.py)

`launch_shot_manager.py` · Python

Start the original Shot Manager GUI from an importable Python environment.

**How it works**  
Imports main from portable_pipe_tools.show_manager.shot_manager_core and calls it immediately, even on import. Unlike tools\shot_manager.bat, it does not set the source path.

**Effects and checks**  
Use an installed package or matching src path. The window can change manifests, so avoid importing this file for inspection.
