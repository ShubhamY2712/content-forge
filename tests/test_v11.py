"""v1.1.0 rules on synthetic runs: layered shots, alternate backgrounds, brand-colour light, styles and the
stylise route, the music brief and music check, script lines per shot, style-aware storyboards, and the Part 2
gates (convertibility, music verdict). No network, no GPU.

  python -m pytest tests -q
"""
import copy, json, sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import lines, music_check, score, storyboard  # noqa: E402
from test_validate import asset, check, files, radar  # noqa: E402


@pytest.fixture
def setup(tmp_path):
    return tmp_path / "run", files(radar(tmp_path))


def add(d, **a):
    base = {"truth_tag": "Mood", "route": "made in edit", "description": "d", "production_note": "n"}
    d["plan"]["assets"].append({**base, **a})


MUSIC_BRIEF = {"bpm": [96, 112], "mood": "light, urban", "genre": "lo-fi hip hop", "vocals": False,
               "energy": [{"at_s": 0, "level": "low", "why": "hook"}, {"at_s": 6, "level": "high", "why": "end card lifts"}]}
SEARCH = {"media": "video", "queries": ["train window", "india train"], "tags": ["train"], "avoid": ["watermark"], "orientation": "portrait"}
PROBE = {"status": "likely", "searched": [{"source": "pixabay", "query": "train window", "total": 40, "kept": 6}],
         "top": [{"source": "pixabay", "source_id": "1", "page_url": "https://pixabay.com/videos/1", "thumb": "probe/A01_1.jpg"}]}


def stylised(d):
    d["state"]["settings"]["style"] = d["plan"]["style"] = "anime-handdrawn"
    asset(d, "A01").update(route="stock + stylise")


CASES = [
    ("shot not layered", lambda d: d["plan"]["assets"].remove(asset(d, "A06")), "SH01: not layered"),
    ("product without background", lambda d: d["plan"]["assets"].remove(asset(d, "A07")), "SH02: shows the product but has no L1 Background"),
    ("product shot on a full frame", lambda d: (asset(d, "A01").update(shot="SH02"), d["plan"]["shots"][1].update(main_asset="A01"),
                                                add(d, id="A09", shot="SH01", layer="L1 Background", asset="Solid colour",
                                                    truth_tag="Text/graphics"),
                                                d["plan"]["shots"][0].update(main_asset="A09")), "main asset cannot be one Full frame"),
    ("alternate of a non-background", lambda d: add(d, id="A09", shot="SH02", layer="L1 Background", asset="Gradient",
                                                    truth_tag="Text/graphics", alt_of="A02"), "must be the main L1 Background"),
    ("alternate from another shot", lambda d: add(d, id="A09", shot="SH01", layer="L1 Background", asset="Gradient",
                                                  truth_tag="Text/graphics", alt_of="A07"), "must be the main L1 Background"),
    ("three alternates", lambda d: [add(d, id=f"A1{i}", shot="SH02", layer="L1 Background", asset="Gradient",
                                         truth_tag="Text/graphics", alt_of="A07") for i in range(3)], "3 alternates (at most 2)"),
    ("alternate not a background", lambda d: add(d, id="A09", shot="SH02", layer="L3 Props and set", asset="Lifestyle props",
                                                 alt_of="A07"), "only an L1 Background can be an alternate"),
    ("brand light missing", lambda d: d["plan"].pop("brand_light"), "brand_light missing"),
    ("brand light dropped without reason", lambda d: d["plan"]["brand_light"].update(dropped=True), "dropped without a reason"),
    ("no brand light asset", lambda d: asset(d, "A08").update(asset="Highlights / reflections"), "no 'Brand-colour light' asset"),
    ("brand light from stock", lambda d: asset(d, "A08").update(route="stock as-is", search=SEARCH, probe=PROBE),
     "brand-colour light is made in the edit"),
    ("stylise in a cinematic run", lambda d: asset(d, "A01").update(route="stock + stylise"), "only in a stylised run"),
    ("exact stylised", lambda d: (stylised(d), asset(d, "A02").update(route="stock + stylise", search=SEARCH, probe=PROBE)),
     "Exact cannot use route 'stock + stylise'"),
    ("plan style differs", lambda d: d["plan"].update(style="anime-painterly"), "differs from the run setting cinematic"),
    ("music without brief", lambda d: add(d, id="A09", shot="ALL", layer="L13 Audio", asset="Music (licensed)",
                                          route="stock as-is", search={**SEARCH, "media": "music"}, probe=PROBE), "no music_brief"),
    ("energy out of order", lambda d: (add(d, id="A09", shot="ALL", layer="L13 Audio", asset="Music (licensed)", route="stock as-is",
                                           search={**SEARCH, "media": "music"}, probe=PROBE),
                                       d["plan"].update(music_brief={**MUSIC_BRIEF, "energy": MUSIC_BRIEF["energy"][::-1]})),
     "points in time order"),
    ("vocals under a voiceover", lambda d: (add(d, id="A09", shot="ALL", layer="L13 Audio", asset="Music (licensed)", route="stock as-is",
                                                search={**SEARCH, "media": "music"}, probe=PROBE),
                                            add(d, id="A10", shot="ALL", layer="L13 Audio", asset="Voice-over", truth_tag="Text/graphics"),
                                            d["plan"].update(music_brief={**MUSIC_BRIEF, "vocals": True})), "voice-free music only"),
]


@pytest.mark.parametrize("name,change,expect", CASES, ids=[c[0] for c in CASES])
def test_v11_rule_is_caught(setup, capsys, name, change, expect):
    run, data = setup
    d = copy.deepcopy(data)
    change(d)
    code, out = check(run, d, capsys)
    assert code == 1 and expect in out, out


@pytest.mark.parametrize("name,change", [
    ("stock + real pack is the product plate", lambda d: (asset(d, "A07").update(layer="L3 Props and set", asset="Lifestyle props"),
                                                          add(d, id="A09", shot="SH02", layer="L2 Product", asset="Product in use",
                                                              truth_tag="Demo", route="stock + real pack", representative=True,
                                                              kit_ref="K01", search=SEARCH, probe=PROBE))),
    ("two alternates", lambda d: [add(d, id=f"A1{i}", shot="SH02", layer="L1 Background", asset="Gradient",
                                      truth_tag="Text/graphics", alt_of="A07") for i in range(2)]),
    ("brand light dropped with a reason", lambda d: (d["plan"]["brand_light"].update(dropped=True, reason="red light fights the pack"),
                                                     asset(d, "A08").update(asset="Highlights / reflections"))),
    ("stylised run with a stylised demo", lambda d: (stylised(d), asset(d, "A01").update(truth_tag="Demo", representative=True))),
    ("music with a brief", lambda d: (add(d, id="A09", shot="ALL", layer="L13 Audio", asset="Music (licensed)", route="stock as-is",
                                          search={**SEARCH, "media": "music"}, probe=PROBE), d["plan"].update(music_brief=MUSIC_BRIEF))),
    ("light layers", lambda d: [add(d, id=f"A1{i}", shot="SH01", layer="L9 Lighting and finish", asset=n)
                                for i, n in enumerate(("Light / sun", "Time of day", "Atmosphere"))]),
    ("old run without a style setting", lambda d: (d["state"]["settings"].pop("style"), d["plan"].pop("style"))),
], ids=lambda x: x if isinstance(x, str) else "")
def test_v11_allowed(setup, capsys, name, change):
    run, data = setup
    d = copy.deepcopy(data)
    change(d)
    code, out = check(run, d, capsys)
    assert code == 0, out


# ---- script lines per shot ------------------------------------------------------------------------------------------

def test_shot_lines_by_overlap():
    plan = {"shots": [{"id": "SH01", "start_s": 0, "end_s": 3}, {"id": "SH02", "start_s": 3, "end_s": 8}]}
    concept = {"script": [{"start_s": 0, "end_s": 4, "voiceover": "Can you hear me?", "on_screen_text": "Hello?"},
                          {"start_s": 4, "end_s": 8, "voiceover": "Loud and clear."}]}
    got = lines.shot_lines(plan, concept)
    assert got["SH01"] == {"voiceover": "Can you hear me?", "on_screen": "Hello?"}
    assert got["SH02"]["voiceover"] == "Can you hear me? / Loud and clear."
    assert lines.text(got["SH01"]) == 'VO: "Can you hear me?" · On screen: "Hello?"'
    assert lines.text({"voiceover": "", "on_screen": ""}) == ""


# ---- storyboard prompts follow the style ----------------------------------------------------------------------------

def test_storyboard_prompt_follows_style():
    pre, neg = storyboard.style_prompt({})  # Cinematic: film-still frames, not marker sketches (12 Dec)
    assert "cinematic still" in pre and "marker" not in pre and "cartoon" in neg and "watermark" in neg
    pre, neg = storyboard.style_prompt({"style": "anime-handdrawn"})
    assert "anime style" in pre and "marker" not in pre
    assert "photorealistic" in neg and "watermark" in neg and "colour" not in neg.split(", ")


def test_every_style_is_complete():
    styles = json.loads((ROOT / "knowledge/styles.json").read_text(encoding="utf-8"))
    need = {"id", "name", "stylise", "look", "colour_contrast", "lighting", "clothes", "backgrounds", "camera",
            "prompt_keywords", "avoid_keywords", "convertible_stock", "poor_stock"}
    assert styles["default"] == "cinematic"
    for s in styles["styles"]:
        assert need <= set(s), s["id"]
        assert not any(w in " ".join(s["prompt_keywords"]).lower() for w in ("ghibli", "pixar", "disney")), s["id"]


# ---- music check ----------------------------------------------------------------------------------------------------

def track(bpm=104, secs=24, lift=False, chords=2, seed=0):
    rng = np.random.default_rng(seed)
    sr, y = music_check.SR, np.zeros(int(secs * music_check.SR), dtype=np.float32)
    seg = np.arange(int(0.15 * sr))
    for i, b in enumerate(np.arange(0, secs - 0.2, 60 / bpm)):
        f = [261.6, 329.6, 392, 523.3][(i // 4) % chords] if chords else rng.uniform(200, 800)
        n = int(b * sr)
        y[n:n + len(seg)] += (np.sin(2 * np.pi * f * seg / sr) * np.exp(-seg / sr * 20)).astype(np.float32)
    if lift:
        y[int(len(y) * 0.75):] *= 2.0
    return y


BRIEF = {"bpm": [96, 112], "energy": [{"at_s": 0, "level": "low"}, {"at_s": 16, "level": "high"}]}


@pytest.mark.parametrize("y,verdict,word", [
    (track(lift=True, secs=20), "keep", None),
    (track(secs=30), "keep with note", "add the lift"),
    (track(bpm=120, secs=20, lift=True), "keep with note", "time-stretch"),
    (track(secs=10), "keep with note", "loop to 20 s"),
    (track(bpm=140, secs=30, lift=True), "reject", "more than 15%"),
    (track(secs=10, chords=0), "reject", "no clean loop point"),
], ids=["fits", "flat", "a little fast", "short but loops", "far too fast", "short no loop"])
def test_music_verdicts(y, verdict, word):
    pytest.importorskip("librosa")
    m = music_check.measure(y, 20)
    m.update(music_check.verdict(m, BRIEF, 20))
    assert m["verdict"] == verdict, m
    if word:
        assert any(word in x for x in m["fixes"] + m["reasons"]), m


def test_half_time_counts_as_in_range():
    bpm, dist = music_check.nearest_bpm(208, 96, 112)
    assert bpm == 104 and dist(bpm) == 0


def test_no_lift_asked_no_lift_note():
    m = {"bpm": 104.0, "duration_s": 30, "loops": True, "lift_ratio": 1.0}
    v = music_check.verdict(m, {"bpm": [96, 112], "energy": [{"at_s": 0, "level": "mid"}]}, 20)
    assert v["verdict"] == "keep" and not v["fixes"]


# ---- Part 2 gates: convertibility and the music verdict -------------------------------------------------------------

def scored_run(tmp_path, route="stock + stylise", music=False):
    """The smallest run score.py's judge/entry read: plan, rights, candidates, scores with one top clip."""
    run = tmp_path / "r"
    (run / "sources" / "candidates").mkdir(parents=True)
    a = {"id": "A01", "shot": "SH01", "layer": "L13 Audio" if music else "Full frame (L1–L9)",
         "asset": "Music (licensed)" if music else "Full frame", "route": route, "description": "d",
         "search": {"media": "music" if music else "video"}}
    (run / "plan.json").write_text(json.dumps({"style": "anime-handdrawn", "length_s": 20, "shots": [], "assets": [a]}))
    lic = {"name": "Pixabay Content License", "url": "u", "ads_ok": True, "credit": "optional", "group": "A"}
    c = {"key": "pixabay:1", "source": "pixabay", "source_id": "1", "media_type": "audio" if music else "video",
         "page_url": "https://pixabay.com/1", "creator": "c", "licence": lic, "download_url": "https://x/1"}
    (run / "sources/candidates/A01.json").write_text(json.dumps({"candidates": [c]}))
    (run / "rights.json").write_text(json.dumps({"assets": {"A01": {"pixabay:1": {"verdict": "pass", "reasons": [],
                                                                                  "licence": lic, "credit_line": ""}}}}))
    (run / "sources/scores.json").write_text(json.dumps({"A01": {"top": [{"key": "pixabay:1", "frames": [], "flags": {}}],
                                                                  "ranked": [{"key": "pixabay:1", "clip": 0.3}]}}))
    return run


def test_stylised_asset_needs_convertibility(tmp_path):
    run = scored_run(tmp_path)
    with pytest.raises(SystemExit, match="--convert"):
        score.judge(run, "A01", "pixabay:1", "ok", 4, "clean", None)
    score.judge(run, "A01", "pixabay:1", "ok", 4, "busy crowd", None, "poor")
    with pytest.raises(SystemExit, match="converts poor"):
        score.entry(run, "A01", "pixabay:1")
    score.judge(run, "A01", "pixabay:1", "ok", 4, "one man, plain wall", None, "good")
    assert score.entry(run, "A01", "pixabay:1")["convert"] == "good"


def test_music_needs_a_passing_check(tmp_path):
    run = scored_run(tmp_path, route="stock as-is", music=True)
    score.judge(run, "A01", "pixabay:1", "ok", 4, "right mood", None)
    with pytest.raises(SystemExit, match="music check not run"):
        score.entry(run, "A01", "pixabay:1")
    s = json.loads((run / "sources/scores.json").read_text(encoding="utf-8"))
    s["A01"]["top"][0]["music"] = {"bpm": 104, "duration_s": 30, "verdict": "keep with note", "fixes": ["add the lift at 16 s"]}
    (run / "sources/scores.json").write_text(json.dumps(s))
    e = score.entry(run, "A01", "pixabay:1")
    assert e["music"]["verdict"] == "keep with note" and e["music"]["fixes"] == ["add the lift at 16 s"]


def test_content_id_track_is_never_the_pick(tmp_path):
    run = scored_run(tmp_path, route="stock as-is", music=True)
    c = json.loads((run / "sources/candidates/A01.json").read_text(encoding="utf-8"))
    c["candidates"][0]["note"] = "Content ID Registered on Pixabay"
    c["candidates"].append({**c["candidates"][0], "key": "pixabay:2", "source_id": "2", "note": ""})
    (run / "sources/candidates/A01.json").write_text(json.dumps(c))
    with pytest.raises(SystemExit, match="Content ID Registered"):
        score.pick(run, "A01", "pixabay:1", None, "only track", "fits")
    assert score.content_id(run, "A01", "pixabay:1") and not score.content_id(run, "A01", "pixabay:2")
