; Inno Setup script for the Windows installer (built automatically by .github/workflows/build-desktop.yml)
#define AppName "Manuscript Editor"
#ifndef AppVersion
  #define AppVersion "0"
#endif
[Setup]
AppId={{6DEB3927-A940-5E01-8FD4-E2B89E0C3195}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Mira Gold's Writing Forge
AppPublisherURL=https://miragoldswritingforge.com
AppSupportURL=https://github.com/miragoldwrites/manuscript-editor
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\installer
OutputBaseFilename=ManuscriptEditor-windows-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppName}.exe
LicenseFile=..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "Open {#AppName} now"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#AppName}.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent
