# Initialize Project

The editable **Show Name** field is submitted by Initialize Project. Other widgets
do not read that text box directly: Shot Creator, Shot Manager, and Rendering Tool
resolve their show through `Content/Python/get_showname.py`.

Initialization saves the exact project or manually entered name as `show_name` in
the project's `QuickWidgetToolsSettings.ini`, in the
`[/Script/QuickWidgetTools.RenderToolSettings]` section. The file is located under
the first applicable `Saved/Config` directory. Automatic success is recorded as
`AutoInitializedShowName` in the same section.

## Automatic and manual setup

Opening the widget loads the saved name. If both the saved name and the field are
blank, it initializes using the open `.uproject` filename. It also discovers the
show folder in the current Windows user's Dropbox work account. A successful
result fills both fields and shows a green **✓ Project auto-initialized** message.
Reopening a completed setup restores the fields and status without running setup
again. Older automatic name-only setups get their folder configured as well.

Completed automatic attempts also show an editor notification at the bottom right,
with a large green check for success or red X for failure, and the editor's build
success/failure sound. Reopening an already completed setup does not repeat the
notification or sound. Manual Submit and the test button report completion too;
the folder Save control keeps its inline feedback. Editor sound preferences apply.

The field and **Submit** button remain available for manual corrections. Names
are committed only after successful initialization; failures retain the ability
to retry. Manual submission saves the override and clears the automatic-success
marker. The Show Folder field and **Save** button provide an explicit manual path
override, which subsequent automatic setup respects.

## Automatic show folder

Dropbox's per-user `info.json` identifies the work account's team root. Discovery
uses its direct shared `defect` child, then the direct show folder, for example:
`F:/Defect DropBox2/Defect Dropbox/defect/defecttoolsdev`.

Filesystem show names follow Show Manager's convention: lowercase, whitespace and
hyphens replaced with underscores, remaining punctuation removed, and repeated
underscores collapsed. Underscores are preserved here even though Unreal content
names use a different sanitizer. The saved path is the show root; sequence and
asset tools append their own subdirectories.

Only the work account and exact show-folder candidates are used. The show folder
does not have to exist: its intended path is calculated and saved. If a manifest
already exists, its `ShowName` must match. Missing Dropbox configuration or a
conflicting manifest reports failure and leaves manual correction available.
The shared `defect` Dropbox root must exist.

For standalone Dropbox-root diagnostics, run `python Tools/find_dropbox.py` from
the repository root. Runtime discovery remains in this plugin's
`Content/Python/dropbox_show_folder.py`.

Initialize Project never creates the external show folder, its subdirectories,
or its manifest. Another system owns that structure. This tool only saves the
pointer and initializes content inside the Unreal project.

## Test Auto Initialization

Click **Test Auto Initialization** beside Submit to clear the saved name, show
folder, automatic-success markers, and both displayed values, then exercise the same
blank-name automatic setup path used on opening a fresh project.

The reset preserves unrelated settings. It does not delete project folders or
assets. Initialization reuses existing Unreal content and creates
only missing Unreal starter folders or placeholder assets. A successful test restores
the name and green status; a failure displays an error and keeps manual editing
available.

## Downstream show selection

| Consumer | Where its show name comes from |
| --- | --- |
| Initialize Project Submit | Editable Show Name field |
| Shot Creator, Shot Manager, Rendering Tool widgets | Shared `get_showname.run()` resolver |
| Shot queries, frame-range cache, subsequence versions, hero/render utilities | Shared resolver through their discovery helpers |
| Master-sequence creation and updating | Saved name resolved to the matching content root |
| External Shot Manager and Natron apps | Explicitly selected filesystem show root; they do not read this field or INI |

The shared show-name resolver prefers the configured name and returns the actual
matching content folder's spelling. This preserves existing casing and accounts
for initialization's folder-name sanitization. If a configured show's root is
missing, it reports no valid show instead of selecting a different show. Legacy
first-show discovery is retained for projects with no saved name.

Shot lookup, frame-range caching, subsequence versioning, hero/render publishing,
and master-sequence lookup use that configured identity. This prevents an older
show folder from taking precedence or a same-named sequence in another show from
being selected.

The file-server path is saved as `ShowFileServerPath`, so downstream filesystem
tools continue using their existing setting.

## Verification

Focused Python tests cover saved-name precedence, one-time setup, manual overrides,
rollback and retry, reset preservation, multiple show roots, and downstream
selection. Unreal commandlet checks compile the widget and exercise actual name,
status, and test-button controls, including one reset per button click.
