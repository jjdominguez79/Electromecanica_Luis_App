param(
    [Parameter(Mandatory)][string]$Setup,
    [Parameter(Mandatory)][string]$Mdb,
    [Parameter(Mandatory)][string]$Destino
)

$ErrorActionPreference = 'Stop'
$raiz = [IO.Path]::GetFullPath($Destino)
$entrada = Join-Path $raiz 'entrada'
$resultado = Join-Path $raiz 'resultado'
[IO.Directory]::CreateDirectory($entrada) | Out-Null
[IO.Directory]::CreateDirectory($resultado) | Out-Null
Copy-Item -LiteralPath $Setup -Destination (Join-Path $entrada 'setup.exe')
Copy-Item -LiteralPath $Mdb -Destination (Join-Path $entrada 'muestra.mdb')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'prueba-nativa.ps1') -Destination $entrada
$entradaXml = [Security.SecurityElement]::Escape($entrada)
$resultadoXml = [Security.SecurityElement]::Escape($resultado)
$archivo = Join-Path $raiz 'Prueba-taller-sin-red.wsb'
[IO.File]::WriteAllText($archivo, @"
<Configuration>
  <Networking>Disable</Networking>
  <vGPU>Disable</vGPU>
  <ClipboardRedirection>Disable</ClipboardRedirection>
  <MappedFolders>
    <MappedFolder>
      <HostFolder>$entradaXml</HostFolder>
      <SandboxFolder>C:\TallerPrueba</SandboxFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
    <MappedFolder>
      <HostFolder>$resultadoXml</HostFolder>
      <SandboxFolder>C:\TallerResultado</SandboxFolder>
      <ReadOnly>false</ReadOnly>
    </MappedFolder>
  </MappedFolders>
  <LogonCommand>
    <Command>powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File C:\TallerPrueba\prueba-nativa.ps1 -Informe C:\TallerResultado\informe.json</Command>
  </LogonCommand>
</Configuration>
"@)
Write-Host "Abre $archivo con Windows Sandbox. El informe se guardara en $resultado."
