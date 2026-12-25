[Setup]
AppName=B-Roll Studio
AppVersion={#Version}
DefaultDirName={localappdata}\Programs\B-Roll Studio
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir=..
OutputDir=Output
OutputBaseFilename=B-Roll-Studio-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\B-Roll-Studio.exe

[Files]
Source: "dist\B-Roll-Studio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\B-Roll Studio"; Filename: "{app}\B-Roll-Studio.exe"
Name: "{autodesktop}\B-Roll Studio"; Filename: "{app}\B-Roll-Studio.exe"

[Run]
Filename: "{app}\B-Roll-Studio.exe"; Description: "Mở B-Roll Studio"; Flags: nowait postinstall skipifsilent
Filename: "{app}\B-Roll-Studio.exe"; Flags: nowait; Check: WizardSilent
