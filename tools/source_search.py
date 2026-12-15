"""Source search (Part 2, Sourcer): find candidates for one stock-route asset of an approved plan.

  python tools/source_search.py search <run> <asset>      API sources for the asset's media (see ROUTES); writes
                                                           sources/candidates/<asset>.json
  python tools/source_search.py browse <run> <asset> --source pexels --query "local train" --total 40
                                                           record a browser search (results counted on the page)
  python tools/source_search.py add <run> <asset> --source pexels --id 1234 --page <url> --title "..."
        --creator "..." [--creator-url ...] [--width 1080 --height 1920] [--duration 12] [--thumb sources/thumbs/A01/pexels_1234.png]
        [--query "local train"] [--note "what you saw"]    add one browser result
  python tools/source_search.py status <run>               candidates per stock-route asset

Queries: the asset's own 1-3 word queries, plus "indian <query>" for up to 2 queries when search.context names
India and the query does not. Filters: one of search.tags must appear in the title or tags and none of search.avoid
may (competitor names are checked later by rights.py as a flag: a word like "noise" is also a common tag). Each
Sourcer writes only its asset's file, so up to 4 run at once without clashing.
"""
import argparse, json, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "mcp"))
sys.path.insert(0, str(ROOT / "tools"))
STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
STYLISE = "stock + stylise"
CONTEXT_EXTRA = 2

# media -> API sources searched by default (Pexels joins video and photo when PEXELS_API_KEY is set).
ROUTES = {"video": ["pixabay", "wikimedia", "nasa", "archive"],
          "photo": ["pixabay", "unsplash", "openverse", "wikimedia"],
          "audio": ["freesound", "openverse"],
          "music": ["openverse", "archive"]}
# Searched only when the asset's search.sources names them.
ON_REQUEST = {"met", "aic", "polyhaven", "ambientcg"}
# Browser-only sources and their licence (knowledge/licences.md).
BROWSER = {
    "pexels": {"name": "Pexels License", "url": "https://www.pexels.com/license/", "ads_ok": True, "credit": "optional",
               "group": "A", "limits": "No implied endorsement by people shown; trademarks and logos not in focus."},
    "mixkit": {"name": "Mixkit Free License", "url": "https://mixkit.co/license/", "ads_ok": True, "credit": "none",
               "group": "A", "limits": "Free License items only (Restricted License = never); check the item page."},
    "coverr": {"name": "Coverr License", "url": "https://coverr.co/license", "ads_ok": True, "credit": "none",
               "group": "A", "limits": "No resale of the clip itself."},
    "pixabay": {"name": "Pixabay Content License", "url": "https://pixabay.com/service/license-summary/", "ads_ok": True,
                "credit": "optional", "group": "A", "limits": "Music and SFX pages; no implied endorsement."},
    "youtube-audio-library": {"name": "YouTube Audio Library (no attribution required)", "url": "https://studio.youtube.com/",
                              "ads_ok": True, "credit": "none", "group": "A", "limits": "Only tracks marked 'no attribution required'."},
}


def searcher(source, media):
    """(query, orientation, n) -> {"total", "candidates"} for an API source, or None if it has no such media."""
    import search_adapters as sa
    if source == "pixabay":
        import pixabay_mcp as px
        if media == "video":
            return lambda q, o, n: px.search_videos(query=q, orientation=o, min_height=720, min_duration_s=None,
                                                    max_duration_s=None, per_page=max(n, 3), page=1)
        if media == "photo":
            return lambda q, o, n: px.search_images(query=q, orientation=o, min_height=720, per_page=max(n, 3), page=1)
        return None
    if source == "pexels" and media in ("video", "photo"):
        import pexels_mcp as pe
        if media == "video":
            return lambda q, o, n: pe.search_videos(query=q, orientation=o, min_height=720, min_duration_s=None,
                                                    max_duration_s=None, per_page=n, page=1, locale=None)
        return lambda q, o, n: pe.search_photos(query=q, orientation=o, min_height=720, per_page=n, page=1, locale=None)
    if source == "freesound" and media == "audio":
        import freesound_mcp as fs
        return lambda q, o, n: fs.search_sounds(query=q, cc0_only=False, min_duration_s=None, max_duration_s=None,
                                                page_size=n, page=1)
    if source == "unsplash" and media == "photo":
        return lambda q, o, n: sa.unsplash(q, o, n)
    if source == "openverse" and media in ("photo", "audio", "music"):
        return lambda q, o, n: sa.openverse(q, "images" if media == "photo" else "audio", o, n)
    if source in sa.NO_KEY:
        m = "audio" if media == "music" else media
        if source in ("met", "aic", "polyhaven", "ambientcg") and m != "photo":
            return None
        if source == "nasa" and m not in ("video", "photo", "audio"):
            return None
        return lambda q, o, n: sa.NO_KEY[source](q, m, o, n)
    return None


def sources_for(search, have_pexels_key):
    media, extra = search["media"], set(search.get("sources") or [])
    names = list(ROUTES[media]) + (["pexels"] if have_pexels_key and media in ("video", "photo") else [])
    names += sorted(s for s in extra & (ON_REQUEST | {"wikimedia", "nasa", "archive", "openverse", "unsplash"}) if s not in names)
    return names


def queries(search):
    qs = list(search["queries"])
    if re.search(r"\bindia", search.get("context", ""), re.I):
        add = [f"indian {q}" for q in qs if "india" not in q.lower() and len(q.split()) <= 2][:CONTEXT_EXTRA]
        qs += [q for q in add if q not in qs]
    return qs


def text_of(c):
    return " ".join([c.get("title") or ""] + list(c.get("tags") or [])).lower()


def kept(c, tags, avoid):
    """Why a result is dropped, or '' if it stays."""
    t = text_of(c)
    hit = next((a for a in avoid if re.search(rf"\b{re.escape(a.lower())}\b", t)), None)
    if hit:
        return f"avoid word: {hit}"
    if not any(x.lower() in t for x in tags):
        return "no tag match"
    return ""


def asset_of(run, aid):
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8-sig"))
    a = next((x for x in plan["assets"] if x["id"] == aid), None)
    if not a:
        sys.exit(f"ERROR  {aid} not in plan.json")
    if a["route"] not in STOCK or not a.get("search"):
        sys.exit(f"ERROR  {aid} is not a stock-route asset with a search brief (route: {a['route']})")
    return a


def path_of(run, aid):
    return run / "sources" / "candidates" / f"{aid}.json"


def load(run, aid, a):
    p = path_of(run, aid)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8-sig"))
    return {"asset": aid, "media": a["search"]["media"], "searched": [], "candidates": [], "dropped": {}}


def save(run, data):
    p = path_of(run, data["asset"])
    p.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    p.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return p


def search(run, aid, n=20):
    import os
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    a = asset_of(run, aid)
    s = a["search"]
    orient = None if s["orientation"] == "any" else s["orientation"]
    avoid = list(s["avoid"])
    data = load(run, aid, a)
    api = set()
    data["searched"] = [x for x in data["searched"] if x.get("by") == "browser"]  # API part is redone, browser kept
    data["candidates"] = [c for c in data["candidates"] if c.get("found_by") == "browser"]
    have = {c["key"] for c in data["candidates"]}
    dropped = {}
    for src in sources_for(s, bool(os.environ.get("PEXELS_API_KEY", "").strip())):
        fn = searcher(src, s["media"])
        if not fn:
            continue
        api.add(src)
        for q in queries(s):
            try:
                res = fn(q, orient, n)
                total, cands = int(res.get("total") or 0), res.get("candidates", [])
            except Exception as e:  # a source down or a key missing: logged, the others still run
                print(f"WARN   {aid} {src} '{q}': {str(e)[:120]}")
                data["searched"].append({"source": src, "query": q, "total": 0, "kept": 0, "by": "api", "error": str(e)[:120]})
                continue
            k = 0
            for c in cands:
                why = kept(c, s["tags"], avoid)
                if why:
                    dropped[why] = dropped.get(why, 0) + 1
                    continue
                key = f"{c['source']}:{c['source_id']}"
                if key in have:
                    continue
                have.add(key)
                data["candidates"].append({**c, "key": key, "query": q, "found_by": "api"})
                k += 1
            data["searched"].append({"source": src, "query": q, "total": total, "kept": k, "by": "api"})
    data["dropped"] = dropped
    p = save(run, data)
    n_api = sum(1 for c in data["candidates"] if c["found_by"] == "api")
    print(f"OK     {aid}: {n_api} API candidates from {', '.join(sorted(api))}; dropped {sum(dropped.values())} "
          f"({', '.join(f'{v} {k}' for k, v in sorted(dropped.items()))}) -> {p.relative_to(run)}")
    where = {"video": "Pexels (then Mixkit, Coverr)", "photo": "Pexels", "audio": "Pixabay sound effects / Mixkit",
             "music": "Pixabay Music / Mixkit / YouTube Audio Library"}[s["media"]]
    print(f"NOTE   {aid}: browser next ({where}): a few searches, record each with 'browse', add usable results with 'add'")
    from lines import for_run, text
    said = text(for_run(run).get(a["shot"], {}))
    if said:
        print(f"LINE   {aid} ({a['shot']}): {said}: the clip has to work under these words")
    if a.get("alt_of"):
        print(f"NOTE   {aid}: alternate background for {a['alt_of']}: same framing and light as the main one, a different setting")
    if a["route"] == STYLISE:
        print(f"NOTE   {aid}: will be stylised: never put style words in the query; look for clear subjects, simple motion, clean backgrounds")
    return 0


def browse(run, aid, source, query, total):
    if source not in BROWSER:
        sys.exit(f"ERROR  {source}: not a browser source in knowledge/licences.md ({', '.join(BROWSER)})")
    a = asset_of(run, aid)
    data = load(run, aid, a)
    data["searched"].append({"source": source, "query": query, "total": total, "kept": 0, "by": "browser"})
    save(run, data)
    print(f"OK     {aid}: browser search recorded ({source} '{query}', {total} results)")
    return 0


def add(run, aid, args):
    a = asset_of(run, aid)
    if args.source not in BROWSER:
        sys.exit(f"ERROR  {args.source}: not a browser source in knowledge/licences.md ({', '.join(BROWSER)})")
    if args.thumb and not (run / args.thumb).exists():
        sys.exit(f"ERROR  thumb not found: {args.thumb}")
    data = load(run, aid, a)
    key = f"{args.source}:{args.id}"
    if any(c["key"] == key for c in data["candidates"]):
        print(f"OK     {aid}: {key} already listed"); return 0
    w, h = args.width, args.height
    orient = None if not (w and h) else "square" if 0.9 <= w / h <= 1.1 else "landscape" if w > h else "portrait"
    data["candidates"].append({
        "source": args.source, "source_id": str(args.id), "media_type": "audio" if a["search"]["media"] in ("audio", "music") else a["search"]["media"],
        "title": args.title, "tags": [], "page_url": args.page, "creator": args.creator, "creator_url": args.creator_url or "",
        "duration_s": args.duration, "width": w, "height": h, "fps": None, "orientation": orient,
        "preview_url": "", "download_url": args.page, "files": [], "licence": BROWSER[args.source],
        "key": key, "query": args.query or "", "found_by": "browser", "thumb": args.thumb or "",
        **({"note": args.note} if args.note else {})})
    for x in reversed(data["searched"]):  # count it against the matching browser search
        if x.get("by") == "browser" and x["source"] == args.source and (not args.query or x["query"] == args.query):
            x["kept"] += 1
            break
    save(run, data)
    print(f"OK     {aid}: added {key}")
    return 0


def status(run):
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8-sig"))
    for a in plan["assets"]:
        if a["route"] not in STOCK:
            continue
        p = path_of(run, a["id"])
        if not p.exists():
            print(f"MISSING {a['id']} {a['shot']} {a['search']['media']}"); continue
        d = json.loads(p.read_text(encoding="utf-8-sig"))
        by = {}
        for c in d["candidates"]:
            by[c["source"]] = by.get(c["source"], 0) + 1
        print(f"OK      {a['id']} {a['shot']} {d['media']}: {len(d['candidates'])} candidates "
              f"({', '.join(f'{k} {v}' for k, v in sorted(by.items())) or 'none'}), {len(d['searched'])} searches")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("run"); s.add_argument("asset"); s.add_argument("-n", type=int, default=20)
    b = sub.add_parser("browse"); b.add_argument("run"); b.add_argument("asset")
    b.add_argument("--source", required=True); b.add_argument("--query", required=True); b.add_argument("--total", type=int, required=True)
    d = sub.add_parser("add"); d.add_argument("run"); d.add_argument("asset")
    for f in ("--source", "--id", "--page", "--title", "--creator"):
        d.add_argument(f, required=True)
    d.add_argument("--creator-url"); d.add_argument("--width", type=int); d.add_argument("--height", type=int)
    d.add_argument("--duration", type=float); d.add_argument("--thumb"); d.add_argument("--query")
    d.add_argument("--note", help="what you saw on the page (moment, faces, marks); the title stays the page's own title")
    st = sub.add_parser("status"); st.add_argument("run")
    a = ap.parse_args(argv)
    run = Path(a.run)
    if a.cmd == "search":
        return search(run, a.asset, a.n)
    if a.cmd == "browse":
        return browse(run, a.asset, a.source, a.query, a.total)
    if a.cmd == "add":
        return add(run, a.asset, a)
    return status(run)


if __name__ == "__main__":
    sys.exit(main())
