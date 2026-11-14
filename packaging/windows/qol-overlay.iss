; Inno Setup 6 script for QOL Overlay.
; Build from the repo root with:
;   set APP_VERSION=0.1.0
;   iscc packaging\windows\qol-overlay.iss
; The output lands in dist\QOL-Overlay-Setup.exe.

#define MyAppName "QOL Overlay"
#define MyAppExeName "qol-overlay.exe"
#define MyAppPublisher "QOL Overlay"
#define MyAppURL "https://github.com"

#define MyAppVersion GetEnv("APP_VERSION")
#if MyAppVersion == ""
  #undef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif

[Setup]
; Fixed GUID: never change it, or upgrades will install side by side.
AppId={{73657940-CE08-4C94-B7B7-530578CBFA7C}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
; Per-user install (like Discord/Spotify): no admin, no UAC on auto-updates, and the app never
; runs elevated (an elevated app can't launch git/cargo from the user profile: Windows error 448).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=QOL-Overlay-Setup
SetupIconFile=..\..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
CloseApplicationsFilter={#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
; Checked by default: no "unchecked" flag.
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "..\..\target\release\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; No skipifsilent: the app also relaunches after silent auto-update installs.
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall runasoriginaluser
