"""Tests for hook scoring and the human check: warnings only, old runs still pass, scores shown to the Creative Director.

  python -m pytest tests/test_p3_hooks.py -q
"""
import json, re, shutil, sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import hook_score as hs  # noqa: E402
import render_plan, validate  # noqa: E402

EXAMPLE = ROOT / "knowledge" / "examples" / "run"
FORMULAS = json.loads((ROOT / "knowledge/hook_formulas.json").read_text(encoding="utf-8"))["formulas"]
MOMENT = {"audience": {"who": "commuters", "moment": "a call on a crowded train"}, "insight": "", "proposition": "",
          "proof_points": [{"point": "Keeps drinks hot for 12 hours", "source_url": "https://example.com"}]}


def example(tmp_path, **changes):
    run = tmp_path / "run"
    shutil.copytree(EXAMPLE, run)
    c = json.loads((run / "concept.json").read_text(encoding="utf-8"))
    c.update(changes)
    (run / "concept.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    return run, c


def hooks(*lines):
    return [{"id": f"H{i}", "on_screen": t, "visual": "v"} for i, t in enumerate(lines, 1)]


# --- the formulas ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("f", FORMULAS, ids=lambda f: f["name"])
def test_each_example_matches_its_own_formula(f):
    assert hs.score_hook(f["example"])["formula"] == f["name"]
    assert len(f["example"].split()) <= hs.HOOK_WORDS


def test_the_page_lists_every_formula_and_keeps_the_licence():
    md = (ROOT / "knowledge/hook_formulas.md").read_text(encoding="utf-8")
    assert all(f"| {f['name']} |" in md for f in FORMULAS)
    assert "Jake Schincariol" in md and "MIT License" in md and "Permission is hereby granted" in md
    assert "Instagram Agent Skill" in (ROOT / "skills/concept-script/SKILL.md").read_text(encoding="utf-8")


# --- the score ---------------------------------------------------------------------------------------------------

def test_a_concrete_problem_beats_a_slogan():
    good = hs.score_hook("Loud train. Dropped call.", strategy=MOMENT)
    slogan = hs.score_hook("Sound made for you", strategy=MOMENT)
    assert good["total"] >= hs.STRONG and slogan["total"] < hs.FINE
    assert any("picture" in n for n in slogan["notes"])


def test_eight_words_scores_nothing_for_length():
    s = hs.score_hook("one two three four five six seven eight")
    assert s["parts"]["length"] == 0 and "8 words" in s["notes"][0]


@pytest.mark.parametrize("text,loose", [("12 hours. Still hot.", []), ("24 hours. Still hot.", ["24"]), ("Packed at 6 am.", []),
                                        ("Packed at 12 pm.", []), ("India's No. 1 flask", ["No. 1"]), ("The best flask", ["best"])])
def test_numbers_and_rankings_need_a_source(text, loose):
    assert hs.unsourced(text, MOMENT["proof_points"][0]["point"]) == loose


def test_a_sourced_ranking_passes():
    assert hs.unsourced("India's No. 1", "India's No.1 Personal Audio Brand") == []


def test_a_clock_time_is_not_a_bold_number():
    assert hs.score_hook("12 am. Cold chai.")["formula"] == "Moment and problem"


def test_hinglish_is_checked_for_length_and_truth_only():
    s = hs.score_hook("Call pe awaaz saaf", "Hinglish", MOMENT)
    assert s["total"] is None and s["parts"]["length"] == 2 and s["notes"] == []
    assert "not scored" in hs.summary(s)


# --- the human check ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,what", [
    ("It's not a flask, it's a promise.", "not X"), ("It isn't noise. It's life.", "not X"),
    ("Not only hot but also light.", "not only"), ("Fast. Light. Hot.", "three"), ("Fast, light, and hot.", "three"),
    ("The ultimate flask", "superlative"), ("Hot chai \u2014 all day", "em dash"), ("Buy now! Today!", "exclamation"),
    ("Seamless chai", "seamless"), ("Say goodbye to cold chai", "say goodbye to")])
def test_machine_patterns_are_caught(text, what):
    assert any(what in w for w, _ in hs.machine_marks(text)), hs.machine_marks(text)


@pytest.mark.parametrize("text", ["Packed at six.", "Hot for 12 hours \u00b7 Double-wall steel", "Six pm. Still steaming.",
                                  "Shouting to be heard on calls?", "This is not a drill.", "Shop now"])
def test_plain_lines_are_left_alone(text):
    assert hs.machine_marks(text) == []


def test_emoji_only_matters_in_the_voice():
    assert hs.machine_marks("Hot chai \U0001F525", spoken=True) and not hs.machine_marks("Hot chai \U0001F525")


def test_the_banned_words_come_from_the_writing_guide():
    assert {"seamless", "unlock", "whether you are"} <= set(hs.banned())


# --- in a run ----------------------------------------------------------------------------------------------------

def test_validate_warns_and_never_fails(tmp_path, capsys):
    run, c = example(tmp_path, hooks=hooks("Unlock the ultimate chai", "12 hours. Still hot."), chosen_hook="H1")
    assert validate.check_file(run, "concept.json") == 0
    out = capsys.readouterr().out
    assert out.startswith("OK") and "WARN" in out and "'unlock'" in out and "H2 scores 10/10" in out
    assert "ERROR" not in out


def test_the_full_check_shows_the_warning_and_the_same_result(tmp_path, capsys):
    run, _ = example(tmp_path)
    before = validate.main(run)
    clean = re.sub(r"WARN.*\n", "", capsys.readouterr().out)
    c = json.loads((run / "concept.json").read_text(encoding="utf-8"))
    c["ad_copy"]["headline"] = "Seamless chai"
    (run / "concept.json").write_text(json.dumps(c), encoding="utf-8")
    assert validate.main(run) == before
    out = capsys.readouterr().out
    assert "WARN    ad copy headline: 'seamless'" in out and re.sub(r"WARN.*\n", "", out) == clean


def test_a_concept_with_errors_shows_the_errors_only(tmp_path, capsys):
    run, _ = example(tmp_path, hooks=hooks("one two three four five six seven eight", "Cold chai"), chosen_hook="H1")
    assert validate.check_file(run, "concept.json") == 1
    assert "WARN" not in capsys.readouterr().out


def test_works_before_the_plan_exists(tmp_path, capsys):
    run, _ = example(tmp_path)
    (run / "plan.json").unlink()
    assert validate.check_file(run, "concept.json") == 0
    assert hs.main([str(run)]) == 0
    assert "H3 \"12 hours. Still hot.\": 10/10" in capsys.readouterr().out


def test_plan_md_and_the_report_show_the_scores(tmp_path):
    run, _ = example(tmp_path)
    md = render_plan.render(run).read_text(encoding="utf-8")
    assert "\"12 hours. Still hot.\" · Steam rising from a steel cup at dusk · score 10/10, strong, bold number" in md
    layout = (ROOT / "report_kit/layouts/content_forge_plan.html.j2").read_text(encoding="utf-8")
    assert "h.score" in layout
    import render_report
    assert "10/10, strong" in render_report.plan_report(run).read_text(encoding="utf-8")
