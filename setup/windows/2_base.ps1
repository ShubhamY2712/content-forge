# Content Forge install 2/4: Python 3.12, PyTorch, packages, small tools, HyperFrames; on Full also the voice venvs and llama.cpp.
# Everything goes into FORGE_DATA_DIR. Safe to run again: finished steps are skipped or quick.
. "$PSScriptRoot\forge_env.ps1"
$script:LogFile = "$D\setup\logs\2_base.log"; $script:Failed = @()
Log "Content Forge base install into $D (level: $Level)"
$Cu = 'https://download.pytorch.org/whl/cu128'
$TorchIndex = if ($HasNvidia) { $Cu } else { 'https://download.pytorch.org/whl/cpu' }  # no NVIDIA GPU: small CPU build

Step 'uv' {
  if (-not (Test-Path "$Bin\uv.exe")) { Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression }
  Run "$Bin\uv.exe" --version
}
Step 'Python 3.12' { Run uv python install 3.12 }

function NewVenv($path) { if (-not (Test-Path "$path\Scripts\python.exe")) { Run uv venv $path --python 3.12 } }
function Torch($py) { Run uv pip install --python $py torch torchvision torchaudio --index-url $TorchIndex }

Step 'main venv + PyTorch' { NewVenv $Venv; Torch $Py }
Step 'main packages' {
  Run uv pip install --python $Py -r "$Forge\requirements.txt"
  Run uv pip install --python $Py --no-deps simple-lama-inpainting
}
Step 'GPU check' {
  $out = & $Py -c "import torch;print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-')"
  Log "torch: $out"
  if ($HasNvidia -and $out -notmatch 'True') { throw 'torch cannot see the GPU' }
}
if ($Level -eq 'full') {
Step 'Indic Parler-TTS venv' {
  $v = "$D\venv-parler"; NewVenv $v; Torch "$v\Scripts\python.exe"
  Run uv pip install --python "$v\Scripts\python.exe" git+https://github.com/huggingface/parler-tts.git soundfile
}
Step 'Dia2 venv' {
  # Installed from a local clone in editable mode: the plain git install leaves out dia2.core.
  $v = "$D\venv-dia2"; $src = "$D\vendor\dia2"; NewVenv $v; Torch "$v\Scripts\python.exe"
  if (-not (Test-Path $src)) { Run git clone --depth 1 https://github.com/nari-labs/dia2.git $src }
  Run uv pip install --python "$v\Scripts\python.exe" --extra-index-url $Cu --index-strategy unsafe-best-match -e $src
  Run "$v\Scripts\python.exe" -c "import dia2.core"
}
}

function ZipTool($repo, $pattern, $dir) {
  if (Test-Path "$Bin\$dir") { Log "  $dir already there"; return }
  $a = LatestAsset $repo $pattern
  ZipUrl $a.browser_download_url $dir
}
# Pinned download, for tools whose latest release no longer carries the Windows build.
function ZipUrl($url, $dir) {
  $zip = "$D\cache\dl\" + ($url -split '/')[-1]
  Fetch $url $zip
  Unzip $zip "$Bin\$dir"
  Log "  $dir <- $url"
}
Step 'Real-ESRGAN (ncnn)' {
  if (-not (Test-Path "$Bin\realesrgan")) { ZipUrl 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip' 'realesrgan' }
}
Step 'RIFE (ncnn)' { ZipTool 'nihui/rife-ncnn-vulkan' 'windows\.zip$' 'rife' }
if ($Level -eq 'full') {
Step 'llama.cpp (CUDA)' {
  # llama.cpp's "latest" release is now a version tag without builds; builds come with b-tags.
  $tag = 'b11669'; $u = "https://github.com/ggml-org/llama.cpp/releases/download/$tag"
  if (-not (Test-Path "$Bin\llama")) { ZipUrl "$u/llama-$tag-bin-win-cuda-12.4-x64.zip" 'llama' }
  Fetch "$u/cudart-llama-bin-win-cuda-12.4-x64.zip" "$D\cache\dl\cudart-llama-bin-win-cuda-12.4-x64.zip"
  Unzip "$D\cache\dl\cudart-llama-bin-win-cuda-12.4-x64.zip" "$Bin\llama"
}
}
Step 'HyperFrames + Lottie + icons + fonts (npm, local)' {
  Run npm.cmd install --prefix "$D\node" --no-fund --no-audit hyperframes lottie-web @phosphor-icons/core lucide-static @fontsource/noto-sans-devanagari @fontsource/fraunces @fontsource/ibm-plex-sans
  Run "$D\node\node_modules\.bin\hyperframes.cmd" browser ensure
  $ErrorActionPreference = 'Continue'
  $doc = & "$D\node\node_modules\.bin\hyperframes.cmd" doctor 2>&1
  Log ("hyperframes doctor: " + ($doc -join ' | '))
}

if ($script:Failed.Count) { Log "FINISHED WITH FAILURES: $($script:Failed -join ', ')" } else { Log 'FINISHED OK' }
Set-Content "$D\setup\logs\2_base.done" (Get-Date)
