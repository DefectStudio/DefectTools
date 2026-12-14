"""Numeric review ordering metadata, isolated from ftrack and real media uploads."""

from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import test_ftrack_backend as nightly
from shotgather import ftrack_order as order


def version_configuration(identifier="version-order", project_id="demo", kind="number"):
    return dict(id=identifier, key="shot_order", entity_type="assetversion",
                project_id=project_id, object_type_id=None, object_type=None,
                type=nightly.entity(kind), read_security_roles=[], write_security_roles=[])


class DailiesOrderTests(TestCase):
    setUp = nightly.NightlyTests.setUp
    execute = nightly.NightlyTests.execute
    confirm = nightly.NightlyTests.confirm

    def add_row(self, name, shot_order):
        path = self.folder / (name + "_beauty.mp4")
        path.write_bytes(b"example")
        self.request["rows"].append(dict(self.request["rows"][0], path=str(path),
                                         shot=name, order=shot_order,
                                         mtime_ns=path.stat().st_mtime_ns))

    def test_dailies_creates_numeric_field_and_retries_without_uploading(self):
        self.request["rows"][0]["order"] = 10
        self.add_row("ABC_000_0020", 2)
        self.confirm()
        self.assertEqual(len(self.db["CustomAttributeConfiguration"]), 1)
        self.assertFalse(self.db["CustomAttributeValue"])
        self.media.publish.reset_mock()

        before = self.session.writes
        preview = self.execute("preview_dailies")
        self.assertEqual(self.session.writes, before)
        self.assertFalse(self.db["CustomAttributeValue"])
        self.assertIn("numeric version Shot Order Number", preview["summary"])
        result = self.execute("dailies", preview["token"])

        source, configured = self.db["CustomAttributeConfiguration"]
        self.assertEqual(configured["entity_type"], "assetversion")
        self.assertEqual(configured["project_id"], "demo")
        self.assertIsNone(configured["object_type_id"])
        self.assertIsNone(configured["default"])
        self.assertEqual(configured["type"]["name"], "number")
        for key in ("read_security_roles", "write_security_roles"):
            self.assertEqual(configured[key], source[key])
        by_id = {v["id"]: v for v in self.db["AssetVersion"]}
        values = self.db["CustomAttributeValue"]
        self.assertEqual(sorted(v["value"] for v in values), [2, 10])
        ordered = sorted(values, key=lambda v: v["value"])
        self.assertIn("ABC_000_0020", by_id[ordered[0]["entity_id"]]["comment"])
        self.assertEqual(len(self.db["AssetVersionList"]), 1)
        self.assertIn("sort Versions by Shot Order Number ascending", result["summary"])

        before = self.session.writes
        self.confirm("preview_dailies", "dailies")
        self.assertEqual(self.session.writes, before)
        self.assertEqual(len(self.db["AssetVersion"]), 2)
        self.assertEqual(len(self.db["CustomAttributeValue"]), 2)
        self.media.publish.assert_not_called()

    def test_dailies_repairs_metadata_only_on_this_gathers_versions(self):
        self.confirm()
        self.confirm("preview_dailies", "dailies")
        review, = self.db["AssetVersionList"]
        review_id = review["id"]
        value, = self.db["CustomAttributeValue"]
        value["value"] = 999
        unrelated = dict(value, entity_id="another-gather", value=44)
        other_field = dict(value, configuration_id="another-field", value=55)
        self.db["CustomAttributeValue"].extend([unrelated, other_field])
        self.media.publish.reset_mock()

        self.confirm("preview_dailies", "dailies")
        self.assertEqual(value["value"], 123)
        self.assertEqual(unrelated["value"], 44)
        self.assertEqual(other_field["value"], 55)
        self.assertEqual([v["id"] for v in self.db["AssetVersionList"]], [review_id])
        self.assertEqual(len(self.db["AssetVersion"]), 1)
        self.media.publish.assert_not_called()

    def test_bypass_uses_shot_order_and_preserves_version_if_source_is_missing(self):
        self.confirm()
        self.request["rows"][0]["order"] = None
        shot, = self.db["Shot"]
        shot["custom_attributes"]["shot_order"] = 7
        untouched = deepcopy(shot["custom_attributes"])
        self.media.publish.reset_mock()
        self.confirm("preview_dailies", "dailies")
        value, = self.db["CustomAttributeValue"]
        self.assertEqual(value["value"], 7)
        self.assertEqual(shot["custom_attributes"], untouched)

        shot["custom_attributes"].pop("shot_order")
        before = self.session.writes
        self.confirm("preview_dailies", "dailies")
        self.assertEqual(self.session.writes, before)
        self.assertEqual(value["value"], 7)
        self.assertFalse(shot["custom_attributes"])
        self.media.publish.assert_not_called()

    def test_preview_token_detects_changed_version_value(self):
        self.confirm()
        self.confirm("preview_dailies", "dailies")
        preview = self.execute("preview_dailies")
        self.db["CustomAttributeValue"][0]["value"] = 777
        before = self.session.writes
        with self.assertRaisesRegex(ValueError, "changed"):
            self.execute("dailies", preview["token"])
        self.assertEqual(self.session.writes, before)
        self.assertEqual(self.db["CustomAttributeValue"][0]["value"], 777)

    def test_preview_token_detects_changed_bypass_source(self):
        self.confirm()
        self.request["rows"][0]["order"] = None
        preview = self.execute("preview_dailies")
        self.db["Shot"][0]["custom_attributes"]["shot_order"] = 456
        before = self.session.writes
        with self.assertRaisesRegex(ValueError, "changed"):
            self.execute("dailies", preview["token"])
        self.assertEqual(self.session.writes, before)
        self.assertFalse(self.db["CustomAttributeValue"])

    def test_invalid_numeric_input_rejected_before_dailies_changes(self):
        self.confirm()
        before = self.session.writes
        for invalid in (True, "2", float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=invalid):
                self.request["rows"][0]["order"] = invalid
                with self.assertRaisesRegex(ValueError, "invalid numeric"):
                    self.execute("preview_dailies")
                self.assertEqual(self.session.writes, before)
                self.assertFalse(self.db["AssetVersionList"])
                self.assertFalse(self.db["CustomAttributeValue"])


class OrderConfigurationTests(TestCase):
    def setUp(self):
        self.session = nightly.FakeSession()
        self.project = self.session.db["Project"][0]
        self.entry = SimpleNamespace(row={"order": 2, "shot": "ABC_000_0010"},
                                     shot={"custom_attributes": {"shot_order": 9}},
                                     version={"id": "version-1"})

    def plan(self):
        return order.plan(self.session, self.project, [self.entry])

    def test_project_numeric_configuration_overrides_global_and_other_projects(self):
        global_config = version_configuration("global", None)
        local = version_configuration()
        foreign = version_configuration("foreign", "another-project")
        self.session.db["CustomAttributeConfiguration"].extend([global_config, local, foreign])
        values = self.session.db["CustomAttributeValue"]
        values.extend([
            dict(configuration_id=local["id"], entity_id="version-1", value=10),
            dict(configuration_id="global", entity_id="version-1", value=100),
            dict(configuration_id=local["id"], entity_id="other-version", value=200),
        ])
        planned = self.plan()
        self.assertIs(planned.configuration, local)
        self.assertIsNone(planned.create)
        self.assertEqual(planned.changes, 1)
        self.assertEqual(self.session.writes, 0)
        order.save(self.session, planned)
        self.assertEqual([v["value"] for v in values], [2, 100, 200])
        self.assertEqual(len(self.session.db["CustomAttributeConfiguration"]), 4)

    def test_missing_order_never_creates_a_zero_default(self):
        self.entry.row["order"] = None
        self.entry.shot["custom_attributes"].clear()
        planned = self.plan()
        self.assertFalse(planned.items)
        self.assertIsNone(planned.configuration)
        self.assertIsNone(planned.create)
        order.save(self.session, planned)
        self.assertEqual(self.session.writes, 0)
        self.assertFalse(self.session.db["CustomAttributeValue"])

    def test_text_or_ambiguous_target_configuration_fails_without_writes(self):
        configs = self.session.db["CustomAttributeConfiguration"]
        configs.append(version_configuration(kind="text"))
        with self.assertRaisesRegex(ValueError, "must be a number"):
            self.plan()
        configs[-1] = version_configuration()
        configs.append(version_configuration("duplicate"))
        with self.assertRaisesRegex(ValueError, "Multiple"):
            self.plan()
        self.assertEqual(self.session.writes, 0)
        self.assertFalse(self.session.db["CustomAttributeValue"])

    def test_missing_source_configuration_or_numeric_type_fails_without_writes(self):
        configs = self.session.db["CustomAttributeConfiguration"]
        saved = configs.pop()
        with self.assertRaisesRegex(ValueError, "Configure the project's Shot"):
            self.plan()
        configs.append(saved)
        self.session.db["CustomAttributeType"].clear()
        with self.assertRaisesRegex(ValueError, "one numeric custom attribute type"):
            self.plan()
        self.assertEqual(self.session.writes, 0)

    def test_save_rejects_unverified_remote_values(self):
        planned = self.plan()
        with patch.object(self.session, "query", return_value=nightly.Results([])):
            with self.assertRaisesRegex(RuntimeError, "Could not verify"):
                order.save(self.session, planned)
