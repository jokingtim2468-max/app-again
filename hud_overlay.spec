# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for "NeverLose".
# Build with:  pyinstaller hud_overlay.spec
# One-folder build -> dist/NeverLose/

import os
import sys

block_cipher = None

# Optional extra data files. config.json is deliberately NOT bundled: it is
# created at runtime. VERSION is the build's commit hash, used by the updater.
EXTRA_DATAS = []
if os.path.exists("VERSION"):
    EXTRA_DATAS.append(("VERSION", "."))

# Project modules that must be bundled even if static analysis misses them
# (they are imported dynamically or from the menu/UI layer).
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
]

# PyQt6 WebEngine needs its helper modules spelled out explicitly.
PYQT_HIDDEN = [
    "PyQt6.QtWebEngineCore",
    "PyQt6.QtWebEngineWidgets",
    "PyQt6.QtWebChannel",
    "PyQt6.QtNetwork",
]

# pynput selects its backend at import time; bundle the one for this OS.
if sys.platform.startswith("win"):
    PYNPUT_HIDDEN = ["pynput.keyboard._win32", "pynput.mouse._win32"]
elif sys.platform.startswith("linux"):
    PYNPUT_HIDDEN = ["pynput.keyboard._xorg", "pynput.mouse._xorg"]
else:
    PYNPUT_HIDDEN = ["pynput.keyboard._darwin", "pynput.mouse._darwin"]

# Websocket and requests use lazily-imported submodules.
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
    # menu/menu.html is loaded by QWebEngineView at runtime; it is copied to
    # the bundle under the same relative path ("menu/menu.html").
    datas=[("menu/menu.html", "menu")] + EXTRA_DATAS,
    hiddenimports=PROJECT_MODULES + PYQT_HIDDEN + PYNPUT_HIDDEN + OTHER_HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Not used by the app; keeps the bundle smaller.
        "tkinter",
        "matplotlib",
        "IPython",
        "pytest",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,      # one-folder mode
    name="NeverLose",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,              # windowed app on Windows and Linux
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon="assets/icon.ico"    # TODO: add icon later
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="NeverLose",
)
