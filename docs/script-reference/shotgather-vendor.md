# ShotGather vendor

[All scripts](README.md) · 12 files · Static review at `35d50d4` · 21 December 2026

## [__init__.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/__init__.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/__init__.py` · Dependency

Initialize bundled PySide6 for ShotGather’s Qt interface.

**How it works**  
Import establishes Qt DLL search locations and makes installed Qt submodules discoverable through lazy attribute access.

**Effects and checks**  
Changes library loading in this process. Keep the shipped runtime together. Diagnose version errors with ShotGather’s --diagnose action.

**Source symbols**  
[`ModuleDict`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/__init__.py#L131) · [`SubModule`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/__init__.py#L139)

## [_config.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/_config.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/_config.py` · Dependency

Describe the PySide6 build packaged with ShotGather.

**How it works**  
Lists built Qt modules, library compatibility versions and package metadata for consumers importing the configuration.

**Effects and checks**  
Reports 6.12.1 in this checkout. A listed module still needs its binaries and dependencies. Use this for diagnosis rather than editing version strings.

## [_git_pyside_version.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/_git_pyside_version.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/_git_pyside_version.py` · Dependency

Supply the bundled PySide release components to build tooling.

**How it works**  
Stores major, minor, patch, pre-release and Chromium metadata. Direct execution prints the release fields for CMake.

**Effects and checks**  
Produces build-version text. Use --diagnose in the ShotGather launcher to verify which installed bindings actually load.

## [__init__.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/support/__init__.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/support/__init__.py` · Dependency

Initialize the PySide6 support package.

**How it works**  
Import exposes VoidPtr from the native Shiboken binding to Qt helpers.

**Effects and checks**  
Requires the paired native module. An import failure points to the bundled binding installation and can occur before any show is loaded.

## [auto_property_helper.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/support/auto_property_helper.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/support/auto_property_helper.py` · Dependency

Implement the Python side of PySide6 automatic Qt properties.

**How it works**  
The decorator helper inspects attributes, infers Qt types, connects change signals and tracks observers and computed values.

**Effects and checks**  
Creates reactive properties and notifications on decorated classes. Inspect missing notify signals or type inference here when debugging a binding issue.

**Source symbols**  
[`InitAttributeFinder`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/auto_property_helper.py#L78) · [`find_init_attributes`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/auto_property_helper.py#L123) · [`augment_class`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/auto_property_helper.py#L597)

## [deprecated.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/support/deprecated.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/support/deprecated.py` · Dependency

Reserve PySide6’s compatibility hook for removed interfaces.

**How it works**  
The bundled module describes how fix_for_&lt;module&gt; functions would restore old APIs with warnings during import.

**Effects and checks**  
This version contains no active compatibility fixes. Check the actual Qt API before assuming that a removed function still works.

## [generate_pyi.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/support/generate_pyi.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/support/generate_pyi.py` · Dependency

Generate Python type stubs for PySide6 modules.

**How it works**  
generate_all_pyi validates requested module names or all, imports the bindings and applies the selected naming and property features.

**Effects and checks**  
Writes .pyi files to --outpath or the binary location by default. This is developer tooling and can modify the runtime folder.

**Source symbols**  
[`generate_all_pyi`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/generate_pyi.py#L26)

## [qml_component_helper.py](../../tools/ShotGather/runtime/Lib/site-packages/PySide6/support/qml_component_helper.py)

`tools/ShotGather/runtime/Lib/site-packages/PySide6/support/qml_component_helper.py` · Dependency

Expose a QML component to Python through PySide6.

**How it works**  
create_factory builds a component factory. QmlObject wraps the underlying Qt object and dispatches attribute access and method calls.

**Effects and checks**  
Creates and interacts with live QML instances. A QML load error belongs to this Qt support layer rather than the render scan.

**Source symbols**  
[`QmlObject`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/qml_component_helper.py#L48) · [`QmlComponentFactory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/qml_component_helper.py#L124) · [`create_factory`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/Lib/site-packages/PySide6/support/qml_component_helper.py#L183)

## [__init__.py](../../tools/ShotGather/runtime/Lib/site-packages/shiboken6/__init__.py)

`tools/ShotGather/runtime/Lib/site-packages/shiboken6/__init__.py` · Dependency

Bootstrap the bundled Shiboken binding used by PySide6.

**How it works**  
Loads signature-support dependencies before importing the native Shiboken API. Exposes version information and the supported Python range.

**Effects and checks**  
A native import failure prevents the Qt app from starting. Check the packaged Python and PySide versions together.

## [_config.py](../../tools/ShotGather/runtime/Lib/site-packages/shiboken6/_config.py)

`tools/ShotGather/runtime/Lib/site-packages/shiboken6/_config.py` · Dependency

Expose Shiboken build and shared-library version information.

**How it works**  
The bundled configuration defines the package release, build date and library compatibility version for imports by build or runtime utilities.

**Effects and checks**  
Read these values when diagnosing mismatched native libraries. Configuration values alone cannot confirm that the library loaded.

## [_git_shiboken_module_version.py](../../tools/ShotGather/runtime/Lib/site-packages/shiboken6/_git_shiboken_module_version.py)

`tools/ShotGather/runtime/Lib/site-packages/shiboken6/_git_shiboken_module_version.py` · Dependency

Provide Shiboken’s version components for CMake.

**How it works**  
Combines major, minor, patch and optional release fields into a machine-readable line when run directly.

**Effects and checks**  
Supplies build metadata only. Compare with the version imported from the shipped Shiboken package if bindings appear inconsistent.

## [generate_copyright.py](../../tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py)

`tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py` · Dependency

Generate the bundled libjpeg attribution file.

**How it works**  
Scans C and header comments, extracts copyright holders, consolidates years and reports statements it cannot parse.

**Effects and checks**  
Rewrites COPYRIGHT.txt in the license source area. It belongs to dependency maintenance and has no role in rendering or publishing.

**Source symbols**  
[`header_comment`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py#L33) · [`comment_lines`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py#L38) · [`copyright_statements`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py#L48) · [`parse_years`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py#L69) · [`format_years`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py#L83) · [`main`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/tools/ShotGather/runtime/licenses/qtbase/src/3rdparty/libjpeg/generate_copyright.py#L97)
