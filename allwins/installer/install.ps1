#Requires -Version 5.1
<#
.SYNOPSIS
    AllWins installer logic (template).

.DESCRIPTION
    This file is the readable source of the installer. Do not hand it to users.
    build_installer.py injects the zipped app (allwins/src + requirements + icon)
    at the @@APP_B64@@ marker and writes the self-contained deliverables:
        allwins/dist/AllWins_Install.ps1   (right-click > Run with PowerShell)
        allwins/dist/AllWins_Install.cmd   (double-click)

    For local testing without building, pass -AppZip <path-to-app.zip>.

.PARAMETER Quiet
    No prompts. Use -AutoStart / -NoLaunch to pick the answers.
.PARAMETER AutoStart
    Start AllWins when Windows starts (adds a Startup-folder shortcut).
.PARAMETER NoLaunch
    Do not launch AllWins when the install finishes.
.PARAMETER AppZip
    Development only: install from this zip instead of the embedded data.
#>
param(
    [switch]$Quiet,
    [switch]$AutoStart,
    [switch]$NoLaunch,
    [string]$AppZip = ''
)

$ErrorActionPreference = 'Stop'
$ProgressPreference    = 'SilentlyContinue'

# --- config ------------------------------------------------------------------
$AppName  = 'AllWins'
$AppDir   = Join-Path $env:LOCALAPPDATA 'AllWins'
$WorkDir  = Join-Path $AppDir 'allwins'           # zip root folder
$LogFile  = Join-Path $AppDir 'install.log'
$KeepDirs = @('models', 'training_data', 'logs') # user data kept on reinstall
$MinPy    = [version]'3.10'

# --- helpers -----------------------------------------------------------------
function Log([string]$Msg, [string]$Color = 'Gray') {
    $ts = Get-Date -Format 'HH:mm:ss'
    Write-Host "  $Msg" -ForegroundColor $Color
    try { Add-Content -LiteralPath $LogFile -Value "[$ts] $Msg" -Encoding UTF8 } catch {}
}

function Step([int]$N, [string]$Title) {
    Write-Host ''
    Write-Host "  [$N/5] $Title" -ForegroundColor White
    Write-Host '  ------------------------------------------------' -ForegroundColor DarkGray
    try { Add-Content -LiteralPath $LogFile -Value "== [$N/5] $Title" -Encoding UTF8 } catch {}
}

function Fail([string]$Msg) {
    Write-Host ''
    Write-Host "  [FAILED] $Msg" -ForegroundColor Red
    Write-Host "  Log file: $LogFile" -ForegroundColor Yellow
    try { Add-Content -LiteralPath $LogFile -Value "FAILED: $Msg" -Encoding UTF8 } catch {}
    if (-not $Quiet) { [void](Read-Host '  Press Enter to close') }
    exit 1
}

function Ask([string]$Question, [bool]$Default) {
    if ($Quiet) { return $Default }
    $hint = if ($Default) { '[Y/n]' } else { '[y/N]' }
    $a = Read-Host "  $Question $hint"
    if ([string]::IsNullOrWhiteSpace($a)) { return $Default }
    return ($a -match '^[Yy]')
}

# Run a native exe without PowerShell 5.1 turning stderr lines into
# terminating errors. Output goes to the log; returns the exit code.
function Invoke-Native([string]$Exe, [string[]]$ArgList, [switch]$Echo) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Exe @ArgList 2>&1 | ForEach-Object {
            $line = "$_"
            try { Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8 } catch {}
            if ($Echo -and $line.Trim()) { Write-Host "      $line" -ForegroundColor DarkGray }
        }
        return $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $old
    }
}

# Returns @{ Exe = full path; Version = [version] } for a working Python, or $null.
function Find-Python {
    $probe = 'import sys; print(sys.executable); print("%d.%d" % sys.version_info[:2])'
    $candidates = @()
    foreach ($c in @('py', 'python', 'python3')) {
        $cmd = Get-Command $c -ErrorAction SilentlyContinue
        if ($cmd) { $candidates += , @($cmd.Source, $(if ($c -eq 'py') { '-3' } else { $null })) }
    }
    # winget/python.org per-user installs that are not on PATH yet
    $roots = @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles\Python*")
    foreach ($r in $roots) {
        Get-ChildItem -Path $r -Filter 'python.exe' -Recurse -Depth 1 -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending | ForEach-Object { $candidates += , @($_.FullName, $null) }
    }
    foreach ($cand in $candidates) {
        $exe, $pre = $cand
        $argList = @()
        if ($pre) { $argList += $pre }
        $argList += @('-c', $probe)
        try {
            $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
            $out = & $exe @argList 2>$null
            $ErrorActionPreference = $old
        } catch { continue }
        if ($LASTEXITCODE -ne 0 -or -not $out -or $out.Count -lt 2) { continue }  # Store stub etc.
        $ver = [version]$out[1].Trim()
        if ($ver -ge $MinPy -and (Test-Path -LiteralPath $out[0].Trim())) {
            return @{ Exe = $out[0].Trim(); Version = $ver }
        }
    }
    return $null
}

function New-Shortcut([string]$Path, [string]$Target, [string]$Arguments, [string]$WorkingDir, [string]$Icon) {
    $wsh = New-Object -ComObject WScript.Shell
    $lnk = $wsh.CreateShortcut($Path)
    $lnk.TargetPath       = $Target
    $lnk.Arguments        = $Arguments
    $lnk.WorkingDirectory = $WorkingDir
    $lnk.Description      = 'AllWins'
    if ($Icon -and (Test-Path -LiteralPath $Icon)) { $lnk.IconLocation = "$Icon,0" }
    $lnk.Save()
}

# --- main --------------------------------------------------------------------
function Install-AllWins([string]$B64) {
    Clear-Host
    Write-Host ''
    Write-Host '  ================================================' -ForegroundColor Red
    Write-Host '                 AllWins Installer                ' -ForegroundColor Red
    Write-Host '  ================================================' -ForegroundColor Red
    Write-Host "  Installs to: $WorkDir" -ForegroundColor DarkGray

    New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
    Set-Content -LiteralPath $LogFile -Value "AllWins install $(Get-Date -Format s)" -Encoding UTF8

    # 1. Python ---------------------------------------------------------------
    Step 1 'Python 3.10+'
    $py = Find-Python
    if ($py) {
        Log "Found Python $($py.Version): $($py.Exe)" Green
    } else {
        Log 'Python 3.10+ not found. Installing Python 3.11 with winget...' Yellow
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Fail 'winget is not available. Install Python 3.11 from https://www.python.org/downloads/ (tick "Add python.exe to PATH") and run this installer again.'
        }
        $code = Invoke-Native 'winget' @('install', '--id', 'Python.Python.3.11', '-e', '--scope', 'user',
                                         '--silent', '--accept-package-agreements', '--accept-source-agreements') -Echo
        $env:PATH = [Environment]::GetEnvironmentVariable('PATH', 'Machine') + ';' +
                    [Environment]::GetEnvironmentVariable('PATH', 'User')
        $py = Find-Python
        if (-not $py) { Fail "Python install did not succeed (winget exit code $code). Install Python 3.11 from https://www.python.org/downloads/ and run this installer again." }
        Log "Installed Python $($py.Version): $($py.Exe)" Green
    }
    $pyExe = $py.Exe
    $pyW   = Join-Path (Split-Path $pyExe) 'pythonw.exe'
    if (-not (Test-Path -LiteralPath $pyW)) { $pyW = $pyExe }

    # 2. App files -------------------------------------------------------------
    Step 2 'Unpacking app files'
    $zipTmp = Join-Path $env:TEMP "AllWins_$PID.zip"
    try {
        if ($AppZip) {
            Copy-Item -LiteralPath $AppZip -Destination $zipTmp -Force
        } elseif ($B64) {
            [IO.File]::WriteAllBytes($zipTmp, [Convert]::FromBase64String(($B64 -replace '\s', '')))
        } else {
            Fail 'No app data embedded. Build the installer with build_installer.py, or pass -AppZip.'
        }

        # Stop a running copy so its files are not locked.
        Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -and $_.CommandLine -like "*$WorkDir*" } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

        if (Test-Path -LiteralPath $WorkDir) {
            Log 'Removing previous version (keeping models, training data and logs)...' Yellow
            Get-ChildItem -LiteralPath $WorkDir -Force |
                Where-Object { $KeepDirs -notcontains $_.Name } |
                Remove-Item -Recurse -Force
        }

        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [IO.Compression.ZipFile]::OpenRead($zipTmp)
        try {
            foreach ($entry in $zip.Entries) {
                $dest = Join-Path $AppDir $entry.FullName
                if ($entry.FullName.EndsWith('/')) { New-Item -ItemType Directory -Force -Path $dest | Out-Null; continue }
                New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)
            }
        } finally { $zip.Dispose() }
    } catch {
        Fail "Could not unpack app files: $($_.Exception.Message)"
    } finally {
        Remove-Item -LiteralPath $zipTmp -Force -ErrorAction SilentlyContinue
    }
    if (-not (Test-Path -LiteralPath (Join-Path $WorkDir 'main.py'))) { Fail "main.py missing from $WorkDir after unpacking." }
    Log "App files unpacked to $WorkDir" Green

    # 3. Python packages ------------------------------------------------------
    Step 3 'Python packages (first install downloads ~1 GB: torch, OpenCV, PyQt6)'
    [void](Invoke-Native $pyExe @('-m', 'pip', 'install', '--upgrade', 'pip', '--disable-pip-version-check', '-q'))
    $code = Invoke-Native $pyExe @('-m', 'pip', 'install', '--disable-pip-version-check',
                                   '-r', (Join-Path $WorkDir 'requirements.txt')) -Echo
    if ($code -ne 0) { Fail "pip install failed (exit code $code). Check your internet connection, then run the installer again." }
    Log 'Packages installed' Green

    # 4. Shortcuts --------------------------------------------------------------
    Step 4 'Shortcuts'
    $icon    = Join-Path $WorkDir 'AllWins.ico'
    $mainArg = '"' + (Join-Path $WorkDir 'main.py') + '"'

    New-Item -Path 'HKCU:\Software\AllWins' -Force | Out-Null
    Set-ItemProperty -Path 'HKCU:\Software\AllWins' -Name 'InstallDir' -Value $WorkDir
    Set-ItemProperty -Path 'HKCU:\Software\AllWins' -Name 'Python'     -Value $pyW

    $desktopLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'AllWins.lnk'
    New-Shortcut $desktopLnk $pyW $mainArg $WorkDir $icon
    Log "Desktop:    $desktopLnk" Green

    $smDir = Join-Path ([Environment]::GetFolderPath('Programs')) 'AllWins'
    New-Item -ItemType Directory -Force -Path $smDir | Out-Null
    New-Shortcut (Join-Path $smDir 'AllWins.lnk') $pyW $mainArg $WorkDir $icon
    Log "Start Menu: $smDir\AllWins.lnk" Green

    # 5. Auto-start + launch ---------------------------------------------------
    Step 5 'Finish'
    $startupLnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'AllWins.lnk'
    $wantAuto = $AutoStart -or (Ask 'Start AllWins automatically when Windows starts?' $false)
    if ($wantAuto) {
        New-Shortcut $startupLnk $pyW $mainArg $WorkDir $icon
        Log 'Auto-start: on' Green
    } else {
        Remove-Item -LiteralPath $startupLnk -Force -ErrorAction SilentlyContinue
        Log 'Auto-start: off'
    }

    Write-Host ''
    Write-Host '  ================================================' -ForegroundColor Green
    Write-Host '          AllWins installed successfully          ' -ForegroundColor Green
    Write-Host '  ================================================' -ForegroundColor Green
    Write-Host "  Log: $LogFile" -ForegroundColor DarkGray
    Write-Host ''

    if (-not $NoLaunch -and (Ask 'Launch AllWins now?' $true)) {
        Start-Process -FilePath $pyW -ArgumentList $mainArg -WorkingDirectory $WorkDir
        Log 'AllWins launched' Green
    }
}

$AppB64 = $null
# @@APP_B64@@  (build_installer.py replaces this line with the embedded app zip)

Install-AllWins $AppB64
