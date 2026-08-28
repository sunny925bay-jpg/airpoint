; installer.iss — Inno Setup script for AirPoint
; Requires Inno Setup 6+: https://jrsoftware.org/isinfo.php
; Run AFTER build.ps1 has produced dist\AirPoint\

#define AppName      "AirPoint"
#define AppVersion   "0.1.0"
#define AppPublisher "AirPoint"
#define AppExe       "AirPoint.exe"
#define SourceDir    "dist\AirPoint"

[Setup]
AppId={{6B3A8F2C-4E1D-4A7B-9C0E-1F2D3E4A5B6C}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
OutputDir=dist
OutputBaseFilename=AirPoint-{#AppVersion}-Setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
; Allow non-admin install into user's Programs folder
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\{#AppExe}
; Prevent launching two instances of the installer
AppMutex=AirPointInstaller

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: startup;  Description: "Start AirPoint automatically when Windows starts"; GroupDescription: "Startup:"; Flags: unchecked
Name: desktop;  Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}";         Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{commondesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktop
Name: "{userstartup}\{#AppName}";   Filename: "{app}\{#AppExe}"; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Kill running instance before uninstall
Filename: "taskkill.exe"; Parameters: "/f /im {#AppExe}"; Flags: runhidden skipifdoesntexist
