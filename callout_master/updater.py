"""Auto-update for the installed Windows build: pull the newest GitHub release installer,
verify its SHA-256 against the published checksum, run it silently, and exit."""
from __future__ import annotations

import hashlib
import logging
import os
import subprocess
import sys
import tempfile

from . import GITHUB_REPO, __version__
from .sources import get_json

INSTALLER = "CalloutMasterSetup.exe"


def _ver(tag: str) -> tuple[int, ...]:
    return tuple(int(p) for p in tag.lstrip("v").split(".") if p.isdigit())


def check_and_update(relaunch: bool = True) -> bool:
    """Returns True if an update was launched (caller should exit).
    relaunch=True on open (app restarts updated), False on close (it just installs)."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False  # only the installed .exe self-updates
    try:
        rel = get_json(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest")
        if _ver(rel["tag_name"]) <= _ver(__version__):
            return False
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        import urllib.request
        want = urllib.request.urlopen(assets[INSTALLER + ".sha256"], timeout=30).read().decode().split()[0].lower()
        blob = urllib.request.urlopen(assets[INSTALLER], timeout=300).read()
        if hashlib.sha256(blob).hexdigest() != want:
            logging.getLogger("callout.update").error("update %s checksum mismatch - not installed", rel["tag_name"])
            return False
        path = os.path.join(tempfile.gettempdir(), INSTALLER)
        with open(path, "wb") as fh:
            fh.write(blob)
        logging.getLogger("callout.update").info("updating %s -> %s", __version__, rel["tag_name"])
        subprocess.Popen([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/RELAUNCH={int(relaunch)}"])
        return True
    except Exception as exc:
        logging.getLogger("callout.update").warning("update check failed: %r", exc)
        return False
