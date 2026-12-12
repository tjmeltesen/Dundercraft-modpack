# Builds resourcepacks/Dundercraft-Required-Resources.zip with forward-slash paths
# (Compress-Archive uses backslashes; Minecraft ignores those asset entries).
# Overlay order: Dark Atmosphere -> Fresh Animations -> Tissou -> Fancy Hotbar.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$repoRoot = Split-Path $PSScriptRoot -Parent
$rpDir = Join-Path $repoRoot 'resourcepacks'
$tmp = Join-Path $env:TEMP ('dunder-rp-' + [guid]::NewGuid().ToString('n'))
New-Item -ItemType Directory -Force -Path "$tmp\dark", "$tmp\fa", "$tmp\tissou", "$tmp\fh", "$tmp\merge" | Out-Null

function Expand-Zip($zip, $dest) {
  if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
  New-Item -ItemType Directory -Force -Path $dest | Out-Null
  [IO.Compression.ZipFile]::ExtractToDirectory($zip, $dest)
}

function Get-PackRoot($p) {
  if (Test-Path (Join-Path $p 'pack.mcmeta')) { return $p }
  $meta = Get-ChildItem $p -Recurse -Filter pack.mcmeta | Select-Object -First 1
  if ($meta) { return $meta.Directory.FullName }
  return $p
}

function New-McResourcePackZip($sourceDir, $destZip) {
  if (Test-Path $destZip) { Remove-Item $destZip -Force }
  $fs = [IO.File]::Open($destZip, [IO.FileMode]::CreateNew)
  $zip = New-Object IO.Compression.ZipArchive($fs, [IO.Compression.ZipArchiveMode]::Create)
  $root = (Resolve-Path $sourceDir).Path.TrimEnd('\')
  Get-ChildItem $sourceDir -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($root.Length).TrimStart('\').Replace('\', '/')
    $entry = $zip.CreateEntry($rel, [IO.Compression.CompressionLevel]::Optimal)
    $bytes = [IO.File]::ReadAllBytes($_.FullName)
    if ($rel -eq 'pack.mcmeta' -and $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
      $bytes = $bytes[3..($bytes.Length - 1)]
    }
    $es = $entry.Open(); $es.Write($bytes, 0, $bytes.Length); $es.Close()
  }
  $zip.Dispose(); $fs.Close()
}

$faZip = Get-ChildItem $rpDir -Filter 'FreshAnimations*.zip' | Sort-Object Name -Descending | Select-Object -First 1
if (-not $faZip) { throw 'Missing FreshAnimations_*.zip in resourcepacks/' }

Expand-Zip (Join-Path $rpDir 'DarkAtmosphere2.0.zip') "$tmp\dark"
Expand-Zip $faZip.FullName "$tmp\fa"
Expand-Zip (Join-Path $rpDir 'TZP_1.20.1_2.7.zip') "$tmp\tissou"
Expand-Zip (Join-Path $rpDir 'FancyHotbar-Apocalypse-style.zip') "$tmp\fh"

$merge = "$tmp\merge"
Copy-Item "$(Get-PackRoot "$tmp\dark")\*" $merge -Recurse -Force
Copy-Item "$(Get-PackRoot "$tmp\fa")\*" $merge -Recurse -Force
Copy-Item "$(Get-PackRoot "$tmp\tissou")\*" $merge -Recurse -Force
Copy-Item "$(Get-PackRoot "$tmp\fh")\*" $merge -Recurse -Force

$meta = @'
{
  "pack": {
    "pack_format": 15,
    "description": "Dundercraft required: Fresh Animations + Tissou + Dark Atmosphere + Fancy Hotbar"
  }
}
'@
[IO.File]::WriteAllText((Join-Path $merge 'pack.mcmeta'), $meta, (New-Object System.Text.UTF8Encoding $false))

$outZip = Join-Path $rpDir 'Dundercraft-Required-Resources.zip'
New-McResourcePackZip $merge $outZip
Remove-Item -Recurse -Force $tmp

$sha1 = (Get-FileHash $outZip -Algorithm SHA1).Hash.ToLower()
Write-Output "Built $outZip"
Write-Output "sha1=$sha1 size=$((Get-Item $outZip).Length)"
