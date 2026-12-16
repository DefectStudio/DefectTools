# World Space Baker: quick guide

![World Space Baker panel](Images/WorldSpaceBaker_UI.jpg)

1. Open **Quick Widget Tools > Anim Tools > Animation Utilities > World Space Baker**.
2. Keep **Anim**, **Time Slider**, **T All**, **R All** and the **Body + IK** preset selected. Choose the character rig in **Options**.
3. Click **Save**. This records the current hips and IK motion in world space.
4. Click **Apply**. It zeros `global_ctrl`, `root_ctrl` and `body_offset_ctrl`, then bakes the preserved motion onto `body_ctrl` and the IK controls.
5. Scrub the result and save the animation sequence. Share that sequence and its saved capture through Anchorpoint.

**Select Locs** selects the saved helper actors. **Select Ctrls** selects the
captured controls. **Delete** removes the helper attachment, supports Undo and
keeps the saved capture and baked animation. **Options** also provides explicit
Start/End, keyed Curve Length and one-frame Pose modes.

The original motion, including any existing twitch, stays intact. All T/R axes
are required for full-body preservation. See [the full guide](WorldSpaceBaker.md)
for range details, compatibility and developer setup.