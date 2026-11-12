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


# ---------------- background updater (while the app is open) ----------------
class Background:
    """Checks GitHub for a newer release every so often while the app runs, downloads and
    verifies it ahead of time, and installs it when asked (one click in the app).

    state: {"current", "latest", "ready", "checked_at", "error", "installable"}"""

    def __init__(self, fetch=get_json, opener=None):
        self.fetch, self.opener = fetch, opener
        self.state = {"current": __version__, "latest": "", "ready": False, "checked_at": 0.0, "error": "",
                      "installable": getattr(sys, "frozen", False) and sys.platform in ("win32", "linux")}
        self.path = ""
        self.busy = False

    def _download(self, url: str, timeout: float) -> bytes:
        import urllib.request
        return (self.opener or urllib.request.urlopen)(url, timeout=timeout).read()

    def check(self, now: float) -> dict:
        """Look for a newer release; if the app is installed, download and verify it now."""
        if self.busy:
            return self.state
        self.busy = True
        try:
            rel = self.fetch(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest")
            tag = rel.get("tag_name", "")
            self.state.update(checked_at=now, latest=tag, error="")
            if not tag or _ver(tag) <= _ver(__version__):
                self.state["ready"] = False
                return self.state
            if not self.state["installable"] or self.state["ready"]:
                return self.state
            assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
            name = INSTALLER if sys.platform == "win32" else LINUX_TARBALL
            if name not in assets or name + ".sha256" not in assets:
                self.state["error"] = f"{tag} has no {name} yet (still building?)"
                return self.state
            want = self._download(assets[name + ".sha256"], 30).decode().split()[0].lower()
            blob = self._download(assets[name], 300)
            if hashlib.sha256(blob).hexdigest() != want:
                self.state["error"] = f"{tag} download failed its checksum - not installed"
                logging.getLogger("callout.update").error(self.state["error"])
                return self.state
            path = os.path.join(tempfile.gettempdir(), f"callout-update-{tag}-{name}")
            with open(path, "wb") as fh:
                fh.write(blob)
            self.path, self.state["ready"] = path, True
            logging.getLogger("callout.update").info("update %s downloaded and verified, ready to install", tag)
        except Exception as exc:
            self.state["error"] = f"update check failed: {exc}"
            logging.getLogger("callout.update").warning(self.state["error"])
        finally:
            self.busy = False
        return self.state

    def install(self) -> bool:
        """Install the downloaded update. Windows: the silent installer closes the app, updates
        it and opens it again. Linux: unpacks in place; the app restarts on its next launch."""
        if not self.state["ready"] or not self.path:
            return False
        if sys.platform == "win32":
            subprocess.Popen([self.path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1"])
            return True
        with open(self.path, "rb") as fh:
            return _unpack_linux(fh.read())
