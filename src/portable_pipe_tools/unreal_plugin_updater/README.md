# Update Quick Widget Tools

1. Close Unreal for the target project. Double-click `tools/UpdateQuickWidgetTools.bat`.
2. Use **Browse** to select the target `.uproject`, or paste a file path or a folder containing one project.
3. Check **Hero source** and the source folder shown in the window. **Auto** reads the target's `EngineAssociation` and selects the matching package.
4. Click **INSTALL** when ready to back up, replace, commit and push the plugin.

| Hero source | Project in this checkout | Plugin folder |
| --- | --- | --- |
| UE 5.8 | `Unreal/DefectToolsDev/DefectToolsDev.uproject` | `Unreal/DefectToolsDev/Plugins/QuickWidgetTools` |
| UE 5.9 | `Unreal/DefectToolsDev59/defecttoolsdev.uproject` | `Unreal/DefectToolsDev59/Plugins/QuickWidgetTools` |

You can select either hero manually. A known version mismatch stops the update. For a custom engine ID or missing association, verify binary compatibility first and select the matching hero manually. The updater compares major and minor versions, including the hero project and plugin descriptors. It cannot verify the target installation's exact Build ID. If a fast-forward changes the detected engine, check the new version and retry.

The updater, launcher, and developer checks live in `src/portable_pipe_tools/unreal_plugin_updater`. The existing `tools/UpdateQuickWidgetTools.bat` is a shortcut to this folder; either launcher works from any working directory. Keep the full DefectTools checkout together. The checkout can be on any drive and its path may contain spaces.

Both heroes are local to this checkout and include their packaged binaries. Sync the DefectTools checkout and download Git LFS files before installing a newer version. The updater uses the chosen folder as it exists on disk. It does not fetch or compile a hero.

## Launcher options

Use `-Hero Auto`, `-Hero 5.8`, or `-Hero 5.9` to preselect the dropdown. The window still waits for **INSTALL**. For a read-only source check, use `-ValidateSource` with a hero or a target. With neither argument, the original target-free check verifies UE 5.8.

```bat
tools\UpdateQuickWidgetTools.bat -Hero 5.9
tools\UpdateQuickWidgetTools.bat -ValidateSource -ProjectFile "D:\UnrealProjects\mousenite\mousenite.uproject"
tools\UpdateQuickWidgetTools.bat -ValidateSource -Hero 5.8
```

The existing `-SourcePlugin` override fixes the source to a custom folder and disables the picker. Use it separately from manual hero selection.

## Installation and recovery

The selected project can be on any drive. Its destination is the ordinary `Plugins/QuickWidgetTools` folder beside the selected `.uproject`, as in ChristmasFuneral, Spectrum, and IronWidow. The tool backs up the previous plugin, replaces it with the local source, and commits only the plugin update and any required plugin-specific Git attributes. It uploads Git LFS files and pushes to the selected project's current branch/upstream. **Green Done means the copied files and remote commit were verified.** An already-current installation verifies the remote without making another commit.

Requirements: Windows PowerShell 5.1, Git for Windows and Git LFS available on PATH, a configured Git identity and upstream branch, working remote credentials, and writable Windows local application data. No new folder addresses or environment variables need to be configured. The packaged plugin must support the destination project's Unreal engine version/build. This tool copies the package; it does not compile it or change engine settings.

Submit unrelated project edits and staged files in Anchorpoint before installing. Clean incoming commits are fast-forwarded automatically. Existing unpublished commits must be synchronized first, so the updater cannot accidentally publish other work. Local plugin edits are preserved in the backup before replacement.

Backups, logs, source snapshots, and recovery receipts are stored under `%LOCALAPPDATA%\DefectStudio\QuickWidgetToolsUpdater`, outside the Git checkout. Windows supplies each user's local application data location automatically. The window remembers the last selected project there too and shows the resolved cache path. Existing data at the previous workstation-specific cache location is not moved automatically; use Anchorpoint to resolve any older unpublished update commit before switching.

If installation fails before creating a commit, the tool restores its pre-install plugin and Git metadata. A failed incoming synchronization reports any remaining changed project files for review in Anchorpoint. If an upload/push fails, the local update commit is kept; retry **INSTALL** with the same source/project and cache directory to push it. A changed source or unexpected commit requires review in Anchorpoint, and the log explains the problem.

For testing or a custom backup location, either launcher accepts an optional `-CacheDirectory "X:\SomeFolder\QuickWidgetToolsUpdater"`. It must be an absolute path to a dedicated writable folder, without junctions or symbolic links. Worker operation directories must stay beneath it. Normal use does not require this option.

Keep the window open until it finishes. Avoid simultaneous Git operations or plugin editing during installation.

## Developer checks

Run the isolated integration suite from the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\src\portable_pipe_tools\unreal_plugin_updater\tests\Test-UpdateQuickWidgetTools.ps1
```

The suite creates disposable repositories, isolated updater caches, and local bare remotes under `%LOCALAPPDATA%\DefectStudio\QuickWidgetToolsUpdater-tests`; it does not install into production projects or contact GitHub. Pass `-ScratchRoot` with an absolute folder path to store test output elsewhere. It includes checkout relocation/default source discovery and cache-boundary refusal checks. Do not run an installation at the same time, because the updater deliberately permits only one operation at a time.

To check the Browse dialog and empty-input handling:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\src\portable_pipe_tools\unreal_plugin_updater\tests\Test-UpdateQuickWidgetToolsGui.ps1
```

This check opens and automatically cancels the test process's file picker, then verifies that empty INSTALL shows a clear message without starting a worker. Its default output folder is `%LOCALAPPDATA%\DefectStudio\QuickWidgetToolsUpdater-gui-tests`, and it also accepts an absolute `-ScratchRoot`.
