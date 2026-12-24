"""Part 3 step 5: final-review (tools/qc.py, tools/render_delivery.py). Every measured check passes on a clean
render and fails on one made wrong on purpose (small 6 s renders made by ffmpeg in the test)."""
import json, os, shutil, subprocess, sys, time

import pytest

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402
try:
    import qc, render_delivery  # noqa: E402
except ImportError:  # before step 5 is built
    qc = render_delivery = None

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
W, H, L = 1080, 1920, 6.0


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


def make_video(path, seconds=L, black_at=None, still=False, loud=-16.0, fps=30):
    """Moving test pattern (or a still frame) with a 1 kHz sine (ffmpeg's is about -21 LUFS, +5.1 dB = -16) at `loud` LUFS; black_at=(a, b) paints those seconds black."""
    path.parent.mkdir(parents=True, exist_ok=True)
    src = f"color=c=0x334455:s={W}x{H}:r={fps}:d={seconds}" if still else f"testsrc2=s={W}x{H}:r={fps}:d={seconds}"
    vf = [f"drawbox=x=0:y=0:w={W}:h={H}:color=black:t=fill:enable='between(t,{black_at[0]},{black_at[1]})'"] if black_at else []
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", f"sine=f=1000:sample_rate=48000:d={seconds}",
           "-filter:a", f"volume={5.1 + loud + 16:.2f}dB", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest"]
    if vf:
        cmd += ["-vf", ",".join(vf)]
    subprocess.run(cmd + [str(path)], check=True)
    return path


def layer(asset, box, start=0.0, end=3.0, **kw):
    return {"asset": asset, "template": kw.pop("template", "media"), "box": box, "z": 30, "in": start, "out": end, **kw}


@pytest.fixture
def run(tmp_path):
    r = tmp_path / "run"
    wj(r / "plan.json", {"length_s": L, "master_format": "9:16",
                         "shots": [{"id": "SH01", "start_s": 0, "end_s": 3, "main_asset": "A01", "beat": "Hook"},
                                   {"id": "SH02", "start_s": 3, "end_s": 6, "main_asset": "A03", "beat": "CTA"}],
                         "assets": [{"id": "A01", "shot": "SH01", "layer": "Full frame (L1–L9)", "route": "stock as-is", "asset": "Commuter"},
                                    {"id": "A02", "shot": "SH01", "layer": "L5 On-creative text", "route": "made in edit", "asset": "Headline"},
                                    {"id": "A03", "shot": "SH02", "layer": "L2 Product", "route": "brand kit", "asset": "Packshot"},
                                    {"id": "A04", "shot": "SH02", "layer": "L8 CTA", "route": "made in edit", "asset": "CTA"}]})
    wj(r / "edit.json", {"size": "9:16", "fps": 30, "length_s": L, "safe": {"top": 288, "bottom": 672, "left": 65, "right": 192},
                         "brand": {}, "audio": "audio/mix.wav", "moved_cuts": [], "at": "x",
                         "shots": [{"id": "SH01", "start": 0, "end": 3, "layers": [layer("A01", [0, 0, W, H]), layer("A02", [65, 300, 823, 200], text="Hi", size_px=64)]},
                                   {"id": "SH02", "start": 3, "end": 6, "layers": [layer("A03", [140, 480, 675, 640], kit=True), layer("A04", [140, 1060, 640, 120], 0.5, 3.0, text="Shop now", size_px=52)]}]})
    wj(r / "brief.json", {"brand": "boAt", "product": "Airdopes"})
    wj(r / "sources.json", {"assets": {"A01": {"status": "picked", "pick": {"key": "pexels:1", "source": "pexels", "page_url": "https://p/1", "creator": "Asha",
                                                                         "licence": {"name": "Pexels License"}, "group": "A", "credit_line": ""}}}})
    wj(r / "treat.json", {"items": [{"asset": "A01", "use": "pick", "source": "assets/originals/a.mp4", "out": "assets/treated/A01_9x16.mp4"}]})
    make_video(r / "renders/master/boAt_idea1_9x16_6s.mp4")
    return r


def checks(r):
    return {c["id"]: c for c in rj(r / "qc/qc.json")["renders"][0]["checks"]}


def test_clean_render_passes_every_check(run):
    qc.measure(run)
    cs = checks(run)
    assert all(c["ok"] for c in cs.values()), {k: v for k, v in cs.items() if not v["ok"]}
    assert set(cs) == {"duration", "fps", "loudness", "true_peak", "black_frames", "frozen", "safe_zone", "pack_size", "cta", "synthetic_tags", "split"}
    assert rj(run / "qc/qc.json")["split"] == {"stock": 3.0, "brand kit": 3.0}
    assert len(list((run / "qc/frames").glob("*.jpg"))) == 8 and (run / "delivery/contact_sheet.jpg").exists()


@pytest.mark.parametrize("make,fails", [
    (dict(seconds=5.5), "duration"),
    (dict(fps=25), "fps"),
    (dict(loud=-10.0), "loudness"),
    (dict(black_at=(1.0, 1.5)), "black_frames"),
    (dict(still=True), "frozen"),
])
def test_render_made_wrong_fails_its_check(run, make, fails):
    make_video(run / "renders/master/boAt_idea1_9x16_6s.mp4", **make)
    qc.measure(run)
    assert checks(run)[fails]["ok"] is False
    assert len(list((run / "qc/frames").glob("*.jpg"))) == 8  # frames are still saved, even from a short render


@pytest.mark.parametrize("change,fails", [
    (lambda e: e["shots"][0]["layers"][1].update(box=[0, 100, 900, 200]), "safe_zone"),
    (lambda e: e["shots"][1]["layers"][0].update(box=[140, 480, 675, 150]), "pack_size"),
    (lambda e: e["shots"][1]["layers"][1].update({"in": 1.5}), "cta"),
    (lambda e: e["shots"][1]["layers"][1].update(out=2.0), "cta"),
])
def test_cut_list_problems_fail_their_check(run, change, fails):
    e = rj(run / "edit.json")
    change(e)
    wj(run / "edit.json", e)
    qc.measure(run)
    assert checks(run)[fails]["ok"] is False


def test_end_card_may_hold_still(run):
    e = rj(run / "edit.json")
    e["shots"] = [{"id": "SH01", "start": 0, "end": 2, "layers": e["shots"][0]["layers"]}, {"id": "SH02", "start": 2, "end": 6, "layers": e["shots"][1]["layers"]}]
    for l in e["shots"][1]["layers"]:
        l["out"] = 4.0
    wj(run / "edit.json", e)
    plan = rj(run / "plan.json")
    plan["shots"][0]["end_s"], plan["shots"][1]["start_s"] = 2, 2
    wj(run / "plan.json", plan)
    v = run / "renders/master/boAt_idea1_9x16_6s.mp4"
    a, b = run / "a.mp4", run / "b.mp4"
    make_video(a, seconds=2)
    make_video(b, seconds=4, still=True)
    (run / "l.txt").write_text(f"file '{a}'\nfile '{b}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(run / "l.txt"), "-c", "copy", str(v)], check=True)
    qc.measure(run)
    assert checks(run)["frozen"]["ok"] is True


def test_untagged_ai_fails_and_ai_counts_as_ai(run):
    wj(run / "generated.json", {"items": [{"asset": "A01", "model": "Wan 2.2 TI2V-5B", "synthetic": False}]})
    p = rj(run / "plan.json"); p["assets"][0]["route"] = "AI from reference"; wj(run / "plan.json", p)
    qc.measure(run)
    assert checks(run)["synthetic_tags"]["ok"] is False and rj(run / "qc/qc.json")["split"]["AI"] == 3.0


def test_stand_in_for_ai_counts_as_made_in_edit(run):
    p = rj(run / "plan.json"); p["assets"][0]["route"] = "AI from reference"; wj(run / "plan.json", p)
    qc.measure(run)
    assert rj(run / "qc/qc.json")["split"] == {"made in edit": 3.0, "brand kit": 3.0}


def test_review_rules(run):
    qc.measure(run)
    with pytest.raises(SystemExit, match="note"):
        qc.review(run, "changes", [])
    qc.review(run, "changes", [("SH02", "bigger packshot")])
    assert rj(run / "qc/qc.json")["review"]["notes"] == [{"shot": "SH02", "note": "bigger packshot"}]
    make_video(run / "renders/master/boAt_idea1_9x16_6s.mp4", loud=-10.0)
    qc.measure(run)  # a new measure keeps the earlier review until the Supervisor gives a new one
    assert rj(run / "qc/qc.json")["review"]["verdict"] == "changes"
    with pytest.raises(SystemExit, match="cannot be ready"):
        qc.review(run, "ready", [])


def test_delivery_pack_and_validate(run):
    p = rj(run / "plan.json")
    assert validate.final_review_status(p, run)[1] == ["qc/qc.json (run tools/qc.py measure)"]
    qc.measure(run)
    errs, todo = validate.final_review_status(p, run)
    assert errs == [] and todo[0].startswith("the Supervisor's review")
    qc.review(run, "ready", [])
    render_delivery.main(run)
    assert validate.final_review_status(p, run) == ([], [])
    d = run / "delivery"
    assert (d / "boAt_idea1_9x16_6s.mp4").exists()
    assert "A01  Pexels 1 by Asha (Pexels License)  https://p/1" in (d / "credits.txt").read_text(encoding="utf-8")
    assert (d / "change_requests.csv").read_text(encoding="utf-8").startswith("shot,note,owner")
    v = (d / "viewer.html").read_text(encoding="utf-8")
    assert 'src="boAt_idea1_9x16_6s.mp4"' in v and '"id": "SH02"' in v
    assert "Measured checks" in (d / "report_produce.html").read_text(encoding="utf-8")
    time.sleep(0.05)
    os.utime(run / "qc/qc.json")
    errs, _ = validate.final_review_status(p, run)
    assert any("older than qc/qc.json" in e for e in errs)


def test_a_freeze_that_lasts_to_the_end_is_still_counted(tmp_path):
    v = make_video(tmp_path / "s.mp4", seconds=3, still=True)
    assert qc.scan(v, True, 3.0)["freeze"] == [(0.0, 3.0)]


# --- found by the first agent run (24 Dec) ---

def test_a_changes_verdict_is_not_done(run):
    qc.measure(run)
    qc.review(run, "changes", [("SH02", "bigger packshot")])
    render_delivery.main(run)
    errs, todo = validate.final_review_status(rj(run / "plan.json"), run)
    assert errs == [] and len(todo) == 1 and "asked for changes" in todo[0] and "SH02" in todo[0]
    qc.review(run, "ready", [])
    render_delivery.main(run)
    assert validate.final_review_status(rj(run / "plan.json"), run) == ([], [])


def test_change_requests_name_who_fixes_the_shot(run):
    qc.measure(run)
    qc.review(run, "changes", [("SH01", "music too loud", "Editor & sound"), ("SH02", "bigger packshot")])
    rows = render_delivery.change_requests(rj(run / "qc/qc.json")).splitlines()
    assert rows == ["shot,note,owner", "SH01,music too loud,Editor & sound", "SH02,bigger packshot,Executive Producer"]


def test_the_owner_comes_from_the_command_line():
    a = ["--note", "SH01", "louder", "--to", "Editor & sound", "--note", "SH02", "bigger"]
    assert qc.parse_notes(a) == [("SH01", "louder", "Editor & sound"), ("SH02", "bigger")]
    with pytest.raises(SystemExit, match="--owner"):
        qc.parse_notes(["--note", "SH01", "louder", "--owner", "x"])


def test_credits_name_every_asset_that_uses_the_same_file(tmp_path):
    kit = {"key": "kit:K04", "group": "kit", "licence": {"name": "Brand kit"}, "credit_line": "Brand material: test only", "page_url": "https://b/p"}
    wj(tmp_path / "sources.json", {"assets": {a: {"pick": kit} for a in ("A08", "A27")}})
    treat = {"items": [{"asset": "A08", "use": "pick"}, {"asset": "A27", "use": "pick"}, {"asset": "A05", "use": "pick", "pack": {"kit_ref": "K04"}}]}
    text = render_delivery.credits(tmp_path, {}, treat, {}, {})
    assert "A08, A27, A05  Brand material: test only  https://b/p" in text and text.count("Brand material") == 1


def test_the_report_and_credits_name_the_speaker(tmp_path):
    voice = {"engine": "indic-parler", "settings": {"speaker": "Thoma"}}
    assert render_delivery.voice_name(voice) == "Indic Parler-TTS, speaker Thoma"
    assert render_delivery.voice_name({"engine": "kokoro", "settings": {}}) == "Kokoro"
    assert "Indic Parler-TTS, speaker Thoma" in render_delivery.credits(tmp_path, {}, {}, {"voice": voice}, {})
