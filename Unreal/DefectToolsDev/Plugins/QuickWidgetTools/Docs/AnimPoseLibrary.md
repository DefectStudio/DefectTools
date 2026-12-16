# Anim Pose Library

Open **Quick Widget Tools > Anim Tools > Animation Utilities > Anim Pose Library**.

The left column chooses **Hands**, **Faces** or **Body** and the shared project library folder. The center shows searchable image tiles, with **All items**, **Poses** and **Animation** filters. Previous / Next browses nine items per page. The right column contains the explicit **Character / Rig** destination and actions for the selected item.

## Use a pose

1. Open and pause the intended sequence in Sequencer.
2. Choose the category and the intended **Character / Rig**. The tool never applies to an implicitly chosen character.
3. Click a pose image, then **Preview**. **Strength** blends from the original values. **Cancel Preview** restores them.
4. **Apply Pose** commits live values without keys. **Apply & Key** commits supported captured channels at the current frame. Save the sequence to retain keyed edits.

Preview and Apply Pose use an explicit no-key policy, including when Auto Key is on. Sequencer may later restore animated values after an unkeyed application. Closing the panel cancels an active preview.

## Use an animation clip

Choose an Animation tile and move the playhead to the destination. Choose a curve option, then click **Apply Animation**.

| Option | Result on captured control channels |
| --- | --- |
| Insert | Shift existing keys at or after the playhead by the clip duration, then paste. |
| Merge | Retain existing timing; incoming values replace exact-time collisions. |
| Replace | Remove keys inside the inclusive destination span, then paste. |

The clip duration is End minus Start, with inclusive captured endpoints. Replace affects that span, rather than the entire curve. Unsupported channel/space/section cases stop before an edit.

## Save a pose or clip

Enter a readable name under **Save New Item**, choose **Pose** or **Animation**, and choose the intended rig/category. **Selected controls only** limits the category mask. Animation also needs whole display-frame Start and End values; End must be later than Start. A new save creates a revision, preserving existing entries.

Frame a useful level viewport before saving. The tool captures its image and imports it as a generated **Texture2D project asset**. **Retake Thumbnail** updates that item's image later. A rendered viewport is required; a headless session can save data but cannot capture a real viewport image. If image capture fails, the data stays saved and the status explains how to retake it.

## Shared project storage

The **Shared library folder** defaults to `/Game/PoseLibrary`. Enter a deliberate project content folder and click **Use Library Folder**. The setting is stored in the ordinary project asset `/Game/PoseLibrarySettings`; it requires no plugin descriptor or project INI changes. Hands, Faces and Body are saved beneath the chosen root.

Pose and clip records are ordinary LevelSequence assets carrying schema-checked metadata. Thumbnail pixels are stored in paired Texture2D assets beneath the library's Thumbnails folder; the record contains a portable Unreal asset reference. Share the library setting, pose/clip records and generated thumbnail assets together through Anchorpoint. Temporary screenshot files and user cache folders do not need to be synced.

The Python format does not require a custom native class, new compiled module, external package or DLL update. The older native research prototype is separate; its custom clip assets are not the Python library format.

## Compatibility and maintenance

Capture/application validates rig class, supported controls, types and hierarchy. Persistent keying and clip application use one active unlocked base Control Rig section with required channels enabled and default spaces. Animation layers, multiple active base sections and custom spaces are rejected before editing. The current Hands profile covers the right fingers; it does not fit a wrist or weapon automatically. Different rig versions and exact weapon contact need an artist check.

Anim Tools calls `pose_library.open_tool()` from its saved editable OnClicked > Execute Python Command event. Runtime behavior lives in `pose_library.py` and `pose_library_core.py`; the saved panel lives under `/QuickWidgetTools/Misc/PoseLibrary`. `pose_library_widget_setup.py` is an explicit offline widget-authoring helper. Opening the tool does not run setup or edit the plugin.

User caches default to the local QuickWidgetTools/PoseLibrary cache. `QW_POSE_CACHE_ROOT` overrides its exact path; `QUICKWIDGET_CACHE_ROOT` provides a shared tool-cache parent. Assistant validation explicitly directs these to the task folder under D:/AI_Cache.
