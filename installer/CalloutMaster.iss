; Inno Setup script - builds CalloutMasterSetup.exe (the Windows install wizard).
; Per-user install (no admin prompt) so silent auto-updates can replace the app.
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

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "startup"; Description: "Start Callout Master when I sign in to Windows"; Flags: unchecked

[Files]
Source: "..\dist\CalloutMaster.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Callout Master"; Filename: "{app}\CalloutMaster.exe"
Name: "{group}\Callout track record"; Filename: "{cmd}"; Parameters: "/k ""{app}\CalloutMaster.exe"" stats"
Name: "{group}\Edit settings"; Filename: "notepad.exe"; Parameters: """{userappdata}\CalloutMaster\config.json"""
Name: "{userdesktop}\Callout Master"; Filename: "{app}\CalloutMaster.exe"; Tasks: desktopicon
Name: "{userstartup}\Callout Master"; Filename: "{app}\CalloutMaster.exe"; Tasks: startup

[Run]
; No skipifsilent: after a silent auto-update the monitor starts again by itself.
Filename: "{app}\CalloutMaster.exe"; Description: "Launch Callout Master"; Flags: nowait postinstall
