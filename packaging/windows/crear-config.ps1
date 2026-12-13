param(
    [string]$Archivo = (Join-Path $PSScriptRoot '..\..\.env')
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
    [IO.File]::WriteAllLines($temporal, @("POSTGRES_PASSWORD=$db", "SECRET_KEY=$jwt"))
    try { [IO.File]::Move($temporal, $destino) }
    catch [IO.IOException] { if (-not [IO.File]::Exists($destino)) { throw } }
}
finally {
    $random.Dispose()
    [IO.File]::Delete($temporal)
}
