; Inno Setup 6 script for Greenhouse Admin (Windows x64).
; Build with: ISCC /DMyAppVersion=0.1.0 admin\installer\greenhouse-admin.iss
; Output: admin\installer\Output\greenhouse-admin-setup.exe

#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif

#define MyAppName "Greenhouse Admin"
#define MyAppExeName "greenhouse-admin.exe"

[Setup]
; Fixed GUID: keep it the same forever so upgrades replace the old install.
AppId={{6F1C2B7E-3D4A-4E8B-9C51-2A7D9E0B4F63}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Greenhouse
DefaultDirName={localappdata}\Programs\Greenhouse Admin
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\assets\icon-admin.ico
OutputDir=Output
OutputBaseFilename=greenhouse-admin-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\target\x86_64-pc-windows-msvc\release\greenhouse-admin.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
; Desktop icon is always created (no task checkbox).
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"

[Run]
; Interactive install: offer to launch when the wizard finishes.
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
; Silent install (auto-update): relaunch the app by itself.
Filename: "{app}\{#MyAppExeName}"; Flags: nowait; Check: WizardSilent
