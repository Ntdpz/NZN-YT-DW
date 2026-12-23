#define AppVersion "3.2.3"
#ifndef ReleaseDirectory
  #define ReleaseDirectory "..\..\dist\release"
#endif

[Setup]
AppId={{8E82FAF1-557E-4875-9853-47B7C33F120B}
AppName=NZN-YT-DW
AppVerName=NZN-YT-DW
AppVersion={#AppVersion}
UninstallDisplayName=NZN-YT-DW
AppPublisher=Up-Skill
AppPublisherURL=https://github.com/Ntdpz/NZN-YT-DW
DefaultDirName={localappdata}\Programs\YT-DW
DefaultGroupName=YT-DW
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#ReleaseDirectory}
OutputBaseFilename=YT-DW-Setup-x64
SetupIconFile=..\..\assets\ui\app.ico
UninstallDisplayIcon={app}\YT-DW.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#AppVersion}
VersionInfoDescription=NZN-YT-DW Installer

[Languages]
Name: "thai"; MessagesFile: "compiler:Languages\Thai.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopShortcut}"; Flags: unchecked

[CustomMessages]
thai.DesktopShortcut=สร้างทางลัดบนเดสก์ท็อป
english.DesktopShortcut=Create a desktop shortcut
thai.OpenApp=เปิด NZN-YT-DW
english.OpenApp=Open NZN-YT-DW

[Files]
Source: "..\..\dist\YT-DW\YT-DW.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\dist\YT-DW\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\dist\YT-DW\tools\*"; DestDir: "{app}\tools"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\THIRD_PARTY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion

[Icons]
Name: "{group}\NZN-YT-DW"; Filename: "{app}\YT-DW.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\NZN-YT-DW"; Filename: "{app}\YT-DW.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\YT-DW.exe"; Description: "{cm:OpenApp}"; Flags: nowait postinstall skipifsilent
