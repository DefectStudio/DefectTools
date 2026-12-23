"""Build a per-user Windows x64 installer from the Doctor client only."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile

from cx_Freeze import Executable, setup
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src"

if sys.platform != "win32" or platform.machine() != "AMD64" or sys.version_info[:2] != (3, 13):
    raise SystemExit("Use the x64 Windows build of Python 3.13.")

OUTPUT = ROOT / "dist" / "doctor"
OUTPUT.mkdir(parents=True, exist_ok=True)
LICENSE = Path(sys.base_prefix) / "LICENSE.txt"
PKG = Path(sys.prefix) / "Lib" / "site-packages"
APP = SOURCE / "portable_pipe_tools" / "defect_doctor"
spec = spec_from_file_location("doctor_metadata", APP / "__init__.py")
package = module_from_spec(spec)
spec.loader.exec_module(package)
VERSION = package.__version__


def make_icon(target):
    icon = Image.new("RGBA", (256, 256))
    pen = ImageDraw.Draw(icon)
    pen.rounded_rectangle((9, 9, 247, 247), 60, fill="#191c27")
    pen.ellipse((36, 36, 220, 220), fill="#2b2542", outline="#bba7ff", width=7)
    pen.rounded_rectangle((110, 70, 146, 186), 7, fill="#bba7ff")
    pen.rounded_rectangle((70, 110, 186, 146), 7, fill="#bba7ff")
    icon.save(target, sizes=[(size, size) for size in (16, 24, 32, 48, 64, 128, 256)])


def build():
    # An empty build directory also keeps setuptools away from the umbrella pyproject.
    previous = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="defect-doctor-msi-") as folder:
        try:
            os.chdir(folder)
            # Freeze only Doctor modules, with no sibling tools, local data or test fixtures.
            source = Path(folder) / "src"
            app = source / "portable_pipe_tools" / "defect_doctor"
            app.mkdir(parents=True)
            (app.parent / "__init__.py").touch()
            for module in ("__init__", "agent", "app", "credentials", "portal", "storage",
                           "window_dialog", "window_help", "win32_window",
                           "anchorpoint", "file_access", "file_dialog", "file_help", "win32_files"):
                shutil.copyfile(APP / f"{module}.py", app / f"{module}.py")
            sys.path.insert(0, str(source))
            launcher = Path(folder) / "doctor_main.py"
            launcher.write_text("from portable_pipe_tools.defect_doctor.app import main\nmain()\n", encoding="utf-8")
            icon = Path(folder) / "Doctor.ico"
            make_icon(icon)
            files = [(LICENSE, "licenses/Python.txt"),
                     (next(PKG.glob("pillow-*.dist-info/licenses/LICENSE")), "licenses/Pillow.txt"),
                     (next(PKG.glob("cx_freeze-*.dist-info/licenses/LICENSE.md")), "licenses/cx-Freeze.md"),
                     (Path(sys.base_prefix) / "tcl" / "tk8.6" / "license.terms", "licenses/Tk.txt")]
            setup(
                name="Defect-Doctor", version=VERSION, author="Defect Studio",
                description="Defect Doctor support for Windows",
                url="https://team.defect.studio/doctor/desktop/",
                options={
                    "build_exe": {
                        "include_files": files,
                        "includes": ["PIL.ImageTk", "PIL._imagingtk", "PIL.JpegImagePlugin"],
                        "excludes": ["unittest", "test", "pydoc", "pdb", "tkinter.test", "ctypes.macholib",
                                     "portable_pipe_tools.defect_doctor.tests"],
                        "zip_include_packages": ["ctypes"],
                        "include_msvcr": True,
                        "silent_level": 2,
                    },
                    "bdist_msi": {
                        "dist_dir": str(OUTPUT),
                        "output_name": f"Defect-Doctor-{VERSION}-x64.msi",
                        "product_name": "Defect Doctor",
                        "upgrade_code": "{85DC4DFE-1762-4069-B163-051EF3505CE6}",
                        "initial_target_dir": r"[LocalAppDataFolder]Programs\Defect Doctor",
                        "directories": [("ProgramMenuFolder", "TARGETDIR", ".")],
                        "all_users": False,
                        "add_to_path": False,
                        "install_icon": str(icon),
                    },
                },
                executables=[Executable(
                    launcher, base="gui", target_name="DefectDoctor.exe",
                    icon=icon, shortcut_name="Defect Doctor", shortcut_dir="ProgramMenuFolder",
                )],
                script_args=["bdist_msi"],
            )
        finally:
            os.chdir(previous)


if __name__ == "__main__":
    build()
