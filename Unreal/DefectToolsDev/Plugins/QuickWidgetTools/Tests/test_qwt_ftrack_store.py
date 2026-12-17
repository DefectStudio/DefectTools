"""Windows integration tests, using synthetic data in a disposable project."""
import base64
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch

import importlib.util
from pathlib import Path
import os

_file = Path(__file__).resolve().parents[1] / "Content" / "Python" / "qwt_ftrack_store.py"
_spec = importlib.util.spec_from_file_location("qwt_ftrack_store", _file)
store = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(store)


@unittest.skipUnless(os.name == "nt", "Windows DPAPI")
class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="QWTFtrackTest-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cfg = self.root / "TestProject" / "Saved" / "Config" / "WindowsEditor"
        self.path = self.cfg / "FtrackCredentials.json"
        self.data = dict(username="bogus.artist@example.invalid", api_key="only-synthetic-test-value",
                         project_name="FakeShow_001", project_id="fake-project-id")

    def save(self):
        return store.save(self.cfg, **self.data)

    def load(self):
        return store.load(self.cfg, self.data["project_name"])

    def assert_protected(self, raw):
        for value in self.data.values():
            self.assertNotIn(value.encode("utf-8"), raw)
        envelope = json.loads(raw)
        self.assertEqual(set(envelope), {"version", "protected"})
        payload = base64.b64decode(envelope["protected"], validate=True)
        for value in self.data.values():
            self.assertNotIn(value.encode("utf-8"), payload)

    def test_empty_directory_non_mutating(self):
        self.assertFalse(store.exists(self.cfg))
        self.assertIsNone(self.load())
        self.assertFalse(store.forget(self.cfg))
        self.assertFalse(self.cfg.exists())

    def test_save_load_forget(self):
        metadata = self.save()
        self.assertEqual(metadata, {k:v for k,v in self.data.items() if k!="api_key"})
        self.assertTrue(store.exists(self.cfg))
        self.assert_protected(self.path.read_bytes())
        self.assertEqual(self.load(), self.data)
        self.assertEqual(store.load(str(self.cfg).upper(), "fakeshow_001"), self.data)
        neighbor = self.cfg / "QuickWidgetToolsSettings.ini"
        neighbor.write_text("untouched")
        self.assertTrue(store.forget(self.cfg))
        self.assertFalse(store.exists(self.cfg))
        self.assertEqual(neighbor.read_text(), "untouched")
        self.assertFalse(store.forget(self.cfg))
        self.assertIsNone(self.load())

    def test_replacing_credentials(self):
        self.save()
        first = self.path.read_bytes()
        self.save()
        self.assertNotEqual(self.path.read_bytes(), first)
        self.data["username"] = "other-user@example.invalid"
        self.data["project_name"] = "Fak\u00e9 Show"
        self.data["api_key"] = "another-synthetic-value"
        self.save()
        self.assert_protected(self.path.read_bytes())
        self.assertEqual(self.load(), self.data)

    def test_copy_to_different_project(self):
        self.save()
        moved = self.root / "OtherProject" / "Saved" / "Config" / "WindowsEditor"
        shutil.copytree(self.cfg, moved)
        with self.assertRaises(store.StorageError):
            store.load(moved, self.data["project_name"])
        with self.assertRaises(store.StorageError):
            store.load(self.cfg, "AnotherProject")
        self.assertEqual(self.load(), self.data)

    def test_invalid_inputs_preserve_previous(self):
        self.save()
        before = self.path.read_bytes()
        for k in self.data:
            for v in ("", None, "\r\nheader", "x"*4097, " ", 123):
                with self.assertRaises(store.StorageError):
                    store.save(self.cfg, **{**self.data,k:v})
                self.assertEqual(self.path.read_bytes(),before)

    def test_tamper_detection(self):
        self.save()
        envelope = json.loads(self.path.read_bytes())
        data = bytearray(base64.b64decode(envelope["protected"]))
        data[len(data)//2] ^= 1
        tampered = {**envelope,"protected":base64.b64encode(data).decode("ascii")}
        for invalid in (b"", b"{", b"x"*65537, json.dumps(tampered).encode(),
                        json.dumps({**envelope,"version":999}).encode(),
                        json.dumps({**envelope,"protected":"!"}).encode(),
                        json.dumps({**envelope,"username":"someone else"}).encode()):
            self.path.write_bytes(invalid)
            with self.assertRaises(store.StorageError):
                self.load()
            self.assertEqual(invalid,self.path.read_bytes())
        self.assertTrue(store.exists(self.cfg))
        self.assertTrue(store.forget(self.cfg))

    def test_error_redaction_and_replace_rollback(self):
        self.save()
        before = self.path.read_bytes()
        secret = self.data["api_key"]
        def fail_rename(temp, final):
            self.assertEqual(Path(temp).parent,self.cfg)
            self.assert_protected(Path(temp).read_bytes())
            self.assertEqual(Path(final), self.path)
            raise PermissionError(secret)
        with patch.object(store.os, "replace", side_effect=fail_rename) as mocked:
            with self.assertRaises(store.StorageError) as exc:
                self.save()
            mocked.assert_called_once()
            self.assertNotIn(secret,str(exc.exception))
            self.assertIsNone(exc.exception.__cause__)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(list(self.cfg.iterdir()),[self.path])
        self.assertEqual(self.load(),self.data)

    def test_sync_rollback(self):
        self.save()
        before = self.path.read_bytes()
        with patch.object(store.os, "fsync", side_effect=OSError("disk full")):
            with self.assertRaises(store.StorageError):
                self.save()
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(list(self.cfg.iterdir()),[self.path])
        self.assertEqual(self.load(),self.data)

    def test_dpapi_failure_preserves_previous(self):
        self.save()
        before = self.path.read_bytes()
        with patch.object(store, "_crypt", side_effect=OSError(self.data["api_key"])):
            for fn in (self.save,self.load):
                with self.assertRaises(store.StorageError) as err:
                    fn()
                self.assertNotIn(self.data["api_key"],str(err.exception))
        self.assertEqual(list(self.cfg.iterdir()),[self.path])
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.load(),self.data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
