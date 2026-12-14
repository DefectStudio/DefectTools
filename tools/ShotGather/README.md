# ShotGather

Standalone Windows tool for gathering a show's active beauty MP4 or MOV renders, using the sequence JSON manifests exported by QuickWidgetTools.

## Start

Double-click **ShotGather.bat**. The entire folder is portable: copy **ShotGather**, including `runtime`, to another Windows x64 computer. Python, Qt and their native dependencies are included. Local gathering works offline with the included runtime. Publishing requires an ftrack connection.

Windows 10 version 1809 or newer / Windows 11, x64. See `runtime/runtime_provenance.json` and `runtime/licenses/THIRD_PARTY_NOTICES.txt` for the bundled versions, upstream sources and licenses.

## Use

1. Choose the **defect Dropbox root** on that computer, for example `K:\Defect Dropbox\defect`, and click **Find shows**.
2. Select a **show** and **MP4** or **MOV**. The shot list appears after reading its sequence manifests. Render folders are not inspected at startup.
3. Review the ordered shot list. Media status and the ready count say **Not scanned** until you click **Scan renders** or **Gather**. **Show inactive**, the sequence selector and the search box filter the table; they do not change which shots Gather Show includes.
4. Optionally click **Scan renders** to check the loaded shots' latest files and missing outputs. The shot list stays visible while this runs. **Reload manifests** refreshes shot data without scanning renders.
5. Click **Gather Show MOV/MP4** when ready. Gathering can be started without a prior scan; it reloads the manifests, scans and copies, so active status/order changes since loading the list are respected.

Changing the show, render format or bypass mode does not trigger a render scan. Changing format clears previous file-readiness results to **Not scanned**. In bypass mode, loading discovers shot-folder names only; `_output` folders are checked only by **Scan renders** or **Gather**.

**Write gather report** is off by default. Enable the small checkbox at the bottom only when you want a `_ShotGather_report*.json` in the output folder. This choice is not remembered across launches.

The root and selected show/format are remembered per computer under `%LOCALAPPDATA%\DefectTools\ShotGather`. Nothing is saved into the application folder or back to the source manifests.

## Input and behavior

Shows are folders under the selected root with a `sequences` directory. For each sequence, the tool reads only the canonical file, for example:

```text
<root>\pvplaunch\sequences\EVO\evo_sequence_shots_manifest.json
<root>\pvplaunch\sequences\POD\pod_sequence_shots_manifest.json
<root>\pvplaunch\sequences\PVP\pvp_sequence_shots_manifest.json
<root>\pvplaunch\sequences\TOR\tor_sequence_shots_manifest.json
```

It uses `shots[].shot_name`, `order` and `is_active` (`is_active_value` is supported for legacy files). Full shot names are kept intact: `PVP_000_0050` and `PVP_001_0050` are distinct shots and folders. Malformed manifests, duplicate IDs and conflicting active fields are reported rather than guessed. `_updated.json` import proposals are not live inputs. The `ZZZ` development sequence is excluded, matching the widget.

All source paths are rebuilt from the selected root. Absolute paths recorded by another workstation in a manifest are ignored.

Gathering follows `GatherhShowMP4Button` / `gather_show_active_beauty_mp4s.run`:

- Includes only manifest-active shots across the whole show, globally sorted by order, sequence and full shot identity.
- Looks directly in `<show>\sequences\<SEQ>\<FULL_SHOT_NAME>\lite\unreal\_output`.
- Chooses the **newest modification time** among files containing `beauty` and matching the selected extension. This is not highest-version selection, Hero flag selection, conversion or trimming. The widget itself defaults to MP4; this tool also exposes the helper's MOV option.
- Copies into `<show>\sequences\_output\YYYYMMDD_HHMM_heroMP4s` or `_heroMOVs`.
- Prefixes media with its manifest order, for example `2000_PVP_020_0050_beauty_v003.mp4`. Padding has a three-digit minimum and does not truncate larger numbers.
- Preserves file metadata and never overwrites existing gathered media. Same-minute repeats get unique alternate filenames, matching the widget's collision naming.
- Shows missing outputs and copy errors in Details, then opens the output folder when at least one file was copied. A JSON report is written only if **Write gather report** is checked.

Cancel keeps completed copies and removes the current partial copy. Source renders and manifests are never changed.

## Bypass and Gather All Shots

The small **Bypass and Gather All Shots** checkbox is at the bottom and starts **off** every launch. When checked:

- No manifests are read, even if they are missing, malformed or stale. Active status and shot-order values are ignored.
- **ZZZ is always excluded** for every user in both modes, including the CLI, Nightly publishing and Dailies. All other valid shot folders are included. Full names such as `PVP_000_0050` and `PVP_001_0050` stay distinct.
- It takes the newest beauty **MP4** by modification time directly from each shot's `lite\unreal\_output` folder. It never searches `_latestmp4` or other subfolders. The format selector is fixed to MP4 in this mode.
- Files keep their **original filenames**, with no order prefix. For example, `EVO_000_0010_beauty_v029.mp4` is copied with that exact name.
- A fresh output folder is used for every bypass gather, including repeated gathers within the same minute. If two source shots use an identical filename in one gather, the conflicting copy is skipped and shown in Details; existing files are never overwritten or renamed.

Uncheck bypass to return to manifest order and active-status gathering. The last normal MP4/MOV selection is restored. Neither bypass nor report opt-in is saved as a default.

## Nightly publishing and Dailies

1. Gather the show as **MP4**. Leave bypass off to use the active manifest shots and their Shot Order Numbers.
2. Select **Publish to Ftrack**. Check the account, show and counts, then confirm. Only successfully copied MP4s from this gather are eligible. You can retry in the same window after a partial upload.
3. Select **Create Dailys**. Confirm the number of verified versions and any exclusions. The resulting version list is under **Lists > Dailies > Nightly Review - YYYYMMDD - HHMM**. The timestamp comes from the gather folder. A numbered bypass folder gets its own numbered list.

Each user needs the Defect ftrack MCP configured in their Windows profile, saved credentials and publish permissions. Put FFmpeg and FFprobe on PATH for new uploads. Use H.264 8-bit 4:2:0 MP4s. The tool uses the MCP server's session function in its Python environment. It does not require an open ftrack browser tab. Gathering still works without an ftrack setup. The review action creates an internal version list and sends no invitations.

The active project must match the show folder by name or full name, and the sequence must exist under **Sequences**. Missing sequences are reported and skipped. Ambiguous destinations stop the preview. Missing shots start as **Not Started**. Missing **Nightly** tasks use **Rendering** and **WIP**. The new version is a **Render** named **Nightly** linked to that task. Omitted shots are excluded. Manifest gathers update the project's numeric **Shot Order Number** field (`shot_order`). Bypass gathers leave shot order unchanged.

A retry matches the shot, Nightly task, gather folder and filename. A different gather makes a new version. Reviews use only verified Nightly uploads from this gather. Rerunning the same review can add recovered uploads and repair its version order values without uploading the media again or creating duplicate versions. A list containing unrelated versions is left alone. Use the list for meeting notes on these exact versions.

**Create Dailys** also maintains a numeric **Shot Order Number** field (`shot_order`) on the versions included in the list. It uses the gathered manifest order. In bypass mode, it uses the shot's existing ftrack order without changing the shot; if no order is available, it leaves the version's existing value unchanged. The preview describes the field setup and order updates before you confirm.

The first confirmed review for a project can create this project-specific version field, with the same read and write roles as the shot's order field. An account permitted to configure custom attributes may be needed for this first setup. Existing compatible numeric version fields are reused.

ftrack's selected **Versions view** controls the displayed order; the list stores membership rather than a fixed playback or spreadsheet order. To use shot order:

1. Refresh the ftrack page after the version field is first added.
2. Open **gear > Sort > Version > Shot Order Number** and leave **Reverse** unchecked for ascending numeric order.
3. Open the view dropdown (shown as **Default** in the standard view), select **Save as**, and save a view such as **Nightly Shot Order**.
4. Use that saved view for subsequent Nightly lists. Creating a list does not switch the selected view or overwrite its sorting.

## Diagnostics and testing

Commands use the included interpreter from this folder:

```bat
runtime\python.exe -B launch_shotgather.py --diagnose
runtime\python.exe -B launch_shotgather.py --preview --root "K:\Defect Dropbox\defect" --show pvplaunch --format mp4
runtime\python.exe -B launch_shotgather.py --preview --root "K:\Defect Dropbox\defect" --show pvplaunch --bypass-all-shots
runtime\python.exe -B -m unittest discover -s tests -v
```

`--preview` is read-only. `--gather` with the same root/show/format arguments performs the copy without opening the GUI. A partial/missing-media CLI gather returns exit code 3.

Add `--bypass-all-shots` to ignore manifests and preserve MP4 filenames. Add `--write-report` only when a JSON report is wanted; it defaults off in both modes.

For isolated testing, set `SHOTGATHER_DATA_DIR` to a separate settings/log directory and `TEMP`/`TMP` to your scratch directory. GUI logs are in `ShotGather.log` under the data directory. The bundled runtime runs in isolated mode and does not use `PYTHONPATH` or system site packages.
