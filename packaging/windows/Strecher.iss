; Inno Setup 6 wizard installer for Strecher.
; Build with:  ISCC /DAppVersion=1.0.0 packaging\windows\Strecher.iss
; Requires target\release\Strecher.exe (from `cargo build --release`) to exist first.
; Paths below are relative to this .iss file.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; Keep this GUID stable: it is how upgrades (and the in-app updater) find the existing install.
AppId={{8F3C1E2A-5B7D-4C9E-A1F0-6D2B9E4C7A10}
AppName=Strecher
AppVersion={#AppVersion}
AppVerName=Strecher {#AppVersion}
AppPublisher=Strecher
DefaultDirName={localappdata}\Programs\Strecher
DefaultGroupName=Strecher
DisableProgramGroupPage=yes
; Per-user install: no admin rights, so the in-app updater can overwrite files silently.
PrivilegesRequired=lowest
OutputDir=..\..\dist-installer
OutputBaseFilename=Strecher-Setup
SetupIconFile=..\..\assets\icon.ico
UninstallDisplayIcon={app}\Strecher.exe
UninstallDisplayName=Strecher
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Close a running copy before replacing files (also used by /CLOSEAPPLICATIONS).
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\..\target\release\Strecher.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\assets\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Strecher"; Filename: "{app}\Strecher.exe"
Name: "{group}\Uninstall Strecher"; Filename: "{uninstallexe}"
; Desktop icon is always created (not an optional task).
Name: "{autodesktop}\Strecher"; Filename: "{app}\Strecher.exe"

[Run]
; Interactive install: offer to launch when the wizard finishes.
Filename: "{app}\Strecher.exe"; Description: "Launch Strecher"; Flags: postinstall nowait skipifsilent
; Silent install (used by the in-app updater with /VERYSILENT): relaunch the app.
Filename: "{app}\Strecher.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
; Stop a running copy (it may be hidden in the tray), then put back everything Strecher changed:
; resolution, gamma/brightness, color and vibrance, power plan and CPU settings, PC optimizations
; (one admin prompt if GPU scheduling was turned on) and start-with-Windows.
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM Strecher.exe"; Flags: runhidden; RunOnceId: "StopStrecher"
Filename: "{app}\Strecher.exe"; Parameters: "--restore-all"; Flags: runhidden waituntilterminated; RunOnceId: "RestoreAll"
