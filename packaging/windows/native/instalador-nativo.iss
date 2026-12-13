[Setup]
AppId={{32AC4561-78F2-4127-A5FD-780EDFB10173}
AppName=Electromecánica Luis (local)
AppVersion={#TallerVersion}
AppPublisher=Asesoría Gestinem SL
DefaultDirName={localappdata}\Programs\ElectromecanicaLuisNativo
DefaultGroupName=Electromecánica Luis (local)
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\cliente\taller_app.exe
OutputDir={#Salida}
OutputBaseFilename=Electromecanica-Luis-Local-Setup-{#TallerVersion}-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "abrir-taller-local.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\crear-config.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "inicializar.sql"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Api}\*"; DestDir: "{app}\backend"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Cliente}\*"; DestDir: "{app}\cliente"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Postgres}\bin\*"; DestDir: "{app}\postgres\bin"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Postgres}\lib\*"; DestDir: "{app}\postgres\lib"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Postgres}\share\*"; DestDir: "{app}\postgres\share"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Postgres}\server_license.txt"; DestDir: "{app}\postgres"; Flags: ignoreversion
Source: "{#Postgres}\commandlinetools_3rd_party_licenses.txt"; DestDir: "{app}\postgres"; Flags: ignoreversion
Source: "{#JavaRuntime}\*"; DestDir: "{app}\access\java"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#JackcessJar}"; DestDir: "{app}\access"; DestName: "jackcess.jar"; Flags: ignoreversion
Source: "{#JavaClasses}\LectorAccess.class"; DestDir: "{app}\access"; Flags: ignoreversion
Source: "{#Redist}\*.dll"; DestDir: "{app}\cliente"; Flags: ignoreversion
Source: "{#Redist}\*.dll"; DestDir: "{app}\postgres\bin"; Flags: ignoreversion

[Icons]
Name: "{group}\Electromecánica Luis (local)"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller-local.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\cliente\taller_app.exe"
Name: "{group}\Detener servicios locales"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller-local.ps1"" -Detener"; WorkingDir: "{app}"

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller-local.ps1"""; WorkingDir: "{app}"; Description: "Abrir Electromecánica Luis y configurar el taller"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller-local.ps1"" -Detener"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "DetenerServiciosLocales"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Launcher: String;
  ExitCode: Integer;
begin
  Result := '';
  Launcher := ExpandConstant('{app}\abrir-taller-local.ps1');
  if FileExists(Launcher) then
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy RemoteSigned -File "' + Launcher + '" -Detener',
      ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, ExitCode) or (ExitCode <> 0) then
      Result := 'No se pudieron detener los servicios locales para actualizar. Cierre la aplicación y vuelva a intentarlo.';
end;
