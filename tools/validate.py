"""Check a Content Forge run folder (Part 1): which steps are done, and whether each file matches its schema
and the plan rules in knowledge/truth_tags.md and knowledge/layer_roles.md.

  python tools/validate.py <run folder>                  whole run: one line per step and the step to resume from
  python tools/validate.py <run folder> <file in run>    one file: brief.json, strategy.json, concept.json,
                                                         plan.json or state.json

Prints OK / MISSING / ERROR per step. Exit 1 if any error.
"""
import json, sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent.parent
PARAMS = {p["id"]: p for p in json.loads((ROOT / "knowledge/radar/parameters.json").read_text(encoding="utf-8"))}
BD = json.loads((ROOT / "knowledge/radar/breakdown.json").read_text(encoding="utf-8"))
BEATS = [s for s in BD["shots"] if not s.startswith("All beats")]
ASSETS = {l["layer"]: set(l["assets"]) for l in BD["layers"]}
FULL = next(l for l in ASSETS if l.startswith("Full frame"))
FOOTAGE = ASSETS["L12 Footage type"]
NOT_ASSETS = {"L10 Ad text and platform": "goes in plan.placements / concept.ad_copy",
              "L11 Interactive stickers": "not made by Content Forge", "L12 Footage type": "goes in shot.footage_type"}
VISIBLE = {"L1 Background", "L2 Product", "L4 People / characters", FULL}
STOCK = {"stock as-is", "stock edited", "stock + real pack"}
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
    v = Draft202012Validator(schema, format_checker=FormatChecker())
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
        errs += ref_errors(a.get("radar_refs", []), r, w)
    return errs


def probe_status(p, run):
    """Done when every stock-route asset has a probe. Errors: 'none' still on a stock route, weak without a note,
    missing thumbnails."""
    errs, todo = [], []
    for a in p["assets"]:
        if a["route"] not in STOCK:
            continue
        pr = a.get("probe")
        if not pr:
            todo.append(a["id"]); continue
        if pr["status"] == "none":
            errs.append(f"{a['id']}: probe found nothing but the route is still '{a['route']}' (rewrite the shot or move the route)")
        if pr["status"] == "weak" and not pr.get("note"):
            errs.append(f"{a['id']}: weak probe needs a note (what is missing, what Part 2 should try)")
        if pr["status"] != "none" and not pr["top"]:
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
    sc = p["review"]["scores"]
    passed = min(sc.values()) >= 3 and sum(sc.values()) / len(sc) >= 3.8
    if p["review"]["verdict"] != "ready":
        errs.append("Creative Director asked for changes: " + "; ".join(p["review"]["notes"]))
    elif not passed:
        errs.append(f"review says ready but the scores miss the bar (every score 3+, average 3.8+): {sc}")
    return errs, []


CHECKS = {"brief": brief_errors, "strategy": strategy_errors, "concept": concept_errors, "plan": plan_errors}


def file_errors(r, name):
    if name in r.broken:
        return [r.broken[name]]
    data = getattr(r, name)
    errs = schema_errors(data, name)
    return errs or (CHECKS[name](data, r) if name in CHECKS else [])


def check_file(run, rel):
    r, name = Run(run), Path(rel).stem
    if name not in ("state", *CHECKS) or getattr(r, name) is None:
        print(f"MISSING {rel}" if getattr(r, name, None) is None else f"unknown file {rel}"); return 1
    errs = file_errors(r, name)
    print(f"{'ERROR' if errs else 'OK':7} {rel}")
    for e in errs:
        print("        ", e)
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
        if status != "OK" and resume is None:
            resume = step
        failed |= bool(errs)
    print("resume from:", resume or "done (Approval 1)")
    return 1 if failed or r.state is None else 0


if __name__ == "__main__":
    if len(sys.argv) == 3:
        sys.exit(check_file(sys.argv[1], sys.argv[2]))
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1]))
