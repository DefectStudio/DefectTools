"""Check notification Python exposure and suppression in unattended commandlets."""

import unreal


def verify():
    for cue_name in ("CompileSuccess_Cue", "CompileFailed_Cue"):
        cue = unreal.load_asset(f"/Engine/EditorSounds/Notifications/{cue_name}")
        if not isinstance(cue, unreal.SoundBase):
            raise AssertionError("Native editor build sound is unavailable: " + cue_name)
    for success in (True, False):
        shown = unreal.QuickWidgetToolsNotificationLibrary.show_initialization_result(
            success, "Initialization notification verification", "Unattended verification"
        )
        if shown:
            raise AssertionError("An unattended commandlet must not show a toast or play audio")
    unreal.log("[InitializationNotifications] PASS: Python binding available; headless success/failure notifications and audio suppressed")


if __name__ == "__main__":
    verify()
