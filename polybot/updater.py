"""Self-update from this repo's GitHub Releases. Checked when the app opens and when it closes.
The installer is per-user (no admin prompt), so it can run silently."""
from __future__ import annotations
import hashlib, os, subprocess, sys, tempfile
from pathlib import Path
import httpx
from .version import __version__

REPO = "jokingtim2468-max/app-again"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET = "Polybot-Setup.exe"


def parse(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.strip().lstrip("vV").split("."))


def is_newer(remote: str, local: str = __version__) -> bool:
    try:
        return parse(remote) > parse(local)
    except ValueError:
        return False


def pick_asset(release: dict) -> dict | None:
    return next((a for a in release.get("assets", []) if a.get("name") == ASSET), None)


def latest(timeout: float = 5.0) -> dict | None:
    r = httpx.get(API, timeout=timeout, headers={"User-Agent": "polybot-updater",
                                                 "Accept": "application/vnd.github+json"})
    return r.json() if r.status_code == 200 else None


def verify(path: Path, digest: str | None) -> bool:
    """digest is GitHub's asset digest ('sha256:<hex>'). Missing digest -> accept (HTTPS from our repo)."""
    if not digest or not digest.startswith("sha256:"):
        return True
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest() == digest.split(":", 1)[1].lower()


def download(asset: dict) -> Path | None:
    dest = Path(tempfile.mkdtemp(prefix="polybot-update-")) / ASSET
    with httpx.stream("GET", asset["browser_download_url"], follow_redirects=True, timeout=120,
                      headers={"User-Agent": "polybot-updater"}) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    return dest if verify(dest, asset.get("digest")) else None


def check_and_apply(relaunch: bool, log=print) -> bool:
    """Returns True if an installer was started (caller must exit so files can be replaced)."""
    if not getattr(sys, "frozen", False):
        return False  # running from source: update with git pull instead
    try:
        rel = latest()
        if not rel or not is_newer(rel.get("tag_name", "")):
            return False
        asset = pick_asset(rel)
        if not asset:
            log(f"update {rel.get('tag_name')} has no {ASSET}; skipped"); return False
        log(f"updating {__version__} -> {rel['tag_name']}")
        exe = download(asset)
        if exe is None:
            log("update download failed its checksum; skipped"); return False
        flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        subprocess.Popen([str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                          f"/relaunch={1 if relaunch else 0}"], creationflags=flags, close_fds=True)
        return True
    except Exception as e:  # offline, rate-limited, etc.: never block the app
        log(f"update check skipped: {e!r}")
        return False
