# Content Forge install 3/4: ComfyUI portable (NVIDIA) + ComfyUI-Manager + ComfyUI-GGUF, inside FORGE_DATA_DIR.
. "$PSScriptRoot\forge_env.ps1"
$script:LogFile = "$D\setup\logs\3_comfyui.log"; $script:Failed = @()
$Home7 = "$D\comfyui"; $Comfy = "$Home7\ComfyUI_windows_portable"
$EmbPy = "$Comfy\python_embeded\python.exe"
if ($Level -ne 'full') { Log 'Lite level: ComfyUI not needed, skipped'; Set-Content "$D\setup\logs\3_comfyui.done" (Get-Date); return }

Step 'ComfyUI portable' {
  if (Test-Path $EmbPy) { Log '  already there'; return }
  $a = LatestAsset 'comfyanonymous/ComfyUI' '^ComfyUI_windows_portable_nvidia\.7z$'
  $arc = "$D\cache\dl\$($a.name)"
  Fetch $a.browser_download_url $arc
  # py7zr failed on this archive (2 Dec); 7-Zip's own console extractor (7zr.exe, ~0.6 MB) is used instead.
  Fetch 'https://www.7-zip.org/a/7zr.exe' "$Bin\7zr.exe"
  Run "$Bin\7zr.exe" x $arc "-o$Home7" -y
  Log "  extracted $($a.name)"
}
function Node($url, $name) {
  $dir = "$Comfy\ComfyUI\custom_nodes\$name"
  if (-not (Test-Path $dir)) { Run git clone --depth 1 $url $dir }
  if (Test-Path "$dir\requirements.txt") { Run $EmbPy -s -m pip install -r "$dir\requirements.txt" }
}
Step 'ComfyUI-Manager' { Node 'https://github.com/Comfy-Org/ComfyUI-Manager' 'comfyui-manager' }
Step 'ComfyUI-GGUF' { Node 'https://github.com/city96/ComfyUI-GGUF' 'ComfyUI-GGUF' }
Step 'ComfyUI GPU check' {
  $out = & $EmbPy -c "import torch;print(torch.__version__, torch.cuda.is_available())"
  Log "comfyui torch: $out"
  if ($out -notmatch 'True') { throw 'ComfyUI torch cannot see the GPU' }
}

if ($script:Failed.Count) { Log "FINISHED WITH FAILURES: $($script:Failed -join ', ')" } else { Log 'FINISHED OK' }
Set-Content "$D\setup\logs\3_comfyui.done" (Get-Date)
