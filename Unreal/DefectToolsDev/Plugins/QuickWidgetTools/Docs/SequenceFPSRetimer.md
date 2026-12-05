# Sequence FPS Retimer

Change the FPS of the Level Sequence currently focused in Sequencer while retiming its animation. The tool acts on the focused sequence, including a focused subsequence, rather than an asset selected in the Content Browser.

## Use the Anim Tools widget

1. Open the intended sequence in Sequencer and focus the sequence you want to convert.
2. Open **Quick Widget Tools > Anim Tools**.
3. Set **Frame Pivot Point** (default `0`) and **Target FPS** (default `24`). FPS accepts positive whole numbers, decimals, or rational rates such as `24000/1001`.
4. Click **Convert FPS**. Results appear in Unreal's Output Log.
5. Inspect the result in Sequencer and save the sequence when you are satisfied. Use **Undo** to revert the conversion in one step.

The sequence is left unsaved so the conversion can be reviewed. The tool does not recursively edit child sequence assets.

## Timing behavior

With Frame Pivot Point `0`, the conversion keeps the displayed frame numbers while changing their duration in seconds. For example, `30 -> 24 FPS` keeps the same frame count and makes the animation `30 / 24 = 1.25` times as long: **25% longer**. A 100-frame span changes from about 3.333 seconds to 4.167 seconds.

The pivot uses **target-FPS display frames**. A nonzero pivot follows the manual order of changing FPS first and then scaling around that pivot; it is not a promise that the old displayed pivot frame stays fixed. With scale `s = old FPS / target FPS`, the resulting displayed animation frame is:

```text
new animation frame = old animation frame + (1 - s) * pivot
```

For `30 -> 24 FPS` with pivot `100`, this shifts animation positions by `-25` displayed frames. Playback range frame numbers are preserved separately, so inspect animation near the range boundaries when using a nonzero pivot. Use `0` for the straightforward same-frame-number conversion.

## Scope and dependencies

- Open and focus a Level Sequence before converting. Content Browser selection does not choose the target.
- Only the focused Level Sequence asset is edited. Shared child Level Sequence assets are not recursively modified.
- Conversion is one editor Undo transaction and does not automatically save the sequence.
- Invalid numeric input is rejected without starting conversion; engine/timebase limitations are reported in the Output Log.
- The tool runs in Unreal Editor with the QuickWidgetTools plugin's **Python Editor Script Plugin**, **Editor Scripting Utilities**, and **Sequencer Scripting** dependencies. MCP and an external Python installation are not required.

Sync the whole QuickWidgetTools plugin when distributing the feature: its descriptor, native source and matching-engine binaries, saved widget, and Python scripts must travel together. This includes `Content/EditorWidgets/WBP_07_Anim_Tools.uasset`, `Content/Python/sequence_fps_retimer.py`, `Content/Python/sequence_fps_retimer_ui.py`, and `Content/Python/sequence_fps_retimer_widget_setup.py`. The native `QuickWidgetToolsSequenceRetimerLibrary` is required; copying Python files alone is insufficient. Deploy the matching `UnrealEditor-QuickWidgetTools.dll` with the plugin and restart Unreal after updating a loaded DLL. The runtime has no dependency on assistant scratch files or an `I:` drive.

## Supported timing and failure handling

The native retimer inspects supported MovieScene, MovieSceneTracks, and Control Rig sections, including keys in masked/disabled channels that the ordinary scripting channel list can omit. It retimes section bounds, roll/easing durations, supported keys and curve tangents, marked frames, and editor view/work ranges. Constant skeletal-animation clip rates and subsection/shot rates are adjusted in the focused sequence; their referenced animation/child-sequence assets are not edited.

This is not a general-purpose media or simulation retimer. Preflight rejects unsupported sections **before editing**, including Audio, Media, Cache, TimeWarp, Camera Shake/Camera Animation, Niagara simulation/system, Chaos/Geometry Collection, and Groom sections. It also rejects unsupported custom section/channel types, nonconstant clip/time-warp rates, custom clocks on the focused or referenced child sequence, locked/read-only timing data, key collisions, collapsed section ranges, and tick-range overflow. Read the reported error instead of treating unsupported content as converted.

The sequence's existing tick resolution is retained. Retimed times are quantized to that tick resolution; conversions that would merge keys are refused. If the target FPS already matches, the tool reports that no changes were made.

If an unexpected error occurs after editing starts, the tool attempts to undo **only its own conversion transaction**. A unique transaction-title check prevents automatic rollback from undoing earlier artist work. The error message distinguishes confirmed rollback from an automatic Undo that could not be confirmed. If automatic Undo is not confirmed, use Unreal's Undo for the FPS conversion and inspect the sequence before saving. Failure handling never automatically saves the sequence.

## Direct Python use

Run inside Unreal's Python console after focusing the intended sequence:

```python
import sequence_fps_retimer

message = sequence_fps_retimer.run(target_fps="24", pivot_frame="0")
print(message)
```

`convert_current_sequence(target_fps=24, pivot_frame=0)` is the core API for scripted use; `run()` provides a user-facing result string.

## Maintaining the widget

The widget's Construct flow initializes `sequence_fps_retimer_ui`, which binds the Convert FPS button to the controls in that widget instance. The setup script keeps existing Anim Tools controls and Construct logic.

After changing the setup, close the running Anim Tools tab and execute the following in Unreal's Python console:

```python
import importlib
import sequence_fps_retimer_widget_setup

importlib.reload(sequence_fps_retimer_widget_setup)
sequence_fps_retimer_widget_setup.apply()
```

Reopen Anim Tools afterwards. Normal users do not need to run setup. Construct passes the widget's object-path string through **Get Object Path String** into Python; preserve this bridge instead of passing a literal `Self` value to Execute Python Script.
