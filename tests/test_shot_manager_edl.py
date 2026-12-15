from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

from portable_pipe_tools.show_manager.shot_manager_core import (
    COLUMN_TITLES,
    EDL_EMPTY_DISPLAY,
    ShotManagerApp,
    ShotRow,
    ResolveTimelineSelectionRequired,
    apply_edl_sequence_comparison,
    build_updated_sequence_manifest,
    calculate_estimated_frames_cut,
    calculate_edl_proposed_range,
    export_edl_updates_to_sequence_manifest,
    format_edl_frame_ranges,
    format_shot_frame_range,
    parse_resolve_edl_xml,
    refresh_edl_proposed_range,
    find_shot_folders,
    SequenceManifestError,
)


def _shot_row(shot_name: str, order: int, is_active: bool) -> ShotRow:
    sequence_name, major_number, minor_number = shot_name.split("_")
    return ShotRow(
        order=order,
        sequence=sequence_name,
        shot_name=shot_name,
        shot_path=Path(sequence_name) / shot_name,
        section_number=int(major_number),
        shot_number=int(minor_number),
        is_active=is_active,
        manifest_path=Path(f"{sequence_name.lower()}_sequence_shots_manifest.json"),
        source="manifest",
    )


def _parse_xml_text(text: str, **options):
    with tempfile.TemporaryDirectory() as temporary_directory:
        xml_path = Path(temporary_directory) / "edit.xml"
        xml_path.write_text(text, encoding="utf-8")
        return parse_resolve_edl_xml(xml_path, **options)


def _clip(name: str, start: int, end: int, extra: str = "") -> str:
    if "<file" not in extra:
        extra += (f"<file><name>{name}</name><media><video><samplecharacteristics>"
                  "<width>1920</width><height>1080</height>"
                  "</samplecharacteristics></video></media></file>")
    return (f"<clipitem><name>{name}</name><start>{start}</start><end>{end}</end>"
            f"<in>{start}</in><out>{end}</out>{extra}</clipitem>")


def _edit(*tracks: str, marks: str = "") -> str:
    return ("<xmeml><sequence><name>Test Edit</name>" + marks + "<media><video>"
            "<format><samplecharacteristics><width>1920</width><height>1080</height></samplecharacteristics></format>"
            + "".join("<track>" + track + "</track>" for track in tracks)
            + "</video></media></sequence></xmeml>")


def _with_frame_dimensions(text: str) -> str:
    root = ET.fromstring(text)
    for sequence in root.iter("sequence"):
        video = sequence.find("media/video")
        if video is None:
            continue
        format_node = ET.SubElement(video, "format")
        characteristics = ET.SubElement(format_node, "samplecharacteristics")
        ET.SubElement(characteristics, "width").text = "1920"
        ET.SubElement(characteristics, "height").text = "1080"
        for clip in video.findall("track/clipitem"):
            file_node = ET.SubElement(clip, "file")
            ET.SubElement(file_node, "name").text = clip.findtext("name")
            file_video = ET.SubElement(ET.SubElement(file_node, "media"), "video")
            characteristics = ET.SubElement(file_video, "samplecharacteristics")
            ET.SubElement(characteristics, "width").text = "1920"
            ET.SubElement(characteristics, "height").text = "1080"
    return ET.tostring(root, encoding="unicode")


class ShotManagerEdlTests(unittest.TestCase):
    def test_unmarked_gap_is_confirmable_includes_slate_and_cuts_before_grouping(self):
        xml = _edit(
            _clip("EVO_000_0010.mp4", 0, 20)
            + _clip("EndCard.jpg", 20, 25)
            + _clip("EVO_001_0010.mp4", 245, 300)
            + _clip("EVO_000_0010.mp4", 300, 320),
            marks="<rate><timebase>24</timebase></rate><in>-1</in><out>-1</out>",
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "edit.xml"
            path.write_text(xml, encoding="utf-8")
            preview = parse_resolve_edl_xml(path)
            self.assertTrue(preview.suggested_out)
            self.assertEqual((0, 25, 320), (preview.edit_in, preview.edit_out, preview.timeline_duration))
            self.assertEqual(["EVO_000_0010"], [i.shot_name for i in preview.occurrences])
            app = object.__new__(ShotManagerApp)
            app.root = Mock()
            with patch("tkinter.simpledialog.askstring", return_value=None):
                self.assertIsNone(app._choose_edit_limits(preview))
            with patch("tkinter.simpledialog.askstring", return_value="5 - 320"):
                full = app._choose_edit_limits(preview)
            self.assertFalse(full.suggested_out)
            self.assertEqual(5, full.occurrences[0].source_in)
            self.assertEqual(3, len(full.occurrences))
            with self.assertRaises(ValueError):
                parse_resolve_edl_xml(path, edit_limits=(20, 19))
        marked = _parse_xml_text(xml.replace("<out>-1</out>", "<out>320</out>"))
        self.assertFalse(marked.suggested_out)
        self.assertEqual(3, len(marked.occurrences))

    def test_visible_30fps_source_in_24fps_timeline_rounds_outwards(self):
        rate = "<rate><timebase>24</timebase></rate>"
        clip = _clip("EVO_000_0010.mp4", 0, 160, rate + (
            "<file><name>EVO_000_0010.mp4</name><duration>200</duration>"
            "<rate><timebase>30</timebase></rate></file>"
        ))
        edit = _parse_xml_text(_edit(clip, marks=rate), edit_limits=(1, 159))
        row = _shot_row("EVO_000_0010", 1, True)
        row.start_frame, row.end_frame = 1001, 1200
        apply_edl_sequence_comparison([row], edit, "EVO", 1, handle_frame_count=0)
        self.assertEqual((1002, 1199), row.edl_proposed_range)

    def test_unsafe_return_prevents_trimming_the_whole_shot(self):
        for detail in (
            "<filter><effect><effectid>timeremap</effectid></effect></filter>",
            "<file><name>EVO_000_0010.mp4</name><duration>96</duration></file>",
            "<file><name>EVO_000_0010.mp4</name><duration>34</duration></file>",
        ):
            with self.subTest(detail=detail):
                edit = _parse_xml_text(_edit(
                    _clip("EVO_000_0010.mp4", 0, 10) +
                    _clip("EVO_000_0010.mp4", 10, 20) +
                    _clip("EVO_000_0010.mp4", 30, 40, detail)
                ))
                row = _shot_row("EVO_000_0010", 1, False)
                row.start_frame, row.end_frame = 1001, 1100
                result = apply_edl_sequence_comparison([row], edit, "EVO", 1, 0)
                self.assertEqual(1, result.return_cut_count)
                self.assertTrue(row.edl_is_active)
                self.assertTrue(row.edl_range_warning)
                refresh_edl_proposed_range(row, 100)
                self.assertIsNone(row.edl_proposed_range)

    def test_zoomed_static_picture_can_still_cover_the_lower_shot(self):
        motion = ("<filter><effect><effectid>basic</effectid>"
                  "<parameter><parameterid>scale</parameterid><value>178</value></parameter>"
                  "<parameter><parameterid>center</parameterid><value><horiz>0</horiz>"
                  "<vert>0.158333</vert></value></parameter></effect></filter>")
        for amount, count in (("0.158333", 1), ("0.45", 2)):
            result = _parse_xml_text(_edit(
                _clip("EVO_000_2080.mp4", 0, 8),
                _clip("EVO_000_3065.mp4", 0, 8, motion.replace("0.158333", amount)),
            ))
            self.assertEqual(count, len(result.occurrences))

    def test_wrong_show_stale_manifest_and_zero_match_cannot_export(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pvplaunch"
            path = root / "sequences/EVO/evo_sequence_shots_manifest.json"
            path.parent.mkdir(parents=True)
            data = {"show_name": "wrong", "sequence_name": "EVO",
                    "shots": [{"shot_name": "EVO_001_0010", "order": 105}]}
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(SequenceManifestError):
                find_shot_folders(root, "EVO")
            data["show_name"] = "pvplaunch"
            path.write_text(json.dumps(data), encoding="utf-8")
            rows = find_shot_folders(root, "EVO")
            edit = _parse_xml_text(_edit(_clip("EVO_000_0010.mp4", 0, 8)))
            apply_edl_sequence_comparison(rows, edit, "EVO", 1)
            with self.assertRaisesRegex(ValueError, "No full shot IDs"):
                export_edl_updates_to_sequence_manifest(path, rows, "EVO")
            data["generated_utc"] = "new export"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unreal export changed"):
                export_edl_updates_to_sequence_manifest(path, rows, "EVO")

    def test_same_minor_number_in_000_and_001_remains_distinct_through_export(self) -> None:
        imported = _parse_xml_text(_edit(
            _clip("PVP_001_0050_beauty_v003.mp4", 0, 10),
        ))
        rows = [_shot_row("PVP_000_0050", 10, True), _shot_row("PVP_001_0050", 20, False)]
        summary = apply_edl_sequence_comparison(rows, imported, "PVP", 2000)
        self.assertEqual([False, True], [row.edl_is_active for row in rows])
        self.assertEqual([2001, 2000], [row.edl_order for row in rows])
        self.assertEqual((1, 1), (summary.active_count, summary.inactive_count))
        manifest = {"sequence_name": "PVP", "shots": [
            {"shot_name": row.shot_name, "order": row.order, "is_active": row.is_active}
            for row in rows
        ]}
        updated = build_updated_sequence_manifest(manifest, rows, "PVP", update_frame_range=False)
        self.assertEqual([False, True], [row["is_active"] for row in updated["shots"]])
        self.assertEqual([2001, 2000], [row["order"] for row in updated["shots"]])
        self.assertEqual(["PVP_000_0050", "PVP_001_0050"], [row["shot_name"] for row in updated["shots"]])
        only_000 = [_shot_row("PVP_000_0050", 10, True)]
        missing = apply_edl_sequence_comparison(only_000, imported, "PVP", 2000)
        self.assertFalse(only_000[0].edl_is_active)
        self.assertEqual(("PVP_001_0050",), missing.missing_shot_names)

    def test_source_basename_and_file_references_override_stale_clip_labels_and_folders(self) -> None:
        file_node = ("<file id='source'><name>PVP_001_0050.mp4</name>"
                     "<pathurl>file://server/PVP_000_0050/PVP%5F001%5F0050_beauty_v003.mp4</pathurl></file>")
        imported = _parse_xml_text(_edit(
            _clip("PVP_000_0050.mp4", 0, 10, file_node)
            + _clip("PVP_000_0050.mp4", 10, 20, "<file id='source'/>")
            + _clip("Renamed clip", 20, 30, "<file><pathurl>file://server/PVP_000_0050/PVP_001_0050/beauty.mov</pathurl></file>"),
        ))
        self.assertEqual(["PVP_001_0050"] * 3, [item.shot_name for item in imported.occurrences])

    def test_authoritative_shot_folder_precedes_stale_editorial_label(self) -> None:
        imported = _parse_xml_text(_edit(_clip(
            "PVP_000_0050.mp4", 0, 10,
            "<file><name>beauty.mp4</name><pathurl>file:///show/PVP%5F001%5F0050/beauty.mp4</pathurl></file>",
        )))
        self.assertEqual(["PVP_001_0050"], [item.shot_name for item in imported.occurrences])

    def test_ambiguous_or_incomplete_ids_never_fall_back_to_a_numeric_match(self) -> None:
        names = ["PVP_001_0050.mp4", "compare_PVP_000_0050_PVP_001_0050.mp4",
                 "PVP_001_0050A.mp4", "0050.mp4"]
        imported = _parse_xml_text(_edit("".join(_clip(name, i*10, i*10+10) for i, name in enumerate(names))))
        self.assertEqual(["PVP_001_0050"], [item.shot_name for item in imported.occurrences])
        self.assertEqual(tuple(names[1:]), imported.unrecognized_clip_names)

    def test_case_normalization_does_not_discard_the_section(self) -> None:
        imported = _parse_xml_text(_edit(_clip("pvp_001_0050.mp4", 0, 10)))
        rows = [_shot_row("pvp_000_0050", 1, True), _shot_row("pvp_001_0050", 2, False)]
        apply_edl_sequence_comparison(rows, imported, "PVP", 1000)
        manifest = {"shots": [{"shot_name": row.shot_name} for row in rows]}
        updated = build_updated_sequence_manifest(manifest, rows, "PVP", update_frame_range=False)
        self.assertEqual([False, True], [row["is_active"] for row in updated["shots"]])

    def test_full_cover_excludes_only_the_hidden_section_and_trims_partial_source_ranges(self) -> None:
        imported = _parse_xml_text(_edit(
            _clip("PVP_000_0050.mp4", 0, 30) + _clip("PVP_001_0050.mp4", 30, 60),
            _clip("Opaque reference.mp4", 0, 30) + _clip("PVP_002_0050.mp4", 30, 40),
        ))
        self.assertEqual(["PVP_002_0050", "PVP_001_0050"], [item.shot_name for item in imported.occurrences])
        self.assertEqual((30, 40, 40, 60), (
            imported.occurrences[0].timeline_start, imported.occurrences[0].timeline_end,
            imported.occurrences[1].source_in, imported.occurrences[1].source_out,
        ))
        self.assertEqual(("PVP_000_0050",), imported.covered_shot_names)

    def test_transparent_transformed_animated_and_generator_overlays_do_not_hide_shots(self) -> None:
        extras = [
            "<compositemode>add</compositemode>",
            "<filter><effect><effectid>opacity</effectid><parameter><parameterid>opacity</parameterid><value>50</value></parameter></effect></filter>",
            "<filter><effect><effectid>crop</effectid><parameter><parameterid>left</parameterid><value>10</value></parameter></effect></filter>",
            "<filter><effect><effectid>basic</effectid><parameter><parameterid>scale</parameterid><value>50</value></parameter></effect></filter>",
            "<filter><effect><effectid>opacity</effectid><parameter><parameterid>opacity</parameterid><value>100</value><keyframe><value>0</value></keyframe></parameter></effect></filter>",
            "<filter><effect><effectid>Unknown Keyer</effectid></effect></filter>",
        ]
        for extra in extras:
            with self.subTest(extra=extra):
                imported = _parse_xml_text(_edit(_clip("PVP_000_0050.mp4", 0, 20), _clip("PVP_001_0050.mp4", 0, 20, extra)))
                self.assertEqual({"PVP_000_0050", "PVP_001_0050"}, {item.shot_name for item in imported.occurrences})
        imported = _parse_xml_text(_edit(_clip("PVP_000_0050.mp4", 0, 20),
            "<generatoritem><name>Solid Color</name><start>0</start><end>20</end></generatoritem>"))
        self.assertEqual(["PVP_000_0050"], [item.shot_name for item in imported.occurrences])

    def test_alpha_metadata_at_every_supported_location_keeps_lower_shot_active(self) -> None:
        for location in ("clip", "file", "video", "samplecharacteristics"):
            with self.subTest(location=location):
                file_node = ET.Element("file")
                ET.SubElement(file_node, "name").text = "PVP_001_0050.mxf"
                video = ET.SubElement(ET.SubElement(file_node, "media"), "video")
                characteristics = ET.SubElement(video, "samplecharacteristics")
                ET.SubElement(characteristics, "width").text = "1920"
                ET.SubElement(characteristics, "height").text = "1080"
                extra = ""
                if location == "clip":
                    extra = "<alphatype>straight</alphatype>"
                else:
                    parent = {"file": file_node, "video": video, "samplecharacteristics": characteristics}[location]
                    ET.SubElement(parent, "alphatype").text = "straight"
                extra += ET.tostring(file_node, encoding="unicode")
                imported = _parse_xml_text(_edit(
                    _clip("PVP_000_0050.mp4", 0, 100),
                    _clip("PVP_001_0050.mxf", 0, 100, extra),
                ))
                self.assertEqual({"PVP_000_0050", "PVP_001_0050"}, {item.shot_name for item in imported.occurrences})
                self.assertEqual((), imported.covered_shot_names)

    def test_missing_frame_dimensions_never_prove_full_frame_coverage(self) -> None:
        lower = "<clipitem><name>PVP_000_0050.mp4</name><start>0</start><end>100</end></clipitem>"
        upper = "<clipitem><name>PVP_001_0050.mp4</name><start>0</start><end>100</end></clipitem>"
        for text in (
            "<xmeml><sequence><media><video><track>" + lower + "</track><track>" + upper + "</track></video></media></sequence></xmeml>",
            _edit(lower, upper),
            "<xmeml><sequence><media><video><track>" + _clip("PVP_000_0050.mp4", 0, 100)
            + "</track><track>" + _clip("PVP_001_0050.mp4", 0, 100) + "</track></video></media></sequence></xmeml>",
        ):
            with self.subTest(text=text):
                imported = _parse_xml_text(text)
                self.assertEqual({"PVP_000_0050", "PVP_001_0050"}, {item.shot_name for item in imported.occurrences})
                self.assertEqual((), imported.covered_shot_names)

    def test_transition_negative_edges_resolve_to_full_transition_bounds(self) -> None:
        for alignment in ("center", "start", "end", "start-black", "end-black"):
            with self.subTest(alignment=alignment):
                first = _clip("PVP_000_0050.mp4", 0, 110).replace("<end>110</end>", "<end>-1</end>", 1)
                second = _clip("PVP_001_0050.mp4", 90, 200).replace("<start>90</start>", "<start>-1</start>", 1)
                transition = (f"<transitionitem><start>90</start><end>110</end>"
                              f"<alignment>{alignment}</alignment></transitionitem>")
                imported = _parse_xml_text(_edit(first + transition + second + _clip("PVP_002_0050.mp4", 200, 210)))
                self.assertEqual(["PVP_000_0050", "PVP_001_0050", "PVP_002_0050"], [item.shot_name for item in imported.occurrences])
                self.assertEqual([(0, 110), (90, 200), (200, 210)], [(item.timeline_start, item.timeline_end) for item in imported.occurrences])
                self.assertEqual([(0, 110), (90, 200), (200, 210)], [(item.source_in, item.source_out) for item in imported.occurrences])
                self.assertEqual((), imported.import_warnings)

    def test_transition_at_both_clip_edges_preserves_the_real_shot(self) -> None:
        clip = _clip("PVP_001_0050.mp4", 80, 140).replace("<start>80</start>", "<start>-1</start>", 1).replace("<end>140</end>", "<end>-1</end>", 1)
        imported = _parse_xml_text(_edit(
            "<transitionitem><start>80</start><end>100</end><alignment>start-black</alignment></transitionitem>"
            + clip + "<transitionitem><start>120</start><end>140</end><alignment>end-black</alignment></transitionitem>",
        ))
        self.assertEqual(["PVP_001_0050"], [item.shot_name for item in imported.occurrences])
        self.assertEqual((80, 140), (imported.occurrences[0].timeline_start, imported.occurrences[0].timeline_end))
        self.assertEqual((), imported.import_warnings)

    def test_unresolved_transition_retains_id_warns_and_preserves_original_source_range(self) -> None:
        unknown = _clip("PVP_001_0050.mp4", 0, 20).replace("<start>0</start>", "<start>-1</start>", 1).replace("<end>20</end>", "<end>-1</end>", 1)
        imported = _parse_xml_text(_edit(_clip("PVP_000_0050.mp4", 0, 100), unknown))
        self.assertEqual({"PVP_000_0050", "PVP_001_0050"}, {item.shot_name for item in imported.occurrences})
        self.assertEqual(1, len(imported.import_warnings))
        self.assertIn("PVP_001_0050", imported.import_warnings[0])
        occurrence = next(item for item in imported.occurrences if item.shot_name == "PVP_001_0050")
        self.assertEqual((None, None), (occurrence.source_in, occurrence.source_out))
        row = _shot_row("PVP_001_0050", 1, False)
        row.start_frame, row.end_frame = 1001, 1100
        apply_edl_sequence_comparison([row], imported, "PVP", 1000)
        self.assertTrue(row.edl_is_active)
        self.assertIsNone(row.edl_proposed_range)

    def test_range_marks_exclude_parked_shots_and_invalid_ranges(self) -> None:
        imported = _parse_xml_text(_edit(
            _clip("PVP_000_0050.mp4", 0, 10) + _clip("PVP_001_0050.mp4", 10, 20)
            + _clip("PVP_002_0050.mp4", 30, 40) + _clip("PVP_003_0050.mp4", 22, 21),
            marks="<in>5</in><out>20</out>",
        ))
        self.assertEqual(["PVP_000_0050", "PVP_001_0050"], [item.shot_name for item in imported.occurrences])
        self.assertEqual((5, 10, 5, 10), (
            imported.occurrences[0].timeline_start, imported.occurrences[0].timeline_end,
            imported.occurrences[0].source_in, imported.occurrences[0].source_out,
        ))

    def test_nested_sequence_definitions_are_not_imported_as_another_edit(self) -> None:
        nested = ("<clipitem><name>Nested reference</name><start>10</start><end>20</end>"
                  "<sequence><name>Source compound</name><media><video><track>"
                  + _clip("PVP_001_0050.mp4", 0, 10)
                  + "</track></video></media></sequence></clipitem>")
        imported = _parse_xml_text(_edit(_clip("PVP_000_0050.mp4", 0, 10) + nested))
        self.assertEqual(["PVP_000_0050"], [item.shot_name for item in imported.occurrences])

    def test_other_xml_formats_are_rejected_before_building_a_proposal(self) -> None:
        with self.assertRaisesRegex(ValueError, "Final Cut Pro 7"):
            _parse_xml_text("<fcpxml><resources/></fcpxml>")

    def test_import_gui_uses_selected_timeline_without_activating_same_number_in_other_section(self) -> None:
        text = ("<xmeml><sequence><name>Old Edit</name><media><video><track>"
                + _clip("PVP_000_0050.mp4", 0, 10)
                + "</track></video></media></sequence><sequence><name>Current Edit</name><media><video><track>"
                + _clip("PVP_001_0050.mp4", 0, 10)
                + "</track></video></media></sequence></xmeml>")
        rows = [_shot_row("PVP_000_0050", 1, True), _shot_row("PVP_001_0050", 2, False)]
        app = object.__new__(ShotManagerApp)
        app.current_shot_rows = rows
        app.edl_import = None
        app.edl_source_var = Mock()
        app._get_single_selected_sequence = Mock(return_value="PVP")
        app._choose_resolve_xml_timeline = Mock(return_value=1)
        app._rebuild_edl_comparison = Mock(side_effect=lambda: apply_edl_sequence_comparison(rows, app.edl_import, "PVP", 2000))
        app._set_status = Mock()
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "edit.xml"
            path.write_text(text, encoding="utf-8")
            with patch("portable_pipe_tools.show_manager.shot_manager_core.filedialog.askopenfilename", return_value=str(path)), patch("portable_pipe_tools.show_manager.shot_manager_core.messagebox") as boxes:
                app._import_resolve_edl()
        boxes.showerror.assert_not_called()
        app._choose_resolve_xml_timeline.assert_called_once_with(("Old Edit", "Current Edit"))
        self.assertEqual("Current Edit", app.edl_import.timeline_name)
        self.assertEqual([False, True], [row.edl_is_active for row in rows])

    def test_canceling_timeline_choice_preserves_existing_comparison(self) -> None:
        text = ("<xmeml><sequence><name>First</name><media><video><track>"
                + _clip("PVP_000_0050.mp4", 0, 10)
                + "</track></video></media></sequence><sequence><name>Second</name><media><video><track>"
                + _clip("PVP_001_0050.mp4", 0, 10)
                + "</track></video></media></sequence></xmeml>")
        app = object.__new__(ShotManagerApp)
        row = _shot_row("PVP_000_0050", 1, True)
        row.edl_order, row.edl_is_active = 1000, True
        app.current_shot_rows = [row]
        previous_import = object()
        app.edl_import = previous_import
        app.edl_source_var = Mock()
        app._get_single_selected_sequence = Mock(return_value="PVP")
        app._choose_resolve_xml_timeline = Mock(return_value=None)
        app._rebuild_edl_comparison = Mock()
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "edit.xml"
            path.write_text(text, encoding="utf-8")
            with patch("portable_pipe_tools.show_manager.shot_manager_core.filedialog.askopenfilename", return_value=str(path)):
                app._import_resolve_edl()
        self.assertIs(previous_import, app.edl_import)
        self.assertEqual((1000, True), (row.edl_order, row.edl_is_active))
        app.edl_source_var.set.assert_not_called()
        app._rebuild_edl_comparison.assert_not_called()

    def test_frame_range_column_precedes_sequence_and_formats_manifest_frames(self) -> None:
        column_keys = list(COLUMN_TITLES)

        self.assertEqual(["move", "shot"], column_keys[:2])
        self.assertEqual(
            column_keys.index("frame_range") + 1,
            column_keys.index("keep_range"),
        )
        self.assertEqual(
            column_keys.index("keep_range") + 1,
            column_keys.index("edl_frame_range"),
        )
        self.assertEqual(
            column_keys.index("edl_frame_range") + 1,
            column_keys.index("edl_proposed_range"),
        )
        self.assertEqual(
            column_keys.index("edl_proposed_range") + 1,
            column_keys.index("sequence"),
        )
        self.assertEqual("Frame Range", COLUMN_TITLES["frame_range"])
        self.assertEqual("Keep Range", COLUMN_TITLES["keep_range"])
        self.assertEqual("EDL Frame Range", COLUMN_TITLES["edl_frame_range"])
        self.assertEqual(
            "EDL Proposed Range",
            COLUMN_TITLES["edl_proposed_range"],
        )
        self.assertEqual("1001 - 1100", format_shot_frame_range(1001, 1100))
        self.assertEqual(
            f"1001 - {EDL_EMPTY_DISPLAY}",
            format_shot_frame_range(1001, None),
        )
        self.assertEqual(
            EDL_EMPTY_DISPLAY,
            format_shot_frame_range(None, None),
        )
        self.assertEqual(
            "1051 - 1094; 1101 - 1110",
            format_edl_frame_ranges(((1051, 1094), (1101, 1110))),
        )
        self.assertEqual(EDL_EMPTY_DISPLAY, format_edl_frame_ranges(()))
        self.assertEqual(
            (1001, 1110),
            calculate_edl_proposed_range(
                ((1006, 1050), (1080, 1100)),
                1001,
                1200,
            ),
        )
        self.assertEqual(
            (1001, 1050),
            calculate_edl_proposed_range(((1002, 1049),), 1001, 1050),
        )
        self.assertIsNone(calculate_edl_proposed_range((), 1001, 1100))

    def test_proposed_range_uses_custom_handles_and_rejects_negative_counts(self) -> None:
        for handle_count, expected_range in (
            (0, (1051, 1094)),
            (25, (1026, 1119)),
            (500, (1001, 1200)),
        ):
            with self.subTest(handle_count=handle_count):
                self.assertEqual(
                    expected_range,
                    calculate_edl_proposed_range(
                        ((1051, 1094),),
                        1001,
                        1200,
                        handle_frame_count=handle_count,
                    ),
                )

        with self.assertRaises(ValueError):
            calculate_edl_proposed_range(
                ((1051, 1094),), 1001, 1200, handle_frame_count=-1,
            )

    def test_parse_resolve_xml_uses_timeline_order_and_ignores_return_deduping(self) -> None:
        xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<xmeml version="5">
  <sequence>
    <name>Director Edit</name>
    <media>
      <video>
        <track>
          <clipitem><name>JNG_000_0100.Layer1.mp4</name><start>20</start><end>30</end><in>2</in><out>12</out><enabled>TRUE</enabled></clipitem>
          <clipitem><name>519_TIC_000_0825_beauty_v007.mp4</name><start>5</start><end>10</end><in>5</in><out>10</out><enabled>TRUE</enabled></clipitem>
          <clipitem><name>10000_JNG_000_0050_beauty_v002.mp4</name><start>10</start><end>20</end><in>7</in><out>17</out><enabled>TRUE</enabled></clipitem>
          <clipitem><name>JNG_000_0100.Layer1.mp4</name><start>30</start><end>40</end><in>22</in><out>32</out><enabled>TRUE</enabled></clipitem>
          <clipitem><name>Reference Slate.mp4</name><start>40</start><end>45</end><enabled>TRUE</enabled></clipitem>
        </track>
        <track>
          <clipitem><name>JNG_000_9999.Layer1.mp4</name><start>0</start><end>5</end><enabled>TRUE</enabled></clipitem>
        </track>
      </video>
    </media>
  </sequence>
</xmeml>
"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            edl_import = parse_resolve_edl_xml(xml_path)

        self.assertEqual("Director Edit", edl_import.timeline_name)
        self.assertEqual(
            [
                "JNG_000_9999",
                "TIC_000_0825",
                "JNG_000_0050",
                "JNG_000_0100",
                "JNG_000_0100",
            ],
            [occurrence.shot_name for occurrence in edl_import.occurrences],
        )
        self.assertEqual(
            [(None, None), (5, 10), (7, 17), (2, 12), (22, 32)],
            [
                (occurrence.source_in, occurrence.source_out)
                for occurrence in edl_import.occurrences
            ],
        )
        self.assertEqual(("Reference Slate.mp4",), edl_import.unrecognized_clip_names)

    def test_parse_preserves_major_minor_ids_and_name_matching_rules(self) -> None:
        clip_names = [
            "100_pvp_015_0300_beauty_v001.mp4",
            "PVP_020_0050.Layer1.mp4",
            "PVP_021_0125.mp4",
            "PVP_021_12345.mp4",
            "p3p_015_0300.mp4",
            "APVP_015_0300.mp4",
            "9PVP_015_0300.mp4",
            "PVP_15_0300.mp4",
            "PVP_015_300.mp4",
        ]
        clip_xml = [
            f"<clipitem><name>{name}</name><start>{index * 10}</start>"
            f"<end>{index * 10 + 10}</end></clipitem>"
            for index, name in enumerate(clip_names)
        ]
        clip_xml.extend([
            "<clipitem><name>Renamed clip</name><start>100</start><end>110</end>"
            "<file><name>PVP_022_0001_beauty.mp4</name></file></clipitem>",
            "<clipitem><name>Another renamed clip</name><start>110</start><end>120</end>"
            "<file><pathurl>file://server/PVP_023_0002/beauty.mp4</pathurl></file></clipitem>",
        ])
        xml_text = (
            "<xmeml><sequence><name>Edit</name><media><video><track>"
            + "".join(clip_xml)
            + "</track></video></media></sequence></xmeml>"
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            edl_import = parse_resolve_edl_xml(xml_path)

        self.assertEqual([
            "PVP_015_0300", "PVP_020_0050", "PVP_021_0125",
            "PVP_021_12345", "P3P_015_0300", "PVP_022_0001", "PVP_023_0002",
        ], [occurrence.shot_name for occurrence in edl_import.occurrences])
        self.assertEqual(clip_names[0], edl_import.occurrences[0].source_name)
        self.assertEqual(tuple(clip_names[5:]), edl_import.unrecognized_clip_names)

    def test_parse_requires_explicit_timeline_and_keeps_only_visible_tracks(self) -> None:
        xml_text = """<xmeml>
<sequence><name>Other Edit</name><media><video><track>
<clipitem><name>PVP_001_0001.mp4</name><start>0</start><end>10</end></clipitem>
<clipitem><name>PVP_001_0002.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>PVP_001_0003.mp4</name><start>20</start><end>30</end></clipitem>
<clipitem><name>Other edit slate.mp4</name><start>30</start><end>40</end></clipitem>
</track></video></media></sequence>
<sequence><name>Chosen Edit</name><media><video>
<track>
<clipitem><name>PVP_020_0050.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>PVP_015_0300.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>PVP_099_9999.mp4</name><start>0</start><end>5</end><enabled>FALSE</enabled></clipitem>
<clipitem><name>Disabled clip slate.mp4</name><start>20</start><end>30</end><enabled>NO</enabled></clipitem>
</track>
<track>
<clipitem><name>PVP_021_0050.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>PVP_016_0050.mp4</name><start>10</start><end>15</end></clipitem>
<clipitem><name>PVP_021_0125.mp4</name><start>0</start><end>10</end></clipitem>
<clipitem><name>Chosen slate.mp4</name><start>20</start><end>30</end></clipitem>
</track>
<track><enabled>FALSE</enabled>
<clipitem><name>PVP_099_0001.mp4</name><start>0</start><end>10</end></clipitem>
<clipitem><name>PVP_099_0002.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>PVP_099_0003.mp4</name><start>20</start><end>30</end></clipitem>
<clipitem><name>PVP_099_0004.mp4</name><start>30</start><end>40</end></clipitem>
<clipitem><name>PVP_099_0005.mp4</name><start>40</start><end>50</end></clipitem>
<clipitem><name>Disabled track slate.mp4</name><start>50</start><end>60</end></clipitem>
</track>
</video></media></sequence></xmeml>"""
        xml_text = _with_frame_dimensions(xml_text)
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            with self.assertRaises(ResolveTimelineSelectionRequired) as context:
                parse_resolve_edl_xml(xml_path)
            self.assertEqual(("Other Edit", "Chosen Edit"), context.exception.timeline_names)
            edl_import = parse_resolve_edl_xml(xml_path, timeline_index=1)

        self.assertEqual("Chosen Edit", edl_import.timeline_name)
        self.assertEqual([
            "PVP_021_0125", "PVP_016_0050", "PVP_021_0050",
        ], [occurrence.shot_name for occurrence in edl_import.occurrences])
        self.assertEqual([1, 2, 3], [occurrence.edit_index for occurrence in edl_import.occurrences])
        self.assertEqual(("PVP_020_0050", "PVP_015_0300"), edl_import.covered_shot_names)
        self.assertEqual(("Chosen slate.mp4",), edl_import.unrecognized_clip_names)

    def test_multitrack_major_minor_proposal_preserves_distinct_shots_and_export_ranges(self) -> None:
        xml_text = """<xmeml><sequence><name>PVP Edit</name><media><video>
<track>
<clipitem><name>PVP_015_0300.mp4</name><start>10</start><end>30</end><in>50</in><out>70</out></clipitem>
<clipitem><name>PVP_020_0050.mp4</name><start>30</start><end>60</end><in>10</in><out>40</out></clipitem>
</track>
<track>
<clipitem><name>PVP_021_0050.mp4</name><start>0</start><end>20</end><in>20</in><out>40</out></clipitem>
<clipitem><name>PVP_015_0300.mp4</name><start>15</start><end>40</end><in>90</in><out>115</out></clipitem>
<clipitem><name>PVP_021_0125.mp4</name><start>60</start><end>80</end><in>5</in><out>25</out></clipitem>
</track></video></media></sequence></xmeml>"""
        xml_text = _with_frame_dimensions(xml_text)
        rows = [
            _shot_row("PVP_015_0300", 900, False),
            _shot_row("PVP_020_0050", 905, False),
            _shot_row("PVP_021_0050", 910, False),
            _shot_row("PVP_021_0125", 915, False),
            _shot_row("PVP_022_0050", 920, True),
        ]
        for index, row in enumerate(rows, start=1):
            row.start_frame = index * 1000 + 1
            row.end_frame = index * 1000 + 200
        manifest = {
            "sequence_name": "PVP",
            "shots": [
                {
                    "shot_name": row.shot_name,
                    "order": row.order,
                    "is_active": row.is_active,
                    "start_frame": row.start_frame,
                    "end_frame": row.end_frame,
                }
                for row in rows
            ],
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            manifest_path = Path(temporary_directory) / "pvp_sequence_shots_manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            edl_import = parse_resolve_edl_xml(xml_path)
            summary = apply_edl_sequence_comparison(rows, edl_import, "PVP", 201)
            export_result = export_edl_updates_to_sequence_manifest(manifest_path, rows, "PVP")
            updated = json.loads(export_result.output_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest, json.loads(manifest_path.read_text(encoding="utf-8")))

        self.assertEqual([202, 203, 201, 204, 205], [row.edl_order for row in rows])
        self.assertEqual([True, True, True, True, False], [row.edl_is_active for row in rows])
        self.assertEqual(((1091, 1115),), rows[0].edl_frame_ranges)
        self.assertEqual((4, 1, 0), (
            summary.active_count, summary.inactive_count, summary.return_cut_count,
        ))
        self.assertEqual((), summary.missing_shot_names)
        self.assertEqual([row.shot_name for row in rows], [shot["shot_name"] for shot in updated["shots"]])
        self.assertEqual([202, 203, 201, 204, 205], [shot["order"] for shot in updated["shots"]])
        self.assertEqual([
            (1081, 1125), (2011, 2050), (3011, 3050), (4001, 4035), (5001, 5200),
        ], [(shot["start_frame"], shot["end_frame"]) for shot in updated["shots"]])

    def test_per_sequence_proposal_numbers_active_then_inactive_shots(self) -> None:
        xml_text = """<xmeml><sequence><name>Edit</name><media><video><track>
<clipitem><name>JNG_000_0100.mp4</name><start>30</start><end>40</end><in>10</in><out>20</out></clipitem>
<clipitem><name>JNG_000_0050.mp4</name><start>10</start><end>20</end><in>5</in><out>15</out></clipitem>
<clipitem><name>JNG_000_0100.mp4</name><start>50</start><end>60</end><in>30</in><out>40</out></clipitem>
</track></video></media></sequence></xmeml>"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            edl_import = parse_resolve_edl_xml(xml_path)

        rows = [
            _shot_row("JNG_000_0050", 900, False),
            _shot_row("JNG_000_0100", 905, False),
            _shot_row("JNG_000_0150", 910, True),
        ]
        rows[0].start_frame = 1001
        rows[0].end_frame = 1050
        rows[1].start_frame = 1101
        rows[1].end_frame = 1150
        summary = apply_edl_sequence_comparison(rows, edl_import, "JNG", 201)

        rows_by_name = {row.shot_name: row for row in rows}
        self.assertEqual(201, rows_by_name["JNG_000_0050"].edl_order)
        self.assertEqual(202, rows_by_name["JNG_000_0100"].edl_order)
        self.assertEqual(203, rows_by_name["JNG_000_0150"].edl_order)
        self.assertTrue(rows_by_name["JNG_000_0050"].edl_is_active)
        self.assertTrue(rows_by_name["JNG_000_0100"].edl_is_active)
        self.assertFalse(rows_by_name["JNG_000_0150"].edl_is_active)
        self.assertEqual(
            ((1006, 1015),),
            rows_by_name["JNG_000_0050"].edl_frame_ranges,
        )
        self.assertEqual(
            ((1111, 1120), (1131, 1140)),
            rows_by_name["JNG_000_0100"].edl_frame_ranges,
        )
        self.assertEqual((), rows_by_name["JNG_000_0150"].edl_frame_ranges)
        self.assertEqual(
            (1001, 1025),
            rows_by_name["JNG_000_0050"].edl_proposed_range,
        )
        self.assertEqual(
            (1101, 1150),
            rows_by_name["JNG_000_0100"].edl_proposed_range,
        )
        self.assertIsNone(rows_by_name["JNG_000_0150"].edl_proposed_range)
        self.assertEqual(2, summary.active_count)
        self.assertEqual(1, summary.inactive_count)
        self.assertEqual(1, summary.return_cut_count)

        for handle_count, expected_ranges in (
            (0, ((1006, 1015), (1111, 1140))),
            (25, ((1001, 1040), (1101, 1150))),
            (500, ((1001, 1050), (1101, 1150))),
        ):
            with self.subTest(handle_count=handle_count):
                custom_summary = apply_edl_sequence_comparison(
                    rows,
                    edl_import,
                    "JNG",
                    201,
                    handle_frame_count=handle_count,
                )
                self.assertEqual(
                    expected_ranges,
                    (rows[0].edl_proposed_range, rows[1].edl_proposed_range),
                )
                self.assertIsNone(rows[2].edl_proposed_range)
                self.assertEqual(1, custom_summary.return_cut_count)

        with self.assertRaises(ValueError):
            apply_edl_sequence_comparison(
                rows, edl_import, "JNG", 201, handle_frame_count=-1,
            )

    def test_ignored_xml_shots_do_not_take_orders_or_block_export(self) -> None:
        xml_text = """<xmeml><sequence><name>Edit</name><media><video><track>
<clipitem><name>JNG_000_6070.mp4</name><start>0</start><end>10</end><in>0</in><out>10</out></clipitem>
<clipitem><name>JNG_000_0100.mp4</name><start>10</start><end>20</end><in>10</in><out>20</out></clipitem>
<clipitem><name>Reference Slate.mp4</name><start>20</start><end>30</end></clipitem>
<clipitem><name>JNG_000_6080.mp4</name><start>30</start><end>40</end></clipitem>
<clipitem><name>JNG_000_0050.mp4</name><start>40</start><end>50</end><in>5</in><out>15</out></clipitem>
<clipitem><name>JNG_000_6070.mp4</name><start>50</start><end>60</end><in>20</in><out>30</out></clipitem>
<clipitem><name>JNG_000_0100.mp4</name><start>60</start><end>70</end><in>30</in><out>40</out></clipitem>
</track></video></media></sequence></xmeml>"""
        rows = [
            _shot_row("JNG_000_0050", 900, False),
            _shot_row("JNG_000_0100", 905, False),
            _shot_row("JNG_000_0150", 910, True),
        ]
        for row in rows:
            row.start_frame = 1001
            row.end_frame = 1100
        manifest = {
            "sequence_name": "JNG",
            "shots": [
                {
                    "shot_name": row.shot_name,
                    "order": row.order,
                    "is_active": row.is_active,
                    "start_frame": row.start_frame,
                    "end_frame": row.end_frame,
                }
                for row in rows
            ],
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            manifest_path = Path(temporary_directory) / "jng_sequence_shots_manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            for row in rows:
                row.manifest_path = manifest_path
            edl_import = parse_resolve_edl_xml(xml_path)
            summary = apply_edl_sequence_comparison(rows, edl_import, "JNG", 201)

            self.assertEqual([202, 201, 203], [row.edl_order for row in rows])
            self.assertEqual([True, True, False], [row.edl_is_active for row in rows])
            self.assertEqual(((1011, 1020), (1031, 1040)), rows[1].edl_frame_ranges)
            self.assertEqual((1001, 1050), rows[1].edl_proposed_range)
            self.assertEqual((2, 1, 1), (
                summary.active_count, summary.inactive_count, summary.return_cut_count,
            ))
            self.assertEqual((201, 203), (summary.first_order, summary.last_order))
            self.assertEqual(("JNG_000_6070", "JNG_000_6080"), summary.missing_shot_names)
            self.assertEqual(("Reference Slate.mp4",), edl_import.unrecognized_clip_names)

            app = object.__new__(ShotManagerApp)
            app.current_shot_rows = rows
            app.edl_import = edl_import
            app.edl_comparison_summary = summary
            app._get_single_selected_sequence = Mock(return_value="JNG")
            app._rebuild_edl_comparison = Mock(return_value=summary)
            app._render_shot_rows = Mock()
            app._set_status = Mock()
            for widget_name in (
                "first_shot_number_entry", "import_edl_button",
                "edit_limits_button", "range_review_button",
                "clear_edl_button", "export_sequence_json_button",
            ):
                setattr(app, widget_name, Mock())
            for variable_name in (
                "update_shot_order_var", "update_shot_active_var", "update_frame_range_var",
            ):
                setattr(app, variable_name, Mock(get=Mock(return_value=True)))

            app._update_edl_control_states()
            app.export_sequence_json_button.configure.assert_called_once_with(state="normal")
            with patch(
                "portable_pipe_tools.show_manager.shot_manager_core.messagebox"
            ) as messagebox:
                messagebox.askyesno.return_value = True
                app._export_sequence_json()
            messagebox.showwarning.assert_not_called()
            messagebox.showerror.assert_not_called()
            messagebox.askyesno.assert_called_once()
            self.assertNotIn("Warning:", messagebox.askyesno.call_args.args[1])
            updated = json.loads(
                manifest_path.with_name("jng_sequence_shots_manifest_updated.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(manifest, json.loads(manifest_path.read_text(encoding="utf-8")))

        self.assertEqual([row.shot_name for row in rows], [shot["shot_name"] for shot in updated["shots"]])
        self.assertEqual([202, 201, 203], [shot["order"] for shot in updated["shots"]])
        self.assertEqual([True, True, False], [shot["is_active"] for shot in updated["shots"]])
        self.assertEqual((1001, 1050), (
            updated["shots"][1]["start_frame"], updated["shots"][1]["end_frame"],
        ))

    def test_import_does_not_warn_about_ignored_editorial_clips(self) -> None:
        xml_text = """<xmeml><sequence><name>Edit</name><media><video><track>
<clipitem><name>JNG_000_6070.mp4</name><start>0</start><end>10</end></clipitem>
<clipitem><name>JNG_000_0050.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>Reference Slate.mp4</name><start>20</start><end>30</end></clipitem>
</track></video></media></sequence></xmeml>"""
        rows = [_shot_row("JNG_000_0050", 900, False)]
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            edl_import = parse_resolve_edl_xml(xml_path)
            summary = apply_edl_sequence_comparison(rows, edl_import, "JNG", 201)
            app = object.__new__(ShotManagerApp)
            app.current_shot_rows = rows
            app.edl_source_var = Mock()
            app._get_single_selected_sequence = Mock(return_value="JNG")
            app._rebuild_edl_comparison = Mock(return_value=summary)
            app._set_status = Mock()
            with patch(
                "portable_pipe_tools.show_manager.shot_manager_core.filedialog.askopenfilename",
                return_value=str(xml_path),
            ), patch(
                "portable_pipe_tools.show_manager.shot_manager_core.messagebox"
            ) as messagebox:
                app._import_resolve_edl()

        self.assertEqual(("JNG_000_6070",), summary.missing_shot_names)
        messagebox.showwarning.assert_not_called()
        messagebox.showerror.assert_not_called()
        self.assertEqual(("Reference Slate.mp4",), app.edl_import.unrecognized_clip_names)

    def test_no_matching_xml_shots_still_makes_manifest_shots_inactive(self) -> None:
        xml_text = """<xmeml><sequence><name>Edit</name><media><video><track>
<clipitem><name>JNG_000_6070.mp4</name><start>0</start><end>10</end></clipitem>
<clipitem><name>JNG_000_6070.mp4</name><start>10</start><end>20</end></clipitem>
<clipitem><name>Reference Slate.mp4</name><start>20</start><end>30</end></clipitem>
</track></video></media></sequence></xmeml>"""
        rows = [
            _shot_row("JNG_000_0050", 905, True),
            _shot_row("JNG_000_0100", 900, True),
        ]
        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            edl_import = parse_resolve_edl_xml(xml_path)
        summary = apply_edl_sequence_comparison(rows, edl_import, "JNG", 201)

        self.assertEqual([202, 201], [row.edl_order for row in rows])
        self.assertEqual([False, False], [row.edl_is_active for row in rows])
        self.assertEqual([None, None], [row.edl_proposed_range for row in rows])
        self.assertEqual((0, 2, 0), (
            summary.active_count, summary.inactive_count, summary.return_cut_count,
        ))
        self.assertEqual((201, 202), (summary.first_order, summary.last_order))
        self.assertEqual(("JNG_000_6070",), summary.missing_shot_names)

    def test_manifest_update_preserves_metadata_and_sets_both_active_fields(self) -> None:
        rows = [
            _shot_row("JNG_000_0050", 900, False),
            _shot_row("JNG_000_0100", 905, True),
        ]
        rows[0].edl_order = 201
        rows[0].edl_is_active = True
        rows[0].edl_frame_ranges = ((1051, 1094),)
        rows[0].edl_proposed_range = (1041, 1100)
        rows[1].edl_order = 202
        rows[1].edl_is_active = False
        manifest = {
            "sequence_name": "JNG",
            "custom_metadata": "preserve me",
            "shot_count": 2,
            "active_shot_count": 1,
            "inactive_shot_count": 1,
            "shots": [
                {
                    "shot_name": "JNG_000_0050",
                    "order": 900,
                    "is_active": False,
                    "is_active_value": 0,
                    "start_frame": 1001,
                    "end_frame": 1100,
                    "level_path": "/Game/LevelA",
                },
                {
                    "shot_name": "JNG_000_0100",
                    "order": 905,
                    "is_active": True,
                    "is_active_value": 1,
                    "level_path": "/Game/LevelB",
                },
            ],
        }

        updated = build_updated_sequence_manifest(manifest, rows, "JNG")

        self.assertEqual("preserve me", updated["custom_metadata"])
        self.assertEqual("/Game/LevelA", updated["shots"][0]["level_path"])
        self.assertEqual(1041, updated["shots"][0]["start_frame"])
        self.assertEqual(1100, updated["shots"][0]["end_frame"])
        self.assertNotIn("edl_frame_ranges", updated["shots"][0])
        self.assertNotIn("edl_proposed_range", updated["shots"][0])
        self.assertEqual(201, updated["shots"][0]["order"])
        self.assertTrue(updated["shots"][0]["is_active"])
        self.assertEqual(1, updated["shots"][0]["is_active_value"])
        self.assertEqual(202, updated["shots"][1]["order"])
        self.assertFalse(updated["shots"][1]["is_active"])
        self.assertEqual(0, updated["shots"][1]["is_active_value"])
        self.assertEqual(1, updated["active_shot_count"])
        self.assertEqual(1, updated["inactive_shot_count"])
        self.assertEqual(900, manifest["shots"][0]["order"])

    def test_manifest_update_options_independently_preserve_original_fields(self) -> None:
        rows = [
            _shot_row("JNG_000_0050", 900, False),
            _shot_row("JNG_000_0100", 905, True),
        ]
        rows[0].edl_order = 201
        rows[0].edl_is_active = True
        rows[0].edl_proposed_range = (1041, 1100)
        rows[1].edl_order = 202
        rows[1].edl_is_active = False
        rows[1].edl_proposed_range = (1110, 1180)
        manifest = {
            "sequence_name": "JNG",
            "shot_count": 2,
            "active_shot_count": 1,
            "inactive_shot_count": 1,
            "shots": [
                {
                    "shot_name": "JNG_000_0050",
                    "order": 900,
                    "is_active": False,
                    "is_active_value": 0,
                    "start_frame": 1001,
                    "end_frame": 1150,
                },
                {
                    "shot_name": "JNG_000_0100",
                    "order": 905,
                    "is_active": True,
                    "is_active_value": 1,
                    "start_frame": 1080,
                    "end_frame": 1200,
                },
            ],
        }

        unchanged = build_updated_sequence_manifest(
            manifest,
            rows,
            "JNG",
            update_order=False,
            update_active=False,
            update_frame_range=False,
        )
        self.assertEqual(manifest, unchanged)

        order_only = build_updated_sequence_manifest(
            manifest,
            rows,
            "JNG",
            update_order=True,
            update_active=False,
            update_frame_range=False,
        )
        self.assertEqual([201, 202], [shot["order"] for shot in order_only["shots"]])
        self.assertFalse(order_only["shots"][0]["is_active"])
        self.assertEqual(1001, order_only["shots"][0]["start_frame"])
        self.assertEqual(1, order_only["active_shot_count"])

        active_only = build_updated_sequence_manifest(
            manifest,
            rows,
            "JNG",
            update_order=False,
            update_active=True,
            update_frame_range=False,
        )
        self.assertEqual([900, 905], [shot["order"] for shot in active_only["shots"]])
        self.assertTrue(active_only["shots"][0]["is_active"])
        self.assertFalse(active_only["shots"][1]["is_active"])
        self.assertEqual(1, active_only["active_shot_count"])
        self.assertEqual(1001, active_only["shots"][0]["start_frame"])

        frame_only = build_updated_sequence_manifest(
            manifest,
            rows,
            "JNG",
            update_order=False,
            update_active=False,
            update_frame_range=True,
        )
        self.assertEqual([900, 905], [shot["order"] for shot in frame_only["shots"]])
        self.assertFalse(frame_only["shots"][0]["is_active"])
        self.assertEqual((1041, 1100), (
            frame_only["shots"][0]["start_frame"],
            frame_only["shots"][0]["end_frame"],
        ))
        self.assertEqual(1, frame_only["active_shot_count"])

    def test_estimated_frames_cut_sums_inclusive_range_differences(self) -> None:
        rows = [
            _shot_row("JNG_000_0050", 201, True),
            _shot_row("JNG_000_0100", 202, True),
            _shot_row("JNG_000_0150", 203, False),
        ]
        rows[0].start_frame = 1001
        rows[0].end_frame = 1100
        rows[0].edl_proposed_range = (1021, 1080)
        rows[1].start_frame = 1101
        rows[1].end_frame = 1200
        rows[1].edl_proposed_range = (1111, 1190)
        rows[2].start_frame = 1201
        rows[2].end_frame = 1300

        self.assertEqual(60, calculate_estimated_frames_cut(rows))
        self.assertEqual(0, calculate_estimated_frames_cut([]))

    def test_keep_range_uses_original_range_and_removes_estimated_cut(self) -> None:
        row = _shot_row("JNG_000_0050", 201, True)
        row.start_frame = 1001
        row.end_frame = 1100
        row.edl_frame_ranges = ((1021, 1060),)

        refresh_edl_proposed_range(row)
        self.assertFalse(row.keep_range)
        self.assertEqual((1011, 1070), row.edl_proposed_range)
        self.assertEqual(40, calculate_estimated_frames_cut([row]))

        row.keep_range = True
        refresh_edl_proposed_range(row)
        self.assertEqual((1001, 1100), row.edl_proposed_range)
        self.assertEqual(0, calculate_estimated_frames_cut([row]))

        row.keep_range = False
        refresh_edl_proposed_range(row)
        self.assertEqual((1011, 1070), row.edl_proposed_range)

        for handle_count, expected_range, expected_cut in (
            (0, (1021, 1060), 60),
            (25, (1001, 1085), 15),
        ):
            with self.subTest(handle_count=handle_count):
                refresh_edl_proposed_range(row, handle_frame_count=handle_count)
                self.assertEqual(expected_range, row.edl_proposed_range)
                self.assertEqual(expected_cut, calculate_estimated_frames_cut([row]))

                row.keep_range = True
                refresh_edl_proposed_range(row, handle_frame_count=handle_count)
                self.assertEqual((1001, 1100), row.edl_proposed_range)
                self.assertEqual(0, calculate_estimated_frames_cut([row]))

                row.keep_range = False
                refresh_edl_proposed_range(row, handle_frame_count=handle_count)
                self.assertEqual(expected_range, row.edl_proposed_range)

    def test_export_writes_custom_handle_range_and_preserves_source(self) -> None:
        xml_text = """<xmeml><sequence><name>Edit</name><media><video><track>
<clipitem><name>JNG_000_0050.mp4</name><start>0</start><end>44</end><in>50</in><out>94</out></clipitem>
</track></video></media></sequence></xmeml>"""
        original_manifest = {
            "sequence_name": "JNG",
            "shots": [{
                "shot_name": "JNG_000_0050",
                "order": 900,
                "is_active": False,
                "start_frame": 1001,
                "end_frame": 1200,
            }],
        }
        row = _shot_row("JNG_000_0050", 900, False)
        row.start_frame = 1001
        row.end_frame = 1200

        with tempfile.TemporaryDirectory() as temporary_directory:
            xml_path = Path(temporary_directory) / "edit.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            manifest_path = Path(temporary_directory) / "jng_sequence_shots_manifest.json"
            manifest_path.write_text(json.dumps(original_manifest), encoding="utf-8")
            row.manifest_path = manifest_path
            edl_import = parse_resolve_edl_xml(xml_path)
            apply_edl_sequence_comparison(
                [row], edl_import, "JNG", 201, handle_frame_count=25,
            )

            result = export_edl_updates_to_sequence_manifest(manifest_path, [row], "JNG")
            updated = json.loads(result.output_path.read_text(encoding="utf-8"))
            source = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertEqual((1051, 1094), row.edl_frame_ranges[0])
        self.assertEqual((1026, 1119), (
            updated["shots"][0]["start_frame"],
            updated["shots"][0]["end_frame"],
        ))
        self.assertEqual(original_manifest, source)

    def test_export_overwrites_stable_updated_file_without_backup(self) -> None:
        rows = [_shot_row("JNG_000_0050", 900, False)]
        rows[0].edl_order = 201
        rows[0].edl_is_active = True
        original_manifest = {
            "sequence_name": "JNG",
            "shots": [
                {
                    "shot_name": "JNG_000_0050",
                    "order": 900,
                    "is_active": False,
                    "is_active_value": 0,
                }
            ],
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            manifest_path = Path(temporary_directory) / "jng_sequence_shots_manifest.json"
            manifest_path.write_text(
                json.dumps(original_manifest, indent=4) + "\n",
                encoding="utf-8",
            )
            first_export = export_edl_updates_to_sequence_manifest(
                manifest_path,
                rows,
                "JNG",
            )
            source_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            first_updated_data = json.loads(
                first_export.output_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                "jng_sequence_shots_manifest_updated.json",
                first_export.output_path.name,
            )
            self.assertIsNone(first_export.previous_output_backup_path)
            self.assertEqual(900, source_data["shots"][0]["order"])
            self.assertEqual(201, first_updated_data["shots"][0]["order"])

            rows[0].edl_order = 202
            second_export = export_edl_updates_to_sequence_manifest(
                manifest_path,
                rows,
                "JNG",
            )
            self.assertIsNone(second_export.previous_output_backup_path)
            second_updated_data = json.loads(
                second_export.output_path.read_text(encoding="utf-8")
            )
            source_data_after_second_export = json.loads(
                manifest_path.read_text(encoding="utf-8")
            )
            json_filenames = sorted(
                path.name for path in Path(temporary_directory).glob("*.json")
            )

        self.assertEqual(202, second_updated_data["shots"][0]["order"])
        self.assertTrue(second_updated_data["shots"][0]["is_active"])
        self.assertEqual(900, source_data_after_second_export["shots"][0]["order"])
        self.assertEqual(
            [
                "jng_sequence_shots_manifest.json",
                "jng_sequence_shots_manifest_updated.json",
            ],
            json_filenames,
        )


if __name__ == "__main__":
    unittest.main()
