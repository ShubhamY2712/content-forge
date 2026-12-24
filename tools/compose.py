"""Part 3 compose-render: build the HyperFrames project for the master from the plan, the treated files, the mix, the
word timings and the Editor & sound's edit_recipe.json; check it; render it.

  python tools/compose.py build <run>            compose/ (index.html + one scene per shot) and edit.json
  python tools/compose.py check <run>            hyperframes check (telemetry off)
  python tools/compose.py render <run> [--draft] renders/master/<brand>_<idea>_<size>_<len>.mp4
                                                 only shots that changed since the last render are rendered again

One scene per shot (compositions/SHxx.html); every layer comes from a template in templates/hf/ (README there).
Defaults per asset: treated video/photo -> media (full frame for Full frame, L1 and L9; kit files need a box),
L1 made in edit -> fill, L9 made in edit -> glow (colour from the description), L5/L8 -> kinetic-text (needs a box),
L6 -> the template the recipe names. Audio (L13) plays as one mix track; L14 and ALL-shot assets set rules, not layers.

edit_recipe.json:
  {"brand": {"accent": "#E91C24", "ground": "#1A2024", "font": "Montserrat"},
   "cuts_on_beat": true,
   "assets": {"A02": {"box": [65, 300, 823, 120], "v": {"style": "pill"}, "in": 0.1},
              "A08": {"template": "camera-move", "box": [140, 480, 675, 640], "hit_words": ["Airdopes"]},
              "A17": {"template": "chart", "box": [65, 1000, 823, 155], "v": {"kind": "wave", "flat_at": 9.5}}},
   "groups": [{"template": "proof-card", "assets": ["A23", "A24", "A25"], "box": [65, 540, 823, 520], "v": {...}}],
   "stand_in": {"A01": [{"template": "fill", "box": "full", "v": {...}}, {"template": "media", "src": "A03"}]},
   "extra": {"SH04": [{"text": "MIC 1", "box": [493, 590, 160, 54], "v": {"colour": "#1A2024"}}]}}
"pack" on a "stock + real pack" clip = where the real product covers the stock one: {"A08": {"box": "full", "pack": {"box": [..], "in": 0.4}}}.
extra = layers a production note asks for that are not plan assets (labels, callouts); text extras follow the text rules.
Boxes are [x, y, w, h] in output px, or "full". Text must sit inside the safe zone of every placement (strictest
margins of knowledge/platforms.md); a box outside it, a missing box, or text that cannot fit at 36 px is refused.
"""
import hashlib, json, math, re, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hf, jobs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates" / "hf"
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
SAFE = {"9:16": (288, 672, 65, 192), "1:1": (54, 108, 65, 65), "16:9": (54, 54, 96, 96)}  # top, bottom, left, right
FPS, MIN_TEXT_PX = 30, 36
Z = {"Full frame": 1, "L1": 10, "L4": 20, "L3": 25, "L2": 30, "L6": 40, "L9": 50, "L5": 60, "L7": 65, "L8": 70}
TEXT_SIZE = {"L5": 64, "L8": 52}
SKIP = ("L13", "L14", "L10", "L11", "L12")
GSAP = "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else None


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def layer_key(layer):
    return "Full frame" if layer.startswith("Full frame") else layer.split()[0]


def quoted(text):
    m = re.search(r"'([^']+)'", text or "")
    return m.group(1) if m else ""


def first_hex(text):
    m = re.search(r"#[0-9A-Fa-f]{6}", text or "")
    return m.group(0) if m else None


def render_template(name, ctx):
    from jinja2 import ChainableUndefined, Environment, FileSystemLoader
    # v.<anything> may be absent: the templates give their own defaults
    env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=False, undefined=ChainableUndefined, trim_blocks=True)
    out = env.get_template(f"{name}.html.j2").render(**ctx)
    style, rest = out.split("<!--@markup-->")
    markup, script = rest.split("<!--@script-->")
    return style.strip(), markup.strip(), script.strip()


def fit_text(text, w, h, start, pill):
    """Largest font size (<= start) at which the text wraps inside the box; None when even 36 px does not fit."""
    pad_w, pad_h = (1.2, 0.76) if pill else (0, 0)
    for size in range(int(start), MIN_TEXT_PX - 1, -2):
        per_line = max(1, int((w - pad_w * size) / (0.56 * size)))
        lines, cur = 1, 0
        for word in text.split():
            if cur and cur + 1 + len(word) > per_line:
                lines, cur = lines + 1, len(word)
            else:
                cur += (1 if cur else 0) + len(word)
        if lines * size * 1.12 + pad_h * size <= h and max(len(x) for x in text.split()) <= per_line:
            return size
    return None


def wave_rows(w, h, dur, flat_at, seed, accent="#E91C24", label_size=28):
    """Two waveform rows: AMBIENT NOISE (spiky, flattens at flat_at) and VOICE (steady), keys every 0.12 s.
    Each row has its label above its bars, so a tall bar never runs into the next label."""
    import random
    rnd, n = random.Random(seed), 36
    bar_w = max(4, int((w - 56) / n * 0.62))
    xs = [28 + i * (w - 56) / n for i in range(n)]
    rows = []
    for r, (label, colour, spiky) in enumerate((("AMBIENT NOISE", accent, True), ("VOICE", "#FFFFFF", False))):
        label_top, row_h, label_h = r * h / 2 + 4, h / 2, 1.2 * label_size
        amp = max(4, int((row_h - label_h - 10) / 2))
        bars = []
        for x in xs:
            keys, t = [], 0.0
            while t < dur:
                quiet = spiky and flat_at is not None and t >= flat_at
                s = 0.06 if quiet else (rnd.uniform(0.35, 1.0) if spiky else rnd.uniform(0.3, 0.6))
                keys.append({"s": round(s, 3), "d": 0.12})
                t += 0.12
            bars.append({"x": round(x), "ks": keys})
        rows.append({"label": label, "colour": colour, "label_top": round(label_top), "mid": round(label_top + label_h + 3 + amp), "amp": amp, "bars": bars})
    return rows, bar_w


def snap_cuts(shots, beats, fps):
    """Move each inner cut to the nearest beat when it is within 2 frames of one; returns {shot id: (start, end)}."""
    edges = sorted({s["start_s"] for s in shots} | {s["end_s"] for s in shots})
    moved = {}
    for e in edges[1:-1]:
        near = min(beats, key=lambda b: abs(b - e)) if beats else e
        moved[e] = round(near, 3) if abs(near - e) <= 2 / fps else e
    return {s["id"]: (moved.get(s["start_s"], s["start_s"]), moved.get(s["end_s"], s["end_s"])) for s in shots}


class Problems(list):
    def stop(self):
        if self:
            sys.exit("ERROR  compose: " + "\n       ".join(self))


def build(run, variant=None):
    """The master, or a variant: {"tag", "size", "plan", "treat", "audio", "words", "recipe"} from tools/variants.py,
    built in compose_variants/<tag>/ with its cut list in edit_<tag>.json."""
    run = Path(run)
    given = variant or {"size": None, "plan": jload(run / "plan.json"), "treat": jload(run / "treat.json"), "audio": jload(run / "audio.json"),
                        "words": jload(run / "words.json"), "recipe": jload(run / "edit_recipe.json")}
    plan, treat_rec, audio, words, recipe = given["plan"], given["treat"] or {"items": []}, given["audio"] or {}, given["words"] or [], given["recipe"] or {}
    size = given["size"] or plan["master_format"]
    generated = jload(run / "generated.json") or {"items": []}
    W, H = SIZES[size]
    top, bottom, left, right = SAFE[size]
    brand = {"accent": (plan.get("brand_light") or {}).get("colour", "#E91C24"), "ink": "#FFFFFF", "ground": "#111418",
             "font": "Montserrat", **recipe.get("brand", {})}
    files = {i["asset"]: i for i in treat_rec["items"]} | {i["asset"]: {**i, "out": i["file"], "media": i.get("media", "video")}
                                                            for i in generated.get("items", []) if i.get("status", "pass") == "pass"}
    rec_assets, groups = recipe.get("assets", {}), recipe.get("groups", [])
    grouped = {a for g in groups for a in g["assets"]}
    beats = (audio.get("music") or {}).get("beats", [])
    times = snap_cuts(plan["shots"], beats, FPS) if recipe.get("cuts_on_beat") else {s["id"]: (s["start_s"], s["end_s"]) for s in plan["shots"]}
    comp, problems = run / "compose_variants" / given["tag"] if variant else run / "compose", Problems()
    if comp.exists():
        hf.clear(comp)
    (comp / "compositions").mkdir(parents=True)
    (comp / "assets").mkdir()

    def asset_file(rel):
        dst = comp / "assets" / Path(rel).name
        if not dst.exists():
            shutil.copyfile(run / rel, dst)
        return f"assets/{Path(rel).name}"

    def box_of(b, aid, need):
        if b == "full" or (b is None and not need):
            return [0, 0, W, H]
        if b is None:
            problems.append(f"{aid}: needs a box in edit_recipe.json (assets.{aid}.box)")
            return [0, 0, W, H]
        return [int(round(x)) for x in b]

    def in_safe(b):
        x, y, w, h = b
        return x >= left and y >= top and x + w <= W - right and y + h <= H - bottom

    edit_shots, scene_hosts = [], []
    for shot in plan["shots"]:
        sid, (s0, s1) = shot["id"], times[shot["id"]]
        dur = round(s1 - s0, 3)
        styles, marks, scripts, layers = [], [], [], []
        shot_words = [{"w": x["w"], "start": round(x["start"] - s0, 3), "end": round(x["end"] - s0, 3)}
                      for l in words for x in l["words"] if s0 <= x["start"] < s1]

        def add(name, aid, b, z, extra, layer_info):
            r = extra.pop("_rec", {})
            start = round(float(r.get("in", 0)), 3)
            end = round(float(r.get("out", dur)), 3)
            ctx = {"id": f"{sid}-{aid}", "x": b[0], "y": b[1], "w": b[2], "h": b[3], "z": r.get("z", z), "start": start,
                   "dur": round(end - start, 3), "text": "", "v": r.get("v", {}), "words": shot_words, "brand": brand,
                   "src": "", "kind": "image", "fps": FPS, **extra}
            st, mk, sc = render_template(name, ctx)
            styles.append(st); marks.append(mk); scripts.append(sc)
            layers.append({"asset": aid, "template": name, "box": b, "z": ctx["z"], "in": start, "out": end, **layer_info})

        for a in plan["assets"]:
            aid, key = a["id"], layer_key(a["layer"])
            if a["shot"] != sid or key in SKIP or aid in grouped:
                continue
            r = rec_assets.get(aid, {})
            name = r.get("template")
            if aid in files:
                f = files[aid]
                is_kit, kind = f["source"].startswith("kit/") if "source" in f else False, "video" if f["media"] == "video" else "image"
                b = box_of(r.get("box"), aid, need=is_kit or key in ("L2", "L7", "L6"))
                name = name or "media"
                extra = {"src": asset_file(f["out"]), "kind": kind, "_rec": r}
                if name == "camera-move":
                    want = [w.lower() for w in r.get("hit_words", [])]
                    extra["hits"] = [round(max(0.0, x["start"] - 0.1), 3) for x in shot_words
                                     if any(x["w"].lower().strip(".,").startswith(h) for h in want)]
                add(name, aid, b, Z.get(key, 30), extra, {"file": f["out"], "kit": is_kit})
                if a["route"] == "stock + real pack":
                    pk, pr = f.get("pack"), r.get("pack")
                    if not pk or not pr:
                        problems.append(f"{aid}: the real pack must cover the stock product: " + (f"give it a box in edit_recipe.json (assets.{aid}.pack.box)" if pk else "run tools/treat.py"))
                        continue
                    add("media", f"{aid}p", box_of(pr.get("box"), f"{aid} pack", True), Z.get(key, 30) + 1,
                        {"src": asset_file(pk["out"]), "kind": "image", "_rec": {**pr, "v": {"fit": "contain", **pr.get("v", {})}}},
                        {"asset": aid, "file": pk["out"], "kit": True})
            elif a["route"] in ("AI from reference", "fully AI"):
                stand = recipe.get("stand_in", {}).get(aid)
                if not stand:
                    problems.append(f"{aid}: no generated file yet (fill-gaps) and no stand_in in edit_recipe.json")
                    continue
                for i, part in enumerate(stand):
                    src = part.get("src")
                    extra = {"_rec": {**part, "z": part.get("z", Z.get(key, 1) + i)}}
                    info = {"stand_in_for": aid}
                    if src:
                        f = files.get(src) or problems.append(f"{aid}: stand_in uses {src}, which has no treated file") or {}
                        if f:
                            extra.update(src=asset_file(f["out"]), kind="video" if f["media"] == "video" else "image")
                            info["file"] = f["out"]
                    add(part.get("template", "media"), f"{aid}s{i + 1}", box_of(part.get("box", "full"), aid, False), Z.get(key, 1) + i, extra, info)
            elif a["route"] == "made in edit":
                desc = a.get("description", "")
                if key == "L1":
                    v = {"colour": first_hex(desc) or brand["ground"], **r.get("v", {})}
                    add(name or "fill", aid, box_of(r.get("box", "full"), aid, False), Z["L1"], {"_rec": {**r, "v": v}}, {})
                elif key == "L9":
                    v = {"colour": first_hex(desc) or brand["accent"], **r.get("v", {})}
                    add(name or "glow", aid, box_of(r.get("box", "full"), aid, False), Z["L9"], {"_rec": {**r, "v": v}}, {})
                elif key in ("L5", "L8"):
                    text = r.get("text") or quoted(desc) or a.get("asset", "")
                    b = box_of(r.get("box"), aid, True)
                    if not in_safe(b):
                        problems.append(f"{aid}: text box {b} is outside the safe zone (x {left}-{W - right}, y {top}-{H - bottom})")
                    v = {"style": "button" if key == "L8" else "pill", **r.get("v", {})}
                    size_px = fit_text(text, b[2], b[3], v.get("size", TEXT_SIZE[key]), v["style"] in ("pill", "button"))
                    if size_px is None:
                        problems.append(f"{aid}: '{text}' cannot fit its box {b} at {MIN_TEXT_PX} px or more")
                        size_px = MIN_TEXT_PX
                    hl = [h.lower() for h in r.get("highlight", [])]
                    tw = [{"t": t, "hl": t.lower().strip(".,*") in hl} for t in text.split()]
                    add(name or "kinetic-text", aid, b, Z[key], {"_rec": {**r, "v": v}, "text": text, "text_words": tw, "size": size_px},
                        {"text": text, "size_px": size_px})
                elif key == "L6":
                    if not name:
                        problems.append(f"{aid}: an L6 graphic needs a template in edit_recipe.json")
                        continue
                    b = box_of(r.get("box"), aid, True)
                    extra = {"_rec": r}
                    if name == "chart":
                        v = r.get("v", {})
                        flat = v.get("flat_at")
                        rows, bar_w = wave_rows(b[2], b[3], dur, None if flat is None else flat - s0, aid, brand["accent"], v.get("label_size", 28))
                        extra.update(rows=rows, bar_w=bar_w, bars=v.get("bars", []))
                    elif name == "ui-overlay":
                        extra["chars"] = list(r.get("text") or quoted(a.get("description", "")))
                    add(name, aid, b, Z["L6"], extra, {})
        for i, x in enumerate(recipe.get("extra", {}).get(sid, []), 1):  # annotations a production note asks for
            b = box_of(x.get("box"), f"{sid} extra {i}", True)
            xv = {"style": "plain", **x.get("v", {})}
            text = x.get("text", "")
            if x.get("template", "kinetic-text") == "kinetic-text":
                if not in_safe(b):
                    problems.append(f"{sid} extra {i}: text box {b} is outside the safe zone")
                size_px = fit_text(text, b[2], b[3], xv.get("size", 40), xv["style"] in ("pill", "button")) or MIN_TEXT_PX
                add("kinetic-text", f"X{i}", b, x.get("z", Z["L5"]), {"_rec": {**x, "v": xv}, "text": text, "size": size_px,
                    "text_words": [{"t": t, "hl": False} for t in text.split()]}, {"text": text, "size_px": size_px, "extra": True})
            else:
                add(x["template"], f"X{i}", b, x.get("z", Z["L6"]), {"_rec": x}, {"extra": True})
        for g in groups:
            if not any(next((x for x in plan["assets"] if x["id"] == ga), {}).get("shot") == sid for ga in g["assets"]):
                continue
            b = box_of(g.get("box"), "+".join(g["assets"]), True)
            if not in_safe(b):
                problems.append(f"{'+'.join(g['assets'])}: group box {b} is outside the safe zone")
            add(g["template"], "G" + "-".join(g["assets"]), b, g.get("z", Z["L6"]), {"_rec": g}, {"group": g["assets"]})
        if not layers:
            problems.append(f"{sid}: no layers")
        root_w = f'data-width="{W}" data-height="{H}"'
        scene = (f'<template>\n<style>\n#root {{ position:absolute; inset:0; overflow:hidden; background:#000; }}\n' + "\n".join(styles) +
                 f'\n</style>\n<div id="root" data-composition-id="{sid}" {root_w}>\n' + "\n".join(marks) +
                 f'\n</div>\n<script>\nconst tl = gsap.timeline({{ paused: true }});\n' + "\n".join(scripts) +
                 f'\nwindow.__timelines["{sid}"] = tl;\n</script>\n</template>\n')
        (comp / "compositions" / f"{sid}.html").write_text(scene, encoding="utf-8")
        scene_hosts.append(f'      <div id="{sid}" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" '
                           f'data-start="{s0}" data-duration="{dur}" data-track-index="1" data-track-kind="graphics" {root_w}></div>')
        edit_shots.append({"id": sid, "start": s0, "end": s1, "layers": layers})
    problems.stop()
    L = plan["length_s"]
    mix_tag = ""
    if audio.get("mix"):
        mix_tag = f'      <audio id="mix" class="clip" data-start="0" data-duration="{L}" data-track-index="3" src="{asset_file(audio["mix"]["file"])}"></audio>\n'
    index = (f'<!doctype html>\n<html lang="en">\n  <head>\n    <meta charset="UTF-8" />\n    <meta name="viewport" content="width={W}, height={H}" />\n'
             f'    <script src="{GSAP}"></script>\n    <style>\n      * {{ margin:0; padding:0; box-sizing:border-box; }}\n'
             f'      html, body {{ width:{W}px; height:{H}px; overflow:hidden; background:#000; }}\n      #root {{ width:100%; height:100%; position:relative; }}\n'
             f'    </style>\n  </head>\n  <body>\n    <div id="root" data-composition-id="main" data-start="0" data-duration="{L}" data-width="{W}" data-height="{H}" data-fps="{FPS}">\n'
             + "\n".join(scene_hosts) + "\n" + mix_tag +
             '    </div>\n    <script>\n      const tl = gsap.timeline({ paused: true });\n      window.__timelines["main"] = tl;\n    </script>\n  </body>\n</html>\n')
    (comp / "index.html").write_text(index, encoding="utf-8")
    edit = {"size": size, "fps": FPS, "length_s": L, "safe": dict(zip(("top", "bottom", "left", "right"), SAFE[size])),
            "brand": brand, "audio": (audio.get("mix") or {}).get("file"), "shots": edit_shots,
            "moved_cuts": [{"shot": s["id"], "from": [s["start_s"], s["end_s"]], "to": list(times[s["id"]])} for s in plan["shots"]
                           if tuple(times[s["id"]]) != (s["start_s"], s["end_s"])],
            "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    name = f"edit_{given['tag']}.json" if variant else "edit.json"
    (run / name).write_text(json.dumps(edit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"compose: {len(edit_shots)} scenes, {sum(len(s['layers']) for s in edit_shots)} layers -> {comp.relative_to(run).as_posix()}/, {name}"
          + (f"; cuts moved to the beat: {len(edit['moved_cuts'])}" if edit["moved_cuts"] else ""))
    return edit


def check(run, comp="compose"):
    p = hf.run(["check", "--json"], cwd=Path(run) / comp, timeout=600)
    print(p.stdout[-4000:] or p.stderr[-2000:])
    if p.returncode:
        sys.exit("ERROR  hyperframes check found errors (above)")


def output_name(run, size, plan):
    brand = re.sub(r"[^A-Za-z0-9]+", "", (jload(Path(run) / "brief.json") or {}).get("brand", "brand")) or "brand"
    idea = (jload(Path(run) / "state.json") or {}).get("idea_number", 1)
    return f"{brand}_idea{idea}_{size.replace(':', 'x')}_{plan['length_s']:g}s.mp4"


def render(run, draft=False):
    run = Path(run)
    plan = jload(run / "plan.json")
    edit = jload(run / "edit.json")
    return render_to(run, "compose", edit, run / "renders" / "master" / output_name(run, edit["size"], plan), draft)


def frame_range(shot):
    """The film frames that show this shot: [first, end)."""
    return math.ceil(shot["start"] * FPS - 1e-6), math.ceil(shot["end"] * FPS - 1e-6)


def shot_key(project, shot, size, quality):
    """What a shot's picture depends on: its scene, the files the scene uses, where its frames fall and the quality.
    Same key = same picture, so the part already rendered is used again (also between the master and a variant)."""
    html = (project / "compositions" / f"{shot['id']}.html").read_text(encoding="utf-8")
    first, end = frame_range(shot)
    files = [sha256(project / f) for f in sorted(set(re.findall(r"assets/[^\"')\s]+", html)))]
    facts = [html, files, size, quality, end - first, round(first / FPS - shot["start"], 4)]
    return hashlib.sha256(json.dumps(facts).encode()).hexdigest()[:16]


def render_to(run, comp, edit, out, draft=False):
    """Render shot by shot into renders/parts/ and join the parts without re-encoding: after a change, only the shots that
    changed are rendered, and every other shot stays the same bytes."""
    project, parts, quality = run / comp, run / "renders" / "parts", "draft" if draft else "delivery"
    out.parent.mkdir(parents=True, exist_ok=True)
    parts.mkdir(parents=True, exist_ok=True)
    files, new = [], []
    with jobs.slot(run, "cpu", f"render {out.stem}"):
        for s in edit["shots"]:
            first, end = frame_range(s)
            part = parts / f"{s['id']}_{shot_key(project, s, edit['size'], quality)}.mp4"
            files.append(part)
            if part.exists():
                continue
            tmp, silent = part.with_suffix(".tmp.mp4"), part.with_suffix(".silent.mp4")
            p = hf.run(["render", "--fps", str(FPS), "--quality", quality, "--start", f"{first / FPS:.6f}", "--end", f"{end / FPS:.6f}",
                        "--output", str(tmp.resolve())], cwd=project, timeout=3600)
            if p.returncode or not tmp.exists():
                sys.exit(f"ERROR  {s['id']}: render failed: {(p.stderr or p.stdout)[-1500:]}")
            got = frame_count(tmp)
            if got != end - first:
                tmp.unlink()
                sys.exit(f"ERROR  {s['id']}: rendered {got} frames, expected {end - first}")
            # picture only: a part's own sound track starts 21 ms early and would push the joined picture late
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-map", "0:v:0", "-c", "copy", str(silent)], check=True)
            tmp.unlink()
            silent.replace(part)
            new.append(s["id"])
        join(files, run / edit["audio"] if edit.get("audio") else None, edit["length_s"], out)
    kept = [s["id"] for s in edit["shots"] if s["id"] not in new]
    print(f"render: {out.relative_to(run).as_posix()}; rendered {', '.join(new) or 'nothing'}; unchanged {', '.join(kept) or 'none'}")
    return out


def frame_count(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets",
                        "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    return int(r.stdout.strip().strip(",") or 0)


def join(files, mix, length, out):
    listing = out.with_suffix(".parts.txt")
    listing.write_text("".join(f"file '{f.resolve().as_posix()}'\n" for f in files), encoding="utf-8")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing)]
    if mix:
        cmd += ["-i", str(mix), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    else:
        cmd += ["-map", "0:v:0"]
    p = subprocess.run(cmd + ["-c:v", "copy", "-t", f"{length:g}", "-movflags", "+faststart", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    listing.unlink()
    if p.returncode:
        sys.exit(f"ERROR  joining the shots failed: {p.stderr[-800:]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("build", "check", "render"):
        print(__doc__); sys.exit(1)
    {"build": lambda: build(a[1]), "check": lambda: check(a[1]), "render": lambda: render(a[1], "--draft" in a)}[a[0]]()
