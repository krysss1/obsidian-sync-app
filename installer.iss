[Setup]
AppName=Obsidian Git Sync
AppVersion=1.0
DefaultDirName={localappdata}\Programs\Obsidian Git Sync
DefaultGroupName=Obsidian Git Sync
PrivilegesRequired=lowest
OutputDir=output
OutputBaseFilename=ObsidianSync-Setup-Windows
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupIconFile=build_icons\icon.ico
UninstallDisplayIcon={app}\ObsidianSync.exe

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительно:"

[Files]
Source: "dist\ObsidianSync\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Obsidian Git Sync"; Filename: "{app}\ObsidianSync.exe"
Name: "{autodesktop}\Obsidian Git Sync"; Filename: "{app}\ObsidianSync.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ObsidianSync.exe"; Description: "Запустить Obsidian Git Sync"; Flags: nowait postinstall skipifsilent
