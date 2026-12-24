"""Part 3 final-review checks: measure every render against the numbers in the spec, grab review frames, and record the
Post-production Supervisor's look check. Writes qc/qc.json, qc/frames/ and delivery/contact_sheet.jpg.

  python tools/qc.py measure <run>                          the master (and every variant in renders/variants/)
  python tools/qc.py review <run> ready|changes [--note SH06 "text" --to "Editor & sound"] ...
                                                            the Supervisor's verdict after looking at qc/frames/

Checks (each render): duration = plan length +-1 frame; 30 fps; -16 LUFS +-1 and true peak at most -1 dBTP; no black
run over 2 frames; no frozen picture over 0.5 s before the end card (it may hold); every text box inside the safe zone; the real product at least 12 %
of the frame height on product shots; CTA on screen 2 s or more at the end; every generated asset tagged synthetic;
seconds by source add up to the length.
"""
import json, re, subprocess, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOCK = {"stock as-is", "stock edited", "stock + real pack"}
FPS, LUFS, LUFS_TOL, TP_MAX = 30, -16.0, 1.0, -1.0
BLACK_FRAMES, FREEZE_S, PACK_MIN, CTA_MIN = 2, 0.5, 0.12, 2.0


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else None


def probe(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    return {"duration": float(d["format"]["duration"]), "fps": num / den, "w": v["width"], "h": v["height"],
            "audio": any(s["codec_type"] == "audio" for s in d["streams"])}


def scan(video, has_audio, duration=None):
    """One ffmpeg pass: black runs, frozen runs, integrated loudness and true peak."""
    cmd = ["ffmpeg", "-nostats", "-hide_banner", "-i", str(video), "-vf",
           f"blackdetect=d={BLACK_FRAMES / FPS:.3f}:pic_th=0.98,freezedetect=n=0.0003:d={FREEZE_S}"]
    cmd += ["-af", "ebur128=peak=true"] if has_audio else ["-an"]
    err = subprocess.run(cmd + ["-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    black = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)]
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    lens = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", err)]
    summary = err[err.rfind("Summary:"):] if "Summary:" in err else ""
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    tp = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", summary, re.S)
    if duration is not None and len(starts) > len(lens):  # a freeze that lasts to the end gets no duration line
        lens.append(round(duration - starts[-1], 3))
    return {"black": black, "freeze": list(zip(starts, lens)), "lufs": float(i.group(1)) if i else None,
            "tp": (float(tp.group(1)) if tp and tp.group(1) != "-inf" else None)}


def check(cid, ok, value, limit, note=""):
    return {"id": cid, "ok": bool(ok), "value": value, "limit": limit, **({"note": note} if note else {})}


def split_of(plan, edit, generated):
    """Seconds by source of each shot's main asset as it is in the cut (stand-ins count as made in edit)."""
    assets = {a["id"]: a for a in plan["assets"]}
    gen = {i["asset"] for i in (generated or {}).get("items", []) if i.get("status", "pass") == "pass"}
    out = {}
    for s in edit["shots"]:
        main = next((x["main_asset"] for x in plan["shots"] if x["id"] == s["id"]), None)
        route = assets.get(main, {}).get("route", "made in edit")
        if route in ("AI from reference", "fully AI"):
            b = "AI" if main in gen else "made in edit"
        else:
            b = ("stylised" if route == "stock + stylise" else "stock" if route in STOCK else "brand kit" if route == "brand kit" else "made in edit")
        out[b] = round(out.get(b, 0) + s["end"] - s["start"], 3)
    return out


def measure_one(video, plan, edit, generated):
    info, length = probe(video), edit["length_s"]
    sc = scan(video, info["audio"], info["duration"])
    H, safe = info["h"], edit["safe"]
    assets = {a["id"]: a for a in plan["assets"]}
    W = info["w"]
    cs = [check("duration", abs(info["duration"] - length) <= 1 / FPS + 1e-3, round(info["duration"], 3), f"{length:g} s +-1 frame"),
          check("fps", abs(info["fps"] - FPS) < 0.01, round(info["fps"], 3), FPS),
          check("loudness", sc["lufs"] is not None and abs(sc["lufs"] - LUFS) <= LUFS_TOL, sc["lufs"], f"{LUFS:g} LUFS +-{LUFS_TOL:g}"),
          check("true_peak", sc["tp"] is not None and sc["tp"] <= TP_MAX, sc["tp"], f"<= {TP_MAX:g} dBTP")]
    long_black = [(a, b) for a, b in sc["black"] if b - a > BLACK_FRAMES / FPS + 1e-3]
    cs.append(check("black_frames", not long_black, [[round(a, 2), round(b, 2)] for a, b in long_black], f"no run over {BLACK_FRAMES} frames"))
    end_card = edit["shots"][-1]["start"]  # the end card may hold still: that is the CTA's moment
    frozen = [(a, d) for a, d in sc["freeze"] if a < end_card - 1e-3]
    cs.append(check("frozen", not frozen, [[round(a, 2), round(d, 2)] for a, d in frozen],
                    f"no still picture over {FREEZE_S:g} s before the end card"))
    outside = []
    for s in edit["shots"]:
        for l in s["layers"]:
            if "text" in l or l.get("group"):
                x, y, w, h = l["box"]
                if x < safe["left"] or y < safe["top"] or x + w > W - safe["right"] or y + h > H - safe["bottom"]:
                    outside.append(f"{s['id']} {l['asset']} {l['box']}")
    cs.append(check("safe_zone", not outside, outside, "every text box inside the safe zone"))
    small = []
    for s in edit["shots"]:
        for l in s["layers"]:
            if l.get("kit") and assets.get(l["asset"], {}).get("layer", "").startswith("L2") and l["box"][3] < PACK_MIN * H:
                small.append(f"{s['id']} {l['asset']} {l['box'][3]} px")
    cs.append(check("pack_size", not small, small, f"product box at least {PACK_MIN:.0%} of the frame height"))
    cta = []
    for s in edit["shots"]:
        for l in s["layers"]:
            if assets.get(l["asset"], {}).get("layer", "").startswith("L8"):
                shown_to = s["start"] + l["out"]
                cta.append(round(min(shown_to, length) - (s["start"] + l["in"]), 2) if abs(shown_to - length) < 0.05 else 0.0)
    cs.append(check("cta", bool(cta) and max(cta) >= CTA_MIN, max(cta) if cta else None, f"CTA on screen >= {CTA_MIN:g} s at the end"))
    untagged = [i["asset"] for i in (generated or {}).get("items", []) if not i.get("synthetic")]
    cs.append(check("synthetic_tags", not untagged, untagged, "every generated asset tagged synthetic"))
    sp = split_of(plan, edit, generated)
    cs.append(check("split", abs(sum(sp.values()) - length) < 0.01, sp, f"adds up to {length:g} s"))
    return cs


def frames(run, video, edit, per_shot=4, tag=""):
    """4 frames per shot in qc/frames/ (a variant's in qc/frames/<tag>/) and one contact sheet in delivery/."""
    out = run / "qc" / "frames" / tag
    out.mkdir(parents=True, exist_ok=True)
    last = probe(video)["duration"] - 1.5 / FPS  # a short render: grab its last frame, never past the end
    mids = []
    for s in edit["shots"]:
        d = s["end"] - s["start"]
        for k in range(per_shot):
            t = min(s["start"] + (k + 0.5) * d / per_shot, last)
            f = out / f"{s['id']}_{k + 1}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=540:-2", str(f)], check=True)
            if k == per_shot // 2:
                mids.append(f)
    from PIL import Image
    ims = [Image.open(f) for f in mids]
    w, h = ims[0].size
    cols = 3 if w > h else len(ims)
    sheet = Image.new("RGB", (cols * (w + 12) + 12, -(-len(ims) // cols) * (h + 12) + 12), (24, 26, 28))
    for i, im in enumerate(ims):
        sheet.paste(im, (12 + i % cols * (w + 12), 12 + i // cols * (h + 12)))
    (run / "delivery").mkdir(exist_ok=True)
    sheet.save(run / "delivery" / (f"contact_sheet_{tag}.jpg" if tag else "contact_sheet.jpg"), quality=88)


def renders(run):
    master = sorted((run / "renders" / "master").glob("*.mp4"))
    variants = sorted((run / "renders" / "variants").glob("*.mp4")) if (run / "renders" / "variants").exists() else []
    return [("master", m) for m in master] + [("variant", v) for v in variants]


def measure(run):
    run = Path(run)
    plan, edit, generated = jload(run / "plan.json"), jload(run / "edit.json"), jload(run / "generated.json")
    old = jload(run / "qc" / "qc.json") or {}
    results = []
    for kind, video in renders(run):
        e = edit
        if kind == "variant":  # a variant has its own cut list, edit_<tag>.json (tools/variants.py)
            tag = video.stem.split("_", 2)[-1]
            e = jload(run / f"edit_{tag}.json")
            if e is None:
                sys.exit(f"ERROR  {video.name}: edit_{tag}.json is missing (run tools/variants.py build), or delete the old render")
            frames(run, video, e, tag=tag)
        cs = measure_one(video, plan, e, generated)
        ok = all(c["ok"] for c in cs)
        results.append({"file": video.relative_to(run).as_posix(), "kind": kind, "ok": ok, "checks": cs})
        print(f"{'OK' if ok else 'FAIL':6} {video.name}: " + ", ".join(f"{c['id']}" + ("" if c["ok"] else f" ({c['value']})") for c in cs if not c["ok"]) or "all checks pass")
    if not results:
        sys.exit("ERROR  no render in renders/master/: run tools/compose.py render first")
    frames(run, run / results[0]["file"], edit)
    qc = {"renders": results, "split": split_of(plan, edit, generated), "review": old.get("review"),
          "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    (run / "qc").mkdir(exist_ok=True)
    (run / "qc" / "qc.json").write_text(json.dumps(qc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"qc/qc.json: {sum(r['ok'] for r in results)}/{len(results)} renders pass; frames in qc/frames/, delivery/contact_sheet.jpg")
    return qc


def review(run, verdict, notes):
    run = Path(run)
    qc = jload(run / "qc" / "qc.json")
    if qc is None:
        sys.exit("ERROR  run qc.py measure first")
    if verdict not in ("ready", "changes"):
        sys.exit("ERROR  verdict is ready or changes")
    if verdict == "ready" and not all(r["ok"] for r in qc["renders"]):
        sys.exit("ERROR  a render fails a measured check: it cannot be ready")
    if verdict == "changes" and not notes:
        sys.exit("ERROR  changes need at least one --note <shot> \"what to change\"")
    qc["review"] = {"verdict": verdict, "notes": [{"shot": n[0], "note": n[1], **({"owner": n[2]} if len(n) > 2 else {})} for n in notes],
                    "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    (run / "qc" / "qc.json").write_text(json.dumps(qc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"review: {verdict}" + "".join(f"\n  {n[0]}: {n[1]}" + (f" -> {n[2]}" if len(n) > 2 else "") for n in notes))


def parse_notes(rest):
    """--note <shot> "what to change" [--to "<role that fixes it>"], repeated."""
    notes = []
    while rest:
        if rest[0] == "--note" and len(rest) >= 3:
            notes.append((rest[1], rest[2])); rest = rest[3:]
        elif rest[0] == "--to" and len(rest) >= 2 and notes and len(notes[-1]) == 2:
            notes[-1] += (rest[1],); rest = rest[2:]
        else:
            sys.exit(f"ERROR  cannot read {' '.join(rest)}: use --note <shot> \"what to change\" --to \"<role that fixes it>\"")
    return notes


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "measure":
        measure(a[1])
    elif len(a) >= 3 and a[0] == "review":
        review(a[1], a[2], parse_notes(a[3:]))
    else:
        print(__doc__); sys.exit(1)
