# Previs camera tools

**Anim Tools > Previs Tools > Cam To Cam Seq** copies a shot camera into its CAM
department sequence and disables the camera setup in the source sequence.

## Use

1. Open the shot master and focus its PREVIS subsequence in Sequencer.
2. Select exactly one spawnable camera actor, its CameraComponent binding, or
   that camera's spawned actor in the viewport.
3. Click **Cam To Cam Seq**. Results are written to Unreal's Output Log.
4. Review the shot through the master sequence, then save the changed sequences.
   The tool leaves them unsaved. One **Undo** reverts the transfer.

The tool finds the owning master from the current sequence hierarchy, with the
shot's `SubSequences` path as a fallback when PREVIS was opened directly. It uses
the master's active, same-shot `<shot>_CAM_v<number>` reference, so the camera
destination is discovered for the current shot and version.

## Result

- Unreal's native Sequencer binding copy preserves the camera template and all
  child bindings and tracks, including camera properties, keyed animation and
  template animation references.
- CAM receives a Camera Cuts track bound locally to the copied camera. Existing
  source cut ranges are preserved and clipped to CAM playback. When the source
  has no active cuts, the new cut spans CAM playback.
- The source camera, its child tracks and Camera Cuts are deactivated using
  Sequencer's saved **circle-slash controls** after the destination passes
  validation. Their sections retain their existing activation states. Click
  the camera and Camera Cuts deactivate controls again to turn them back on.

## Supported setup

The source camera must be **spawnable**; possessable camera transfer is not
supported. The master must reference the source once and exactly one matching
active CAM sequence. Both sequences must be writable, with matching frame rates,
tick resolution, playback starts and subsection timing. Looping, reversed,
frozen or animated department timing is rejected.

The tool stops before changing the shot when CAM already has a camera or cuts,
the source has active cuts to another camera, or the required sections are
locked. It also rejects camera attachment tracks and Sequencer **binding tags**;
bake attachment motion or remove those binding tags first. Ordinary actor
**Tags** are supported.

## Plugin installation and maintenance

Open the Anim Tools **EventGraph** to edit the button's visible wiring:

**On Clicked (CamToCamSeqButton) → Execute Python Command**

The command node contains a readable Python literal that calls
`previs_camera_tools.cam_to_cam_seq()`. Edit that node's
command directly to change what the button runs; it does not use a Construct
Python delegate. The camera-transfer implementation is in
`Content/Python/previs_camera_tools.py`.

Run the following in Unreal after changing the widget setup:

```python
import previs_tools_widget_setup
previs_tools_widget_setup.apply()
```

`apply()` saves the Anim Tools widget and wires its existing On Clicked event.
Use the supplied saved widget, or create the button's On Clicked event first.
The setup preserves an existing command node's edited Python text. No
`init_unreal.py` hook is required.

To transfer the installed tool into the pipeline master, synchronize both Python
files and `Content/EditorWidgets/WBP_07_Anim_Tools.uasset`. If the master widget has
a different baseline, apply the setup there rather than overwriting its asset
and losing other changes.
