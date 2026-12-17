# Legacy MetaHuman Ragdoll Baker

For the **Ragdoll Baker** button in **Anim Tools > Animation Utilities**, use the [selected physics workflow](BakeSelectedPhysics.md). It starts simulation automatically.

The notes below cover the older single-character Control Rig panel, retained for existing recordings and Python automation.

1. Select one placed character in the level.
2. Click **Settings**. Leave **Use Bone FK (Recommended)** enabled. Choose the exact body component name, output folder and duration. Set duration to 0 to stop manually.
3. Enter **Simulate**, allow the scene to initialize, then click **Record Selected**. Automatic Ragdoll enables body physics after the countdown; turn it off to record an existing gameplay trigger.
4. Let the duration finish or click **Stop & Bake**. This ends simulation, saves the raw take and creates a separate sequence with editable controls on each body bone.
5. Scrub the result. **Bake Last Recording** creates another bake from the retained raw take; **Show Last Output** highlights the latest asset.

A working Physics Asset is required for Automatic Ragdoll. One local Play/Simulate world is supported. Body capture is supported; existing recorded face tracks remain in the copied sequence and are not converted to facial controls.

## Bone FK is the default

Bone FK uses Unreal's stock FK Control Rig. It gives one FK control per skeletal bone, including the root. It preserves recorded joint motion without reconstructing it through the MetaHuman IK solver. A MetaHuman body rig asset is not required in this mode. Key reduction is off by default so every sampled frame has keys.

Final isolated application tests passed 76 workflow checks and 14 separate-process reopen checks. The 30 fps timed capture and 60 fps manually stopped capture covered all 88 body bones at every sampled frame, plus a repeated bake. Maximum position and rotation differences stayed below 0.0001 cm and 0.0001 degrees. Dense control keys, exact actor/component transform curves, cancellation, recovery after written-key failure, source assets and recorder preferences all passed. The compiled Anim Tools launchers also passed a 187-check fresh-process run using the restored committed DLL and Rescuer-free widgets. These results certify the tested fixtures; other characters and Physics Assets still need a representative artist check.

## Optional MetaHuman controls

Turn **Use Bone FK (Recommended)** off only when you specifically need the familiar MetaHuman controls. Set **Rig Path** to that character's body Control Rig Blueprint; it must support Backwards Solve. This mode is labeled **MetaHuman (Approximate)** in the panel and has separate output storage from Bone FK.

A MetaHuman rig may not reproduce every joint orientation in an arbitrary physics pose. In the isolated test, all three tested MetaHuman rig variants changed internal spine/forearm twist; the largest spine rotation error was about 75 degrees. This optional result must be reviewed against the retained raw take before final work. Changing MetaHuman FK/IK switches does not remove this limitation. No shared rig asset is modified.

## Timing and source protection

Raw takes are saved before an editable copy is baked. If the recorded animation duration differs materially from live simulation time, automatic baking stops and retains both the raw take and the previous successful output. Allow the scene to warm up, record again, or inspect the retained raw take. This protects against short or stretched captures without silently changing playback speed.

The tool duplicates the take hierarchy for each bake. Actor/component transform curves are retained, and physics is disabled only on duplicated playback templates. The placed character, shared capture template, recorder preferences and source recording are not edited by the bake. Timed capture, manual stop, cancellation, repeat bake and failed-bake recovery are covered by the isolated pipeline tests.

## Files and sharing

The three Python modules and two small assets belong to QuickWidgetTools:

- Content/Python/metahuman_ragdoll_baker.py
- Content/Python/mhrb_bake.py
- Content/Python/metahuman_ragdoll_baker_ui.py
- Content/Misc/RagdollBaker/WBP_Ragdoll_Baker.uasset
- Content/Misc/RagdollBaker/LS_RagdollCaptureTemplate.uasset

Use the normal QuickWidgetTools update and Anchorpoint workflow. Python files are ordinary Git text; Unreal assets use the repository's LFS rules. Recorded takes and bakes belong to the destination project under the configured /Game output folder and should be reviewed and shared separately. No example levels, characters or previous recordings are distributed with the plugin.

Per-project preferences stay outside the repository in the user's local QuickWidgetTools/RagdollBaker cache. MHRB_CACHE_ROOT overrides its exact root; QUICKWIDGET_CACHE_ROOT selects a shared tool-cache parent. Assistant validation explicitly redirects caches into the task folder under D:/AI_Cache.

## Maintenance

The tool uses stock Unreal Python, Editor Scripting Utilities, Sequencer Scripting, Control Rig, Level Sequence Editor and Take Recorder APIs. These are available in the tested MetaHuman project. No separate MetaHumanRagdollBaker plugin, replacement DLL, plugin descriptor change or startup hook is required. The tool does not enable engine plugins or change project configuration automatically.

The shared `animation_library_tools_widget_setup.apply()` owns the three Anim Tools launcher buttons. `metahuman_ragdoll_baker_ui.apply(save=True)` authors only the added Ragdoll Baker panel and blank capture template; it never records, simulates or bakes animation. Artists use the saved panel without running setup.

The Python automation API is `configure`, `record_selected`, `stop_and_bake`, `bake_last_recording`, `status`, `show_settings` and `shutdown` in `metahuman_ragdoll_baker`. `configure(bake_mode='BoneFK')` selects the default mode; `configure(bake_mode='MetaHumanApproximate')` selects the optional reconstruction. The panel launcher is `metahuman_ragdoll_baker_ui.open_tool()`.