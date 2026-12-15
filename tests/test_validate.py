"""Tests for tools/validate.py on a synthetic Part 1 run (an invented brand, not a real plan).

  python -m pytest tests -q
"""
import copy, json, os, sys, time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate  # noqa: E402

IDEA = "Show the bottle keeping tea hot through a long train ride, then a clear buy step."


def radar(tmp):
    d = tmp / "radar-run"
    d.mkdir()
    rec = {"idea": IDEA, "audience": "a", "format_platform": "f", "hook": "h", "message_proof": "m", "offer_cta": "o",
           "style_layers": "s", "parameters": ["B01"], "based_on": ["C1-1"]}
    (d / "recommendations.json").write_text(json.dumps({"recommendations": [rec, rec, rec]}))
    (d / "creatives.json").write_text(json.dumps({"creatives": [{"id": "C1-1"}, {"id": "C0-1"}]}))
    return d


def files(radar_dir):
    state = {"run": "testbrand-2026-12-05", "radar_run": str(radar_dir), "idea_number": 2,
             "settings": {"model_profile": "A", "master_format": "9:16", "voice_language": "English", "level": "full",
                          "run_type": "test", "budget_inr": 0, "style": "cinematic"},
             "part": 1, "step": "plan-review", "status": "awaiting_approval_1", "plan_version": 1, "approvals": [],
             "started_at": "2026-12-05T11:00", "updated_at": "2026-12-05T11:40"}
    brief = {"radar_run": str(radar_dir), "idea_number": 2, "idea": IDEA, "brand": "Testbrand", "product": "Steel bottle",
             "product_page": "https://example.com/bottle", "market": "India",
             "short_brief": {"objective": "o", "audience": "a", "key_message": "k", "cta": "Shop now", "length_s": 8,
                             "platforms": ["Instagram Reels"]},
             "avoid": [], "confirmed_by_user": True,
             "brand_kit": [{"id": "K01", "type": "packshot", "description": "bottle", "file": "kit/K01.png",
                            "source_url": "https://example.com/bottle", "status": "test only, needs brand approval"},
                           {"id": "K02", "type": "colour", "description": "brand red", "value": "#C8102E",
                            "source_url": "https://example.com", "status": "test only, needs brand approval"}]}
    strategy = {"audience": {"who": "w", "moment": "m", "awareness": "a", "funnel_stage": "Action"}, "insight": "i",
                "proposition": "p", "hook_direction": "h", "proof_points": [{"point": "keeps hot 12 h", "source_url": "https://example.com/bottle"}],
                "mandatories": [], "evidence": [{"choice": "train setting", "radar_refs": ["C1-1", "B01"]}]}
    concept = {"concepts": [{"id": x, "title": x, "summary": "s", "why": "w"} for x in "ABC"], "chosen": "A", "chosen_hook": "H1",
               "hooks": [{"id": "H1", "on_screen": "Still hot?", "visual": "v", "radar_refs": ["B01"]},
                         {"id": "H2", "on_screen": "12 hours later", "visual": "v"}],
               "script": [{"beat": "SH1 Hook", "start_s": 0, "end_s": 4, "visual": "v"},
                          {"beat": "SH7 CTA / end card", "start_s": 4, "end_s": 8, "visual": "v", "fact_refs": ["F01"]}],
               "language_plan": {"voiceover": "English", "on_screen": "English"},
               "ad_copy": {"primary_text": "t", "headline": "h"}}
    search = {"media": "video", "queries": ["train window", "india train"], "tags": ["train"], "avoid": ["watermark"],
              "orientation": "portrait"}
    probe = {"status": "likely", "searched": [{"source": "pixabay", "query": "train window", "total": 40, "kept": 6}],
             "top": [{"source": "pixabay", "source_id": "1", "page_url": "https://pixabay.com/videos/1", "thumb": "probe/A01_1.jpg",
                      "clip_score": 0.31}]}
    plan = {"version": 1, "concept": "A", "hook": "H1", "length_s": 8, "master_format": "9:16",
            "shots": [{"id": "SH01", "beat": "SH1 Hook", "start_s": 0, "end_s": 4, "summary": "s", "direction": "d",
                       "footage_type": "Stock footage", "main_asset": "A01",
                       "storyboard": {"frame": "storyboard/SH01.png", "kind": "sdxl"}},
                      {"id": "SH02", "beat": "SH7 CTA / end card", "start_s": 4, "end_s": 8, "summary": "s", "direction": "d",
                       "footage_type": "Still image in video", "main_asset": "A02",
                       "storyboard": {"frame": "storyboard/SH02.png", "kind": "reference"}}],
            "assets": [{"id": "A01", "shot": "SH01", "layer": "Full frame (L1–L9)", "asset": "Full frame", "description": "d",
                        "truth_tag": "Mood", "route": "stock as-is", "production_note": "n", "search": search, "probe": probe},
                       {"id": "A02", "shot": "SH02", "layer": "L2 Product", "asset": "Packshot", "description": "d",
                        "truth_tag": "Exact", "route": "brand kit", "kit_ref": "K01", "production_note": "n"},
                       {"id": "A03", "shot": "SH02", "layer": "L5 On-creative text", "asset": "Stats / numbers", "description": "12 h",
                        "truth_tag": "Text/graphics", "route": "made in edit", "fact_refs": ["F01"], "production_note": "n"},
                       {"id": "A04", "shot": "SH02", "layer": "L8 CTA", "asset": "CTA button", "description": "Shop now",
                        "truth_tag": "Text/graphics", "route": "made in edit", "production_note": "n"},
                       {"id": "A05", "shot": "ALL", "layer": "L13 Audio", "asset": "Sound design / ambient", "description": "d",
                        "truth_tag": "Mood", "route": "made in edit", "production_note": "n"},
                       {"id": "A06", "shot": "SH01", "layer": "L5 On-creative text", "asset": "Headline", "description": "Still hot?",
                        "truth_tag": "Text/graphics", "route": "made in edit", "production_note": "n"},
                       {"id": "A07", "shot": "SH02", "layer": "L1 Background", "asset": "Solid colour", "description": "brand red",
                        "truth_tag": "Text/graphics", "route": "made in edit", "production_note": "n"},
                       {"id": "A08", "shot": "SH02", "layer": "L9 Lighting and finish", "asset": "Brand-colour light",
                        "description": "red rim light behind the bottle", "truth_tag": "Mood", "route": "made in edit",
                        "production_note": "n"}],
            "style": "cinematic", "brand_light": {"colour": "#C8102E", "kit_ref": "K02"},
            "facts": [{"id": "F01", "text": "Keeps drinks hot for 12 hours", "source_url": "https://example.com/bottle",
                       "checked_on": "2026-12-05"}],
            "placements": [{"platform": "Instagram Reels", "format": "9:16", "size_px": "1080x1920",
                            "safe_zone": "keep 250 px top, 340 px bottom clear"}],
            "review": {"verdict": "ready", "notes": [], "at": "2026-12-05T11:40",
                       "scores": {"hook": 4, "story": 4, "truth": 5, "sourceability": 4, "craft": 4, "brand_fit": 4}}}
    return {"state": state, "brief": brief, "strategy": strategy, "concept": concept, "plan": plan}


def write(run, data):
    run.mkdir(exist_ok=True)
    for rel in ("kit/K01.png", "probe/A01_1.jpg", "storyboard/SH01.png", "storyboard/SH02.png", "storyboard/board.jpg"):
        (run / rel).parent.mkdir(exist_ok=True)
        (run / rel).write_bytes(b"x")
    for name, d in data.items():
        (run / f"{name}.json").write_text(json.dumps(d))
    time.sleep(0.01)
    (run / "plan.md").write_text("# plan")
    (run / "report_plan.html").write_text("<html></html>")


@pytest.fixture
def setup(tmp_path):
    rd = radar(tmp_path)
    return tmp_path / "run", files(rd)


def check(run, data, capsys):
    write(run, data)
    code = validate.main(run)
    return code, capsys.readouterr().out


def test_valid_run_passes(setup, capsys):
    run, data = setup
    code, out = check(run, data, capsys)
    assert code == 0, out
    assert "resume from: done" in out


def mutate(fn):
    def inner(d):
        d = copy.deepcopy(d); fn(d); return d
    return inner


def asset(d, aid):
    return next(a for a in d["plan"]["assets"] if a["id"] == aid)


CASES = [
    ("timings gap", lambda d: d["plan"]["shots"][1].update(start_s=4.5), "gap or overlap"),
    ("length differs", lambda d: d["plan"].update(length_s=12), "differs from the brief"),
    ("voiceover too fast", lambda d: d["concept"]["script"][0].update(voiceover="one two three four five six seven eight nine ten eleven"), "cut words"),
    ("hook too long", lambda d: d["concept"]["hooks"][0].update(on_screen="this hook has far too many words in it"), "hook text has 9 words"),
    ("cta beat too short", lambda d: (d["concept"]["script"][0].update(end_s=6.5), d["concept"]["script"][1].update(start_s=6.5)), "the CTA needs time"),
    ("shot too long", lambda d: (d["plan"]["shots"][0].update(end_s=6), d["plan"]["shots"][1].update(start_s=6), d["plan"].update(length_s=8)), "6 s long"),
    ("ready below bar", lambda d: d["plan"]["review"]["scores"].update(hook=2), "miss the bar"),
    ("script ends early", lambda d: d["concept"]["script"][1].update(end_s=7), "timings end at 7"),
    ("exact from stock", lambda d: asset(d, "A02").update(route="stock as-is"), "Exact cannot use route"),
    ("exact without kit", lambda d: asset(d, "A02").pop("kit_ref"), "Exact needs a kit_ref"),
    ("unknown kit ref", lambda d: asset(d, "A02").update(kit_ref="K09"), "kit_ref K09 not in"),
    ("claim without fact", lambda d: asset(d, "A03").pop("fact_refs"), "needs fact_refs"),
    ("fact ref missing", lambda d: d["plan"].update(facts=[]), "fact_refs not in plan.facts"),
    ("no CTA in last shot", lambda d: asset(d, "A04").update(layer="L5 On-creative text", asset="Headline"), "needs an L8 CTA"),
    ("unknown asset name", lambda d: asset(d, "A02").update(asset="Bottle"), "not in L2 Product"),
    ("L12 as asset", lambda d: asset(d, "A05").update(layer="L12 Footage type", asset="B-roll"), "not a shot asset"),
    ("long query", lambda d: asset(d, "A01")["search"].update(queries=["man looking out of a train window", "train"]), "1-3 words"),
    ("demo stock not representative", lambda d: asset(d, "A01").update(truth_tag="Demo"), "representative"),
    ("demo from AI", lambda d: asset(d, "A01").update(truth_tag="Demo", route="fully AI", representative=True), "Demo cannot use route"),
    ("probe none on stock", lambda d: asset(d, "A01")["probe"].update(status="none", top=[]), "probe found nothing"),
    ("weak probe no note", lambda d: asset(d, "A01")["probe"].update(status="weak"), "weak probe needs a note"),
    ("missing thumb", lambda d: asset(d, "A01")["probe"]["top"][0].update(thumb="probe/none.jpg"), "thumb not found"),
    ("missing frame", lambda d: d["plan"]["shots"][0]["storyboard"].update(frame="storyboard/x.png"), "frame not found"),
    ("unknown radar ref", lambda d: d["strategy"]["evidence"][0].update(radar_refs=["C9-9"]), "unknown Content Radar refs"),
    ("bad funnel stage", lambda d: d["strategy"]["audience"].update(funnel_stage="Purchase"), "funnel_stage"),
    ("idea number out of range", lambda d: d["brief"].update(idea_number=7), "has 3 ideas"),
    ("idea text changed", lambda d: d["brief"].update(idea="something else"), "idea text differs"),
    ("brief not confirmed", lambda d: d["brief"].update(confirmed_by_user=False), "waiting for the user"),
    ("voice language mismatch", lambda d: d["concept"]["language_plan"].update(voiceover="Hindi"), "run setting is English"),
    ("format mismatch", lambda d: d["plan"].update(master_format="1:1"), "differs from the run setting"),
    ("main asset of other shot", lambda d: d["plan"]["shots"][0].update(main_asset="A02"), "not an asset of this shot"),
    ("script fact unknown", lambda d: d["concept"]["script"][1].update(fact_refs=["F05"]), "script fact_refs"),
    ("plan uses other hook", lambda d: d["plan"].update(hook="H2"), "concept.json chose A / H1"),
    ("chosen hook unknown", lambda d: d["concept"].update(chosen_hook="H3"), "chosen_hook H3"),
    ("review asks changes", lambda d: d["plan"]["review"].update(verdict="changes", notes=["SH01 too slow"]), "asked for changes"),
]


@pytest.mark.parametrize("name,change,expect", CASES, ids=[c[0] for c in CASES])
def test_rule_is_caught(setup, capsys, name, change, expect):
    run, data = setup
    code, out = check(run, mutate(change)(data), capsys)
    assert code == 1, out
    assert expect in out, out


def test_stale_plan_md(setup, capsys):
    run, data = setup
    write(run, data)
    old = time.time() - 60
    os.utime(run / "plan.md", (old, old))
    assert validate.main(run) == 1
    assert "older than plan.json" in capsys.readouterr().out


def test_steps_report_missing_in_order(setup, capsys):
    run, data = setup
    data["plan"]["shots"][0].pop("storyboard")
    write(run, data)
    validate.main(run)
    out = capsys.readouterr().out
    assert "MISSING storyboard" in out and "resume from: storyboard" in out


def test_single_file_mode(setup, capsys):
    run, data = setup
    write(run, data)
    assert validate.check_file(run, "plan.json") == 0
    assert "OK      plan.json" in capsys.readouterr().out


def test_broken_json_is_reported_not_crashing(setup, capsys):
    run, data = setup
    write(run, data)
    (run / "concept.json").write_text("{ not json")
    assert validate.main(run) == 1
    out = capsys.readouterr().out
    assert "concept.json is not valid JSON" in out and "ERROR   concept-script" in out


def test_schema_invalid_concept_does_not_crash_plan_checks(setup, capsys):
    run, data = setup
    data["concept"].pop("chosen_hook")
    write(run, data)
    assert validate.main(run) == 1
    out = capsys.readouterr().out
    assert "chosen_hook" in out and "OK      shot-plan" in out
