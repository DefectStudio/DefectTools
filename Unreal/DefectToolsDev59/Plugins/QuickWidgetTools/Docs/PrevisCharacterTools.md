# Previs character tools

**Anim Tools > Previs Tools > Chr to Anim Seq** copies selected characters into
the shot's ANM department sequence, then deactivates their source tracks.

## Use

1. Open the shot master and focus its PREVIS subsequence in Sequencer.
2. Select the character actor bindings or their component tracks. Selecting a
   root and one of its children still transfers that character only once.
   Characters selected in the viewport are also supported.
3. Click **Chr to Anim Seq**. Results appear in Unreal's Output Log.
4. Review the shot, then save the changed sequences. The transfer leaves them
   unsaved; one **Undo** reverts it.

The tool finds the owning master from the live hierarchy, with the shot's
`SubSequences` path as a fallback. It uses the master's active, same-shot
`<shot>_ANM_v<number>` reference rather than a fixed project path or version.

## Result

- All selected character hierarchies are copied together using Sequencer's
  native binding serializer. Actor transforms, component tracks, skeletal
  animation, Control Rig tracks, keys and section timing travel together.
- Blueprint actors and native skeletal-mesh actors are supported. Spawnables
  receive independent actor templates. Ordinary possessables keep their
  existing level actors rather than duplicating world actors.
- After validation, the source character and child tracks are deactivated with
  Sequencer's saved **circle-slash controls**. Section activation is preserved,
  so those controls can turn the original tracks back on.
- Other source characters, camera tracks and existing ANM work are retained.

## Supported setup

The master must reference the source once and exactly one matching active ANM
sequence. Source and ANM must be writable and have matching frame rates, tick
resolution, playback starts and subsection timing. Looping, reversed, frozen
or animated department timing is rejected.

The tool refuses matching characters already present in ANM, locked selected
sections and Sequencer binding tags. An active 3D attachment or constraint must
target another binding in the selected batch; select that target too or bake
the attachment first. Ordinary actor **Tags** are supported.

## Plugin installation and maintenance

The saved Anim Tools EventGraph exposes the editable command directly:

**On Clicked (ChrToAnimSeqButton) → Execute Python Command**

```python
import importlib, previs_character_tools
importlib.reload(previs_character_tools)
previs_character_tools.chr_to_anim_seq()
```

The widget remains a heading and buttons, without description or result text.
`previs_tools_widget_setup.apply()` maintains the saved controls and command
wiring while preserving edited command literals. The supplied widget already
contains the native On Clicked events.

Distribute `Content/Python/previs_character_tools.py`, the updated
`Content/Python/previs_tools_widget_setup.py` and
`Content/EditorWidgets/WBP_07_Anim_Tools.uasset` together. The character module
also uses the shared Sequencer helpers in `previs_camera_tools.py`, which must
remain installed. Apply widget setup rather than overwriting an independently
modified master widget.
