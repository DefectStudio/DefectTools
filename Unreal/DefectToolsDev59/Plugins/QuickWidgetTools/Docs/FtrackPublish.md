# Publish · Ftrack setup

Open **Quick Widget Tools → Publish**. The Ftrack panel shows the local **Saved account** summary or the setup form immediately. Select **Initialize** to verify a saved account and show **Connected as**. The widget reads the show from Initialize Project and falls back to the project filename when the show is blank. Opening the Publish tab alone does not contact Ftrack.

1. **Find username** opens the studio's My account page. Use the value labeled **Email (Username)**.
2. **Find API key** opens **Security settings**. Copy your **Personal API key** into the masked field. Resetting the key can break existing integrations. Both shortcuts open through the system default browser. Sign in to the studio there if prompted.
3. **Test & Save** checks your active user and visibility of the named project over HTTPS. It saves only after both checks pass. The check does not publish anything or test write permission.

**Change account** keeps that connection until the replacement passes verification. **Cancel** discards pending input and restores the saved summary or blank setup form. **Forget connection** asks before removing the local save and leaves the Ftrack key active.

Windows encrypts the record for the current Windows user with DPAPI. The file is **FtrackCredentials.json** beside **QuickWidgetToolsSettings.ini** under the project's Saved/Config folder. Clearing Saved, switching Windows accounts or moving the project can require setup again. Use a separate checkout per artist. Keep Saved excluded from source control.

## Editing the tool

Open **WBP_99_Publish → Event Graph** in the plugin's EditorWidgets folder. Event Construct runs `qwt_ftrack_publish.on_open()` to show the local project and account. Each On Clicked event connects to its own Execute Python Command node. These commands import qwt_ftrack_publish and call the matching function. Keep private input out of command strings and logs.

The Python files live in QuickWidgetTools/Content/Python.

- **qwt_ftrack_publish.py** handles the form, browser shortcuts, nonblocking verification and account controls.
- **qwt_ftrack_client.py** contains the studio URL and the two read-only Ftrack queries.
- **qwt_ftrack_store.py** handles user-scoped encryption, replacement and removal.

The widget uses Unreal's bundled Python. It requires no separate MCP installation. The standalone tests in Tests use synthetic credentials and mocked HTTP responses.

## Publish Nightly from the Rendering Tool

1. Use **Publish → Initialize → Test & Save** for this project. The artist needs permission to publish and edit the relevant shots. Install FFmpeg and FFprobe on the Windows PATH before opening Unreal for new uploads.
2. Choose the **Seq** or **Show** column in **Rendering Tool**. For **Seq**, select the sequence in the picker above the shot list. Follow the same column from gathering through review.
3. Click the corresponding publish button to preview. Check the account, project, scope, gather timestamp, new shots, tasks, reactivations, omissions and shot order changes. The Output Log contains the per-shot plan under `[QWT Nightly]`. Decline the confirmation to inspect the plan without writing. Confirm only when the batch is correct.
4. The progress counter includes one entry per eligible video followed by one entry per additional shot needing only activity or order changes. Click the progress button to stop after the current operation. Completed changes remain. Use the same publish button on the same gather to resume and reuse verified versions. A fresh gather starts another Nightly batch.

| Selected sequence only | All production sequences |
| --- | --- |
| Gather Seq MP4 | Gather Show MP4 |
| Publish Seq Ftrack | Publish Show Ftrack |
| Create Seq Dailies | Create Show Dailies |

Both gathers copy the latest active beauty MP4s with the shot order at the front of each filename. For example, a TOR gather can produce `sequences/TOR/_output/20261217_0837_heroMP4s/3000_TOR_000_0050_beauty_v018.mp4`. Show gathers use `sequences/_output/`. A second gather into the same location in one minute gets a suffix such as `_02`.

Each gather records its successful copies beside the project settings in `Saved/Config/WindowsEditor`. Each sequence has its own file, such as `QuickWidgetToolsLastGatherMP4_TOR.json`. The show uses `QuickWidgetToolsLastGatherMP4.json`. Run **Gather Seq MP4** once after upgrading before publishing that sequence. Older folders stay untouched. Changing the picker selects that sequence's own last gather. The picker locks while previewing or publishing.

### Which shots change

- On preview and again on confirmation, Unreal reads `IsActive` and `ShotOrderNumber` from each matching shot data asset. The local receipt contains copy information only. The tool does not import shot manifests or derive order from a filename. Both 999 and 9999 are valid orders.
- In the matching active project, ftrack uses **Sequences → sequence → full shot name**. Missing sequences are skipped. Ambiguous matches stop the preview. ZZZ is excluded.
- Active shots with gathered MP4s get a **Nightly** Render version linked to their **Nightly** task. Missing shots start as **Not started**. Missing tasks use **Rendering** and **WIP**. The tool uploads once and checks the Nightly link, component, file size, server location, published flag and thumbnail through ftrack metadata. It keeps a local source checksum for retries. It does not download the uploaded video for comparison. Uploads require H.264 8-bit 4:2:0.
- Order and activity changes apply to matching existing shots in the chosen scope, including those without gathered media. Inactive shots become **Omitted**. Active shots returning from omission become **Not started**. Other shot statuses are preserved. If an active shot receives a new or resumed MP4 and its Nightly task is still omitted, the tool restores that task to **WIP** after verification. Previously verified versions and historical tasks without an upload stay untouched. An absent or invalid data asset causes a warning or skip. Missing media alone never omits a shot.
- An eligible MP4 is required. Metadata-only edits run after at least one verified version. Changes are saved per shot, so a failed upload can leave a shot, task or unpublished version in ftrack. Check the results before retrying.

### Maintenance

In WBP_03_RenderingTool, the publish buttons call qwt_nightly_publish.publish_sequence_to_ftrack() and publish_to_ftrack() through On Clicked → Execute Python Command. The scripts are in `Content/Python`. The gather script and `qwt_nightly_gather.py` manage the receipt. The publisher and bridge keep Unreal operations on the editor thread and launch a separate Unreal Python worker for each preview and confirmed run. The worker uses the project's existing encrypted sign-in. The backend plans shot changes and the media module handles direct review upload, thumbnails and verification.

`qwt_nightly_sdk.zip` includes the ftrack Python API and its Python dependencies, licenses and notices. The worker validates the archive checksum and unpacks it in a temporary directory for that operation. Updating this archive requires updating the checksum in `qwt_nightly_worker.py`. No artist-side MCP setup is needed.

## Create Dailies from the Rendering Tool

1. Select **Create Seq Dailies** for the current sequence or **Create Show Dailies** for the whole show. You can do this before gathering or publishing any MP4s.
2. Review the Shot count, skips and order warnings. The Output Log lists individual Shots under `[QWT Dailies]`. Choose **Yes** to save one Shot list under **Lists → Dailies** or **No** to cancel.
3. Accept the browser prompt to open the list with the first eligible Shot in the sidebar. **Create Seq Dailies** starts with the selected sequence's first Shot. **Create Show Dailies** starts with the lowest eligible Shot Order Number across all production sequences, regardless of the picker. The plain list link is also in the Output Log.
4. Choose **Order Check** in the pvplaunch list and sort by **Shot Order Number** ascending. If that view is unavailable, select **Shots** and clear any task filters. Ftrack remembers display settings per viewer. Ties can appear in a different order.
5. Use **Play latest** on the list for playback. Keep the list open alongside the player. Click a Shot name in the list and select **Notes** for feedback across departments or **Versions** for publishes. The sidebar stays on the Shot you select. It does not follow the player's playhead.

The [Web Player](https://help.ftrack-studio.backlight.co/hc/en-us/articles/13129964272791-Using-the-ftrack-Review-Web-Player) shows the playing asset in **Info**. In **Feedback**, **All versions** includes earlier versions of that same asset. For example, it can show Nightly v11 feedback while playing Nightly v12. A note attached to the Animation task belongs in the [Shot sidebar](https://help.ftrack-studio.backlight.co/hc/en-us/articles/13130003417751-Using-the-Sidebar). An MP4 attached to a note is not a published version.

### How the list works

- Preview and confirmation read **IsActive** and **ShotOrderNumber** from the current Unreal shot data assets. Dailies matches each active shot by project, **Sequences → sequence → full Shot name**. It skips ZZZ, unreadable data, missing Shots and Shots marked Omitted in Ftrack. Ambiguous matches stop the operation.
- Every matching Shot is eligible, including Shots with no media. Ftrack resolves available media during playback. The list stays current when a newer department version arrives. Dailies never looks up versions, tasks, gather receipts, thumbnails or local files.
- The preview sorts by numeric Unreal order, sequence, shot number and full name. Both 999 and 9999 are valid. The preview flags differences from the Ftrack Shot order. Only the publishing workflow updates Shot metadata.
- Example names are **Shot Dailies - POD - 20261218 - 0909** for a sequence and **Shot Dailies - Full Show - 20261218 - 0909** for the whole show. Older lists keep their names. Confirmation retains the local preview time. A new preview in a later minute gets a fresh title. Retrying the same title adds only missing Shots to an open list. Unexpected members block an update. A changed selection or plan requires a new preview.
- Dailies leaves notes, statuses, media, and existing version reviews untouched. No invitations are sent. Cancel stops pending work and leaves completed saves intact.

The Blueprint buttons call `qwt_nightly_publish.create_sequence_dailies()` and `qwt_nightly_publish.create_dailies()` through **On Clicked → Execute Python Command**. The worker uses `qwt_nightly_dailies.py` for selection and confirmation and `qwt_nightly_list.py` for Shot list membership.
