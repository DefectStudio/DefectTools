# World Space Baker

Open **Quick Widget Tools > Anim Tools > Animation Utilities > World Space Baker**.
Keep the focused animation sequence paused and choose the intended rig in
**Options**. The **Body + IK** preset captures hips and supported IK controls.

![World Space Baker](Images/WorldSpaceBaker_UI.jpg)

1. Leave **Anim**, **Time Slider**, **T All** and **R All** selected for the whole shot.
2. Click **Save** to capture the controls' world motion on every frame.
3. Click **Apply** to zero the parent offsets and bake compensation onto the hips and IK controls.
4. Scrub the shot, then save the changed animation sequence and saved capture.

Apply zeros local control-value translation and rotation on `global_ctrl`,
`root_ctrl` and `body_offset_ctrl`. It leaves their scales intact and puts the
preserved hip motion on `body_ctrl`. Initial rig offsets remain part of the rig.
The existing world trajectory, including any existing jump or twitch, is
preserved. The tool does not smooth or align takes automatically.

**Select Locs** selects the saved helper actors. **Select Ctrls** selects the
captured rig controls. **Delete** removes only this tool's helper attachment,
supports Undo and retains the saved capture and baked animation. Helpers show
the capture; editing them does not replace its authoritative saved samples.

**Options** contains the explicit rig, Body + IK / Selected Controls preset,
parent controls to zero and saved capture. **Pose** operates on one frame.
**Start/End** uses literal inclusive endpoints; **Curve Length** uses the keyed
interval. **Time Slider** uses a selected range or the playback range, including
an existing native terminal key at playback end. The prepared Vandal example
therefore includes frame 1140.

Keep all T/R axes enabled for full-body motion verification. Partial masks
preserve and verify only the selected world axes. Position-only and
rotation-only controls restore the channels they support. The skeletal
reference root intentionally follows the flattened root controls; deforming
body joints are verified separately. Unsupported rig/section conditions stop
before editing. Apply has Undo; Cancel and failed verification restore the
previous animation before another operation can begin. Apply leaves the
sequence ready for the artist to save.

Captures are project-owned `.uasset` sequences, normally under
`/Game/WorldSpaceMotion/Caches`. Share the changed animation sequence and its
capture together through Anchorpoint. Do not commit Saved, Intermediate, DDC,
Python bytecode or research/test output. Python modules are ordinary Git text;
widget and sequence assets use the repository's usual Git LFS rules.

The saved panel lives at
`/QuickWidgetTools/Misc/WorldSpaceBaker/WBP_World_Space_Baker`, outside recursive
QuickWidget menu discovery. Its launch remains inside the existing Anim Tools.
The launcher and panel buttons use saved Blueprint OnClicked > Execute Python Command events; the
panel initializer handles dynamic rig/capture options and progress.

For explicit developer authoring, enable `UMGToolSet` and call
`animation_library_tools_widget_setup.apply()`. The shared setup builds this
panel with `world_space_motion_widget_setup.apply(include_launcher=False)`
and adds its launcher alongside Anim Pose Library and Ragdoll Baker. It never
bakes animation, runs a build, installs updates or performs source control.

On December 15, 2026, the isolated Vandal tests passed 43/43 workflow checks
and 12/12 saved-output checks in a fresh Unreal process. The two motion cases
cover 140 and 139 captured frames, checking all 15 hips/IK controls and all
341 physical body joints on every captured frame. All three parent controls
have zero local translation/rotation, with 141 affected channels densely keyed.
The largest physical-joint discrepancy across the full and fresh tests was
0.002024 cm / 0.003759 degrees, below the 0.01 cm / 0.01 degree limits.
The reference root bone is excluded because its parent control is deliberately flattened.

The tests also passed Undo/reapply, capture cancellation, cancellation after
writes, verification-failure rollback, locked-section refusal, helper selection
and deletion, Pose mode with unchanged neighboring frames, range/default/scale
protection, and the final frame 1140. Both saved sequence/cache pairs reopened
without byte changes. An independent numeric audit checked 199,206 before/after
transforms and 15,066 parent scalar values: all finite, with unit quaternions
within 0.0001. The baked source asset and protected plugin descriptor, module
manifest and three DLLs remained unchanged.

The tool preserves the existing dense Control Rig baseline. The earlier
mocap-to-rig fixture conversion has a separate known spine rotation discrepancy.
This does not certify every character or arbitrary rig topology.

