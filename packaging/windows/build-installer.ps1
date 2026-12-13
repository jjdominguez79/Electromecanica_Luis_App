param(
    [string]$Flutter = 'flutter',
    [string]$Iscc = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    [switch]$ClienteYaCompilado
)

$ErrorActionPreference = 'Stop'
$Flutter = (Get-Command $Flutter -ErrorAction Stop).Source
$Iscc = (Get-Command $Iscc -ErrorAction Stop).Source
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$front = Join-Path $repo 'frontend'
$cliente = Join-Path $front 'build\windows\x64\runner\Release'
$carga = Join-Path $repo 'build\instalador-windows'
$salida = Join-Path $repo 'dist\instalador-windows'
$version = [regex]::Match(
    (Get-Content -LiteralPath (Join-Path $front 'pubspec.yaml') -Raw),
    '(?m)^version:\s*(\d+\.\d+\.\d+)'
).Groups[1].Value
if (-not $version) { throw 'No se pudo leer la version de Flutter en pubspec.yaml.' }

if (-not $ClienteYaCompilado) {
    Push-Location $front
    try {
        & $Flutter pub get --enforce-lockfile
        if ($LASTEXITCODE -ne 0) { throw 'No se pudieron resolver las dependencias de Flutter.' }
        & $Flutter build windows --release --no-pub --dart-define=API_BASE_URL=http://127.0.0.1:8765
        if ($LASTEXITCODE -ne 0) { throw 'Fallo la compilacion del cliente Windows.' }
    }
    finally { Pop-Location }
}
if (-not (Test-Path -LiteralPath (Join-Path $cliente 'taller_app.exe'))) {
    throw 'Falta el ejecutable de Windows compilado para el puerto 8765.'
}

[IO.Directory]::CreateDirectory($carga) | Out-Null
[IO.Directory]::CreateDirectory($salida) | Out-Null
$contexto = @('--context', 'desktop-linux')
$iid = Join-Path $carga 'api.iid'
& docker @contexto build --platform linux/amd64 --iidfile $iid (Join-Path $repo 'backend')
if ($LASTEXITCODE -ne 0) { throw 'No se pudo construir la imagen de la API.' }
$hash = (Get-Content -LiteralPath $iid -Raw).Trim()
$imagen = 'electromecanica-luis-api:' + $hash.Substring(7, 16)
& docker @contexto image tag $hash $imagen
if ($LASTEXITCODE -ne 0) { throw 'No se pudo identificar la imagen de la API.' }

& docker @contexto pull --platform linux/amd64 postgres:16
if ($LASTEXITCODE -ne 0) { throw 'No se pudo preparar la imagen de PostgreSQL.' }
& docker @contexto image save --platform linux/amd64 -o (Join-Path $carga 'imagenes.tar') $imagen postgres:16
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el archivo con ambas imagenes.' }
[IO.File]::WriteAllText((Join-Path $carga 'api-image.txt'), $imagen)

& $Iscc "/DTallerVersion=$version" "/DCarga=$carga" "/DCliente=$cliente" "/DSalida=$salida" (Join-Path $PSScriptRoot 'instalador.iss')
if ($LASTEXITCODE -ne 0) { throw 'Fallo la compilacion del instalador.' }
Write-Host (Join-Path $salida "Electromecanica-Luis-Setup-$version-x64.exe")
