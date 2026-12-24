"""Part 3 step 7: variants (tools/variants.py). Cut lists, layouts and sound cuts are checked as numbers; one small run is
built for real (ffmpeg clips, tones) up to the HyperFrames projects. Rendering itself is compose.py's (test_p3_compose)."""
import json, os, shutil, subprocess, sys, time

import numpy as np
import pytest
import soundfile as sf
from PIL import Image

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import audio, compose, qc, render_delivery, treat, validate  # noqa: E402
try:
    import variants  # noqa: E402
except ImportError:  # before step 7 is built
    variants = None

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
SR = 48000


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


def line(n, text, start, end):
    """A voiced line with its words spread evenly over it."""
    ws = text.split()
    d = (end - start) / len(ws)
    return {"line": n, "text": text, "start": start, "end": end, "file": f"audio/voice/L{n:02d}.wav",
            "words": [{"w": w, "start": round(start + i * d, 3), "end": round(start + (i + 1) * d, 3)} for i, w in enumerate(ws)]}


# the boAt master's beats and line times
SHOTS = [("SH01", "SH1 Hook", 0, 2.5), ("SH02", "SH2 Context / problem", 2.5, 5.5), ("SH03", "SH3 Product reveal", 5.5, 7.0),
         ("SH04", "SH3 Product reveal", 7.0, 8.5), ("SH05", "SH4 Demo / benefit", 8.5, 13.0), ("SH06", "SH5 Proof", 13.0, 16.0),
         ("SH07", "SH7 CTA / end card", 16.0, 20.0)]
LINES = [line(1, "Important call. Peak commute noise.", 0.005, 2.395), line(2, "Every call becomes a shouting match.", 2.65, 4.937),
         line(3, "Not with the Prime 800D.", 5.512, 8.388), line(4, "Four mics keep calls clear in any noise.", 8.502, 12.898),
         line(5, "From India's number one brand.", 13.15, 15.727), line(6, "From fifteen ninety-nine. Shop now on example.com.", 16.007, 19.893)]
PLAN = {"master_format": "9:16", "length_s": 20, "shots": [{"id": i, "beat": b, "start_s": s, "end_s": e} for i, b, s, e in SHOTS]}
TIMES = {i: (s, e) for i, _, s, e in SHOTS}


def cut(target, lines=LINES):
    return variants.retime(variants.cutdown(variants.units_of(PLAN, TIMES, lines), target))


@pytest.mark.parametrize("target", [15, 10, 8, 6])
def test_cutdown_is_exact_and_ends_on_two_seconds_of_cta(target):
    shots, voice = cut(target)
    assert shots[0]["start"] == 0 and shots[-1]["end"] == target
    assert all(abs(a["end"] - b["start"]) < 1e-9 for a, b in zip(shots, shots[1:]))
    assert shots[-1]["id"] == "SH07" and shots[-1]["end"] - shots[-1]["start"] >= 2.0
    assert [s["id"] for s in shots] == sorted(s["id"] for s in shots) and {"SH01", "SH03"} <= {s["id"] for s in shots}
    assert all(s["end"] - s["start"] >= 1.0 for s in shots)
    for s in shots:  # whole frames
        assert abs(s["start"] * 30 - round(s["start"] * 30)) < 1e-6


@pytest.mark.parametrize("target", [15, 10, 8, 6])
def test_voiced_lines_stay_whole_inside_their_beat(target):
    shots, voice = cut(target)
    beat = {i: b for i, b, _, _ in SHOTS}
    for x in voice:
        l = x["line"]
        start, end = x["start"], x["start"] + l["end"] - l.get("from", l["start"])
        src = next(i for i, _, a, b in SHOTS if a - 0.05 <= l["start"] < b)
        own = [s for s in shots if beat[s["id"]] == beat[src]]
        assert own[0]["start"] <= start + 1e-6 and end <= own[-1]["end"] - 0.1 + 1e-3, l["text"]


def test_fifteen_seconds_keeps_hook_product_proof_and_cta():
    shots, voice = cut(15)
    assert [s["id"] for s in shots] == ["SH01", "SH02", "SH03", "SH04", "SH06", "SH07"]  # the 4.5 s demo does not fit
    assert [x["line"]["line"] for x in voice] == [1, 2, 3, 5, 6]


def test_six_seconds_keeps_the_hook_line_and_drops_shots_under_a_second():
    shots, voice = cut(6)
    assert [s["id"] for s in shots] == ["SH01", "SH03", "SH07"] and [x["line"]["line"] for x in voice] == [1]


def test_the_cta_keeps_its_last_sentence_when_the_whole_line_does_not_fit():
    lines = LINES[:-1] + [line(6, "From fifteen ninety-nine. Shop now.", 16.0, 19.9)]
    lines[-1]["words"][3:] = [{"w": "Shop", "start": 18.4, "end": 19.0}, {"w": "now.", "start": 19.0, "end": 19.9}]
    _, voice = cut(6, lines)
    last = voice[-1]["line"]
    assert last["text"] == "Shop now." and [w["w"] for w in last["words"]] == ["Shop", "now."] and 18.3 < last["from"] <= 18.4
    assert variants.last_sentence(LINES[1]) is None


def test_too_short_or_without_a_cta_is_refused():
    with pytest.raises(SystemExit, match="too short"):
        cut(4)
    units = [u for u in variants.units_of(PLAN, TIMES, LINES) if u["kind"] != "cta"]
    with pytest.raises(SystemExit, match="no CTA beat"):
        variants.cutdown(units, 15)


@pytest.mark.parametrize("size", ["1:1", "16:9"])
def test_relayout_keeps_every_master_box_inside_the_new_safe_zone(size):
    top, bottom, left, right = compose.SAFE["9:16"]
    edges = [left, top, 1080 - left - right, 1920 - top - bottom]
    recipe = {"assets": {"A": {"box": edges, "v": {"size": 36}}, "B": {"box": [139, 301, 201, 77]}, "C": {"box": "full"}},
              "groups": [{"template": "proof-card", "assets": ["D"], "box": edges}], "extra": {"SH01": [{"text": "x", "box": [500, 600, 170, 54]}]}}
    out = variants.relayout(recipe, "9:16", size, {})
    W, H = compose.SIZES[size]
    t, b, l, r = compose.SAFE[size]
    for x, y, w, h in (out["assets"]["A"]["box"], out["assets"]["B"]["box"], out["groups"][0]["box"], out["extra"]["SH01"][0]["box"]):
        assert x >= l and y >= t and x + w <= W - r and y + h <= H - b
    assert out["assets"]["C"]["box"] == "full" and out["assets"]["A"]["v"]["size"] >= compose.MIN_TEXT_PX
    assert recipe["assets"]["A"]["box"] == edges  # the master's recipe is not touched


def test_recipe_overrides_win_and_keep_the_rest():
    recipe = {"assets": {"A": {"box": [65, 300, 400, 100], "in": 0.2, "v": {"style": "pill"}}},
              "groups": [{"template": "proof-card", "assets": ["D"], "box": [65, 300, 400, 100]}]}
    out = variants.relayout(recipe, "9:16", "16:9", {"assets": {"A": {"box": [96, 60, 700, 90], "v": {"align": "left"}}}, "groups": [{"box": [96, 200, 800, 400]}]})
    assert out["assets"]["A"] == {"box": [96, 60, 700, 90], "in": 0.2, "v": {"style": "pill", "align": "left"}}
    assert out["groups"] == [{"template": "proof-card", "assets": ["D"], "box": [96, 200, 800, 400]}]


@pytest.mark.parametrize("src,box,size,want", [
    ((1920, 1080), [1150, 0, 770, 1080], "16:9", [0, 0, 1920, 1080]),   # grows to the whole frame
    ((1920, 1080), [1150, 0, 770, 1080], "1:1", [840, 0, 1080, 1080]),  # grows round the box, stays in the source
    ((2160, 3840), None, "16:9", [0, 1312, 2160, 1214]),                # no box: centre crop as before
])
def test_a_master_crop_grows_to_the_new_shape(src, box, size, want):
    got, _ = treat.fit_box(*src, box, size, grow=True)
    assert all(abs(a - b) <= 2 for a, b in zip(got, want)), got
    assert treat.fit_box(1920, 1080, [1150, 0, 770, 1080], "9:16")[0] == [1231, 0, 608, 1080]  # the master's rule is unchanged


def test_music_is_cut_on_the_beat_and_keeps_its_ending():
    beats = [round(0.25 + 0.5 * i, 3) for i in range(39)]
    y = np.zeros((20 * SR, 2), np.float32)
    for b in beats:  # a click on every beat; the ending is loud
        y[int(b * SR):int(b * SR) + 400] = 0.3 if b < 16 else 0.9
    out = variants.cut_music(y, beats, 15 * SR, 11.0, SR)
    assert out.shape == (15 * SR, 2)
    clicks = [i / SR for i in range(0, 15 * SR, 48) if abs(out[i, 0]) > 0.2 and (i < 960 or np.max(np.abs(out[i - 960:i, 0])) < 0.2)]
    gaps = np.diff(clicks)
    assert np.allclose(gaps, 0.5, atol=0.01), gaps  # no beat lost or doubled at the join
    assert np.max(np.abs(out[11 * SR:14 * SR])) > 0.8 and np.max(np.abs(out[:10 * SR])) < 0.4  # the lift is on the end card


def test_sound_effects_follow_the_picture():
    y = np.repeat(np.arange(20 * SR, dtype=np.float32)[:, None] / (20 * SR), 2, axis=1)
    out = variants.follow_picture(y, [{"start": 0, "end": 1, "was": (0, 2)}, {"start": 1, "end": 2, "was": (10, 12)}], 2 * SR, SR)
    assert abs(out[int(0.5 * SR), 0] - 0.5 / 20) < 1e-3 and abs(out[int(1.5 * SR), 0] - 10.5 / 20) < 1e-3


# ---- a small run, built for real --------------------------------------------------------------------------------------

def A(aid, shot, layer, route, desc=""):
    return {"id": aid, "shot": shot, "layer": layer, "route": route, "description": desc, "truth_tag": "Mood", "asset": "x"}


@pytest.fixture
def run(tmp_path):
    r = tmp_path / "run"
    (r / "assets/originals").mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=4", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", str(r / "assets/originals/A01.mp4")], check=True)
    (r / "kit").mkdir()
    Image.new("RGBA", (300, 300), (20, 20, 20, 255)).save(r / "kit/K01.png")
    shots = [("SH01", "SH1 Hook", 0, 3), ("SH02", "SH2 Context / problem", 3, 6), ("SH03", "SH3 Product reveal", 6, 9), ("SH04", "SH7 CTA / end card", 9, 12)]
    wj(r / "plan.json", {"master_format": "9:16", "length_s": 12,
                         "shots": [{"id": i, "beat": b, "start_s": s, "end_s": e, "main_asset": m} for (i, b, s, e), m in zip(shots, ("A01", "A01", "A04", "A04"))],
                         "assets": [A("A01", "SH01", "Full frame (L1–L9)", "stock as-is"), A("A02", "SH01", "L5 On-creative text", "made in edit", "'Loud commute. Lost call.'"),
                                    A("A03", "SH02", "L1 Background", "made in edit", "Charcoal #1A2024"), A("A04", "SH03", "L2 Product", "brand kit"),
                                    A("A05", "SH04", "L1 Background", "made in edit", "Charcoal #1A2024"), A("A06", "SH04", "L8 CTA", "made in edit", "'Shop now' button")]})
    wj(r / "sources.json", {"assets": {"A01": {"status": "picked", "pick": {"file": "assets/originals/A01.mp4", "media": "video"}},
                                       "A04": {"status": "picked", "pick": {"file": "kit/K01.png", "media": "photo"}}}})
    wj(r / "edit_recipe.json", {"assets": {"A02": {"box": [65, 300, 823, 200]}, "A04": {"box": [140, 480, 675, 640]}, "A06": {"box": [140, 1060, 640, 120], "in": 1.0}}})
    wj(r / "concept.json", {"chosen_hook": "H1", "hooks": [{"id": "H1", "on_screen": "Loud commute. Lost call.", "visual": "v"},
                                                         {"id": "H2", "on_screen": "Shouting on calls?", "spoken": "Shouting on your calls?", "visual": "v"}],
                            "script": [{"start_s": 0, "end_s": 3, "voiceover": "Loud commute. Lost call."}, {"start_s": 9, "end_s": 12, "voiceover": "Shop now."}]})
    wj(r / "brief.json", {"brand": "Garam", "product": "Bottle"})
    wj(r / "state.json", {"idea_number": 1, "settings": {"voice_language": "English"}})

    def tone(rel, s, f):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        sf.write(r / rel, 0.3 * np.sin(2 * np.pi * f * np.arange(int(s * SR)) / SR).astype(np.float32), SR)
    lines = [line(1, "Loud commute. Lost call.", 0.2, 2.2), line(2, "Shop now.", 9.2, 10.4)]
    tone("audio/voice/L01.wav", 2.0, 300); tone("audio/voice/L02.wav", 1.2, 300); tone("audio/music.wav", 12, 110); tone("audio/sfx_A09.wav", 12, 900)
    v = np.zeros(12 * SR, np.float32)
    for l in lines:
        y, _ = sf.read(r / l["file"], dtype="float32")
        v[int(l["start"] * SR):int(l["start"] * SR) + len(y)] = y
    sf.write(r / "audio/voice.wav", v, SR)
    wj(r / "words.json", [{k: l[k] for k in ("line", "text", "start", "end", "words")} for l in lines])
    wj(r / "audio.json", {"voice": {"engine": "indic-parler", "settings": {"pace": "fast-paced"}, "file": "audio/voice.wav", "lines": [{"text": l["text"], "file": l["file"]} for l in lines]},
                          "music": {"asset": "A08", "file": "audio/music.wav", "beats": [round(0.5 * i, 3) for i in range(24)]},
                          "sfx": [{"asset": "A09", "file": "audio/sfx_A09.wav"}]})
    audio.mix(r)
    treat.main(r)
    compose.build(r)
    wj(r / "variants_recipe.json", {"cutdowns": [8]})
    return r


def layers(e):
    return {l["asset"]: l for s in e["shots"] for l in s["layers"]}


def test_builds_sizes_and_cutdowns_without_touching_the_master(run):
    before = {f: (run / f).read_bytes() for f in ("edit.json", "treat.json", "audio.json", "words.json", "audio/mix.wav", "compose/index.html")}
    rec = variants.cmd_build(run)
    assert {f: (run / f).read_bytes() for f in before} == before
    got = {i["tag"]: i for i in rec["items"]}
    assert list(got) == ["1x1_12s", "16x9_12s", "9x16_8s", "9x16_12s_hookB"]
    assert got["9x16_12s_hookB"]["status"] == "skipped" and "hook_b.fits" in got["9x16_12s_hookB"]["why"]
    for tag in ("1x1_12s", "16x9_12s", "9x16_8s"):
        e = rj(run / f"edit_{tag}.json")
        assert validate.schema_errors(e, "edit") == [] and (run / "compose_variants" / tag / "index.html").exists()
        assert e["size"] == got[tag]["size"] and e["length_s"] == got[tag]["length_s"]
    sq, wide, short = (layers(rj(run / f"edit_{t}.json")) for t in ("1x1_12s", "16x9_12s", "9x16_8s"))
    assert sq["A01"]["file"] == "assets/treated/A01_1x1.mp4" and sq["A04"]["file"] == "assets/treated/A04_9x16.png"
    assert treat.video_info(run / wide["A01"]["file"])[:2] == (1920, 1080)
    end = rj(run / "edit_9x16_8s.json")["shots"][-1]
    assert end["end"] - (end["start"] + short["A06"]["in"]) >= 2.0
    y, sr = sf.read(run / "audio/variants/9x16_8s_mix.wav")
    assert len(y) == 8 * sr and abs(got["9x16_8s"]["mix"]["lufs"] + 16) <= 1 and got["9x16_8s"]["mix"]["true_peak_db"] <= -1
    assert got["9x16_8s"]["file"] == "renders/variants/Garam_idea1_9x16_8s.mp4"


def test_only_rebuilds_one_and_keeps_the_others(run):
    first = variants.cmd_build(run)
    rec = variants.cmd_build(run, {"9x16_8s"})
    assert [i["tag"] for i in rec["items"]] == [i["tag"] for i in first["items"]]
    with pytest.raises(SystemExit, match="no variant"):
        variants.cmd_build(run, {"4x5_12s"})


def test_a_clip_that_cannot_fill_the_size_is_letterboxed_and_logged(run):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=4", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", str(run / "assets/originals/A01.mp4")], check=True)
    treat.main(run)  # the master may use it: 2x is allowed
    compose.build(run)
    rec = {i["tag"]: i for i in variants.cmd_build(run)["items"]}
    assert rec["16x9_12s"]["letterboxed"] == ["A01"] and rec["1x1_12s"]["letterboxed"] == []
    item = next(i for i in rj(run / "treat_16x9.json")["items"] if i["asset"] == "A01")
    assert "letterboxed" in item["notes"][0] and treat.video_info(run / item["out"])[:2] == (1920, 1080)


@pytest.mark.parametrize("rec,why", [
    ({"hook": "H2"}, "set hook_b.fits"),
    ({"hook": "H2", "fits": True}, "needs a why"),
    ({"hook": "H2", "fits": False, "why": "it needs an office"}, "needs a new opening shot: it needs an office"),
    ({"hook": "H9", "fits": True, "why": "x"}, "no other hook"),
])
def test_hook_b_is_not_made_unless_its_picture_fits(run, rec, why):
    wj(run / "variants_recipe.json", {"cutdowns": [], "hook_b": rec})
    last = variants.cmd_build(run)["items"][-1]
    assert last["status"] == "skipped" and why in last["why"]
    assert not (run / "edit_9x16_12s_hookB.json").exists()


def test_hook_b_changes_only_the_headline_and_the_first_line(run, monkeypatch):
    asked = []

    def read(r, lines, rec, lang, work):
        asked.append((lines[0], rec))
        y = 0.3 * np.sin(2 * np.pi * 500 * np.arange(int(1.5 * SR)) / SR).astype(np.float32)
        l = {**line(1, lines[0]["text"], 0.15, 1.65), "say": lines[0]["say"], "wps": 2.0, "tempo": 1.0, "y": y}
        return {"engine": "indic-parler"}, {"speaker": "Thoma"}, [l], []
    monkeypatch.setattr(audio, "read", read)
    wj(run / "variants_recipe.json", {"cutdowns": [], "hook_b": {"hook": "H2", "fits": True, "why": "same call, same commute"}})
    rec = variants.cmd_build(run)["items"][-1]
    assert rec["status"] == "built" and rec["text"] == "Shouting on calls?" and asked[0][0]["text"] == "Shouting on your calls?"
    assert asked[0][1]["pace"] == "fast-paced"  # the read that worked for the master
    a, b = layers(rj(run / "edit.json")), layers(rj(run / "edit_9x16_12s_hookB.json"))
    assert b["A02"]["text"] == "Shouting on calls?"
    assert {k: v for k, v in a.items() if k != "A02"} == {k: v for k, v in b.items() if k != "A02"}
    assert rj(run / "concept.json")["chosen_hook"] == "H1"
    variants.cmd_build(run)
    assert len(asked) == 1  # the same words are not read again


def test_validate_variants_step(run):
    p = rj(run / "plan.json")
    assert validate.variants_status(p, run)[1] == ["variants.json (run tools/variants.py build)"]
    items = variants.cmd_build(run)["items"]
    errs, todo = validate.variants_status(p, run)
    assert errs == [] and len(todo) == 3 and all("variants.py render" in t for t in todo)
    for i in items[:3]:
        (run / i["file"]).parent.mkdir(parents=True, exist_ok=True)
        (run / i["file"]).write_bytes(b"x")
    assert all("not measured" in t for t in validate.variants_status(p, run)[1])
    wj(run / "qc/qc.json", {"renders": [{"file": i["file"], "ok": i["tag"] != "9x16_8s"} for i in items[:3]]})
    assert validate.variants_status(p, run) == (["9x16_8s: a measured check fails (see qc/qc.json)"], [])
    later = time.time() + 5
    os.utime(run / "edit.json", (later, later))
    assert "older than the master" in validate.variants_status(p, run)[0][0]


def test_qc_measures_a_variant_against_its_own_cut_list(run):
    variants.cmd_build(run, {"1x1_12s"})

    def video(rel, w, h):
        (run / rel).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=30:d=12", "-i", str(run / "audio/mix.wav"), "-c:v", "libx264",
                        "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", "12", str(run / rel)], check=True)
    video("renders/master/Garam_idea1_9x16_12s.mp4", 1080, 1920)
    video("renders/variants/Garam_idea1_1x1_12s.mp4", 1080, 1080)
    r = {x["kind"]: x for x in qc.measure(run)["renders"]}
    assert next(c for c in r["variant"]["checks"] if c["id"] == "safe_zone")["ok"]
    assert (run / "delivery/contact_sheet_1x1_12s.jpg").exists() and (run / "qc/frames/1x1_12s/SH01_1.jpg").exists()
    (run / "edit_1x1_12s.json").unlink()
    with pytest.raises(SystemExit, match="edit_1x1_12s.json is missing"):
        qc.measure(run)


def test_credits_say_the_voice_is_synthetic(run):
    text = render_delivery.credits(run, {}, {}, rj(run / "audio.json"), {})
    assert "synthetic voice made with Indic Parler-TTS" in text
    assert "synthetic voice" not in render_delivery.credits(run, {}, {}, {}, {})


def test_the_real_pack_moves_with_its_clip_in_every_version():
    rec = {"assets": {"A08": {"box": "full", "pack": {"box": [300, 600, 400, 500], "in": 2.0, "out": 4.0}}}}
    out = variants.relayout(rec, "9:16", "1:1", {})
    x, y, w, h = out["assets"]["A08"]["pack"]["box"]
    t, b, l, r = compose.SAFE["1:1"]
    assert w < 400 and h < 500 and x >= l and y >= t and x + w <= 1080 - r and y + h <= 1080 - b
    plan = {"assets": [{"id": "A08", "shot": "SH04", "layer": "L2 Product"}]}
    short = variants.retimed_recipe(rec, plan, [{"id": "SH04", "start": 0, "end": 2, "was": (8, 12)}])
    assert short["assets"]["A08"]["pack"]["in"] == 1.0 and short["assets"]["A08"]["pack"]["out"] == 2.0
