"""Auto-update for the installed builds. Windows: pull the newest release installer, verify its
SHA-256 against the published checksum, run it silently, and exit. Linux: pull the newest
tarball, verify it the same way and unpack it over the install folder."""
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
LINUX_TARBALL = "CalloutMaster-linux-x86_64.tar.gz"


def _ver(tag: str) -> tuple[int, ...]:
    return tuple(int(p) for p in tag.lstrip("v").split(".") if p.isdigit())


def check_and_update(relaunch: bool = True) -> bool:
    """Returns True if an update was launched (caller should exit).
    relaunch=True on open (app restarts updated), False on close (it just installs)."""
    if sys.platform not in ("win32", "linux") or not getattr(sys, "frozen", False):
        return False  # only the installed build self-updates
    try:
        rel = get_json(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest")
        if _ver(rel["tag_name"]) <= _ver(__version__):
            return False
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        import urllib.request
        name = INSTALLER if sys.platform == "win32" else LINUX_TARBALL
        if name not in assets:
            return False
        want = urllib.request.urlopen(assets[name + ".sha256"], timeout=30).read().decode().split()[0].lower()
        blob = urllib.request.urlopen(assets[name], timeout=300).read()
        if hashlib.sha256(blob).hexdigest() != want:
            logging.getLogger("callout.update").error("update %s checksum mismatch - not installed", rel["tag_name"])
            return False
        logging.getLogger("callout.update").info("updating %s -> %s", __version__, rel["tag_name"])
        if sys.platform == "linux":
            return _unpack_linux(blob)
        path = os.path.join(tempfile.gettempdir(), INSTALLER)
        with open(path, "wb") as fh:
            fh.write(blob)
        subprocess.Popen([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/RELAUNCH={int(relaunch)}"])
        return True
    except Exception as exc:
        logging.getLogger("callout.update").warning("update check failed: %r", exc)
        return False


def _unpack_linux(blob: bytes) -> bool:
    """Unpack the new tarball over the install folder (the one holding engine/). The running
    engine keeps its already-open files, so this is safe; the launcher restarts it after."""
    import io
    import tarfile
    app = os.path.dirname(os.path.dirname(os.path.abspath(sys.executable)))
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        top = "CalloutMaster/"
        for m in tar.getmembers():
            if not m.name.startswith(top):
                continue
            m.name = m.name[len(top):]
            if m.name:
                target = os.path.join(app, m.name)
                if m.isfile() and os.path.exists(target):
                    os.unlink(target)  # a running program file cannot be overwritten, only replaced
                tar.extract(m, app, filter="data")
    return True
