; Inno Setup 6 script for ReMouse Harvest (Windows x64).
; Build with: ISCC /DMyAppVersion=0.1.0 installer\remouse-harvest.iss
; Output: installer\Output\ReMouseHarvest-Setup.exe

#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif

#define MyAppName "ReMouse Harvest"
#define MyAppExeName "remouse-harvest.exe"

[Setup]
; Fixed GUID: keep it the same forever so upgrades replace the old install.
AppId={{C58F31DB-5836-471B-9AA3-A6B1C3594A79}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=ReMouse
DefaultDirName={localappdata}\Programs\ReMouseHarvest
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\assets\icon.ico
OutputDir=Output
OutputBaseFilename=ReMouseHarvest-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\target\x86_64-pc-windows-msvc\release\remouse-harvest.exe"; DestDir: "{app}"; Flags: ignoreversion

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
