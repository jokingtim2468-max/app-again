"""
installer.py — NeverMiss Windows installer.

Builds to NeverMiss-Installer.exe via PyInstaller.
When run:
  1. Downloads the latest NeverMiss.exe from GitHub (or uses a bundled copy).
  2. Installs to %LOCALAPPDATA%/NeverMiss/.
  3. Creates a desktop shortcut (NeverMiss.lnk).
  4. Moves itself into the user's Downloads folder.
  5. Launches the app.
"""

from __future__ import annotations

import ctypes
import io
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("installer")

REPO = "jokingtim2468-max/app-again"
BRANCH = "vibe-coded/dazzling-rubin-8o1gtx"
APP_NAME = "NeverMiss"
INSTALL_DIR_NAME = APP_NAME

try:
    import requests
except ImportError:
    requests = None


def get_install_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / INSTALL_DIR_NAME
    return Path.home() / ".local" / "share" / INSTALL_DIR_NAME


def get_desktop() -> Path:
    if sys.platform == "win32":
        import ctypes.wintypes
        buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x0000, None, 0, buf)
        desktop = Path(buf.value) / "Desktop"
        if desktop.exists():
            return desktop
    return Path.home() / "Desktop"


def get_downloads() -> Path:
    dl = Path.home() / "Downloads"
    dl.mkdir(exist_ok=True)
    return dl


def download_app_zip(dest: Path) -> bool:
    url = f"https://api.github.com/repos/{REPO}/zipball/{BRANCH}"
    log.info("Downloading NeverMiss from GitHub...")
    try:
        if requests:
            r = requests.get(url, timeout=60, stream=True, allow_redirects=True,
                             headers={"Accept": "application/vnd.github+json"})
            r.raise_for_status()
            dest.write_bytes(r.content)
        else:
            from urllib.request import urlopen, Request
            req = Request(url, headers={"Accept": "application/vnd.github+json",
                                        "User-Agent": "nevermiss-installer"})
            with urlopen(req, timeout=60) as resp:
                dest.write_bytes(resp.read())
        return True
    except Exception as e:
        log.error("Download failed: %s", e)
        return False


def extract_zip(archive: Path, install_dir: Path) -> bool:
    log.info("Installing to %s ...", install_dir)
    install_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive) as zf:
            members = zf.namelist()
            prefix = ""
            if members:
                first = members[0]
                if "/" in first:
                    prefix = first.split("/")[0] + "/"

            for member in members:
                rel = member[len(prefix):] if prefix and member.startswith(prefix) else member
                if not rel or rel.endswith("/"):
                    continue
                if rel.startswith(".git/") or "__pycache__" in rel:
                    continue
                target = install_dir / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        return True
    except Exception as e:
        log.error("Extract failed: %s", e)
        return False


def create_desktop_shortcut(install_dir: Path) -> bool:
    desktop = get_desktop()
    if sys.platform == "win32":
        return _create_windows_shortcut(install_dir, desktop)
    else:
        return _create_linux_shortcut(install_dir, desktop)


def _create_windows_shortcut(install_dir: Path, desktop: Path) -> bool:
    lnk = desktop / f"{APP_NAME}.lnk"
    launcher = install_dir / "launch.bat"

    launcher.write_text(
        f'@echo off\r\ncd /d "{install_dir}"\r\n'
        f'python main.py --show\r\n',
        encoding="utf-8",
    )

    ps_script = f'''
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut("{lnk}")
$sc.TargetPath = "{launcher}"
$sc.WorkingDirectory = "{install_dir}"
$sc.IconLocation = "{install_dir / "assets" / "nevermiss.ico"}"
$sc.Description = "NeverMiss Game HUD"
$sc.WindowStyle = 7
$sc.Save()
'''
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            check=True, capture_output=True, timeout=10,
        )
        log.info("Desktop shortcut created: %s", lnk)
        return True
    except Exception as e:
        log.error("Shortcut creation failed: %s", e)
        return False


def _create_linux_shortcut(install_dir: Path, desktop: Path) -> bool:
    entry = desktop / f"{APP_NAME}.desktop"
    icon = install_dir / "assets" / "nevermiss.png"
    entry.write_text(
        f"[Desktop Entry]\n"
        f"Name={APP_NAME}\n"
        f"Exec=python3 {install_dir / 'main.py'} --show\n"
        f"Icon={icon}\n"
        f"Type=Application\n"
        f"Terminal=false\n"
        f"Categories=Game;\n",
        encoding="utf-8",
    )
    os.chmod(entry, 0o755)
    log.info("Desktop shortcut created: %s", entry)
    return True


def move_installer_to_downloads() -> None:
    me = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()
    downloads = get_downloads()
    dest = downloads / me.name
    if me == dest or me.parent == downloads:
        return
    try:
        if dest.exists():
            dest.unlink()
        shutil.copy2(str(me), str(dest))
        log.info("Installer copied to: %s", dest)
    except Exception as e:
        log.debug("Could not move installer: %s", e)


def launch_app(install_dir: Path) -> None:
    log.info("Launching NeverMiss...")
    if sys.platform == "win32":
        launcher = install_dir / "launch.bat"
        if launcher.exists():
            subprocess.Popen(
                ["cmd", "/c", str(launcher)],
                cwd=str(install_dir),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
            )
    else:
        subprocess.Popen(
            [sys.executable, str(install_dir / "main.py"), "--show"],
            cwd=str(install_dir),
            start_new_session=True,
        )


def install_dependencies(install_dir: Path) -> bool:
    req = install_dir / "requirements.txt"
    if not req.exists():
        return True
    log.info("Installing Python dependencies...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", str(req), "--quiet"],
            check=True, timeout=120, cwd=str(install_dir),
        )
        return True
    except Exception as e:
        log.error("pip install failed: %s", e)
        return False


# ================================================================ GUI
def run_gui():
    try:
        import tkinter as tk
        from tkinter import messagebox
    except ImportError:
        return run_headless()

    root = tk.Tk()
    root.title(f"{APP_NAME} Installer")
    root.geometry("420x260")
    root.resizable(False, False)
    root.configure(bg="#0f0d1a")

    tk.Label(root, text=APP_NAME, font=("Segoe UI", 22, "bold"),
             fg="#3dd8c5", bg="#0f0d1a").pack(pady=(24, 4))
    tk.Label(root, text="Game HUD Overlay", font=("Segoe UI", 11),
             fg="#888", bg="#0f0d1a").pack()

    status = tk.Label(root, text="Ready to install", font=("Segoe UI", 10),
                      fg="#ccc", bg="#0f0d1a")
    status.pack(pady=(20, 8))

    progress = tk.Canvas(root, width=340, height=12, bg="#1a1725",
                         highlightthickness=0, bd=0)
    progress.pack()
    bar = progress.create_rectangle(0, 0, 0, 12, fill="#3dd8c5", outline="")

    def set_progress(pct, text=""):
        progress.coords(bar, 0, 0, 340 * pct / 100, 12)
        if text:
            status.config(text=text)
        root.update_idletasks()

    def do_install():
        btn.config(state="disabled")
        install_dir = get_install_dir()

        set_progress(10, "Downloading...")
        tmp = Path(tempfile.mkdtemp(prefix="nm-install-"))
        archive = tmp / "source.zip"

        if not download_app_zip(archive):
            messagebox.showerror("Error", "Download failed. Check your internet connection.")
            root.destroy()
            return

        set_progress(40, "Extracting...")
        if not extract_zip(archive, install_dir):
            messagebox.showerror("Error", "Installation failed.")
            root.destroy()
            return

        set_progress(60, "Installing dependencies...")
        install_dependencies(install_dir)

        set_progress(80, "Creating shortcut...")
        create_desktop_shortcut(install_dir)
        move_installer_to_downloads()

        set_progress(95, "Launching...")
        launch_app(install_dir)

        set_progress(100, "Done! NeverMiss is on your desktop.")
        shutil.rmtree(tmp, ignore_errors=True)

        root.after(2000, root.destroy)

    btn = tk.Button(root, text="Install", font=("Segoe UI", 12, "bold"),
                    fg="#0f0d1a", bg="#3dd8c5", activebackground="#2fb8a7",
                    relief="flat", padx=30, pady=6, command=do_install)
    btn.pack(pady=(16, 0))

    root.mainloop()


def run_headless():
    install_dir = get_install_dir()
    tmp = Path(tempfile.mkdtemp(prefix="nm-install-"))
    archive = tmp / "source.zip"

    if not download_app_zip(archive):
        log.error("Aborting.")
        return 1

    if not extract_zip(archive, install_dir):
        return 1

    install_dependencies(install_dir)
    create_desktop_shortcut(install_dir)
    move_installer_to_downloads()
    launch_app(install_dir)
    shutil.rmtree(tmp, ignore_errors=True)
    log.info("Installation complete!")
    return 0


def main():
    if "--headless" in sys.argv:
        raise SystemExit(run_headless())
    run_gui()


if __name__ == "__main__":
    main()
