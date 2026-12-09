# Render Farm V2 in Defect Tools

Both apps now live in this Git repository: `manager/` contains Manager V2 and
the V2 dispatcher; `worker/` contains Worker V2 Python source and resources.
Each keeps its own Python source root and settings directory. Use the launchers
so `portable_pipe_tools` resolves to the intended version. The original V1
source and launchers at the repository root remain available.

## Launch from the Defect Tools root

- `tools/run_manager_v2.bat`: Manager V2 GUI (root launcher remains an alias).
- `run_worker_v2.bat`: Worker V2 GUI with registered local rendering.
- `tools/render_worker_v2.bat`: primary Worker V2 launcher; runs Python source directly.
- `run_v2_backend.bat`: isolated local V2 dispatcher on port 8795.

Python 3.11 or newer with Tk is required for the source GUIs. Install Node.js for
the backend; its root launcher runs `npm ci` when dependencies are missing.
Migrations apply only to the local V2 database. Stop any other local V2
dispatcher using port 8795 before starting it.

Manager V2 ships with `manager/company-manager.json` for the hosted company V2
service, so a fresh checkout needs no credential setup. An explicit
`--profile PATH` takes precedence, followed by an existing per-user profile at
`%LOCALAPPDATA%/DefectStudio/RenderFarmV2/company-manager.json`, then the bundled
profile. Anyone with the checkout can use its V2 manager credentials. The worker
credential remains separate. See `tools/RenderManagerV2_README.txt` at the
repository root for installation
and read-only startup diagnostics. Startup errors remain visible in the console
and are logged under `%LOCALAPPDATA%/DefectStudio/RenderFarmManagerV2/logs`.

Configure the Dropbox root in each GUI. Exact immediate show folder names with
a `renderFarm` child supply the project list. Register the worker's local Unreal
project path manually; project downloads stay off by default.

In the company Manager's **Workers** view, right-click a red/stale worker and
choose **Remove Stale Worker** to clear its entry from the shared list. The
service refuses removal if it has checked in since the last refresh or still
owns a live render lease. Jobs, history, blacklists, and render outputs are
preserved. A removed worker reappears automatically if it checks in again.

In the **Jobs** view, right-click one completed Unreal job and choose
**Render Again as Next Version...**. The Manager checks the selected Dropbox
repository for that render's version folders and MP4 files, includes versions
already submitted to V2, and previews the next version. Confirm to queue a new
job with the original render settings. Its EXR/MP4 names advance together; the
completed job stays in history and the worker updates the project to latest as
usual. The hosted service reserves the version atomically, so concurrent
submissions can move the final version above the preview. An unavailable output
folder stops submission rather than assuming it is empty. No local Unreal
Editor is needed. Restart the Manager after updating its Python source.
Workers also need the accompanying source update, which their normal idle
auto-update installs. It refreshes rerender frame-count validation from the
latest sequence so a changed shot duration does not falsely fail EXR completion.

Select two or more jobs in the **Jobs** view, right-click any highlighted row,
and choose **Group Render Jobs**. Enter a folder name and press Enter or OK.
The shared folder starts collapsed; its triangle expands or collapses the jobs.
Names and membership are shared across Managers, while each computer remembers
its own expanded folders. Refresh picks up changes made in another Manager.
Right-click a folder to **Rename Group...** or **Ungroup Render Jobs**; selected
jobs can also **Remove from Group**. These actions preserve the render jobs.
Render controls act on selected visible jobs, never a folder's hidden contents;
Ctrl+A includes the jobs in expanded folders and skips collapsed folders.

Right-click a folder and choose **Render Group Again as Next Version** to
repeat every job in that group, including members hidden by a project filter.
All members must be completed Unreal jobs with accessible Dropbox output
folders; the Manager checks every job before offering one batch confirmation.
Each accepted next-version job replaces its old job record inside the same
group atomically. The original Dropbox renders are preserved. If part of a
batch fails, accepted replacements stay queued and unsuccessful originals stay
in the group. Retry uses the same request identities to avoid duplicate jobs;
the same Manager session can resume a partially submitted batch from the group
menu. Wait for submission to finish before closing the Manager.

The toolbar always shows **Jobs**, **Schedule**, and **Workers**; each button
opens its named view. To repeat a group on a schedule, right-click its folder
and choose **Send Group to Scheduled Rendering**. The **Schedule** button opens
the shared schedule list. Each scheduled group has a folder triangle to show
or hide all its shots and their current statuses. Groups start collapsed each
time you enter Schedule, and refresh preserves their expansion while you stay
on that page. Selecting a shot keeps its parent group's schedule and history
available. Enrollment creates an inactive draft. Select the
group, enter a 24-hour **HH:MM**, select weekdays, then **Submit** to activate.
All schedule clocks and history use **Pacific local time (America/Los_Angeles)**,
automatically switching between **PST (UTC-8)** and **PDT (UTC-7)**. A chosen
22:30 remains 22:30 on the local clock all year. **Pause** stops future submissions;
**Remove** removes the recurrence
without deleting the group or its render jobs.

The hosted dispatcher checks schedules every minute. At least one updated,
listening Worker with all required registered projects and accessible Dropbox
outputs must be available; the Manager can be closed. The scheduling companion
runs independently of a Worker's current GPU render. It scans current versions
and queues next-version replacements inside the same group. Workers continue
to update project content to latest before rendering. Scheduling time is the
submission time; render start depends on available Workers.

Each group runs at most once per scheduled Pacific calendar date. When the
spring clock skips a scheduled hour, that occurrence shifts forward by the
clock gap (02:30 becomes 03:30). When the fall clock repeats an hour, the first
occurrence is used and the group is not submitted twice. Busy, failed, empty or
unsupported groups are skipped. Unstarted occurrences older than two hours are
skipped instead of building an offline backlog. Plans and accepted replacements
are saved centrally so interrupted submissions can resume on another eligible
Worker. Existing Dropbox output files are preserved. The bottom Schedule panel
shows submission dates, actual completed-render dates, per-run counts and errors.
**Last rendered** is recorded only when every shot in that run completes.
Update the complete Defect Tools checkout and restart Manager/Worker after
installing this feature; see [Worker scheduling](worker/docs/scheduled-rendering.md).

V1 production resources and credentials are not shared with V2. Machine settings,
local databases, virtual environments, build outputs, and downloaded projects
were not imported. Reconfigure preferences for these new app locations.

## Checks and distribution

Run `test_render_v2.bat --no-pause` for both Python suites. API checks run with
`npm run check` from `manager/cloudflare/defect-farm-api` after `npm ci`.
Worker V2 is distributed as Python source with `tools/render_worker_v2.bat`.
Install Python 3.11+ with Tcl/Tk on each worker; no pip dependencies are required.
Keep the Defect Tools directory structure intact when copying or updating it.
The company worker-only connection ships in `worker/worker_company_connection.json`;
operators do not provision credentials. The EXE and PyInstaller build scripts
were retired on September 21. Settings and logs retain the former EXE's location:
`%LOCALAPPDATA%/DefectStudio/RenderWorkerV2`. Machine configuration, temporary
validation files, and old build outputs remain ignored.

**Latest worker milestone:** [Registered queue claiming](worker/docs/registered-queue-claiming.md)
connects Start Worker to eligible jobs in the separate hosted V2 SQL service.
There is no filesystem-claim fallback. Bishop ZZZ_000_0850 passed the full hosted
submission/claim/render/completion path with the packaged EXE on September 17;
see [acceptance evidence](worker/docs/hosted-bishop-acceptance-20260917.md).

Consolidation validation: 320 manager tests and 175 worker tests passed through
the combined root launcher. The copied V2 dispatcher's type checks also passed.

## Import record

Imported committed sources from Manager `782283a` and Worker `8893bc0` on
September 10, 2026. The old local repositories at `F:/RenderFarmManager` and
`F:/RenderWorker` remain historical copies; continue development here.
The manager copy omits unrelated diagnostic snapshots and old installation
artifacts. Historical documents mentioning separate repositories are superseded
by this file. There are no nested Git repositories or submodules. Both apps
travel with the normal Defect Tools push.
