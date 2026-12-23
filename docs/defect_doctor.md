# Defect Doctor for Windows

## Install and connect

1. Open [Doctor for Windows](https://team.defect.studio/doctor/desktop/) and sign in with your Defect Google account. This is the link to share in Discord.
2. Download the x64 Windows installer. The pilot build is unsigned. Use the official team site and follow the studio’s software policy.
3. Install it and open **Defect Doctor** from the Start menu. It includes Python and Tk and installs for your Windows user.
4. Select **Connect to portal**. Name this computer on the setup page, select **Create desktop key**, and paste the one-time key into the Windows dialog. Keep it out of chat, Discord, and screenshots.
5. Wait for **Doctor online**, type your question, and press Enter or select **Send**. Shift+Enter adds a line.

The app is for text support. It cannot view the screen or control the computer. The portal keeps the Hermes service key on the server. A personal desktop key works for up to 90 days and can be revoked under **Desktop keys** in the portal. You can have five current keys. Disconnect removes the local copy. Uninstalling the application leaves your conversations in your Windows profile.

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

The batch launcher requires Python 3.11 or newer with Tk. The client uses the standard library. From the root, run `tools\defect_doctor.bat` or launch `src/portable_pipe_tools/defect_doctor/launch_defect_doctor.pyw`. The Python package also supports `python -m portable_pipe_tools.defect_doctor` when installed.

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

Use x64 Python 3.13 on Windows. The build stages the six application modules in a temporary folder. It includes the Python runtime and Tk, leaves profile data out of the package, and makes a Start menu shortcut.

```powershell
py -3.13 -m venv .venv-doctor
.\.venv-doctor\Scripts\python.exe -m pip install -r build_scripts/defect_doctor/requirements.txt
.\.venv-doctor\Scripts\python.exe build_scripts/defect_doctor/build_msi.py
Get-FileHash -Algorithm SHA256 .\dist\doctor\*.msi
```

For each new release, increase the version in `src/portable_pipe_tools/defect_doctor/__init__.py` and keep the MSI upgrade code. Check the installed client, then update the versioned package, authenticated download path and SHA-256 test in the private portal release. Do not distribute a desktop key with the installer.
