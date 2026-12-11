ShotGather application-local Python runtime

Entry points:
  python.exe  (console / diagnostics)
  pythonw.exe (GUI)

Pinned interpreter: CPython 3.13.17, Windows x64
Pinned GUI: PySide6 Essentials / Shiboken6 / Qt 6.12.1
Deployed Python modules: PySide6.QtCore, PySide6.QtGui, PySide6.QtWidgets

Run from any working directory:
  path-to-ShotGather\runtime\pythonw.exe -B path-to-ShotGather\launch_shotgather.py

The application launcher handles this command. Do not run a system python or py
launcher for the portable tool. No installation, pip, PATH change or network
connection is needed to launch.

python313._pth contains only relative paths. It explicitly includes this runtime's
standard-library ZIP, this folder, Lib/site-packages, and the parent ShotGather
folder for the application package. It does not load system or user site packages,
or PYTHONPATH. Use -B to avoid writing bytecode into the distribution.

Supported package target: Windows 10 version 1809 or later / Windows 11, x64.
Other operating systems and 32-bit Python are not included.

Qt native platform/style plugins and Microsoft C++ runtime DLLs are bundled.
Additional PySide modules (QML, Quick, Network, Addons, etc.) are intentionally
not included. The matching upstream wheel metadata is retained for provenance.

Runtime versions and original archive SHA-256 hashes: runtime_provenance.json
Bundled file hashes: runtime_files.sha256
Licenses and third-party notices: licenses/
