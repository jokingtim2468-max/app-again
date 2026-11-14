"""StretchRes - apply stretched resolution to your monitors, optionally only while a game is focused."""
import json
import os
import subprocess
import sys

APP_NAME = "StretchRes"
REPO = "jokingtim2468-max/app-again"


def resource_path(*parts):
    """Path to a bundled resource (works from source and from a PyInstaller build)."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def _read_version():
    try:
        with open(resource_path("version.json"), encoding="utf-8") as f:
            return json.load(f).get("version", "0.0.0")
    except Exception:
        return "0.0.0"


def _read_branch():
    """The branch this build came from. CI writes _build_info.py; from source we ask git."""
    try:
        from . import _build_info  # type: ignore
        return _build_info.BRANCH
    except Exception:
        pass
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out = subprocess.run(["git", "-C", root, "rev-parse", "--abbrev-ref", "HEAD"],
                             capture_output=True, text=True, timeout=3)
        name = out.stdout.strip()
        if out.returncode == 0 and name and name != "HEAD":
            return name
    except Exception:
        pass
    return "main"


__version__ = _read_version()
BUILD_BRANCH = _read_branch()
FROZEN = bool(getattr(sys, "frozen", False))
