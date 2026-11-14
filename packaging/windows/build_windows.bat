@echo off
rem Local Windows build: PyInstaller onedir, then Inno Setup installer.
rem Output: dist-installer\StretchRes-Setup.exe
setlocal
cd /d "%~dp0..\.."

python -m pip install --upgrade pyinstaller pillow || goto :fail
python tools\make_icons.py || goto :fail
python -m PyInstaller packaging\stretchres.spec --noconfirm || goto :fail

for /f "usebackq delims=" %%v in (`python -c "import json; print(json.load(open('version.json', encoding='utf-8'))['version'])"`) do set "APPVER=%%v"
if not defined APPVER (
  echo Could not read version from version.json
  goto :fail
)

set "ISCC_BIN="
where iscc >nul 2>&1 && set "ISCC_BIN=iscc"
if not defined ISCC_BIN if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_BIN=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC_BIN if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_BIN=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC_BIN if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_BIN=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC_BIN (
  echo Inno Setup 6 not found. Install it from https://jrsoftware.org/isinfo.php or: choco install innosetup -y
  goto :fail
)

"%ISCC_BIN%" "/DAppVersion=%APPVER%" packaging\windows\StretchRes.iss || goto :fail
echo Built dist-installer\StretchRes-Setup.exe (version %APPVER%)
exit /b 0

:fail
echo Build failed.
exit /b 1
