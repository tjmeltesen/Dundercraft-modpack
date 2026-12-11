$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$RepoRaw = 'https://raw.githubusercontent.com/tjmeltesen/apocalypse-1.20.1-modpack/main'
$PrismDir = if ($env:PRISM_DATA_DIR) { $env:PRISM_DATA_DIR } else { "$env:APPDATA\PrismLauncher" }
$InstName$InstName = 'Dundercraft-1.20.1'
$InstDir = Join-Path $PrismDir "instances\$InstName"
$McDir = Join-Path $InstDir 'minecraft'
$ModsDir = Join-Path $McDir 'mods'
$ConfigDir = Join-Path $McDir 'config'
$JavaDir = Join-Path $PrismDir 'java\temurin-17'

New-Item -ItemType Directory -Force -Path $ModsDir, $ConfigDir | Out-Null

# 1. Ensure Temurin 17 JRE for PrismLauncher
if (-not (Test-Path "$JavaDir\bin\javaw.exe")) {
  Write-Output 'Installing Eclipse Temurin 17 JRE for PrismLauncher...'
  $tmpZip = Join-Path $env:TEMP 'temurin17-prism.zip'
  $tmpExt = Join-Path $env:TEMP 'temurin17-prism-ext'
  Invoke-WebRequest -Uri 'https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jre/hotspot/normal/eclipse' -OutFile $tmpZip -UseBasicParsing -TimeoutSec 180
  if (Test-Path $tmpExt) { Remove-Item -Recurse -Force $tmpExt }
  Expand-Archive -Path $tmpZip -DestinationPath $tmpExt -Force
  $inner = Get-ChildItem $tmpExt -Directory | Select-Object -First 1
  New-Item -ItemType Directory -Force -Path (Split-Path $JavaDir) | Out-Null
  Move-Item -Path $inner.FullName -Destination $JavaDir -Force
  Remove-Item -Recurse -Force $tmpZip, $tmpExt
}

# 2. Fetch manifest (prefer local repo if executed from clone, else GitHub raw)
$localManifest = Join-Path (Split-Path $PSScriptRoot -Parent) 'mods-manifest.json'
if ($PSScriptRoot -and (Test-Path $localManifest)) {
  $manifest = Get-Content $localManifest -Raw | ConvertFrom-Json
  $repoRoot = Split-Path $PSScriptRoot -Parent
} else {
  $manifest = Invoke-RestMethod -Uri "$RepoRaw/mods-manifest.json" -TimeoutSec 30
  $repoRoot = $null
}

# 3. Write PrismLauncher instance files
$mmcPack = @{
  formatVersion = 1
  components = @(
    @{ cachedName = 'Minecraft'; cachedVersion = $manifest.minecraft; important = $true; uid = 'net.minecraft'; version = $manifest.minecraft },
    @{ cachedName = 'Forge'; cachedRequires = @(@{ equals = $manifest.minecraft; uid = 'net.minecraft' }); cachedVersion = $manifest.forge_version; uid = 'net.minecraftforge'; version = $manifest.forge_version }
  )
}
$mmcPack | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $InstDir 'mmc-pack.json') -Encoding UTF8

$javaFwd = ($JavaDir -replace '\\', '/') + '/bin/javaw.exe'
@"
[General]
ConfigVersion=1.2
InstanceType=OneSix
name=Dundercraft 1.20.1
AutomaticJava=false
OverrideJavaLocation=true
JavaPath=$javaFwd
OverrideMemory=true
MinMemAlloc=1024
MaxMemAlloc=8192
ShowConsole=false
ShowConsoleOnError=true
LogPrePostOutput=true
"@ | Set-Content (Join-Path $InstDir 'instance.cfg') -Encoding UTF8

# 4. Sync client mods (both + client-only)
$wanted = @{}
foreach ($m in $manifest.mods) {
  if ($m.side -eq 'both' -or $m.side -eq 'client-only') {
    $wanted[$m.file] = $m
  }
}

Get-ChildItem $ModsDir -Filter '*.jar' -File | Where-Object { -not $wanted.ContainsKey($_.Name) } | ForEach-Object {
  Write-Output "Removing stale mod: $($_.Name)"
  Remove-Item $_.FullName -Force
}

foreach ($entry in $wanted.GetEnumerator()) {
  $fname = $entry.Key
  $m = $entry.Value
  $dest = Join-Path $ModsDir $fname
  $ok = $false
  if ((Test-Path $dest) -and $m.sha512) {
    $hash = (Get-FileHash -Path $dest -Algorithm SHA512).Hash.ToLower()
    if ($hash -eq $m.sha512.ToLower()) { $ok = $true }
  }
  if (-not $ok) {
    Write-Output "Downloading [$($m.side)]: $fname"
    Invoke-WebRequest -Uri $m.url -OutFile $dest -UseBasicParsing -TimeoutSec 300 -MaximumRedirection 8 -Headers @{
      'User-Agent' = 'Mozilla/5.0 (compatible; dundercraft-prism-install/1.0)'
      'Accept' = '*/*'
    }
    if ($m.sha512) {
      $hash = (Get-FileHash -Path $dest -Algorithm SHA512).Hash.ToLower()
      if ($hash -ne $m.sha512.ToLower()) { throw "SHA-512 mismatch for $fname" }
    }
  }
}

# 5. Copy configs if running from local repo clone (or download config archive if present)
if ($repoRoot -and (Test-Path (Join-Path $repoRoot 'config'))) {
  Copy-Item -Path (Join-Path $repoRoot 'config\*') -Destination $ConfigDir -Recurse -Force
}

Write-Output "PrismLauncher instance '$InstName' ready with $($wanted.Count) mods. Restart/refresh PrismLauncher to launch."
