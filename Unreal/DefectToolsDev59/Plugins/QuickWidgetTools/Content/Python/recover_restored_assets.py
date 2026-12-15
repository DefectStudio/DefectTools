"""Recover a restored .uasset hidden by a package/object-name mismatch.

Blueprint Execute Python Script usage (String inputs/outputs):
    import importlib, recover_restored_assets
    importlib.reload(recover_restored_assets)
    result = recover_restored_assets.run(asset_file)

Only the selected file is scanned and saved. Its internal asset object is renamed
to match the existing filename, so the same file appears in the Content Browser.
Unreal keeps an old-name redirector inside that package to preserve old object
paths. No second asset file is created and the selected filename is unchanged.
"""

import hashlib
from pathlib import Path

import unreal


_LOG_PREFIX = "[RecoverRestoredAssets]"
_PACKAGE_TAGS = (b"\xc1\x83\x2a\x9e", b"\x9e\x2a\x83\xc1")


def _resolve_source(asset_file):
    value = str(asset_file or "").strip().strip('"')
    if not value:
        raise ValueError("Choose the restored .uasset file first.")
    filename = Path(value).resolve()
    if filename.suffix.lower() != ".uasset" or not filename.is_file():
        raise ValueError("Choose an existing .uasset file.")

    content = Path(unreal.Paths.project_content_dir()).resolve()
    try:
        relative = filename.relative_to(content)
    except ValueError:
        raise ValueError("Choose a file inside the open project's Content folder.")
    if any(part.casefold() in ("__externalactors__", "__externalobjects__") for part in relative.parts):
        raise ValueError("External actor/object packages need their owning level's recovery workflow.")
    with filename.open("rb") as source:
        if source.read(4) not in _PACKAGE_TAGS:
            raise ValueError("This is not a downloaded Unreal package. Restore/download the full .uasset first.")
    package = "/Game/" + relative.with_suffix("").as_posix()
    return filename, package


def _reject_dirty_source(package):
    dirty = unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()
    if any(str(item.get_name()).casefold() == package.casefold() for item in dirty):
        raise RuntimeError("The selected source has unsaved changes in Unreal. Resolve those before recovering it.")


def _file_snapshot(filename):
    before = filename.stat()
    with filename.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").digest()
    after = filename.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("The restored file is still changing. Wait for the restore/download to finish, then try again.")
    return after.st_size, after.st_mtime_ns, digest


def _result(status, message, source, destination="", **extra):
    return dict(status=status, message=message, source=source, destination=destination, **extra)


def recover(asset_file, check_only=False):
    """Return a result dict; raise on unreadable, ambiguous, or unsafe inputs.

    ``check_only=True`` refreshes the selected file's registry entry and reports
    the proposed internal name without loading, renaming, or saving the asset.
    Recovery applies only to readable .uasset packages inside the open project's
    Content directory whose asset object still has a different name.
    """
    filename, package = _resolve_source(asset_file)
    _reject_dirty_source(package)
    original_snapshot = _file_snapshot(filename)
    preloaded_package = unreal.find_object(None, package, follow_redirectors=False)
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_files_synchronous([filename.as_posix()], True)
    assets = list(registry.get_assets_by_package_name(package, True, False) or [])
    if not assets:
        raise RuntimeError("Unreal could not read the asset from this file. See Output Log for package/version errors.")
    if any(not asset.is_valid() for asset in assets):
        raise RuntimeError("Unreal returned invalid asset data for this package.")
    primary_assets = [asset for asset in assets if not asset.is_redirector()]
    if any(str(asset.asset_name).casefold() == filename.stem.casefold() for asset in primary_assets):
        # A repaired package also contains the old-name redirector export. Match
        # its real primary first, so subsequent clicks are a harmless refresh.
        message = "Names already match. Refreshed the asset: " + package
        if not check_only:
            unreal.EditorAssetLibrary.sync_browser_to_objects([package])
        unreal.log(_LOG_PREFIX + " " + message)
        return _result("already_visible", message, package)
    if preloaded_package is not None:
        raise RuntimeError("This restored package is already loaded in Unreal. Restart the editor before repairing it so cached asset data cannot overwrite the restored file.")
    if any(asset.is_redirector() for asset in assets):
        raise RuntimeError("The selected package contains redirectors without a matching primary asset and needs manual inspection.")
    if len(primary_assets) != 1:
        names = ", ".join(str(asset.asset_name) for asset in assets)
        raise RuntimeError("This package contains multiple asset objects and needs manual inspection: " + names)

    source = package + "." + str(primary_assets[0].asset_name)
    target = package + "." + filename.stem
    if check_only:
        message = "Ready to repair this file in place: " + source + " -> " + target
        unreal.log(_LOG_PREFIX + " " + message)
        return _result("checked", message, source, package, object_path=target, filename=filename.as_posix())

    # Fully load the selected package before the collision check. UObject.rename
    # cannot request REN_Test from Python and a name collision is a native fatal
    # error, so check both exact paths with redirector following disabled.
    outer = unreal.load_package(package)
    asset = primary_assets[0].get_asset()
    if outer is None or asset is None:
        raise RuntimeError("Unreal could not load the restored asset. See Output Log.")
    if asset.get_outermost() != outer or str(outer.get_name()).casefold() != package.casefold():
        raise RuntimeError("The loaded asset does not belong to the selected file's package.")
    if asset.get_path_name() != source:
        raise RuntimeError("The loaded object differs from the selected file's registry data. Reload the selected asset before retrying.")
    _reject_dirty_source(package)
    for existing in (
        unreal.find_object(outer, filename.stem, follow_redirectors=False),
        unreal.find_object(None, target, follow_redirectors=False),
    ):
        if existing is not None and existing != asset:
            raise RuntimeError("Another object already uses the required name inside this package. Nothing was renamed or saved.")
    if _file_snapshot(filename) != original_snapshot:
        raise RuntimeError("The restored file changed during inspection. Nothing was renamed or saved; finish the restore/download first.")

    # Leaving outer=None keeps the existing package and therefore filename.
    # Unreal's native Rename also keeps the old object path as an internal alias.
    if not asset.rename(name=filename.stem, outer=None):
        raise RuntimeError("Unreal could not rename the internal asset object. No file was saved.")
    if asset.get_outermost() != outer or asset.get_path_name() != target:
        raise RuntimeError("The internal rename did not keep the expected package/name. No file was saved; an unsaved rename may remain in memory.")
    try:
        unchanged = _file_snapshot(filename) == original_snapshot
    except (OSError, RuntimeError) as error:
        raise RuntimeError("The file could not be verified before saving. No file was saved by recovery; the internal rename remains unsaved in memory. Resolve/reload it before retrying.") from error
    if not unchanged:
        raise RuntimeError("The file changed before saving. No file was saved by recovery; the internal rename remains unsaved in memory. Resolve/reload it before retrying.")
    try:
        saved = unreal.EditorLoadingAndSavingUtils.save_packages([outer], False)
    except Exception as error:
        raise RuntimeError("Unreal could not save the selected file. The internal rename may remain unsaved in memory; resolve/reload it before retrying. " + str(error)) from error
    if not saved:
        raise RuntimeError("Unreal could not save the selected file. The internal rename may remain unsaved in memory; resolve/reload it before retrying.")

    registry.scan_files_synchronous([filename.as_posix()], True)
    saved_assets = list(registry.get_assets_by_package_name(package, True, False) or [])
    if not any(
        not entry.is_redirector() and entry.is_u_asset()
        and str(entry.asset_name).casefold() == filename.stem.casefold()
        for entry in saved_assets
    ):
        raise RuntimeError("The selected file was saved, but Unreal has not recognized its repaired primary asset. See Output Log.")
    unreal.EditorAssetLibrary.sync_browser_to_objects([package])
    message = "Repaired in place and selected: " + package
    unreal.log(_LOG_PREFIX + " " + message)
    return _result("repaired", message, source, package, object_path=target, filename=filename.as_posix())


def run(asset_file):
    """Blueprint-friendly wrapper returning a user-facing result String."""
    try:
        return recover(asset_file)["message"]
    except Exception as error:
        message = "Recovery failed: " + str(error)
        unreal.log_error(_LOG_PREFIX + " " + message)
        return message
