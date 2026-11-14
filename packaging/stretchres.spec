# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for StretchRes (onedir, windowed).
#
#   pyinstaller packaging/stretchres.spec --noconfirm
#
# Produces dist/StretchRes/ on Windows and Linux, and dist/StretchRes.app on macOS.
# Requires assets/ (run tools/make_icons.py first) and version.json at the repo root.
import json
import os
import sys

# SPECPATH is the directory containing this spec (packaging/). Repo root is one level up.
ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))
ASSETS = os.path.join(ROOT, "assets")

APP_NAME = "StretchRes"
with open(os.path.join(ROOT, "version.json"), encoding="utf-8") as _fh:
    APP_VERSION = json.load(_fh)["version"]
BUNDLE_ID = "com.jokingtim.stretchres"

icon_file = None
if sys.platform == "win32":
    candidate = os.path.join(ASSETS, "icon.ico")
elif sys.platform == "darwin":
    candidate = os.path.join(ASSETS, "icon.icns")
else:
    candidate = None
if candidate and os.path.exists(candidate):
    icon_file = candidate

# _build_info.py is written by CI (not committed). Import it explicitly if present,
# since the app imports it dynamically.
hiddenimports = []
if os.path.exists(os.path.join(ROOT, "stretchres", "_build_info.py")):
    hiddenimports.append("stretchres._build_info")

datas = [
    (ASSETS, "assets"),
    (os.path.join(ROOT, "version.json"), "."),
]

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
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
    icon=icon_file if icon_file else "NONE",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

if sys.platform == "darwin":
    bundle_kwargs = dict(
        name=APP_NAME + ".app",
        bundle_identifier=BUNDLE_ID,
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": APP_VERSION,
        },
    )
    if icon_file:
        bundle_kwargs["icon"] = icon_file
    app = BUNDLE(coll, **bundle_kwargs)
