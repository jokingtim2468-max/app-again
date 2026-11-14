; Inno Setup 6 wizard installer for StretchRes.
; Build with:  ISCC /DAppVersion=1.0.0 packaging\windows\StretchRes.iss
; Requires dist\StretchRes\ (PyInstaller onedir output) to exist first.
; Paths below are relative to this .iss file.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; Keep this GUID stable: it is how upgrades (and the in-app updater) find the existing install.
AppId={{8F3C1E2A-5B7D-4C9E-A1F0-6D2B9E4C7A10}
AppName=StretchRes
AppVersion={#AppVersion}
AppVerName=StretchRes {#AppVersion}
AppPublisher=StretchRes
DefaultDirName={localappdata}\Programs\StretchRes
DefaultGroupName=StretchRes
DisableProgramGroupPage=yes
; Per-user install: no admin rights, so the in-app updater can overwrite files silently.
PrivilegesRequired=lowest
OutputDir=..\..\dist-installer
OutputBaseFilename=StretchRes-Setup
SetupIconFile=..\..\assets\icon.ico
UninstallDisplayIcon={app}\StretchRes.exe
UninstallDisplayName=StretchRes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Close a running copy before replacing files (also used by /CLOSEAPPLICATIONS).
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\..\dist\StretchRes\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\StretchRes"; Filename: "{app}\StretchRes.exe"
Name: "{group}\Uninstall StretchRes"; Filename: "{uninstallexe}"
; Desktop icon is always created (not an optional task).
Name: "{autodesktop}\StretchRes"; Filename: "{app}\StretchRes.exe"

[Run]
; Interactive install: offer to launch when the wizard finishes.
Filename: "{app}\StretchRes.exe"; Description: "Launch StretchRes"; Flags: postinstall nowait skipifsilent
; Silent install (used by the in-app updater with /VERYSILENT): relaunch the app.
Filename: "{app}\StretchRes.exe"; Flags: nowait; Check: WizardSilent
