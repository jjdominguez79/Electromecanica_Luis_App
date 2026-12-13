param(
    [switch]$Detener,
    [switch]$SoloBackend,
    [string]$Datos = (Join-Path $env:LOCALAPPDATA 'ElectromecanicaLuisNativo\Datos')
)

$ErrorActionPreference = 'Stop'
$datosRuta = [IO.Path]::GetFullPath($Datos)
$datosPg = Join-Path $datosRuta 'postgres'
$config = Join-Path $datosRuta '.env'
$binPg = Join-Path $PSScriptRoot 'postgres\bin'
$pgCtl = Join-Path $binPg 'pg_ctl.exe'
$exeApi = Join-Path $PSScriptRoot 'backend\taller-api.exe'
$exeApp = Join-Path $PSScriptRoot 'cliente\taller_app.exe'
$puertoPg = '58765'
$mutex = New-Object Threading.Mutex($false, 'Local\ElectromecanicaLuisNativo')
$tomado = $false

function Obtener-Api {
    Get-Process -Name 'taller-api' -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $exeApi }
}

function Preparar-Postgres {
    if (-not (Test-Path -LiteralPath (Join-Path $datosPg 'PG_VERSION'))) {
        $inicial = Join-Path $datosRuta ('postgres-nuevo-' + [Guid]::NewGuid().ToString('N'))
        $pwfile = Join-Path $datosRuta ('.env-' + [Guid]::NewGuid().ToString('N'))
        try {
            [IO.File]::WriteAllLines($pwfile, @($claves.POSTGRES_ADMIN_PASSWORD))
            & (Join-Path $binPg 'initdb.exe') -D $inicial --username=taller_local --auth=scram-sha-256 --encoding=UTF8 --locale=C --pwfile=$pwfile
            if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL no pudo inicializar la base local.' }
            [IO.File]::AppendAllText((Join-Path $inicial 'postgresql.conf'), @"

listen_addresses = '127.0.0.1'
port = $puertoPg
password_encryption = 'scram-sha-256'
"@ + [Environment]::NewLine)
            [IO.Directory]::Move($inicial, $datosPg)
        }
        finally {
            [IO.File]::Delete($pwfile)
        }
    }

    & $pgCtl status -D $datosPg | Out-Null
    if ($LASTEXITCODE -ne 0) {
        & $pgCtl start -D $datosPg -l (Join-Path $datosRuta 'postgres.log') -w -t 45
        if ($LASTEXITCODE -ne 0) { throw "No se pudo iniciar PostgreSQL. Revisa $datosRuta\postgres.log." }
    }

    $env:PGPASSWORD = $claves.POSTGRES_ADMIN_PASSWORD
    $env:TALLER_DB_PASSWORD = $claves.POSTGRES_PASSWORD
    try {
        & (Join-Path $binPg 'psql.exe') -X -w -h 127.0.0.1 -p $puertoPg -U taller_local -d postgres -v ON_ERROR_STOP=1 -f (Join-Path $PSScriptRoot 'inicializar.sql')
        if ($LASTEXITCODE -ne 0) { throw 'No se pudo preparar la base de la aplicacion.' }
    }
    finally {
        Remove-Item Env:PGPASSWORD, Env:TALLER_DB_PASSWORD -ErrorAction SilentlyContinue
    }
}

try {
    try { $tomado = $mutex.WaitOne([TimeSpan]::FromSeconds(120)) }
    catch [Threading.AbandonedMutexException] { $tomado = $true }
    if (-not $tomado) { throw 'El taller ya se esta preparando. Espera al otro arranque.' }

    if ($Detener) {
        Obtener-Api | Stop-Process -Force
        if (Test-Path -LiteralPath (Join-Path $datosPg 'PG_VERSION')) {
            & $pgCtl status -D $datosPg | Out-Null
            if ($LASTEXITCODE -eq 0) {
                & $pgCtl stop -D $datosPg -m fast -w -t 45
                if ($LASTEXITCODE -ne 0) { throw 'No se pudo detener PostgreSQL.' }
            }
        }
        exit 0
    }

    if ((Test-Path -LiteralPath $datosPg) -and -not (Test-Path -LiteralPath $config)) {
        throw 'Faltan las claves .env de esta base. Restaura la configuracion junto con los datos.'
    }
    & (Join-Path $PSScriptRoot 'crear-config.ps1') -Archivo $config -ConAdminPostgres
    $claves = @{}
    Get-Content -LiteralPath $config | ForEach-Object {
        if ($_ -cmatch '^(POSTGRES_PASSWORD|POSTGRES_ADMIN_PASSWORD|SECRET_KEY)=([a-f0-9]{80})$') {
            $claves[$Matches[1]] = $Matches[2]
        }
    }
    if ($claves.Count -ne 3) { throw 'El fichero local de configuracion esta incompleto.' }

    Preparar-Postgres
    $env:DATABASE_URL = "postgresql+psycopg://taller:$($claves.POSTGRES_PASSWORD)@127.0.0.1:${puertoPg}/taller"
    $env:SECRET_KEY = $claves.SECRET_KEY
    $env:API_DOCS = 'false'
    $env:CORS_ORIGINS = '[]'
    $env:MODO_LOCAL_SIN_RED = 'true'
    $env:VERIFACTU_ENVIO_AUTOMATICO = 'false'
    $env:TALLER_LECTOR_ACCESS = Join-Path $PSScriptRoot 'access'

    $proceso = Obtener-Api | Select-Object -First 1
    if (-not $proceso) {
        $proceso = Start-Process -FilePath $exeApi -ArgumentList 'servir' -WindowStyle Hidden -PassThru `
            -WorkingDirectory $datosRuta -RedirectStandardOutput (Join-Path $datosRuta 'api.log') `
            -RedirectStandardError (Join-Path $datosRuta 'api-error.log')
    }
    $limite = [DateTime]::UtcNow.AddSeconds(60)
    $salud = $null
    do {
        $proceso.Refresh()
        if ($proceso.HasExited) { break }
        try {
            $salud = Invoke-RestMethod 'http://127.0.0.1:8766/health' -TimeoutSec 2
            if ($salud.status -eq 'ok' -and $salud.database -eq 'ok') { break }
        }
        catch { Start-Sleep -Seconds 1 }
    } while ([DateTime]::UtcNow -lt $limite)
    $proceso.Refresh()
    if ($proceso.HasExited -or $salud.status -ne 'ok' -or $salud.database -ne 'ok') {
        throw "No se pudo iniciar la API local. Revisa $datosRuta\api-error.log."
    }
    if ($SoloBackend) { exit 0 }

    & $exeApi cli hay-admin
    if ($LASTEXITCODE -eq 3) {
        Write-Host 'Crea la primera cuenta de administrador del taller.'
        $usuario = Read-Host 'Usuario'
        $nombre = Read-Host 'Nombre'
        & $exeApi cli crear-usuario -- $usuario $nombre
    }
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo comprobar o crear el administrador.' }

    Remove-Item Env:DATABASE_URL, Env:SECRET_KEY -ErrorAction SilentlyContinue
    Start-Process -FilePath $exeApp -WorkingDirectory (Split-Path -Parent $exeApp)
    exit 0
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    if (-not $Detener -and -not $SoloBackend) { Read-Host 'Pulsa Intro para cerrar' | Out-Null }
    exit 1
}
finally {
    if ($tomado) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
