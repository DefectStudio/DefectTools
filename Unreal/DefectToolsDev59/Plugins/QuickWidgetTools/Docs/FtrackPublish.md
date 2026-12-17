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

1. Click **Create Seq Dailies** for the selected sequence or **Create Show Dailies** for the whole show. The preview shows the project, account, batch, versions to add, existing members, order changes and skipped shots. Check **Output Log** for the ordered shot names and version numbers under `[QWT Dailies]`. Choose **No** to exit without saving.
2. Choose **Yes** to recheck the plan and save **Lists → Dailies → Nightly Review - YYYYMMDD - HHMM**. Sequence reviews include the sequence code, for example **Nightly Review - TOR - 20261217 - 0837**. The title uses the gather time, including a numeric suffix for a second gather in the same minute. The tool verifies list membership and numeric shot order, then offers to open the list in your browser. It sends no invitations and leaves shot and task statuses unchanged.
3. In Ftrack's Versions view, choose **Nightly Shot Order** if you have it, or **gear → Sort → Version → Shot Order Number** with **Reverse** off. Save your view to reuse the sort. Ftrack controls display order per viewer. Equal numbers keep every shot, though their display order may vary.

The matching rules are as follows.

- With a local receipt for the selected sequence or show, Dailies matches the exact batch, filenames and sizes recorded when Unreal copied the MP4s. You can move the local files after publishing. No uploads, downloads, Dropbox scan or FFmpeg are required for Dailies.
- Without a receipt, the tool finds the most recently published timestamped Nightly batch for the same scope in this Ftrack project. Sequence Dailies requires a sequence publish. Show Dailies only uses show publishes. It never fills missing shots with another night's videos. If a local gather has no matching published versions, publish that gather first.
- On preview and confirmation, the tool reads activity and order from Unreal shot data assets. Only active shots with a matching non-omitted Ftrack shot, published Nightly Render version, matching Nightly task, server review MP4 and thumbnail qualify. A previously omitted task can still hold a valid published version. ZZZ, missing data and incomplete versions are excluded.
- The preview uses numeric order, then sequence, shot number and full name. The tool records each included version's **Shot Order Number**, including 999 and 9999. This metadata is shared wherever that version appears. If no version field exists, the preview flags creation of a project-specific numeric field with the shot field's access roles. This can require additional Ftrack permissions.
- Cancel using the progress button. Any changes already committed remain. Retry the same batch to finish a partial list or correct its order values. Existing members are preserved. A list containing other versions is left untouched. A closed list must be reopened before adding versions.

The Dailies buttons call qwt_nightly_publish.create_sequence_dailies() and create_dailies() through On Clicked → Execute Python Command. The shared worker runs `qwt_nightly_dailies.py` for selection and confirmation and `qwt_nightly_list.py` for the version field and list writes.
