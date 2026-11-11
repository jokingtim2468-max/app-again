; Inno Setup script - builds CalloutMasterSetup.exe (the Windows install wizard).
; Per-user install (no admin prompt) so silent auto-updates can replace the app.
;   CalloutMaster.exe            native window (Rust)
;   engine\callout-engine.exe    monitor engine
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6C1D7E0B-5A0B-4F53-9C55-3B1B6E0F7A21}
AppName=Callout Master
AppVersion={#AppVersion}
AppPublisher=Callout Master
DefaultDirName={localappdata}\Programs\CalloutMaster
DefaultGroupName=Callout Master
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=CalloutMasterSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
UninstallDisplayIcon={app}\CalloutMaster.exe
SetupIconFile=..\shell\icons\app.ico

[Tasks]
Name: "startup"; Description: "Start Callout Master when I sign in to Windows (paper trading and alerts only run while the app is open)"

[InstallDelete]
; Engine files change between versions; clear the old ones before copying.
Type: filesandordirs; Name: "{app}\engine"
Type: filesandordirs; Name: "{app}\extension"

[Files]
Source: "..\shell\target\release\CalloutMaster.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\shell\icons\app.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\callout-engine\*"; DestDir: "{app}\engine"; Flags: ignoreversion recursesubdirs createallsubdirs
; Chrome extension, loaded unpacked from this folder; updates arrive with each app update.
Source: "..\extension\*"; DestDir: "{app}\extension"; Excludes: "tests\*,package.json"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{group}\Callout Master"; Filename: "{app}\CalloutMaster.exe"; IconFilename: "{app}\app.ico"
Name: "{group}\Chrome extension folder"; Filename: "{app}\extension"
Name: "{userdesktop}\Callout Master"; Filename: "{app}\CalloutMaster.exe"; IconFilename: "{app}\app.ico"
Name: "{userstartup}\Callout Master"; Filename: "{app}\CalloutMaster.exe"; IconFilename: "{app}\app.ico"; Tasks: startup

[Run]
; Opens the app as soon as installing finishes (no checkbox). Silent updates follow /RELAUNCH.
Filename: "{app}\CalloutMaster.exe"; Flags: nowait; Check: ShouldLaunch

[Code]
{ Wizard install: launch. Silent update on open (/RELAUNCH=1): start the app again.
  Silent update on close (/RELAUNCH=0): install only. }
function ShouldLaunch: Boolean;
begin
  Result := (not WizardSilent) or (ExpandConstant('{param:RELAUNCH|0}') = '1');
end;
