"""Test local Dropbox discovery and show pointer calculation without creation."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


SCRIPT_PATH = (
    Path(__file__).resolve().parents[1] / "Content" / "Python" / "dropbox_show_folder.py"
)


class DropboxShowFolderTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.local = self.root / "Profile" / "Local"
        self.roaming = self.root / "Profile" / "Roaming"
        environment = patch.dict(os.environ, {
            "LOCALAPPDATA": str(self.local), "APPDATA": str(self.roaming)
        })
        environment.start()
        self.addCleanup(environment.stop)
        spec = importlib.util.spec_from_file_location("dropbox_show_folder_under_test", SCRIPT_PATH)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def write_config(self, payload, base=None):
        config = (base or self.local) / "Dropbox" / "info.json"
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps(payload), encoding="utf-8-sig")
        return config

    def make_defect(self, parent_name="Team Dropbox"):
        folder = self.root / parent_name / "defect"
        folder.mkdir(parents=True)
        return folder

    def configure_defect(self):
        folder = self.make_defect()
        self.write_config({"business": {"root_path": str(folder.parent)}})
        return folder

    def test_modern_team_root_wins_over_member_folder(self):
        expected = self.make_defect("Team Root")
        member = self.make_defect("Team Root/Member")
        self.write_config({"business": {
            "root_path": str(expected.parent), "path": str(member.parent)
        }})

        self.assertEqual(expected.resolve(), self.module.find_defect_folder())

    def test_legacy_path_is_used_only_when_root_path_absent_or_empty(self):
        expected = self.make_defect()
        for business in ({"path": str(expected.parent)}, {"root_path": "", "path": str(expected.parent)}):
            with self.subTest(business=business):
                self.write_config({"business": business})
                self.assertEqual(expected.resolve(), self.module.find_defect_folder())

    def test_present_invalid_root_never_falls_back_to_member_path(self):
        member = self.make_defect("Member")
        for invalid in (None, False, 42, [], {}, "relative", "   "):
            with self.subTest(root_path=invalid):
                self.write_config({"business": {"root_path": invalid, "path": str(member.parent)}})
                with self.assertRaisesRegex(RuntimeError, "valid absolute work-account root"):
                    self.module.find_defect_folder()

    def test_missing_modern_shared_folder_never_uses_member_defect(self):
        member = self.make_defect("Team Root/Member")
        self.write_config({"business": {
            "root_path": str(member.parent.parent), "path": str(member.parent)
        }})

        with self.assertRaisesRegex(RuntimeError, "folder not found or inaccessible"):
            self.module.find_defect_folder()

    def test_personal_account_is_never_a_fallback(self):
        personal = self.make_defect("Personal Dropbox")
        self.write_config({"personal": {"path": str(personal.parent)}})

        with self.assertRaisesRegex(RuntimeError, "no Dropbox work account configured"):
            self.module.find_defect_folder()

    def test_legacy_member_path_does_not_guess_its_parent(self):
        shared = self.make_defect()
        member = shared.parent / "Member"
        member.mkdir()
        self.write_config({"business": {"path": str(member)}})

        with self.assertRaisesRegex(RuntimeError, "folder not found or inaccessible"):
            self.module.find_defect_folder()

    def test_local_configuration_takes_precedence_over_roaming(self):
        local = self.make_defect("Local Team")
        roaming = self.make_defect("Roaming Team")
        self.write_config({"business": {"path": str(local.parent)}})
        self.write_config({"business": {"path": str(roaming.parent)}}, self.roaming)

        self.assertEqual(local.resolve(), self.module.find_defect_folder())

    def test_malformed_local_configuration_can_use_valid_roaming_configuration(self):
        config = self.write_config({})
        config.write_text("{broken JSON", encoding="utf-8")
        expected = self.make_defect()
        self.write_config({"business": {"path": str(expected.parent)}}, self.roaming)

        self.assertEqual(expected.resolve(), self.module.find_defect_folder())

    def test_configuration_uses_current_users_environment(self):
        first = self.configure_defect()
        second = self.make_defect("Second User Dropbox")
        second_profile = self.root / "Second User" / "Local"
        self.write_config({"business": {"path": str(second.parent)}}, second_profile)

        self.assertEqual(first.resolve(), self.module.find_defect_folder())
        with patch.dict(os.environ, {"LOCALAPPDATA": str(second_profile), "APPDATA": ""}):
            self.assertEqual(second.resolve(), self.module.find_defect_folder())

    def test_missing_configuration_reports_failure(self):
        with self.assertRaisesRegex(RuntimeError, "current user's Dropbox work account"):
            self.module.find_defect_folder()

    def test_malformed_json_and_account_shapes_report_configuration_error(self):
        for payload in ([], {"business": None}, {"business": {"path": "relative"}}):
            with self.subTest(payload=payload):
                config = self.write_config(payload)
                with self.assertRaises(RuntimeError) as caught:
                    self.module.find_defect_folder()
                self.assertIn(str(config), str(caught.exception))
        config.write_text("{invalid", encoding="utf-8")
        with self.assertRaises(RuntimeError) as caught:
            self.module.find_defect_folder()
        self.assertIn(str(config), str(caught.exception))

    def test_defect_must_be_a_directory(self):
        team = self.root / "Team"
        team.mkdir()
        (team / "defect").write_text("not a folder", encoding="utf-8")
        self.write_config({"business": {"path": str(team)}})

        with self.assertRaisesRegex(RuntimeError, "folder not found or inaccessible"):
            self.module.find_defect_folder()

    def test_show_folder_follows_external_naming_and_preserves_underscores(self):
        defect = self.configure_defect()
        expected = defect / "my_cool_show"
        expected.mkdir()
        (defect / "mycoolshow").mkdir()

        result = self.module.resolve_show_folder("  My_Cool--Show!!  ")

        self.assertIsInstance(result, Path)
        self.assertTrue(result.is_absolute())
        self.assertEqual(expected.resolve(), result)

    def test_show_folder_can_retain_supplied_letter_case(self):
        defect = self.configure_defect()
        expected = defect / "S3Bishop"
        expected.mkdir()

        self.assertEqual(expected.resolve(), self.module.resolve_show_folder("S3Bishop"))

    def test_missing_show_folder_returns_pointer_without_creating_anything(self):
        defect = self.configure_defect()
        with patch.object(Path, "mkdir", side_effect=AssertionError("Must not create show folders")):
            result = self.module.resolve_show_folder("Missing_Show")

        self.assertEqual(defect.resolve() / "missing_show", result)
        self.assertTrue(result.is_absolute())
        self.assertFalse(result.exists())
        self.assertEqual([], list(defect.iterdir()))

    def test_show_pointer_still_requires_configured_shared_defect_root(self):
        with self.assertRaisesRegex(RuntimeError, "current user's Dropbox work account"):
            self.module.resolve_show_folder("Missing_Show")

    def test_existing_file_cannot_be_used_as_show_folder(self):
        defect = self.configure_defect()
        collision = defect / "my_show"
        collision.write_text("Keep this file", encoding="utf-8")

        with self.assertRaisesRegex(RuntimeError, "not a directory"):
            self.module.resolve_show_folder("My Show")

        self.assertEqual("Keep this file", collision.read_text(encoding="utf-8"))

    def test_existing_show_folder_without_manifest_stays_untouched(self):
        defect = self.configure_defect()
        show = defect / "my_show"
        show.mkdir()
        with patch.object(Path, "write_text", side_effect=AssertionError("Must not create a manifest")):
            self.assertEqual(show.resolve(), self.module.resolve_show_folder("My Show"))

        self.assertEqual([], list(show.iterdir()))

    def test_public_slug_matches_production_filesystem_convention(self):
        examples = {
            "  My Cool--Show!!  ": "my_cool_show",
            "_S3_Bishop_": "s3_bishop",
            "Nightfall": "nightfall",
            "\u212a": "k",
        }
        for raw_name, expected in examples.items():
            with self.subTest(raw_name=raw_name):
                self.assertEqual(expected, self.module.sanitize_show_folder_name(raw_name))

    def test_matching_existing_manifest_is_accepted(self):
        defect = self.configure_defect()
        show = defect / "my_show"
        show.mkdir()
        manifest = show / "_show_manifest.json"
        manifest.write_text(json.dumps({"ShowName": "my_show"}), encoding="utf-8")

        self.assertEqual(show.resolve(), self.module.resolve_show_folder("My Show"))

    def test_wrong_or_malformed_manifest_is_rejected(self):
        defect = self.configure_defect()
        show = defect / "my_show"
        show.mkdir()
        manifest = show / "_show_manifest.json"
        for text in ("{invalid", json.dumps({"ShowName": "another_show"}), "{}", "[]"):
            with self.subTest(manifest=text):
                manifest.write_text(text, encoding="utf-8")
                with self.assertRaises(RuntimeError) as caught:
                    self.module.resolve_show_folder("My Show")
                self.assertIn(str(manifest), str(caught.exception))

    def test_invalid_show_names_fail_before_dropbox_discovery(self):
        with patch.object(self.module, "find_defect_folder") as discover:
            for name in (None, "", "   ", "_--_", "!!!"):
                with self.subTest(name=name):
                    with self.assertRaises(ValueError):
                        self.module.resolve_show_folder(name)
            discover.assert_not_called()


if __name__ == "__main__":
    unittest.main()
