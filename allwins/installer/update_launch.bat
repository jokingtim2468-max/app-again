@echo off
:: AllWins — auto-update then launch
setlocal
set BRANCH=vibe-coded/ecstatic-sagan-kp6l0q

cd /d "%~dp0"
echo [AllWins] Checking for updates...
git fetch origin %BRANCH% >nul 2>&1
git reset --hard origin/%BRANCH% >nul 2>&1
if errorlevel 1 (
    echo [AllWins] Update skipped (offline or git error)
)
echo [AllWins] Launching...
start "" wscript.exe "%~dp0launcher.vbs"
exit /b 0
