# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for "NeverMiss-Installer".
# Build with:  pyinstaller installer.spec --noconfirm
# Single-exe build -> dist/NeverMiss-Installer.exe

block_cipher = None

a = Analysis(
    ["installer.py"],
    pathex=["."],
    binaries=[],
    datas=[("assets/nevermiss.ico", "assets"), ("assets/nevermiss.png", "assets")],
    hiddenimports=["requests"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PyQt6", "PyQt5", "matplotlib", "IPython", "pytest", "numpy", "cv2"],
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
    name="NeverMiss-Installer",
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
