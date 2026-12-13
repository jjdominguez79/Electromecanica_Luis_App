param(
    [Parameter(Mandatory)][string]$Postgres,
    [Parameter(Mandatory)][string]$JavaRuntime,
    [Parameter(Mandatory)][string]$JackcessJar,
    [Parameter(Mandatory)][string]$Redist,
    [Parameter(Mandatory)][string]$Jdk,
    [string]$Flutter = 'flutter',
    [string]$Python = 'python',
    [string]$Iscc = 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe',
    [switch]$ClienteYaCompilado,
    [switch]$ApiYaCompilada
)

$ErrorActionPreference = 'Stop'
$Flutter = (Get-Command $Flutter -ErrorAction Stop).Source
$Python = (Get-Command $Python -ErrorAction Stop).Source
$Iscc = (Get-Command $Iscc -ErrorAction Stop).Source
$Postgres = (Resolve-Path -LiteralPath $Postgres).Path
$JavaRuntime = (Resolve-Path -LiteralPath $JavaRuntime).Path
$JackcessJar = (Resolve-Path -LiteralPath $JackcessJar).Path
$Redist = (Resolve-Path -LiteralPath $Redist).Path
$Jdk = (Resolve-Path -LiteralPath $Jdk).Path
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$front = Join-Path $repo 'frontend'
$cliente = Join-Path $front 'build\windows\x64\runner\Release'
$apiDist = Join-Path $repo 'build\nativo-api'
$api = Join-Path $apiDist 'taller-api'
$javaClasses = Join-Path $repo 'build\nativo-java'
$salida = Join-Path $repo 'dist\instalador-windows-nativo'
$version = [regex]::Match((Get-Content (Join-Path $front 'pubspec.yaml') -Raw), '(?m)^version:\s*(\d+\.\d+\.\d+)').Groups[1].Value
if (-not $version) { throw 'No se pudo leer la version del cliente.' }

$jarHash = 'E86B1983EBC998B578D835AA7D7C3A9021F3711BEA409418DDE2ECEEE4981197'
if ((Get-FileHash -LiteralPath $JackcessJar).Hash -ne $jarHash) { throw 'Utiliza el JAR Jackcess 5.1.3 verificado.' }
foreach ($componente in @(
    (Join-Path $Postgres 'bin\pg_ctl.exe'),
    (Join-Path $JavaRuntime 'bin\java.exe'),
    (Join-Path $Jdk 'bin\javac.exe'),
    (Join-Path $Redist 'msvcp140.dll'),
    (Join-Path $Redist 'vcruntime140.dll')
)) {
    if (-not (Test-Path -LiteralPath $componente -PathType Leaf)) { throw "Falta $componente" }
}

if (-not $ClienteYaCompilado) {
    Push-Location $front
    try {
        & $Flutter pub get --enforce-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'No se pudieron resolver las dependencias de Flutter.' }
        & $Flutter build windows --release --no-pub --dart-define=API_BASE_URL=http://127.0.0.1:8766
        if ($LASTEXITCODE -ne 0) { throw 'No se pudo compilar el cliente Windows.' }
    }
    finally { Pop-Location }
}
if (-not $ApiYaCompilada) {
    & $Python -m PyInstaller --noconfirm --distpath $apiDist --workpath (Join-Path $repo 'build\nativo-pyinstaller') (Join-Path $PSScriptRoot 'taller-api.spec')
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo compilar la API Windows.' }
}

[IO.Directory]::CreateDirectory($javaClasses) | Out-Null
& (Join-Path $Jdk 'bin\javac.exe') -encoding UTF-8 --release 21 -cp $JackcessJar -d $javaClasses (Join-Path $PSScriptRoot 'LectorAccess.java')
if ($LASTEXITCODE -ne 0) { throw 'No se pudo compilar el lector Access.' }

& $Iscc "/DTallerVersion=$version" "/DApi=$api" "/DCliente=$cliente" "/DPostgres=$Postgres" "/DJavaRuntime=$JavaRuntime" "/DJackcessJar=$JackcessJar" "/DJavaClasses=$javaClasses" "/DRedist=$Redist" "/DSalida=$salida" (Join-Path $PSScriptRoot 'instalador-nativo.iss')
if ($LASTEXITCODE -ne 0) { throw 'No se pudo generar el instalador Windows nativo.' }
Write-Host (Join-Path $salida "Electromecanica-Luis-Local-Setup-$version-x64.exe")
