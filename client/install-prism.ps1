$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$RepoRaw = 'https://raw.githubusercontent.com/tjmeltesen/Dundercraft-modpack/main'
$PrismDir = if ($env:PRISM_DATA_DIR) { $env:PRISM_DATA_DIR } else { "$env:APPDATA\PrismLauncher" }
$InstName = 'Dundercraft-1.20.1'
$InstDir = Join-Path $PrismDir "instances\$InstName"
$McDir = Join-Path $InstDir 'minecraft'
$ModsDir = Join-Path $McDir 'mods'
$ConfigDir = Join-Path $McDir 'config'
$RpDir = Join-Path $McDir 'resourcepacks'
$JavaDir = Join-Path $PrismDir 'java\temurin-17'

New-Item -ItemType Directory -Force -Path $ModsDir, $ConfigDir, $RpDir | Out-Null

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
    $localCandidate = if ($repoRoot) { Join-Path $repoRoot "mods-local\$fname" } else { $null }
    if ($localCandidate -and (Test-Path $localCandidate)) {
      Copy-Item $localCandidate $dest -Force
    } else {
      Invoke-WebRequest -Uri $m.url -OutFile $dest -UseBasicParsing -TimeoutSec 300 -MaximumRedirection 8 -Headers @{
        'User-Agent' = 'Mozilla/5.0 (compatible; dundercraft-prism-install/1.0)'
        'Accept' = '*/*'
      }
    }
    if ($m.sha512) {
      $hash = (Get-FileHash -Path $dest -Algorithm SHA512).Hash.ToLower()
      if ($hash -ne $m.sha512.ToLower()) { throw "SHA-512 mismatch for $fname" }
    }
  }
}

# 5. Copy configs if running from local repo clone (and prune stale pack configs)
$srcConfigDir = if ($repoRoot) { Join-Path $repoRoot 'config' } else { $null }
if ($srcConfigDir -and (Test-Path $srcConfigDir)) {
  foreach ($legacy in @('betterquesting', 'decursio_stages', 'firstaid-common.toml')) {
    $legacyPath = Join-Path $ConfigDir $legacy
    if (Test-Path $legacyPath) { Remove-Item $legacyPath -Recurse -Force }
  }
  $currentConfigs = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
  $srcPrefix = (Resolve-Path $srcConfigDir).Path.TrimEnd('\') + '\'
  Get-ChildItem $srcConfigDir -Recurse -File | ForEach-Object {
    [void]$currentConfigs.Add($_.FullName.Substring($srcPrefix.Length))
  }
  $configManifest = Join-Path $McDir '.dundercraft-synced-configs.txt'
  if (Test-Path $configManifest) {
    Get-Content $configManifest | Where-Object { $_ -and -not $currentConfigs.Contains($_) } | ForEach-Object {
      $stale = Join-Path $ConfigDir $_
      if (Test-Path $stale -PathType Leaf) {
        Write-Output "Removing stale config: $_"
        Remove-Item $stale -Force
      }
    }
  }
  Copy-Item -Path (Join-Path $srcConfigDir '*') -Destination $ConfigDir -Recurse -Force
  ($currentConfigs | Sort-Object) | Set-Content $configManifest -Encoding UTF8
}

# 6. Sync required resource packs and enable the merged pack
if ($repoRoot -and (Test-Path (Join-Path $repoRoot 'resourcepacks'))) {
  Get-ChildItem (Join-Path $repoRoot 'resourcepacks') -File | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $RpDir $_.Name) -Force
  }
}

$reqName = if ($manifest.required_resource_pack) { $manifest.required_resource_pack.file } else { 'Dundercraft-Required-Resources.zip' }
$packEntry = "file/$reqName"
if (Test-Path (Join-Path $RpDir $reqName)) {
  $opt = Join-Path $McDir 'options.txt'
  if (Test-Path $opt) {
    $lines = Get-Content $opt
    $found = $false
    $newLines = foreach ($line in $lines) {
      if ($line -like 'resourcePacks:*') {
        $found = $true
        if ($line -notlike "*$reqName*") {
          if ($line -match '^resourcePacks:\[(.*)\]\s*$') {
            $inner = $Matches[1].Trim()
            if ([string]::IsNullOrWhiteSpace($inner)) {
              "resourcePacks:[`"$packEntry`"]"
            } else {
              "resourcePacks:[$inner,`"$packEntry`"]"
            }
          } else {
            "resourcePacks:[`"$packEntry`"]"
          }
        } else {
          $line
        }
      } else {
        $line
      }
    }
    if (-not $found) { $newLines = @($newLines) + "resourcePacks:[`"$packEntry`"]" }
    $newLines | Set-Content $opt -Encoding UTF8
  } else {
    "resourcePacks:[`"$packEntry`"]" | Set-Content $opt -Encoding UTF8
  }
  Write-Output "Enabled resource pack: $reqName"
}

Write-Output "PrismLauncher instance '$InstName' ready with $($wanted.Count) mods. Restart/refresh PrismLauncher to launch."

