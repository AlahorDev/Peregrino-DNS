; Instalador do Peregrino DNS (Inno Setup 6)
#define AppName "Peregrino DNS"
#ifndef AppVersion
  #define AppVersion "2.9"
#endif
#define AppExe "Peregrino DNS.exe"

[Setup]
AppId={{2C15F151-EC69-4CFA-848D-61D7486155B9}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Alahor Lab
AppPublisherURL=https://youtube.com/@AlahorLab
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir=..\instalador
OutputBaseFilename=Peregrino-DNS-Instalador-{#AppVersion}
SetupIconFile=..\src\icone.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
Name: "startup"; Description: "Abrir com o Windows (fica na bandeja)"; GroupDescription: "Opções:"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Desinstalar {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{autostartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir o Peregrino DNS agora"; Flags: nowait postinstall skipifsilent shellexec
; atualização automática (instalação silenciosa): reabre o programa sozinho no fim
Filename: "{app}\{#AppExe}"; Flags: nowait shellexec; Check: WizardSilent

[UninstallRun]
Filename: "taskkill"; Parameters: "/IM ""{#AppExe}"" /F"; Flags: runhidden; RunOnceId: "FecharPeregrino"

[Code]
// Na atualização automática, o instalador é aberto pelo Peregrino antigo e herda dele
// umas marcas internas do PyInstaller. Sem isto, o Peregrino novo, aberto no fim da
// instalação, herdava as marcas e mostrava "Security validation failure: invalid
// originating onefile parent process (PID not found)". Vale também para quem atualiza
// a partir de uma versão antiga, que ainda não limpa as marcas sozinha.
function SetEnvironmentVariable(lpName: String; lpValue: String): Boolean;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function InitializeSetup(): Boolean;
begin
  SetEnvironmentVariable('PYINSTALLER_RESET_ENVIRONMENT', '1');
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Exec('taskkill.exe', '/IM "{#AppExe}" /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(600);
  Result := '';
end;
