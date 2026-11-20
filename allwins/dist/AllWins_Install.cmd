<# :
@echo off
title AllWins Installer
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([scriptblock]::Create([IO.File]::ReadAllText('%~f0'))) %*"
exit /b %errorlevel%
#>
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
$AppB64 = @'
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
IVB63ZNvZwIAAPYEAAARAAAAAAAAAAAAAACkAQAAAABhbGx3aW5zL2NvbmZpZy5weVBLAQIUAxQAAAAIAAAAIVAAAAAAAgAAAAAAAAAdAAAAAAAAAAAAAACk
AZYCAABhbGx3aW5zL2RldGVjdGlvbi9fX2luaXRfXy5weVBLAQIUAxQAAAAIAAAAIVD4Zi0PMQ8AAH0rAAAdAAAAAAAAAAAAAACkAdMCAABhbGx3aW5zL2Rl
dGVjdGlvbi9kZXRlY3Rvci5weVBLAQIUAxQAAAAIAAAAIVBCS0xp6AQAADUNAAAjAAAAAAAAAAAAAACkAT8SAABhbGx3aW5zL2RldGVjdGlvbi9uYW1ldGFn
X2ZpbHRlci5weVBLAQIUAxQAAAAIAAAAIVBLyE6dAQQAADsJAAAjAAAAAAAAAAAAAACkAWgXAABhbGx3aW5zL2RldGVjdGlvbi9zY3JlZW5fY2FwdHVyZS5w
eVBLAQIUAxQAAAAIAAAAIVCl+fIIRAQAALkKAAAkAAAAAAAAAAAAAACkAaobAABhbGx3aW5zL2RldGVjdGlvbi90YXJnZXRfc2VsZWN0b3IucHlQSwECFAMU
AAAACAAAACFQ2nfenX4OAAC6LgAADwAAAAAAAAAAAAAApAEwIAAAYWxsd2lucy9tYWluLnB5UEsBAhQDFAAAAAgAAAAhUAAAAAACAAAAAAAAABkAAAAAAAAA
AAAAAKQB2y4AAGFsbHdpbnMvbW91c2UvX19pbml0X18ucHlQSwECFAMUAAAACAAAACFQH7ZNi+YFAABjEAAAGgAAAAAAAAAAAAAApAEULwAAYWxsd2lucy9t
b3VzZS9odW1hbml6ZXIucHlQSwECFAMUAAAACAAAACFQfIzsrmkFAAAvEwAAHQAAAAAAAAAAAAAApAEyNQAAYWxsd2lucy9tb3VzZS9rZXlfbGlzdGVuZXIu
cHlQSwECFAMUAAAACAAAACFQeM269IICAACxBQAAHwAAAAAAAAAAAAAApAHWOgAAYWxsd2lucy9tb3VzZS9sb2dpdGVjaF9tb3VzZS5weVBLAQIUAxQAAAAI
AAAAIVAAAAAAAgAAAAAAAAAbAAAAAAAAAAAAAACkAZU9AABhbGx3aW5zL292ZXJsYXkvX19pbml0X18ucHlQSwECFAMUAAAACAAAACFQMWVJayQTAAC5SgAA
FwAAAAAAAAAAAAAApAHQPQAAYWxsd2lucy9vdmVybGF5L21lbnUucHlQSwECFAMUAAAACAAAACFQ7g/DjPcDAABYCQAAGQAAAAAAAAAAAAAApAEpUQAAYWxs
d2lucy9ydW5fbGludXhfdGVzdC5weVBLAQIUAxQAAAAIAAAAIVBLFaewMAEAALgBAAAYAAAAAAAAAAAAAACkAVdVAABhbGx3aW5zL3JlcXVpcmVtZW50cy50
eHRQSwECFAMUAAAACAAAACFQ9G1CS+gAAADsAAAAEwAAAAAAAAAAAAAApAG9VgAAYWxsd2lucy9BbGxXaW5zLmljb1BLBQYAAAAAEAAQAIkEAADWVwAAAAA=
'@

Install-AllWins $AppB64
