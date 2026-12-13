param(
    [string]$Archivo = (Join-Path $PSScriptRoot '..\..\.env'),
    [switch]$ConAdminPostgres
)

$ErrorActionPreference = 'Stop'
$destino = [IO.Path]::GetFullPath($Archivo)
if ([IO.File]::Exists($destino)) { return }

$carpeta = [IO.Path]::GetDirectoryName($destino)
[IO.Directory]::CreateDirectory($carpeta) | Out-Null
$temporal = Join-Path $carpeta ('.env-' + [Guid]::NewGuid().ToString('N'))
$random = [Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $bytes = New-Object byte[] 40
    $random.GetBytes($bytes)
    $db = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    $random.GetBytes($bytes)
    $jwt = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    $lineas = @("POSTGRES_PASSWORD=$db", "SECRET_KEY=$jwt")
    if ($ConAdminPostgres) {
        $random.GetBytes($bytes)
        $admin = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
        $lineas += "POSTGRES_ADMIN_PASSWORD=$admin"
    }
    [IO.File]::WriteAllLines($temporal, $lineas)
    try { [IO.File]::Move($temporal, $destino) }
    catch [IO.IOException] { if (-not [IO.File]::Exists($destino)) { throw } }
}
finally {
    $random.Dispose()
    [IO.File]::Delete($temporal)
}
