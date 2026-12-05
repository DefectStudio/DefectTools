# UE to Houdini USD

Open **Quick Widget Tools > Misc Tools > UE to Houdini USD**.

Select actors in the World Outliner, or their bindings/tracks/sections in
Sequencer. **Camera** exports the selected cameras; **Anim** exports the selected
characters/mesh actors. Both use the currently focused sequence's full playback
range and frame rate. The tool restores Sequencer context and selection.

Type or paste a full local directory into **Export folder**. Both buttons use
that directory. It defaults to
`G:\DEFECT_Dropbox\Defect Dropbox\defect\pvplaunch\assets\msc_usd_Exports\_output` each time
the tool opens. Missing directories are created on export; the field must contain
an absolute path.

Exports go into a `YYYY-MM-DD_username` subfolder using the local date and
Windows login name, for example `2026-12-04_reyes`. Both buttons use the same
folder for that day and user. Filenames are `<sequence>_camera.usd` and
`<sequence>_characters.usd`; repeat exports replace the same filenames in that
subfolder. Native exporter intermediates remain under
`D:\AI_Cache\UE_to_Houdini_USD\_work`, separate from the chosen export folder.

Animation is baked into self-contained USD mesh points. Materials and groom hair
are excluded. No external Python installation or assistant scripts are required.

Sync the QuickWidgetTools plugin as usual, then restart Unreal once so its new
**USDImporter** dependency loads. The saved Misc Tools widget binds its button to
`ue_to_houdini_usd_launcher.show()`, which imports the plugin-owned exporter lazily.
No C++ rebuild is needed.

To regenerate the saved button after changing its setup, run
`import ue_to_houdini_usd_widget_setup; ue_to_houdini_usd_widget_setup.apply()`
in the Tools development editor, then reopen Misc Tools. Normal users do not run
setup. The existing Misc Tools controls and Construct flow are preserved.
