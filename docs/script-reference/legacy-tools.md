# Legacy tools

[All scripts](README.md) · 5 files · Static review at `35d50d4` · 21 December 2026

## [create_test_render_job.bat](../../tools/legacy/create_test_render_job.bat)

`tools/legacy/create_test_render_job.bat` · BAT

Submit a synthetic job to the legacy filesystem queue.

**How it works**  
Passes the farm root and optional shot, version, priority and frame limits to render_farm.test_job via py -3.

**Effects and checks**  
The test job becomes claimable by listeners. Use an isolated queue and verify its pending folder. This shortcut does not exercise V2 dispatch.

## [farm_render_manager.bat](../../tools/legacy/farm_render_manager.bat)

`tools/legacy/farm_render_manager.bat` · BAT

Start the legacy Farm Render Manager.

**How it works**  
Adds root src to PYTHONPATH and invokes portable_pipe_tools.apps.farm_render_manager_app with the supplied arguments.

**Effects and checks**  
Opens the original queue and worker controls, including actions that change jobs. For the company V2 queue use tools\run_manager_v2.bat.

## [hello_world.bat](../../tools/legacy/hello_world.bat)

`tools/legacy/hello_world.bat` · BAT

Check the legacy Python GUI launcher.

**How it works**  
Sets the local package path and launches portable_pipe_tools.apps.hello_world with py -3.

**Effects and checks**  
The expected result is a small Tk window with Hello World and OK. This checks Python and Tk imports only. It cannot verify farm connectivity or Unreal.

## [render_worker_gui.bat](../../tools/legacy/render_worker_gui.bat)

`tools/legacy/render_worker_gui.bat` · BAT

Open the original worker GUI with Git discovery.

**How it works**  
Adds common Git locations to PATH, sets the checkout root, then launches apps.render_worker_app. Exit code 75 loops back to start a fresh process.

**Effects and checks**  
The window can listen, claim and process legacy jobs. Check Git and local project settings. Use tools\render_worker_v2.bat for V2 work.

## [render_worker.bat](../../tools/legacy/render_worker.bat)

`tools/legacy/render_worker.bat` · BAT

Run a single legacy filesystem worker operation.

**How it works**  
Forwards a farm root and options to render_farm.worker. --init-only prepares folders. Ordinary execution claims one job and simulates success unless --render-with-unreal is supplied.

**Effects and checks**  
Simulation changes queue status. Use an isolated test root. Check the terminal job record and actual output before reporting a render.
