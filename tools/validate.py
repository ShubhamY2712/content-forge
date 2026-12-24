"""Check a Content Forge run folder: which steps are done, and whether each file matches its schema and the rules
in knowledge/truth_tags.md, knowledge/layer_roles.md (Part 1) and knowledge/licences.md (Part 2).

  python tools/validate.py <run folder>                  whole run: one line per step and the step to resume from
  python tools/validate.py <run folder> <file in run>    one file: brief.json, strategy.json, concept.json,
                                                         plan.json or state.json

Part 2 steps are checked once Approval 1 is given (state.status approved_1 or later, or running with part 2).

Prints OK / MISSING / ERROR per step. Exit 1 if any error.
"""
import hashlib, json, re, sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
PARAMS = {p["id"]: p for p in json.loads((ROOT / "knowledge/radar/parameters.json").read_text(encoding="utf-8"))}
BD = json.loads((ROOT / "knowledge/radar/breakdown.json").read_text(encoding="utf-8"))
BEATS = [s for s in BD["shots"] if not s.startswith("All beats")]
ASSETS = {l["layer"]: set(l["assets"]) for l in BD["layers"]}
for _layer, _names in json.loads((ROOT / "knowledge/forge_assets.json").read_text(encoding="utf-8"))["layers"].items():
    ASSETS[_layer] |= set(_names)  # Content Forge's own asset names (the Radar copy is never edited)
STYLES = {x["id"]: x for x in json.loads((ROOT / "knowledge/styles.json").read_text(encoding="utf-8"))["styles"]}
FULL = next(l for l in ASSETS if l.startswith("Full frame"))
FOOTAGE = ASSETS["L12 Footage type"]
NOT_ASSETS = {"L10 Ad text and platform": "goes in plan.placements / concept.ad_copy",
              "L11 Interactive stickers": "not made by Content Forge", "L12 Footage type": "goes in shot.footage_type"}
VISIBLE = {"L1 Background", "L2 Product", "L4 People / characters", FULL}
STOCK = {"stock as-is", "stock edited", "stock + real pack", "stock + stylise"}
STYLISE = "stock + stylise"
OVER = {"L3 Props and set", "L5 On-creative text", "L6 Graphic elements", "L7 Brand", "L8 CTA", "L9 Lighting and finish"}
MUSIC = {"Music (licensed)", "Music (original)", "Music (trending)"}
BRAND_LIGHT = "Brand-colour light"
AI = {"AI from reference", "fully AI"}
ROUTES = {"Exact": {"brand kit", "made in edit"}, "Demo": {"brand kit"} | STOCK, "Text/graphics": {"made in edit"}}
CLAIMS = {"Stats / numbers", "Quote / testimonial text", "Offer / price text", "MRP strike-through", "Promo code",
          "Trust seal / certification", "Review card / stars", "Chart / data graphic", "Comparison table"}
PRICE = {"Offer / price text", "MRP strike-through"}
TOL = 0.05  # seconds
WPS = {"English": 2.5, "Hindi": 2.2, "Hinglish": 2.2}  # most voiceover words per second (knowledge/writing_guide.md)
HOOK_WORDS, CTA_MIN_S, SHOT_S = 7, 2.0, (1.0, 5.0)
RUBRIC = ("hook", "story", "truth", "sourceability", "craft", "brand_fit")


def schema_errors(data, name):
    schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
    reg = Registry().with_resources((p.name, Resource.from_contents(json.loads(p.read_text(encoding="utf-8"))))
                                    for p in (ROOT / "schemas").glob("*.schema.json"))  # candidates -> candidate
    v = Draft202012Validator(schema, format_checker=FormatChecker(), registry=reg)
    return [f"{'/'.join(map(str, e.path)) or '(root)'}: {e.message}" for e in v.iter_errors(data)]


def load(run, name):
    p = Path(run) / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


class Run:
    """The run's files plus the Content Radar run it starts from. A file that is not valid JSON, or does not match
    its schema, is reported for its own step and treated as absent by the other files' cross-checks."""

    def __init__(self, run):
        self.dir = Path(run)
        self.broken = {}
        for name in ("state", "brief", "strategy", "concept", "plan"):
            try:
                data = load(run, f"{name}.json")
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                data, self.broken[name] = {}, f"{name}.json is not valid JSON: {e}"
            setattr(self, name, data)
        radar = (self.brief or self.state or {}).get("radar_run")
        self.radar = Path(radar) if radar else None
        recs = load(self.radar, "recommendations.json") if self.radar and self.radar.exists() else None
        crs = load(self.radar, "creatives.json") if self.radar and self.radar.exists() else None
        self.ideas = recs["recommendations"] if recs else None
        self.creatives = {c["id"] for c in crs["creatives"]} if crs else None

    def ok(self, name):
        """The file's data if it exists and matches its schema, else None (for cross-checks)."""
        data = getattr(self, name)
        return data if data and name not in self.broken and not schema_errors(data, name) else None

    def settings(self):
        return (self.ok("state") or {}).get("settings", {})


def ref_errors(refs, r, where):
    if r.creatives is None:
        return []
    bad = [x for x in refs if x not in r.creatives and x not in PARAMS]
    return [f"{where}: unknown Content Radar refs {bad}"] if bad else []


def timeline_errors(items, length, where):
    """Items (shots or script lines) must run back to back from 0 to the video length."""
    errs, t = [], 0.0
    for it in sorted(items, key=lambda x: x["start_s"]):
        if it["end_s"] <= it["start_s"]:
            errs.append(f"{where} {it.get('id', it.get('beat'))}: ends before it starts")
        if abs(it["start_s"] - t) > TOL:
            errs.append(f"{where} {it.get('id', it.get('beat'))}: starts at {it['start_s']} s, previous ends at {t} s (gap or overlap)")
        t = it["end_s"]
    if length is not None and abs(t - length) > TOL:
        errs.append(f"{where}: timings end at {t} s, video length is {length} s")
    return errs


def brief_errors(b, r):
    errs = []
    if r.radar is None or not r.radar.exists():
        return [f"radar_run not found: {b.get('radar_run')}"]
    if r.ideas is None:
        return [f"{r.radar} has no recommendations.json (Content Radar run not finished)"]
    n = b["idea_number"]
    if not 1 <= n <= len(r.ideas):
        errs.append(f"idea_number {n}: the Radar run has {len(r.ideas)} ideas")
    elif b["idea"].strip() != r.ideas[n - 1]["idea"].strip():
        errs.append(f"idea text differs from recommendations.json idea {n} (copy it exactly)")
    ids = [k["id"] for k in b["brand_kit"]]
    if len(ids) != len(set(ids)):
        errs.append("brand_kit: duplicate ids")
    for k in b["brand_kit"]:
        if k["type"] in ("colour", "font"):
            if not k.get("value"):
                errs.append(f"brand_kit {k['id']}: {k['type']} needs a value")
        elif not k.get("file"):
            errs.append(f"brand_kit {k['id']}: needs a file in the run folder")
        elif not (r.dir / k["file"]).exists():
            errs.append(f"brand_kit {k['id']}: file not found: {k['file']}")
        elif not re.match(rf"{k['id']}(?!\d)", Path(k["file"]).name):  # kit files start with their id (fetch_kit: <id>_...)
            errs.append(f"brand_kit {k['id']}: file {k['file']} belongs to another kit id (fetch it again as {k['id']})")
    if not b["confirmed_by_user"]:
        errs.append("brief.json: waiting for the user to confirm the short brief")
    return errs


def strategy_errors(s, r):
    errs = []
    b10 = PARAMS["B10"]["options"]
    if s["audience"]["funnel_stage"] not in b10:
        errs.append(f"audience.funnel_stage must be one of {b10}")
    for i, e in enumerate(s["evidence"]):
        errs += ref_errors(e["radar_refs"], r, f"evidence {i + 1}")
    return errs


def concept_errors(c, r):
    errs = []
    ids = [x["id"] for x in c["concepts"]]
    if len(set(ids)) != len(ids):
        errs.append("concepts: duplicate ids")
    if c["chosen"] not in ids:
        errs.append(f"chosen {c['chosen']} is not a concept id")
    hooks = [h["id"] for h in c["hooks"]]
    if len(set(hooks)) != len(hooks):
        errs.append("hooks: duplicate ids")
    if c["chosen_hook"] not in hooks:
        errs.append(f"chosen_hook {c['chosen_hook']} is not a hook id")
    length = (r.ok("brief") or {}).get("short_brief", {}).get("length_s")
    errs += timeline_errors(c["script"], length, "script")
    for h in c["hooks"]:
        if len(h["on_screen"].split()) > HOOK_WORDS:
            errs.append(f"{h['id']}: hook text has {len(h['on_screen'].split())} words (at most {HOOK_WORDS})")
    pace = WPS.get(c["language_plan"]["voiceover"])
    for line in c["script"]:
        words, secs = len((line.get("voiceover") or "").split()), line["end_s"] - line["start_s"]
        if pace and secs > 0 and words / secs > pace:
            errs.append(f"script {line['beat']} {line['start_s']:g}-{line['end_s']:g} s: {words} voiceover words is "
                        f"{words / secs:.1f}/s (at most {pace}/s in {c['language_plan']['voiceover']}): cut words")
    if c["script"]:
        last = max(c["script"], key=lambda x: x["start_s"])
        if last["end_s"] - last["start_s"] < CTA_MIN_S - TOL:
            errs.append(f"script: the last beat ({last['beat']}) is under {CTA_MIN_S:g} s; the CTA needs time")
    vo = r.settings().get("voice_language")
    if vo and c["language_plan"]["voiceover"] != vo:
        errs.append(f"language_plan.voiceover is {c['language_plan']['voiceover']}, run setting is {vo}")
    for x in c["concepts"] + c["hooks"]:
        errs += ref_errors(x.get("radar_refs", []), r, x["id"])
    if r.ok("plan"):
        facts = {f["id"] for f in r.plan["facts"]}
        bad = sorted({f for line in c["script"] for f in line.get("fact_refs", [])} - facts)
        if bad:
            errs.append(f"script fact_refs not in plan.facts: {bad}")
    return errs


FORMAT_WORDS = {"portrait", "landscape", "vertical", "horizontal", "square"}


def layer_errors(p, shots, assets, by_shot):
    """Every shot layered; product shots on their own background; alternates; brand-colour light (layer_roles.md)."""
    errs = []
    for sid, s in shots.items():
        mine = by_shot[sid]
        if not any(a["layer"] in OVER for a in mine):
            errs.append(f"{sid}: not layered: add at least one layer over the subject (light L9, text L5, graphics L6, "
                        "brand L7, CTA L8 or props L3)")
        if any(a["layer"] == "L2 Product" for a in mine):
            # the product sits on its own layer: over an L1 Background, or composited into a stock plate ('stock + real pack')
            if not any((a["layer"] == "L1 Background" and not a.get("alt_of")) or a["route"] == "stock + real pack" for a in mine):
                errs.append(f"{sid}: shows the product but has no L1 Background of its own: the product goes on its own layer")
            m = assets.get(s["main_asset"])
            if m and m["layer"] == FULL:
                errs.append(f"{sid}: shows the product, so its main asset cannot be one Full frame clip")
    alts = {}
    for aid, a in assets.items():
        if not a.get("alt_of"):
            continue
        main = assets.get(a["alt_of"])
        if a["layer"] != "L1 Background":
            errs.append(f"{aid}: only an L1 Background can be an alternate (alt_of)")
        elif not main or main["layer"] != "L1 Background" or main["shot"] != a["shot"] or main.get("alt_of"):
            errs.append(f"{aid}: alt_of {a['alt_of']} must be the main L1 Background of the same shot")
        else:
            alts.setdefault(a["alt_of"], []).append(aid)
    errs += [f"{m}: {len(v)} alternates (at most 2)" for m, v in alts.items() if len(v) > 2]
    bl = p.get("brand_light")
    lights = [a for a in assets.values() if a["asset"] == BRAND_LIGHT]
    errs += [f"{a['id']}: the brand-colour light is made in the edit (route 'made in edit')" for a in lights if a["route"] != "made in edit"]
    if not bl:
        errs.append("brand_light missing: give the kit colour (plan.brand_light.colour), or drop it with a reason")
    elif bl.get("dropped"):
        if not bl.get("reason"):
            errs.append("brand_light dropped without a reason (the Creative Director says why)")
    elif shots:
        last = max(shots.values(), key=lambda x: x["start_s"])["id"]
        product = {sid for sid, v in by_shot.items() if any(a["layer"] == "L2 Product" for a in v)}
        if not any(a["shot"] in product | {last} for a in lights):
            errs.append(f"no '{BRAND_LIGHT}' asset (L9) on a product shot or the end shot ({last})")
    return errs


def style_errors(p, r):
    errs = []
    style = p.get("style", "cinematic")
    want = r.settings().get("style")
    if want and style != want:
        errs.append(f"plan style {style} differs from the run setting {want}")
    stylised = [a["id"] for a in p["assets"] if a["route"] == STYLISE]
    if stylised and not STYLES.get(style, {}).get("stylise"):
        errs.append(f"{', '.join(stylised)}: 'stock + stylise' only in a stylised run (style is {style})")
    return errs


def music_brief_errors(p):
    if not any(a["asset"] in MUSIC for a in p["assets"]):
        return []
    b = p.get("music_brief")
    if not b:
        return ["the plan has music but no music_brief (bpm range, mood, genre, vocals, energy)"]
    errs = []
    lo, hi = b["bpm"]
    if lo >= hi:
        errs.append(f"music_brief.bpm {lo}-{hi}: the low end must be under the high end")
    at = [x["at_s"] for x in b["energy"]]
    if at != sorted(at) or at[0] > TOL or at[-1] >= p["length_s"]:
        errs.append("music_brief.energy: points in time order, the first at 0 s, all inside the video")
    if b["vocals"] and any(a["asset"] == "Voice-over" for a in p["assets"]):
        errs.append("music_brief.vocals is true but the video has a voiceover: voice-free music only")
    return errs


def plan_errors(p, r):
    errs = []
    shots = {s["id"]: s for s in p["shots"]}
    assets = {a["id"]: a for a in p["assets"]}
    kit = {k["id"] for k in (r.ok("brief") or {}).get("brand_kit", [])}
    facts = {f["id"] for f in p["facts"]}
    if len(shots) != len(p["shots"]) or len(assets) != len(p["assets"]) or len(facts) != len(p["facts"]):
        errs.append("duplicate shot, asset or fact ids")
    if r.ok("brief") and abs(p["length_s"] - r.brief["short_brief"]["length_s"]) > TOL:
        errs.append(f"length_s {p['length_s']} differs from the brief ({r.brief['short_brief']['length_s']})")
    fmt = r.settings().get("master_format")
    if fmt and p["master_format"] != fmt:
        errs.append(f"master_format {p['master_format']} differs from the run setting {fmt}")
    if r.ok("concept"):
        if p["concept"] != r.concept["chosen"] or p["hook"] != r.concept["chosen_hook"]:
            errs.append(f"plan uses concept {p['concept']} / hook {p['hook']}, concept.json chose "
                        f"{r.concept['chosen']} / {r.concept['chosen_hook']}")
    errs += timeline_errors(p["shots"], p["length_s"], "shot")
    if p["master_format"] not in {x["format"] for x in p["placements"]}:
        errs.append(f"placements: none in the master format {p['master_format']}")

    by_shot = {sid: [a for a in p["assets"] if a["shot"] == sid] for sid in shots}
    for sid, s in shots.items():
        dur = s["end_s"] - s["start_s"]
        if not SHOT_S[0] - TOL <= dur <= SHOT_S[1] + TOL:
            errs.append(f"{sid}: {dur:g} s long (shots run {SHOT_S[0]:g}-{SHOT_S[1]:g} s; split or merge)")
        if s["beat"] not in BEATS:
            errs.append(f"{sid}: beat {s['beat']!r} not in the shot list")
        if s["footage_type"] not in FOOTAGE:
            errs.append(f"{sid}: footage_type {s['footage_type']!r} not an L12 asset")
        m = assets.get(s["main_asset"])
        if not m or m["shot"] != sid:
            errs.append(f"{sid}: main_asset {s['main_asset']} is not an asset of this shot")
        elif m["layer"] not in VISIBLE:
            errs.append(f"{sid}: main_asset must be in L1, L2, L4 or Full frame")
        if not any(a["layer"] in VISIBLE for a in by_shot[sid]):
            errs.append(f"{sid}: nothing visible (needs an L1, L2, L4 or Full frame asset)")
    if shots:
        last = max(shots.values(), key=lambda s: s["start_s"])["id"]
        if not any(a["layer"] == "L8 CTA" for a in by_shot[last]):
            errs.append(f"{last}: the last shot needs an L8 CTA asset")
        if shots[last]["end_s"] - shots[last]["start_s"] < CTA_MIN_S - TOL:
            errs.append(f"{last}: the CTA shot is under {CTA_MIN_S:g} s")

    errs += layer_errors(p, shots, assets, by_shot)
    errs += style_errors(p, r)
    errs += music_brief_errors(p)

    for aid, a in assets.items():
        w = f"{aid}"
        if a["shot"] != "ALL" and a["shot"] not in shots:
            errs.append(f"{w}: shot {a['shot']} does not exist")
        if a["layer"] in NOT_ASSETS:
            errs.append(f"{w}: {a['layer']} is not a shot asset ({NOT_ASSETS[a['layer']]})")
        elif a["layer"] not in ASSETS:
            errs.append(f"{w}: unknown layer {a['layer']!r}")
        elif a["layer"] == FULL:
            if a["asset"] != "Full frame":
                errs.append(f"{w}: the full-frame layer's asset is 'Full frame'")
        elif a["asset"] not in ASSETS[a["layer"]]:
            errs.append(f"{w}: asset {a['asset']!r} not in {a['layer']}")
        tag, route = a["truth_tag"], a["route"]
        if tag in ROUTES and route not in ROUTES[tag]:
            errs.append(f"{w}: {tag} cannot use route '{route}' (allowed: {', '.join(sorted(ROUTES[tag]))})")
        if tag == "Exact" and not (a.get("kit_ref") or (route == "made in edit" and a.get("fact_refs"))):
            errs.append(f"{w}: Exact needs a kit_ref (or fact_refs for a price or number made in the edit)")
        if tag == "Demo" and route != "brand kit" and not a.get("representative"):
            errs.append(f"{w}: Demo from stock must be marked representative: true")
        if route == "stock + real pack" and not a.get("kit_ref"):
            errs.append(f"{w}: 'stock + real pack' needs the kit_ref of the pack")
        if a.get("kit_ref") and a["kit_ref"] not in kit:
            errs.append(f"{w}: kit_ref {a['kit_ref']} not in brief.brand_kit")
        bad = [f for f in a.get("fact_refs", []) if f not in facts]
        if bad:
            errs.append(f"{w}: fact_refs not in plan.facts: {bad}")
        if a["asset"] in CLAIMS and not a.get("fact_refs"):
            errs.append(f"{w}: '{a['asset']}' states a claim or number: needs fact_refs")
        if a["asset"] in PRICE and tag != "Exact":
            errs.append(f"{w}: a price is Exact")
        if route in STOCK:
            if not a.get("search"):
                errs.append(f"{w}: stock route needs a search brief")
            else:
                long = [q for q in a["search"]["queries"] if not 1 <= len(q.split()) <= 3]
                if long:
                    errs.append(f"{w}: search queries must be 1-3 words (Pixabay matches any word): {long}")
                if not a["search"]["tags"]:
                    errs.append(f"{w}: search brief needs tags to filter results")
                fmt = sorted({x.lower() for x in a["search"]["avoid"]} & FORMAT_WORDS)
                if fmt:
                    errs.append(f"{w}: avoid words {fmt} are format tags on stock sites (every vertical clip carries them); "
                                "use 'headshot' or 'close-up face' for faces")
        errs += ref_errors(a.get("radar_refs", []), r, w)
    return errs


PROBE_API = {"pixabay", "unsplash", "openverse", "freesound"}  # the sources tools/probe.py searches


def left_stock_errors(a):
    """An asset that was probed and then moved off stock: allowed only when the site searches really ran, the
    browser source included (Pexels, Mixkit; a search-engine result does not count). Otherwise it stays stock and
    Part 2 searches again."""
    pr, ok = a["probe"], [x for x in a["probe"]["searched"] if "error" not in x]
    why = []
    api = [x for x in ok if x.get("via", "api" if x["source"] in PROBE_API else "") == "api"]  # older probes have no via
    music = a.get("search", {}).get("media") == "music" or "music" in a["asset"].lower()  # music has no API source
    if pr["status"] == "failed" or (not music and not api):
        why.append("the API searches did not run")
    if not any(x.get("via") == "browser" for x in ok):
        why.append("no browser search (Pexels, Mixkit)")
    return [f"{a['id']}: moved off stock to '{a['route']}' but {' and '.join(why)}; keep the stock route and note a GAP "
            "so Part 2 searches again"] if why else []


def probe_status(p, run):
    """Done when every stock-route asset has a probe. Errors: 'none' still on a stock route, weak or failed without a
    note, missing thumbnails, an asset moved off stock without real searches (left_stock_errors)."""
    errs, todo = [], []
    for a in p["assets"]:
        if a["route"] not in STOCK:
            if a.get("probe"):
                errs += left_stock_errors(a)
            continue
        pr = a.get("probe")
        if not pr:
            todo.append(a["id"]); continue
        if pr["status"] == "none":
            errs.append(f"{a['id']}: probe found nothing but the route is still '{a['route']}' (rewrite the shot or move the route)")
        if pr["status"] == "failed" and not pr.get("note"):
            errs.append(f"{a['id']}: every search failed; rerun the probe, or keep the stock route with a GAP note for Part 2")
        if pr["status"] == "weak" and not pr.get("note"):
            errs.append(f"{a['id']}: weak probe needs a note (what is missing, what Part 2 should try)")
        if pr["status"] not in ("none", "failed") and not pr["top"]:
            errs.append(f"{a['id']}: probe is {pr['status']} but lists no top results")
        for t in pr["top"]:
            if not (Path(run) / t["thumb"]).exists():
                errs.append(f"{a['id']}: thumb not found: {t['thumb']}")
    return errs, todo


def storyboard_status(p, run):
    errs, todo = [], [s["id"] for s in p["shots"] if not s.get("storyboard")]
    for s in p["shots"]:
        if s.get("storyboard") and not (Path(run) / s["storyboard"]["frame"]).exists():
            errs.append(f"{s['id']}: frame not found: {s['storyboard']['frame']}")
    if not todo and not (Path(run) / "storyboard" / "board.jpg").exists():
        todo.append("storyboard/board.jpg")
    return errs, todo


def review_status(p, run):
    md = Path(run) / "plan.md"
    if not p.get("review"):
        return [], ["plan.review"]
    errs = []
    if not md.exists():
        return [], ["plan.md (run tools/render_plan.py)"]
    if md.stat().st_mtime < (Path(run) / "plan.json").stat().st_mtime:
        errs.append("plan.md is older than plan.json: run tools/render_plan.py again")
    rep = Path(run) / "report_plan.html"
    if not rep.exists() or rep.stat().st_mtime < (Path(run) / "plan.json").stat().st_mtime:
        errs.append("report_plan.html is missing or older than plan.json: run tools/render_plan.py again")
    sc = p["review"]["scores"]
    passed = min(sc.values()) >= 3 and sum(sc.values()) / len(sc) >= 3.8
    if p["review"]["verdict"] != "ready":
        errs.append("Creative Director asked for changes: " + "; ".join(p["review"]["notes"]))
    elif not passed:
        errs.append(f"review says ready but the scores miss the bar (every score 3+, average 3.8+): {sc}")
    return errs, []


# ---- Part 2 (Source) ------------------------------------------------------------------------------------------------
PART2 = {"approved_1", "awaiting_approval_2", "approved_2", "awaiting_approval_3", "approved_3"}  # Part 2 stays checked in Part 3
MIN_FRAMES = 4


def jload(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig")) if Path(path).exists() else None


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def one_picture(paths):
    """2+ frames that are byte-for-byte the same file (same rule as tools/score.py)."""
    paths = [Path(x) for x in paths]
    return len(paths) > 1 and all(x.is_file() for x in paths) and len({x.read_bytes() for x in paths}) == 1


def sourced_assets(p):
    """Stock-route and brand-kit assets: the ones Part 2 picks a file for."""
    return [a for a in p["assets"] if a["route"] in STOCK or (a["route"] == "brand kit" and a.get("kit_ref"))]


def search_status(p, run):
    errs, todo = [], []
    for a in p["assets"]:
        if a["route"] not in STOCK:
            continue
        f = Path(run) / "sources" / "candidates" / f"{a['id']}.json"
        d = jload(f)
        if d is None:
            todo.append(a["id"]); continue
        errs += [f"{a['id']} candidates: {e}" for e in schema_errors(d, "candidates")[:5]]
        if errs:
            continue
        long = sorted({x["query"] for x in d["searched"] if not 1 <= len(x["query"].split()) <= 4})
        if long:
            errs.append(f"{a['id']}: queries must be short (1-3 words, 4 with 'indian'): {long}")
        if a["search"]["media"] == "video" and not any(x["source"] == "pexels" for x in d["searched"]):
            errs.append(f"{a['id']}: no Pexels search (browser, or the API when a key is set): Indian-context video is strongest there")
        if "india" in a["search"].get("context", "").lower() and not any("india" in x["query"].lower() for x in d["searched"]):
            errs.append(f"{a['id']}: the shot needs an Indian setting but no query says india/indian")
        if not d["candidates"] and not any(x.get("by") == "browser" for x in d["searched"]):
            errs.append(f"{a['id']}: no candidates and no browser search yet: try the browser sources before calling it a gap")
    return errs, todo


def rights_status(p, run):
    r = jload(Path(run) / "rights.json")
    if r is None:
        return [], ["rights.json"]
    errs = schema_errors(r, "rights")
    if errs:
        return errs[:10], []
    todo = []
    for a in sourced_assets(p):
        items = r["assets"].get(a["id"])
        if items is None:
            todo.append(a["id"]); continue
        if a["route"] in STOCK:
            keys = {c["key"] for c in (jload(Path(run) / "sources" / "candidates" / f"{a['id']}.json") or {}).get("candidates", [])}
            if keys - set(items):
                todo.append(f"{a['id']} ({len(keys - set(items))} new candidates)")
        for k, v in items.items():
            if v["verdict"] != "pass":
                if not v["reasons"]:
                    errs.append(f"{a['id']} {k}: rejected without a reason")
                continue
            lic = v["licence"]
            if lic.get("group") not in ("A", "B", "kit") or not lic.get("ads_ok"):
                errs.append(f"{a['id']} {k}: passed with licence {lic.get('name')} (group {lic.get('group')}): never allowed")
            if lic.get("group") == "B" and not v["credit_line"]:
                errs.append(f"{a['id']} {k}: Group B needs a credit line")
    return errs, todo


def pick_status(p, run):
    run = Path(run)
    src = jload(run / "sources.json")
    if src is None:
        return [], ["sources.json"]
    errs = schema_errors(src, "sources")
    if errs:
        return errs[:10], []
    rights = (jload(run / "rights.json") or {}).get("assets", {})
    scores = jload(run / "sources" / "scores.json") or {}
    todo = []
    for a in sourced_assets(p):
        s = src["assets"].get(a["id"])
        if s is None:
            todo.append(a["id"]); continue
        if s["status"] == "gap":
            if not s.get("gap"):
                errs.append(f"{a['id']}: gap without a reason and proposal")
            continue
        if not s["pick"]:
            errs.append(f"{a['id']}: picked without a pick"); continue
        if not s["backup"] and not s.get("backup_note"):
            errs.append(f"{a['id']}: no backup and no backup_note saying why")
        if s["backup"] and s["backup"]["key"] == s["pick"]["key"]:
            errs.append(f"{a['id']}: backup is the same file as the pick")
        for role in ("pick", "backup"):
            e = s[role]
            if not e:
                continue
            v = rights.get(a["id"], {}).get(e["key"])
            if not v or v["verdict"] != "pass":
                errs.append(f"{a['id']} {role} {e['key']}: not passed in rights.json")
            if e["group"] == "B" and not e["credit_line"]:
                errs.append(f"{a['id']} {role}: Group B needs its credit line")
            if a["route"] in STOCK:
                t = next((x for x in scores.get(a["id"], {}).get("top", []) if x["key"] == e["key"]), None)
                if not t or not (t.get("review") or {}).get("verdict") == "ok":
                    errs.append(f"{a['id']} {role} {e['key']}: frames not looked at and judged ok (score.py judge)")
                elif a["search"]["media"] == "video" and len(t["frames"]) < MIN_FRAMES:
                    errs.append(f"{a['id']} {role} {e['key']}: judged on {len(t['frames'])} frame(s); look at 4-6 real frames")
                elif a["search"]["media"] == "video" and one_picture([run / f for f in t["frames"]]):
                    errs.append(f"{a['id']} {role} {e['key']}: its judged frames are all the same picture (a page screenshot); "
                                f"take frames from the clip playing and judge again")
                if a["asset"] in MUSIC and (not t or (t.get("music") or {}).get("verdict") not in ("keep", "keep with note")):
                    errs.append(f"{a['id']} {role} {e['key']}: no passing music check (tools/music_check.py check)")
                if a["route"] == STYLISE and e.get("convert") not in ("good", "fair"):
                    errs.append(f"{a['id']} {role} {e['key']}: convertibility to the style not judged good or fair (score.py judge --convert)")
    return errs, todo


def download_status(p, run, state, waived=None):
    """Errors and to-dos; a snapshot the user waived (sources.waivers) goes into `waived` instead of the errors."""
    run = Path(run)
    src = jload(run / "sources.json") or {"assets": {}}
    waivers = {(w["asset"], w["role"], w["check"]): w["reason"] for w in src.get("waivers", [])}
    want = [(a["id"], r, src["assets"][a["id"]][r]) for a in sourced_assets(p) if a["id"] in src["assets"]
            for r in ("pick", "backup") if src["assets"][a["id"]].get(r)]
    if not (state or {}).get("downloads_ok_at"):
        return [], ["the user's yes to the downloads (state.downloads_ok_at)"]
    errs, todo = [], []
    for aid, role, e in want:
        if not e.get("sha256"):
            todo.append(f"{aid} {role}"); continue
        f = run / e.get("file", "")
        if not f.is_file():
            errs.append(f"{aid} {role}: file not found: {e.get('file')}"); continue
        if sha256(f) != e["sha256"]:
            errs.append(f"{aid} {role}: file changed after download (SHA-256 differs): originals are never edited")
        if not (e.get("match") or {}).get("ok"):
            errs.append(f"{aid} {role}: downloaded file not shown to be the scored one: {(e.get('match') or {}).get('how', 'no check')}")
        snap = e.get("snapshot") or {}
        need = ("page",) if e["source"] == "kit" else ("licence", "page")
        for w in need:
            sn = snap.get(w) or {}
            if not sn.get("file"):
                why = waivers.get((aid, role, f"{w} snapshot"))
                if why is not None:
                    if waived is not None:
                        waived.append(f"{aid} {role}: no {w} snapshot ({sn.get('error', 'missing')}); user waived: {why}")
                    continue
                errs.append(f"{aid} {role}: no {w} snapshot ({sn.get('error', 'missing')}): save the page in the browser and "
                            f"register again with --snapshot (or 'download.py waive' if the user says go ahead without it)")
            elif not (run / sn["file"]).exists() or sha256(run / sn["file"]) != sn["sha256"]:
                errs.append(f"{aid} {role}: {w} snapshot missing or changed")
    return errs, todo


def sources_review_status(p, run):
    run = Path(run)
    src = jload(run / "sources.json") or {"assets": {}}
    md = run / "sources.md"
    if not md.exists():
        return [], ["sources.md (run tools/render_sources.py)"]
    errs = []
    if md.stat().st_mtime < (run / "sources.json").stat().st_mtime:
        errs.append("sources.md is older than sources.json: run tools/render_sources.py again")
    rep = run / "report_sources.html"
    if not rep.exists() or rep.stat().st_mtime < (run / "sources.json").stat().st_mtime:
        errs.append("report_sources.html is missing or older than sources.json: run tools/render_sources.py again")
    for a in sourced_assets(p):
        s = src["assets"].get(a["id"])
        if s and s["status"] == "gap" and a["route"] in STOCK:
            errs.append(f"{a['id']}: still a gap on a stock route: the Executive Producer sends it back to Part 1 "
                        f"({s['gap']['proposal']}) before Approval 2")
        mine = a.get("sourced")
        if s and (not mine or mine["status"] != s["status"] or (mine.get("pick") or {}).get("key") != (s.get("pick") or {}).get("key")):
            errs.append(f"{a['id']}: plan.json does not show the Part 2 result: run tools/render_sources.py")
    if "split" not in p:
        errs.append("plan.json has no split: run tools/render_sources.py")
    elif abs(sum(p["split"].values()) - p["length_s"]) > TOL:
        errs.append(f"split adds up to {sum(p['split'].values()):g} s, video is {p['length_s']:g} s")
    rv = src.get("review")
    if not rv:
        return errs, ["sources.review (Producer)"]
    if rv["verdict"] != "ready":
        errs.append("Producer asked for changes: " + "; ".join(rv["notes"]))
    return errs, []


# ---- Part 3 (Produce) ------------------------------------------------------------------------------------------------
PART3 = {"awaiting_approval_3", "approved_3"}


def treat_status(p, run):
    """treat-assets: every picked visual treated from the file Part 2 recorded, outputs unchanged since."""
    run = Path(run)
    t = jload(run / "treat.json")
    if t is None:
        return [], ["treat.json (run tools/treat.py)"]
    errs = schema_errors(t, "treat")
    if errs:
        return errs, []
    src = (jload(run / "sources.json") or {}).get("assets", {})
    done = {i["asset"]: i for i in t["items"]}
    routes = {a["id"]: a["route"] for a in p["assets"]}
    for a in p["assets"]:
        s = src.get(a["id"]) or {}
        if a["route"] in STOCK | {"brand kit"} and s.get("status") == "picked" and not a["layer"].startswith("L13") \
                and (s["pick"].get("media") or "") != "audio" and a["id"] not in done:
            errs.append(f"{a['id']}: picked but not treated (run tools/treat.py --only {a['id']})")
    for aid, i in done.items():
        out, rec = run / i["out"], (src.get(aid) or {}).get(i["use"]) or {}
        if not out.exists() or sha256(out) != i["sha256_out"]:
            errs.append(f"{aid}: {i['out']} is missing or changed since treat.py wrote it")
        if rec.get("sha256") and rec.get("file") == i["source"] and rec["sha256"] != i["sha256_in"]:
            errs.append(f"{aid}: treated from a file that is not the one Part 2 recorded")
        pk = i.get("pack")
        if pk and (not (run / pk["out"]).exists() or sha256(run / pk["out"]) != pk["sha256_out"]):
            errs.append(f"{aid}: its pack file {pk['out']} is missing or changed since treat.py wrote it")
        if not pk and routes.get(aid) == "stock + real pack":
            errs.append(f"{aid}: the real pack is not treated yet (run tools/treat.py --only {aid})")
        if i["source"].startswith("kit/") and any(o["op"] == "grade" for o in i["ops"]):
            errs.append(f"{aid}: a brand kit file was graded (Exact assets are never graded or stylised)")
    return errs, []


def audio_status(p, run):
    """voice-music: a voice take, the music bed and each sound effect, each file unchanged since audio.py wrote it."""
    run = Path(run)
    a = jload(run / "audio.json")
    if a is None:
        return [], ["audio.json (run tools/audio.py voice|music|sfx)"]
    errs = schema_errors(a, "audio")
    if errs:
        return errs, []
    src, todo = (jload(run / "sources.json") or {}).get("assets", {}), []
    for x in p["assets"]:
        if not x["layer"].startswith("L13"):
            continue
        picked = (src.get(x["id"]) or {}).get("status") == "picked"
        if x.get("asset") == "Voice-over" and "voice" not in a:
            todo.append("voice (tools/audio.py voice)")
        elif x.get("asset") in MUSIC and picked and "music" not in a:
            todo.append("music (tools/audio.py music)")
        elif x.get("asset") not in MUSIC | {"Voice-over"} and picked and x["id"] not in {s["asset"] for s in a.get("sfx", [])}:
            todo.append(f"{x['id']} (tools/audio.py sfx)")
    stems = [("voice", a["voice"])] if "voice" in a else []
    stems += [("music", a["music"])] if "music" in a else []
    stems += [(s["asset"], s) for s in a.get("sfx", [])]
    for name, s in stems:
        f = run / s["file"]
        if not f.exists() or sha256(f) != s["sha256"]:
            errs.append(f"{name}: {s['file']} is missing or changed since audio.py wrote it")
    return errs, todo


def compose_status(p, run):
    """compose-render: edit.json and compose/ built from the current inputs, edit.json valid, the master rendered after it."""
    from compose import output_name
    run = Path(run)
    e = jload(run / "edit.json")
    if e is None:
        return [], ["edit.json (run tools/compose.py build)"]
    errs = schema_errors(e, "edit")
    if errs:
        return errs, []
    built = (run / "edit.json").stat().st_mtime
    for src in ("treat.json", "audio.json", "edit_recipe.json", "generated.json"):
        if (run / src).exists() and (run / src).stat().st_mtime > built:
            errs.append(f"compose/ is older than {src}: run tools/compose.py build again")
    if not (run / "compose" / "index.html").exists():
        errs.append("compose/index.html is missing: run tools/compose.py build")
    for s in e["shots"]:
        if not (run / "compose" / "compositions" / f"{s['id']}.html").exists():
            errs.append(f"{s['id']}: its scene file is missing: run tools/compose.py build")
    out = run / "renders" / "master" / output_name(run, e["size"], p)
    if errs:
        return errs, []
    if not out.exists() or out.stat().st_mtime < built:
        return [], [f"{out.relative_to(run).as_posix()} (run tools/compose.py render)"]
    return [], []


def fill_status(p, run):
    """fill-gaps: every AI-route and stock + stylise asset has a passing try, or (after two failed tries, or before any)
    a stand_in in edit_recipe.json; every generated file exists and is tagged synthetic."""
    run = Path(run)
    gen = {i["asset"]: i for i in (jload(run / "generated.json") or {"items": []})["items"]}
    stand = (jload(run / "edit_recipe.json") or {}).get("stand_in", {})
    errs, todo = [], []
    for a in p["assets"]:
        aid, route = a["id"], a["route"]
        if route not in ("AI from reference", "fully AI", "stock + stylise"):
            continue
        i = gen.get(aid)
        if i and i.get("status") == "pass":
            if not (run / i["file"]).exists():
                errs.append(f"{aid}: {i['file']} is missing")
            if not i.get("synthetic"):
                errs.append(f"{aid}: generated file not tagged synthetic")
        elif i and i.get("status") == "review":
            todo.append(f"{aid}: try {len(i['tries'])} waits for review (tools/fill.py review)")
        elif i and i.get("status") == "retry":
            todo.append(f"{aid}: try {len(i['tries'])} failed review; make the next try (tools/fill.py run --only {aid})")
        elif aid not in stand:
            todo.append(f"{aid}: no passing AI file and no stand_in in edit_recipe.json"
                        + (" (failed twice: search stock again or stand it in)" if i and i.get("status") == "failed" else ""))
    return errs, todo


def final_review_status(p, run):
    """final-review: every render measured after it was made and passing, the Supervisor's verdict, the delivery pack
    built after the measurements."""
    run = Path(run)
    qc = jload(run / "qc" / "qc.json")
    if qc is None:
        return [], ["qc/qc.json (run tools/qc.py measure)"]
    errs, todo, measured = [], [], (run / "qc" / "qc.json").stat().st_mtime
    for r in qc["renders"]:
        f = run / r["file"]
        if not f.exists() or f.stat().st_mtime > measured:
            errs.append(f"{r['file']} changed after qc.py measured it: measure again")
        for c in r["checks"]:
            if not c["ok"]:
                errs.append(f"{r['file'].split('/')[-1]}: {c['id']} fails ({c['value']}; limit {c['limit']})")
    review = qc.get("review") or {}
    if not review.get("verdict"):
        todo.append("the Supervisor's review (tools/qc.py review <run> ready|changes)")
    elif review["verdict"] != "ready":
        todo.append(f"the Supervisor asked for changes ({', '.join(n['shot'] for n in review.get('notes', []))}): fix, measure and review again")
    for f in ("credits.txt", "cost_time.csv", "change_requests.csv", "contact_sheet.jpg", "viewer.html", "report_produce.html"):
        d = run / "delivery" / f
        if not d.exists():
            todo.append(f"delivery/{f} (run tools/render_delivery.py)")
        elif f in ("viewer.html", "report_produce.html", "credits.txt") and d.stat().st_mtime < measured:
            errs.append(f"delivery/{f} is older than qc/qc.json: run tools/render_delivery.py again")
    return errs, todo


def variants_status(p, run):
    """variants: every version built from the current master, rendered and passing its own measurements, or skipped with a reason."""
    run = Path(run)
    v = jload(run / "variants.json")
    if v is None:
        return [], ["variants.json (run tools/variants.py build)"]
    if (run / "edit.json").stat().st_mtime > (run / "variants.json").stat().st_mtime:
        return ["variants are older than the master's edit.json: run tools/variants.py build and render again"], []
    measured = {r["file"]: r["ok"] for r in (jload(run / "qc" / "qc.json") or {"renders": []})["renders"]}
    errs, todo = [], []
    for i in v["items"]:
        f = run / i["file"]
        if i["status"] == "skipped":
            continue
        if not f.exists() or f.stat().st_mtime < (run / f"edit_{i['tag']}.json").stat().st_mtime:
            todo.append(f"{i['file']} (run tools/variants.py render)")
        elif i["file"] not in measured:
            todo.append(f"{i['tag']} not measured (run tools/qc.py measure)")
        elif not measured[i["file"]]:
            errs.append(f"{i['tag']}: a measured check fails (see qc/qc.json)")
    return errs, todo


CHECKS = {"brief": brief_errors, "strategy": strategy_errors, "concept": concept_errors, "plan": plan_errors}


def file_errors(r, name):
    if name in r.broken:
        return [r.broken[name]]
    data = getattr(r, name)
    errs = schema_errors(data, name)
    return errs or (CHECKS[name](data, r) if name in CHECKS else [])


def concept_warnings(r):
    """Hook scores and machine-sounding lines: printed for the writer, never counted as errors (decision D7)."""
    import hook_score
    data = {n: getattr(r, n) if n not in r.broken else None for n in ("strategy", "brief", "plan")}
    for w in hook_score.review(r.concept, **data)[1]:
        print("WARN   ", w)


def check_file(run, rel):
    r, name = Run(run), Path(rel).stem
    if name not in ("state", *CHECKS) or getattr(r, name) is None:
        print(f"MISSING {rel}" if getattr(r, name, None) is None else f"unknown file {rel}"); return 1
    errs = file_errors(r, name)
    print(f"{'ERROR' if errs else 'OK':7} {rel}")
    for e in errs:
        print("        ", e)
    if name == "concept" and not errs:
        concept_warnings(r)
    return 1 if errs else 0


def main(run):
    r = Run(run)
    if r.state is None:
        print("MISSING state.json (run-control has not started the run)")
    else:
        errs = [r.broken["state"]] if "state" in r.broken else schema_errors(r.state, "state")
        print(f"{'ERROR' if errs else 'OK':7} state.json  (status: {r.state.get('status')}, step: {r.state.get('step')})")
        for e in errs:
            print("        ", e)
        look = STYLES.get((r.state.get("settings") or {}).get("style"), {})
        if look.get("status") == "held":
            print(f"WARN    style {look['name']} is held back: Part 3 does not convert clips to it yet (knowledge/styles.json)")
    done = jload(r.dir / "cleanup.json")
    if done and (r.state or {}).get("status") == "approved_3" and not (r.dir / "assets/originals").exists():
        # the working files are gone on purpose: only the pack is checked
        import cleanup
        gone = cleanup.problems(r.dir)
        for g in gone:
            print("ERROR  ", g)
        print(f"resume from: done (Approval 3; working files cleaned {done['at'][:10]}, {done['freed_bytes'] / 1e6:.0f} MB freed)")
        return 1 if gone else 0
    steps = [("brief-intake", "brief"), ("strategy", "strategy"), ("concept-script", "concept"), ("shot-plan", "plan"),
             ("stock-probe", probe_status), ("storyboard", storyboard_status), ("plan-review", review_status)]
    resume, failed, plan_ok = None, False, False
    for step, what in steps:
        errs, missing = [], []
        if isinstance(what, str):
            if getattr(r, what) is None:
                missing.append(f"{what}.json")
            else:
                errs = file_errors(r, what)
                plan_ok = plan_ok or (what == "plan" and not errs)
        elif not plan_ok:
            missing.append("plan.json must pass first")
        else:
            errs, missing = what(r.plan, r.dir)
        status = "ERROR" if errs else ("MISSING" if missing else "OK")
        print(f"{status:7} {step}" + (f"  ({', '.join(missing)})" if missing and not errs else ""))
        for e in errs[:25]:
            print("        ", e)
        if what == "concept" and status == "OK":
            concept_warnings(r)
        if status != "OK" and resume is None:
            resume = step
        failed |= bool(errs)
    st = r.state or {}
    in_part2 = st.get("status") in PART2 or (st.get("status") == "running" and st.get("part", 1) >= 2)
    if resume is None and in_part2 and r.ok("plan"):
        waived = []
        for step, fn in (("source-search", search_status), ("rights-check", rights_status), ("score-pick", pick_status),
                         ("download", lambda p, d: download_status(p, d, r.state, waived)), ("sources-review", sources_review_status)):
            if failed or resume:
                errs, missing = [], ["earlier step first"]
            else:
                errs, missing = fn(r.plan, r.dir)
            status = "ERROR" if errs else ("MISSING" if missing else "OK")
            print(f"{status:7} {step}" + (f"  ({', '.join(missing)})" if missing and not errs else ""))
            for e in errs[:25]:
                print("        ", e)
            for w in waived:
                print("WAIVED  ", w)
            waived.clear()
            if status != "OK" and resume is None:
                resume = step
            failed |= bool(errs)
        st_part3 = st.get("status") in PART3 or (st.get("status") == "running" and st.get("part", 1) == 3)
        if st_part3 and not (failed or resume):
            for step, fn in (("treat-assets", treat_status), ("fill-gaps", fill_status), ("voice-music", audio_status), ("compose-render", compose_status), ("final-review", final_review_status), ("variants", variants_status)):
                errs, missing = fn(r.plan, r.dir)
                status = "ERROR" if errs else ("MISSING" if missing else "OK")
                print(f"{status:7} {step}" + (f"  ({', '.join(missing)})" if missing and not errs else ""))
                for e in errs[:25]:
                    print("        ", e)
                if status != "OK" and resume is None:
                    resume = step
                failed |= bool(errs)
            print("resume from:", resume or "done (Approval 3)")
        else:
            print("resume from:", resume or "done (Approval 2)")
    else:
        print("resume from:", resume or "done (Approval 1)")
    return 1 if failed or r.state is None else 0


if __name__ == "__main__":
    if len(sys.argv) == 3:
        sys.exit(check_file(sys.argv[1], sys.argv[2]))
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1]))
