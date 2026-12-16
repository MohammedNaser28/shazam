#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8F6A51C3-4E2B-4D7A-9B18-2D4C9A1E307B}
AppName=Sonar ID
AppVersion={#AppVersion}
AppPublisher=Sonar ID Team
DefaultDirName={autopf}\Sonar ID
DefaultGroupName=Sonar ID
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=SonarID-Setup-win64
SetupIconFile=..\sonar_id.ico
UninstallDisplayIcon={app}\SonarID.exe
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
Source: "..\..\dist\SonarID\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Sonar ID"; Filename: "{app}\SonarID.exe"
Name: "{group}\{cm:UninstallProgram,Sonar ID}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Sonar ID"; Filename: "{app}\SonarID.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SonarID.exe"; Description: "{cm:LaunchProgram,Sonar ID}"; Flags: nowait postinstall skipifsilent
