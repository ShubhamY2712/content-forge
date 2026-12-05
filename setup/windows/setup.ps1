# Content Forge one-step setup (Windows). Run through setup.cmd in the Content Forge folder.
# Asks for the data folder and the level (Lite or Full), then runs the install steps and the setup check.
# Safe to run again: finished steps are skipped or quick.
$ErrorActionPreference = 'Stop'
$Forge = Split-Path (Split-Path $PSScriptRoot)
$envFile = Join-Path $Forge '.env'

function Get-EnvValue($name) {
  $m = Select-String -Path $envFile -Pattern "^\s*$name\s*=\s*(.*?)\s*$" | Select-Object -First 1
  if ($m) { $m.Matches[0].Groups[1].Value } else { '' }
}
function Set-EnvValue($name, $value) {          # change one line of .env, keep everything else
  $lines = @(Get-Content $envFile)
  if ($lines -match "^\s*$name\s*=") { $lines = $lines -replace "^\s*$name\s*=.*$", "$name=$value" }
  else { $lines += "$name=$value" }
  [IO.File]::WriteAllLines($envFile, [string[]]$lines)   # UTF-8 without BOM, so every reader sees the first key
}

Write-Host "`nContent Forge setup`n"
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $Forge '.env.example') $envFile }

# 1. data folder: everything Content Forge installs or downloads goes here
$data = Get-EnvValue 'FORGE_DATA_DIR'
if (-not $data -or -not (Test-Path $data)) {
  do {
    $data = (Read-Host 'Folder for Content Forge data (not on C:, e.g. D:\ContentForge)').Trim('" ')
  } while (-not $data -or $data -match '^[Cc]:')
  New-Item -ItemType Directory -Force -Path $data | Out-Null
  Set-EnvValue 'FORGE_DATA_DIR' $data
}
Write-Host "Data folder: $data"

# 2. level
$gpu = ''
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($smi) { $gpu = (& nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>$null | Select-Object -First 1) }
$level = (Get-EnvValue 'FORGE_LEVEL').ToLower()
if ($level -notin 'lite', 'full') {
  Write-Host ''
  Write-Host '  1  Lite  (~8 GB): plan, stock search, rights check, edit and render, English voice. Any laptop.'
  Write-Host '  2  Full (~45 GB): Lite + local AI image/video fills, Hindi/Hinglish and extra voices. Needs an NVIDIA GPU, 8 GB+.'
  Write-Host ("  GPU found: " + $(if ($gpu) { $gpu } else { 'no NVIDIA GPU (Lite only)' }))
  do { $pick = Read-Host 'Choose 1 or 2' } while ($pick -notin '1', '2' -or ($pick -eq '2' -and -not $gpu))
  $level = @{ '1' = 'lite'; '2' = 'full' }[$pick]
  Set-EnvValue 'FORGE_LEVEL' $level
}
Write-Host "Level: $level`n"

# 3. keys (only the person can create them)
$need = @('PIXABAY_API_KEY', 'FREESOUND_API_KEY', 'UNSPLASH_ACCESS_KEY') + $(if ($level -eq 'full') { 'HF_TOKEN' } else { @() })
$missing = $need | Where-Object { -not (Get-EnvValue $_) }
if ($missing) {
  Write-Host ('Keys still empty in .env: ' + ($missing -join ', '))
  Write-Host 'See README > Keys for where to get each one. The install continues; add them before the first run.'
  if ($level -eq 'full' -and $missing -contains 'HF_TOKEN') {
    Write-Host 'Full level: the model step needs HF_TOKEN and the accepted terms of ai4bharat/indic-parler-tts and black-forest-labs/FLUX.1-schnell.'
    Read-Host 'Add HF_TOKEN to .env now, then press Enter' | Out-Null
  }
}

# 4. install steps, then the check
foreach ($s in '2_base', '3_comfyui', '4_models') {
  Write-Host "`n=== $s ==="
  & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "$s.ps1")
}
Write-Host "`n=== setup check ==="
Push-Location $Forge
& (Join-Path $data 'venv\Scripts\python.exe') tools\setup_check.py --fix
Pop-Location
