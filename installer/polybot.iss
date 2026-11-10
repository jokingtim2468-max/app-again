; Per-user install: no admin prompt, so the app can update itself silently.
#ifndef AppVer
  #define AppVer "0.0.0"
#endif
[Setup]
AppId={{6B1F0C0E-6C0B-4B7E-9E55-5A1B7C0D9A41}
AppName=Polybot
AppVersion={#AppVer}
AppPublisher=Polybot
DefaultDirName={localappdata}\Programs\Polybot
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=Polybot-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
UninstallDisplayIcon={app}\Polybot.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"

[Files]
Source: "..\shell\target\release\polybot.exe"; DestDir: "{app}"; DestName: "Polybot.exe"; Flags: ignoreversion
Source: "..\dist\PolybotBackend\*"; DestDir: "{app}\backend"; Flags: recursesubdirs ignoreversion

[InstallDelete]
; leftovers from 0.1.x, where the Python build sat directly in the app folder
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Polybot"; Filename: "{app}\Polybot.exe"
Name: "{autodesktop}\Polybot"; Filename: "{app}\Polybot.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Polybot.exe"; Description: "Open Polybot"; Flags: nowait postinstall; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|1}') = '1';
end;
