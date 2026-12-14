from __future__ import annotations

import argparse
import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))


def data_directory() -> Path:
    override = os.environ.get("SHOTGATHER_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "DefectTools" / "ShotGather"


def main() -> int:
    parser = argparse.ArgumentParser(description="Gather active show beauty renders from sequence manifests.")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--preview", action="store_true", help="Read-only render scan; emit JSON.")
    actions.add_argument("--gather", action="store_true", help="Copy a show into its sequences/_output folder.")
    actions.add_argument("--diagnose", action="store_true", help="Report bundled runtime and Qt versions.")
    parser.add_argument("--root", type=Path, help="Defect Dropbox root.")
    parser.add_argument("--show", help="Show folder name under the selected root.")
    parser.add_argument("--format", choices=("mp4", "mov"), default="mp4")
    parser.add_argument("--bypass-all-shots", action="store_true", help="Skip ZZZ and ignore manifests. Gather each shot's newest beauty MP4 without renaming.")
    parser.add_argument("--write-report", action="store_true", help="Opt in to a JSON gather report (off by default).")
    args = parser.parse_args()
    from shotgather import core
    if args.diagnose:
        import PySide6
        from PySide6.QtCore import qVersion
        print(json.dumps({"python": sys.version, "executable": sys.executable,
                          "PySide6": PySide6.__version__, "Qt": qVersion(), "app_root": str(APP_ROOT)}, indent=2))
        return 0
    if args.preview or args.gather:
        if args.root is None or not args.show:
            parser.error("--preview/--gather require --root and --show")
        if Path(args.show).name != args.show or args.show in {".", ".."} or ":" in args.show or "\\" in args.show:
            parser.error("--show must be one show folder name")
        manifest = core.load_show(args.root / args.show, bypass_manifests=args.bypass_all_shots)
        plan = core.scan_renders(manifest, args.format)
        if args.preview:
            print(json.dumps(core.plan_summary(plan), indent=2))
            return 0
        result = core.gather(plan, write_report=args.write_report)
        print(json.dumps({"output_folder": str(result.output_folder), "copied": len(result.copied),
                          "issues": len(result.issues), "cancelled": result.cancelled,
                          "report": str(result.report_path) if result.report_path else None}, indent=2))
        return 0 if result.copied and not result.issues else 3
    state = data_directory()
    state.mkdir(parents=True, exist_ok=True)
    cache = state / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_SHADER_CACHE_PATH", str(cache))
    handler = RotatingFileHandler(state / "ShotGather.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(message)s")
    from shotgather.app import run
    return run(state, initial_root=args.root, initial_show=args.show, initial_format=args.format,
               initial_bypass=args.bypass_all_shots, initial_report=args.write_report)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        logging.exception("ShotGather failed")
        message = f"ShotGather could not start:\n\n{error}\n\nLog: {data_directory() / 'ShotGather.log'}"
        if sys.stdout is not None:
            print(message, file=sys.stderr)
        elif os.name == "nt":
            ctypes.windll.user32.MessageBoxW(None, message, "ShotGather", 0x10)
        raise SystemExit(1)
