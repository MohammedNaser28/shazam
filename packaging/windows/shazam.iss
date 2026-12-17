#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8F6A51C3-4E2B-4D7A-9B18-2D4C9A1E307B}
AppName=Shazam
AppVersion={#AppVersion}
AppPublisher=Shazam Team
DefaultDirName={autopf}\Shazam
DefaultGroupName=Shazam
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=Shazam-Setup-win64
SetupIconFile=..\shazam.ico
UninstallDisplayIcon={app}\Shazam.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\Shazam\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Shazam"; Filename: "{app}\Shazam.exe"
Name: "{group}\{cm:UninstallProgram,Shazam}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Shazam"; Filename: "{app}\Shazam.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Shazam.exe"; Description: "{cm:LaunchProgram,Shazam}"; Flags: nowait postinstall skipifsilent
