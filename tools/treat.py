"""Part 3 treat-assets: fit every picked visual (stock clip, stock photo, brand kit file) to the edit, without ever
changing an original. Writes assets/treated/<asset>_<size>.<ext> and treat.json (other sizes: treat_1x1.json, treat_16x9.json).

  python tools/treat.py <run>                    all picked visuals, master size (plan.master_format)
  python tools/treat.py <run> --size 1:1         another size (variants): a recipe box grows to the new shape, so
                                                 what it shows stays in the picture; a clip that cannot fill it is letterboxed
  python tools/treat.py <run> --only A03,A09     redo these assets only; the rest of treat.json is kept

What happens by default (the Treatment & AI-fill artist changes it per asset in <run>/treat_recipe.json):
  video   trim to the shot + 0.5 s handle (a clip shorter than that holds its last frame: never slowed unless asked),
          crop to the size's shape (centre, or "box"), scale, 30 fps, no sound
  photo   crop, scale (over 2x goes through Real-ESRGAN first), PNG
  grade   footage (Full frame, L1 Background, L4 People) gets the run look, assets/treated/look.cube;
          light plates (L9) and brand kit files never do
  kit     PNG at its own size: optional crop, non-AI paint-out (OpenCV inpaint, never on a watermark), cut-out (rembg)
  svg     copied as is
  pack    a "stock + real pack" clip also gets the real product (plan kit_ref), treated like any kit file

treat_recipe.json, per asset id (all keys optional):
  {"A05": {"use": "pick|backup", "in_s": 1.5, "box": [x, y, w, h], "rotate": 90, "blur": 24, "darken": 0.2, "grade": false},
   "A13": {"crop": [x, y, w, h], "remove": [{"box": [x, y, w, h], "why": "baked MIC labels", "white_only": false}],
           "cutout": true},
   "A08": {"in_s": 2, "pack": {"cutout": true}}}
box, crop and remove boxes are all in the source's own pixels (before any crop); blur is a radius in output pixels; darken 0-1.
"""
import functools, hashlib, json, os, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hf, jobs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
FOOTAGE = ("Full frame", "L1 Background", "L4 People")
HANDLE_S, FPS, MAX_UP = 0.5, 30, 2.0


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def ffmpeg(args, cwd=None):
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode:
        sys.exit(f"ERROR  ffmpeg failed: {p.stderr.strip()[-600:]}")


def video_info(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    return d["streams"][0]["width"], d["streams"][0]["height"], float(d["format"]["duration"])


def cinematic(r, g, b):
    """Run look: gentle S-curve, a little less saturation, cool shadows and warm highlights."""
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    s = lambda v: v + 0.12 * (v - 0.5) * (1 - abs(2 * v - 1))  # noqa: E731  S-curve, ends fixed
    r, g, b = (y + 0.88 * (c - y) for c in (r, g, b))
    sh, hi = max(0.0, 0.5 - y) * 2, max(0.0, y - 0.5) * 2
    r, g, b = r - 0.02 * sh + 0.03 * hi, g + 0.01 * sh + 0.01 * hi, b + 0.03 * sh - 0.03 * hi
    return [min(1.0, max(0.0, s(c))) for c in (r, g, b)]


def write_lut(path, n=17):
    lines = ["TITLE \"Content Forge cinematic\"", f"LUT_3D_SIZE {n}"]
    for bi in range(n):  # .cube order: red changes fastest
        for gi in range(n):
            for ri in range(n):
                lines.append("%.5f %.5f %.5f" % tuple(cinematic(ri / (n - 1), gi / (n - 1), bi / (n - 1))))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def fit_box(src_w, src_h, box, size, grow=False):
    """The crop: the recipe box (or the whole frame), narrowed around its centre to the size's shape. grow: the smallest
    crop of that shape that holds the whole box, as far as the source allows (a box drawn for the master, another size)."""
    x, y, w, h = box or (0, 0, src_w, src_h)
    tw, th = SIZES[size]
    if grow and box:
        gw = max(w, h * tw / th)
        gh = gw * th / tw
        k = min(1, src_w / gw, src_h / gh)
        gw, gh = round(gw * k), round(gh * k)
        x, y, w, h = (min(max(0, round(x + w / 2 - gw / 2)), src_w - gw), min(max(0, round(y + h / 2 - gh / 2)), src_h - gh), gw, gh)
    if w / h > tw / th:
        nw = round(h * tw / th); x, w = x + (w - nw) // 2, nw
    else:
        nh = round(w * th / tw); y, h = y + (h - nh) // 2, nh
    return [int(x), int(y), int(w) // 2 * 2, int(h) // 2 * 2], th / h


@functools.lru_cache(maxsize=1)
def rembg_session():
    os.environ.setdefault("U2NET_HOME", str(hf.data_dir() / "models" / "u2net"))  # where setup put it, never the user folder
    from rembg import new_session
    return new_session("u2net", providers=["CPUExecutionProvider"])  # a few seconds a cut-out; no CUDA libraries needed


def cut_out(im):
    from rembg import remove
    return remove(im, session=rembg_session())


def realesrgan(src, dst):
    exe = shutil.which("realesrgan-ncnn-vulkan") or next(iter((hf.data_dir() / "bin").rglob(
        "realesrgan-ncnn-vulkan*.exe")), None)
    if not exe:
        sys.exit("ERROR  Real-ESRGAN not found (run setup/windows/2_base.ps1)")
    p = subprocess.run([str(exe), "-i", str(src), "-o", str(dst), "-n", "realesrgan-x4plus", "-s", "4"], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"ERROR  Real-ESRGAN failed: {p.stderr.strip()[-400:]}")


def filters(item, src_wh, rec, size, graded, grow=False):
    """ffmpeg -vf chain for a video or photo, recording each op in item["ops"]."""
    vf, (w, h) = [], src_wh
    rot = rec.get("rotate")
    if rot:
        vf.append({90: "transpose=1", 180: "transpose=1,transpose=1", 270: "transpose=2"}[rot])
        item["ops"].append({"op": "rotate", "settings": {"degrees": rot}})
        if rot in (90, 270):
            w, h = h, w
    box, up = fit_box(w, h, rec.get("box"), size, grow)
    vf.append("crop={2}:{3}:{0}:{1}".format(*box))
    item["ops"].append({"op": "crop", "settings": {"box": box}})
    tw, th = SIZES[size]
    vf.append(f"scale={tw}:{th}:flags=lanczos")
    item["ops"].append({"op": "scale", "settings": {"to": [tw, th], "factor": round(up, 3)}})
    if rec.get("blur"):
        vf.append(f"gblur=sigma={rec['blur'] / 2:g}")
        item["ops"].append({"op": "blur", "settings": {"radius_px": rec["blur"]}})
    if rec.get("darken"):
        k = 1 - rec["darken"]
        vf.append(f"colorchannelmixer=rr={k:g}:gg={k:g}:bb={k:g}")
        item["ops"].append({"op": "darken", "settings": {"amount": rec["darken"]}})
    if graded:
        vf.append("lut3d=look.cube")
        item["ops"].append({"op": "grade", "settings": {"lut": "assets/treated/look.cube"}})
    return vf, up


def treat_video(run, item, rec, size, graded, grow, seconds):
    src = run / item["source"]
    w, h, dur = video_info(src)
    in_s = float(rec.get("in_s", 0))
    item["ops"].append({"op": "trim", "settings": {"in_s": in_s, "seconds": seconds}})
    vf, up = filters(item, (w, h), rec, size, graded, grow)
    if up > MAX_UP and grow:  # a variant that cannot be reframed is letterboxed, and says so
        tw, th = SIZES[size]
        i, o = next((i, o) for i, o in enumerate(item["ops"]) if o["op"] == "crop")
        item["ops"][i:i + 2] = [{"op": "letterbox", "settings": {"to": [tw, th], "crop_would_need": round(up, 2)}}]
        j = next(j for j, f in enumerate(vf) if f.startswith("crop="))
        vf[j:j + 2] = [f"scale={tw}:{th}:force_original_aspect_ratio=decrease:flags=lanczos,pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2"]
        item["notes"].append(f"letterboxed: a full-frame crop would need a {up:.1f}x upscale (over {MAX_UP:g}x)")
    elif up > MAX_UP:
        sys.exit(f"ERROR  {item['asset']}: the crop needs a {up:.1f}x upscale (over {MAX_UP:g}x): choose a bigger box or another clip")
    short = dur - in_s < seconds - 0.01
    if short:
        vf.append(f"tpad=stop_mode=clone:stop_duration={seconds - (dur - in_s):.3f}")
        item["ops"].append({"op": "hold", "settings": {"last_frame_s": round(seconds - (dur - in_s), 3)}})
        item["notes"].append(f"clip is {dur - in_s:.2f} s from in_s, shorter than its shot + handle ({seconds:g} s): last frame held")
    vf += [f"fps={FPS}", "format=yuv420p"]
    ffmpeg(["-ss", f"{in_s:g}", "-i", str(src.resolve()), "-t", f"{seconds:g}", "-an", "-vf", ",".join(vf),
            "-c:v", "libx264", "-crf", "16", "-preset", "medium", str((run / item["out"]).resolve())], cwd=run / "assets/treated")


def treat_photo(run, item, rec, size, graded, grow):
    src = run / item["source"]
    from PIL import Image
    w, h = Image.open(src).size
    box, up = fit_box(*((h, w) if rec.get("rotate") in (90, 270) else (w, h)), rec.get("box"), size, grow)
    if up > MAX_UP and not rec.get("blur"):  # Real-ESRGAN x4 on the crop first, then the normal chain on the bigger picture (a blurred plate gains nothing)
        tmp = run / "assets/treated" / f"_{item['asset']}_up.png"
        crop = run / "assets/treated" / f"_{item['asset']}_crop.png"
        im = Image.open(src)
        if rec.get("rotate"):
            im = im.rotate(-rec["rotate"], expand=True)
        im.crop((box[0], box[1], box[0] + box[2], box[1] + box[3])).save(crop)
        with jobs.slot(run, "gpu", f"upscale {item['asset']}"):
            realesrgan(crop, tmp)
        item["ops"].append({"op": "upscale", "settings": {"tool": "Real-ESRGAN x4plus", "factor": round(up, 3)}})
        rec = {k: v for k, v in rec.items() if k not in ("box", "rotate")}
        src, (w, h) = tmp, Image.open(tmp).size
    vf, _ = filters(item, (w, h), rec, size, graded, grow)
    ffmpeg(["-i", str(src.resolve()), "-vf", ",".join(vf), "-frames:v", "1", str((run / item["out"]).resolve())],
           cwd=run / "assets/treated")
    for p in (run / "assets/treated").glob(f"_{item['asset']}_*.png"):
        p.unlink()


def treat_kit(run, item, rec):
    import cv2, numpy as np
    from PIL import Image
    im = Image.open(run / item["source"]).convert("RGBA")
    if rec.get("remove"):
        a = np.array(im)
        mask = np.zeros(a.shape[:2], np.uint8)
        for r in rec["remove"]:
            x, y, w, h = r["box"]
            if x < 0 or y < 0 or x + w > im.width or y + h > im.height:
                sys.exit(f"ERROR  {item['asset']}: paint-out box {r['box']} is outside the {im.width}x{im.height} px photo")
            sub = mask[y:y + h, x:x + w]
            sub[:] = (a[y:y + h, x:x + w, :3].min(axis=2) > 200) * 255 if r.get("white_only") else 255
        rgb = cv2.inpaint(np.ascontiguousarray(a[:, :, :3]), mask, 5, cv2.INPAINT_TELEA)
        im = Image.fromarray(np.dstack([rgb, a[:, :, 3]]), "RGBA")
        item["ops"].append({"op": "remove", "settings": {"tool": "OpenCV inpaint (Telea)", "areas": rec["remove"]}})
    if rec.get("crop"):
        x, y, w, h = rec["crop"]
        im = im.crop((x, y, x + w, y + h))
        item["ops"].append({"op": "crop", "settings": {"box": rec["crop"]}})
    if rec.get("cutout"):
        with jobs.slot(run, "cpu", f"cutout {item['asset']}"):
            im = cut_out(im)
        item["ops"].append({"op": "cutout", "settings": {"tool": "rembg u2net"}})
    im.save(run / item["out"])


KEYS = {"use", "in_s", "box", "rotate", "blur", "darken", "grade", "crop", "remove", "cutout", "pack"}


def check_recipe(aid, rec, is_kit):
    unknown = set(rec) - KEYS
    if unknown:
        sys.exit(f"ERROR  {aid}: unknown recipe key(s) {sorted(unknown)} (allowed: {sorted(KEYS)})")
    if is_kit and rec.get("grade"):
        sys.exit(f"ERROR  {aid}: brand kit files (Exact) are never graded or stylised")
    for r in rec.get("remove", []):
        if "watermark" in r.get("why", "").lower():
            sys.exit(f"ERROR  {aid}: paint-out is never used on a watermark: pick another file instead")


def real_pack(run, a, rec):
    """The brand's own product for a "stock + real pack" clip: its kit file, cropped or cut out, never graded."""
    kit = next((k for k in (jload(run / "brief.json") or {}).get("brand_kit", []) if k["id"] == a.get("kit_ref")), {})
    if not kit.get("file") or not (run / kit["file"]).exists():
        sys.exit(f"ERROR  {a['id']}: its real pack {a.get('kit_ref')} has no file in the brand kit")
    check_recipe(f"{a['id']} pack", rec, True)
    item = {"asset": a["id"], "kit_ref": a["kit_ref"], "source": kit["file"], "out": f"assets/treated/{a['id']}_pack.png", "ops": [],
            "sha256_in": sha256(run / kit["file"])}
    treat_kit(run, item, rec)
    del item["asset"]
    return {**item, "sha256_out": sha256(run / item["out"])}


def visuals(plan, sources):
    shots = {s["id"]: s for s in plan["shots"]}
    for a in plan["assets"]:
        s = (sources.get("assets") or {}).get(a["id"]) or {}
        if a["route"] not in STOCK | {"brand kit"} or s.get("status") != "picked" or a["layer"].startswith("L13"):
            continue
        if (s["pick"].get("media") or "") == "audio":
            continue
        yield a, s, shots.get(a["shot"])


def main(run, size=None, only=None, over=None):
    """over = {asset: recipe keys} for this size only (variants_recipe.json sizes.<size>.treat)."""
    run = Path(run)
    plan, sources = jload(run / "plan.json"), jload(run / "sources.json")
    recipe = jload(run / "treat_recipe.json") or {}
    recipe = {a: {**recipe.get(a, {}), **(over or {}).get(a, {})} for a in {**recipe, **(over or {})}}
    size = size or plan["master_format"]
    if size not in SIZES:
        sys.exit(f"ERROR  size {size} is not one of {', '.join(SIZES)}")
    tag = size.replace(":", "x")
    out_dir = run / "assets/treated"
    out_dir.mkdir(parents=True, exist_ok=True)
    record = run / ("treat.json" if size == plan["master_format"] else f"treat_{tag}.json")  # other sizes: variants
    old = jload(record) if only else None
    keep = {i["asset"]: i for i in (old or {}).get("items", []) if old.get("size") == size}
    todo = list(visuals(plan, sources))
    stray = set(recipe) - {a["id"] for a, _, _ in todo}
    if stray:
        sys.exit(f"ERROR  treat_recipe.json names {sorted(stray)}: not picked visuals of this run")
    items, lut_used = [], False
    for a, s, shot in todo:
        aid = a["id"]
        if only and aid not in only:
            if aid in keep:
                items.append(keep[aid]); lut_used |= any(o["op"] == "grade" for o in keep[aid]["ops"])
            continue
        rec = recipe.get(aid, {})
        use = rec.get("use", "pick")
        f = s[use]["file"]
        is_kit = f.startswith("kit/")
        check_recipe(aid, rec, is_kit)
        suffix = Path(f).suffix.lower()
        media = "svg" if suffix == ".svg" else "kit" if is_kit else "video" if s[use].get("media") == "video" else "photo"
        graded = media in ("video", "photo") and rec.get("grade", a["layer"].startswith(FOOTAGE))
        ext = {"svg": ".svg", "video": ".mp4"}.get(media, ".png")
        seconds = round(shot["end_s"] - shot["start_s"] + HANDLE_S, 3) if media == "video" and shot else None
        item = {"asset": aid, "use": use, "source": f, "out": f"assets/treated/{aid}_{tag}{ext}", "media": media,
                "seconds": seconds, "ops": [], "sha256_in": sha256(run / f), "notes": []}
        if graded and not (out_dir / "look.cube").exists():
            write_lut(out_dir / "look.cube")
        lut_used |= graded
        if media == "svg":
            shutil.copyfile(run / f, run / item["out"]); item["ops"].append({"op": "copy", "settings": {}})
        elif media == "kit":
            treat_kit(run, item, rec)
        else:
            with jobs.slot(run, "cpu", f"treat {aid}"):
                (treat_video if media == "video" else treat_photo)(run, item, rec, size, graded, size != plan["master_format"], *([seconds] if media == "video" else []))
        item["sha256_out"] = sha256(run / item["out"])
        if a["route"] == "stock + real pack":
            made = next((i.get("pack") for i in (jload(run / "treat.json") or {"items": []})["items"] if i["asset"] == aid), None)
            item["pack"] = made if made and size != plan["master_format"] else real_pack(run, a, rec.get("pack", {}))
        if not item["notes"]:
            del item["notes"]
        items.append(item)
        print(f"OK     {aid}: {media} -> {item['out']} ({', '.join(o['op'] for o in item['ops'])})")
    order = [a["id"] for a in plan["assets"]]
    items.sort(key=lambda i: order.index(i["asset"]))
    t = {"size": size, "style": plan.get("style", "cinematic"), "lut": "assets/treated/look.cube" if lut_used else None,
         "items": items, "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    record.write_text(json.dumps(t, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{record.name}: {len(items)} assets, size {size}")
    return t


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__); sys.exit(1)
    opt = dict(zip(args[1::2], args[2::2]))
    main(args[0], size=opt.get("--size"), only=set(opt["--only"].split(",")) if "--only" in opt else None)
