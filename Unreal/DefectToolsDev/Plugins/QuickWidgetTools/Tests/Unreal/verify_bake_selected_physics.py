"""Read-only UE regression check for a saved Bake Selected Physics version.

Set QWT_PHYSICS_SOURCE, QWT_PHYSICS_OUTPUT to the two Level Sequence paths and
QWT_PHYSICS_COUNT to the expected actor count. Run via -run=pythonscript.
For exact selection checks, call verify() with the original binding GUIDs.
"""

import os

import unreal

from bake_physics_playback import preflight


def _clips(binding):
    return [s.get_editor_property("params").animation
            for t in binding.get_tracks() if isinstance(t, unreal.MovieSceneSkeletalAnimationTrack)
            for s in t.get_sections() if s.is_active()]


def _structure(owner):
    return [(t.get_class().get_name(), str(t.get_display_name()),
             [(s.is_active(), s.get_start_frame() if s.has_start_frame() else None,
               s.get_end_frame() if s.has_end_frame() else None)
              for s in t.get_sections()]) for t in owner.get_tracks()]


def verify(source, output, count, binding_ids=None):
    source = unreal.load_asset(source) if isinstance(source, str) else source
    output = unreal.load_asset(output) if isinstance(output, str) else output
    assert isinstance(source, unreal.LevelSequence) and isinstance(output, unreal.LevelSequence)
    assert source != output and count > 0
    source_rate, rates = source.get_display_rate(), output.get_display_rate()
    assert (source_rate.numerator, source_rate.denominator) == (rates.numerator, rates.denominator)
    assert source.get_playback_start() == output.get_playback_start()
    assert source.get_playback_end() == output.get_playback_end()
    assert _structure(source) == _structure(output), "Global tracks changed"
    original = {b.get_id().to_string(): b for b in source.get_bindings()}
    result = {b.get_id().to_string(): b for b in output.get_bindings()}
    assert original.keys() == result.keys(), "Binding GUIDs changed"
    changed = {k for k, b in result.items() if not b.get_parent().is_valid()
               and _clips(b) != _clips(original[k])}
    assert len(changed) == count, f"Expected {count} new actor clips, found {len(changed)}"
    if binding_ids is not None:
        assert changed == set(binding_ids), "Wrong actors received the baked clips"
    targets = preflight(output, changed)
    children = {c.get_id().to_string() for _, cs, _ in targets.values() for c in cs}
    for guid in original.keys() - changed - children:
        a, b = original[guid], result[guid]
        assert _structure(a) == _structure(b) and _clips(a) == _clips(b), a.get_name()
    paths = set()
    for actor, components, template in targets.values():
        assert not template.get_editor_property("body_instance").get_editor_property("simulate_physics")
        tracks = [t for b in [actor, *components] for t in b.get_tracks()]
        for track in tracks:
            assert "ControlRig" not in track.get_class().get_name(), actor.get_name()
            if isinstance(track, unreal.MovieSceneBoolTrack):
                assert str(track.get_property_name()).casefold() != "bsimulatephysics"
        assert sum(isinstance(t, unreal.MovieScene3DTransformTrack) for t in tracks) == 1
        animation, = [t for t in tracks if isinstance(t, unreal.MovieSceneSkeletalAnimationTrack)]
        section, = animation.get_sections()
        clip, = _clips(actor)
        assert isinstance(clip, unreal.AnimSequence), actor.get_name()
        assert clip.get_skeleton() == template.get_skeletal_mesh_asset().get_editor_property("skeleton")
        frames = section.get_end_frame() - section.get_start_frame()
        assert section.get_start_frame() == source.get_playback_start(), actor.get_name()
        assert section.get_end_frame() == source.get_playback_end(), actor.get_name()
        assert clip.get_play_length() * rates.numerator / rates.denominator >= frames - 0.0001, (
            actor.get_name() + " can wrap to the first pose before the exclusive end")
        paths.add(clip.get_path_name())
    assert len(paths) == count, "Two actors share a baked animation asset"
    unreal.log(f"[Bake Selected Physics] PASS {count} clips in {output.get_path_name()}")
    return sorted(paths)


if __name__ == "__main__":
    verify(os.environ["QWT_PHYSICS_SOURCE"], os.environ["QWT_PHYSICS_OUTPUT"],
           int(os.environ["QWT_PHYSICS_COUNT"]))

