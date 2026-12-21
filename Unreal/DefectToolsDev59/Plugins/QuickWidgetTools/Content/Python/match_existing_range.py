"""Shot Manager action. Read only master playback and save only changed Shot Data."""

from collections import defaultdict
from fractions import Fraction
import os

import unreal

import shot_manager_widget as ui
import shot_manifest_validation as validation


TAG = "[Match Existing Range]"
DATA_CLASS = "/QuickWidgetTools/Misc/BP_ShotDataAsset.BP_ShotDataAsset_C"
MASTER_CLASS = "/Script/LevelSequence.LevelSequence"
FRAMES = ("StartFrame", "EndFrame")


def _selection(widget):
    combo = widget.get_editor_property("Sequence_ComboBox")
    show = validation.show_id(widget.get_editor_property("ShowName"))
    if combo.get_selected_index() < 0:
        raise ValueError("Select a sequence in Shot Manager first.")
    sequence = validation.sequence_id(combo.get_selected_option())
    if sequence == "ALL":
        raise ValueError("Select one sequence in Shot Manager before matching ranges.")
    return show, sequence


def _inventory(root, sequence):
    """Include inactive and orphaned Data. Only root-level sequences can be masters."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    if registry.is_loading_assets():
        raise RuntimeError("Asset discovery is still running. Retry when it finishes.")
    masters, data = defaultdict(list), defaultdict(list)
    unexpected = []
    for entry in registry.get_assets_by_path(root, recursive=True) or ():
        path = str(entry.package_name)
        folder, _, leaf = path.rpartition("/")
        kind = str(entry.asset_class_path.asset_name)
        if leaf.lower().endswith("_data") or kind == "BP_ShotDataAsset_C":
            bucket = data
            name = leaf[:-5] if leaf.lower().endswith("_data") else leaf
        elif folder.casefold() == root.casefold() and leaf.lower() != "_sequenceholder":
            bucket, name = masters, leaf
        else:
            continue
        try:
            bucket[validation.shot_id(name, sequence)].append(entry)
        except ValueError:
            if bucket is data or kind == "LevelSequence":
                unexpected.append(path)
    return masters, data, unexpected


def _load(entries, path, expected_class):
    if len(entries) != 1:
        reason = "Missing" if not entries else f"Ambiguous ({len(entries)} candidates)"
        raise ValueError(f"{reason} match for {path}")
    entry = entries[0]
    if (f"{entry.package_name}.{entry.asset_name}".casefold() != path.casefold()
            or str(entry.asset_class_path.asset_name) != expected_class.split(".")[-1]):
        raise ValueError(f"Unexpected path or class for {path} at {entry.package_name}")
    obj = entry.get_asset()
    if (not obj or obj.get_path_name().casefold() != path.casefold()
            or obj.get_class().get_path_name() != expected_class):
        raise ValueError(f"Missing, redirected or wrong class at {path}")
    return obj


def _rate(rate):
    if rate.numerator <= 0 or rate.denominator <= 0:
        raise ValueError("Invalid sequence rate")
    return Fraction(rate.numerator, rate.denominator)


def _target(master):
    start, stop = master.get_playback_start(), master.get_playback_end()
    if type(start) is not int or type(stop) is not int or stop <= start or (start, stop) == (-1, 0):
        raise ValueError(f"Invalid playback range [{start}, {stop})")
    # Integer getters round down. Check tick alignment before accepting an
    # integer display range, including fractional display rates such as 23.976.
    fps = _rate(master.get_display_rate())
    ticks = _rate(master.get_tick_resolution())
    for frame, seconds in ((start, master.get_playback_start_seconds()),
                           (stop, master.get_playback_end_seconds())):
        tick = frame * ticks / fps
        measured = seconds * float(ticks)
        if (tick.denominator != 1 or abs(measured) * 2**-24 >= 0.5
                or not abs(measured - int(tick)) < 0.5):
            raise ValueError(f"Fractional or ambiguous playback boundary near {frame}")
    return start, stop - 1  # Master end is exclusive. Shot Data is inclusive.


def _frames(data):
    frames = tuple(data.get_editor_property(field) for field in FRAMES)
    if any(type(value) is not int for value in frames):
        raise ValueError(f"Invalid Shot Data frame properties {frames}")
    return frames


def _dirty():
    return {p.get_name().casefold() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()}


def _write(data, values):
    for field, value in zip(FRAMES, values):
        if data.get_editor_property(field) != value:
            data.set_editor_property(field, value)


def _save(data, old, new, state):
    path = data.get_path_name()
    package = path.split(".")[0].casefold()

    def check(frames):
        if _frames(data) != frames or validation.read_asset_state(data, path) != state:
            raise RuntimeError("Frame, active or order verification failed")

    check(old)
    if old == new:
        return
    with unreal.ScopedEditorTransaction("Match Existing Range " + data.get_name()):
        data.modify()
        try:
            _write(data, new)
            check(new)
            if package not in _dirty() or not unreal.EditorAssetLibrary.save_loaded_asset(
                    data, only_if_is_dirty=True):
                raise RuntimeError("Save failed. Inspect the restored asset before retrying.")
        except Exception:
            _write(data, old)
            check(old)
            raise
    check(new)
    if package in _dirty():
        raise RuntimeError("Package still dirty after save. Check the file before retrying.")


def _filename(path):
    content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
    return os.path.normpath(os.path.join(content, path.split(".")[0][len("/Game/"):] + ".uasset"))


def _blocked(files):
    """Query the provider once per batch, only for files whose values differ."""
    provider = unreal.SourceControl
    if not files or not provider.is_enabled():
        return {}
    if not provider.is_available():
        raise RuntimeError("Source control is unavailable. No assets were changed.")
    states = provider.query_file_states(files, silent=True, use_source_control_state_cache=False)
    by_file = {os.path.normcase(os.path.normpath(s.filename)): s for s in states}
    blocked = {}
    for filename in files:
        state = by_file.get(os.path.normcase(filename))
        if not state or not state.is_valid or state.is_unknown:
            blocked[filename] = "Source control could not verify ownership"
        elif state.is_checked_out_other or state.is_conflicted or state.is_deleted:
            blocked[filename] = "Locked by another user, conflicted or marked for deletion"
    return blocked


def _match(widget, show, sequence):
    """Collect the exact pairs before writing. A bad pair never chooses a fallback."""
    root = f"/Game/_{show}/Sequences/{sequence}"
    masters, assets, unexpected = _inventory(root, sequence)
    pending, saved, skipped, failed = {}, {}, {}, {}
    unchanged = 0
    for path in unexpected:
        skipped[path] = "Unexpected asset name or location"
    names = masters.keys() | assets.keys()
    if not names and not unexpected:
        raise ValueError(f"No master or Shot Data assets found under {root}.")
    for name in sorted(names):
        try:
            master = _load(masters[name], f"{root}/{name}.{name}", MASTER_CLASS)
            path = validation.shot_data_path(show, sequence, name)
            data = _load(assets[name], path, DATA_CLASS)
            state = validation.read_asset_state(data, path)
            old, new = _frames(data), _target(master)
            if old == new:
                unchanged += 1
                continue
            filename = _filename(data.get_path_name())
            if not os.path.isfile(filename) or not os.access(filename, os.W_OK):
                raise ValueError(f"Missing or read-only file {filename}")
            pending[name] = (master, data, old, new, state, filename)
        except Exception as exc:
            skipped[name] = str(exc)

    blocked = _blocked([item[-1] for item in pending.values()])
    for name, (master, data, old, new, state, filename) in pending.items():
        try:
            if filename in blocked:
                raise ValueError(blocked[filename])
            if _selection(widget) != (show, sequence):
                raise ValueError("Shot Manager selection changed")
            dirty = _dirty()
            if any(obj.get_path_name().split(".")[0].casefold() in dirty for obj in (master, data)):
                raise ValueError("Master or Shot Data already has unsaved changes")
            if _target(master) != new:
                raise ValueError("Master changed during the scan")
        except Exception as exc:
            skipped[name] = str(exc)
            continue
        try:
            _save(data, old, new, state)
            saved[name] = (old, new)
            unreal.log(f"{TAG} Saved {name} {old} -> {new}")
        except Exception as exc:
            failed[name] = str(exc)
    for reason, issues in (("Skipped", skipped), ("Failed", failed)):
        for name, message in issues.items():
            unreal.log_warning(f"{TAG} {reason} {name} — {message}")
    summary = (f"{show} / {sequence}    {len(saved)} saved, {unchanged} already matched, "
               f"{len(skipped)} skipped, {len(failed)} failed.")
    unreal.log(f"{TAG} {summary}")
    return summary, saved


def _sync_rows(widget, saved):
    """Refresh clean frame controls without rebuilding the list or committing edits."""
    if not saved:
        return []
    rows = ui.shot_rows(widget)
    names = widget.get_editor_property("Current_ShotNames")
    starts = widget.get_editor_property("Current_StartFrames")
    ends = widget.get_editor_property("Current_EndFrames")
    staged = []
    for name, (old, new) in saved.items():
        row = rows.get(name)
        if row is None:
            continue
        displayed = tuple(str(row.get_editor_property(field).get_text()).strip()
                          for field in ("StartFrameTextBox", "EndFrameTextBox"))
        if ui.read_frame_range(row) != old or displayed != tuple(map(str, old)):
            staged.append(name)
            continue
        ui._set_row_range(row, *new)
        if ui.read_frame_range(row) != new:
            raise RuntimeError(f"Could not refresh {name} in Shot Manager.")
    # The lite list can have fewer rows than the cached sequence arrays.
    if len(names) == len(starts) == len(ends):
        for index, name in enumerate(names):
            key = str(name).upper()
            if key in saved and key not in staged:
                old, new = saved[key]
                if (starts[index], ends[index]) == old:
                    starts[index], ends[index] = new
    return staged


_running = globals().get("_running", False)


def run(show_name, selected_sequence):
    """Called by MatchExistingRangeButton's Execute Python Script node."""
    global _running
    if _running:
        return
    _running = True
    try:
        widget = ui.open_manager()
        if widget is None:
            raise RuntimeError("Open Shot Manager and select a sequence.")
        selection = validation.show_id(show_name), validation.sequence_id(selected_sequence)
        if _selection(widget) != selection:
            raise ValueError("The selected show or sequence changed. Check Shot Manager and retry.")
        if unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
            raise RuntimeError("Stop Play or Simulate before saving Shot Data.")
        summary, saved = _match(widget, *selection)
        try:
            staged = _sync_rows(widget, saved)
            if staged:
                summary += ("\nUnsaved frame inputs were kept for " + ", ".join(staged)
                            + ". Review them before using Apply.")
        except Exception as exc:
            summary += f"\nRefresh Shot Manager before using Apply. {exc}"
            unreal.log_warning(f"{TAG} {summary}")
        message = summary + "\nSee Output Log for details."
    except Exception as exc:
        message = str(exc)
        unreal.log_warning(f"{TAG} {message}")
    finally:
        _running = False
    unreal.EditorDialog.show_message("Match Existing Range", message, unreal.AppMsgType.OK)
