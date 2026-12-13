[Setup]
AppId={{E4EC5402-62B8-40F0-B889-CDB2944A36C8}
AppName=Electromecánica Luis
AppVersion={#TallerVersion}
AppPublisher=Asesoría Gestinem SL
DefaultDirName={localappdata}\Programs\ElectromecanicaLuis
DefaultGroupName=Electromecánica Luis
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\cliente\taller_app.exe
OutputDir={#Salida}
OutputBaseFilename=Electromecanica-Luis-Setup-{#TallerVersion}-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "abrir-taller.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "crear-config.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "compose.yml"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Carga}\api-image.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Carga}\imagenes.tar"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Cliente}\*"; DestDir: "{app}\cliente"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Electromecánica Luis"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\cliente\taller_app.exe"
Name: "{group}\Detener servicios del taller"; Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller.ps1"" -Detener"; WorkingDir: "{app}"

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller.ps1"""; WorkingDir: "{app}"; Description: "Abrir Electromecánica Luis y configurar el taller"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy RemoteSigned -File ""{app}\abrir-taller.ps1"" -Detener"; WorkingDir: "{app}"; Flags: runhidden; RunOnceId: "DetenerServicios"
