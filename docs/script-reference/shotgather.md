# ShotGather

[All scripts](README.md) · 15 files · Static review at `35d50d4` · 21 December 2026

## [ShotGather.bat](../../tools/ShotGather/ShotGather.bat)

`tools/ShotGather/ShotGather.bat` · BAT

Start portable ShotGather on Windows.

**How it works**  
Double-click inside the complete ShotGather folder. The launcher requires runtime\pythonw.exe and opens launch_shotgather.py with that folder as its working directory.

**Effects and checks**  
A missing runtime stops startup. The launcher returns before the window finishes. Check ShotGather.log for startup failures and Details for actual copy results.

## [launch_shotgather.py](../../tools/ShotGather/launch_shotgather.py)

`tools/ShotGather/launch_shotgather.py` · Python

Choose ShotGather’s GUI, diagnostics, scan or copy mode.

**How it works**  
With runtime\python.exe, use --diagnose for Qt versions or --preview with --root and --show for a JSON scan. --gather copies active media. --bypass-all-shots ignores manifest activity and order.

**Effects and checks**  
A partial or empty CLI gather returns 3. GUI state and rotating logs live under %LOCALAPPDATA%\DefectTools\ShotGather unless SHOTGATHER_DATA_DIR overrides it.

**Source symbols**  
[`data_directory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/launch_shotgather.py#L18) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/launch_shotgather.py#L25)

## [__init__.py](../../tools/ShotGather/shotgather/__init__.py)

`tools/ShotGather/shotgather/__init__.py` · Python

Identify ShotGather’s Python application package.

**How it works**  
The initializer declares the package version and documents the manifest-based gathering purpose. The separate launcher selects GUI or CLI actions.

**Effects and checks**  
Importing this marker does not scan shows, copy media or connect to ftrack.

## [app.py](../../tools/ShotGather/shotgather/app.py)

`tools/ShotGather/shotgather/app.py` · Python

Run the ShotGather desktop workflow.

**How it works**  
MainWindow loads manifest rows, defers media inspection until Scan renders or Gather, and runs long operations in a Qt worker. Preview Publish to Ftrack or Create Dailys after an eligible MP4 gather.

**Effects and checks**  
Filters affect the displayed rows. Gather covers the show. Review Details and the confirmation counts before any ftrack writes.

**Source symbols**  
[`Worker`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/app.py#L50) · [`NumberItem`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/app.py#L72) · [`MainWindow`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/app.py#L77) · [`run`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/app.py#L684)

## [core.py](../../tools/ShotGather/shotgather/core.py)

`tools/ShotGather/shotgather/core.py` · Python

Plan and copy beauty movies without opening Unreal.

**How it works**  
load_show validates canonical manifests and full IDs. scan_renders selects the newest matching beauty file by modification time directly under each shot’s _output. Bypass ignores manifests, uses MP4 and still excludes ZZZ.

**Effects and checks**  
gather copies into dated sequences/_output folders. Normal copies receive order prefixes. Check missing files, collisions and optional reports. Cancel retains completed copies.

**Source symbols**  
[`excluded_sequence`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L20) · [`ManifestError`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L26) · [`Shot`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L35) · [`ShowManifest`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L49) · [`GatherEntry`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L62) · [`GatherPlan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L71) · [`CopiedFile`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L97) · [`GatherIssue`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/core.py#L105)

## [ftrack_backend.py](../../tools/ShotGather/shotgather/ftrack_backend.py)

`tools/ShotGather/shotgather/ftrack_backend.py` · Python

Publish ShotGather Nightlies and build fixed ftrack reviews.

**How it works**  
execute resolves project, sequence, Shot, Nightly task and Version, then rechecks the preview before writing. Missing sequences and omitted Shots are skipped. Eligible missing Shots and tasks can be created.

**Effects and checks**  
Publish can update Shot order unless bypassed. Create Dailys writes Version order for a fixed review. Earlier commits survive errors. Inspect the same gather before retrying.

**Source symbols**  
[`Entry`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_backend.py#L80) · [`execute`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_backend.py#L280)

## [ftrack_bridge.py](../../tools/ShotGather/shotgather/ftrack_bridge.py)

`tools/ShotGather/shotgather/ftrack_bridge.py` · Python

Connect ShotGather to the current user’s ftrack MCP environment.

**How it works**  
The bridge locates the configured installation and starts a separate worker. It exchanges structured requests, progress, cancellation and sanitized errors over pipes.

**Effects and checks**  
Publishing needs a working local ftrack profile. Cancellation can leave completed records intact. Check results before retrying and keep connection details private.

**Source symbols**  
[`run`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_bridge.py#L173)

## [ftrack_media.py](../../tools/ShotGather/shotgather/ftrack_media.py)

`tools/ShotGather/shotgather/ftrack_media.py` · Python

Prepare and verify a browser-reviewable Nightly MP4.

**How it works**  
FFprobe checks H.264, 8-bit 4:2:0, timing and dimensions. FFmpeg produces a thumbnail. publish verifies the Shot, task, asset and existing media before upload.

**Effects and checks**  
Creates or resumes a Version, uploads the review component and thumbnail, then verifies the published record. Conflicting media stops the write. Use a new gather for a changed movie.

**Source symbols**  
[`check_tools`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_media.py#L19) · [`probe`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_media.py#L58) · [`verified`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_media.py#L98) · [`publish`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_media.py#L139)

## [ftrack_order.py](../../tools/ShotGather/shotgather/ftrack_order.py)

`tools/ShotGather/shotgather/ftrack_order.py` · Python

Expose numeric Shot Order Number on ftrack Versions.

**How it works**  
plan resolves the applicable numeric attribute and chooses manifest order or existing Shot order in bypass. save applies and reads back changes for reviewed Versions.

**Effects and checks**  
First setup may create a project Version attribute and needs configuration rights. Sort Versions by Shot Order Number ascending. Missing values are never invented as zero.

**Source symbols**  
[`OrderPlan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_order.py#L33) · [`plan`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_order.py#L55) · [`save`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_order.py#L97)

## [ftrack_publish.py](../../tools/ShotGather/shotgather/ftrack_publish.py)

`tools/ShotGather/shotgather/ftrack_publish.py` · Python

Convert a successful MP4 copy receipt into an ftrack request.

**How it works**  
request_for checks each copied path, size and unique Shot identity against the output folder. It excludes ZZZ, records modification times and omits order when bypassing manifests.

**Effects and checks**  
Rejects canceled, empty, MOV or invalid batches. run passes the request to the bridge. Files added manually to the folder do not become publish candidates.

**Source symbols**  
[`request_for`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_publish.py#L8) · [`run`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/shotgather/ftrack_publish.py#L45)

## [test_app_deferred_scan.py](../../tools/ShotGather/tests/test_app_deferred_scan.py)

`tools/ShotGather/tests/test_app_deferred_scan.py` · Test

Check that ShotGather defers expensive render scans.

**How it works**  
Qt fixtures switch shows, formats, bypass and roots, then simulate explicit scans, cancellation and gathering after activity changes.

**Effects and checks**  
Validates visible inventory, readiness resets and fresh copy choices. Use an isolated test directory. These cases do not measure shared-drive performance.

**Source symbols**  
[`DeferredScanGuiTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_app_deferred_scan.py#L37)

## [test_core.py](../../tools/ShotGather/tests/test_core.py)

`tools/ShotGather/tests/test_core.py` · Test

Check manifest validation and filesystem copy rules.

**How it works**  
Generated fixtures exercise full IDs, relocated roots, active flags, malformed proposals, latest file selection, bypass, collisions and canceled or failed copies.

**Effects and checks**  
Checks copied names, results and cleanup in test folders. A pass cannot establish availability of actual Dropbox media.

**Source symbols**  
[`ShotGatherCoreTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_core.py#L25)

## [test_ftrack_backend.py](../../tools/ShotGather/tests/test_ftrack_backend.py)

`tools/ShotGather/tests/test_ftrack_backend.py` · Test

Exercise Nightly publication against a simulated ftrack session.

**How it works**  
FakeSession and fake media uploads cover preflight, omission, ZZZ exclusion, retry, partial publication and list reuse.

**Effects and checks**  
Checks intended records and membership without connecting to production. Live permissions and playback still require separate checks.

**Source symbols**  
[`entity`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_backend.py#L12) · [`Schema`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_backend.py#L16) · [`Results`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_backend.py#L24) · [`FakeSession`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_backend.py#L33) · [`fake_upload`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_backend.py#L95) · [`NightlyTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_backend.py#L106)

## [test_ftrack_integration.py](../../tools/ShotGather/tests/test_ftrack_integration.py)

`tools/ShotGather/tests/test_ftrack_integration.py` · Test

Check ShotGather’s Qt, worker and media integration boundaries.

**How it works**  
Local tests simulate cancellation, message sanitization, conflicting uploads, probe results, retries and button confirmation without network access.

**Effects and checks**  
Catches unsafe retries and controls enabled for invalid gathers. It cannot confirm production authentication or server availability.

**Source symbols**  
[`BridgeTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_integration.py#L24) · [`Version`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_integration.py#L67) · [`MediaTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_integration.py#L80) · [`ControlsTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_integration.py#L181)

## [test_ftrack_order.py](../../tools/ShotGather/tests/test_ftrack_order.py)

`tools/ShotGather/tests/test_ftrack_order.py` · Test

Verify numeric review order independently of live ftrack.

**How it works**  
Simulated attribute configurations cover project precedence, missing values, bypass behavior, preview drift and retries that repair this gather’s Versions.

**Effects and checks**  
Tests rejection of incompatible fields and failed readback. Real account rights to create a Version attribute remain a separate requirement.

**Source symbols**  
[`version_configuration`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_order.py#L12) · [`DailiesOrderTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_order.py#L18) · [`OrderConfigurationTests`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/tests/test_ftrack_order.py#L143)
