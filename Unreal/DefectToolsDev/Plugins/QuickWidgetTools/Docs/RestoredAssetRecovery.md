# Restored Asset Recovery

Recover a readable `.uasset` that is missing from the Content Browser because its filename differs from the asset object's internal name. For example, a version-control restore may create `Shot_ANM_restored.uasset` while the object inside is still named `Shot_ANM`.

## Use the widget

1. Open the Unreal project containing the restored file.
2. Open **Quick Widget Tools > Misc Tools**.
3. In **Recover Restored Asset**, click **Browse...** and select the restored `.uasset`, or paste its full filesystem path into the path field.
4. Click **Recover Restored Asset**. Read the status beneath the button.

The tool scans only the selected file. It repairs the asset object's internal name to match that file's basename, saves the **same selected file**, and selects it in the Content Browser. The filename stays unchanged:

```text
Filename:             Shot_ANM_restored.uasset  (unchanged)
Internal object name: Shot_ANM -> Shot_ANM_restored
```

No second asset file or asset-data copy is created. Unreal keeps a small internal redirector alias under the old object name **inside the same `.uasset`**; there is no separate redirector file. Compatible references to the old internal object path can continue resolving through this alias. If the primary asset's internal name already matches the filename, the tool refreshes/selects it without rewriting it.

This repairs the selected package in place; it does not replace a different asset or switch maps/sequences to use the restored file. Open and inspect the repaired asset, then commit the changed `.uasset` through the project's usual version-control workflow. Cancelling Browse keeps the existing path field unchanged.

## Supported files and errors

- The source must be an existing `.uasset` inside the **currently open project's Content folder**. Plugin Content folders and files belonging to another project are outside this tool's scope.
- Restore/download the complete Unreal package first. Git LFS pointers and incomplete packages do not contain the asset data needed for recovery.
- `.umap`, external actor/object packages, redirector-only files, and ambiguous packages containing multiple mismatched asset objects require their own recovery workflow. A correctly named primary asset with its old-name alias in the same package is already repaired.
- Resolve unsaved changes on the selected source before recovery. A mismatched package that is already loaded is refused: restart Unreal before repairing it, so cached data cannot overwrite a fresh version-control restoration. A registry rescan does not reload an object from disk.
- If saving fails after the internal rename, the tool reports that an unsaved rename may remain in memory. Resolve or reload that package before retrying.
- Unsupported engine/package versions or unreadable files need their underlying loading error resolved first. Check Unreal's **Output Log** when recovery reports a load or save failure.

## Distribution and dependencies

Sync the **whole QuickWidgetTools plugin** through its normal distribution workflow. The saved widget, Python modules, and plugin descriptor must travel together:

```text
Content/EditorWidgets/WBP_10_Misc_Tools.uasset
Content/Python/recover_restored_assets.py
Content/Python/recover_restored_assets_ui.py
Content/Python/recover_restored_assets_widget_setup.py
QuickWidgetTools.uplugin
```

The descriptor declares **Python Editor Script Plugin** and **Editor Scripting Utilities** dependencies. Browse uses the native Windows Unicode file dialog through Python's standard library; no additional Python package is required. Recovery runs in Unreal Editor and does not require MCP, an external Python installation, or an `I:` drive/cache path.

## Direct Python use

Run inside Unreal's Python console with a source in the open project:

```python
import recover_restored_assets

source = r"D:\MyProject\Content\Sequences\Shot_ANM_restored.uasset"

# Inspect the naming mismatch without saving a repair.
inspection = recover_restored_assets.recover(source, check_only=True)
print(inspection["message"])

# Repair this same file and return the message shown by the widget.
message = recover_restored_assets.run(source)
```

`run()` returns a status string and logs failures. `recover()` returns a result dictionary and raises exceptions on failures. `check_only=True` inspects the selected file without renaming or saving its asset object.

## Maintaining the widget

The saved Recover node reloads the core and UI Python modules, then calls `recover_restored_assets_ui.recover()`. This ensures an editor that previously loaded older recovery code uses the current in-place behavior. Its Construct event calls `initialize()` to bind the Browse button. Named controls are `RecoverRestoredButton`, `BrowseRestoredButton`, `RestoredAssetPath`, and `RestoredAssetStatus`.

After changing the designer setup, close the running Misc Tools tab and execute the following in Unreal's Python console:

```python
import importlib
import recover_restored_assets_widget_setup

importlib.reload(recover_restored_assets_widget_setup)
recover_restored_assets_widget_setup.apply()
```

`apply()` updates, compiles, and saves the Misc Tools widget. Reopen Misc Tools afterwards. Normal users do not need to run setup. Construct passes the widget's object-path string into Python; preserve this route instead of connecting literal `Self` directly to an Execute Python Script argument.
