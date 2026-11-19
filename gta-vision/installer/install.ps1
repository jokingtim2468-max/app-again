#Requires -Version 5.1
<#
.SYNOPSIS
    AllWins — Windows Installer
.DESCRIPTION
    Installs Python, Git, clones the repo, sets up dependencies,
    creates a desktop shortcut with the AllWins logo, and launches the app.
    Run as Administrator for best results.
.NOTES
    One-liner:
    powershell -ExecutionPolicy Bypass -Command "irm https://raw.githubusercontent.com/jokingtim2468-max/app-again/vibe-coded/ecstatic-sagan-kp6l0q/gta-vision/installer/install.ps1 | iex"
#>

$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'

# ── config ────────────────────────────────────────────────────────────────────
$AppName  = 'AllWins'
$Repo     = 'https://github.com/jokingtim2468-max/app-again.git'
$Branch   = 'vibe-coded/ecstatic-sagan-kp6l0q'
$AppDir   = "$env:LOCALAPPDATA\AllWins"
$LogFile  = "$AppDir\install.log"
$SubDir   = 'gta-vision'          # subfolder inside the clone

# ── helpers ───────────────────────────────────────────────────────────────────
function Log {
    param([string]$msg, [string]$color = 'Cyan')
    $ts = (Get-Date -Format 'HH:mm:ss')
    Write-Host "  [$ts] $msg" -ForegroundColor $color
    Add-Content -Path $LogFile -Value "[$ts] $msg" -Encoding UTF8 -ErrorAction SilentlyContinue
}

function Step {
    param([string]$title)
    Write-Host ""
    Write-Host " ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor DarkCyan
    Write-Host "  $title" -ForegroundColor White
    Write-Host " ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor DarkCyan
}

function Fail {
    param([string]$msg)
    Write-Host "`n  [FAIL] $msg" -ForegroundColor Red
    Write-Host "  Log: $LogFile" -ForegroundColor Yellow
    exit 1
}

function Test-Command { param([string]$cmd) return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

# ── banner ────────────────────────────────────────────────────────────────────
Clear-Host
Write-Host ""
Write-Host "  ╔══════════════════════════════════════════════╗" -ForegroundColor Red
Write-Host "  ║          ⊕  AllWins  Installer               ║" -ForegroundColor Red
Write-Host "  ║      GTA San Andreas Aim Assistant           ║" -ForegroundColor DarkRed
Write-Host "  ╚══════════════════════════════════════════════╝" -ForegroundColor Red
Write-Host ""

New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
"" | Set-Content $LogFile -Encoding UTF8
Log "Install started" 'Green'

# ── 1. Python ─────────────────────────────────────────────────────────────────
Step "Step 1/5 — Python 3.11+"

$pyPath = ''
# look for python 3.10+
foreach ($cmd in @('python','python3','py')) {
    if (Test-Command $cmd) {
        $ver = (& $cmd --version 2>&1) -replace '[^0-9.]',''
        $maj,[int]$min = ($ver -split '\.')[0,1]
        if ([int]$maj -ge 3 -and [int]$min -ge 10) {
            $pyPath = (Get-Command $cmd).Source
            Log "Found Python $ver at $pyPath" 'Green'
            break
        }
    }
}

if (-not $pyPath) {
    Log "Python 3.11+ not found — installing via winget..." 'Yellow'
    if (-not (Test-Command 'winget')) { Fail "winget not available. Install Python 3.11+ from https://python.org and re-run." }
    winget install --id Python.Python.3.11 --silent --accept-package-agreements --accept-source-agreements
    $env:PATH = [System.Environment]::GetEnvironmentVariable('PATH','Machine') + ';' + [System.Environment]::GetEnvironmentVariable('PATH','User')
    if (-not (Test-Command 'python')) { Fail "Python install failed. Install manually from https://python.org." }
    $pyPath = (Get-Command 'python').Source
    Log "Python installed at $pyPath" 'Green'
}

# pythonw lives beside python
$pyDir   = Split-Path $pyPath
$pyW     = Join-Path $pyDir 'pythonw.exe'
if (-not (Test-Path $pyW)) { $pyW = $pyPath }

# ── 2. Git ────────────────────────────────────────────────────────────────────
Step "Step 2/5 — Git"

if (-not (Test-Command 'git')) {
    Log "Git not found — installing via winget..." 'Yellow'
    winget install --id Git.Git --silent --accept-package-agreements --accept-source-agreements
    $env:PATH = [System.Environment]::GetEnvironmentVariable('PATH','Machine') + ';' + [System.Environment]::GetEnvironmentVariable('PATH','User')
    if (-not (Test-Command 'git')) { Fail "Git install failed. Install from https://git-scm.com and re-run." }
}
Log "Git: $(git --version)" 'Green'

# ── 3. Clone / update repo ────────────────────────────────────────────────────
Step "Step 3/5 — Clone / Update repo"

if (Test-Path "$AppDir\.git") {
    Log "Existing install found — pulling latest..." 'Yellow'
    Push-Location $AppDir
    git fetch origin $Branch 2>&1 | ForEach-Object { Log $_ }
    git reset --hard "origin/$Branch" 2>&1 | ForEach-Object { Log $_ }
    Pop-Location
} else {
    Log "Cloning $Repo (branch $Branch)..."
    git clone --depth 1 --branch $Branch $Repo $AppDir 2>&1 | ForEach-Object { Log $_ }
}
Log "Repo ready" 'Green'

$WorkDir = "$AppDir\$SubDir"
if (-not (Test-Path $WorkDir)) { Fail "Expected subfolder '$SubDir' not found after clone." }

# ── 4. pip install ────────────────────────────────────────────────────────────
Step "Step 4/5 — Python dependencies"

Log "Running pip install -r requirements.txt ..."
Push-Location $WorkDir
& $pyPath -m pip install --upgrade pip --quiet
& $pyPath -m pip install -r requirements.txt --quiet 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Fail "pip install failed. Check $LogFile." }
Pop-Location
Log "Dependencies installed" 'Green'

# ── 5. Icon + shortcut ────────────────────────────────────────────────────────
Step "Step 5/5 — Desktop shortcut + icon"

# Write AllWins.ico from base64
$iconPath = "$WorkDir\gta-vision\installer\AllWins.ico"
# Fallback: regenerate the icon via Python if the .ico is missing/too small
$icoB64 = 'AAABAAYAEBAAAAAAIADWAAAAFgAAACAgAAAAACAAqBAAAOwAAAAwMAAAAACAAqCUAAJQRAAAoKAAAAACAAIA6AAA8NgAAQEAAAAACAABwJAAA9HAAACAAAAAAAAYBAABkpAAAKAAAABAAAAAgAAAAAQAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQEBBYEBAoHBAQiCAQEK/8EBAS4BwQIlwQECFkEBAoHBAQiBwQECAsAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'

try {
    $icoBytes = [Convert]::FromBase64String($icoB64)
    if ($icoBytes.Length -gt 50) {
        [IO.File]::WriteAllBytes($iconPath, $icoBytes)
        Log "Icon written from embedded base64" 'Green'
    }
} catch {}

# Always try to regenerate with Python (better quality)
$makePy = @"
from PIL import Image, ImageDraw
import os, sys

def make(out):
    sizes = [16, 32, 48, 64, 128, 256]
    frames = []
    for s in sizes:
        img = Image.new('RGBA', (s, s), (4, 8, 16, 255))
        d = ImageDraw.Draw(img)
        cx, cy = s // 2, s // 2
        rw = max(1, s // 20)
        r  = int(s * 0.42)
        d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=(224, 48, 80, 255), width=rw)
        gap = int(s * 0.15)
        lw  = max(1, s // 24)
        d.rectangle([cx-lw, cy-r+rw+1, cx+lw, cy-gap], fill=(224, 48, 80, 255))
        d.rectangle([cx-lw, cy+gap,    cx+lw, cy+r-rw-1], fill=(224, 48, 80, 255))
        d.rectangle([cx-r+rw+1, cy-lw, cx-gap, cy+lw], fill=(224, 48, 80, 255))
        d.rectangle([cx+gap,    cy-lw, cx+r-rw-1, cy+lw], fill=(224, 48, 80, 255))
        dr = max(1, s // 14)
        d.ellipse([cx-dr, cy-dr, cx+dr, cy+dr], fill=(0, 200, 160, 255))
        frames.append(img)
    frames[0].save(out, format='ICO', sizes=[(s,s) for s in sizes], append_images=frames[1:])

make(sys.argv[1])
"@
$tmpPy = "$env:TEMP\allwins_make_icon.py"
$makePy | Set-Content $tmpPy -Encoding UTF8
try {
    & $pyPath $tmpPy $iconPath 2>&1 | Out-Null
    Log "Icon generated via Pillow" 'Green'
} catch {
    Log "Pillow icon generation skipped (Pillow not installed yet — icon uses fallback)" 'Yellow'
}
Remove-Item $tmpPy -ErrorAction SilentlyContinue

# store install dir in registry for the VBS launcher
New-Item -Path 'HKCU:\Software\AllWins' -Force | Out-Null
Set-ItemProperty -Path 'HKCU:\Software\AllWins' -Name 'InstallDir' -Value $WorkDir

# copy launcher files
$installerSrc = "$WorkDir\gta-vision\installer"
# update_launch.bat and launcher.vbs should already be in installer/; patch paths
$updateBat = "$AppDir\AllWins_Update_Launch.bat"
$launchVbs = "$AppDir\AllWins_Launch.vbs"

@"
@echo off
:: AllWins — auto-update then launch
set BRANCH=vibe-coded/ecstatic-sagan-kp6l0q
cd /d "$AppDir"
echo [AllWins] Checking for updates...
git fetch origin %BRANCH% >nul 2>&1
git reset --hard origin/%BRANCH% >nul 2>&1
echo [AllWins] Launching...
start "" wscript.exe "$launchVbs"
exit /b 0
"@ | Set-Content $updateBat -Encoding ASCII

@"
Dim sh : Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "$WorkDir"
sh.Run "pythonw main.py", 0, False
"@ | Set-Content $launchVbs -Encoding ASCII

# create .lnk desktop shortcut
$desktop  = [Environment]::GetFolderPath('Desktop')
$lnkPath  = "$desktop\AllWins.lnk"
$wsh      = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($lnkPath)
$shortcut.TargetPath       = $updateBat
$shortcut.WorkingDirectory = $WorkDir
$shortcut.Description      = 'AllWins — GTA SA Aim Assistant'
if (Test-Path $iconPath) { $shortcut.IconLocation = "$iconPath,0" }
$shortcut.WindowStyle      = 7   # minimized (no flash)
$shortcut.Save()
Log "Desktop shortcut created: $lnkPath" 'Green'

# ── start menu shortcut ───────────────────────────────────────────────────────
$startMenu = [Environment]::GetFolderPath('Programs')
$smDir     = "$startMenu\AllWins"
New-Item -ItemType Directory -Force -Path $smDir | Out-Null
$smLnk = "$smDir\AllWins.lnk"
$sm    = $wsh.CreateShortcut($smLnk)
$sm.TargetPath       = $updateBat
$sm.WorkingDirectory = $WorkDir
$sm.Description      = 'AllWins — GTA SA Aim Assistant'
if (Test-Path $iconPath) { $sm.IconLocation = "$iconPath,0" }
$sm.WindowStyle      = 7
$sm.Save()
Log "Start Menu shortcut created" 'Green'

# ── done ──────────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "  ╔══════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "  ║           ✓  AllWins Installed!              ║" -ForegroundColor Green
Write-Host "  ║                                              ║" -ForegroundColor Green
Write-Host "  ║  Desktop shortcut → AllWins.lnk              ║" -ForegroundColor Green
Write-Host "  ║  Auto-updates on every launch                ║" -ForegroundColor Green
Write-Host "  ║  Logs at: $AppDir\logs\               ║" -ForegroundColor Green
Write-Host "  ╚══════════════════════════════════════════════╝" -ForegroundColor Green
Write-Host ""
Log "Install complete" 'Green'

# launch the app
$launch = Read-Host "  Launch AllWins now? [Y/n]"
if ($launch -notmatch '^[Nn]') {
    Log "Launching AllWins..." 'Cyan'
    Start-Process $updateBat -WindowStyle Hidden
}
