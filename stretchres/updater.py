"""Auto-update from GitHub. Reads version.json from the build's own branch, then downloads the
matching installer from that version's release."""
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

from . import BUILD_BRANCH, FROZEN, REPO, __version__

log = logging.getLogger("stretchres.updater")

ASSETS = {"win32": "StretchRes-Setup.exe", "darwin": "StretchRes-mac.dmg", "linux": "StretchRes-linux.tar.gz"}


def _ver(s):
    out = []
    for part in str(s).lstrip("v").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        out.append(int(digits or 0))
    return tuple(out + [0] * (3 - len(out)))


def _get(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "StretchRes-updater", "Cache-Control": "no-cache"})
    return urllib.request.urlopen(req, timeout=timeout)


def release_tag(base, branch):
    """Must match .github/workflows/build.yml: main -> vX.Y.Z, other branches -> vX.Y.Z-<branch>."""
    if branch == "main":
        return base
    safe = "".join(ch if (ch.isascii() and (ch.isalnum() or ch in ".-")) else "-" for ch in branch)
    return f"{base}-{safe}"


def check(branch=""):
    """Returns dict(version, tag, url, branch) if a newer version exists, else None."""
    branch = branch or BUILD_BRANCH
    url = f"https://raw.githubusercontent.com/{REPO}/{branch}/version.json"
    try:
        with _get(url) as r:
            info = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        log.warning("Update check failed (%s): %s", url, e)
        return None
    remote = info.get("version", "0")
    log.info("Update check on branch %s: installed %s, latest %s", branch, __version__, remote)
    if _ver(remote) <= _ver(__version__):
        return None
    tag = release_tag(info.get("tag") or f"v{remote}", branch)
    asset = ASSETS.get(sys.platform if sys.platform in ASSETS else "linux")
    return {"version": remote, "tag": tag, "branch": branch,
            "url": f"https://github.com/{REPO}/releases/download/{tag}/{asset}"}


def download(update, progress=None):
    dest_dir = tempfile.mkdtemp(prefix="stretchres-update-")
    dest = os.path.join(dest_dir, update["url"].rsplit("/", 1)[-1])
    log.info("Downloading %s", update["url"])
    with _get(update["url"], timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress and total:
                progress(done / total)
    log.info("Downloaded %d bytes to %s", os.path.getsize(dest), dest)
    return dest


def install(path):
    """Starts the installer. Returns True if the app should now exit."""
    if not FROZEN:
        log.warning("Running from source; update with `git pull` instead (downloaded to %s)", path)
        return False
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                         creationflags=flags, close_fds=True)
        return True
    if sys.platform == "darwin":
        subprocess.Popen(["open", path])
        return True
    work = tempfile.mkdtemp(prefix="stretchres-unpack-")
    with tarfile.open(path) as t:
        t.extractall(work, filter="data")
    script = os.path.join(work, "install.sh")
    if not os.path.exists(script):
        shutil.rmtree(work, ignore_errors=True)
        raise RuntimeError("Update package has no install.sh")
    subprocess.Popen(["bash", script], cwd=work, start_new_session=True)
    return True
