; GaitForge Windows installer (Inno Setup 6). Per-user, no admin, so the auto-updater can overwrite it.
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
[Setup]
AppId={{7C3E9A51-4B2D-4F8E-9A6C-1D5B2E8F0A47}
AppName=GaitForge
AppVersion={#AppVersion}
AppPublisher=GaitForge
DefaultDirName={localappdata}\Programs\GaitForge
DefaultGroupName=GaitForge
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=GaitForge-Setup-windows
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\gaitforge.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Files]
Source: "..\target\release\gaitforge.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\GaitForge"; Filename: "{app}\gaitforge.exe"
Name: "{group}\Uninstall GaitForge"; Filename: "{uninstallexe}"
Name: "{userdesktop}\GaitForge"; Filename: "{app}\gaitforge.exe"

[Run]
Filename: "{app}\gaitforge.exe"; Description: "Launch GaitForge"; Flags: nowait postinstall skipifsilent
; Relaunch after a silent (auto-update) install.
Filename: "{app}\gaitforge.exe"; Flags: nowait; Check: WizardSilent
