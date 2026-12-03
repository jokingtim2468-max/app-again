; Inno Setup 6 script for Greenhouse (Windows x64).
; Build with: ISCC /DMyAppVersion=0.7.0 installer\greenhouse.iss
; Output: installer\Output\greenhouse-setup.exe

#ifndef MyAppVersion
  #define MyAppVersion "0.7.0"
#endif

#define MyAppName "Greenhouse"
#define MyAppExeName "Greenhouse.exe"
; The name the app had up to 0.6.0 (ReMouse Harvest). Used only to clean up.
#define OldAppName "ReMouse Harvest"
#define OldInstallDir "ReMouseHarvest"
#define OldExeName "remouse-harvest.exe"

[Setup]
; Fixed GUID: keep it the same forever so the installer upgrades the existing
; install in place (the 0.6.0 install shares this AppId).
AppId={{C58F31DB-5836-471B-9AA3-A6B1C3594A79}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Greenhouse
DefaultDirName={localappdata}\Programs\{#MyAppName}
; Do not reuse the 0.6.0 folder (ReMouseHarvest) that this AppId remembers.
UsePreviousAppDir=no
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
OutputBaseFilename=greenhouse-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[InstallDelete]
; Shortcuts and the folder from ReMouse Harvest (0.6.0), so only Greenhouse is listed.
Type: filesandordirs; Name: "{userprograms}\{#OldAppName}"
Type: files; Name: "{userdesktop}\{#OldAppName}.lnk"
; The old install folder, with its old exe and old uninstaller.
Type: filesandordirs; Name: "{localappdata}\Programs\{#OldInstallDir}"

[Files]
Source: "..\target\x86_64-pc-windows-msvc\release\greenhouse.exe"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion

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

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  // A copy of ReMouse Harvest (0.6.0) may still be running from its old folder.
  // Stop it, so the old files can be removed and the new copy starts clean.
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM {#OldExeName} /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := '';
end;
