"""Stock probe (Part 1): a quick look at whether each stock-route asset in plan.json can be found, before the plan
is locked. Not sourcing: nothing is downloaded except small preview thumbnails for a frame check.

  python tools/probe.py <run folder> [--assets A01,A04] [-n 20]

For every asset whose route is stock (as-is, edited, + real pack) and that has a search brief:
  1. each short query goes to the API sources for its media type (video: Pixabay; photo: Pixabay, Unsplash,
     Openverse; audio: Freesound CC0); music has no API source and is left to the browser
  2. results are kept only if one of search.tags appears in their tags or title and none of search.avoid does
     (Pixabay matches any single word of a query, so the tag filter does the real narrowing)
  3. up to 8 kept previews are scored with local CLIP against the asset description, plus against search.context
     when the brief sets one (e.g. "Indian city street, Indian people"), so clips in the right setting rank first;
     the top 3 thumbnails stay in probe/<asset>_<n>.jpg for the agent's frame check
  4. probe.status: likely (5+ kept), weak (1-4), none (0), or failed when every search errored (no network, source
     down, key missing: an error is not a finding) is written into plan.json; the agent then checks the
     frames, adds browser results (Pexels) and may change the status, with a note. Probing an asset again redoes
     only the API results: browser searches and results and the note already in plan.json are kept

Prints one line per asset. Exit 1 if plan.json is missing or an asset has no search brief.
"""
import argparse, json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "mcp"))
sys.path.insert(0, str(ROOT / "tools"))
STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
CLIP_CANDIDATES, TOP = 8, 3


def searchers():
    """media type -> list of (source name, search function(query, orientation, n) -> result dict)."""
    import pixabay_mcp, freesound_mcp, search_adapters as sa
    return {
        "video": [("pixabay", lambda q, o, n: pixabay_mcp.search_videos(query=q, orientation=o, min_height=720,
                                                                         min_duration_s=None, max_duration_s=None, per_page=n, page=1))],
        "photo": [("pixabay", lambda q, o, n: pixabay_mcp.search_images(query=q, orientation=o, min_height=720, per_page=n, page=1)),
                  ("unsplash", lambda q, o, n: sa.unsplash(q, o, n)),
                  ("openverse", lambda q, o, n: sa.openverse(q, "images", o, n))],
        "audio": [("freesound", lambda q, o, n: freesound_mcp.search_sounds(query=q, cc0_only=True, min_duration_s=None,
                                                                           max_duration_s=None, page_size=n, page=1))],
        "music": [],
    }


def matches(c, tags, avoid):
    text = " ".join([c.get("title") or ""] + c.get("tags", [])).lower()
    return any(t.lower() in text for t in tags) and not any(a.lower() in text for a in avoid)


def fetch_thumb(url, dest):
    import httpx
    try:
        r = httpx.get(url, timeout=30, follow_redirects=True)
        if r.status_code == 200 and r.content:
            dest.write_bytes(r.content)
            return True
    except httpx.HTTPError:
        pass
    return False


_clip = None


def clip_scores(texts, paths):
    """Cosine similarity of each image to each text with CLIP ViT-B-32 (local, HF cache on the data drive):
    one list per text. None everywhere if CLIP cannot load (the agent's frame check still decides)."""
    global _clip
    try:
        import torch, open_clip
        from PIL import Image
        if _clip is None:
            model, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
            _clip = (model.eval(), pre, open_clip.get_tokenizer("ViT-B-32"))
        model, pre, tok = _clip
        with torch.no_grad():
            t = model.encode_text(tok(texts)).float()
            imgs = torch.stack([pre(Image.open(p).convert("RGB")) for p in paths])
            i = model.encode_image(imgs).float()
        t /= t.norm(dim=-1, keepdim=True)
        i /= i.norm(dim=-1, keepdim=True)
        return [[round(float(v), 3) for v in col] for col in (i @ t.T).T]
    except Exception as e:  # missing model or package: report, keep going
        print(f"WARN   CLIP not used ({str(e)[:100]})")
        return [[None] * len(paths) for _ in texts]


def probe_asset(a, run, srcs, n):
    s = a["search"]
    orient = None if s["orientation"] == "any" else s["orientation"]
    searched, pool = [], {}
    for name, fn in srcs.get(s["media"], []):
        for q in s["queries"]:
            err = None
            try:
                res = fn(q, orient, n)
                total, cands = res.get("total", 0), res.get("candidates", [])
            except Exception as e:  # a source down, no network or a key missing: logged, others still searched
                print(f"WARN   {a['id']} {name} '{q}': {str(e)[:120]}")
                total, cands, err = 0, [], str(e)[:200]
            kept = [c for c in cands if matches(c, s["tags"], s["avoid"])]
            searched.append({"source": name, "query": q, "total": int(total), "kept": len(kept), "via": "api",
                             **({"error": err} if err else {})})
            for c in kept:
                pool.setdefault((c["source"], c["source_id"]), c)
    kept = list(pool.values())
    status = "likely" if len(kept) >= 5 else "weak" if kept else "none"
    if searched and all("error" in x for x in searched):  # nothing was really searched: not the same as nothing found
        status = "failed"
    top = []
    if kept and s["media"] != "audio":
        folder = run / "probe"
        folder.mkdir(exist_ok=True)
        got = []
        for i, c in enumerate(kept[:CLIP_CANDIDATES]):
            dest = folder / f"tmp_{a['id']}_{i}.jpg"
            if c.get("preview_url") and fetch_thumb(c["preview_url"], dest):
                got.append((c, dest))
        texts = [a["description"]] + ([s["context"]] if s.get("context") else [])
        sc = clip_scores(texts, [d for _, d in got]) if got else [[]]
        desc, ctx = sc[0], (sc[1] if len(sc) > 1 else [None] * len(got))
        rank = lambda d, c: -1 if d is None else d + (c or 0)  # setting counts as much as content
        ranked = sorted(zip(got, desc, ctx), key=lambda x: -rank(x[1], x[2]))
        for old in folder.glob(f"{a['id']}_*.jpg"):  # thumbs of an earlier probe of this asset
            old.unlink()
        for n, ((c, dest), score, cscore) in enumerate(ranked):
            if n < TOP:
                final = folder / f"{a['id']}_{n + 1}.jpg"
                dest.replace(final)
                top.append({"source": c["source"], "source_id": c["source_id"], "page_url": c["page_url"],
                            "thumb": f"probe/{final.name}", "clip_score": score, "context_score": cscore})
            else:
                dest.unlink()
    elif kept:  # sounds: no thumbnail, the page is the check
        top = [{"source": c["source"], "source_id": c["source_id"], "page_url": c["page_url"], "thumb": "", "clip_score": None}
               for c in kept[:TOP]]
    if s["media"] == "music":
        print(f"NOTE   {a['id']} music: no API source; search Pixabay music / Mixkit in the browser and fill the probe")
    return {"status": status, "searched": searched, "top": top}, kept


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--assets", help="comma-separated asset ids (default: every stock-route asset)")
    ap.add_argument("-n", type=int, default=20, help="results per query per source")
    args = ap.parse_args()
    run = Path(args.run)
    plan_path = run / "plan.json"
    if not plan_path.exists():
        print(f"MISSING {plan_path}"); return 1
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")  # FORGE_DATA_DIR, keys: before HF_HOME is set and CLIP loads
    os.environ.setdefault("HF_HOME", str(Path(os.environ.get("FORGE_DATA_DIR") or ROOT / "data") / "hf"))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    want = set(args.assets.split(",")) if args.assets else None
    srcs, raw, bad = searchers(), {}, 0
    for a in plan["assets"]:
        if a["route"] not in STOCK or (want and a["id"] not in want):
            continue
        if not a.get("search"):
            print(f"ERROR  {a['id']}: stock route without a search brief"); bad += 1; continue
        prev = a.get("probe") or {}
        a["probe"], kept = probe_asset(a, run, srcs, args.n)
        # keep what people and the browser added (Pexels, music sites, frame checks' note); only API results are redone
        api = {name for name, _ in srcs.get(a["search"]["media"], [])}
        a["probe"]["searched"] += [x for x in prev.get("searched", []) if x["source"] not in api]
        a["probe"]["top"] = ([x for x in prev.get("top", []) if x["source"] not in api] + a["probe"]["top"])[:6]
        if prev.get("note"):
            a["probe"]["note"] = prev["note"]
        raw[a["id"]] = [{"source": c["source"], "id": c["source_id"], "page": c["page_url"], "title": c.get("title", ""),
                         "tags": c.get("tags", [])[:12]} for c in kept]
        hits = sum(x["kept"] for x in a["probe"]["searched"])
        print(f"{a['probe']['status'].upper():7}{a['id']} {a['shot']} {a['asset']}: {len(kept)} kept of {hits} tag matches, "
              f"{len(a['probe']['top'])} thumbs")
    plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    (run / "probe").mkdir(exist_ok=True)
    (run / "probe" / "probe_raw.json").write_text(json.dumps(raw, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
