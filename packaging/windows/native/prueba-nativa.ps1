param(
    [string]$Setup = (Join-Path $PSScriptRoot 'setup.exe'),
    [string]$Mdb = (Join-Path $PSScriptRoot 'muestra.mdb'),
    [Parameter(Mandatory)][string]$Informe,
    [switch]$PermitirRedDelAnfitrion
)

$ErrorActionPreference = 'Stop'
$prueba = Join-Path ([IO.Path]::GetTempPath()) ('taller-nativo-' + [Guid]::NewGuid().ToString('N'))
$app = Join-Path $prueba 'Instalacion'
$datos = Join-Path $prueba 'Datos'
$launcher = Join-Path $app 'abrir-taller-local.ps1'
$ps = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
$resultado = [ordered]@{ instalado = $false; sin_ruta_externa = $false; comprobaciones = @() }
$base = 'http://127.0.0.1:8766'
$errorPrueba = $null

try {
    $rutasInternet = @(Get-NetRoute -ErrorAction Stop | Where-Object DestinationPrefix -In @('0.0.0.0/0', '::/0'))
    $resultado.sin_ruta_externa = ($rutasInternet.Count -eq 0)
    if (-not $resultado.sin_ruta_externa -and -not $PermitirRedDelAnfitrion) {
        throw 'El entorno tiene puerta de enlace. Ejecuta el WSB con la red deshabilitada.'
    }

    [IO.Directory]::CreateDirectory($prueba) | Out-Null
    $setupPath = (Resolve-Path -LiteralPath $Setup).Path
    $mdbPath = (Resolve-Path -LiteralPath $Mdb).Path
    $hashAntes = (Get-FileHash -LiteralPath $mdbPath).Hash
    $proceso = Start-Process -FilePath $setupPath -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/NOICONS', ('/DIR="' + $app + '"')) -WindowStyle Hidden -Wait -PassThru
    if ($proceso.ExitCode -ne 0) { throw "El instalador finalizo con codigo $($proceso.ExitCode)." }
    $resultado.instalado = $true
    & $ps -NoProfile -ExecutionPolicy RemoteSigned -File $launcher -SoloBackend -Datos $datos
    if ($LASTEXITCODE -ne 0) { throw "No arranco la aplicacion instalada. Datos de prueba: $prueba" }

    $salud = Invoke-RestMethod "$base/health"
    if ($salud.status -ne 'ok' -or $salud.database -ne 'ok') { throw 'Fallo la comprobacion API y PostgreSQL.' }
    $escucha = @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -In @(8766, 58765))
    if ($escucha.Count -ne 2 -or @($escucha | Where-Object LocalAddress -NE '127.0.0.1').Count) {
        throw 'La API y PostgreSQL deben escuchar solo en 127.0.0.1.'
    }
    $resultado.comprobaciones += 'Migraciones y servicios en loopback'

    $claves = ConvertFrom-StringData (Get-Content -LiteralPath (Join-Path $datos '.env') -Raw)
    $env:DATABASE_URL = "postgresql+psycopg://taller:$($claves.POSTGRES_PASSWORD)@127.0.0.1:58765/taller"
    $env:SECRET_KEY = $claves.SECRET_KEY
    $password = [Guid]::NewGuid().ToString('N')
    $estadoInicial = Invoke-RestMethod "$base/api/v1/auth/setup"
    if (-not $estadoInicial.requerida) { throw 'La base nueva no solicito la configuracion inicial.' }
    $altaInicial = @{
        username = 'administrador'
        nombre = 'Administrador de prueba'
        password = $password
    } | ConvertTo-Json
    $token = Invoke-RestMethod "$base/api/v1/auth/setup" -Method Post -ContentType 'application/json' -Body $altaInicial
    Remove-Item Env:DATABASE_URL, Env:SECRET_KEY

    $auth = @{ Authorization = "Bearer $($token.access_token)" }
    $usuario = Invoke-RestMethod "$base/api/v1/auth/me" -Headers $auth
    if ($usuario.rol -ne 'admin') { throw 'No se pudo entrar con el administrador.' }
    $resultado.comprobaciones += 'Alta y sesion del primer administrador'

    foreach ($peticionBloqueada in @(
        @{ Ruta = '/api/v1/importacion/origenes/url'; Cuerpo = '{"url":"postgresql://127.0.0.1:1/prueba"}' },
        @{ Ruta = '/api/v1/verifactu/enviar'; Cuerpo = '{}' }
    )) {
        $codigo = $null
        try {
            Invoke-WebRequest ($base + $peticionBloqueada.Ruta) -UseBasicParsing -Method Post -Headers $auth -ContentType 'application/json' -Body $peticionBloqueada.Cuerpo | Out-Null
        }
        catch {
            if ($_.Exception.Response) { $codigo = [int]$_.Exception.Response.StatusCode }
        }
        if ($codigo -ne 403) { throw "No se bloqueo la funcion con red: $($peticionBloqueada.Ruta)." }
    }
    $resultado.comprobaciones += 'Importacion por URL y envio a AEAT bloqueados'

    $respuesta = & curl.exe -fsS -H "Authorization: $($auth.Authorization)" -F "archivo=@$mdbPath" "$base/api/v1/importacion/origenes/fichero"
    if ($LASTEXITCODE -ne 0) { throw 'El instalador no pudo leer el MDB de muestra.' }
    $origen = ($respuesta -join [Environment]::NewLine) | ConvertFrom-Json
    if ($origen.tipo -ne 'access' -or $origen.tablas.Count -ne 3) { throw 'El MDB no devolvio las tres tablas esperadas.' }
    $importar = "$base/api/v1/importacion/origenes/$($origen.id)/importar"
    foreach ($simular in @($true, $false)) {
        $peticion = @{ mapeo = $origen.mapeo_sugerido; serie = 'HIST'; simular = $simular } | ConvertTo-Json -Depth 15
        $resumen = Invoke-RestMethod $importar -Method Post -Headers $auth -ContentType 'application/json' -Body $peticion
        if ($resumen.total_incidencias -ne 0 -or $resumen.cuadre[0].facturas -ne 1 -or [decimal]$resumen.cuadre[0].total -ne 121) {
            throw 'Fallaron los datos esperados del MDB.'
        }
        $facturas = Invoke-RestMethod "$base/api/v1/facturas?serie=HIST" -Headers $auth
        if ($simular -and $facturas.total -ne 0) { throw 'La simulacion modifico la base.' }
    }
    if ($facturas.total -ne 1 -or (Get-FileHash -LiteralPath $mdbPath).Hash -ne $hashAntes) {
        throw 'Fallo la importacion definitiva o se modifico el MDB original.'
    }
    $resultado.comprobaciones += 'MDB real: deteccion de tablas, simulacion, importacion y original intacto'
    $pdf = Join-Path $prueba 'factura.pdf'
    Invoke-WebRequest "$base/api/v1/facturas/$($facturas.items[0].id)/pdf" -UseBasicParsing -Headers $auth -OutFile $pdf
    if ([Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($pdf), 0, 4) -ne '%PDF') { throw 'El PDF es invalido.' }
    $resultado.comprobaciones += 'Exportacion local de factura importada a PDF'

    $cliente = Start-Process -FilePath (Join-Path $app 'cliente\taller_app.exe') -WorkingDirectory (Join-Path $app 'cliente') -PassThru
    try {
        $limiteVentana = [DateTime]::UtcNow.AddSeconds(15)
        do {
            $cliente.Refresh()
            if ($cliente.HasExited) { throw "El cliente cerro con codigo $($cliente.ExitCode)." }
            if ($cliente.MainWindowHandle -ne 0) { break }
            Start-Sleep -Milliseconds 250
        } while ([DateTime]::UtcNow -lt $limiteVentana)
        if ($cliente.MainWindowHandle -eq 0) { throw 'El cliente no mostro su ventana.' }
    }
    finally {
        if (-not $cliente.HasExited) { $cliente.CloseMainWindow() | Out-Null }
    }
    $resultado.comprobaciones += 'Arranque de la ventana Flutter incluida'
}
catch {
    $errorPrueba = $_.Exception.Message
    foreach ($registro in @('api-error.log','postgres.log')) {
        $rutaLog = Join-Path $datos $registro
        if (Test-Path -LiteralPath $rutaLog) { Get-Content -LiteralPath $rutaLog -Tail 30 }
    }
}
finally {
    if (Test-Path -LiteralPath $launcher) {
        & $ps -NoProfile -ExecutionPolicy RemoteSigned -File $launcher -Detener -Datos $datos
    }
    $resultado.error = $errorPrueba
    $resultado | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $Informe -Encoding UTF8
    $resultado | ConvertTo-Json -Depth 5
}
if ($errorPrueba) { exit 1 }
