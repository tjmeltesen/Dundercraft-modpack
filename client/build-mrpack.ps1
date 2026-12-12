$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$repoRoot = Split-Path $PSScriptRoot -Parent
$manifest = Get-Content (Join-Path $repoRoot 'mods-manifest.json') -Raw | ConvertFrom-Json
$workDir = Join-Path $repoRoot 'tmp\mrpack-build'
if (Test-Path $workDir) { Remove-Item -Recurse -Force $workDir }
New-Item -ItemType Directory -Force -Path "$workDir\overrides\mods", "$workDir\overrides\config", "$workDir\overrides\resourcepacks" | Out-Null

$mrFiles = @()
foreach ($m in $manifest.mods) {
  $clientEnv = if ($m.side -eq 'server-only') { 'unsupported' } else { 'required' }
  $serverEnv = if ($m.side -eq 'client-only') { 'unsupported' } else { 'required' }

  if ($m.source -eq 'modrinth') {
    $mrFiles += [pscustomobject]@{
      path = "mods/$($m.file)"
      hashes = @{ sha1 = $m.sha1; sha512 = $m.sha512 }
      env = @{ client = $clientEnv; server = $serverEnv }
      downloads = @($m.url)
      fileSize = [int64]$m.size
    }
  } elseif ($m.side -ne 'server-only') {
    $localJar = Join-Path $repoRoot "mods-local\$($m.file)"
    if (-not (Test-Path $localJar)) {
      $localJar = "$env:APPDATA\PrismLauncher\instances\Dundercraft-1.20.1\minecraft\mods\$($m.file)"
    }
    if (Test-Path $localJar) {
      Copy-Item $localJar "$workDir\overrides\mods\$($m.file)" -Force
    } else {
      Invoke-WebRequest -Uri $m.url -OutFile "$workDir\overrides\mods\$($m.file)" -UseBasicParsing -TimeoutSec 120 -MaximumRedirection 8 -Headers @{
        'User-Agent' = 'Mozilla/5.0 (compatible; dundercraft-mrpack/1.0)'
        'Accept' = '*/*'
      }
    }
  }
}

if (Test-Path (Join-Path $repoRoot 'config')) {
  Copy-Item -Path (Join-Path $repoRoot 'config\*') -Destination "$workDir\overrides\config" -Recurse -Force
}

if (Test-Path (Join-Path $repoRoot 'resourcepacks')) {
  Copy-Item -Path (Join-Path $repoRoot 'resourcepacks\*') -Destination "$workDir\overrides\resourcepacks" -Recurse -Force
}

$index = [pscustomobject]@{
  formatVersion = 1
  game = 'minecraft'
  versionId = '1.0.10'
  name = $manifest.name
  summary = '1.20.1 Forge survival/tech/weapons/weather modpack'
  dependencies = @{
    minecraft = $manifest.minecraft
    forge = $manifest.forge_version
  }
  files = $mrFiles
}
$index | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $workDir 'modrinth.index.json') -Encoding UTF8

$outPack = Join-Path $repoRoot 'Dundercraft-1.20.1.mrpack'
$tmpZip = Join-Path $repoRoot 'tmp\pack.zip'
if (Test-Path $outPack) { Remove-Item $outPack -Force }
if (Test-Path $tmpZip) { Remove-Item $tmpZip -Force }
Compress-Archive -Path "$workDir\*" -DestinationPath $tmpZip -Force
Move-Item $tmpZip $outPack -Force
Remove-Item -Recurse -Force (Join-Path $repoRoot 'tmp')
Write-Output "Built $outPack ($((Get-Item $outPack).Length) bytes)"




