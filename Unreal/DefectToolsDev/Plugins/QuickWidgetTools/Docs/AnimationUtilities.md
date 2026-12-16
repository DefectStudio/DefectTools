# Animation Utilities

Open **Quick Widget Tools > Anim Tools**. The **Animation Utilities** group sits in the right column below Animation Sub-Sequences.

- **Anim Pose Library** browses and captures hand, face and body poses or clips. Choose the rig explicitly. Poses have separate Apply Pose and Apply & Key actions; clips use Insert, Merge or Replace. [Pose Library guide](AnimPoseLibrary.md)
- **World Space Baker** saves hips and IK world motion, zeros the configured parent controls, then restores the motion at every sampled frame. Defaults are global_ctrl, root_ctrl and body_offset_ctrl. [Simple illustrated guide](WorldSpaceBaker_QuickGuide.md)
- **Ragdoll Baker** records a selected character during Simulate, retains the raw skeletal take and creates editable per-bone FK controls by default. Familiar MetaHuman controls are an explicitly approximate option. [Ragdoll guide and fidelity limits](RagdollBaker.md)

All three are Python tools opened by ordinary saved Blueprint OnClicked > Execute Python Command events. Only the existing Anim Tools widget needs an integration edit. Supporting scripts, widgets and the blank Ragdoll capture template are additions. These tools require no new native module, replacement DLL, generated C++ file, plugin descriptor edit, build script edit or startup installer.

Tool panels live under the plugin's Misc folder so they do not add separate top-level Quick Widget menu entries. Opening Anim Tools or a panel never runs widget setup, rebuilds the plugin or performs source-control actions.

## Shared data

Pose Library chooses an explicit shared /Game content folder. Its root setting is a project asset. Poses and clips are ordinary LevelSequence records, with paired Texture2D image assets. Share the setting, records and thumbnail assets together through Anchorpoint. [Storage details](AnimPoseLibrary.md)

World-space captures, Ragdoll takes and animation bakes belong to the consumer project. Tool code and saved UI belong to the QuickWidgetTools repository. Character meshes, test levels, scratch output, recorded example animations and temporary images are excluded from this integration.

## Maintenance

Developer UI authoring is explicit: run `animation_library_tools_widget_setup.apply()` in the intended development project with the existing UMGToolSet authoring plugin enabled for that process. Distributed panels use their saved events and need no authoring plugin. Do not run setup as part of normal panel opening.

Shared plugin architecture stays unchanged. Each Anim Tools launcher imports its dedicated Python module; these tools do not use or extend the retimer library. New Python files are ordinary Git text; added Unreal widget/template assets use existing repository Git LFS rules. Nothing is staged, committed, pushed or installed into a consumer project automatically.
