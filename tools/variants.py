"""Part 3 variants (skill 16): the other versions of an approved-looking master, built from the same files (no new
generation): 1:1 and 16:9 recomposed per shot, 15 s and 6 s cut-downs, and hook B.

  python tools/variants.py plan <run>                      what each variant will be: shots, times, voice lines (writes nothing)
  python tools/variants.py build <run> [--only <tags>]     treat footage for the size, mix the sound, write compose_variants/<tag>/
                                                           and edit_<tag>.json, and record it all in variants.json
  python tools/variants.py check <run> [--only <tags>]     hyperframes check on each built project
  python tools/variants.py render <run> [--only <tags>] [--draft]   renders/variants/<brand>_<idea>_<tag>.mp4
Tags: 1x1_20s, 16x9_20s, 9x16_15s, 9x16_6s, 9x16_20s_hookB (from the master's own size and length).

Sizes: the master's safe zone is scaled into the new size's safe zone, so every box keeps its place against the others;
variants_recipe.json moves what should sit elsewhere. Footage is cropped again from the original.
Cut-downs: the CTA always stays (2 s or more, at the end), then hook and product; voiced lines are kept whole or left out;
proof, offer, demo and context come back in that order while they fit. The music is cut on a beat and keeps its ending.
Hook B: the next hook's text and voice on the same picture, only when variants_recipe.json says that picture fits it.

variants_recipe.json (optional):
  {"sizes": {"16:9": {"assets": {"A08": {"box": [980, 200, 700, 660]}}, "groups": [{"box": [...]}], "extra": {"SH04": [{"box": [...]}]},
                      "treat": {"A05": {"box": [0, 1700, 2160, 1215]}}}},
   "cutdowns": [15, 6],
   "hook_b": {"hook": "H2", "fits": true, "why": "same man on the same call; only the words change"}}
Boxes there are in the variant's own pixels, merged over the scaled master recipe (groups and extra by position).
treat = crops for that size, in the original's pixels (keys as in treat_recipe.json).
"""
import copy, json, math, re, sys, tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose, treat  # noqa: E402
from compose import FPS, MIN_TEXT_PX, SAFE, SIZES, jload, quoted  # noqa: E402

CTA_MIN, SILENT_MIN, SHOT_MIN = 2.0, 1.5, 1.0  # seconds
END_GAP = 0.1  # a voiced line ends this long before its cut (same as audio.py)
CUTDOWNS = (15, 6)
KINDS = (("hook", "hook"), ("cta", "cta"), ("product", "product"), ("proof", "proof"), ("offer", "offer"), ("demo", "demo"), ("context", "context"))
MUST, MORE = ("cta", "hook", "product"), ("proof", "offer", "demo", "context", "other")
PX_KEYS = ("size", "claim_size", "stat_size", "rise_px", "pad", "gap")  # template settings given in pixels


# ---- sizes ------------------------------------------------------------------------------------------------------------

def merge(a, b):
    """b over a: dicts key by key, lists item by item, anything else replaced."""
    if isinstance(a, dict) and isinstance(b, dict):
        return {**a, **{k: merge(a[k], v) if k in a else v for k, v in b.items()}}
    if isinstance(a, list) and isinstance(b, list) and b and all(isinstance(x, dict) for x in a + b):
        return [merge(x, y) for x, y in zip(a, b)] + a[len(b):] + b[len(a):]
    return b


def relayout(recipe, master, size, over):
    """The master's edit recipe with every box scaled from its safe zone into the new size's, then `over` on top."""
    def zone(s):
        (w, h), (t, b, l, r) = SIZES[s], SAFE[s]
        return l, t, w - l - r, h - t - b
    (mx, my, mw, mh), (tx, ty, tw, th) = zone(master), zone(size)
    k = min(tw / mw, th / mh)
    ox, oy = tx + (tw - k * mw) / 2, ty + (th - k * mh) / 2

    def move(e):
        e = copy.deepcopy(e)
        if isinstance(e.get("box"), list):
            x, y, w, h = e["box"]
            # round inwards: a box on the safe zone's edge must not end one pixel outside it
            x0, y0, x1, y1 = ox + k * (x - mx), oy + k * (y - my), ox + k * (x + w - mx), oy + k * (y + h - my)
            a, b = math.ceil(x0 - 1e-6), math.ceil(y0 - 1e-6)
            e["box"] = [a, b, math.floor(x1 + 1e-6) - a, math.floor(y1 + 1e-6) - b]
        if "pack" in e:
            e["pack"] = move(e["pack"])
        for key in PX_KEYS:
            if key in e.get("v", {}):
                e["v"][key] = max(round(e["v"][key] * k), MIN_TEXT_PX if key == "size" else 0)
        return e
    out = {**recipe, "assets": {a: move(e) for a, e in recipe.get("assets", {}).items()}, "groups": [move(g) for g in recipe.get("groups", [])],
           "stand_in": {a: [move(p) for p in ps] for a, ps in recipe.get("stand_in", {}).items()},
           "extra": {s: [move(x) for x in xs] for s, xs in recipe.get("extra", {}).items()}}
    return merge(out, over)


def sized_treat(run, size, over):
    """treat.json for another size: footage cropped again from the originals (over = crops for this size), kit files as they are."""
    master = jload(run / "treat.json")
    record = run / f"treat_{size.replace(':', 'x')}.json"
    footage = {i["asset"] for i in master["items"] if i["media"] in ("video", "photo")}
    fresh = record.exists() and all(record.stat().st_mtime > (run / f).stat().st_mtime for f in ("treat.json", "treat_recipe.json", "variants_recipe.json", "plan.json") if (run / f).exists())
    if footage and not fresh:
        treat.main(run, size=size, only=footage, over=over)
    done = {i["asset"]: i for i in (jload(record) or {"items": []})["items"]}
    return {"size": size, "items": [done.get(i["asset"], i) for i in master["items"]]}


# ---- cut-downs --------------------------------------------------------------------------------------------------------

def kind_of(beat):
    low = beat.lower()
    return next((k for word, k in KINDS if word in low), "other")


def units_of(plan, times, lines):
    """Shots grouped by beat, each with the voice lines that start in it. times = the master's cuts (edit.json)."""
    units = []
    for s in plan["shots"]:
        a, b = times[s["id"]]
        if units and units[-1]["beat"] == s["beat"]:
            units[-1]["shots"].append((s["id"], a, b)); units[-1]["end"] = b
        else:
            units.append({"beat": s["beat"], "kind": kind_of(s["beat"]), "shots": [(s["id"], a, b)], "start": a, "end": b})
    for u in units:
        u["lines"] = [l for l in lines if u["start"] - 0.05 <= l["start"] < u["end"] - 0.05]
    return units


def last_sentence(line):
    """The end of a voiced line from its last sentence on, or None when it is one sentence: {start, end, words, text}."""
    ws = line["words"]
    stops = [i for i, w in enumerate(ws[:-1]) if re.search(r"[.!?]$", w["w"])]
    if not stops:
        return None
    i = stops[-1] + 1
    gap = ws[i]["start"] - ws[i - 1]["end"]
    return {**line, "from": round(ws[i]["start"] - min(0.05, max(0.0, gap) / 2), 3), "words": ws[i:],
            "text": re.split(r"(?<=[.!?])\s+", line["text"])[-1]}


def cutdown(units, target):
    """Which beats stay and for how long, in frames: [(unit, frames, voiced lines)] in film order."""
    up = lambda s: math.ceil(round(s * FPS, 3))  # noqa: E731
    total = target * FPS
    need = lambda u: up(u["lines"][-1]["end"] - u["lines"][0].get("from", u["lines"][0]["start"]) + END_GAP) if u["lines"] else 0  # noqa: E731
    full = lambda u: up(u["end"] - u["start"])  # noqa: E731
    first = {}
    for u in units:
        first.setdefault(u["kind"], u)
    if "cta" not in first:
        sys.exit("ERROR  variants: the plan has no CTA beat: a cut-down must end on one")
    chosen = {k: {"u": first[k], "n": min(full(first[k]), up(CTA_MIN if k == "cta" else SILENT_MIN)), "lines": []} for k in MUST if k in first}
    used = lambda: sum(c["n"] for c in chosen.values())  # noqa: E731
    if used() > total:
        sys.exit(f"ERROR  variants: hook, product and CTA need {used() / FPS:.1f} s: a {target} s cut-down is too short")
    for k in ("hook", "cta", "product"):
        c = chosen.get(k)
        if c and c["u"]["lines"]:
            n = max(c["n"], need(c["u"]))
            if used() - c["n"] + n <= total:
                c.update(n=n, lines=c["u"]["lines"])
    c = chosen["cta"]
    if not c["lines"] and c["u"]["lines"]:
        tail = last_sentence(c["u"]["lines"][-1])
        if tail:
            n = max(c["n"], up(tail["end"] - tail["from"] + END_GAP))
            if used() - c["n"] + n <= total:
                c.update(n=n, lines=[tail])
    for k in MORE:
        if k in first:
            n = max(need(first[k]), up(SILENT_MIN))
            if n <= full(first[k]) + up(END_GAP) and used() + n <= total:
                chosen[k] = {"u": first[k], "n": n, "lines": first[k]["lines"]}
    spare = total - used()
    for c in chosen.values():  # give time back up to each beat's own length; what is left holds the end card
        add = max(0, min(spare, full(c["u"]) - c["n"]))
        c["n"] += add; spare -= add
    chosen["cta"]["n"] += spare
    return [(c["u"], c["n"], c["lines"]) for c in sorted(chosen.values(), key=lambda c: c["u"]["start"])]


def retime(cut):
    """New shot times and voice positions: ([{id, start, end, was}], [{line, start}])."""
    shots, voice, at = [], [], 0
    for u, n, lines in cut:
        keep = list(u["shots"])
        while len(keep) > 1 and n / len(keep) < SHOT_MIN * FPS:
            keep.pop()  # a shot under a second says nothing: the beat's first shots carry it
        span, t = sum(b - a for _, a, b in keep), at
        for i, (sid, a, b) in enumerate(keep):
            end = at + n if i == len(keep) - 1 else t + max(1, round(n * (b - a) / span))
            shots.append({"id": sid, "start": t / FPS, "end": end / FPS, "was": (a, b)})
            t = end
        if lines:
            begin = lines[0].get("from", lines[0]["start"])
            lead = min(max(0.0, begin - u["start"]), max(0.0, n / FPS - END_GAP - (lines[-1]["end"] - begin)))
            for l in lines:
                voice.append({"line": l, "start": round(at / FPS + lead + l.get("from", l["start"]) - begin, 3)})
        at += n
    return shots, voice


def retimed_recipe(recipe, plan, shots):
    """Entrances and film-time settings moved with their shots; the CTA button is up for its last 2 s."""
    out, assets = copy.deepcopy(recipe), {a["id"]: a for a in plan["assets"]}
    now = {s["id"]: s for s in shots}

    def fix(e, sid, layer=""):
        s = now.get(sid)
        if not s:
            return
        new, was = s["end"] - s["start"], s["was"][1] - s["was"][0]
        k = min(1.0, new / was)
        for key in ("in", "out"):
            if key in e:
                e[key] = round(e[key] * k, 3)
        if "pack" in e:
            fix(e["pack"], sid)
        if layer.startswith("L8"):
            e["in"] = round(max(0.0, min(e.get("in", 0.0), new - CTA_MIN)), 3)
        if "flat_at" in e.get("v", {}):
            e["v"]["flat_at"] = round(s["start"] + (e["v"]["flat_at"] - s["was"][0]) * k, 3)
    for aid, e in out.get("assets", {}).items():
        if aid in assets:
            fix(e, assets[aid]["shot"], assets[aid]["layer"])
    for g in out.get("groups", []):
        fix(g, next((assets[a]["shot"] for a in g["assets"] if a in assets), None))
    for sid, xs in out.get("extra", {}).items():
        for e in xs:
            fix(e, sid)
    return out


def cut_music(y, beats, target_n, turn, sr):
    """The master's music with its middle taken out on the beat: the opening up to the last beat before `turn` (where the
    end card starts), then the rest from a whole number of beats later, so the lift and the ending stay."""
    import numpy as np
    drop = len(y) / sr - target_n / sr
    b1 = max([b for b in beats if b <= turn + 1e-3], default=None)
    b2 = max([b for b in beats if b1 is not None and b1 < b <= b1 + drop + 1e-3], default=None)
    if b2 is None:  # no beats to cut on: keep the ending only
        b1, b2 = 0.0, drop
    xf = min(int(0.03 * sr), int(b1 * sr))
    i, j = int(b1 * sr), int(b2 * sr)
    ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
    out = y[:i].copy()
    if xf:
        out[-xf:] = out[-xf:] * (1 - ramp) + y[j - xf:j] * ramp
    out = np.concatenate([out, y[j:]])[:target_n]
    out = np.vstack([out, np.zeros((target_n - len(out), y.shape[1]), np.float32)])
    fade = int(0.3 * sr)  # the cut leaves under one beat too much: close it softly
    out[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
    return out


def follow_picture(y, shots, target_n, sr):
    """A sound effect cut the way the picture is: each shot keeps the sound it had."""
    import numpy as np
    out, ramp = np.zeros((target_n, y.shape[1]), np.float32), int(0.02 * sr)
    for s in shots:
        a, n = int(round(s["start"] * sr)), int(round((s["end"] - s["start"]) * sr))
        j = int(round(s["was"][0] * sr))
        seg = y[j:j + n].copy()
        r = min(ramp, len(seg) // 2)
        if r:
            seg[:r] *= np.linspace(0, 1, r, dtype=np.float32)[:, None]
            seg[-r:] *= np.linspace(1, 0, r, dtype=np.float32)[:, None]
        seg = seg[: target_n - a]
        out[a:a + len(seg)] += seg
    return out


# ---- the variants -----------------------------------------------------------------------------------------------------

def load(run):
    run = Path(run)
    d = {k: jload(run / f"{k}.json") for k in ("plan", "edit", "audio", "words", "concept", "edit_recipe", "variants_recipe")}
    for k, tool in (("edit", "compose.py build"), ("audio", "audio.py")):
        if d[k] is None:
            sys.exit(f"ERROR  variants need the master first: {k}.json is missing (run tools/{tool})")
    d["variants_recipe"] = d["variants_recipe"] or {}
    lines = {i: l for i, l in enumerate(d["audio"].get("voice", {}).get("lines", []), 1)}
    d["lines"] = [{**w, "file": lines[w["line"]]["file"]} for w in d["words"] or []]
    return run, d


def hook_b(d):
    """(hook, first voiced line, headline asset id) for hook B, or a reason why it is not made."""
    c, rec = d["concept"] or {}, d["variants_recipe"].get("hook_b") or {}
    hooks = c.get("hooks", [])
    ids = [h["id"] for h in hooks]
    now = next((h for h in hooks if h["id"] == c.get("chosen_hook")), None)
    want = rec.get("hook") or next((i for i in ids if now and ids.index(i) > ids.index(now["id"])), None)
    h = next((h for h in hooks if h["id"] == want), None)
    if not now or not h or h is now:
        return None, "concept.json has no other hook"
    if rec.get("fits") is not True:
        return None, (f"{h['id']} needs a new opening shot: {rec['why']}" if rec.get("fits") is False
                      else f"{h['id']}: look at its visual and the first shot, then set hook_b.fits in variants_recipe.json")
    if not rec.get("why"):
        return None, f"{h['id']}: hook_b.fits needs a why"
    hook_shots = {s["id"] for s in d["plan"]["shots"] if kind_of(s["beat"]) == "hook"}
    head = next((a["id"] for a in d["plan"]["assets"] if a["shot"] in hook_shots and a["layer"].startswith("L5")
                 and (d["edit_recipe"].get("assets", {}).get(a["id"], {}).get("text") or quoted(a.get("description", ""))) == now["on_screen"]), None)
    if not head:
        return None, f"no headline in the first shot carries '{now['on_screen']}'"
    return {"hook": h, "asset": head, "why": rec["why"]}, None


def listing(run, d):
    """Every variant: {tag, kind, size, length_s, ...}; hook B may be {"skipped": why}."""
    plan = d["plan"]
    master, L = plan["master_format"], plan["length_s"]
    m = master.replace(":", "x")
    out = [{"tag": f"{s.replace(':', 'x')}_{L:g}s", "kind": "size", "size": s, "length_s": L} for s in ("1:1", "16:9", "9:16") if s != master]
    times = {s["id"]: (s["start"], s["end"]) for s in d["edit"]["shots"]}
    for t in d["variants_recipe"].get("cutdowns", CUTDOWNS):
        if t < L:
            shots, voice = retime(cutdown(units_of(plan, times, d["lines"]), t))
            out.append({"tag": f"{m}_{t:g}s", "kind": "cutdown", "size": master, "length_s": t, "shots": shots, "voice": voice})
    h, why = hook_b(d)
    out.append({"tag": f"{m}_{L:g}s_hookB", "kind": "hook", "size": master, "length_s": L, **({"hook": h} if h else {"skipped": why})})
    return out


def describe(v):
    if v.get("skipped"):
        return f"SKIP   {v['tag']}: {v['skipped']}"
    if v["kind"] == "cutdown":
        return (f"OK     {v['tag']}: " + ", ".join(f"{s['id']} {s['start']:.2f}-{s['end']:.2f}" for s in v["shots"])
                + "; voice: " + (" / ".join(x["line"]["text"] for x in v["voice"]) or "none"))
    return f"OK     {v['tag']}: " + (f"{v['hook']['hook']['id']} '{v['hook']['hook']['on_screen']}'" if v["kind"] == "hook" else "every shot recomposed")


def build_size(run, d, v):
    plan = d["plan"]
    over = dict(d["variants_recipe"].get("sizes", {}).get(v["size"], {}))
    t = sized_treat(run, v["size"], over.pop("treat", {}))
    letterboxed = [i["asset"] for i in t["items"] if any(o["op"] == "letterbox" for o in i["ops"])]
    return {"plan": plan, "treat": t, "audio": d["audio"], "words": d["words"], "recipe": relayout(d["edit_recipe"], plan["master_format"], v["size"], over)}, \
           {"letterboxed": letterboxed}


def build_cutdown(run, d, v):
    import audio, numpy as np
    n, sr = int(v["length_s"] * audio.SR), audio.SR
    now = {s["id"]: s for s in v["shots"]}
    plan = {**d["plan"], "length_s": v["length_s"],
            "shots": [{**s, "start_s": now[s["id"]]["start"], "end_s": now[s["id"]]["end"]} for s in d["plan"]["shots"] if s["id"] in now]}
    track, words = np.zeros((n, 2), np.float32), []
    for x in v["voice"]:
        l = x["line"]
        begin = l.get("from", l["start"])
        y = audio.stem(run / l["file"], int(round((l["end"] - l["start"]) * sr)))[int(round((begin - l["start"]) * sr)):]
        a = int(round(x["start"] * sr))
        y = y[: n - a]
        track[a:a + len(y)] += y
        by = x["start"] - begin
        words.append({"line": l["line"], "text": l["text"], "start": x["start"], "end": round(l["end"] + by, 3),
                      "words": [{**w, "start": round(w["start"] + by, 3), "end": round(w["end"] + by, 3)} for w in l["words"]]})
    a, L = d["audio"], int(round(d["plan"]["length_s"] * sr))
    music = None
    if a.get("music"):
        music = cut_music(audio.stem(run / a["music"]["file"], L), a["music"].get("beats", []), n, v["shots"][-1]["start"], sr)
    sfx = {s["asset"]: follow_picture(audio.stem(run / s["file"], L), v["shots"], n, sr) for s in a.get("sfx", [])}
    rec = audio.mixdown(run, track, music, sfx, words, n, f"audio/variants/{v['tag']}_mix.wav")
    return {"plan": plan, "treat": jload(run / "treat.json"), "audio": {"mix": rec}, "words": words,
            "recipe": retimed_recipe({**d["edit_recipe"], "cuts_on_beat": False}, d["plan"], v["shots"])}, \
           {"shots": [s["id"] for s in v["shots"]], "voice_lines": [x["line"]["text"] for x in v["voice"]], "mix": rec}


def build_hook(run, d, v):
    import audio, numpy as np
    h, a, sr = v["hook"]["hook"], d["audio"], audio.SR
    old = d["lines"][0]
    text = h.get("spoken") or h["on_screen"]
    script = next(s for s in d["concept"]["script"] if (s.get("voiceover") or "").strip())
    vrec = (jload(run / "audio_recipe.json") or {}).get("voice", {})
    say = text
    for k, x in vrec.get("say", {}).items():
        say = say.replace(k, x)
    folder = run / "audio" / "variants"
    folder.mkdir(parents=True, exist_ok=True)
    line_f, memo = folder / f"{v['tag']}_L01.wav", folder / f"{v['tag']}_L01.json"
    line = jload(memo) if line_f.exists() else None
    if not line or line["say"] != say:  # the same words are not read twice
        lang = ((jload(run / "state.json") or {}).get("settings") or {}).get("voice_language", "English")
        master_pace = a["voice"].get("settings", {}).get("pace")
        with tempfile.TemporaryDirectory() as work:
            voice, settings, placed, _ = audio.read(run, [{"text": text, "say": say, "start_s": script["start_s"], "end_s": script["end_s"]}],
                                                    {**vrec, **({"pace": master_pace} if master_pace else {})}, lang, work)
        line = placed[0]
        audio.write(line_f, line.pop("y"))
        line.update(engine=voice["engine"], settings=settings)
        memo.write_text(json.dumps(line, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    n = int(round(d["plan"]["length_s"] * sr))
    track = audio.stem(run / a["voice"]["file"], n)
    track[int(old["start"] * sr):int(round(old["end"] * sr)) + 1] = 0
    y, at = audio.stem(line_f, int(round((line["end"] - line["start"]) * sr))), int(round(line["start"] * sr))
    track[at:at + len(y)] += y
    words = [{"line": old["line"], "text": text, "start": line["start"], "end": line["end"], "words": line["words"]}, *d["words"][1:]]
    rec = audio.mixdown(run, track, audio.stem(run / a["music"]["file"], n) if a.get("music") else None,
                        {s["asset"]: audio.stem(run / s["file"], n) for s in a.get("sfx", [])}, words, n, f"audio/variants/{v['tag']}_mix.wav")
    recipe = merge(d["edit_recipe"], {"assets": {v["hook"]["asset"]: {"text": h["on_screen"]}}})
    return {"plan": d["plan"], "treat": jload(run / "treat.json"), "audio": {**a, "mix": rec}, "words": words, "recipe": recipe}, \
           {"hook": h["id"], "text": h["on_screen"], "why": v["hook"]["why"], "voice_engine": line["engine"], "mix": rec}


BUILD = {"size": build_size, "cutdown": build_cutdown, "hook": build_hook}


def out_file(run, d, tag):
    master = compose.output_name(run, d["plan"]["master_format"], d["plan"])
    return run / "renders" / "variants" / f"{'_'.join(master.split('_')[:2])}_{tag}.mp4"


def select(items, only):
    tags = {v["tag"] for v in items}
    if only and only - tags:
        sys.exit(f"ERROR  no variant {sorted(only - tags)} (have {sorted(tags)})")
    return [v for v in items if not only or v["tag"] in only]


def cmd_plan(run):
    run, d = load(run)
    items = listing(run, d)
    for v in items:
        print(describe(v))
    return items


def cmd_build(run, only=None):
    run, d = load(run)
    every = listing(run, d)
    old = {i["tag"]: i for i in (jload(run / "variants.json") or {"items": []})["items"]}
    todo = {v["tag"] for v in select(every, only)}
    items = []
    for v in every:
        rec = {k: v[k] for k in ("tag", "kind", "size", "length_s")} | {"file": out_file(run, d, v["tag"]).relative_to(run).as_posix()}
        if v["tag"] not in todo:
            if v["tag"] in old:
                items.append(old[v["tag"]])
            continue
        if v.get("skipped"):
            items.append({**rec, "status": "skipped", "why": v["skipped"]})
            print(describe(v)); continue
        project, notes = BUILD[v["kind"]](run, d, v)
        compose.build(run, {"tag": v["tag"], "size": v["size"], **project})
        items.append({**rec, "status": "built", **notes})
        print(describe(v) + (f"; letterboxed: {', '.join(notes['letterboxed'])}" if notes.get("letterboxed") else ""))
    rec = {"items": items, "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    (run / "variants.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return rec


def built(run, only):
    rec = jload(Path(run) / "variants.json")
    if rec is None:
        sys.exit("ERROR  run tools/variants.py build first")
    return [v for v in select(rec["items"], only) if v["status"] == "built"]


def cmd_check(run, only=None):
    for v in built(run, only):
        print(f"--- {v['tag']}")
        compose.check(run, f"compose_variants/{v['tag']}")


def cmd_render(run, only=None, draft=False):
    run = Path(run)
    for v in built(run, only):
        compose.render_to(run, f"compose_variants/{v['tag']}", jload(run / f"edit_{v['tag']}.json"), run / v["file"], draft)


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds = {"plan": lambda r, o: cmd_plan(r), "build": cmd_build, "check": cmd_check, "render": lambda r, o: cmd_render(r, o, "--draft" in a)}
    if len(a) < 2 or a[0] not in cmds:
        print(__doc__); sys.exit(1)
    cmds[a[0]](a[1], set(a[a.index("--only") + 1].split(",")) if "--only" in a else None)
