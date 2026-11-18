"""
updater.py — startup auto-update from GitHub.

AutoUpdater.check_for_updates() asks GitHub whether the configured branch is
strictly ahead of the local checkout. If it is, ask_install() shows a Yes/No
dialog. Accepting runs download_and_install() and then restart().

Rules:
  - Network and API errors are logged at debug level and never raised, so
    startup always continues.
  - A checkout with uncommitted changes to tracked files is never overwritten.
  - config.json (the user's profiles) and VERSION are never replaced from the archive.
  - Only a branch that is ahead of the local commit counts. Diverged histories
    are left alone.
  - Files are written with a rollback: if any write fails, the originals are restored.

The local version is the commit hash in the VERSION file, or the git HEAD when
VERSION is missing.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

try:
    import requests
except ImportError:  # pragma: no cover - requests is in requirements.txt
    requests = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent
VERSION_FILE = ROOT / "VERSION"

DEFAULT_REPO = "jokingtim2468-max/app-again"
DEFAULT_BRANCH = "vibe-coded/dazzling-rubin-8o1gtx"
BRANCH_ENV_VAR = "HUD_UPDATE_BRANCH"   # optional override of DEFAULT_BRANCH
API_BASE = "https://api.github.com"
USER_AGENT = "nevermiss-updater"
REQUEST_TIMEOUT_S = 5.0
MAX_ARCHIVE_BYTES = 200 * 1024 * 1024

KEEP_LOCAL_FILES = {"config.json", "VERSION"}
SKIP_DIR_NAMES = {".git", "__pycache__"}

log = logging.getLogger("updater")


@dataclass(frozen=True)
class UpdateInfo:
    local: str       # commit hash this checkout is at
    remote: str      # commit hash on the branch
    branch: str
    message: str     # first line of the remote commit message
    date: str        # committer date, ISO 8601


class AutoUpdater:
    """Checks GitHub for newer commits and installs them into this checkout."""

    def __init__(
        self,
        repo: str = DEFAULT_REPO,
        branch: str | None = None,
        root: Path | str = ROOT,
        timeout: float = REQUEST_TIMEOUT_S,
    ) -> None:
        self.repo = repo
        self.branch = branch or os.environ.get(BRANCH_ENV_VAR) or DEFAULT_BRANCH
        self.root = Path(root)
        self.timeout = timeout

    # ------------------------------------------------------------ versions
    def local_version(self) -> str | None:
        """Commit hash of this checkout: VERSION file first, then git HEAD."""
        try:
            text = (self.root / VERSION_FILE.name).read_text(encoding="utf-8").strip()
        except OSError:
            text = ""
        if text:
            return text.lower()
        return _git(self.root, "rev-parse", "HEAD") or None

    def has_local_changes(self) -> bool:
        """True when tracked files have uncommitted edits. Not a git checkout means False."""
        out = _git(self.root, "status", "--porcelain", "--untracked-files=no")
        return bool(out)

    # --------------------------------------------------------------- check
    def check_for_updates(self) -> UpdateInfo | None:
        """Return UpdateInfo when the remote branch is ahead of this checkout, else None.

        Never raises. Any failure (no network, unknown repo, rate limit) returns None.
        """
        if requests is None:
            log.debug("Update check skipped: requests is not installed")
            return None

        local = self.local_version()
        if not local:
            log.debug("Update check skipped: no local version (no VERSION file, no git)")
            return None

        try:
            head = self._get_json(
                f"/repos/{self.repo}/commits/{quote(self.branch, safe='/')}"
            )
            remote = str(head["sha"]).lower()
            if remote == local or remote.startswith(local):
                return None

            comparison = self._get_json(f"/repos/{self.repo}/compare/{local}...{remote}")
            status = comparison.get("status")
        except Exception as exc:  # network, JSON, HTTP errors: stay silent
            log.debug("Update check skipped: %s", exc)
            return None

        if status != "ahead":
            log.debug("Remote %s is %s relative to local %s; not updating", remote[:7], status, local[:7])
            return None

        if self.has_local_changes():
            log.warning(
                "Update %s is available, but tracked files have local changes; not updating.",
                remote[:7],
            )
            return None

        commit = head.get("commit") or {}
        message = (commit.get("message") or "").strip().splitlines()
        date = (commit.get("committer") or {}).get("date", "")
        return UpdateInfo(
            local=local,
            remote=remote,
            branch=self.branch,
            message=message[0] if message else "",
            date=date,
        )

    # -------------------------------------------------------- kill others
    @staticmethod
    def kill_other_instances() -> int:
        """Kill all other NeverMiss processes. Returns count killed."""
        import signal as _sig
        my_pid = os.getpid()
        killed = 0
        try:
            if sys.platform == "win32":
                out = subprocess.check_output(
                    ["tasklist", "/FI", "IMAGENAME eq NeverMiss.exe", "/FO", "CSV", "/NH"],
                    text=True, timeout=5,
                )
                for line in out.strip().splitlines():
                    parts = line.strip('"').split('","')
                    if len(parts) >= 2:
                        pid = int(parts[1])
                        if pid != my_pid:
                            subprocess.call(["taskkill", "/F", "/PID", str(pid)], timeout=5)
                            killed += 1
            else:
                import psutil
                for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                    if proc.pid == my_pid:
                        continue
                    cmdline = " ".join(proc.info.get("cmdline") or [])
                    if "nevermiss" in cmdline.lower() or "main.py" in cmdline:
                        proc.kill()
                        killed += 1
        except Exception:
            log.debug("kill_other_instances error", exc_info=True)
        if killed:
            log.info("Killed %d other NeverMiss process(es)", killed)
        return killed

    # ------------------------------------------------------------- install
    def download_and_install(self, info: UpdateInfo) -> bool:
        """Download the archive for info.remote and copy it over this checkout.

        Returns True on success. On failure the original files are restored and False is returned.
        """
        if requests is None:
            return False
        if self.has_local_changes():
            log.warning("Refusing to install: tracked files have local changes")
            return False

        self.kill_other_instances()
        tmp = Path(tempfile.mkdtemp(prefix="hud-update-"))
        try:
            archive = tmp / "source.zip"
            self._download_archive(info.remote, archive)

            extract_dir = tmp / "src"
            extract_dir.mkdir()
            _safe_extract(archive, extract_dir)
            source = _single_top_dir(extract_dir)

            files = _collect_files(source)
            files[VERSION_FILE.name] = (info.remote + "\n").encode("utf-8")
            _write_with_rollback(self.root, files)
            log.info("Installed update %s (%d files)", info.remote[:7], len(files))
            return True
        except Exception:
            log.exception("Update failed; original files were kept")
            return False
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def restart(self) -> None:
        """Start a new copy of main.py with the same arguments. The caller should then exit."""
        main_py = self.root / "main.py"
        args = [sys.executable, str(main_py), *sys.argv[1:]]
        subprocess.Popen(args, cwd=str(self.root), close_fds=True)

    # ------------------------------------------------------------ helpers
    def _get_json(self, path: str) -> dict:
        resp = requests.get(
            API_BASE + path,
            headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def _download_archive(self, sha: str, dest: Path) -> None:
        url = f"{API_BASE}/repos/{self.repo}/zipball/{sha}"
        with requests.get(
            url, headers={"User-Agent": USER_AGENT}, timeout=self.timeout, stream=True
        ) as resp:
            resp.raise_for_status()
            total = 0
            with dest.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=64 * 1024):
                    total += len(chunk)
                    if total > MAX_ARCHIVE_BYTES:
                        raise ValueError("update archive is larger than the size limit")
                    fh.write(chunk)


# ---------------------------------------------------------------- dialog
def ask_install(info: UpdateInfo, parent=None) -> bool:
    """Show 'Update available. Install now?' and return True when the user accepts."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QMessageBox

    box = QMessageBox(parent)
    box.setWindowTitle("NeverMiss")
    box.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint)
    box.setIcon(QMessageBox.Icon.Information)
    box.setText("Update available. Install now?")
    details = []
    if info.message:
        details.append(info.message)
    details.append(f"Current {info.local[:7]}  ->  new {info.remote[:7]}")
    details.append("The app restarts after installing.")
    box.setInformativeText("\n".join(details))
    yes = box.addButton("Install now", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


# ---------------------------------------------------------------- module helpers
def _git(root: Path, *args: str) -> str | None:
    """Output of a git command, or None when git is missing or the command fails."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def _safe_extract(archive: Path, dest: Path) -> None:
    """Extract a zip into dest, refusing any member that would land outside dest."""
    dest_root = dest.resolve()
    with zipfile.ZipFile(archive) as zf:
        total = 0
        for member in zf.infolist():
            target = (dest / member.filename).resolve()
            if target != dest_root and dest_root not in target.parents:
                raise ValueError(f"unsafe path in archive: {member.filename!r}")
            total += member.file_size
            if total > MAX_ARCHIVE_BYTES:
                raise ValueError("archive expands past the size limit")
        zf.extractall(dest)


def _single_top_dir(extract_dir: Path) -> Path:
    """GitHub zips contain one folder (repo-sha/). Return it, or the folder itself if it has none."""
    children = list(extract_dir.iterdir())
    if len(children) == 1 and children[0].is_dir():
        return children[0]
    return extract_dir


def _collect_files(source: Path) -> dict[str, bytes]:
    """Relative path -> bytes for every file that should replace a local file."""
    files: dict[str, bytes] = {}
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(source)
        if any(part in SKIP_DIR_NAMES for part in rel.parts):
            continue
        key = rel.as_posix()
        if key in KEEP_LOCAL_FILES:
            continue
        files[key] = path.read_bytes()
    return files


def _write_with_rollback(root: Path, files: dict[str, bytes]) -> None:
    """Write every file. If any write fails, restore the originals and re-raise."""
    originals: dict[str, bytes | None] = {}
    for rel in files:
        target = root / rel
        originals[rel] = target.read_bytes() if target.is_file() else None

    written: list[str] = []
    try:
        for rel, data in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            written.append(rel)
            target.write_bytes(data)
    except Exception:
        for rel in written:
            target = root / rel
            try:
                original = originals[rel]
                if original is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(original)
            except OSError:
                log.exception("Could not restore %s", rel)
        raise
