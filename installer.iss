[Setup]
AppId={{8F4E9A12-3B7C-4D9E-A123-567890ABCDEF}
AppName=SERAPHIM
AppVersion=3.8.0
AppPublisher=Seraphim
DefaultDirName={autopf}\SERAPHIM
DefaultGroupName=SERAPHIM
AllowNoIcons=yes
OutputDir=C:\Users\Серафим\SERAPHIM\release
OutputBaseFilename=SERAPHIM_Setup_v3.8.0
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
DisableDirPage=no
DisableProgramGroupPage=no
SetupIconFile=C:\Users\Серафим\SERAPHIM\SeraphimAPP.ico

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "C:\Users\Серафим\SERAPHIM\dist\*"; DestDir: "{app}"; Excludes: "config.json"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "C:\Users\Серафим\SERAPHIM\seraphim.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Users\Серафим\SERAPHIM\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SERAPHIM"; Filename: "{app}\SERAPHIM.exe"
Name: "{group}\Удалить SERAPHIM"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SERAPHIM"; Filename: "{app}\SERAPHIM.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SERAPHIM.exe"; Description: "{cm:LaunchProgram,SERAPHIM}"; Flags: nowait postinstall skipifsilent
