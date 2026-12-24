"""Fill gaps (Part 3 skill 13): AI fills and stylised clips, made only on this PC through ComfyUI (Rs 0).

  python tools/fill.py smoke [--seconds 2]
      FLUX still + Wan clip with a fixed prompt; times both. Writes <FORGE_DATA_DIR>/setup/smoke/.
  python tools/fill.py stills <run> A01 [--count 4] [--seed 20]
      first frames to choose from (about 45 s each) before the slow Wan step: assets/generated/A01_s<seed>.png.
      Put the chosen one in the recipe as still.file. Not a try.
  python tools/fill.py run <run> [--only A01]
      one new try for every asset in fill_recipe.json that has no passing or pending try.
  python tools/fill.py review <run> A01 pass|fail --note "what is wrong"
      the frame check (production note) and AI-look check verdict on the latest try.
  python tools/fill.py samples <clip> <out folder> --styles a,b,c [--seconds 3] [--prompt ..] [--motion ..]
      stylise one clip once per style (D3 samples); no run needed.

fill_recipe.json (in the run):
  {"A01": {"still": {"model": "flux", "prompt": "what the first frame shows"},   or {"model": "file", "file": "path in run"}
           "motion": "what moves in the shot", "seed": 7, "avoid": "extra words for what must not happen (optional)"},
   "A12": {"clip": "A05", "style": "anime-handdrawn", "fit": "convertible", "image_model": "sdxl",
           "prompt": "what the keyframe shows", "motion": "what moves", "seed": 3}}
The first form is for routes "AI from reference" and "fully AI"; the second for "stock + stylise" (clips of 3 s or less).
Every try is checked by `review`; two failed tries stop the asset: search stock again, else keep the edit stand-in.
Only local engines and models from APPROVED are used; a paid engine is refused on test runs.
"""
import argparse, json, math, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request, uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs  # noqa: E402
import storyboard  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / "workflows"
AI_ROUTES = ("AI from reference", "fully AI")
STYLISE_ROUTE = "stock + stylise"
APPROVED = {  # file name: (what it is, licence). A workflow naming any other model file fails check_models.
    "Wan2.2-TI2V-5B-Q4_K_M.gguf": ("Wan 2.2 TI2V-5B", "Apache 2.0"),
    "umt5-xxl-encoder-Q5_K_M.gguf": ("UMT5-XXL text encoder", "Apache 2.0"),
    "Wan2.2_VAE.safetensors": ("Wan 2.2 VAE", "Apache 2.0"),
    "flux1-schnell-Q4_K_S.gguf": ("FLUX.1 schnell", "Apache 2.0"),
    "t5-v1_1-xxl-encoder-Q5_K_M.gguf": ("T5 v1.1 XXL text encoder", "Apache 2.0"),
    "clip_l.safetensors": ("CLIP-L text encoder", "MIT"),
    "ae.safetensors": ("FLUX.1 schnell VAE", "Apache 2.0"),
    "sd_xl_base_1.0.safetensors": ("SDXL base 1.0", "CreativeML OpenRAIL++-M"),
}
MODEL_KEYS = ("unet_name", "clip_name", "clip_name1", "clip_name2", "vae_name", "ckpt_name")
WAN_FPS, OUT_FPS, MAX_TRIES, HANDLE, MAX_STYLISE_S = 24, 30, 2, 0.5, 3.0
SIZES = {"9:16": ((704, 1280), (1080, 1920)), "1:1": ((960, 960), (1080, 1080)), "16:9": ((1280, 704), (1920, 1080))}
WAN_NEGATIVE = ("blurry, low quality, distorted face, extra fingers, deformed hands, warped text, logo, watermark, "
                "subtitles, flicker, morphing, static frame, oversaturated")


def jload(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def jsave(p, d):
    Path(p).write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def ffmpeg(args, cwd=None):
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise RuntimeError(f"ffmpeg failed: {p.stderr.strip()[-600:]}")


def video_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


# ---------- workflows ----------

def check_models(wf):
    """Model files a workflow names that are not on the approved list."""
    return [v for n in wf.values() if isinstance(n, dict) for k, v in n.get("inputs", {}).items()
            if k in MODEL_KEYS and Path(str(v).replace("\\", "/")).name not in APPROVED]


def workflow(name, **params):
    wf = json.loads((WORKFLOWS / f"{name}.json").read_text(encoding="utf-8"))
    wf.pop("_about", None)
    bad = check_models(wf)
    if bad:
        raise RuntimeError(f"workflow {name} names models that are not approved: {bad}")
    for node in wf.values():
        for k, v in node["inputs"].items():
            if isinstance(v, str) and v.startswith("$"):
                node["inputs"][k] = params[v[1:]]
    return wf


def models_of(wf):
    names = [Path(str(v).replace("\\", "/")).name for n in wf.values() for k, v in n["inputs"].items() if k in MODEL_KEYS]
    return [{"file": f, "model": APPROVED[f][0], "licence": APPROVED[f][1]} for f in names]


# ---------- ComfyUI ----------

def api(path, data=None, timeout=60):
    req = urllib.request.Request(storyboard.COMFY_URL + path, data=data,
                                 headers={"Content-Type": "application/json"} if data is not None else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def resolve_names(wf):
    """Match each model name to the file ComfyUI lists (it lists sub-folders with the OS separator, e.g. VAE\\x)."""
    for node in wf.values():
        for k, v in node["inputs"].items():
            if k not in MODEL_KEYS:
                continue
            info = json.loads(api(f"/object_info/{node['class_type']}"))[node["class_type"]]["input"]["required"][k][0]
            hit = [c for c in info if Path(c.replace("\\", "/")).name.lower() == str(v).lower()]
            if not hit:
                raise RuntimeError(f"ComfyUI does not list {v} for {node['class_type']} (have {info[:6]})")
            node["inputs"][k] = hit[0]


def upload(path):
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{Path(path).name}\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + Path(path).read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(storyboard.COMFY_URL + "/upload/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["name"]


def generate(wf, out_dir, image=None, timeout=3600):
    """Queue a workflow, wait for it, save its output images as out_dir/0001.png ... Returns the paths."""
    if image is not None:
        name = upload(image)
        for node in wf.values():
            if node["class_type"] == "LoadImage":
                node["inputs"]["image"] = name
    resolve_names(wf)
    pid = json.loads(api("/prompt", json.dumps({"prompt": wf}).encode()))["prompt_id"]
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        time.sleep(3)
        hist = json.loads(api(f"/history/{pid}")).get(pid)
        if not hist:
            continue
        status = hist.get("status", {})
        if status.get("status_str") == "error":
            msgs = [m for m in status.get("messages", []) if m[0] == "execution_error"]
            raise RuntimeError(f"ComfyUI error: {msgs[0][1].get('exception_message', '')[:300] if msgs else 'see the ComfyUI log'}")
        imgs = [i for o in hist.get("outputs", {}).values() for i in o.get("images", [])]
        if imgs:
            out_dir.mkdir(parents=True, exist_ok=True)
            paths = []
            for n, img in enumerate(imgs, 1):
                q = urllib.parse.urlencode({k: img[k] for k in ("filename", "subfolder", "type")})
                p = out_dir / f"{n:04d}.png"
                p.write_bytes(api(f"/view?{q}"))
                paths.append(p)
            return paths
    raise TimeoutError(f"ComfyUI job not done after {timeout // 60} minutes")


@contextmanager
def comfy():
    proc = None
    if not storyboard.comfy_up():
        proc = storyboard.start_comfy("comfyui_fill.log")
        if proc is None:
            raise RuntimeError("ComfyUI is not running and did not start (see setup/logs/comfyui_fill.log)")
    try:
        yield
    finally:
        if proc:
            proc.terminate()


# ---------- the three jobs ----------

def still(prompt, size, seed, out_png):
    wf = workflow("flux_still", PROMPT=prompt, WIDTH=size[0], HEIGHT=size[1], SEED=seed, PREFIX="forge_still")
    with tempfile.TemporaryDirectory() as t:
        shutil.copy(generate(wf, Path(t))[0], out_png)
    return models_of(wf)


def restyle(model, src_png, prompt, negative, size, seed, denoise, out_png):
    name = {"sdxl": "stylise_sdxl", "flux": "stylise_flux"}[model]
    wf = workflow(name, PROMPT=prompt, NEGATIVE=negative, IMAGE="", WIDTH=size[0], HEIGHT=size[1], SEED=seed,
                  DENOISE=denoise, PREFIX="forge_style")
    with tempfile.TemporaryDirectory() as t:
        shutil.copy(generate(wf, Path(t), image=src_png)[0], out_png)
    return models_of(wf)


def animate(first_png, motion, negative, seconds, seed, size, out_mp4, lut=None, steps=20):
    """Wan image-to-video from a first frame; the clip comes out at 30 fps, master size, `seconds` long."""
    (w, h), (W, H) = size
    frames = 4 * math.ceil(seconds * WAN_FPS / 4) + 1
    wf = workflow("wan_ti2v_5b", PROMPT=motion, NEGATIVE=negative, IMAGE="", WIDTH=w, HEIGHT=h, FRAMES=frames, SEED=seed,
                  STEPS=steps, PREFIX="forge_wan")
    with tempfile.TemporaryDirectory() as t:
        generate(wf, Path(t), image=first_png)
        if lut:  # copied next to the frames: a drive letter in a filter path breaks ffmpeg's option parsing
            shutil.copy(lut, Path(t) / "look.cube")
        vf = f"fps={OUT_FPS},scale={W}:{H}:flags=lanczos" + (",lut3d=look.cube" if lut else "")
        ffmpeg(["-framerate", str(WAN_FPS), "-i", "%04d.png", "-vf", vf, "-t", f"{seconds:.3f}", "-an",
                "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(Path(out_mp4).resolve())], cwd=t)
    return models_of(wf)


def style_of(sid):
    styles = jload(ROOT / "knowledge" / "styles.json")
    hit = [s for s in styles["styles"] if s["id"] == sid]
    if not hit:
        raise RuntimeError(f"unknown style {sid!r}")
    return hit[0]


def stylise_clip(clip, style, out_mp4, seed, image_model, prompt, motion, size, max_s=MAX_STYLISE_S):
    """Keyframe from the clip, restyled, then animated with Wan. Clips over max_s are refused (they drift)."""
    secs = video_seconds(clip)
    if secs > max_s + 1e-3:
        raise RuntimeError(f"{Path(clip).name} is {secs:.2f} s: stylise works on clips of {max_s:g} s or less")
    if not style.get("stylise"):
        raise RuntimeError(f"style {style['id']} is a grade, not a stylise: treat-assets does it")
    keys, neg = ", ".join(style["prompt_keywords"]), ", ".join(style["avoid_keywords"])
    with tempfile.TemporaryDirectory() as t:
        key, styled = Path(t) / "key.png", Path(out_mp4).with_suffix(".key.png")
        ffmpeg(["-i", str(clip), "-frames:v", "1", str(key)])
        m1 = restyle(image_model, key, f"{keys}, {prompt}", neg, size[0], seed, 0.6, styled)
        m2 = animate(styled, f"{motion}, {keys}", f"{neg}, {WAN_NEGATIVE}", secs, seed, size, out_mp4)
    return m1 + m2, secs


# ---------- run: recipe, tries, review ----------

def load(run):
    run = Path(run)
    plan, state = jload(run / "plan.json"), jload(run / "state.json", {})
    return run, plan, state, jload(run / "fill_recipe.json", {}), jload(run / "generated.json", {"items": []})


def check_asset(aid, rec, asset, state):
    """Why this recipe entry may not run (None when it may)."""
    if asset is None:
        return f"{aid} is not in plan.json"
    if rec.get("engine", "local") != "local":
        return (f"{aid}: paid AI refused on test runs" if state.get("run_type") == "test"
                else f"{aid}: only local engines are set up; a paid engine needs an approved cap")
    route = asset["route"]
    if route not in AI_ROUTES + (STYLISE_ROUTE,):
        return f"{aid}: route is {route!r}; fill-gaps only makes AI routes and stock + stylise (made in edit comes first)"
    if route == STYLISE_ROUTE and rec.get("fit") != "convertible":
        return f"{aid}: the clip is not marked convertible for this style (poor stock is not converted)"
    if route == STYLISE_ROUTE and style_of(rec["style"]).get("status") == "held":
        return f"{aid}: {style_of(rec['style'])['name']} is held back (knowledge/styles.json); 'fill.py samples' can still try it"
    return None


def new_try(run, plan, rec, asset, item):
    aid, n = asset["id"], len(item["tries"]) + 1
    size = SIZES[plan["master_format"]]
    seed = int(rec.get("seed", 1)) + n - 1
    out = run / "assets" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    mp4 = out / f"{aid}_t{n}.mp4"
    shot = next(s for s in plan["shots"] if s["id"] == asset["shot"])
    t0 = time.monotonic()
    with jobs.slot(run, "gpu", f"fill {aid} try {n}"):
        if asset["route"] == STYLISE_ROUTE:
            treat = jload(run / "treat.json", {"items": []})
            clip = next((run / i["out"] for i in treat["items"] if i["asset"] == rec["clip"]), None)
            if clip is None:
                raise RuntimeError(f"{aid}: {rec['clip']} has no treated clip (run treat.py first)")
            style = style_of(rec["style"])
            models, secs = stylise_clip(clip, style, mp4, seed, rec.get("image_model", "sdxl"), rec.get("prompt", ""),
                                        rec["motion"], size)
            prompt, first = rec["motion"], f"assets/generated/{mp4.stem}.key.png"
        else:
            secs = round(shot["end_s"] - shot["start_s"] + HANDLE, 3)
            style = style_of(plan.get("style", "cinematic"))
            keys = ", ".join(style["prompt_keywords"])
            st = rec["still"]
            if st["model"] == "flux" and st.get("file"):  # chosen from `stills`
                png, models = run / st["file"], models_of(workflow("flux_still", PROMPT="", WIDTH=0, HEIGHT=0, SEED=0, PREFIX=""))
            elif st["model"] == "flux":
                png = out / f"{aid}_t{n}_still.png"
                models = still(f"{st['prompt']}, {keys}", size[0], seed, png)
            else:
                png, models = run / st["file"], []
            lut = run / "assets" / "treated" / "look.cube" if not style.get("stylise") else None
            avoid = ", ".join(([rec["avoid"]] if rec.get("avoid") else []) + style["avoid_keywords"] + [WAN_NEGATIVE])
            models += animate(png, f"{rec['motion']}, {keys}", avoid, secs, seed, size, mp4, lut if lut and lut.exists() else None)
            prompt, first = rec["motion"], png.relative_to(run).as_posix()
    t = {"try": n, "seed": seed, "file": mp4.relative_to(run).as_posix(), "first_frame": first, "verdict": None,
         "note": "", "time_s": round(time.monotonic() - t0, 1), "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    item["tries"].append(t)
    names = sorted({m["model"] for m in models if "encoder" not in m["model"] and "VAE" not in m["model"]})
    item.update(status="review", file=t["file"], media="video", seconds=secs, synthetic=True,
                experimental=asset["route"] == STYLISE_ROUTE, model=" + ".join(names), models=models,
                licence=", ".join(sorted({m["licence"] for m in models})), seed=seed, prompt=prompt,
                still_prompt=(rec.get("still") or {}).get("prompt") or rec.get("prompt", ""), engine="local", cost_inr=0)
    return t


def cmd_stills(run, aid, count, seed):
    run, plan, state, recipe, _ = load(run)
    rec, asset = recipe.get(aid, {}), next((a for a in plan["assets"] if a["id"] == aid), None)
    problem = check_asset(aid, rec, asset, state)
    if problem:
        sys.exit(f"ERROR  {problem}")
    if (rec.get("still") or {}).get("model") != "flux":
        sys.exit(f"ERROR  {aid} has no FLUX still in fill_recipe.json")
    out, size = run / "assets" / "generated", SIZES[plan["master_format"]]
    out.mkdir(parents=True, exist_ok=True)
    keys = ", ".join(style_of(plan.get("style", "cinematic"))["prompt_keywords"])
    paths = [out / f"{aid}_s{n}.png" for n in range(seed, seed + count)]
    with comfy(), jobs.slot(run, "gpu", f"stills {aid}"):
        for n, png in enumerate(paths, seed):
            still(f"{rec['still']['prompt']}, {keys}", size[0], n, png)
            print(f"OK     {aid}: {png.relative_to(run).as_posix()} (seed {n})", flush=True)
    return paths


def cmd_run(run, only=None):
    run, plan, state, recipe, gen = load(run)
    assets = {a["id"]: a for a in plan["assets"]}
    items = {i["asset"]: i for i in gen["items"]}
    todo = [a for a in recipe if not only or a in only]
    problems = [p for p in (check_asset(a, recipe[a], assets.get(a), state) for a in todo) if p]
    if problems:
        sys.exit("ERROR  " + "\nERROR  ".join(problems))
    made = 0
    with comfy():
        for aid in todo:
            item = items.get(aid)
            if item is None:
                item = items[aid] = {"asset": aid, "route": assets[aid]["route"], "tries": []}
                gen["items"].append(item)
            fails = sum(t["verdict"] == "fail" for t in item["tries"])
            if item.get("status") == "pass":
                print(f"OK     {aid}: try {len(item['tries'])} passed review"); continue
            if fails >= MAX_TRIES:
                print(f"STOP   {aid}: failed review {fails} times. Search stock again (tools/source_search.py --only {aid}); "
                      f"if nothing fits, keep its stand_in in edit_recipe.json"); continue
            if item.get("status") == "review":
                print(f"WAIT   {aid}: try {len(item['tries'])} waits for review (tools/fill.py review)"); continue
            t = new_try(run, plan, recipe[aid], assets[aid], item)
            jsave(run / "generated.json", gen)
            made += 1
            print(f"OK     {aid}: try {t['try']} -> {t['file']} (seed {t['seed']}, {t['time_s']} s); review it next")
    jsave(run / "generated.json", gen)
    return made


def cmd_review(run, aid, verdict, note):
    run, plan, state, recipe, gen = load(run)
    item = next((i for i in gen["items"] if i["asset"] == aid), None)
    if item is None or not item["tries"]:
        sys.exit(f"ERROR  {aid} has no try to review")
    if verdict not in ("pass", "fail"):
        sys.exit("ERROR  verdict is pass or fail")
    if verdict == "fail" and not note:
        sys.exit("ERROR  a fail needs --note saying what is wrong")
    last = item["tries"][-1]
    last.update(verdict=verdict, note=note)
    fails = sum(t["verdict"] == "fail" for t in item["tries"])
    item["status"] = "pass" if verdict == "pass" else ("failed" if fails >= MAX_TRIES else "retry")
    if verdict == "pass":
        item["file"] = last["file"]
    jsave(run / "generated.json", gen)
    print(f"OK     {aid}: try {last['try']} {verdict}" + (f"; status {item['status']}" if verdict == "fail" else ""))


# ---------- smoke and samples ----------

def cmd_smoke(seconds):
    out = storyboard.data_dir() / "setup" / "smoke"
    out.mkdir(parents=True, exist_ok=True)
    size = SIZES["9:16"]
    rep = {"seconds": seconds, "size": list(size[0])}
    with comfy(), jobs.slot(out, "gpu", "smoke"):
        t0 = time.monotonic()
        still("a ceramic cup of masala chai on a wooden table by a window, morning light, steam, cinematic still",
              size[0], 11, out / "smoke_still.png")
        rep["flux_s"] = round(time.monotonic() - t0, 1)
        t0 = time.monotonic()
        animate(out / "smoke_still.png", "steam rises slowly from the cup, gentle handheld camera", WAN_NEGATIVE, seconds, 11,
                size, out / "smoke_wan.mp4")
        rep["wan_s"] = round(time.monotonic() - t0, 1)
    rep["clip_s"] = round(video_seconds(out / "smoke_wan.mp4"), 3)
    jsave(out / "smoke.json", rep)
    print(f"OK     FLUX still {rep['flux_s']} s; Wan {seconds:g} s clip {rep['wan_s']} s -> {out / 'smoke_wan.mp4'}")
    return rep


def cmd_samples(clip, out, styles, seconds, prompt, motion, image_model):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    size = SIZES["9:16"]
    with tempfile.TemporaryDirectory() as t:
        short = Path(t) / "clip.mp4"
        ffmpeg(["-i", str(clip), "-t", f"{seconds:.3f}", "-an", "-c:v", "libx264", "-crf", "16", str(short)])
        rep = []
        with comfy(), jobs.slot(out, "gpu", "stylise samples"):
            for sid in styles:
                t0 = time.monotonic()
                models, secs = stylise_clip(short, style_of(sid), out / f"{sid}.mp4", 5, image_model, prompt, motion, size)
                rep.append({"style": sid, "file": f"{sid}.mp4", "seconds": secs, "time_s": round(time.monotonic() - t0, 1),
                            "experimental": True, "synthetic": True, "models": models})
                print(f"OK     {sid}: {out / (sid + '.mp4')} ({rep[-1]['time_s']} s)")
    jsave(out / "samples.json", {"clip": str(clip), "items": rep})
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("smoke"); s.add_argument("--seconds", type=float, default=2.0)
    r = sub.add_parser("run"); r.add_argument("run"); r.add_argument("--only")
    c = sub.add_parser("stills"); c.add_argument("run"); c.add_argument("asset")
    c.add_argument("--count", type=int, default=4); c.add_argument("--seed", type=int, default=20)
    v = sub.add_parser("review"); v.add_argument("run"); v.add_argument("asset"); v.add_argument("verdict"); v.add_argument("--note", default="")
    m = sub.add_parser("samples"); m.add_argument("clip"); m.add_argument("out"); m.add_argument("--styles", required=True)
    m.add_argument("--seconds", type=float, default=3.0); m.add_argument("--prompt", default="")
    m.add_argument("--motion", default="gentle natural movement"); m.add_argument("--image-model", default="sdxl", choices=["sdxl", "flux"])
    a = ap.parse_args(argv)
    try:
        if a.cmd == "smoke":
            cmd_smoke(a.seconds)
        elif a.cmd == "run":
            cmd_run(a.run, a.only.split(",") if a.only else None)
        elif a.cmd == "stills":
            cmd_stills(a.run, a.asset, a.count, a.seed)
        elif a.cmd == "review":
            cmd_review(a.run, a.asset, a.verdict, a.note)
        else:
            cmd_samples(a.clip, a.out, a.styles.split(","), a.seconds, a.prompt, a.motion, a.image_model)
    except (RuntimeError, TimeoutError, OSError) as e:
        sys.exit(f"ERROR  {e}")


if __name__ == "__main__":
    main()
