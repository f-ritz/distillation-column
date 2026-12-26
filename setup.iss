#define MyAppName "Distillation Column Designer"
#define MyAppVersion "2.0.1"
#define MyAppExeName "ColumnDesigner.exe"

[Setup]
AppId={{AD8D1229-CB0E-4D1B-98C1-8DD01B297E65}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Fritz Wolfram
VersionInfoCompany=Fritz Wolfram
VersionInfoVersion=2.0.1.0
VersionInfoProductName=Distillation Column Designer
VersionInfoProductVersion=2.0.1
AppPublisherURL=https://github.com/f-ritz/distillation-column
AppSupportURL=https://github.com/f-ritz/distillation-column/issues
DefaultDirName={localappdata}\Programs\Distillation Column Designer
DefaultGroupName=Distillation Column Designer
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=output
OutputBaseFilename=Column-Designer-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=column.ico
UninstallDisplayIcon={app}\{#MyAppExeName}

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\ColumnDesigner\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

Source: "BENCHMARKS.md"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\Distillation Column Designer"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Distillation Column Designer"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Distillation Column Designer"; Flags: nowait postinstall skipifsilent
