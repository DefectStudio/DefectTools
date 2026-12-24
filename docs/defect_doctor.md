# Defect Doctor for Windows

## Install and connect

1. Open [Doctor for Windows](https://team.defect.studio/doctor/desktop/) and sign in with your Defect Google account. This is the link to share in Discord.
2. Download the x64 Windows installer. The pilot build is unsigned. Use the official team site and follow the studio’s software policy.
3. Install it and open **Defect Doctor** from the Start menu. It includes Python and Tk and installs for your Windows user.
4. Select **Connect to portal**. Name this computer on the setup page, select **Create desktop key**, and paste the one-time key into the Windows dialog. Keep it out of chat, Discord, and screenshots.
5. Wait for **Doctor online**, type your question, and press Enter or select **Send**. Shift+Enter adds a line.

The portal keeps the Hermes service key on the server. A personal desktop key works for up to 90 days and can be revoked under **Desktop keys** in the portal. You can have five current keys. Disconnect removes the local copy. Uninstalling the application leaves your conversations in your Windows profile.

## Get help with one window

Computer access starts off. On Windows, **Share window** becomes available when the paired app is online and Doctor confirms support. A chat reply or a Discord message can never start a capture or give permission.

1. Open the app you need help with. Close or hide private details, including passwords, desktop keys and confidential project material. Restore the window if minimized. Doctor can capture content covered by other windows.
2. In Defect Doctor select **Share window**, choose one window from the local list and select **Preview**. Hover to zoom. The preview stays on your PC until you send it.
3. Type a question or choose **Use last question** to copy your most recent question into the editable field. Check the whole preview. **Send this image** sends that one image and question to Doctor through the team portal for processing by OpenAI. These requests stay out of desktop and portal chat history. Provider [data controls](https://developers.openai.com/api/docs/guides/your-data) apply.
4. Advice is the default. To request an action, select **Ask for one click or scroll** before sending. Inspect the yellow marker and explanation. Choose **Decline** if uncertain. Each approval allows only the indicated click or one scroll notch. An additional local capture checks for changes before input. It never gets uploaded.
5. Check what happened in the other app. Select **Preview** for another step. Press **Esc** or **Stop** to discard a pending suggestion. A preview expires after two minutes. Stopping cannot recall a sent image or undo input already delivered.

There is no continuous feed, keyboard input, clipboard access, remote command execution or disk search in window help. Only visible content in the selected window can be reviewed. Apps with protected content or custom controls can block capture or ignore input. A changed window requires another preview. If a window is animated, use advice and take the step yourself.

## Review files and logs

Version 0.5.1 keeps log reviews in the conversation. The question and Doctor’s answer are saved in the same chat on this PC and in the team portal. The next message can refer to the answer. The app sends the log excerpt only to the one-time review service. It does not add the file, its contents or the local path to chat history. Doctor’s explanation can include details such as error names or codes.

- **You ask.** Type “Get my Anchorpoint logs” or “Check my Anchorpoint logs”. The button changes to **Review log**. Pressing Enter or selecting it authorizes one review immediately. A short “get the logs” can also work within five minutes of describing a clear Anchorpoint problem in the same desktop conversation.
- **Doctor suggests it.** Choose **Allow once** or **Not now** in the chat. You can also type a follow-up or request the review directly. Until you allow it, the app does not open the log. Closing the prompt or pressing **Esc** declines.
- **You want to inspect it first.** Choose **Files & logs → Preview Anchorpoint log** in the main window. Edit the excerpt or discard it before anything is sent. **Back to chat** returns to your draft.

The quick review opens only `%APPDATA%\Anchorpoint Software\Anchorpoint\logs\ap.log`. It skips rotated logs and never searches your PC. It checks at most the last 64 KiB locally and sends up to 60 recent lines and 6,000 characters in one excerpt to OpenAI through the team portal. Common secrets and paths are filtered locally, but private details may remain. The review runs in the current chat. The raw excerpt stays out of saved messages. Closing the review cannot recall text already sent. Each further review requires a new request or permission.

### Missing logs and other files

1. If the standard log is missing or unreadable, select **Choose a file** in chat to open the file panel. **Choose files** and **Choose folder** bring up the Windows picker only when selected. Nothing is sent automatically in that case. You can also open **Installation** or **App data** for Anchorpoint.
2. Inspect one folder at a time. Open a folder such as **Logs** if present. **Preview latest log** reads the newest log in the displayed list. Alternatively, select up to three logs or text files with Ctrl and choose **Preview files**. If you want advice on which file to choose, **Preview names** shows just the selected names. With no selection, **Preview all names** shows the names in the current list.
3. Check the complete preview and remove private details. Some common secrets, URLs, emails and user paths are masked automatically. These checks can miss sensitive text. Edit the question or choose **Use last question**. Choose **Discard** or press **Esc** to leave without sending.
4. **Send to Doctor** sends the displayed text and question once through the team portal for processing by OpenAI. The app takes you back to the same chat for Doctor’s reply. You can ask a follow-up without sending the log again. Closing cannot recall a sent request. Provider [data controls](https://developers.openai.com/api/docs/guides/your-data) apply.
5. A new review needs a new selection and approval. Doctor can't write files, run commands, follow a path in chat, or keep watching the folder.

The shortcuts use Anchorpoint’s [Windows install location](https://docs.anchorpoint.app/git/troubleshooting/general/) under `%LOCALAPPDATA%\Anchorpoint` and its [user data location](https://docs.anchorpoint.app/api/intro/) under `%APPDATA%\Anchorpoint Software\Anchorpoint`. Log availability varies by installation. If neither folder contains the log, choose the file directly or continue in chat.

Each folder view examines at most 200 immediate entries. Hidden, system, sensitive and linked items may be omitted. Local fixed drives only. No drive roots, network shares, junctions, cloud placeholders, hard-linked files, archives or executables are read as text. Choose a UTF-8 or UTF-16 log or a supported plain text file. The client reads a signature and at most the last 64 KiB per file. The combined editable preview is limited to 12,000 characters. A truncated preview is marked. File names are local labels for excerpts. They can still appear in text you choose to share.

## Local history and recovery

- **Local only** saves messages on this computer. Connecting starts a separate conversation if the current session has local messages or a draft. Earlier notes are never uploaded automatically.
- **Doctor unavailable** keeps the draft here. Use **Retry** or wait 30 seconds for another connection check. Sending requires an explicit action once Doctor is ready.
- **Sign-in required** means the saved key is no longer accepted. Choose **Sign in again** and create a new key.
- A rejected send returns to the composer. If delivery is uncertain, **Check reply** looks up that exact turn. It never repeats a POST. A restart also checks a pending turn in the selected chat. A retry of the same draft reuses its request ID. A changed draft gets a new ID.
- **Stop waiting** stops the desktop wait. Doctor may still finish in the portal. If someone has continued the same conversation in a browser, check the website before starting a new session. The app does not import arbitrary website chats.
- Ctrl+N creates a new session. Ctrl+F searches titles and messages. Right-click a session to rename or export it. Use **Open history folder** to inspect the files.

Conversations and drafts are readable UTF-8 JSON in `%LOCALAPPDATA%\Defect\DefectDoctor\sessions`.
The portal key is protected with Windows DPAPI in `portal-connection.bin`. Portal chat mappings are separate for each key. New online conversations are saved locally and in the portal.
The app restores the last window and conversation, saves via atomic replacement and prevents two writers from using one profile. A separate profile can be selected with `--data-dir` or `DEFECT_DOCTOR_DATA_DIR`.

## Run from source

The batch launcher requires Python 3.11 or newer with Tk. Window help also requires Pillow, included in the build requirements. From the root, run `tools\defect_doctor.bat` or launch `src/portable_pipe_tools/defect_doctor/launch_defect_doctor.pyw`. The Python package also supports `python -m portable_pipe_tools.defect_doctor` when installed.

Run the full test suite on a Windows desktop with pytest installed.

```powershell
$env:PYTHONPATH = "src"
py -3 -B -m pytest -q src/portable_pipe_tools/defect_doctor/tests
```

To review the private staging portal when its tunnel is running, use a dedicated data directory. Production accounts and keys stay separate. Staging has no live Doctor service, so it should show **Doctor unavailable** after successful authentication.

```powershell
.\tools\defect_doctor.bat --portal http://127.0.0.1:8766 --data-dir "$env:LOCALAPPDATA\Defect\DoctorStaging"
```

## Build the per-user installer

Use x64 Python 3.13 on Windows. The build stages the application modules in a temporary folder. It includes the Python runtime, Tk and Pillow, leaves profile data out of the package, and makes a Start menu shortcut.

```powershell
py -3.13 -m venv .venv-doctor
.\.venv-doctor\Scripts\python.exe -m pip install -r build_scripts/defect_doctor/requirements.txt
.\.venv-doctor\Scripts\python.exe build_scripts/defect_doctor/build_msi.py
Get-FileHash -Algorithm SHA256 .\dist\doctor\*.msi
```

For each new release, increase the version in `src/portable_pipe_tools/defect_doctor/__init__.py` and keep the MSI upgrade code. Check the installed client, then update the versioned package, authenticated download path and SHA-256 test in the private portal release. Do not distribute a desktop key with the installer.
