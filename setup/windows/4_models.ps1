# Content Forge install 4/4: model weights (Full about 35 GB, Lite about 2 GB). Resumes if stopped: run it again.
# Gated models need HF_TOKEN in .env and their terms accepted on huggingface.co:
#   ai4bharat/indic-parler-tts, black-forest-labs/FLUX.1-schnell
. "$PSScriptRoot\forge_env.ps1"
$script:LogFile = "$D\setup\logs\4_models.log"; $script:Failed = @()
$Hf = "$Venv\Scripts\hf.exe"
$CM = "$D\comfyui\ComfyUI_windows_portable\ComfyUI\models"
if ($Level -eq 'full' -and -not $env:HF_TOKEN) { Log 'WARN  HF_TOKEN is empty in .env: the two gated models will fail' }

function Get-File($repo, $file, $dir) { Run $Hf download $repo $file --local-dir $dir }
function Get-Repo($repo) { Run $Hf download $repo }              # into HF_HOME cache on the data drive

if ($Level -eq 'full') {
# ComfyUI models
Step 'SDXL base 1.0'               { Get-File 'stabilityai/stable-diffusion-xl-base-1.0' 'sd_xl_base_1.0.safetensors' "$CM\checkpoints" }
Step 'FLUX.1 schnell GGUF Q4_K_S'  { Get-File 'city96/FLUX.1-schnell-gguf' 'flux1-schnell-Q4_K_S.gguf' "$CM\unet" }
Step 'T5-XXL encoder GGUF Q5_K_M'  { Get-File 'city96/t5-v1_1-xxl-encoder-gguf' 't5-v1_1-xxl-encoder-Q5_K_M.gguf' "$CM\text_encoders" }
Step 'CLIP-L'                      { Get-File 'comfyanonymous/flux_text_encoders' 'clip_l.safetensors' "$CM\text_encoders" }
Step 'FLUX VAE (gated)'            { Get-File 'black-forest-labs/FLUX.1-schnell' 'ae.safetensors' "$CM\vae" }
Step 'Wan 2.2 TI2V-5B GGUF Q4_K_M' { Get-File 'QuantStack/Wan2.2-TI2V-5B-GGUF' 'Wan2.2-TI2V-5B-Q4_K_M.gguf' "$CM\unet" }
Step 'Wan 2.2 VAE'                 { Get-File 'QuantStack/Wan2.2-TI2V-5B-GGUF' 'VAE/Wan2.2_VAE.safetensors' "$CM\vae" }
Step 'UMT5-XXL encoder GGUF Q5_K_M' { Get-File 'city96/umt5-xxl-encoder-gguf' 'umt5-xxl-encoder-Q5_K_M.gguf' "$CM\text_encoders" }

}

# Python-side models (HF cache)
Step 'CLIP ViT-B-32'           { Get-Repo 'laion/CLIP-ViT-B-32-laion2B-s34B-b79K' }
Step 'SAM 2.1 small'           { Get-Repo 'facebook/sam2.1-hiera-small' }
Step 'Kokoro-82M'              { Get-Repo 'hexgrad/Kokoro-82M' }
if ($Level -eq 'full') { Step 'Indic Parler-TTS (gated)' { Get-Repo 'ai4bharat/indic-parler-tts' } }
Step 'faster-whisper small'    { Get-Repo 'Systran/faster-whisper-small' }
if ($Level -eq 'full') { Step 'SNAC 24 kHz'             { Get-Repo 'hubertsiuzdak/snac_24khz' } }
if ($Level -eq 'full') { Step 'Dia2-1B'                 { Get-Repo 'nari-labs/Dia2-1B' } }
if ($Level -eq 'full') { Step 'Orpheus 3B GGUF Q8'      { Get-File 'lex-au/Orpheus-3b-FT-Q8_0.gguf' 'Orpheus-3b-FT-Q8_0.gguf' "$D\models\orpheus" } }

# Models the libraries fetch themselves on first use: trigger them now, then a short voice test.
Step 'rembg u2net + big-lama + Kokoro voice test' {
  $code = @"
from rembg import new_session; new_session('u2net')
from simple_lama_inpainting import SimpleLama; SimpleLama()
from kokoro import KPipeline; import soundfile as sf, numpy as np
audio = [a.numpy() for _, _, a in KPipeline(lang_code='a')('Content Forge voice check.', voice='af_heart')]
sf.write(r'$D\setup\logs\kokoro_test.wav', np.concatenate(audio), 24000)
print('voice test written')
"@
  Run $Py -c $code
}

if ($script:Failed.Count) { Log "FINISHED WITH FAILURES: $($script:Failed -join ', ')" } else { Log 'FINISHED OK' }
Set-Content "$D\setup\logs\4_models.done" (Get-Date)
