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
DisableReadyPage=yes
DisableFinishedPage=yes
CloseApplications=force
UninstallDisplayIcon={app}\Polybot.exe
SetupIconFile=..\assets\polybot.ico

[Files]
Source: "..\shell\target\release\polybot.exe"; DestDir: "{app}"; DestName: "Polybot.exe"; Flags: ignoreversion
Source: "..\dist\PolybotBackend\*"; DestDir: "{app}\backend"; Flags: recursesubdirs ignoreversion

[InstallDelete]
; leftovers from 0.1.x, where the Python build sat directly in the app folder
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Polybot"; Filename: "{app}\Polybot.exe"
Name: "{autodesktop}\Polybot"; Filename: "{app}\Polybot.exe"; IconFilename: "{app}\Polybot.exe"

[Run]
; launches by itself as the wizard finishes (and after silent self-updates opened from the app)
Filename: "{app}\Polybot.exe"; Flags: nowait; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := ExpandConstant('{param:relaunch|1}') = '1';
end;
