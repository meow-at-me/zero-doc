[Setup]
AppId=zero-doc
AppName=zero-doc
AppVersion={#AppVersion}
AppVerName=zero-doc {#AppVersion}
VersionInfoVersion={#AppVersion}.0
AppPublisher=zero-doc
AppSupportURL=https://github.com/meow-at-me/zero-doc
AppMutex=ZeroDoc-Desktop-54CC6F94
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DefaultDirName={localappdata}\Programs\zero-doc
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
UninstallDisplayIcon={app}\zero-doc.exe
SetupIconFile={#Stage}\zero-doc.ico
OutputDir={#Destination}
OutputBaseFilename=zero-doc-{#AppVersion}-windows-x64-setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=no

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Stage}\app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{userprograms}\zero-doc"; Filename: "{app}\zero-doc.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\zero-doc"; Filename: "{app}\zero-doc.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\zero-doc.exe"; Description: "{cm:LaunchProgram,zero-doc}"; Flags: nowait postinstall skipifsilent
