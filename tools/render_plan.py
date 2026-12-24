"""Write plan.md (the Approval 1 document) from brief.json, concept.json, plan.json and state.json, and rebuild
storyboard/board.jpg from the existing frames so its version and route labels match the plan.

  python tools/render_plan.py <run folder>

Sections: concept and hooks, script, shot summary, direction per shot, shot x layer x asset, assets to source,
facts, placements, seconds by route, sources after Part 2 (when sourced), changes after the stock probe, review,
storyboard board.
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
AI = {"AI from reference", "fully AI"}
STYLES = {x["id"]: x for x in json.loads((Path(__file__).resolve().parent.parent / "knowledge/styles.json").read_text(encoding="utf-8"))["styles"]}


def load(run, name):
    p = run / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def cell(text):
    return str(text or "").replace("|", "/").replace("\n", " ")


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]
    return out + [""]


def bucket(route):
    if route == "stock + stylise":
        return "stylised"
    return "brand kit" if route == "brand kit" else "stock" if route in STOCK else "AI" if route in AI else "made in edit"


def render(run):
    brief, concept, plan, state = (load(run, f) for f in ("brief.json", "concept.json", "plan.json", "state.json"))
    st = state.get("settings", {})
    assets = {a["id"]: a for a in plan["assets"]}
    from lines import shot_lines, text
    import hook_score
    scores, warned = hook_score.review(concept, load(run, "strategy.json"), brief, plan)
    said = shot_lines(plan, concept)
    style = STYLES.get(plan.get("style", "cinematic"), STYLES["cinematic"])
    chosen = next(c for c in concept["concepts"] if c["id"] == plan["concept"])
    L = [f"# {brief['brand']} · {brief['product']}: production plan v{plan['version']}", ""]
    L += [f"Content Radar idea {brief['idea_number']}: {brief['idea']}", "",
          f"{plan['length_s']:g} s · master {plan['master_format']} · voiceover {st.get('voice_language', '')} · "
          f"{st.get('level', '').capitalize()} level · {st.get('run_type', '')} run · style {style['name']}", ""]
    if any(k["status"].startswith("test only") for k in brief["brand_kit"]):
        L += ["Brand kit taken from the brand's public pages for this test: needs brand approval before any real use.", ""]

    L += ["## Concept", "", f"**{chosen['title']}.** {chosen['summary']}", "", f"Why: {chosen['why']}", ""]
    others = [c for c in concept["concepts"] if c["id"] != chosen["id"]]
    L += ["Alternatives:"] + [f"- {c['id']} · {c['title']}: {c['summary']}" for c in others] + [""]
    L += ["**Hooks** (first second, sound off)", ""]
    L += [f"- {h['id']}{' (used)' if h['id'] == plan['hook'] else ''}: \"{h['on_screen']}\" · {h['visual']}"
          + (f" · says: \"{h['spoken']}\"" if h.get("spoken") else "")
          + f" · score {hook_score.summary(scores[h['id']])}" for h in concept["hooks"]] + [""]
    if warned:
        L += ["Wording to look at (a second opinion, not a rule):", ""] + [f"- {w}" for w in warned] + [""]
    lp = concept["language_plan"]
    L += [f"Language: voiceover {lp['voiceover']}, on-screen text {lp['on_screen']}." + (f" {lp['notes']}" if lp.get("notes") else ""), ""]
    L += [f"Ad copy: headline \"{concept['ad_copy']['headline']}\"; primary text \"{concept['ad_copy']['primary_text']}\"", ""]

    L += ["## Style", "", f"**{style['name']}.** {style['look']}", "",
          f"Colour and contrast: {style['colour_contrast']} Lighting: {style['lighting']} Camera: {style['camera']}", ""]
    if style["stylise"]:
        L += [f"Stock shots marked `stock + stylise` are converted to this style in Part 3. Clips that convert well: "
              f"{style['convertible_stock']} The real pack, logo and price are never stylised.", ""]
    bl = plan.get("brand_light")
    if bl:
        L += [f"Brand-colour light: dropped ({bl.get('reason', '')})." if bl.get("dropped") else
              f"Brand-colour light: {bl['colour']}" + (f" ({bl['kit_ref']})" if bl.get("kit_ref") else "")
              + f" on {', '.join(sorted({a['shot'] for a in plan['assets'] if a['asset'] == 'Brand-colour light'})) or 'no shot yet'}.", ""]

    L += ["## Script", ""]
    L += table(["Time", "Beat", "Visual", "Voiceover", "On screen"],
               [[f"{s['start_s']:g}–{s['end_s']:g} s", s["beat"], s["visual"], s.get("voiceover"), s.get("on_screen_text")]
                for s in concept["script"]])

    L += ["## Shot summary", ""]
    L += table(["Shot", "Time", "Beat", "What we see", "Footage", "Main asset"],
               [[s["id"], f"{s['start_s']:g}–{s['end_s']:g} s", s["beat"], s["summary"], s["footage_type"],
                 f"{s['main_asset']} · {assets[s['main_asset']]['route']}"] for s in plan["shots"]])

    L += ["## Direction per shot", ""]
    for s in plan["shots"]:
        words = text(said.get(s["id"], {}))
        L += [f"**{s['id']} · {s['beat']}** ({s['start_s']:g}–{s['end_s']:g} s): {s['direction']}"
              + (f"  \n{words}" if words else ""), ""]

    L += ["## Shot × layer × asset", ""]
    order = {s["id"]: i for i, s in enumerate(plan["shots"])}
    rows = sorted(plan["assets"], key=lambda a: (order.get(a["shot"], 99), a["layer"]))
    L += table(["Asset", "Shot", "Layer", "Asset type", "Description", "Truth tag", "Route", "Production note"],
               [[a["id"], a["shot"], a["layer"], a["asset"], a["description"],
                 a["truth_tag"] + (" (representative)" if a.get("representative") else ""),
                 a["route"] + (f" · {a['kit_ref']}" if a.get("kit_ref") else ""),
                 (f"Alternate of {a['alt_of']}. " if a.get("alt_of") else "") + a["production_note"]] for a in rows])
    mb = plan.get("music_brief")
    if mb:
        L += ["## Music brief", "", f"{mb['genre']}, {mb['mood']}; {mb['bpm'][0]:g}–{mb['bpm'][1]:g} BPM; "
              + ("vocals allowed" if mb["vocals"] else "no vocals") + ". Energy:", ""]
        L += table(["From", "Level", "Why"], [[f"{e['at_s']:g} s", e["level"], e["why"]] for e in mb["energy"]])

    stock = [a for a in rows if a["route"] in STOCK]
    if stock:
        L += ["## Assets to source (Part 2)", ""]
        L += table(["Asset", "Media", "Queries", "Must match", "Avoid", "Probe", "Best probe results"],
                   [[a["id"], a["search"]["media"], ", ".join(a["search"]["queries"]), ", ".join(a["search"]["tags"]),
                     ", ".join(a["search"]["avoid"]),
                     (a.get("probe") or {}).get("status", "not probed") + (f": {a['probe']['note']}" if (a.get("probe") or {}).get("note") else ""),
                     " ".join(f"[{t['source']} {t['source_id']}]({t['page_url']})" for t in (a.get("probe") or {}).get("top", []))]
                    for a in stock])

    if plan["facts"]:
        L += ["## Facts", ""]
        L += table(["Fact", "Wording", "Source", "Checked"],
                   [[f["id"], f["text"], f"[link]({f['source_url']})", f["checked_on"]] for f in plan["facts"]])

    L += ["## Placements", ""]
    L += table(["Platform", "Format", "Size", "Max length", "Safe zone", "Notes"],
               [[p["platform"], p["format"], p["size_px"], f"{p['max_length_s']:g} s" if p.get("max_length_s") else "",
                 p["safe_zone"], p.get("notes")] for p in plan["placements"]])

    secs = {}
    for s in plan["shots"]:
        b = bucket(assets[s["main_asset"]]["route"])
        secs[b] = secs.get(b, 0) + s["end_s"] - s["start_s"]
    L += ["## Seconds by route (planned)", ""]
    L += table(["Route", "Seconds", "Share"], [[b, f"{v:g}", f"{100 * v / plan['length_s']:.0f}%"]
                                               for b, v in sorted(secs.items(), key=lambda x: -x[1])])
    ai = [a for a in plan["assets"] if a["route"] in AI | {"stock + stylise"}]
    if ai and st.get("level") == "lite":
        L += ["**Gaps on Lite** (no local AI on this machine):", ""]
        L += [f"- {a['id']} ({a['shot']}): {a['description']}, needs {a['route']}" for a in ai] + [""]

    if plan.get("split"):
        L += ["## Sources (Part 2)", "", "Seconds of the video by where they come from now:", ""]
        L += table(["Source", "Seconds", "Share"], [[k, f"{v:g}", f"{100 * v / plan['length_s']:.0f}%"]
                                                    for k, v in plan["split"].items() if v])
        src = [a for a in rows if a.get("sourced")]
        L += table(["Asset", "Shot", "Result", "Pick", "Backup", "Licence", "Credit line"],
                   [[a["id"], a["shot"], a["sourced"]["status"], (a["sourced"]["pick"] or {}).get("file", ""),
                     (a["sourced"]["backup"] or {}).get("file", ""), (a["sourced"]["pick"] or {}).get("licence", ""),
                     (a["sourced"]["pick"] or {}).get("credit_line", "")] for a in src])
        L += ["Full detail: sources.md.", ""]
    if plan.get("rewrites"):
        L += ["## Changes after the stock probe", ""]
        L += [f"- {r.get('shot') or r.get('asset') or ''} {r['change']}: {r['reason']}".strip() for r in plan["rewrites"]] + [""]
    if plan.get("review"):
        sc = plan["review"]["scores"]
        L += ["## Creative Director's review", "", f"Verdict: {plan['review']['verdict']}", ""]
        L += table(list(sc) + ["average"], [list(sc.values()) + [f"{sum(sc.values()) / len(sc):.1f}"]])
        L += [f"- {n}" for n in plan["review"]["notes"]] + [""]
    if plan["shots"] and all(s.get("storyboard") and (run / s["storyboard"]["frame"]).is_file() for s in plan["shots"]):
        # Rebuild the board's captions from the plan as it is now (version, routes), reusing the drawn frames.
        from storyboard import board
        board(plan, run, f"{brief['brand']} · idea {brief['idea_number']} · plan v{plan['version']} · storyboard")
    if (run / "storyboard" / "board.jpg").exists():
        L += ["## Storyboard", "", "![Storyboard](storyboard/board.jpg)", ""]
    (run / "plan.md").write_text("\n".join(L), encoding="utf-8")
    if (run / "concept.json").exists():  # the human-readable report for Approval 1, kept in step with plan.md
        import render_report
        render_report.plan_report(run)
    return run / "plan.md"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    print("OK    ", render(Path(sys.argv[1])))
