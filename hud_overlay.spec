# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for "NeverMiss".
# Build with:  pyinstaller hud_overlay.spec
# Single-exe build -> dist/NeverMiss.exe

import os
import sys

block_cipher = None

EXTRA_DATAS = []
if os.path.exists("VERSION"):
    EXTRA_DATAS.append(("VERSION", "."))

PROJECT_MODULES = [
    "overlay_host",
    "app",
    "app_launcher",
    "config_manager",
    "overlay_renderer",
    "input_exec",
    "vision",
    "color_detector",
    "motion_sim",
    "splash",
    "updater",
    "nl_logger",
    "fov_overlay",
]

PYQT_HIDDEN = [
    "PyQt6.QtWebEngineCore",
    "PyQt6.QtWebEngineWidgets",
    "PyQt6.QtWebChannel",
    "PyQt6.QtNetwork",
]

if sys.platform.startswith("win"):
    PYNPUT_HIDDEN = ["pynput.keyboard._win32", "pynput.mouse._win32"]
elif sys.platform.startswith("linux"):
    PYNPUT_HIDDEN = ["pynput.keyboard._xorg", "pynput.mouse._xorg"]
else:
    PYNPUT_HIDDEN = ["pynput.keyboard._darwin", "pynput.mouse._darwin"]

OTHER_HIDDEN = [
    "websockets.legacy",
    "websockets.legacy.client",
    "websockets.legacy.server",
    "requests",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=[("menu/menu.html", "menu"), ("assets/nevermiss.ico", "assets"), ("assets/nevermiss.png", "assets")] + EXTRA_DATAS,
    hiddenimports=PROJECT_MODULES + PYQT_HIDDEN + PYNPUT_HIDDEN + OTHER_HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="NeverMiss",
    icon="assets/nevermiss.ico",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
