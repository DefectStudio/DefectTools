# Shot Mover tools

**Anim Tools > Shot Mover** repositions a shot's spawnable actors together,
including its camera, characters, lights and props. Translation and rotation
use a level pivot; existing animation keys stay intact.

## Use

1. Open and focus the **shot master** in Sequencer, then pause playback.
2. Click **Spawn Shot Mover**. This places `BaseWorldMover_<shot>` in the
   current level, 300 Unreal units ahead of the level viewport camera, and
   selects it. Position and rotate this actor to choose the shot's pivot.
3. Click **Attach Shot To Mover**. Each nested subsequence gets a persistent
   `ShotWorldMover`, initially at world origin. Its spawnable actor hierarchies
   attach to that mover, which attaches to the level base with its offset
   preserved. Attaching does not change the shot's current placement.
4. Translate or rotate **BaseWorldMover** to reposition the complete shot.
   Keep its scale at **1,1,1**.
5. Click **Detach Shot Mover**. The final world transform is written into each
   sequence mover's constant Transform section, the temporary base bindings
   are removed, and the level base is deleted. The sequence movers remain.
6. Review and save the changed sequences and level. The buttons do not
   autosave; operations use editor transactions and report to the Output Log.

Before detaching, the working setup depends on the base in the current level.
To preserve an attached session across closing the editor, save both that
level and the changed sequences. After detaching, final placement lives in the
sequence movers and the shot can be reopened in another level without the
level base.

Running another move session reuses the existing sequence movers. Clicking
Spawn again before attaching selects the existing base rather than creating
another. Detach can also remove an unused base before anything is attached.

## What is preserved

- Original actor and component animation, key timing, values and section
  activation are retained. Only constant mover transforms are authored.
- Existing internal spawnable attachment hierarchies that cover the whole
  shot are retained; their roots attach to the mover. New mover attachments
  are unbounded and use **Keep Relative** rules.
- Fully deactivated source actor bindings receive deactivated attachment
  tracks, preserving their Sequencer circle-slash state.
- Nested subsequences are traversed recursively. Spawnable actor bindings
  directly on the master are included when present. Level possessables are
  not converted into spawnables or added to the moved hierarchy.
- Sequence movers are hidden helpers, with collision and shadows disabled.

The tool supports translation and rotation with unit scale. It rejects
read-only sequences, repeated or recursive sequence references, nonidentity
subsequence or level-sequence transform origins, simulated physics, absolute
component position/rotation, external attachment targets, attachment cycles,
and timed or changing attachment hierarchies. Resolve or bake those setups
before moving the shot. Keep the generated mover tracks, rules, tags and
constant Transform sections intact; guards reject edited mover setups.

## Installation and editing

The tool first loads the project's
`/Game/BluePrints/Tools/WorldMover/BP_WorldMover`, with the distributed
`/QuickWidgetTools/Misc/BP_WorldMover` as its fallback.

Each saved button exposes **On Clicked → Execute Python Command** in the
Anim Tools EventGraph. For example:

```python
import importlib, shot_mover_tools
importlib.reload(shot_mover_tools)
shot_mover_tools.spawn_shot_mover()
```

The other commands call `attach_shot_to_mover()` and `detach_shot_mover()`.
`shot_mover_widget_setup.apply()` maintains the clean heading and three
buttons while preserving edited command literals. The supplied widget
already contains the native click events. For a separately modified widget,
`stage()` adds the button variables; create their native On Clicked events in
Designer before applying the wiring.

Distribute `Content/Python/shot_mover_tools.py`,
`Content/Python/shot_mover_widget_setup.py`, the updated
`Content/EditorWidgets/WBP_07_Anim_Tools.uasset`, and this documentation with
the complete plugin. Existing `previs_camera_tools.py` and
`previs_tools_widget_setup.py` provide shared helpers.

Integration checks on transient copies of the test shot verified unchanged
camera-relative actor, skeletal-component and sampled-bone transforms at
three frames after translation and rotation, plus unchanged world placement
after detaching, reopening and respawning. Original authored animation and
the production shot's sequences remained unchanged during those checks.

Additional checks covered two consecutive move sessions, the plugin fallback,
existing internal attachment chains, rejection of edited or scaled movers,
and rollback after an injected attach failure. Attach and Detach were each
verified with one Undo, plus Redo and a check for orphaned spawnables. The
native button chain preserves a piloted camera across attachment rebuilding.

Preview evaluation uses a separate cancelled transaction. UE 5.8 custom
spawnables can otherwise record transient actor destruction in the authored
transaction, causing Undo to revive actors outside Sequencer's spawn register.
The earlier sequence snapshots retain all final binding and transform changes.
Preview reconstruction and deferred binding-reference cleanup run together
without creating another artist Undo step.
