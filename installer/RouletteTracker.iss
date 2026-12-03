#define AppVer GetEnv("APP_VERSION")
[Setup]
AppId={{6F1B2C3D-8E4A-4B7F-9C21-5D3E7A9B0C11}
AppName=Roulette Tracker
AppVersion={#AppVer}
AppPublisher=Roulette Tracker
DefaultDirName={localappdata}\Programs\RouletteTracker
DefaultGroupName=Roulette Tracker
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=RouletteTracker-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\RouletteTracker.exe
CloseApplications=yes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\target\release\roulette-tracker.exe"; DestDir: "{app}"; DestName: "RouletteTracker.exe"; Flags: ignoreversion
Source: "..\target\release\rr-extract.exe"; DestDir: "{app}"; DestName: "RouletteExtractor.exe"; Flags: ignoreversion

[Icons]
Name: "{group}\Roulette Tracker"; Filename: "{app}\RouletteTracker.exe"
Name: "{group}\Roulette Number Extractor"; Filename: "{app}\RouletteExtractor.exe"
Name: "{group}\Uninstall Roulette Tracker"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Roulette Tracker"; Filename: "{app}\RouletteTracker.exe"

[Run]
Filename: "{app}\RouletteTracker.exe"; Description: "Launch Roulette Tracker"; Flags: nowait postinstall skipifsilent
Filename: "{app}\RouletteTracker.exe"; Flags: nowait; Check: WizardSilent
