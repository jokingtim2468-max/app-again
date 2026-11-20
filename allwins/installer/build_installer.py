#!/usr/bin/env python3
"""Build the self-contained AllWins Windows installer.

Zips allwins/src (plus requirements.txt and the icon), base64-encodes it and
embeds it into installer/install.ps1 at the @@APP_B64@@ marker. Writes:

    allwins/dist/AllWins_Install.ps1  - right-click > Run with PowerShell
    allwins/dist/AllWins_Install.cmd  - double-click (batch/PowerShell hybrid)

Both files are fully offline-capable for the app code itself; only Python
(via winget, if missing) and the pip packages are downloaded during install.

Usage:  python3 allwins/installer/build_installer.py
"""
from __future__ import annotations

import base64
import io
import sys
import textwrap
import zipfile
from pathlib import Path

INSTALLER_DIR = Path(__file__).resolve().parent
PKG_DIR = INSTALLER_DIR.parent            # allwins/
SRC_DIR = PKG_DIR / "src"
DIST_DIR = PKG_DIR / "dist"
TEMPLATE = INSTALLER_DIR / "install.ps1"

ZIP_ROOT = "allwins"                       # install.ps1 expects <AppDir>\allwins\main.py
MARKER_PREFIX = "# @@APP_B64@@"
EXCLUDE_DIRS = {"__pycache__", "logs", "models", "training_data", ".pytest_cache"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".pt", ".log"}
FIXED_DATE = (2020, 1, 1, 0, 0, 0)         # deterministic zip -> stable git diffs

# Hybrid header: cmd.exe runs the lines up to `exit /b`; PowerShell sees
# everything between <# and #> as a block comment and runs the rest.
CMD_HEADER = (
    "<# :\r\n"
    "@echo off\r\n"
    "title AllWins Installer\r\n"
    "powershell -NoProfile -ExecutionPolicy Bypass -Command "
    "\"& ([scriptblock]::Create([IO.File]::ReadAllText('%~f0'))) %*\"\r\n"
    "exit /b %errorlevel%\r\n"
    "#>\r\n"
)


def app_files() -> list[tuple[Path, str]]:
    """(source path, archive name) for every file that ships."""
    files: list[tuple[Path, str]] = []
    for path in sorted(SRC_DIR.rglob("*")):
        rel = path.relative_to(SRC_DIR)
        if not path.is_file():
            continue
        if any(part in EXCLUDE_DIRS for part in rel.parts) or path.suffix in EXCLUDE_SUFFIXES:
            continue
        files.append((path, f"{ZIP_ROOT}/{rel.as_posix()}"))
    files.append((PKG_DIR / "requirements.txt", f"{ZIP_ROOT}/requirements.txt"))
    files.append((PKG_DIR / "assets" / "AllWins.ico", f"{ZIP_ROOT}/AllWins.ico"))
    for src, _ in files:
        if not src.is_file():
            sys.exit(f"missing required file: {src}")
    return files


def build_zip(files: list[tuple[Path, str]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for src, arcname in files:
            info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, src.read_bytes())
    return buf.getvalue()


def render(template: str, b64: str) -> str:
    lines = template.splitlines()
    idx = [i for i, line in enumerate(lines) if line.startswith(MARKER_PREFIX)]
    if len(idx) != 1:
        sys.exit(f"{TEMPLATE} must contain exactly one line starting with {MARKER_PREFIX!r}")
    wrapped = textwrap.wrap(b64, 120)
    lines[idx[0]:idx[0] + 1] = ["$AppB64 = @'", *wrapped, "'@"]
    return "\r\n".join(lines) + "\r\n"


def main() -> None:
    files = app_files()
    zip_bytes = build_zip(files)
    b64 = base64.b64encode(zip_bytes).decode("ascii")

    body = render(TEMPLATE.read_text(encoding="utf-8"), b64)
    try:
        body.encode("ascii")
    except UnicodeEncodeError as e:
        # Windows PowerShell 5.1 reads BOM-less scripts as ANSI; keep it ASCII.
        sys.exit(f"install.ps1 must be ASCII-only (offending char at {e.start}: {body[e.start]!r})")

    DIST_DIR.mkdir(exist_ok=True)
    ps1 = DIST_DIR / "AllWins_Install.ps1"
    cmd = DIST_DIR / "AllWins_Install.cmd"
    ps1.write_bytes(body.encode("ascii"))
    # `#Requires` is only meaningful in a script file, not a ScriptBlock.
    cmd_body = "\r\n".join(l for l in body.split("\r\n") if not l.startswith("#Requires"))
    cmd.write_bytes((CMD_HEADER + cmd_body).encode("ascii"))

    print(f"Packed {len(files)} files: zip {len(zip_bytes):,} bytes -> base64 {len(b64):,} chars")
    for out in (ps1, cmd):
        print(f"Wrote {out.relative_to(PKG_DIR.parent)}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
