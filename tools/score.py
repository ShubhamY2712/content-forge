"""Score and pick (Part 2, Rights & scoring): local CLIP pre-rank of every candidate that passed the rights check,
real frames of the top 3 per asset for the agent to look at, then the best pick and one backup per asset.

  python tools/score.py rank <run> [--assets A01,A04]   CLIP-rank all passed candidates; frames + flags for the top 3
                                                         -> sources/scores.json, sources/frames/<asset>/
  python tools/score.py frames <run> <asset> <key> <image> [<image> ...]
                                                         frames for a browser result (screenshots of the page's player)
  python tools/score.py judge <run> <asset> <key> --verdict ok|reject --score 1-5 --note "..."
        [--reason watermark|competitor|endorsement|text|quality|content] [--convert good|fair|poor]
                                                         --convert is required for 'stock + stylise' assets: how well the
                                                         clip would convert to the run's style (knowledge/styles.json)
                                                         your verdict after looking at the frames; a reject is also
                                                         written to rights.json as "frame: <reason>: <note>"
  python tools/score.py pick <run> <asset> --pick <key> [--backup <key> | --backup-note "..."] --why "..."
  python tools/score.py gap <run> <asset> --reason "..." --proposal rewrite|"AI route"
  python tools/score.py kit <run>                        pick + backup from the brand kit for every brand-kit asset

Keys are "<source>:<source_id>" as in sources/candidates/<asset>.json ("kit:K04" for kit files). Flags from the
tool (faces, text, watermark, logo) are hints for your eyes, never a verdict. scores.json also carries, per asset,
the words said or shown in its shot ("line") and, for stylised assets, what converts well in the style ("convert").
Music assets need 'python tools/music_check.py check' on a candidate before it can be picked.
"""
import argparse, json, math, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
STYLISE = "stock + stylise"
TOP, FRAMES, MAX_PREVIEW = 3, 5, 40 << 20
FLAG_TEXTS = ["a clean photo with no text", "a photo with a watermark across it", "a video frame with subtitles or text captions",
              "a photo with a brand logo on a product"]
FLAG_NAMES = ["watermark", "text", "logo"]
REASONS = ["watermark", "competitor", "endorsement", "text", "quality", "content"]


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def one_picture(paths):
    """True when 2+ frames are byte-for-byte the same file: a page screenshot saved again, not frames of the clip."""
    paths = [Path(x) for x in paths]
    return len(paths) > 1 and all(x.is_file() for x in paths) and len({x.read_bytes() for x in paths}) == 1


SAME = "are all the same picture: take them from the clip playing, at different moments (not the search page)"


def wj(p, data):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def scores_path(run):
    return run / "sources" / "scores.json"


def load_scores(run):
    return rj(scores_path(run)) if scores_path(run).exists() else {}


def load_sources(run):
    p = run / "sources.json"
    return rj(p) if p.exists() else {"assets": {}}


def candidates(run, aid):
    p = run / "sources" / "candidates" / f"{aid}.json"
    return {c["key"]: c for c in rj(p)["candidates"]} if p.exists() else {}


def fetch(url, dest, limit=MAX_PREVIEW):
    import httpx
    try:
        with httpx.stream("GET", url, timeout=60, follow_redirects=True, headers={"User-Agent": "ContentForge/0.1"}) as r:
            if r.status_code != 200:
                return False
            dest.parent.mkdir(parents=True, exist_ok=True)
            n = 0
            with dest.open("wb") as f:
                for chunk in r.iter_bytes(1 << 16):
                    n += len(chunk)
                    if n > limit:
                        break
                    f.write(chunk)
        return n <= limit and dest.stat().st_size > 0
    except Exception:
        return False


def preview_urls(c):
    """Small renditions to take frames from, smallest first (a view, not the pick): [] if the source offers none.
    Anything over MAX_PREVIEW is skipped by fetch()."""
    files = [f for f in c.get("files") or [] if f.get("url") and f.get("width")]
    if files:  # Pixabay, Pexels API
        return [min(files, key=lambda f: f["width"] * f.get("height", f["width"]))["url"]]
    import httpx
    try:
        if c["source"] == "wikimedia":  # Commons transcodes (not every height exists), then the original
            name = c["download_url"].rsplit("/", 1)[1]
            base = c["download_url"].replace("/commons/", "/commons/transcoded/", 1)
            return [f"{base}/{name}.{h}p.webm" for h in (240, 360, 480)] + [c["download_url"]]
        if c["source"] == "nasa":
            files = httpx.get(c["download_url"], timeout=30).json()
            return [f.replace("http://", "https://") for f in files if f.endswith(("~preview.mp4", "~mobile.mp4"))]
        if c["source"] == "archive":
            meta = httpx.get(c["download_url"], timeout=30).json()
            mp4 = sorted((f for f in meta.get("files", []) if f["name"].endswith(".mp4")), key=lambda f: int(f.get("size") or 1 << 40))
            return [f"https://archive.org/download/{meta['metadata']['identifier']}/{f['name']}" for f in mp4[:1]]
    except Exception:
        pass
    return []


def video_frames(path, out_stem, n=FRAMES):
    """n frames spread over the clip (10%..90%), 480 px wide. [] if ffmpeg cannot read it."""
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                   capture_output=True, text=True, timeout=60).stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return []
    out = []
    for i in range(n):
        t = dur * (0.1 + 0.8 * i / max(n - 1, 1))
        f = Path(f"{out_stem}_{i + 1}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1", "-vf", "scale=480:-2", str(f)],
                       capture_output=True, timeout=60)
        if f.exists():
            out.append(f)
    return out


def faces(paths):
    """(most faces in one frame, largest face as a share of the frame) with OpenCV's Haar detector; (None, None) if absent."""
    try:
        import cv2
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        if det.empty():
            return None, None
        most, big = 0, 0.0
        for p in paths:
            img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue
            found = det.detectMultiScale(img, 1.1, 5, minSize=(24, 24))
            most = max(most, len(found))
            big = max([big] + [w * h / (img.shape[0] * img.shape[1]) for (_, _, w, h) in found])
        return most, round(big, 3)
    except Exception:
        return None, None


def flag_probs(paths):
    """Per flag, the highest probability over the frames that CLIP prefers it to 'clean'. None if CLIP is off."""
    import probe
    sims = probe.clip_scores(FLAG_TEXTS, [str(p) for p in paths])
    if not paths or sims[0][0] is None:
        return {k: None for k in FLAG_NAMES}
    out = {k: 0.0 for k in FLAG_NAMES}
    for i in range(len(paths)):
        e = [math.exp(100 * sims[t][i]) for t in range(len(FLAG_TEXTS))]
        for j, k in enumerate(FLAG_NAMES):
            out[k] = max(out[k], round(e[j + 1] / (e[0] + e[j + 1]), 2))
    return out


def flags_for(paths):
    n, big = faces(paths)
    f = flag_probs(paths)
    f.update({"faces": n, "largest_face": big})
    f["look_for"] = [k for k in FLAG_NAMES if (f[k] or 0) >= 0.5] + (["endorsement face"] if (big or 0) >= 0.05 else [])
    return f


def rank(run, only=None):
    import os, probe
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    os.environ.setdefault("HF_HOME", str(Path(os.environ.get("FORGE_DATA_DIR") or ROOT / "data") / "hf"))
    plan, rights = rj(run / "plan.json"), rj(run / "rights.json")
    scores = load_scores(run)
    from lines import for_run, text
    said = for_run(run)
    styles = {x["id"]: x for x in rj(ROOT / "knowledge" / "styles.json")["styles"]}
    style = styles.get(plan.get("style", "cinematic"), styles["cinematic"])
    for a in plan["assets"]:
        aid = a["id"]
        if a["route"] not in STOCK or (only and aid not in only):
            continue
        cands = candidates(run, aid)
        passed = [k for k, v in rights["assets"].get(aid, {}).items() if v["verdict"] == "pass" and k in cands]
        media = a["search"]["media"]
        thumbs = {}
        if media in ("video", "photo"):
            for k in passed:
                c = cands[k]
                if c.get("thumb") and (run / c["thumb"]).exists():
                    thumbs[k] = run / c["thumb"]
                    continue
                dest = run / "sources" / "thumbs" / aid / f"{k.replace(':', '_')}.jpg"
                if dest.exists() or (c.get("preview_url") and fetch(c["preview_url"], dest)):
                    thumbs[k] = dest
        keys = [k for k in passed if k in thumbs] if media in ("video", "photo") else passed
        texts = [a["description"]] + ([a["search"]["context"]] if a["search"].get("context") else [])
        sc = probe.clip_scores(texts, [str(thumbs[k]) for k in keys]) if keys and media in ("video", "photo") else [[None] * len(keys)]
        ctx = sc[1] if len(sc) > 1 else [None] * len(keys)
        ranked = sorted(({"key": k, "clip": d, "context": c, "rank": None if d is None else round(d + (c or 0), 3)}
                         for k, d, c in zip(keys, sc[0], ctx)), key=lambda x: -(x["rank"] if x["rank"] is not None else -9))
        no_thumb = [k for k in passed if k not in keys]
        prev = {t["key"]: t for t in scores.get(aid, {}).get("top", [])}
        top = []
        for r in ranked[:TOP]:
            k, c = r["key"], cands[r["key"]]
            if k in prev and prev[k].get("frames"):
                top.append(prev[k]); continue
            stem = run / "sources" / "frames" / aid / k.replace(":", "_")
            frames = []
            for url in preview_urls(c) if media == "video" else []:
                tmp = run / "sources" / "previews" / f"{aid}_{k.replace(':', '_')}{Path(url.split('?')[0]).suffix or '.mp4'}"
                if fetch(url, tmp):
                    frames = video_frames(tmp, stem)
                tmp.unlink(missing_ok=True)  # a view, not a download: the preview is not kept
                if frames:
                    break
            if not frames and k in thumbs:
                stem.parent.mkdir(parents=True, exist_ok=True)
                f = Path(f"{stem}_1.jpg")
                shutil.copy(thumbs[k], f)
                frames = [f]
            top.append({"key": k, "frames": [str(f.relative_to(run)).replace("\\", "/") for f in frames],
                        "flags": flags_for(frames) if frames else {}, "review": prev.get(k, {}).get("review")})
        scores[aid] = {"media": media, "passed": len(passed), "ranked": ranked, "no_thumb": no_thumb, "top": top,
                       "clip": any(r["clip"] is not None for r in ranked), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                       "line": text(said.get(a["shot"], {}))}
        if a["route"] == STYLISE:
            scores[aid]["convert"] = {"style": style["name"], "good": style["convertible_stock"], "poor": style["poor_stock"]}
        few = [t["key"] for t in top if len(t["frames"]) < 4 and media == "video"]
        print(f"OK     {aid} {media}: {len(passed)} passed, {len(ranked)} ranked, top {', '.join(t['key'] for t in top) or 'none'}"
              + (f"; under 4 frames: {', '.join(few)} (add page screenshots with 'frames')" if few else "")
              + (f"; no thumbnail: {len(no_thumb)}" if no_thumb else ""))
    wj(scores_path(run), scores)
    return 0


def frames(run, aid, key, images):
    scores = load_scores(run)
    if key not in candidates(run, aid):
        sys.exit(f"ERROR  {key} is not a candidate of {aid}")
    given = [Path(img) if Path(img).is_absolute() else run / img for img in images]
    if candidates(run, aid)[key]["media_type"] == "video" and one_picture(given):
        sys.exit(f"ERROR  {aid} {key}: the {len(given)} frames {SAME}")
    rel = []
    for i, img in enumerate(images, 1):
        src = given[i - 1]
        if not src.exists():
            sys.exit(f"ERROR  not found: {img}")
        dest = run / "sources" / "frames" / aid / f"{key.replace(':', '_')}_{i}{src.suffix.lower()}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.resolve() != dest.resolve():
            shutil.copy(src, dest)
        rel.append(str(dest.relative_to(run)).replace("\\", "/"))
    s = scores.setdefault(aid, {"media": None, "passed": 0, "ranked": [], "no_thumb": [], "top": [], "clip": False})
    t = next((x for x in s["top"] if x["key"] == key), None)
    if not t:
        t = {"key": key, "review": None}
        s["top"].append(t)
    t["frames"], t["flags"] = rel, flags_for([run / r for r in rel])
    wj(scores_path(run), scores)
    print(f"OK     {aid} {key}: {len(rel)} frames; look for: {', '.join(t['flags']['look_for']) or 'nothing flagged'}")
    return 0


def judge(run, aid, key, verdict, score, note, reason, convert=None):
    scores = load_scores(run)
    t = next((x for x in scores.get(aid, {}).get("top", []) if x["key"] == key), None)
    if not t:
        sys.exit(f"ERROR  {key} has no frames for {aid}: run 'rank' (or 'frames' for a browser result) first")
    if verdict == "reject" and not reason:
        sys.exit("ERROR  a reject needs --reason")
    a = next((x for x in rj(run / "plan.json")["assets"] if x["id"] == aid), {})
    if a.get("route") == STYLISE and verdict == "ok" and not convert:
        sys.exit(f"ERROR  {aid} will be stylised: say how well the clip converts (--convert good|fair|poor)")
    if key not in rj(run / "rights.json")["assets"].get(aid, {}):
        sys.exit(f"ERROR  {aid} {key} is not in rights.json: run 'py tools/rights.py check <run>' first")
    t["review"] = {"verdict": verdict, "score": score, "note": note, "reason": reason or "",
                   "at": time.strftime("%Y-%m-%dT%H:%M:%S"), **({"convert": convert} if convert else {})}
    wj(scores_path(run), scores)
    if verdict == "reject":
        rights = rj(run / "rights.json")
        r = rights["assets"][aid][key]
        r["verdict"] = "reject"
        r["reasons"] = [x for x in r["reasons"] if not x.startswith("frame:")] + [f"frame: {reason}: {note}"]
        wj(run / "rights.json", rights)
    print(f"OK     {aid} {key}: {verdict} ({score}/5)")
    return 0


def entry(run, aid, key):
    """The record of one pick or backup (download fields are added by download.py)."""
    rights = rj(run / "rights.json")["assets"].get(aid, {})
    r = rights.get(key)
    if not r or r["verdict"] != "pass":
        sys.exit(f"ERROR  {aid} {key}: not passed in rights.json ({'; '.join(r['reasons']) if r else 'not checked'})")
    if key.startswith("kit:"):
        kid = key.split(":", 1)[1]
        k = next(x for x in rj(run / "brief.json")["brand_kit"] if x["id"] == kid)
        return {"key": key, "source": "kit", "source_id": kid, "page_url": k["source_url"], "title": k["description"],
                "creator": rj(run / "brief.json")["brand"], "licence": r["licence"], "group": "kit",
                "credit_line": r["credit_line"], "file": k["file"]}
    c = candidates(run, aid)[key]
    t = next((x for x in load_scores(run).get(aid, {}).get("top", []) if x["key"] == key), None)
    if not t or not t.get("review"):
        sys.exit(f"ERROR  {aid} {key}: look at its frames and record a verdict with 'judge' first")
    if t["review"]["verdict"] != "ok":
        sys.exit(f"ERROR  {aid} {key}: judged {t['review']['verdict']}")
    if c["media_type"] == "video" and one_picture([run / f for f in t.get("frames", [])]):
        sys.exit(f"ERROR  {aid} {key}: its judged frames {SAME}; then judge again")
    a = next(x for x in rj(run / "plan.json")["assets"] if x["id"] == aid)
    if a["route"] == STYLISE and t["review"].get("convert") not in ("good", "fair"):
        sys.exit(f"ERROR  {aid} {key}: converts {t['review'].get('convert', 'not judged')} to the style: pick a clip that converts well")
    import music_check
    if music_check.is_music(a):
        m = t.get("music") or {}
        if m.get("verdict") not in ("keep", "keep with note"):
            sys.exit(f"ERROR  {aid} {key}: music check {m.get('verdict', 'not run')}"
                     + (f" ({'; '.join(m.get('reasons', []))})" if m.get("reasons") else "") + ": run tools/music_check.py check")
    ranked = next((x for x in load_scores(run)[aid]["ranked"] if x["key"] == key), {})
    return {"key": key, "source": c["source"], "source_id": c["source_id"], "page_url": c["page_url"], "title": c.get("title", ""),
            "creator": c.get("creator", ""), "creator_url": c.get("creator_url", ""), "licence": c["licence"],
            "group": c["licence"].get("group"), "credit_line": r["credit_line"], "media": c["media_type"],
            "width": c.get("width"), "height": c.get("height"), "duration_s": c.get("duration_s"),
            "download_url": c.get("download_url", ""), "clip": ranked.get("clip"), "context": ranked.get("context"),
            "score": t["review"]["score"], "note": t["review"]["note"],
            "scored_frame": (t["frames"] or [""])[len(t["frames"]) // 2] if c["media_type"] in ("video", "photo") else "",
            **({"track_url": c["files"][0]["url"]} if c["source"] == "unsplash" and c.get("files") else {}),
            **({"convert": t["review"]["convert"]} if t["review"].get("convert") else {}),
            **({"music": {k: t["music"][k] for k in ("bpm", "duration_s", "verdict", "fixes")}} if t.get("music") else {})}


def content_id(run, aid, key):
    """True when the Sourcer's note or the judge's note marks the track 'Content ID Registered' (Pixabay)."""
    c = candidates(run, aid).get(key, {})
    t = next((x for x in load_scores(run).get(aid, {}).get("top", []) if x["key"] == key), {})
    return "content id" in " ".join([c.get("note", ""), (t.get("review") or {}).get("note", "")]).lower()


def pick(run, aid, pk, backup, backup_note, why):
    if content_id(run, aid, pk):
        sys.exit(f"ERROR  {pk} is 'Content ID Registered': never the pick (a claim can block the ad); "
                 "use it at most as the backup, with a note")
    if not backup and not backup_note:
        sys.exit("ERROR  give --backup <key>, or --backup-note saying why there is no usable second candidate")
    if backup == pk:
        sys.exit("ERROR  the backup must be a different file")
    src = load_sources(run)
    src.pop("review", None)  # a changed pick needs the Producer's review again
    src["assets"][aid] = {"status": "picked", "pick": entry(run, aid, pk), "backup": entry(run, aid, backup) if backup else None,
                          "backup_note": backup_note or "", "why": why, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    wj(run / "sources.json", src)
    print(f"OK     {aid}: pick {pk}" + (f", backup {backup}" if backup else f", no backup ({backup_note})"))
    return 0


def gap(run, aid, reason, proposal):
    src = load_sources(run)
    src.pop("review", None)
    src["assets"][aid] = {"status": "gap", "pick": None, "backup": None,
                          "gap": {"reason": reason, "proposal": proposal}, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    wj(run / "sources.json", src)
    print(f"OK     {aid}: gap ({proposal}): the Executive Producer sends it back to Part 1")
    return 0


def kit(run):
    plan, rights = rj(run / "plan.json"), rj(run / "rights.json")
    src = load_sources(run)
    for a in plan["assets"]:
        if a["route"] != "brand kit" or not a.get("kit_ref"):
            continue
        keys = list(rights["assets"].get(a["id"], {}))
        main = f"kit:{a['kit_ref']}"
        other = next((k for k in keys if k != main), None)
        src["assets"][a["id"]] = {"status": "picked", "pick": entry(run, a["id"], main),
                                  "backup": entry(run, a["id"], other) if other else None,
                                  "backup_note": "" if other else "no second kit file of this type: the brand supplies one",
                                  "why": "Exact asset: brand kit only", "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        print(f"OK     {a['id']}: {main}" + (f", backup {other}" if other else ", no second kit file"))
    wj(run / "sources.json", src)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rank"); r.add_argument("run"); r.add_argument("--assets")
    f = sub.add_parser("frames"); f.add_argument("run"); f.add_argument("asset"); f.add_argument("key"); f.add_argument("images", nargs="+")
    j = sub.add_parser("judge"); j.add_argument("run"); j.add_argument("asset"); j.add_argument("key")
    j.add_argument("--verdict", choices=["ok", "reject"], required=True); j.add_argument("--score", type=int, choices=range(1, 6), required=True)
    j.add_argument("--note", required=True); j.add_argument("--reason", choices=REASONS)
    j.add_argument("--convert", choices=["good", "fair", "poor"])
    p = sub.add_parser("pick"); p.add_argument("run"); p.add_argument("asset"); p.add_argument("--pick", required=True)
    p.add_argument("--backup"); p.add_argument("--backup-note"); p.add_argument("--why", required=True)
    g = sub.add_parser("gap"); g.add_argument("run"); g.add_argument("asset"); g.add_argument("--reason", required=True)
    g.add_argument("--proposal", choices=["rewrite", "AI route"], required=True)
    k = sub.add_parser("kit"); k.add_argument("run")
    a = ap.parse_args(argv)
    run = Path(a.run)
    if a.cmd == "rank":
        return rank(run, set(a.assets.split(",")) if a.assets else None)
    if a.cmd == "frames":
        return frames(run, a.asset, a.key, a.images)
    if a.cmd == "judge":
        return judge(run, a.asset, a.key, a.verdict, a.score, a.note, a.reason, a.convert)
    if a.cmd == "pick":
        return pick(run, a.asset, a.pick, a.backup, a.backup_note, a.why)
    if a.cmd == "gap":
        return gap(run, a.asset, a.reason, a.proposal)
    return kit(run)


if __name__ == "__main__":
    sys.exit(main())
