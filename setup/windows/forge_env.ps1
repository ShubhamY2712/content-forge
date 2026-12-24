# Dot-sourced by every install script. Points every tool, cache and temp folder at FORGE_DATA_DIR,
# for this PowerShell session only (no global Windows variables are changed).
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Forge = Split-Path (Split-Path $PSScriptRoot)          # the Content Forge code folder
$envFile = Join-Path $Forge '.env'
$Cfg = @{}
foreach ($l in Get-Content $envFile) { if ($l -match '^\s*([A-Z_]+)\s*=\s*(.*?)\s*$') { $Cfg[$Matches[1]] = $Matches[2] } }
$D = $Cfg['FORGE_DATA_DIR']
if (-not $D -or -not (Test-Path $D)) { throw "FORGE_DATA_DIR in $envFile is empty or missing: '$D'" }
if ($D -match '^[Cc]:') { throw "FORGE_DATA_DIR must not be on C: ($D)" }

# lite = stock, edit, render and English voice; full = also the local AI models (NVIDIA GPU, 8 GB+).
$Level = if ($Cfg['FORGE_LEVEL']) { $Cfg['FORGE_LEVEL'].ToLower() } else { 'full' }
$HasNvidia = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue) -or (Test-Path "$env:WINDIR\System32\nvidia-smi.exe")

$Bin = "$D\bin"; $Venv = "$D\venv"; $Py = "$Venv\Scripts\python.exe"
New-Item -ItemType Directory -Force -Path $Bin, "$D\cache", "$D\tmp", "$D\setup\logs", "$D\models", "$D\runs", "$D\secrets" | Out-Null

$env:UV_INSTALL_DIR = $Bin; $env:UV_NO_MODIFY_PATH = '1'
$env:UV_PYTHON_INSTALL_DIR = "$D\python"; $env:UV_CACHE_DIR = "$D\cache\uv"; $env:UV_LINK_MODE = 'hardlink'
$env:PIP_CACHE_DIR = "$D\cache\pip"
$env:HF_HOME = "$D\hf"; $env:TORCH_HOME = "$D\models\torch"; $env:U2NET_HOME = "$D\models\u2net"
$env:npm_config_cache = "$D\cache\npm"; $env:PUPPETEER_CACHE_DIR = "$D\cache\puppeteer"
$env:HYPERFRAMES_CACHE_DIR = "$D\cache\hyperframes"; $env:HYPERFRAMES_NO_UPDATE_CHECK = '1'
$env:HYPERFRAMES_NO_TELEMETRY = '1'; $env:DO_NOT_TRACK = '1'
$env:TEMP = "$D\tmp"; $env:TMP = "$D\tmp"
if ($Cfg['HF_TOKEN']) { $env:HF_TOKEN = $Cfg['HF_TOKEN'] }
$env:PATH = "$Bin;$Venv\Scripts;$env:PATH"

function Log($msg) {
  $line = "$(Get-Date -Format 'HH:mm:ss')  $msg"
  Write-Host $line
  Add-Content -Path $script:LogFile -Value $line
}

function Step($name, [scriptblock]$body) {
  Log "START $name"
  try { & $body; Log "OK    $name" } catch { Log "FAIL  $name : $($_.Exception.Message)"; $script:Failed += $name }
}

# Latest GitHub release asset whose name matches a pattern.
function LatestAsset($repo, $pattern) {
  $rel = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers @{ 'User-Agent' = 'ContentForge' }
  $a = $rel.assets | Where-Object { $_.name -match $pattern } | Select-Object -First 1
  if (-not $a) { throw "no asset matching '$pattern' in $repo $($rel.tag_name)" }
  return $a
}

# Download with resume (curl.exe ships with Windows 10/11).
function Fetch($url, $dest) {
  if (Test-Path "$dest.ok") { return }                    # finished in an earlier run
  New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
  $ErrorActionPreference = 'Continue'
  & curl.exe -L --fail --retry 5 --retry-delay 5 -C - -o $dest $url
  if ($LASTEXITCODE -ne 0) { throw "download failed (curl $LASTEXITCODE): $url" }
  Set-Content "$dest.ok" $url
}

function Unzip($zip, $dest) { Expand-Archive -Path $zip -DestinationPath $dest -Force }

# Run a program and stop the step if it fails. Plain $args (not param()) so flags like --python pass through.
function Run {
  $exe = $args[0]; $rest = @($args | Select-Object -Skip 1)
  $ErrorActionPreference = 'Continue'                      # native stderr is not an error by itself
  & $exe @rest
  if ($LASTEXITCODE -ne 0) { throw "$($args -join ' ') exited $LASTEXITCODE" }
}
