param([switch]$Detener, [switch]$SoloBackend)

$ErrorActionPreference = 'Stop'
$datos = Join-Path $env:LOCALAPPDATA 'ElectromecanicaLuis\Datos'
$config = Join-Path $datos '.env'
$proyecto = 'electromecanica-luis-local'
$compose = Join-Path $PSScriptRoot 'compose.yml'
$docker = (Get-Command docker.exe -ErrorAction SilentlyContinue).Source
if (-not $docker) {
    $docker = Join-Path $env:ProgramFiles 'Docker\Docker\resources\bin\docker.exe'
}

function Probar-Docker {
    param([string[]]$Argumentos)
    $ErrorActionPreference = 'Continue'
    & $docker @localDocker @Argumentos 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

try {
    if (-not (Test-Path -LiteralPath $docker)) { throw 'Instala Docker Desktop con el motor de contenedores Linux.' }
    # Usa el motor de este ordenador aunque el usuario haya seleccionado otro contexto.
    $localDocker = @('--context', 'desktop-linux')
    $env:TALLER_API_IMAGE = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'api-image.txt') -Raw).Trim()
    foreach ($variable in @('POSTGRES_PASSWORD', 'SECRET_KEY')) {
        [Environment]::SetEnvironmentVariable($variable, $null, 'Process')
    }
    $argsCompose = $localDocker + @('compose', '--env-file', $config, '-p', $proyecto, '-f', $compose)

    if ($Detener) {
        if (Test-Path -LiteralPath $config) {
            # Si el motor ya esta parado, los servicios tambien lo estan.
            if (Probar-Docker @('info', '--format', '{{.ServerVersion}}')) {
                & $docker @argsCompose down
                if ($LASTEXITCODE -ne 0) { throw 'No se pudieron detener los servicios del taller.' }
            }
        }
        return
    }

    & (Join-Path $PSScriptRoot 'crear-config.ps1') -Archivo $config
    Write-Host 'Comprobando Docker Desktop...'
    $comandoInfo = @('info', '--format', '{{.ServerVersion}}')
    if (-not (Probar-Docker $comandoInfo)) {
        $desktop = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
        if (Test-Path -LiteralPath $desktop) { Start-Process -FilePath $desktop -WindowStyle Hidden }
        $limite = [DateTime]::UtcNow.AddMinutes(2)
        do {
            Start-Sleep -Seconds 3
            $motorActivo = Probar-Docker $comandoInfo
        } while (-not $motorActivo -and [DateTime]::UtcNow -lt $limite)
        if (-not $motorActivo) {
            throw 'Abre Docker Desktop, termina su configuracion inicial y vuelve a abrir el taller.'
        }
    }

    foreach ($imagen in @('postgres:16', $env:TALLER_API_IMAGE)) {
        if (-not (Probar-Docker @('image', 'inspect', $imagen))) {
            Write-Host 'Cargando la API y PostgreSQL desde el instalador...'
            & $docker @localDocker load --input (Join-Path $PSScriptRoot 'imagenes.tar')
            if ($LASTEXITCODE -ne 0) { throw 'No se pudieron cargar las imagenes del instalador.' }
            break
        }
    }

    & $docker @argsCompose up -d --no-build --pull never
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron iniciar los servicios del taller.' }
    $limite = [DateTime]::UtcNow.AddSeconds(90)
    do {
        try {
            $salud = Invoke-RestMethod 'http://127.0.0.1:8765/health' -TimeoutSec 3
            if ($salud.status -eq 'ok' -and $salud.database -eq 'ok') { break }
        }
        catch { Start-Sleep -Seconds 2 }
    } while ([DateTime]::UtcNow -lt $limite)
    if ($salud.status -ne 'ok' -or $salud.database -ne 'ok') {
        & $docker @argsCompose logs --tail 30 api
        throw 'La API del taller no esta disponible.'
    }
    if ($SoloBackend) { return }

    & $docker @argsCompose exec -T api python -m app.cli hay-admin
    if ($LASTEXITCODE -eq 3) {
        Write-Host 'Crea la primera cuenta de administrador del taller.'
        $usuario = Read-Host 'Usuario'
        $nombre = Read-Host 'Nombre'
        & $docker @argsCompose exec api python -m app.cli crear-usuario -- $usuario $nombre
    }
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo comprobar o crear el administrador.' }

    $cliente = Join-Path $PSScriptRoot 'cliente'
    Start-Process -FilePath (Join-Path $cliente 'taller_app.exe') -WorkingDirectory $cliente
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    if (-not $Detener -and -not $SoloBackend) { Read-Host 'Pulsa Intro para cerrar' | Out-Null }
    exit 1
}
