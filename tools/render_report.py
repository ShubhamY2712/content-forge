"""Human-readable reports for each part, in the Content Radar report style (one self-contained HTML file each:
fonts, icons and pictures embedded, opens offline, can be sent as one attachment).

  python tools/render_report.py <run>            every report the run has data for
  python tools/render_report.py <run> plan       Part 1: report_plan.html  (for Approval 1)
  python tools/render_report.py <run> sources    Part 2: report_sources.html (for Approval 2)

The words come from the run's own files (brief, concept, plan, sources, rights, scores); this script only lays
them out. plan.md and sources.md stay the working copies the agents read.
"""
import json, sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from report_kit import kit  # noqa: E402

STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
SPLIT_COLORS = {"stock": "var(--forest)", "brand kit": "var(--ochre)", "made in edit": "var(--slate)", "AI": "var(--plum)",
                "stylised": "var(--teal)", "gap": "var(--brick)"}
STYLES = {x["id"]: x for x in json.loads((ROOT / "knowledge/styles.json").read_text(encoding="utf-8"))["styles"]}
TRUTH_CLS = {"Exact": "exact", "Demo": "paid", "Mood": "organic", "Text/graphics": "format"}
MEDIA_ICON = {"video": "video-camera", "photo": "image", "audio": "waveform", "music": "music-notes"}


def rj(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else default


def secs(a, b):
    return f"{a:g}-{b:g} s"


def img(run, rel, w=360):
    """An embedded picture; transparent files (logos) are laid on a mid grey so black and white marks both show."""
    if not rel:
        return None
    p = run / rel
    try:
        if not p.exists():
            return None
        from PIL import Image
        im = Image.open(p)
        if im.mode in ("RGBA", "LA", "P") and "transparency" in im.info or im.mode in ("RGBA", "LA"):
            import tempfile
            bg = Image.new("RGB", im.size, (138, 133, 120))
            bg.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[3])
            tmp = Path(tempfile.gettempdir()) / f"cf_report_{abs(hash(str(p)))}.png"
            bg.save(tmp)
            p = tmp
        return kit.image_uri(p, max_w=w)
    except Exception:  # an unreadable picture (an SVG logo) never stops a report
        return None


def toc(sections):
    return [{"id": s["id"], "num": s["num"], "title": s["title"]} for s in sections.values()]


def sections(*names):
    return {k: {"id": k, "num": f"{i:02d}", "title": t} for i, (k, t) in enumerate(names, 1)}


def route_split(plan):
    """Seconds by route as planned in Part 1 (main asset of each shot)."""
    assets = {a["id"]: a for a in plan["assets"]}
    out = {}
    for s in plan["shots"]:
        r = assets[s["main_asset"]]["route"]
        b = ("stylised" if r == "stock + stylise" else "stock" if r in STOCK else "brand kit" if r == "brand kit"
             else "made in edit" if r == "made in edit" else "AI")
        out[b] = out.get(b, 0) + s["end_s"] - s["start_s"]
    return out


def plan_report(run):
    brief, concept, plan, state = rj(run / "brief.json"), rj(run / "concept.json"), rj(run / "plan.json"), rj(run / "state.json")
    sb = brief["short_brief"]
    S = sections(("brief", "Brief"), ("concept", "Concept and hooks"), ("script", "Script"), ("board", "Storyboard"),
                 ("shots", "Shots, layers and assets"), ("facts", "Facts and placements"), ("review", "Review"))
    split = plan.get("split") or route_split(plan)
    assets = plan["assets"]
    sys.path.insert(0, str(ROOT / "tools"))
    from lines import shot_lines, text
    import hook_score
    scores, _ = hook_score.review(concept, rj(run / "strategy.json"), brief, plan)
    said = shot_lines(plan, concept)
    style = STYLES.get(plan.get("style", "cinematic"), STYLES["cinematic"])
    bl = plan.get("brand_light") or {}
    mb = plan.get("music_brief")
    ctx = {
        "page_title": f"{brief['brand']} · {brief['product']}: production plan v{plan['version']}",
        "side_title": f"{brief['brand']} · plan v{plan['version']}", "side_sub": "Content Forge · Part 1 Plan",
        "toc": toc(S), "S": S,
        "cover": {"eyebrow": "Content Forge · Part 1 · Production plan",
                  "title": next(c["title"] for c in concept["concepts"] if c["id"] == concept["chosen"]),
                  "dek": sb["key_message"],
                  "meta": [{"icon": "storefront", "text": f"{brief['brand']} · {brief['product']}"},
                           {"icon": "timer", "text": f"{plan['length_s']:g} s · {plan['master_format']}"},
                           {"icon": "translate", "text": state["settings"].get("voice_language", "")},
                           {"icon": "sparkle", "text": style["name"]},
                           {"icon": "seal-check", "text": f"plan v{plan['version']} · {plan.get('review', {}).get('verdict', 'not reviewed')}"}]},
        "brief": {"stats": [{"icon": "film-slate", "value": len(plan["shots"]), "label": "shots"},
                            {"icon": "stack", "value": len(assets), "label": "assets"},
                            {"icon": "video-camera", "value": f"{split.get('stock', 0):g}", "label": "seconds from stock"},
                            {"icon": "package", "value": f"{split.get('brand kit', 0):g}", "label": "seconds from the brand kit"}],
                  "fields": [{"icon": "target", "label": "Objective", "text": sb["objective"]},
                             {"icon": "users", "label": "Audience", "text": sb["audience"]},
                             {"icon": "chat-teardrop-text", "label": "Key message", "text": sb["key_message"]},
                             {"icon": "megaphone", "label": "Call to action", "text": sb["cta"]},
                             {"icon": "lightbulb", "label": "Content Radar idea", "text": brief.get("idea", "")},
                             {"icon": "sparkle", "label": f"Style: {style['name']}", "text": style["look"]
                              + (" Stock shots marked 'stock + stylise' are converted in production; the real pack, logo and "
                                 "price stay real." if style["stylise"] else "")},
                             {"icon": "lightbulb", "label": "Brand-colour light",
                              "text": (f"Dropped: {bl.get('reason', '')}" if bl.get("dropped") else
                                       f"{bl['colour']} on " + (", ".join(sorted({a['shot'] for a in assets if a['asset'] == 'Brand-colour light'}))
                                                               or "no shot yet")) if bl else "Not set"}],
                  "note": brief.get("notes", "")},
        "concept": {"lede": "Three directions were written; one was chosen at the Creative Director's gate.",
                    "concepts": [dict(c, chosen=c["id"] == concept["chosen"]) for c in concept["concepts"]],
                    "hooks": [dict(h, chosen=h["id"] == concept["chosen_hook"], score=hook_score.summary(scores[h["id"]])) for h in concept["hooks"]]},
        "script": {"lede": "Every line with its timing; spoken words are paced for the voiceover language.",
                   "rows": [{"time": secs(r["start_s"], r["end_s"]), "beat": r["beat"], "visual": r["visual"],
                             "voice": r.get("voiceover", ""), "text": r.get("on_screen_text", "")} for r in concept["script"]],
                   "ad_copy": [{"label": k.replace("_", " ").capitalize(), "text": v} for k, v in (concept.get("ad_copy") or {}).items()],
                   "music": {"summary": f"{mb['genre']}, {mb['mood']} · {mb['bpm'][0]:g}-{mb['bpm'][1]:g} BPM · "
                                        + ("vocals allowed" if mb["vocals"] else "no vocals"),
                             "energy": [{"at": f"{e['at_s']:g} s", "level": e["level"], "why": e["why"]} for e in mb["energy"]]} if mb else None},
        "board": {"lede": "One rough frame per shot. Reference frames come from the probe or the brand kit; sketches only fix the framing.",
                  "tiles": [{"id": s["id"], "time": secs(s["start_s"], s["end_s"]), "summary": s["summary"],
                             "thumb": img(run, (s.get("storyboard") or {}).get("frame")),
                             "tags": [{"cls": "format", "text": s["footage_type"]}]} for s in plan["shots"]]},
        "shots": {"lede": "Each shot opens to its direction and the full layer-by-layer asset list with truth tags and routes.",
                  "items": [{"id": s["id"], "beat": s["beat"], "time": secs(s["start_s"], s["end_s"]), "footage": s["footage_type"],
                             "direction": s["direction"], "words": text(said.get(s["id"], {})),
                             "thumb": img(run, (s.get("storyboard") or {}).get("frame"), 160),
                             "assets": [{"id": a["id"], "layer": a["layer"], "description": a["description"], "truth": a["truth_tag"],
                                         "truth_cls": TRUTH_CLS.get(a["truth_tag"], "range"), "route": a["route"],
                                         "note": (f"Alternate of {a['alt_of']}. " if a.get("alt_of") else "") + a.get("production_note", "")}
                                        for a in assets if a["shot"] == s["id"]]}
                            for s in plan["shots"]]},
        "facts": {"lede": "Every claim in the script or on screen, with the page it was checked on.",
                  "rows": [{"id": f["id"], "text": f["text"], "url": f["source_url"], "host": urlparse(f["source_url"]).netloc,
                            "checked": f.get("checked_on", "")} for f in plan.get("facts", [])],
                  "placements": plan.get("placements", [])},
        "review": {"lede": f"Verdict: {plan.get('review', {}).get('verdict', 'not reviewed yet')}.",
                   "scores": [{"label": k.replace("_", " ").capitalize(), "value": v, "pct": 20 * v}
                              for k, v in (plan.get("review", {}).get("scores") or {}).items()],
                   "notes": plan.get("review", {}).get("notes", []), "rewrites": plan.get("rewrites", [])},
    }
    out = run / "report_plan.html"
    out.write_text(kit.render("content_forge_plan.html.j2", ctx), encoding="utf-8")
    return out


def fileinfo(run, e, scores_top):
    if not e:
        return None
    t = scores_top.get(e["key"], {})
    frames = [img(run, f, 240) for f in (t.get("frames") or [])[:5]]
    if e["source"] == "kit" and e.get("file"):
        frames = [img(run, e["file"], 240)]
    tags = ([f"convert: {e['convert']}"] if e.get("convert") else []) + \
           ([f"music: {e['music']['verdict']}"] if e.get("music") else [])
    return {"key": e["key"], "page_url": e["page_url"], "title": e.get("title", ""), "creator": e.get("creator", ""),
            "licence": e["licence"]["name"], "group_cls": {"A": "lead", "B": "paid", "kit": "exact"}.get(e.get("group"), "range"),
            "score": e.get("score"), "note": e.get("note", ""), "credit": e.get("credit_line", ""),
            "frames": [f for f in frames if f], "tags": tags, "fixes": (e.get("music") or {}).get("fixes", [])}


def size_of(c):
    parts = []
    if c.get("width") and c.get("height"):
        parts.append(f"{c['width']}x{c['height']}")
    if c.get("duration_s"):
        parts.append(f"{c['duration_s']:g} s")
    return " · ".join(parts) or "not given"


def sources_report(run):
    brief, plan, src = rj(run / "brief.json"), rj(run / "plan.json"), rj(run / "sources.json")
    rights, scores = rj(run / "rights.json", {"assets": {}}), rj(run / "sources" / "scores.json", {})
    S = sections(("summary", "Summary"), ("picks", "Picks by asset"), ("rights", "Rights record"), ("review", "Changes and review"))
    shot_of = {s["id"]: s for s in plan["shots"]}
    sys.path.insert(0, str(ROOT / "tools"))
    from lines import for_run, text
    said = for_run(run)
    order = [a for a in plan["assets"] if a["id"] in src["assets"]]
    items = []
    for a in order:
        s = src["assets"][a["id"]]
        top = {t["key"]: t for t in scores.get(a["id"], {}).get("top", [])}
        ranked = {r["key"]: r for r in scores.get(a["id"], {}).get("ranked", [])}
        cfile = rj(run / "sources" / "candidates" / f"{a['id']}.json", {"candidates": [], "searched": []})
        verdicts = rights["assets"].get(a["id"], {})
        cands = []
        for c in cfile["candidates"]:
            v, t, r = verdicts.get(c["key"], {}), top.get(c["key"], {}), ranked.get(c["key"], {})
            rv = t.get("review") or {}
            cands.append({"key": c["key"], "url": c["page_url"], "title": c.get("title") or c["key"], "creator": c.get("creator", ""),
                          "source": c["source"], "licence": c["licence"].get("name", ""), "size": size_of(c),
                          "clip": "" if r.get("clip") is None else f"{r['clip']:.2f}",
                          "rejected": v.get("verdict") == "reject", "reasons": "; ".join(v.get("reasons", [])),
                          "verdict": rv.get("verdict"), "score": rv.get("score", ""), "note": rv.get("note", "")})
        cands.sort(key=lambda x: (not x["verdict"], x["rejected"], -(float(x["clip"]) if x["clip"] else -9)))
        api = sum(1 for x in cfile["searched"] if x.get("by") == "api")
        pick = fileinfo(run, s.get("pick"), top)
        items.append({"id": a["id"], "shot": f"{a['shot']} · {shot_of[a['shot']]['beat']}" if a["shot"] in shot_of else "whole video", "description": a["description"],
                      "status": s["status"], "media": (a.get("search") or {}).get("media") or ("brand kit" if a["route"] == "brand kit" else a["route"]),
                      "media_icon": MEDIA_ICON.get((a.get("search") or {}).get("media"), "package"), "truth": a["truth_tag"],
                      "thumb": (pick or {}).get("frames", [None])[0] if pick and pick["frames"] else None,
                      "why": s.get("why", ""), "pick": pick, "words": text(said.get(a["shot"], {})),
                      "alt_of": a.get("alt_of", ""), "backup": fileinfo(run, s.get("backup"), top),
                      "backup_note": s.get("backup_note", ""),
                      "gap": f"{s['gap']['reason']} → {s['gap']['proposal']}" if s.get("gap") else "",
                      "candidates": cands, "searches": f"{api} API, {len(cfile['searched']) - api} browser" if cfile["searched"] else "brand kit, no search"})
    rows, credits = [], set()
    for a in order:
        for role in ("pick", "backup"):
            e = src["assets"][a["id"]].get(role)
            if not e:
                continue
            snap = ", ".join(k for k, v in (e.get("snapshot") or {}).items() if v.get("sha256")) or "missing"
            rows.append({"asset": a["id"], "role": role, "file": e.get("file", "not downloaded"), "source": e["source"], "page_url": e["page_url"],
                         "creator": e.get("creator", ""), "licence": e["licence"]["name"], "licence_url": e["licence"].get("url", ""),
                         "group": e.get("group", ""), "group_cls": {"A": "lead", "B": "paid", "kit": "exact"}.get(e.get("group"), "range"),
                         "sha": (e.get("sha256") or "")[:16], "snapshot": snap})
            if e.get("credit_line") and e.get("group") == "B":
                credits.add(e["credit_line"])
    sp = src.get("split") or plan.get("split") or {}
    total = sum(sp.values()) or plan["length_s"]
    picked = sum(1 for i in items if i["status"] == "picked")
    files = sum(1 for r in rows if r["file"] != "not downloaded")
    rv = src.get("review") or {}
    ctx = {
        "page_title": f"{brief['brand']} · {brief['product']}: sources for plan v{plan['version']}",
        "side_title": f"{brief['brand']} · sources", "side_sub": "Content Forge · Part 2 Source", "toc": toc(S), "S": S,
        "cover": {"eyebrow": "Content Forge · Part 2 · Sources", "title": "What the video is made of",
                  "dek": f"A pick and a backup for every stock and brand-kit asset of plan v{plan['version']}, each checked for rights, "
                         "looked at frame by frame, downloaded once with its hash and a copy of its licence page.",
                  "meta": [{"icon": "storefront", "text": f"{brief['brand']} · {brief['product']}"},
                           {"icon": "stack", "text": f"{len(items)} assets sourced"},
                           {"icon": "seal-check", "text": f"Producer: {rv.get('verdict', 'not reviewed')}"}]},
        "summary": {"length": f"{plan['length_s']:g}",
                    "stats": [{"icon": "check-circle", "value": picked, "of": len(items), "label": "assets with a pick"},
                              {"icon": "download-simple", "value": files, "label": "files downloaded, hashed and licence-saved"},
                              {"icon": "magnifying-glass", "value": sum(len(i["candidates"]) for i in items), "label": "candidates found"},
                              {"icon": "quotes", "value": len(credits), "label": "credit lines to show"}],
                    "split": [{"label": k, "s": f"{v:g}", "pct": round(100 * v / total), "color": SPLIT_COLORS.get(k, "var(--ink-3)"),
                               "light": False} for k, v in sp.items() if v],
                    "notes": [{"icon": "info", "text": "Brand-kit files on a test run are the brand's public material, marked "
                                                       "\"test only, needs brand approval\"."}] if any(
                        "test only" in (e.get("credit_line") or "") for s in src["assets"].values() for e in (s.get("pick"), s.get("backup")) if e) else []},
        "picks": {"lede": "Open an asset to see the frames that were judged, the links to both files and every candidate found, "
                          "with why each was kept or rejected.", "items": items},
        "rights": {"lede": "Every file that may go into the video, with its licence and proof.", "rows": rows, "credits": sorted(credits),
                   "note": "SHA-256 is the file's fingerprint at download; the snapshot is a saved copy of the licence page and the item page "
                           "on that day. Originals are never edited."},
        "review": {"lede": "What changed in the plan while sourcing, and the Producer's notes for Approval 2 and production.",
                   "changes": src.get("plan_changes", []), "verdict": rv.get("verdict", "not reviewed"), "notes": rv.get("notes", [])},
    }
    out = run / "report_sources.html"
    out.write_text(kit.render("content_forge_sources.html.j2", ctx), encoding="utf-8")
    return out


def main(argv):
    if not argv:
        print(__doc__); return 1
    run, which = Path(argv[0]), argv[1:] or ["plan", "sources"]
    for w in which:
        if w == "plan" and (run / "plan.json").exists() and (run / "concept.json").exists():
            print("OK    ", plan_report(run))
        elif w == "sources" and (run / "sources.json").exists():
            print("OK    ", sources_report(run))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
