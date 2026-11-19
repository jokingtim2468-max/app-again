#Requires -Version 5.1
param()
$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'

# ── config ────────────────────────────────────────────────────────────────────
$AppName = 'AllWins'
$Repo    = 'https://github.com/jokingtim2468-max/app-again.git'
$Branch  = 'vibe-coded/ecstatic-sagan-kp6l0q'
$AppDir  = "$env:LOCALAPPDATA\AllWins"
$SubDir  = 'allwins'
$LogFile = "$AppDir\install.log"

# ── helpers ───────────────────────────────────────────────────────────────────
function Log([string]$msg, [string]$col = 'Cyan') {
    $ts = Get-Date -Format 'HH:mm:ss'
    Write-Host "  [$ts] $msg" -ForegroundColor $col
    try { Add-Content -Path $LogFile -Value "[$ts] $msg" -Encoding UTF8 } catch {}
}

function Step([string]$title) {
    Write-Host ''
    Write-Host ' ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━' -ForegroundColor DarkCyan
    Write-Host "  $title" -ForegroundColor White
    Write-Host ' ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━' -ForegroundColor DarkCyan
}

function Fail([string]$msg) {
    Write-Host "`n  [FAIL] $msg" -ForegroundColor Red
    Write-Host "  Log: $LogFile" -ForegroundColor Yellow
    Read-Host '  Press Enter to exit'
    exit 1
}

function HasCmd([string]$cmd) {
    return [bool](Get-Command $cmd -ErrorAction SilentlyContinue)
}

# ── banner ────────────────────────────────────────────────────────────────────
Clear-Host
Write-Host ''
Write-Host '  ============================================' -ForegroundColor Red
Write-Host '              AllWins Installer               ' -ForegroundColor Red
Write-Host '  ============================================' -ForegroundColor Red
Write-Host ''

New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
'' | Set-Content $LogFile -Encoding UTF8
Log 'Install started' Green

# ── 1. Python ─────────────────────────────────────────────────────────────────
Step 'Step 1/5 - Python 3.11+'

$pyPath = ''
foreach ($cmd in @('python','python3','py')) {
    if (HasCmd $cmd) {
        $ver = (& $cmd --version 2>&1) -replace '[^0-9\.]',''
        $parts = $ver -split '\.'
        if ($parts.Count -ge 2 -and [int]$parts[0] -ge 3 -and [int]$parts[1] -ge 10) {
            $pyPath = (Get-Command $cmd).Source
            Log "Found Python $ver at $pyPath" Green
            break
        }
    }
}

if (-not $pyPath) {
    Log 'Python 3.11+ not found - installing via winget...' Yellow
    if (-not (HasCmd 'winget')) {
        Fail 'winget not available. Install Python 3.11+ from https://python.org and re-run.'
    }
    winget install --id Python.Python.3.11 --silent --accept-package-agreements --accept-source-agreements
    $env:PATH = [System.Environment]::GetEnvironmentVariable('PATH','Machine') + ';' + [System.Environment]::GetEnvironmentVariable('PATH','User')
    if (-not (HasCmd 'python')) { Fail 'Python install failed. Install manually from https://python.org.' }
    $pyPath = (Get-Command 'python').Source
    Log "Python installed at $pyPath" Green
}

$pyDir = Split-Path $pyPath
$pyW   = Join-Path $pyDir 'pythonw.exe'
if (-not (Test-Path $pyW)) { $pyW = $pyPath }

# ── 2. Git ────────────────────────────────────────────────────────────────────
Step 'Step 2/5 - Git'

if (-not (HasCmd 'git')) {
    Log 'Git not found - installing via winget...' Yellow
    winget install --id Git.Git --silent --accept-package-agreements --accept-source-agreements
    $env:PATH = [System.Environment]::GetEnvironmentVariable('PATH','Machine') + ';' + [System.Environment]::GetEnvironmentVariable('PATH','User')
    if (-not (HasCmd 'git')) { Fail 'Git install failed. Install from https://git-scm.com and re-run.' }
}
Log "Git: $(git --version)" Green

# ── 3. Clone / update ─────────────────────────────────────────────────────────
Step 'Step 3/5 - Clone / Update repo'

$prevEAP = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$env:GIT_TERMINAL_PROMPT = '0'
$env:GCM_INTERACTIVE = 'never'
if (Test-Path "$AppDir\.git") {
    Log 'Existing install found - pulling latest...' Yellow
    Push-Location $AppDir
    git fetch origin $Branch 2>&1 | ForEach-Object { Log $_ }
    git reset --hard "origin/$Branch" 2>&1 | ForEach-Object { Log $_ }
    Pop-Location
} elseif (Test-Path $AppDir) {
    Log 'Removing old directory...' Yellow
    cmd /c "rd /s /q `"$AppDir`"" 2>$null
    $retry = 0
    while ((Test-Path $AppDir) -and $retry -lt 10) {
        Start-Sleep -Milliseconds 300
        Remove-Item -Recurse -Force $AppDir -ErrorAction SilentlyContinue
        $retry++
    }
    if (Test-Path $AppDir) { Fail "Could not remove old install directory: $AppDir" }
    Log "Cloning repo (branch $Branch)..."
    git clone --depth 1 --branch $Branch $Repo $AppDir 2>&1 | ForEach-Object { Log $_ }
} else {
    Log "Cloning repo (branch $Branch)..."
    git clone --depth 1 --branch $Branch $Repo $AppDir 2>&1 | ForEach-Object { Log $_ }
}
$ErrorActionPreference = $prevEAP
Log 'Repo ready' Green

$WorkDir = "$AppDir\$SubDir"
if (-not (Test-Path $WorkDir)) { Fail "Expected subfolder '$SubDir' not found after clone." }

# ── 4. pip install ────────────────────────────────────────────────────────────
Step 'Step 4/5 - Python dependencies'

Log 'Running pip install...'
Push-Location $WorkDir
& $pyPath -m pip install --upgrade pip --quiet 2>&1 | Out-Null
& $pyPath -m pip install -r requirements.txt --quiet 2>&1 | ForEach-Object { Log $_ }
if ($LASTEXITCODE -ne 0) { Fail "pip install failed. Check $LogFile." }
Pop-Location
Log 'Dependencies installed' Green

# ── 5. Icon + shortcuts ───────────────────────────────────────────────────────
Step 'Step 5/5 - Desktop shortcut + icon'

$iconPath = "$WorkDir\installer\AllWins.ico"

# Try to regenerate icon via Python + Pillow
$makePy = Join-Path $env:TEMP 'aw_icon.py'
$iconScript = 'from PIL import Image,ImageDraw,sys' + "`n"
$iconScript += 'def mk(o):' + "`n"
$iconScript += '    s=[16,32,48,64,128,256];fr=[]' + "`n"
$iconScript += '    for n in s:' + "`n"
$iconScript += '        img=Image.new("RGBA",(n,n),(4,8,16,255));d=ImageDraw.Draw(img)' + "`n"
$iconScript += '        cx,cy=n//2,n//2;rw=max(1,n//20);r=int(n*0.42)' + "`n"
$iconScript += '        d.ellipse([cx-r,cy-r,cx+r,cy+r],outline=(224,48,80,255),width=rw)' + "`n"
$iconScript += '        g=int(n*0.15);lw=max(1,n//24)' + "`n"
$iconScript += '        d.rectangle([cx-lw,cy-r+rw+1,cx+lw,cy-g],fill=(224,48,80,255))' + "`n"
$iconScript += '        d.rectangle([cx-lw,cy+g,cx+lw,cy+r-rw-1],fill=(224,48,80,255))' + "`n"
$iconScript += '        d.rectangle([cx-r+rw+1,cy-lw,cx-g,cy+lw],fill=(224,48,80,255))' + "`n"
$iconScript += '        d.rectangle([cx+g,cy-lw,cx+r-rw-1,cy+lw],fill=(224,48,80,255))' + "`n"
$iconScript += '        dr=max(1,n//14);d.ellipse([cx-dr,cy-dr,cx+dr,cy+dr],fill=(0,200,160,255))' + "`n"
$iconScript += '        fr.append(img)' + "`n"
$iconScript += '    fr[0].save(o,format="ICO",sizes=[(n,n) for n in s],append_images=fr[1:])' + "`n"
$iconScript += 'mk(sys.argv[1])' + "`n"
[System.IO.File]::WriteAllText($makePy, $iconScript)

try {
    & $pyPath $makePy $iconPath 2>&1 | Out-Null
    Log 'Icon generated' Green
} catch {
    Log 'Icon generation skipped (Pillow not found - using default)' Yellow
}
Remove-Item $makePy -ErrorAction SilentlyContinue

# Registry entry for launcher
New-Item -Path 'HKCU:\Software\AllWins' -Force | Out-Null
Set-ItemProperty -Path 'HKCU:\Software\AllWins' -Name 'InstallDir' -Value $WorkDir

# Write update_launch.bat
$updateBat = "$AppDir\AllWins_Update_Launch.bat"
$batLines = @(
    'ECHO OFF',
    'SET BRANCH=vibe-coded/ecstatic-sagan-kp6l0q',
    "CD /D `"$AppDir`"",
    'ECHO [AllWins] Checking for updates...',
    'git fetch origin %BRANCH% >NUL 2>&1',
    'git reset --hard origin/%BRANCH% >NUL 2>&1',
    'ECHO [AllWins] Launching...',
    "START `"`" wscript.exe `"$AppDir\AllWins_Launch.vbs`"",
    'EXIT /B 0'
)
[System.IO.File]::WriteAllText($updateBat, ($batLines -join "`r`n"))

# Write launcher.vbs
$launchVbs = "$AppDir\AllWins_Launch.vbs"
$vbsLines = @(
    'Dim sh : Set sh = CreateObject("WScript.Shell")',
    "sh.CurrentDirectory = `"$WorkDir`"",
    'sh.Run "pythonw main.py", 0, False'
)
[System.IO.File]::WriteAllText($launchVbs, ($vbsLines -join "`r`n"))

# Desktop shortcut
$desktop  = [Environment]::GetFolderPath('Desktop')
$lnkPath  = "$desktop\AllWins.lnk"
$wsh      = New-Object -ComObject WScript.Shell
$lnk      = $wsh.CreateShortcut($lnkPath)
$lnk.TargetPath       = $updateBat
$lnk.WorkingDirectory = $WorkDir
$lnk.Description      = 'AllWins - GTA SA Aim Assistant'
$lnk.WindowStyle      = 7
if (Test-Path $iconPath) { $lnk.IconLocation = "$iconPath,0" }
$lnk.Save()
Log "Desktop shortcut created: $lnkPath" Green

# Start Menu shortcut
$smDir = "$([Environment]::GetFolderPath('Programs'))\AllWins"
New-Item -ItemType Directory -Force -Path $smDir | Out-Null
$sm = $wsh.CreateShortcut("$smDir\AllWins.lnk")
$sm.TargetPath       = $updateBat
$sm.WorkingDirectory = $WorkDir
$sm.Description      = 'AllWins - GTA SA Aim Assistant'
$sm.WindowStyle      = 7
if (Test-Path $iconPath) { $sm.IconLocation = "$iconPath,0" }
$sm.Save()
Log 'Start Menu shortcut created' Green

# ── done ──────────────────────────────────────────────────────────────────────
Write-Host ''
Write-Host '  ============================================' -ForegroundColor Green
Write-Host '       AllWins Installed Successfully!' -ForegroundColor Green
Write-Host '       Desktop shortcut: AllWins.lnk' -ForegroundColor Green
Write-Host '       Auto-updates on every launch' -ForegroundColor Green
Write-Host "       Logs: $AppDir\logs\" -ForegroundColor Green
Write-Host '  ============================================' -ForegroundColor Green
Write-Host ''
Log 'Install complete' Green

$launch = Read-Host '  Launch AllWins now? [Y/n]'
if ($launch -notmatch '^[Nn]') {
    Log 'Launching AllWins...' Cyan
    Start-Process $updateBat -WindowStyle Hidden
}
