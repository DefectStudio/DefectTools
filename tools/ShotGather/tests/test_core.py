"""Behavior tests for the portable manifest-driven ShotGather core.

Generated fixtures and copied media stay under SHOTGATHER_TEST_DIR or TEMP.
Run from the ShotGather folder with:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

APP_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_ROOT))
from shotgather import core

CACHE_ROOT = Path(os.environ.get("SHOTGATHER_TEST_DIR", str(Path(tempfile.gettempdir()) / "ShotGather-tests")))


class ShotGatherCoreTests(unittest.TestCase):
    def setUp(self):
        CACHE_ROOT.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="shotgather-core-", dir=CACHE_ROOT)
        self.addCleanup(self.temp.cleanup)
        self.dropbox_root = Path(self.temp.name) / "defect"
        self.show_root = self.dropbox_root / "demo"
        self.sequences_root = self.show_root / "sequences"
        self.sequences_root.mkdir(parents=True)
        self.clock = datetime(2026, 12, 11, 12, 34)

    def row(self, name, order, active=True, **overrides):
        sequence = name.split("_", 1)[0]
        result = {
            "order": order,
            "show_name": "demo",
            "sequence_name": sequence,
            "shot_name": name,
            "start_frame": 1001,
            "end_frame": 1100,
            "level_path": "/Game/Maps/Test.Test",
            "is_active": active,
            "is_active_value": 1 if active is True else 0,
        }
        result.update(overrides)
        return result

    def manifest(self, sequence, rows, filename=None, **overrides):
        sequence_root = self.sequences_root / sequence
        sequence_root.mkdir(parents=True, exist_ok=True)
        path = sequence_root / (filename or f"{sequence.lower()}_sequence_shots_manifest.json")
        data = {
            "schema_version": "1.0.0",
            "manifest_type": "sequence_shots_manifest",
            "pipeline_tool": "QuickWidgetTools",
            "pipeline_script": "export_sequences_manifest.py",
            "generated_utc": "2026-12-11T08:49:09+00:00",
            "show_name": "demo",
            "sequence_name": sequence,
            "sequences_root_path": "Z:/old-machine/defect/demo/sequences",
            "sequence_output_path": f"Z:/old-machine/defect/demo/sequences/{sequence}",
            "output_path": f"Z:/old-machine/defect/demo/sequences/{sequence}",
            "shot_count": len(rows),
            "active_shot_count": sum(row.get("is_active") is True for row in rows),
            "inactive_shot_count": sum(row.get("is_active") is not True for row in rows),
            "shots": rows,
        }
        data.update(overrides)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return path

    def render(self, name, filename=None, data=b"fake-review-media", mtime=100):
        sequence = name.split("_", 1)[0]
        folder = self.sequences_root / sequence / name / "lite" / "unreal" / "_output"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (filename or f"{name}_beauty_v001.mp4")
        path.write_bytes(data)
        os.utime(path, (mtime, mtime))
        return path

    def load(self):
        return core.load_show(self.show_root)

    def plan(self, extension="mp4", **kwargs):
        return core.scan_renders(self.load(), extension, **kwargs)

    def bypass_plan(self, extension="mp4", **kwargs):
        return core.scan_renders(core.load_show(self.show_root, bypass_manifests=True), extension, **kwargs)

    def output_media(self, result):
        if not result.output_folder:
            return []
        return sorted(
            path for path in Path(result.output_folder).iterdir()
            if path.is_file() and path.suffix.lower() in {".mp4", ".mov"}
        )

    def rejected(self):
        with self.assertRaises(core.ManifestError):
            self.load()

    def test_full_shot_identity_preserves_section_000_and_001(self):
        self.manifest("PVP", [
            self.row("PVP_000_0050", 2001, False),
            self.row("PVP_001_0050", 2000, True),
        ])
        self.render("PVP_000_0050", data=b"inactive-section-zero")
        expected = self.render("PVP_001_0050", data=b"active-section-one")
        loaded = self.load()
        self.assertEqual({shot.name for shot in loaded.shots}, {"PVP_000_0050", "PVP_001_0050"})
        entries = self.plan().active_entries
        self.assertEqual([entry.shot.name for entry in entries], ["PVP_001_0050"])
        self.assertEqual(Path(entries[0].source), expected)

    def test_two_active_sections_with_same_last_number_stay_distinct(self):
        self.manifest("PVP", [
            self.row("PVP_001_0050", 2001),
            self.row("PVP_000_0050", 2000),
        ])
        zero = self.render("PVP_000_0050")
        one = self.render("PVP_001_0050")
        entries = self.plan().entries
        self.assertEqual([entry.shot.name for entry in entries], ["PVP_000_0050", "PVP_001_0050"])
        self.assertEqual([Path(entry.source) for entry in entries], [zero, one])

    def test_relocated_root_ignores_absolute_manifest_output_paths(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        expected = self.render("POD_000_0050")
        loaded = self.load()
        self.assertEqual(Path(loaded.shots[0].output_folder), expected.parent)
        self.assertEqual(Path(self.plan().entries[0].source), expected)

    def test_false_boolean_does_not_activate_shot(self):
        self.manifest("PVP", [
            self.row("PVP_000_0050", 2000, False),
            self.row("PVP_001_0050", 2001, True),
        ])
        self.render("PVP_000_0050")
        self.render("PVP_001_0050")
        self.assertEqual([entry.shot.name for entry in self.plan().active_entries], ["PVP_001_0050"])

    def test_false_string_is_never_treated_as_truthy_active(self):
        self.manifest("PVP", [self.row("PVP_000_0050", 2000, "false")])
        self.render("PVP_000_0050")
        try:
            loaded = self.load()
        except (ValueError, TypeError):
            return  # Strict schema rejection is also safe.
        self.assertFalse(any(shot.active for shot in loaded.shots))
        self.assertEqual(len(core.scan_renders(loaded, "mp4").active_entries), 0)

    def test_updated_proposal_json_is_not_loaded(self):
        canonical = self.manifest("PVP", [self.row("PVP_000_0050", 2000, False)])
        self.manifest("PVP", [self.row("PVP_001_0050", 1000, True)],
                      filename="pvp_sequence_shots_manifest_updated.json")
        loaded = self.load()
        self.assertEqual([shot.name for shot in loaded.shots], ["PVP_000_0050"])
        self.assertEqual([Path(path) for path in loaded.manifests], [canonical])

    def test_malformed_updated_proposal_does_not_poison_valid_manifest(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        bad = self.sequences_root / "POD" / "pod_sequence_shots_manifest_updated.json"
        bad.write_text("{not valid json", encoding="utf-8")
        self.assertEqual([shot.name for shot in self.load().shots], ["POD_000_0050"])

    def test_duplicate_full_shot_identity_is_rejected(self):
        self.manifest("PVP", [
            self.row("PVP_001_0050", 2000, False),
            self.row("PVP_001_0050", 2001, True),
        ])
        self.rejected()

    def test_malformed_canonical_manifest_is_rejected(self):
        path = self.manifest("POD", [self.row("POD_000_0050", 1000)])
        path.write_text("{invalid json", encoding="utf-8")
        self.rejected()

    def test_bad_active_value_is_rejected(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000, "definitely-maybe")])
        self.rejected()

    def test_missing_order_is_rejected(self):
        row = self.row("POD_000_0050", 1000)
        del row["order"]
        self.manifest("POD", [row])
        self.rejected()

    def test_boolean_order_is_rejected(self):
        self.manifest("POD", [self.row("POD_000_0050", True)])
        self.rejected()

    def test_shot_name_cannot_escape_selected_root(self):
        self.manifest("POD", [self.row("POD_000_0050/../../other", 1000)])
        self.rejected()

    def test_row_from_other_sequence_is_rejected(self):
        self.manifest("POD", [self.row("PVP_001_0050", 1000)])
        self.rejected()

    def test_newest_mtime_wins_over_highest_version(self):
        self.manifest("PVP", [self.row("PVP_001_0050", 2000)])
        self.render("PVP_001_0050", "PVP_001_0050_beauty_v099.mp4", mtime=100)
        expected = self.render("PVP_001_0050", "PVP_001_0050_beauty_v002.mp4", mtime=200)
        self.assertEqual(Path(self.plan().entries[0].source), expected)

    def test_mp4_and_mov_are_selected_separately(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        mp4 = self.render("POD_000_0050", "POD_000_0050_beauty_v001.mp4", mtime=100)
        mov = self.render("POD_000_0050", "POD_000_0050_beauty_v001.mov", mtime=200)
        self.assertEqual(Path(self.plan("mp4").entries[0].source), mp4)
        self.assertEqual(Path(self.plan("mov").entries[0].source), mov)

    def test_extension_and_beauty_match_are_case_insensitive(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        expected = self.render("POD_000_0050", "POD_000_0050_BEAUTY_v001.MP4")
        self.assertEqual(Path(self.plan("MP4").entries[0].source), expected)

    def test_nonbeauty_and_nested_render_files_are_not_selected(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        expected = self.render("POD_000_0050", "POD_000_0050_beauty_v001.mp4", mtime=100)
        self.render("POD_000_0050", "POD_000_0050_LightingOnly_v001.mp4", mtime=400)
        nested = expected.parent / "archive"
        nested.mkdir()
        candidate = nested / "POD_000_0050_beauty_v099.mp4"
        candidate.write_bytes(b"nested-render")
        os.utime(candidate, (500, 500))
        self.assertEqual(Path(self.plan().entries[0].source), expected)

    def test_global_order_uses_manifest_numbers_across_sequences(self):
        rows = [
            ("TOR", self.row("TOR_000_0050", 3000)),
            ("PVP", self.row("PVP_001_0050", 2000)),
            ("EVO", self.row("EVO_000_0010", 1)),
            ("POD", self.row("POD_000_0050", 1000)),
        ]
        for sequence, row in rows:
            self.manifest(sequence, [row])
            self.render(row["shot_name"])
        self.assertEqual(
            [(entry.shot.order, entry.shot.name) for entry in self.plan().entries],
            [(1, "EVO_000_0010"), (1000, "POD_000_0050"),
             (2000, "PVP_001_0050"), (3000, "TOR_000_0050")],
        )

    def test_development_zzz_sequence_is_excluded(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        self.manifest("ZZZ", [self.row("ZZZ_000_0050", 0)])
        self.render("POD_000_0050")
        self.render("ZZZ_000_0050")
        self.assertEqual([entry.shot.name for entry in self.plan().entries], ["POD_000_0050"])

    def test_missing_render_folders_and_beauty_files_are_reported(self):
        self.manifest("PVP", [
            self.row("PVP_000_0050", 2000),
            self.row("PVP_001_0050", 2001),
        ])
        self.render("PVP_001_0050", "PVP_001_0050_other.mp4")
        plan = self.plan()
        self.assertEqual(len(plan.entries), 2)
        self.assertTrue(all(entry.source is None for entry in plan.entries))
        self.assertTrue(all(entry.status for entry in plan.entries))

    def test_discover_shows_excludes_unrelated_root_directories(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        (self.dropbox_root / "assets").mkdir()
        (self.dropbox_root / "global").mkdir()
        shows = {Path(path) for path in core.discover_shows(self.dropbox_root)}
        self.assertIn(self.show_root, shows)
        self.assertNotIn(self.dropbox_root / "assets", shows)
        self.assertNotIn(self.dropbox_root / "global", shows)

    def test_gather_copies_only_active_sources_and_prefixes_full_order(self):
        self.manifest("PVP", [
            self.row("PVP_000_0050", 2001, False),
            self.row("PVP_001_0050", 2000, True),
        ])
        self.render("PVP_000_0050", data=b"inactive")
        source = self.render("PVP_001_0050", data=b"active")
        result = core.gather(self.plan(), now=self.clock)
        copied = self.output_media(result)
        self.assertEqual(len(copied), 1)
        self.assertEqual(copied[0].name, "2000_" + source.name)
        self.assertEqual(copied[0].read_bytes(), b"active")
        self.assertFalse(result.cancelled)
        self.assertTrue(Path(result.output_folder).is_relative_to(self.sequences_root / "_output"))

    def test_order_prefix_has_three_digit_minimum_without_truncating_large_values(self):
        self.manifest("EVO", [self.row("EVO_000_0010", 1)])
        self.manifest("TOR", [self.row("TOR_000_0050", 3000)])
        evo = self.render("EVO_000_0010")
        tor = self.render("TOR_000_0050")
        result = core.gather(self.plan(), now=self.clock)
        self.assertEqual({path.name for path in self.output_media(result)},
                         {"001_" + evo.name, "3000_" + tor.name})

    def test_repeated_gather_never_overwrites_existing_review_media(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        source = self.render("POD_000_0050", data=b"first-review", mtime=100)
        first = core.gather(self.plan(), now=self.clock)
        first_media = self.output_media(first)
        self.assertEqual(len(first_media), 1)
        original = first_media[0]
        source.write_bytes(b"second-review")
        os.utime(source, (200, 200))
        second = core.gather(self.plan(), now=self.clock)
        second_media = self.output_media(second)
        self.assertEqual(original.read_bytes(), b"first-review")
        self.assertTrue(any(path.read_bytes() == b"second-review" for path in second_media))
        self.assertTrue(all(path != source for path in second_media))

    def test_conflicting_active_fields_are_rejected(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000, True, is_active_value=0)])
        self.rejected()

    def test_missing_both_active_fields_is_rejected(self):
        row = self.row("POD_000_0050", 1000)
        del row["is_active"]
        del row["is_active_value"]
        self.manifest("POD", [row])
        self.rejected()

    def test_legacy_active_value_only_is_supported(self):
        row = self.row("POD_000_0050", 1000, False)
        del row["is_active"]
        self.manifest("POD", [row])
        self.assertFalse(self.load().shots[0].active)

    def test_header_sequence_mismatch_is_rejected(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)], sequence_name="PVP")
        self.rejected()

    def test_invalid_manifest_type_is_rejected(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)], manifest_type="some_other_data")
        self.rejected()

    def test_tied_orders_warn_without_merging_full_shot_identities(self):
        self.manifest("PVP", [
            self.row("PVP_001_0050", 2000),
            self.row("PVP_000_0050", 2000),
        ])
        loaded = self.load()
        self.assertEqual([shot.name for shot in loaded.shots], ["PVP_000_0050", "PVP_001_0050"])
        self.assertTrue(any("2000" in warning for warning in loaded.warnings))

    def test_invalid_media_extension_is_rejected(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        with self.assertRaises(ValueError):
            self.plan("exr")

    def test_gather_reselects_newest_source_after_preview(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        old = self.render("POD_000_0050", "POD_000_0050_beauty_v099.mp4", b"old-preview", 100)
        plan = self.plan()
        self.assertEqual(Path(plan.active_entries[0].source), old)
        latest = self.render("POD_000_0050", "POD_000_0050_beauty_v001.mp4", b"new-render", 200)
        result = core.gather(plan, now=self.clock)
        self.assertEqual(len(result.copied), 1)
        self.assertEqual(Path(result.copied[0].source), latest)
        self.assertEqual(Path(result.copied[0].destination).read_bytes(), b"new-render")

    def test_source_removed_after_preview_is_reported_without_partial_media(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        source = self.render("POD_000_0050")
        plan = self.plan()
        source.unlink()
        result = core.gather(plan, now=self.clock)
        self.assertEqual(len(result.copied), 0)
        self.assertEqual(self.output_media(result), [])
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(result.issues[0].shot_name, "POD_000_0050")

    def test_copy_failure_cleans_destination_and_continues(self):
        self.manifest("POD", [
            self.row("POD_000_0050", 1000),
            self.row("POD_000_0100", 1001),
        ])
        self.render("POD_000_0050", data=b"first-copy")
        self.render("POD_000_0100", data=b"second-copy")
        original_copystat = core.shutil.copystat
        calls = 0

        def fail_first_copystat(source, destination):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise PermissionError("fixture metadata-copy failure")
            return original_copystat(source, destination)

        with mock.patch.object(core.shutil, "copystat", side_effect=fail_first_copystat):
            result = core.gather(self.plan(), now=self.clock)
        self.assertEqual([item.shot.name for item in result.copied], ["POD_000_0100"])
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(result.issues[0].category, "copy_failed")
        self.assertEqual([path.read_bytes() for path in self.output_media(result)], [b"second-copy"])

    def test_cancel_before_gather_creates_no_output(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        self.render("POD_000_0050")
        result = core.gather(self.plan(), now=self.clock, cancel=lambda: True)
        self.assertTrue(result.cancelled)
        self.assertEqual(len(result.copied), 0)
        self.assertFalse(Path(result.output_folder).exists())
        self.assertIsNone(result.report_path)

    def test_cancel_during_copy_removes_partial_current_file(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        self.render("POD_000_0050", data=b"X" * (9 * 1024 * 1024))
        output_root = self.sequences_root / "_output"

        def cancel_after_first_write():
            return any(path.stat().st_size > 0 for path in output_root.rglob("*.mp4"))

        result = core.gather(self.plan(), now=self.clock, cancel=cancel_after_first_write)
        self.assertTrue(result.cancelled)
        self.assertEqual(len(result.copied), 0)
        self.assertEqual(self.output_media(result), [])

    def test_cancel_between_shots_keeps_completed_copy(self):
        self.manifest("POD", [
            self.row("POD_000_0050", 1000),
            self.row("POD_000_0100", 1001),
        ])
        self.render("POD_000_0050", data=b"first-copy")
        self.render("POD_000_0100", data=b"second-copy")
        cancelled = False

        def completed_first(current, total, name):
            nonlocal cancelled
            if current == 1:
                cancelled = True

        result = core.gather(self.plan(), now=self.clock,
                             cancel=lambda: cancelled, progress=completed_first)
        self.assertTrue(result.cancelled)
        self.assertEqual([item.shot.name for item in result.copied], ["POD_000_0050"])
        self.assertEqual([path.read_bytes() for path in self.output_media(result)], [b"first-copy"])

    def test_scan_cancellation_is_reported(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        with self.assertRaises(core._Cancelled):
            self.plan(cancel=lambda: True)

    def test_gather_report_records_copies_and_missing_media(self):
        self.manifest("POD", [
            self.row("POD_000_0050", 1000),
            self.row("POD_000_0100", 1001),
        ])
        source = self.render("POD_000_0050", data=b"review")
        result = core.gather(self.plan(), now=self.clock, write_report=True)
        payload = json.loads(Path(result.report_path).read_text(encoding="utf-8"))
        self.assertEqual(payload["active_shot_count"], 2)
        self.assertEqual(payload["copied_count"], 1)
        self.assertEqual(payload["copied"][0]["order"], 1000)
        self.assertEqual(Path(payload["copied"][0]["source"]), source)
        self.assertEqual(payload["issues"][0]["shot"], "POD_000_0100")

    def test_reports_are_off_by_default(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        self.render("POD_000_0050")
        result = core.gather(self.plan(), now=self.clock)
        self.assertEqual(len(result.copied), 1)
        self.assertIsNone(result.report_path)
        self.assertEqual(list(result.output_folder.glob("*.json")), [])

    def test_default_gather_keeps_existing_report_without_writing_another(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        self.render("POD_000_0050")
        first = core.gather(self.plan(), now=self.clock, write_report=True)
        original_report = first.report_path.read_bytes()
        second = core.gather(self.plan(), now=self.clock)
        self.assertIsNone(second.report_path)
        self.assertEqual(list(second.output_folder.glob("*.json")), [first.report_path])
        self.assertEqual(first.report_path.read_bytes(), original_report)

    def test_bypass_works_without_any_manifests_and_preserves_sections(self):
        zero = self.render("PVP_000_0050", data=b"zero")
        one = self.render("PVP_001_0050", data=b"one")
        loaded = core.load_show(self.show_root, bypass_manifests=True)
        self.assertTrue(loaded.bypass_manifests)
        self.assertEqual(loaded.manifests, ())
        self.assertEqual([shot.name for shot in loaded.shots], ["PVP_000_0050", "PVP_001_0050"])
        self.assertTrue(all(shot.manifest_path is None for shot in loaded.shots))
        plan = self.bypass_plan()
        self.assertTrue(plan.bypass_manifests)
        self.assertEqual([entry.source for entry in plan.active_entries], [zero, one])

    def test_bypass_ignores_inactive_status_and_unlisted_shots(self):
        self.manifest("PVP", [self.row("PVP_000_0050", 2000, False)])
        self.render("PVP_000_0050")
        self.render("PVP_001_0050")
        plan = self.bypass_plan()
        self.assertEqual({entry.shot.name for entry in plan.active_entries},
                         {"PVP_000_0050", "PVP_001_0050"})
        result = core.gather(plan, now=self.clock)
        self.assertEqual(len(result.copied), 2)

    def test_bypass_never_parses_malformed_or_stale_json(self):
        path = self.manifest("POD", [self.row("POD_000_0050", 1000, False)])
        path.write_text("{malformed", encoding="utf-8")
        self.manifest("POD", [self.row("POD_000_9999", 9000)],
                      filename="pod_sequence_shots_manifest_updated.json")
        self.render("POD_000_0050")
        with mock.patch.object(core.json, "loads", side_effect=AssertionError("Bypass parsed JSON")):
            loaded = core.load_show(self.show_root, bypass_manifests=True)
        self.assertEqual([shot.name for shot in loaded.shots], ["POD_000_0050"])

    def test_bypass_includes_valid_development_sequence_shot_folders(self):
        self.render("POD_000_0050")
        self.render("ZZZ_001_0050")
        self.render("XXX_000_0100")
        self.assertEqual({entry.shot.name for entry in self.bypass_plan().entries},
                         {"POD_000_0050", "ZZZ_001_0050", "XXX_000_0100"})

    def test_bypass_ignores_nonshot_and_wrong_sequence_folders(self):
        self.render("PVP_000_0050")
        for name in ("PVP_000_0050_Data", "PVP_000_0050_archive", "POD_000_0050", "_output"):
            (self.sequences_root / "PVP" / name).mkdir()
        self.assertEqual([shot.name for shot in self.bypass_plan().manifest.shots], ["PVP_000_0050"])

    def test_bypass_chooses_immediate_latest_beauty_mp4_not_latestmp4_subfolder(self):
        self.render("EVO_000_0010", "EVO_000_0010_beauty_v030.mp4", b"older-mtime", 100)
        expected = self.render("EVO_000_0010", "EVO_000_0010_beauty_v029.mp4", b"latest-direct", 200)
        self.render("EVO_000_0010", "EVO_000_0010_LightingOnly_v999.mp4", b"nonbeauty", 500)
        nested = expected.parent / "_latestmp4"
        nested.mkdir()
        candidate = nested / "EVO_000_0010_beauty_v999.mp4"
        candidate.write_bytes(b"nested-must-not-copy")
        os.utime(candidate, (999, 999))
        self.assertEqual(self.bypass_plan().entries[0].source, expected)
        result = core.gather(self.bypass_plan(), now=self.clock)
        self.assertEqual([path.name for path in self.output_media(result)], [expected.name])
        self.assertEqual(self.output_media(result)[0].read_bytes(), b"latest-direct")

    def test_bypass_forces_mp4_even_if_mov_was_selected(self):
        expected = self.render("POD_000_0050", "POD_000_0050_beauty_v001.mp4", b"mp4", 100)
        self.render("POD_000_0050", "POD_000_0050_beauty_v002.mov", b"mov", 200)
        plan = self.bypass_plan("mov")
        self.assertEqual(plan.extension, "mp4")
        self.assertEqual(plan.entries[0].source, expected)
        result = core.gather(plan, now=self.clock)
        self.assertTrue(result.output_folder.name.endswith("heroMP4s"))
        self.assertEqual([path.name for path in self.output_media(result)], [expected.name])

    def test_bypass_keeps_original_basename_without_order_prefix(self):
        source = self.render("PVP_001_0050", "PVP_001_0050_beauty_v029.mp4", b"source")
        result = core.gather(self.bypass_plan(), now=self.clock)
        self.assertEqual(result.copied[0].destination.name, source.name)
        self.assertEqual(result.copied[0].destination.read_bytes(), source.read_bytes())
        self.assertIsNone(result.report_path)
        self.assertEqual(list(result.output_folder.glob("*.json")), [])

    def test_bypass_same_minute_rerun_uses_fresh_folder_not_renamed_media(self):
        source = self.render("POD_000_0050", data=b"first-review")
        first = core.gather(self.bypass_plan(), now=self.clock)
        source.write_bytes(b"second-review")
        second = core.gather(self.bypass_plan(), now=self.clock)
        self.assertNotEqual(first.output_folder, second.output_folder)
        self.assertEqual(second.output_folder.name, first.output_folder.name + "_02")
        self.assertEqual(first.copied[0].destination.name, source.name)
        self.assertEqual(second.copied[0].destination.name, source.name)
        self.assertEqual(first.copied[0].destination.read_bytes(), b"first-review")
        self.assertEqual(second.copied[0].destination.read_bytes(), b"second-review")

    def test_bypass_basename_collision_is_skipped_without_rename_or_overwrite(self):
        self.render("PVP_000_0050", "beauty_v001.mp4", b"first-shot")
        self.render("PVP_001_0050", "beauty_v001.mp4", b"second-shot")
        result = core.gather(self.bypass_plan(), now=self.clock)
        media = self.output_media(result)
        self.assertEqual([path.name for path in media], ["beauty_v001.mp4"])
        self.assertEqual(media[0].read_bytes(), b"first-shot")
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(result.issues[0].category, "filename_collision")
        self.assertEqual(result.issues[0].shot_name, "PVP_001_0050")

    def test_bypass_missing_output_is_reported_without_blocking_other_shots(self):
        self.render("POD_000_0050")
        (self.sequences_root / "POD" / "POD_000_0100").mkdir()
        result = core.gather(self.bypass_plan(), now=self.clock)
        self.assertEqual(len(result.copied), 1)
        self.assertEqual([(issue.category, issue.shot_name) for issue in result.issues],
                         [("missing_folder", "POD_000_0100")])

    def test_bypass_explicit_report_has_no_invented_manifest_order_or_active_status(self):
        self.render("PVP_001_0050")
        plan = self.bypass_plan()
        result = core.gather(plan, now=self.clock, write_report=True)
        payload = json.loads(result.report_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["mode"], "all_shots")
        self.assertEqual(payload["manifest_paths"], [])
        self.assertIsNone(payload["active_shot_count"])
        self.assertEqual(payload["included_shot_count"], 1)
        self.assertIsNone(payload["copied"][0]["order"])
        summary = core.plan_summary(plan)
        self.assertEqual(summary["sequences"], 1)
        self.assertIsNone(summary["active"])
        self.assertIsNone(summary["entries"][0]["order"])
        self.assertIsNone(summary["entries"][0]["active"])

    def test_bypass_cancellation_removes_partial_unchanged_filename(self):
        source = self.render("POD_000_0050", data=b"X" * (9 * 1024 * 1024))
        output_root = self.sequences_root / "_output"
        def cancel_after_first_write():
            return any(path.stat().st_size > 0 for path in output_root.rglob("*.mp4"))
        result = core.gather(self.bypass_plan(), now=self.clock, cancel=cancel_after_first_write)
        self.assertTrue(result.cancelled)
        self.assertEqual(result.copied, ())
        self.assertFalse((result.output_folder / source.name).exists())
        self.assertIsNone(result.report_path)

    def test_manifest_mode_is_still_default_and_requires_canonical_json(self):
        self.render("POD_000_0050")
        with self.assertRaises(core.ManifestError):
            self.load()
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        self.assertFalse(self.load().bypass_manifests)
        self.assertFalse(self.plan().bypass_manifests)

    def test_prepare_plan_loads_order_and_active_rows_without_render_io(self):
        self.manifest("PVP", [
            self.row("PVP_000_0050", 2001, False),
            self.row("PVP_001_0050", 2000, True),
        ])
        loaded = self.load()
        with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Unexpected render scan")), \
                mock.patch.object(Path, "iterdir", side_effect=AssertionError("Unexpected directory listing")), \
                mock.patch.object(Path, "stat", side_effect=AssertionError("Unexpected file metadata lookup")):
            plan = core.prepare_plan(loaded, "MP4")
        self.assertFalse(plan.scanned)
        self.assertEqual(plan.extension, "mp4")
        self.assertEqual([entry.shot.name for entry in plan.entries], ["PVP_001_0050", "PVP_000_0050"])
        self.assertEqual([entry.status for entry in plan.entries], ["unscanned", "inactive"])
        self.assertTrue(all(entry.source is None and entry.size == 0 for entry in plan.entries))
        self.assertEqual(plan.manifest, loaded)
        self.assertFalse(any(shot.output_folder.exists() for shot in loaded.shots))

    def test_prepare_bypass_plan_does_not_inspect_render_folders_and_forces_mp4(self):
        for name in ("PVP_000_0050", "PVP_001_0050"):
            (self.sequences_root / "PVP" / name).mkdir(parents=True)
        loaded = core.load_show(self.show_root, bypass_manifests=True)
        with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Unexpected render scan")), \
                mock.patch.object(Path, "iterdir", side_effect=AssertionError("Unexpected directory listing")), \
                mock.patch.object(Path, "stat", side_effect=AssertionError("Unexpected file metadata lookup")):
            plan = core.prepare_plan(loaded, "mov")
        self.assertTrue(plan.bypass_manifests)
        self.assertFalse(plan.scanned)
        self.assertEqual(plan.extension, "mp4")
        self.assertEqual([entry.status for entry in plan.entries], ["unscanned", "unscanned"])
        self.assertTrue(all(entry.source is None for entry in plan.entries))
        self.assertFalse(any(shot.output_folder.exists() for shot in loaded.shots))

    def test_prepare_plan_validates_normal_format_without_scanning(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        with mock.patch.object(core, "_scan_one", side_effect=AssertionError("Unexpected render scan")):
            self.assertEqual(core.prepare_plan(self.load(), ".MOV").extension, "mov")
            with self.assertRaises(ValueError):
                core.prepare_plan(self.load(), "avi")

    def test_unscanned_summary_does_not_claim_shots_are_missing(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        plan = core.prepare_plan(self.load())
        summary = core.plan_summary(plan)
        self.assertFalse(summary["scanned"])
        self.assertEqual(summary["active"], 1)
        self.assertEqual(summary["included"], 1)
        self.assertIsNone(summary["ready"])
        self.assertIsNone(summary["missing"])
        self.assertIsNone(summary["bytes"])
        self.assertEqual(summary["entries"][0]["status"], "unscanned")

    def test_unscanned_bypass_summary_does_not_invent_manifest_status(self):
        (self.sequences_root / "PVP" / "PVP_001_0050").mkdir(parents=True)
        summary = core.plan_summary(core.prepare_plan(core.load_show(self.show_root, bypass_manifests=True)))
        self.assertEqual(summary["mode"], "all_shots")
        self.assertFalse(summary["scanned"])
        self.assertIsNone(summary["active"])
        self.assertIsNone(summary["entries"][0]["order"])
        self.assertIsNone(summary["entries"][0]["active"])
        self.assertIsNone(summary["missing"])

    def test_explicit_scan_replaces_unscanned_status_with_available_or_missing(self):
        self.manifest("PVP", [self.row("PVP_000_0050", 2000), self.row("PVP_001_0050", 2001)])
        loaded = self.load()
        pending = core.prepare_plan(loaded)
        expected = self.render("PVP_000_0050", data=b"render-created-after-list-load")
        scanned = core.scan_renders(loaded)
        self.assertFalse(pending.scanned)
        self.assertTrue(scanned.scanned)
        self.assertEqual([entry.status for entry in scanned.entries], ["ready", "missing_folder"])
        self.assertEqual(scanned.entries[0].source, expected)
        summary = core.plan_summary(scanned)
        self.assertTrue(summary["scanned"])
        self.assertEqual(summary["ready"], 1)
        self.assertEqual(summary["missing"], 1)
        self.assertEqual(summary["bytes"], len(b"render-created-after-list-load"))

    def test_gather_accepts_unscanned_plan_and_selects_current_source(self):
        self.manifest("POD", [self.row("POD_000_0050", 1000)])
        pending = core.prepare_plan(self.load())
        source = self.render("POD_000_0050", data=b"new-render-after-list-load")
        result = core.gather(pending, now=self.clock)
        self.assertEqual(len(result.copied), 1)
        self.assertEqual(result.copied[0].source, source)
        self.assertEqual(result.copied[0].destination.name, "1000_" + source.name)
        self.assertEqual(result.copied[0].destination.read_bytes(), b"new-render-after-list-load")
        self.assertIsNone(result.report_path)

    def test_gather_accepts_unscanned_bypass_plan_without_renaming(self):
        (self.sequences_root / "PVP" / "PVP_001_0050").mkdir(parents=True)
        pending = core.prepare_plan(core.load_show(self.show_root, bypass_manifests=True), "mov")
        source = self.render("PVP_001_0050", "PVP_001_0050_beauty_v029.mp4", b"direct-latest")
        nested = source.parent / "_latestmp4"
        nested.mkdir()
        (nested / "PVP_001_0050_beauty_v999.mp4").write_bytes(b"must-not-copy")
        result = core.gather(pending, now=self.clock)
        self.assertEqual(result.copied[0].destination.name, source.name)
        self.assertEqual(result.copied[0].destination.read_bytes(), b"direct-latest")
        self.assertIsNone(result.report_path)


if __name__ == "__main__":
    unittest.main()

