"""Write the Part 2 results into the plan and the Approval 2 document.

  python tools/render_sources.py <run>

1. plan.json: every sourced asset gets `sourced` (status, pick and backup with file, licence, credit line);
   the plan gets `split` (seconds of the video carried by stock, brand kit, made in edit, stylised stock and AI, after Part 2).
2. plan.md: rendered again (it now shows the sources and the split).
3. sources.json: the same split.
4. sources.md: pool summary, picks, candidate table (top 3 per asset with flags and verdicts), rights manifest
   with credit lines, gaps, plan changes, Producer's review.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from render_plan import AI, STOCK, table  # noqa: E402


def rj(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else default


def wj(p, d):
    Path(p).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def bucket(asset, sourced):
    """Where a shot's seconds come from after Part 2."""
    r = asset["route"]
    if r == "brand kit":
        return "brand kit"
    if r in STOCK:
        if sourced and sourced["status"] == "picked":
            return "stylised" if r == "stock + stylise" else "stock"
        return "AI" if sourced and sourced.get("gap", {}).get("proposal") == "AI route" else "gap"
    return "AI" if r in AI else "made in edit"


def split(plan, src):
    assets = {a["id"]: a for a in plan["assets"]}
    secs = {"stock": 0.0, "brand kit": 0.0, "made in edit": 0.0, "AI": 0.0}
    for s in plan["shots"]:
        b = bucket(assets[s["main_asset"]], src["assets"].get(s["main_asset"]))
        secs[b] = round(secs.get(b, 0) + s["end_s"] - s["start_s"], 2)
    return secs


def slim(e):
    if not e:
        return None
    return {k: e.get(k) for k in ("key", "file", "sha256", "page_url", "credit_line") if e.get(k) is not None} | {
        "licence": e["licence"]["name"], "group": e.get("group")}


def link(e):
    return f"[{e['key']}]({e['page_url']})" if e else ""


def render(run):
    run = Path(run)
    plan, src, rights = rj(run / "plan.json"), rj(run / "sources.json"), rj(run / "rights.json", {"assets": {}})
    scores, brief = rj(run / "sources" / "scores.json", {}), rj(run / "brief.json")
    for a in plan["assets"]:
        s = src["assets"].get(a["id"])
        if s:
            a["sourced"] = {"status": s["status"], "pick": slim(s.get("pick")), "backup": slim(s.get("backup"))}
            if s["status"] == "gap":
                a["sourced"]["gap"] = s["gap"]
    sp = split(plan, src)
    plan["split"] = src["split"] = sp
    wj(run / "plan.json", plan)
    wj(run / "sources.json", src)
    import render_plan
    render_plan.render(run)

    shots = {s["id"]: s for s in plan["shots"]}
    sourced = [a for a in plan["assets"] if a["id"] in src["assets"]]
    stock = [a for a in sourced if a["route"] in STOCK]
    L = [f"# {brief['brand']} · {brief['product']}: sources for plan v{plan['version']}", ""]
    picked = sum(src["assets"][a["id"]]["status"] == "picked" for a in sourced)
    hashed = [(src["assets"][a["id"]].get(r) or {}) for a in sourced for r in ("pick", "backup")]
    hashed = [e for e in hashed if e.get("sha256")]
    kit_files = sum(1 for e in hashed if e.get("source") == "kit")  # brand kit files are hashed, not downloaded
    gaps = [a for a in sourced if src["assets"][a["id"]]["status"] == "gap"]
    L += [f"{picked} of {len(sourced)} assets have a pick ({len(stock)} stock, {len(sourced) - len(stock)} brand kit); "
          f"{len(gaps)} gap(s); {len(hashed) - kit_files} files downloaded and {kit_files} brand kit files recorded, "
          "each with SHA-256 and a snapshot.", ""]
    L += ["## Seconds by source (after Part 2)", ""]
    L += table(["Source", "Seconds", "Share"], [[k, f"{v:g}", f"{100 * v / plan['length_s']:.0f}%"] for k, v in sp.items() if v])

    L += ["## Pool summary", ""]
    rows = []
    for a in stock:
        c = rj(run / "sources" / "candidates" / f"{a['id']}.json", {"searched": [], "candidates": []})
        r = rights["assets"].get(a["id"], {})
        rej = {}
        for v in r.values():
            for why in v["reasons"]:
                k = why.split(":")[0] + (":" + why.split(":")[1] if why.startswith("frame:") else "")
                rej[k] = rej.get(k, 0) + 1
        api = sum(1 for x in c["searched"] if x.get("by") == "api")
        rows.append([a["id"], a["shot"], a["search"]["media"], f"{api} API, {len(c['searched']) - api} browser",
                     len(c["candidates"]), sum(v["verdict"] == "pass" for v in r.values()),
                     ", ".join(f"{v} {k}" for k, v in sorted(rej.items())) or "none",
                     len(scores.get(a["id"], {}).get("ranked", [])), src["assets"][a["id"]]["status"]])
    L += table(["Asset", "Shot", "Media", "Searches", "Candidates", "Passed rights", "Rejected (why)", "CLIP-ranked", "Result"], rows)

    L += ["## Picks", ""]
    L += table(["Asset", "Shot", "What it is for", "Pick", "Backup", "CLIP", "Frame score", "Why"],
               [[a["id"], a["shot"], a["description"], link(s.get("pick")), link(s.get("backup")) or s.get("backup_note", ""),
                 (s.get("pick") or {}).get("clip", ""), (s.get("pick") or {}).get("score", ""), s.get("why", "")]
                for a in sourced for s in [src["assets"][a["id"]]] if s["status"] == "picked"])

    from lines import for_run, text
    said = for_run(run)
    notes = []
    for a in sourced:
        st = src["assets"][a["id"]]
        for role in ("pick", "backup"):
            e = st.get(role) or {}
            if e.get("music"):
                m = e["music"]
                notes.append([a["id"], role, f"music: {m['verdict']} ({m.get('bpm', '')} BPM)", "; ".join(m.get("fixes", [])) or "none"])
            if e.get("convert"):
                notes.append([a["id"], role, f"converts {e['convert']} to the style", ""])
        if text(said.get(a["shot"], {})):
            notes.append([a["id"], a["shot"], "words in the shot", text(said[a["shot"]])])
    if notes:
        L += ["## For the edit (Part 3)", ""]
        L += table(["Asset", "Role / shot", "Check", "Note"], notes)

    L += ["## Candidates looked at (top 3 per asset)", ""]
    rows = []
    for a in stock:
        sc = scores.get(a["id"], {})
        rank = {x["key"]: x for x in sc.get("ranked", [])}
        urls = {c["key"]: c["page_url"] for c in rj(run / "sources" / "candidates" / f"{a['id']}.json", {"candidates": []})["candidates"]}
        for t in sc.get("top", []):
            f, rv = t.get("flags") or {}, t.get("review") or {}
            rows.append([a["id"], f"[{t['key']}]({urls[t['key']]})" if t["key"] in urls else t["key"], rank.get(t["key"], {}).get("clip", ""), rank.get(t["key"], {}).get("context", ""),
                         len(t.get("frames", [])), ", ".join(f.get("look_for", [])) or "none",
                         f"{rv.get('verdict', 'not judged')} {rv.get('score', '')}".strip(), rv.get("note", "")])
    L += table(["Asset", "Candidate", "CLIP", "Setting", "Frames", "Tool flags", "Verdict", "Note"], rows)

    L += ["Every candidate found, with its link and rights verdict: report_sources.html (open an asset).", ""]
    L += ["## Rights manifest", ""]
    rows = []
    for a in sourced:
        for role in ("pick", "backup"):
            e = src["assets"][a["id"]].get(role)
            if e:
                snap = ", ".join(f"{k} {v['sha256'][:8]}" for k, v in (e.get("snapshot") or {}).items() if v.get("sha256")) or "missing"
                rows.append([a["id"], role, e.get("file", "not downloaded"), e["source"], e.get("creator", ""), e["licence"]["name"],
                             e.get("group", ""), (e.get("sha256") or "")[:16], snap])
    L += table(["Asset", "Role", "File", "Source", "Creator", "Licence", "Group", "SHA-256", "Snapshot"], rows)
    credits = sorted({e["credit_line"] for s in src["assets"].values() for e in (s.get("pick"), s.get("backup")) if e and e.get("credit_line")})
    if credits:
        L += ["## Credit lines", ""] + [f"- {c}" for c in credits] + [""]
    if gaps:
        L += ["## Gaps (back to Part 1 through the Executive Producer)", ""]
        L += [f"- {a['id']} ({a['shot']}): {src['assets'][a['id']]['gap']['reason']} → {src['assets'][a['id']]['gap']['proposal']}" for a in gaps] + [""]
    if src.get("plan_changes"):
        L += ["## Plan changes during Part 2", ""] + [f"- {c}" for c in src["plan_changes"]] + [""]
    if src.get("waivers"):
        L += ["## Waived by the user", ""] + [f"- {w['asset']} {w['role']}: {w['check']} ({w['reason']}; {w['at']})"
                                              for w in src["waivers"]] + [""]
    if src.get("review"):
        rv = src["review"]
        L += ["## Producer's review", "", f"Verdict: {rv['verdict']}", ""] + [f"- {n}" for n in rv.get("notes", [])] + [""]
    (run / "sources.md").write_text("\n".join(L), encoding="utf-8")
    import render_report  # the human-readable report for Approval 2, kept in step with sources.md
    render_report.sources_report(run)
    return run / "sources.md"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    print("OK    ", render(Path(sys.argv[1])))
