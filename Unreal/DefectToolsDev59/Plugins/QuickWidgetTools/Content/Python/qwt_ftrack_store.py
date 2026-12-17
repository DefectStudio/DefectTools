"""Local Publish credentials. Call save only after Ftrack verifies the artist.

The entire record is protected with the signed-in Windows user's DPAPI key.
Binding to the config path and show prevents a copied save being used by a
different project. A moved project must be initialized again. Never log load().
"""

import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import tempfile


FILE_NAME = "FtrackCredentials.json"
_MAX_FILE = 65536
_VERSION = 1
_CRYPTPROTECT_UI_FORBIDDEN = 1


class StorageError(Exception):
    """Safe to display to artists. No credentials or raw Windows errors."""


def _path(config_dir):
    if not config_dir:
        raise StorageError("Could not find this project's settings folder.")
    return Path(config_dir) / FILE_NAME


def _scope(path, project_name):
    # This is a public discriminator. DPAPI provides the secret and integrity.
    scope = ["QuickWidgetTools/Ftrack", _VERSION, "defect.ftrackapp.com",
             os.path.normcase(str(path.parent.resolve())), project_name.casefold()]
    return hashlib.sha256(json.dumps(scope).encode("ascii")).digest()


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def _crypt(data, scope, *, decrypt=False):
    """Use current-user DPAPI, without machine-wide access or UI prompts."""
    if os.name != "nt":
        raise StorageError("Saving Ftrack credentials requires Windows.")
    crypt32 = ctypes.WinDLL("crypt32.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    kernel32 = ctypes.WinDLL("kernel32.dll", winmode=0x800)
    operation = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    blob_ptr = ctypes.POINTER(_Blob)
    void_ptr = ctypes.c_void_p
    # Both optional description arguments are always NULL.
    operation.argtypes = [blob_ptr, void_ptr, blob_ptr, void_ptr, void_ptr, ctypes.c_uint32, blob_ptr]
    operation.restype = ctypes.c_int
    kernel32.LocalFree.argtypes = [void_ptr]
    kernel32.LocalFree.restype = void_ptr

    source = ctypes.create_string_buffer(data, len(data))
    entropy = ctypes.create_string_buffer(scope, len(scope))
    src = _Blob(len(data), ctypes.addressof(source))
    extra = _Blob(len(scope), ctypes.addressof(entropy))
    out = _Blob()
    try:
        ok = operation(ctypes.byref(src), None, ctypes.byref(extra), None, None,
                       _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out))
        if not ok or not out.data or not out.size:
            raise ValueError("DPAPI operation failed")
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.memset(src.data, 0, src.size)
        if out.data:
            ctypes.memset(out.data, 0, out.size)
            kernel32.LocalFree(out.data)


def _record(username, api_key, project_name, project_id):
    fields = dict(username=username, api_key=api_key, project_name=project_name, project_id=project_id)
    if any(not isinstance(value, str) or not value.isprintable() or not value.strip()
           or len(value.encode("utf-8")) > 4096 for value in fields.values()):
        raise StorageError("Check the Ftrack username, personal API key and project settings.")
    fields = {k: v.strip() for k, v in fields.items()}
    if any(c.isspace() for c in fields["api_key"] + fields["project_id"]):
        raise StorageError("Check the personal API key and project settings.")
    return fields


def _replace(path, encoded):
    # Only ciphertext reaches disk, even if Unreal closes mid-save. The final
    # rename stays on the same volume and preserves a previous file on failure.
    tmp = tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, prefix=".Ftrack-",
                                      suffix=".tmp", delete=False)
    try:
        with tmp:
            tmp.write(encoded)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def save(config_dir, username, api_key, project_name, project_id):
    """Replace a verified connection atomically. Return only non-secret metadata."""
    try:
        path = _path(config_dir)
        data = _record(username, api_key, project_name, project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        protected = _crypt(raw, _scope(path, data["project_name"]))
        envelope = dict(version=_VERSION, protected=base64.b64encode(protected).decode("ascii"))
        encoded = json.dumps(envelope).encode("ascii")
        if len(encoded) > _MAX_FILE:
            raise StorageError("The Ftrack credentials are too large to save.")
        _replace(path, encoded)
        del data["api_key"]
        return data
    except StorageError:
        raise
    except Exception:
        raise StorageError("Could not save Ftrack credentials. Check Windows access to this project's Saved folder.") from None


def load(config_dir, project_name):
    """Return the credentials for this project, or None if no save exists."""
    path = _path(config_dir)
    try:
        with path.open("rb") as stream:
            encoded = stream.read(_MAX_FILE + 1)
    except FileNotFoundError:
        return None
    except OSError:
        raise StorageError("Could not read Ftrack credentials. Check access to this project's Saved folder.") from None

    try:
        if len(encoded) > _MAX_FILE:
            raise ValueError
        envelope = json.loads(encoded)
        if set(envelope) != {"version", "protected"} or envelope["version"] != _VERSION:
            raise ValueError
        protected = base64.b64decode(envelope["protected"], validate=True)
        if not protected:
            raise ValueError
        project_name = project_name.strip()
        payload = _crypt(protected, _scope(path, project_name), decrypt=True)
        data = _record(**json.loads(payload))
        if data["project_name"].casefold() != project_name.casefold():
            raise ValueError
        return data
    except Exception:
        raise StorageError("Could not unlock the saved Ftrack account for this project and Windows user. Initialize again.") from None


def exists(config_dir):
    """Also detect an unreadable save so the artist can forget it."""
    try:
        return _path(config_dir).is_file()
    except OSError:
        raise StorageError("Could not check for a saved Ftrack account.") from None


def forget(config_dir):
    """Remove only this project's Ftrack file. Return whether it existed."""
    try:
        _path(config_dir).unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        raise StorageError("Could not forget this Ftrack account. Check access to this project's Saved folder.") from None
