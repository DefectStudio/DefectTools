"""Read-only verification that production utilities resolve one configured show."""

import importlib

import unreal
import get_showname


def verify():
    show_name = get_showname.run()
    for module_name in (
        "get_active_shots",
        "get_shot_info",
        "cache_shot_frame_ranges_to_data_assets",
        "shot_subsequence_version_up",
        "build_active_hero_links",
        "build_active_beauty_mp4_dump",
        "hero_latest_render",
    ):
        module = importlib.import_module(module_name)
        resolved = module._find_current_show_name()
        if resolved != show_name:
            raise AssertionError(f"{module_name} resolved {resolved!r}, expected {show_name!r}")
    if show_name:
        assert unreal.EditorAssetLibrary.does_asset_exist(f"/Game/_{show_name}/_showholder")
    unreal.log(f"[ConfiguredShowConsumers] PASS: shared resolver and 7 production utilities agree on {show_name!r}; no project data changed")


if __name__ == "__main__":
    verify()
