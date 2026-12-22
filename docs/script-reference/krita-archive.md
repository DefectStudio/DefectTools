# Krita archive

[All scripts](README.md) · 5 files · Static review at `35d50d4` · 21 December 2026

## [__init__.py](../../Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/__init__.py)

`Unreal Krita Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/__init__.py` · Python

Register the archived Iron Widow Krita extension.

**How it works**  
At package import, Krita obtains its application instance and adds CardExtension, which defines the bridge actions.

**Effects and checks**  
Changes the open Krita interface. Load through the matching plugin distribution. Importing this file in stock Python will lack the Krita host.

## [context.py](../../Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/context.py)

`Unreal Krita Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/context.py` · Python

Keep Krita exchanges within the configured show.

**How it works**  
Loads data_root from the adjacent project.json at import and resolves the candidate path in owned() before checking it against that root.

**Effects and checks**  
Rejects links outside the project. Verify the project configuration and link rather than redirecting a return to a similarly named shot.

**Source symbols**  
[`owned`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/context.py#L4)

## [krita_card_export.py](../../Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py)

`Unreal Krita Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py` · Python

Export a Krita cutout for placement in Unreal.

**How it works**  
CardDialog selects the active RGBA layer, optional clipping selection, shot manifest and canvas anchor. export_node checks alpha and anchor bounds.

**Effects and checks**  
Writes a versioned PNG and card.json, then updates cards/latest.json. Verify the preview before using the latest export in Unreal. A selection only clips pixels.

**Source symbols**  
[`rgba`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py#L13) · [`export_node`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py#L33) · [`CardDialog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py#L61) · [`CardExtension`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py#L105) · [`install`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_card_export.py#L128)

## [krita_layer_export.py](../../Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py)

`Unreal Krita Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py` · Python

Return an annotated Krita painting group to its linked Unreal layer.

**How it works**  
Validates the layer link, shot reference and framing. new_workspace creates a layered painting document with protected RGB and depth references.

**Effects and checks**  
The return writes a versioned PNG and painting-return.json and updates the latest pointer. Confirm the exact bound group before sending. Creating a workspace also saves a new painting file.

**Source symbols**  
[`read`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L11) · [`sha`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L12) · [`catalog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L13) · [`check_link`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L22) · [`annotations`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L30) · [`annotate`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L33) · [`export_group`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L36) · [`put_png`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/krita_layer_export.py#L53)

## [live_preview.py](../../Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/live_preview.py)

`Unreal Krita Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/live_preview.py` · Python

Preview one painting layer or group on a locally bound Unreal mesh.

**How it works**  
LiveDialog binds the chosen node, debounces edits and sends changed full PNG frames to the local receiver. Commit requires an acknowledged preview that still matches.

**Effects and checks**  
Commit changes the Unreal painting. Save the KRA separately. Use Stop Sending or Full Resync when switching nodes or recovering a preview.

**Source symbols**  
[`LiveDialog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/live_preview.py#L11) · [`open_dialog`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/live_preview.py#L104) · [`install`](https://github.com/DefectStudio/DefectTools/blob/35d50d42333db3ba766b32e45b7119d2b07bd140/Unreal%20Krita%20Bridge/Unreal-Krita-Bridge-Programmer-Handoff-2026-09-23/IronWidow-Krita-Bridge-2026-09-23/ironwidow_krita/live_preview.py#L109)
