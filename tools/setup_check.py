"""Check that this machine has everything Content Forge needs, before a run (and before building on it).

  <FORGE_DATA_DIR>\\venv\\Scripts\\python.exe tools/setup_check.py          report only
  <FORGE_DATA_DIR>\\venv\\Scripts\\python.exe tools/setup_check.py --fix    also make the files that need no person

Each line is OK, MISSING or WARN, with what a gap costs and how to fix it.
Exit code 0 = ready (no required item missing), 1 = not ready.

Fixed by --fix: .env from .env.example, the MCP configs for Claude Code, OpenCode, Codex CLI and Gemini CLI
(from setup/, with real paths), Claude Code team files and permissions, and the copy of Content Radar's knowledge
in knowledge/radar/. Everything else is installed by the scripts in setup/windows/ or done by a person
(API keys, Hugging Face terms, sign-ins).
"""
import asyncio, importlib.util, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "mcp"))
import hf as hfcli  # noqa: E402  (tools/ is on the path; main() has its own local `hf`)
WIN = os.name == "nt"
results = []  # (status, item, cost, fix)
LITE = False  # set from FORGE_LEVEL in .env
FULL_ONLY = ("Indic Parler", "Dia2", "llama.cpp", "ComfyUI", "SDXL", "FLUX", "Wan ", "SNAC", "Orpheus", "HF_TOKEN")


def add(ok, item, cost, fix, required=True):
    if LITE and any(k in item for k in FULL_ONLY):
        results.append(("SKIP", f"{item} (Full level only)", "", ""))
        return True
    results.append(("OK" if ok else "MISSING" if required else "WARN", item, "" if ok else cost, "" if ok else fix))
    return ok


def env_file():
    path = ROOT / ".env"
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            m = re.match(r"^\s*([A-Z_]+)\s*=\s*(.*?)\s*$", line)
            if m:
                out[m[1]] = m[2]
    return out


def chrome():
    if WIN:
        bases = [os.environ.get(k, "") for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        return any(Path(b, "Google", "Chrome", "Application", "chrome.exe").exists() for b in bases if b)
    return bool(shutil.which("google-chrome") or Path("/Applications/Google Chrome.app").exists())


def run(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def first(pattern, base):
    hits = sorted(Path(base).glob(pattern)) if Path(base).exists() else []
    return hits[0] if hits else None


def hf_cached(repo, hf_home):
    snap = Path(hf_home, "hub", "models--" + repo.replace("/", "--"), "snapshots")
    return snap.exists() and any(f.is_file() for f in snap.rglob("*"))


def under(path, data):
    try:
        return Path(path).resolve().is_relative_to(Path(data).resolve())
    except (OSError, ValueError):
        return False


def esc(path):
    return str(path).replace("\\", "\\\\")  # backslashes escaped for JSON and TOML strings


def mcp_config(template, data, pexels):
    """One tool's MCP config: our stock MCPs + 4 browsers, real paths filled in; Pexels only when a key exists."""
    text = template.read_text(encoding="utf-8").replace("{FORGE_DATA_DIR}", esc(data)).replace("{FORGE_ROOT}", esc(ROOT))
    if not pexels:
        return text
    py, mcp = esc(Path(data) / "venv" / "Scripts" / "python.exe"), esc(ROOT / "tools" / "mcp" / "pexels_mcp.py")
    if template.suffix == ".toml":
        return text + f'\n[mcp_servers.pexels]\ncommand = "{py}"\nargs = ["{mcp}"]\n'
    entry = f'"pexels": {{"type": "local", "command": ["{py}", "{mcp}"]}},' if template.suffix == ".jsonc" else \
        f'"pexels": {{"command": "{py}", "args": ["{mcp}"]}},'
    key = '"mcp": {' if template.suffix == ".jsonc" else '"mcpServers": {'
    return text.replace(key, key + "\n    " + entry, 1)


async def mcp_live(server, tool, args):
    """Start one of our MCP servers, list its tools and run one search. Returns (ok, note)."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "tools" / "mcp" / server)], cwd=str(ROOT),
                                    env=dict(os.environ))  # keep proxy and certificate settings
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            await s.list_tools()
            res = await s.call_tool(tool, args)
            text = res.content[0].text if res.content else ""
            if res.is_error:
                return False, text[:160]
            data = json.loads(text)
            return len(data.get("candidates", [])) > 0, f"{data.get('total', 0)} results"


def main(fix):
    env = env_file()
    if fix and not (ROOT / ".env").exists():
        shutil.copy(ROOT / ".env.example", ROOT / ".env")
        env = env_file()

    # 1. data drive: everything Content Forge installs lives under FORGE_DATA_DIR, never on C:
    data = env.get("FORGE_DATA_DIR", "")
    ok_data = bool(data) and Path(data).exists() and not data.lower().startswith("c:")
    add(ok_data, "FORGE_DATA_DIR set, exists, not on C:", f"'{data}' is empty, missing or on C:",
        "set FORGE_DATA_DIR in .env to the data folder (e.g. S:\\ContentForge)")
    if not ok_data:
        return report()
    D = Path(data)
    global LITE
    LITE = env.get("FORGE_LEVEL", "full").lower() == "lite"
    results.append(("OK", f"Level: {'Lite' if LITE else 'Full'} (FORGE_LEVEL in .env)", "", ""))
    add(under(sys.executable, D), "This check runs on Content Forge's own Python (in FORGE_DATA_DIR)",
        f"running on {sys.executable}: package and GPU lines below describe the wrong Python",
        f"run {D}\\venv\\Scripts\\python.exe tools/setup_check.py")
    for name, sub in (("HF_HOME", "hf"), ("TORCH_HOME", "models\\torch"), ("U2NET_HOME", "models\\u2net"),
                      ("HYPERFRAMES_CACHE_DIR", "cache\\hyperframes")):
        os.environ.setdefault(name, str(D / sub))  # the tools use the same locations at run time
    free = shutil.disk_usage(D).free / 1e9
    add(free >= 15, "Free space on the data drive (15 GB+)", f"only {free:.0f} GB free: renders and model fills may fail",
        "free space on that drive")

    # 2. Python, GPU, packages
    add(sys.version_info[:2] == (3, 12), "Python 3.12", f"Python {sys.version.split()[0]}: Kokoro and other voice packages need 3.12",
        "run setup/windows/2_base.ps1")
    gpu = None
    if importlib.util.find_spec("torch"):
        import torch
        gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    add(bool(gpu), f"PyTorch with CUDA ({gpu or 'no GPU seen'})", "AI steps run on the CPU: image/video fills impossible, voices slow",
        "run setup/windows/2_base.ps1 (installs the CUDA build)", required=not LITE)
    mods = {"mcp": "mcp", "httpx": "httpx", "dotenv": "python-dotenv", "jsonschema": "jsonschema", "cv2": "opencv-python",
            "PIL": "Pillow", "numpy": "numpy", "jinja2": "jinja2", "yt_dlp": "yt-dlp", "faster_whisper": "faster-whisper",
            "pyloudnorm": "pyloudnorm", "librosa": "librosa", "soundfile": "soundfile", "edge_tts": "edge-tts", "huggingface_hub": "huggingface-hub",
            "open_clip": "open_clip_torch", "rembg": "rembg", "sam2": "sam2", "simple_lama_inpainting": "simple-lama-inpainting",
            "kokoro": "kokoro", "snac": "snac"}
    missing = [pkg for mod, pkg in mods.items() if importlib.util.find_spec(mod) is None]
    add(not missing, "Python packages", f"missing {', '.join(missing)}", "run setup/windows/2_base.ps1")
    for venv, mod, what in (("venv-parler", "parler_tts", "Hindi/Hinglish voice (Indic Parler-TTS)"),
                            ("venv-dia2", "dia2", "Dialogue voice (Dia2)")):
        py = D / venv / ("Scripts/python.exe" if WIN else "bin/python")
        code, out = run([str(py), "-c", f"import {mod}"], 300) if py.exists() else (1, "venv missing")
        err = out.strip().splitlines()[-1][:120] if out.strip() else "no output"
        add(code == 0, what, f"{venv} cannot import {mod} ({err})", "run setup/windows/2_base.ps1", required=venv == "venv-parler")

    # 3. programs
    node = run(["node", "--version"])[1]
    m = re.search(r"v(\d+)\.(\d+)", node)
    add(bool(m and (int(m[1]), int(m[2])) >= (22, 19)), f"Node.js 22.19+ ({node or 'none'})", "HyperFrames cannot render",
        "winget install OpenJS.NodeJS.LTS")
    add(bool(shutil.which("ffmpeg") and shutil.which("ffprobe")), "ffmpeg + ffprobe", "no cutting, encoding or checks",
        "winget install Gyan.FFmpeg")
    add(bool(shutil.which("npx")) and chrome(), "Browsers for sourcing (Playwright MCP on Google Chrome)",
        "Pexels, Mixkit and the browser-only sites cannot be searched", "install Google Chrome and Node.js")
    add(bool(shutil.which("git")), "git", "custom nodes and repos cannot be fetched", "winget install Git.Git")
    hf_cli = D / "node" / "node_modules" / ".bin" / ("hyperframes.cmd" if WIN else "hyperframes")
    add(hf_cli.exists(), "HyperFrames CLI (local install)", "no editing or rendering", "run setup/windows/2_base.ps1")
    add(bool(first("**/chrome-headless-shell*", D / "cache" / "hyperframes")), "HyperFrames render browser",
        "renders fail until the browser is downloaded", f"{hf_cli} browser ensure")
    add(hf_cli.exists() and hfcli.telemetry_saved_off(), "HyperFrames telemetry off (saved setting)",
        "agents that run the CLI themselves would send usage events", f"{hf_cli} telemetry disable")
    add((D / "node" / "node_modules" / "lottie-web").exists(), "lottie-web (overlays)", "no Lottie overlays",
        "run setup/windows/2_base.ps1", required=False)
    icons = all((D / "node" / "node_modules" / p).exists() for p in ("@phosphor-icons/core", "lucide-static"))
    add(icons, "Icons (Phosphor, Lucide) and fonts", "captions and graphics fall back to system fonts and no icons",
        "run setup/windows/2_base.ps1", required=False)
    exe = ".exe" if WIN else ""
    for item, pat, cost, req in (("Real-ESRGAN (upscale)", f"realesrgan/**/realesrgan-ncnn-vulkan{exe}", "no upscaling of low-res stock", True),
                                 ("RIFE (slow motion)", f"rife/**/rife-ncnn-vulkan{exe}", "no smooth slow motion", True),
                                 ("llama.cpp server (Orpheus voice)", f"llama/**/llama-server{exe}", "no Orpheus voice", False)):
        add(bool(first(pat, D / "bin")), item, cost, "run setup/windows/2_base.ps1", required=req)
    for name, cmd in (("Claude Code", "claude"), ("Codex CLI", "codex")):
        add(bool(shutil.which(cmd)), name, f"{name} runs are not possible on this PC", f"install {name}", required=False)
    skills = [p for p in (ROOT / ".agents" / "skills", ROOT / ".claude" / "skills") if p.exists()]
    add(any("hyperframes" in str(s).lower() for p in skills for s in p.iterdir()), "HyperFrames agent skills",
        "the editor works without the official HyperFrames guidance", "npx skills add heygen-com/hyperframes (in this folder)",
        required=False)

    # 4. ComfyUI and models (all under the data drive)
    comfy = D / "comfyui" / "ComfyUI_windows_portable"
    add((comfy / "python_embeded").exists(), "ComfyUI portable", "no local image or video generation", "run setup/windows/3_comfyui.ps1")
    add((comfy / "ComfyUI" / "custom_nodes" / "ComfyUI-GGUF").exists(), "ComfyUI-GGUF node", "GGUF models cannot load",
        "run setup/windows/3_comfyui.ps1")
    add((comfy / "ComfyUI" / "custom_nodes" / "comfyui-manager").exists(), "ComfyUI-Manager", "nodes are installed by hand",
        "run setup/windows/3_comfyui.ps1", required=False)
    cm = comfy / "ComfyUI" / "models"
    for item, rel, cost, req in (
            ("SDXL base (storyboards)", "checkpoints/sd_xl_base_1.0.safetensors", "no storyboard frames", True),
            ("FLUX.1 schnell GGUF (still fills)", "unet/flux1-schnell-Q4_K_S.gguf", "no AI still fills", True),
            ("FLUX text encoder T5", "text_encoders/t5-v1_1-xxl-encoder-Q5_K_M.gguf", "FLUX cannot run", True),
            ("FLUX text encoder CLIP-L", "text_encoders/clip_l.safetensors", "FLUX cannot run", True),
            ("FLUX VAE", "vae/ae.safetensors", "FLUX cannot run", True),
            ("Wan 2.2 TI2V-5B GGUF (image to video)", "unet/Wan2.2-TI2V-5B-Q4_K_M.gguf", "no AI gap shots", True),
            ("Wan 2.2 VAE", "vae/VAE/Wan2.2_VAE.safetensors", "Wan cannot run", True),
            ("Wan text encoder UMT5", "text_encoders/umt5-xxl-encoder-Q5_K_M.gguf", "Wan cannot run", True)):
        add((cm / rel).exists(), item, cost, "run setup/windows/4_models.ps1", required=req)
    hf = os.environ["HF_HOME"]
    for item, repo, cost, req in (
            ("CLIP ViT-B-32 (pre-ranking)", "laion/CLIP-ViT-B-32-laion2B-s34B-b79K", "candidates are not pre-ranked", True),
            ("SAM 2.1 small (masks)", "facebook/sam2.1-hiera-small", "no masks for compositing", True),
            ("Kokoro-82M (English voice)", "hexgrad/Kokoro-82M", "no English voiceover", True),
            ("Indic Parler-TTS (Hindi/Hinglish voice)", "ai4bharat/indic-parler-tts", "no Hindi or Hinglish voiceover", True),
            ("faster-whisper small (timing check)", "Systran/faster-whisper-small", "captions are not timed against speech", True),
            ("SNAC decoder (Orpheus)", "hubertsiuzdak/snac_24khz", "no Orpheus voice", False),
            ("Dia2-1B (dialogue voice)", "nari-labs/Dia2-1B", "no Dia2 voice", False)):
        add(hf_cached(repo, hf), item, cost, "run setup/windows/4_models.ps1", required=req)
    add(bool(first("**/*.gguf", D / "models" / "orpheus")), "Orpheus 3B GGUF", "no Orpheus voice",
        "run setup/windows/4_models.ps1", required=False)
    add(bool(first("**/u2net.onnx", os.environ["U2NET_HOME"])), "rembg u2net (cut-outs)", "no background removal",
        "run setup/windows/4_models.ps1")
    add(bool(first("**/big-lama*", os.environ["TORCH_HOME"])), "big-lama (object removal)", "no object removal",
        "run setup/windows/4_models.ps1")

    # 5. keys
    def key(name):
        return bool(os.environ.get(name) or env.get(name))
    add(key("PEXELS_API_KEY"), "PEXELS_API_KEY (optional; new keys paused)", "Pexels is searched through the browser instead",
        "add a key to .env if Pexels opens key issuance again", required=False)
    for name, cost in (("PIXABAY_API_KEY", "no Pixabay search"),
                       ("FREESOUND_API_KEY", "no Freesound search"), ("UNSPLASH_ACCESS_KEY", "no Unsplash search"),
                       ("HF_TOKEN", "the gated models (Indic Parler-TTS, FLUX VAE) cannot download")):
        add(key(name), name, cost, "add it to .env (see README > Setup)")
    has_id, has_token = key("FREESOUND_CLIENT_ID"), (D / "secrets" / "freesound_token.json").exists()
    add(has_id and has_token, "Freesound OAuth2 (full-quality sounds)", "only mp3 previews of sounds are downloaded",
        "run the one-time sign-in: python tools/mcp/freesound_mcp.py login" if has_id else
        "add FREESOUND_CLIENT_ID to .env, then run python tools/mcp/freesound_mcp.py login", required=False)
    add(key("SMITHSONIAN_API_KEY"), "SMITHSONIAN_API_KEY (optional)", "Smithsonian Open Access is searched by browser",
        "add an api.data.gov key to .env", required=False)

    # 6. our MCPs: start each and run one real search
    if importlib.util.find_spec("mcp"):
        for server, tool, args, keyname in (("pixabay_mcp.py", "search_videos", {"query": "city traffic", "per_page": 3}, "PIXABAY_API_KEY"),
                                            ("pexels_mcp.py", "search_videos", {"query": "city traffic", "per_page": 3}, "PEXELS_API_KEY"),
                                            ("freesound_mcp.py", "search_sounds", {"query": "traffic", "page_size": 3}, "FREESOUND_API_KEY")):
            if not key(keyname):
                continue
            try:
                ok, note = asyncio.run(mcp_live(server, tool, args))
            except Exception as e:  # server did not start
                ok, note = False, str(e)[:160]
            add(ok, f"MCP {server[:-7]} answers a live search ({note})", "this source is not searched",
                "check the key in .env and the internet connection")
    for tpl, out, label in (("claude-code/mcp.json", ".mcp.json", "Claude Code"),
                            ("opencode/opencode.jsonc", "opencode.jsonc", "OpenCode"),
                            ("codex/config.toml", ".codex/config.toml", "Codex CLI"),
                            ("gemini/settings.json", ".gemini/settings.json", "Gemini CLI"),
                            ("claude-code/mcp.json", ".agents/mcp_config.json", "Antigravity CLI")):  # same mcpServers format
        out = ROOT / out
        want = mcp_config(ROOT / "setup" / tpl, D, key("PEXELS_API_KEY"))
        if fix and (not out.exists() or out.read_text(encoding="utf-8") != want):
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(want, encoding="utf-8")
        add(out.exists() and out.read_text(encoding="utf-8") == want, f"{label} MCP config ({out.relative_to(ROOT)})",
            f"stock MCPs and browsers are not loaded in {label}", "python tools/setup_check.py --fix", required=label == "Claude Code")
    cx = list((ROOT / "setup/codex/agents").glob("*.toml"))
    if fix and cx:
        (ROOT / ".codex/agents").mkdir(parents=True, exist_ok=True)
        for f in cx:
            shutil.copy(f, ROOT / ".codex/agents" / f.name)
    add(all((ROOT / ".codex/agents" / f.name).exists() and (ROOT / ".codex/agents" / f.name).read_bytes() == f.read_bytes()
            for f in cx), f"Codex CLI team files ({len(cx)} in .codex/agents, models from the profile)",
        "Codex runs every role on the session model", "python tools/setup_check.py --fix", required=False)
    ag = list((ROOT / "setup/antigravity/agents").glob("*.md"))
    if fix and ag:
        (ROOT / ".agents/agents").mkdir(parents=True, exist_ok=True)
        for f in ag:
            shutil.copy(f, ROOT / ".agents/agents" / f.name)
    add(all((ROOT / ".agents/agents" / f.name).exists() and (ROOT / ".agents/agents" / f.name).read_bytes() == f.read_bytes()
            for f in ag), f"Antigravity CLI team files ({len(ag)} in .agents/agents, model tiers from the profile)",
        "Antigravity runs every role in the main session", "python tools/setup_check.py --fix", required=False)
    team = list((ROOT / "setup/claude-code/agents").glob("*.md"))
    if fix and team:
        (ROOT / ".claude/agents").mkdir(parents=True, exist_ok=True)
        for f in team:
            shutil.copy(f, ROOT / ".claude/agents" / f.name)
    same = all((ROOT / ".claude/agents" / f.name).exists() and
               (ROOT / ".claude/agents" / f.name).read_bytes() == f.read_bytes() for f in team)
    add(same, f"Claude Code team files ({len(team)} in .claude/agents)", "Claude Code cannot start the Part 1 workers",
        "python tools/setup_check.py --fix", required=False)
    py = str(Path(data) / "venv" / "Scripts" / "python.exe").replace("\\", "/")
    want = (ROOT / "setup/claude-code/settings.json").read_text(encoding="utf-8") \
        .replace("{FORGE_DATA_DIR}", esc(data)).replace("{PY}", py)
    out = ROOT / ".claude/settings.json"
    if fix and (not out.exists() or out.read_text(encoding="utf-8") != want):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(want, encoding="utf-8")
    add(out.exists() and out.read_text(encoding="utf-8") == want, "Claude Code permissions (.claude/settings.json)",
        "every write to the run folder and every tool run stops for an approval", "python tools/setup_check.py --fix",
        required=False)

    # 7. Content Radar (input runs and reused tools)
    radar = Path(env.get("CONTENT_RADAR_DIR") or ROOT.parent / "04 Agent 1 Content Benchmark")
    tools = all((radar / p).exists() for p in ("tools/frames.py", "tools/measure.py", "tools/validate.py", "report_kit"))
    add(tools, f"Content Radar tools ({radar.name})", "frames, measures, validation and the report kit cannot be reused",
        "set CONTENT_RADAR_DIR in .env to the Content Radar folder")
    add(bool(first("runs/*/recommendations.json", radar)), "A finished Content Radar run", "nothing to produce from",
        "finish a Content Radar run first")
    # Content Radar's 54 parameters and shot/layer/asset lists, copied into knowledge/radar/ so this folder stands
    # alone; a copy that no longer matches Content Radar's would plan with outdated names.
    drift = [f for f in ("parameters.json", "parameters.md", "breakdown.json")
             if (radar / "knowledge" / f).exists() and (not (ROOT / "knowledge/radar" / f).exists()
                 or (radar / "knowledge" / f).read_bytes() != (ROOT / "knowledge/radar" / f).read_bytes())]
    if fix and drift:
        (ROOT / "knowledge/radar").mkdir(parents=True, exist_ok=True)
        for f in drift:
            shutil.copy(radar / "knowledge" / f, ROOT / "knowledge/radar" / f)
        drift = []
    add(not drift, "Content Radar knowledge copy (knowledge/radar/) matches Content Radar",
        f"{', '.join(drift)} differ: plans use outdated parameter, shot or layer names",
        "python tools/setup_check.py --fix (copies Content Radar's files over)", required=False)

    # 8. internet
    if importlib.util.find_spec("httpx"):
        import httpx
        down = []
        for name, url in (("Pexels", "https://api.pexels.com/v1/"), ("Pixabay", "https://pixabay.com/api/"),
                          ("Freesound", "https://freesound.org/apiv2/"), ("Openverse", "https://api.openverse.org/v1/"),
                          ("Hugging Face", "https://huggingface.co")):
            try:
                httpx.get(url, timeout=15)
            except httpx.HTTPError:
                down.append(name)
        add(not down, "Internet: stock APIs and Hugging Face", f"cannot reach {', '.join(down)}", "check the connection, VPN or firewall")
    return report()


def report():
    width = max(len(r[1]) for r in results)
    for status, item, cost, todo in results:
        line = f"{status:8} {item:{width}}"
        if cost:
            line += f"  - {cost}. Fix: {todo}"
        print(line)
    ready = not any(r[0] == "MISSING" for r in results)
    print("\nREADY" if ready else "\nNOT READY: fix the MISSING lines first")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main("--fix" in sys.argv[1:]))
