"""Storyboard (Part 1): one rough frame per shot of plan.json, then one board image for Approval 1.

  python tools/storyboard.py <run folder> [--kind auto|sdxl|reference] [--shots SH01,SH03]

Full level (kind sdxl): each shot's prompt from storyboard/prompts.json ({"SH01": "what the frame shows", ...})
is drawn by SDXL through ComfyUI's local API as a rough frame in the run's style. ComfyUI is started headless if it is not
already running, and stopped again afterwards. A shot that fails falls back to a reference frame.
Lite level (kind reference): the main asset's best probe thumbnail, else its brand kit image, else a layout
sketch that names the shot's layers.

Writes storyboard/SH01.png ..., storyboard/board.jpg and each shot's `storyboard` entry in plan.json.
"""
import argparse, hashlib, json, os, subprocess, sys, textwrap, time, urllib.parse, urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
COMFY_URL = "http://127.0.0.1:8188"
CKPT = "sd_xl_base_1.0.safetensors"
SDXL_SIZE = {"9:16": (768, 1344), "1:1": (1024, 1024), "4:5": (896, 1152), "16:9": (1344, 768)}
PAPER, INK, MUTED, RULE = "#F6F1E7", "#1C1B18", "#6B655A", "#D9D0BF"


def style_prompt(plan):
    """(prompt prefix, negative prompt) for the run's style: a rough frame in its look (its prompt keywords; its avoid
    keywords as the negative), Cinematic included, so Approval 1 shows the intended look."""
    styles = {x["id"]: x for x in json.loads((ROOT / "knowledge/styles.json").read_text(encoding="utf-8"))["styles"]}
    st = styles.get(plan.get("style", "cinematic"), styles["cinematic"])
    return ("rough storyboard frame, " + ", ".join(st["prompt_keywords"]) + ", simple composition, ",
            ", ".join(st["avoid_keywords"] + ["text", "letters", "caption", "watermark", "logo", "signature", "border"]))


def data_dir():
    from dotenv import dotenv_values
    env = dotenv_values(ROOT / ".env", encoding="utf-8-sig")
    return Path(os.environ.get("FORGE_DATA_DIR") or env.get("FORGE_DATA_DIR") or ROOT / "data")


# ---------- ComfyUI (Full level) ----------

def comfy_up():
    try:
        with urllib.request.urlopen(COMFY_URL + "/system_stats", timeout=3):
            return True
    except OSError:
        return False


def start_comfy(log_name="comfyui_storyboard.log"):
    """Start the portable ComfyUI headless on the data drive. Returns the process, or None if it is not installed."""
    base = data_dir() / "comfyui" / "ComfyUI_windows_portable"
    py = base / "python_embeded" / "python.exe"
    if not py.exists():
        print(f"WARN   ComfyUI not found at {base}")
        return None
    log = data_dir() / "setup" / "logs" / log_name
    log.parent.mkdir(parents=True, exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen([str(py), "-s", "ComfyUI/main.py", "--windows-standalone-build", "--disable-auto-launch",
                             "--port", "8188"], cwd=base, stdout=log.open("w"), stderr=subprocess.STDOUT, creationflags=flags)
    for _ in range(120):  # first start loads custom nodes; allow up to 4 minutes
        if comfy_up():
            return proc
        if proc.poll() is not None:
            break
        time.sleep(2)
    print(f"WARN   ComfyUI did not start (see {log})")
    proc.terminate()
    return None


def sdxl_frame(prompt, size, seed, prefix, negative):
    w, h = size
    wf = {"4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CKPT}},
          "5": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
          "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prefix + prompt, "clip": ["4", 1]}},
          "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["4", 1]}},
          "3": {"class_type": "KSampler", "inputs": {"seed": seed, "steps": 20, "cfg": 6.0, "sampler_name": "euler",
                                                     "scheduler": "normal", "denoise": 1.0, "model": ["4", 0],
                                                     "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
          "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
          "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "forge_storyboard", "images": ["8", 0]}}}
    req = urllib.request.Request(COMFY_URL + "/prompt", data=json.dumps({"prompt": wf}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        pid = json.loads(r.read())["prompt_id"]
    for _ in range(300):  # up to 10 minutes per frame (first frame loads the model)
        time.sleep(2)
        with urllib.request.urlopen(f"{COMFY_URL}/history/{pid}", timeout=30) as r:
            hist = json.loads(r.read()).get(pid)
        if not hist:
            continue
        if hist.get("status", {}).get("status_str") == "error":
            raise RuntimeError("ComfyUI reported an error for this frame")
        for out in hist.get("outputs", {}).values():
            for img in out.get("images", []):
                q = urllib.parse.urlencode({k: img[k] for k in ("filename", "subfolder", "type")})
                with urllib.request.urlopen(f"{COMFY_URL}/view?{q}", timeout=60) as r:
                    return r.read()
    raise TimeoutError("frame not ready after 10 minutes")


# ---------- reference frames and layout sketches (Lite level, or fallback) ----------

def font(size):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def sketch(shot, assets, size):
    """A plain card that names what the shot holds, layer by layer."""
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    w, h = size
    d.rectangle([8, 8, w - 9, h - 9], outline=MUTED, width=3)
    f, small = font(max(18, w // 22)), font(max(14, w // 30))
    y = h // 6
    d.text((w // 12, y), shot["summary"][:60], fill=INK, font=f)
    y += f.size * 2
    for a in assets:
        line = f"{a['layer'].split(' ')[0]}  {a['asset']}: {a['description']}"
        for part in textwrap.wrap(line, width=max(20, w // (small.size // 2 + 1)))[:2]:
            d.text((w // 12, y), part, fill=MUTED, font=small)
            y += int(small.size * 1.4)
        y += small.size // 2
    return img


def reference(shot, plan, brief, run, size):
    """(image, kind, source text) for a shot without an SDXL frame."""
    main = next((a for a in plan["assets"] if a["id"] == shot["main_asset"]), None)
    kit = {k["id"]: k for k in (brief or {}).get("brand_kit", [])}
    if main:
        for t in (main.get("probe") or {}).get("top", []):
            if t.get("thumb") and (run / t["thumb"]).is_file():
                try:
                    return ImageOps.fit(Image.open(run / t["thumb"]).convert("RGB"), size), "reference", f"{t['source']} {t['source_id']}"
                except OSError:  # not an image Pillow can read
                    continue
        k = kit.get(main.get("kit_ref"))
        if k and k.get("file") and (run / k["file"]).is_file():
            try:
                img = ImageOps.pad(Image.open(run / k["file"]).convert("RGB"), size, color="white")
                return img, "reference", f"brand kit {k['id']}"
            except OSError:  # e.g. an SVG logo
                pass
    own = [a for a in plan["assets"] if a["shot"] == shot["id"]]
    return sketch(shot, own, size), "sketch", "layout sketch"


# ---------- board ----------

def board(plan, run, title):
    shots = plan["shots"]
    first = Image.open(run / shots[0]["storyboard"]["frame"])
    cw = 300 if first.width <= first.height else 420
    ch = round(cw * first.height / first.width)
    cols = min(5 if cw == 300 else 3, len(shots))
    rows = -(-len(shots) // cols)
    pad, cap = 28, 150
    W, H = cols * cw + (cols + 1) * pad, 110 + rows * (ch + cap + pad)
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.text((pad, 34), title, fill=INK, font=font(30))
    d.line([pad, 92, W - pad, 92], fill=RULE, width=2)
    tags = {a["id"]: a for a in plan["assets"]}
    for i, s in enumerate(shots):
        x, y = pad + (i % cols) * (cw + pad), 110 + (i // cols) * (ch + cap + pad)
        img.paste(Image.open(run / s["storyboard"]["frame"]).convert("RGB").resize((cw, ch)), (x, y))
        d.rectangle([x, y, x + cw - 1, y + ch - 1], outline=RULE)
        d.text((x, y + ch + 10), f"{s['id']}  {s['start_s']:g}–{s['end_s']:g} s  {s['beat'].split(' ', 1)[1]}", fill=INK, font=font(19))
        ty = y + ch + 38
        for line in textwrap.wrap(s["summary"], width=cw // 9)[:3]:
            d.text((x, ty), line, fill=INK, font=font(16)); ty += 22
        m = tags.get(s["main_asset"], {})
        src = s["storyboard"].get("source") or s["storyboard"]["kind"]
        d.text((x, y + ch + cap - 28), f"{m.get('truth_tag', '')} · {m.get('route', '')} · {src}"[:cw // 7], fill=MUTED, font=font(14))
    out = run / "storyboard" / "board.jpg"
    img.save(out, quality=88)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--kind", choices=["auto", "sdxl", "reference"], default="auto")
    ap.add_argument("--shots", help="comma-separated shot ids (default: all)")
    args = ap.parse_args()
    run = Path(args.run)
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    state = json.loads((run / "state.json").read_text(encoding="utf-8")) if (run / "state.json").exists() else {}
    brief = json.loads((run / "brief.json").read_text(encoding="utf-8")) if (run / "brief.json").exists() else {}
    level = state.get("settings", {}).get("level", "full")
    kind = ("sdxl" if level == "full" else "reference") if args.kind == "auto" else args.kind
    size = SDXL_SIZE[plan["master_format"]]
    folder = run / "storyboard"
    folder.mkdir(exist_ok=True)
    prompts = json.loads((folder / "prompts.json").read_text(encoding="utf-8")) if (folder / "prompts.json").exists() else {}
    want = set(args.shots.split(",")) if args.shots else None
    proc = None
    if kind == "sdxl":
        missing = [s["id"] for s in plan["shots"] if (not want or s["id"] in want) and not prompts.get(s["id"])]
        if missing:
            print(f"ERROR  storyboard/prompts.json has no prompt for {missing}"); return 1
        if not comfy_up():
            proc = start_comfy()
            if proc is None:
                print("WARN   no ComfyUI: every shot gets a reference frame instead")
                kind = "reference"
    try:
        for s in plan["shots"]:
            if want and s["id"] not in want:
                continue
            frame = folder / f"{s['id']}.png"
            entry = None
            if kind == "sdxl":
                seed = int(hashlib.sha256(f"{run.name}{s['id']}".encode()).hexdigest()[:8], 16)
                try:
                    frame.write_bytes(sdxl_frame(prompts[s["id"]], size, seed, *style_prompt(plan)))
                    entry = {"frame": f"storyboard/{frame.name}", "kind": "sdxl", "prompt": prompts[s["id"]]}
                except (OSError, RuntimeError, TimeoutError, KeyError) as e:
                    print(f"WARN   {s['id']}: SDXL failed ({str(e)[:100]}), using a reference frame")
            if entry is None:
                img, k, src = reference(s, plan, brief, run, size)
                img.save(frame)
                entry = {"frame": f"storyboard/{frame.name}", "kind": k, "source": src}
            s["storyboard"] = entry
            print(f"OK     {s['id']} {entry['kind']}")
    finally:
        if proc:
            proc.terminate()
    (run / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    if all(s.get("storyboard") for s in plan["shots"]):
        title = f"{brief.get('brand', '')} · idea {brief.get('idea_number', '')} · plan v{plan['version']} · storyboard"
        print(f"OK     board {board(plan, run, title)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
