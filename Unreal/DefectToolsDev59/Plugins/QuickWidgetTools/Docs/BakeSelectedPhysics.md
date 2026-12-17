# Ragdoll Baker

Use this command for Sequencer spawnables whose Skeletal Mesh Component starts simulating during a shot. It records the lead-in animation and the ragdoll in one Animation Sequence per actor. It runs in the editor using Python. There is no separate build step.

1. Open the shot in its intended environment, with collisions and all required sublevels loaded. Enter the subsequence containing the actors. Pause Sequencer and stop Play or Simulate.
2. Select the Skeletal Mesh Actor rows in Sequencer. Outliner selection also works when no bindings are selected in Sequencer. Each actor needs to exist throughout the playback range and enter physics at least once.
3. Open **Quick Widget Tools > Anim Tools** and click **Ragdoll Baker** under **Animation Utilities**. Check the count, frame range and new version in the dialog.
4. Let the tool run Simulate and play the sequence. Stop Simulate to cancel during recording. Leave Sequencer focused while it saves.
5. Review the result in Sequencer with Simulate off. The tool switches just the focused subsection to the new version, returns to your frame and selects the baked characters. When you open a sequence directly, it opens the baked version directly.

The output sits alongside the focused sequence. For example, if the highest version is PREVIS_v001, the new sequence is PREVIS_v002 and the animations go in Physics/PREVIS_v002. Each animation name includes a short binding ID. The tool keeps the original version and other character tracks intact. A later run uses the next unused version.

The parent sequence is saved automatically if it was clean both before recording and just before the switch. Otherwise review your existing edits and save the parent to keep the switch. To revise the physics, switch the subsection back to the original version before rebaking. Opening the original directly also works, but a standalone bake cannot change a parent that is not open.

The capture samples local display frames, including time dilation, and temporarily controls the simulation step and editor throttling. It restores the playhead, speed and timing settings when finished. A stopped clock, skipped frames or missing simulation aborts capture before saving. If a disk error interrupts saving, inspect the new output folder for partial clips.

The tool records skeletal transforms. It does not bake cloth vertices, particle effects, audio or facial curves. Use the original sequence to revise a physics take. Placed characters, custom character Blueprints and multiple mesh components are outside the supported selection.

## How it launches

The saved Ragdoll Baker button in WBP_07_Anim_Tools calls `bake_selected_physics.run()` from its On Clicked event. The confirmation dialog is titled **Bake Selected Physics**. Opening Anim Tools does not start capture. The normal QuickWidgetTools updater installs the widget and Python files together.
