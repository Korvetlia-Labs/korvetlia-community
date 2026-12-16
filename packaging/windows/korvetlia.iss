; Inno Setup — instalador Windows do Korvetlia Community (buildado no workflow platforms.yml)
; O workflow injeta a versão via /DAppVersion.
#ifndef AppVersion
  #define AppVersion "0.2.0"
#endif
#ifndef ArchAllowed
  #define ArchAllowed "x64compatible"
#endif
#define AppName "Korvetlia Community"
#define AppExe "korvetlia-community.exe"

[Setup]
AppId={{8F4C2A10-5E6D-4B3A-9C2E-1A2B3C4D5E6F}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Korvetlia Community contributors
DefaultDirName={autopf}\Korvetlia Community
DefaultGroupName=Korvetlia Community
DisableProgramGroupPage=yes
LicenseFile=LICENSE
OutputDir=dist\installer
OutputBaseFilename=korvetlia-community-{#AppVersion}-windows-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed={#ArchAllowed}
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "portuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Ícones:"; Flags: unchecked

[Files]
Source: "dist\appdir\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Korvetlia Community"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\Korvetlia Community"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir o Korvetlia Community"; Flags: nowait postinstall skipifsilent
