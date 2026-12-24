"""Part 3 step 6: fill-gaps and stylise (tools/fill.py). ComfyUI is faked: `generate` writes plain frames, so the tests
check the rules (routes, paid refusal, approved models, tries and review, stylise limits) and the clip that comes out.
The real models run in launchers 23-25 on the PC."""
import json, shutil, subprocess, sys

import pytest
from PIL import Image

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402
try:
    import fill, qc, compose  # noqa: E402
except ImportError:  # before step 6 is built
    fill = qc = compose = None

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


@pytest.fixture
def fake(monkeypatch):
    """Fake ComfyUI: every workflow 'renders' grey frames (one for a still, the asked frame count for Wan)."""
    calls = []

    def generate(wf, out_dir, image=None, timeout=0):
        calls.append({"wf": wf, "image": image})
        out_dir.mkdir(parents=True, exist_ok=True)
        node = next((n for n in wf.values() if n["class_type"] == "Wan22ImageToVideoLatent"), None)
        n = node["inputs"]["length"] if node else 1
        w, h = (node["inputs"]["width"], node["inputs"]["height"]) if node else (64, 64)
        paths = []
        for k in range(n):
            p = out_dir / f"{k + 1:04d}.png"
            Image.new("RGB", (w, h), (40 + k % 50, 60, 80)).save(p)
            paths.append(p)
        return paths

    monkeypatch.setattr(fill, "generate", generate)
    monkeypatch.setattr(fill, "comfy", lambda: __import__("contextlib").nullcontext())
    return calls


def A(aid, shot, layer, route):
    return {"id": aid, "shot": shot, "layer": layer, "route": route, "asset": "x", "description": ""}


@pytest.fixture
def run(tmp_path):
    r = tmp_path / "run"
    wj(r / "plan.json", {"master_format": "9:16", "length_s": 6, "style": "cinematic",
                         "shots": [{"id": "SH01", "start_s": 0, "end_s": 2.5, "main_asset": "A01"},
                                   {"id": "SH02", "start_s": 2.5, "end_s": 6, "main_asset": "A05"}],
                         "assets": [A("A01", "SH01", "Full frame (L1–L9)", "AI from reference"),
                                    A("A02", "SH01", "L5 On-creative text", "made in edit"),
                                    A("A05", "SH02", "Full frame (L1–L9)", "stock + stylise"),
                                    A("A06", "SH02", "L1 Background", "stock as-is")]})
    wj(r / "state.json", {"run_type": "test"})
    wj(r / "fill_recipe.json", {"A01": {"still": {"model": "flux", "prompt": "commuter on a phone in a train"},
                                        "motion": "he presses the phone to his ear", "seed": 7}})
    wj(r / "edit_recipe.json", {"stand_in": {"A01": [{"template": "fill", "box": "full"}]}})
    (r / "assets/treated").mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=2.5", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(r / "assets/treated/A05_9x16.mp4")], check=True)
    wj(r / "treat.json", {"items": [{"asset": "A05", "out": "assets/treated/A05_9x16.mp4", "media": "video"}]})
    return r


def item(r, aid="A01"):
    return next(i for i in rj(r / "generated.json")["items"] if i["asset"] == aid)


def probe(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                          "-show_entries", "format=duration", "-of", "json", str(p)], capture_output=True, text=True).stdout
    d = json.loads(out)
    s = d["streams"][0]
    return s["width"], s["height"], s["r_frame_rate"], round(float(d["format"]["duration"]), 2)


def test_ai_try_makes_a_tagged_master_size_clip_with_handles(run, fake):
    assert fill.cmd_run(run) == 1
    i = item(run)
    assert i["status"] == "review" and i["synthetic"] is True and i["experimental"] is False and i["cost_inr"] == 0
    assert i["seed"] == 7 and i["model"] == "FLUX.1 schnell + Wan 2.2 TI2V-5B" and i["licence"] == "Apache 2.0, MIT"
    assert probe(run / i["file"]) == (1080, 1920, "30/1", 3.0)  # shot 2.5 s + 0.5 s handle
    wan = fake[1]["wf"]
    assert wan["8"]["inputs"]["width"] == 704 and wan["8"]["inputs"]["height"] == 1280 and wan["8"]["inputs"]["length"] == 73
    assert "cinematic still" in wan["5"]["inputs"]["text"] and fake[1]["image"].name == "A01_t1_still.png"


def test_route_order_made_in_edit_and_stock_are_refused(run, fake):
    for aid in ("A02", "A06"):
        wj(run / "fill_recipe.json", {aid: {"still": {"model": "flux", "prompt": "x"}, "motion": "x"}})
        with pytest.raises(SystemExit, match="fill-gaps only makes AI routes"):
            fill.cmd_run(run)
    assert not fake


def test_paid_engine_refused_on_test_runs(run, fake):
    wj(run / "fill_recipe.json", {"A01": {"engine": "runway", "still": {"model": "flux", "prompt": "x"}, "motion": "x"}})
    with pytest.raises(SystemExit, match="paid AI refused on test runs"):
        fill.cmd_run(run)


def test_every_workflow_uses_only_approved_models():
    names = sorted(p.stem for p in (ROOT / "workflows").glob("*.json"))
    assert names == ["flux_still", "stylise_flux", "stylise_sdxl", "wan_ti2v_5b"]
    for n in names:
        assert fill.check_models(rj(ROOT / "workflows" / f"{n}.json")) == [], n


def test_a_workflow_naming_another_model_fails(tmp_path, monkeypatch):
    wf = rj(ROOT / "workflows" / "flux_still.json")
    wf["1"]["inputs"]["unet_name"] = "flux1-dev.safetensors"
    assert fill.check_models(wf) == ["flux1-dev.safetensors"]
    wj(tmp_path / "flux_still.json", wf)
    monkeypatch.setattr(fill, "WORKFLOWS", tmp_path)
    with pytest.raises(RuntimeError, match="not approved"):
        fill.workflow("flux_still", PROMPT="x", WIDTH=8, HEIGHT=8, SEED=1, PREFIX="x")


def test_review_and_two_failed_tries_stop_the_asset(run, fake, capsys):
    fill.cmd_run(run)
    assert fill.cmd_run(run) == 0 and "waits for review" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="needs --note"):
        fill.cmd_review(run, "A01", "fail", "")
    fill.cmd_review(run, "A01", "fail", "earbud visible in left ear")
    assert item(run)["status"] == "retry"
    fill.cmd_run(run)
    assert item(run)["seed"] == 8 and item(run)["file"] == "assets/generated/A01_t2.mp4"
    fill.cmd_review(run, "A01", "fail", "hands warp")
    assert item(run)["status"] == "failed"
    assert fill.cmd_run(run) == 0 and "Search stock again" in capsys.readouterr().out
    plan, edit = rj(run / "plan.json"), {"shots": [{"id": "SH01", "start": 0, "end": 2.5}]}
    assert qc.split_of(plan, edit, rj(run / "generated.json")) == {"made in edit": 2.5}


def test_a_passed_try_counts_as_ai_and_replaces_the_stand_in(run, fake):
    fill.cmd_run(run)
    fill.cmd_review(run, "A01", "pass", "")
    gen = rj(run / "generated.json")
    plan, edit = rj(run / "plan.json"), {"shots": [{"id": "SH01", "start": 0, "end": 2.5}]}
    assert qc.split_of(plan, edit, gen) == {"AI": 2.5}
    assert validate.fill_status(plan, run) == ([], ["A05: no passing AI file and no stand_in in edit_recipe.json"])


def test_validate_fill_step(run, fake):
    plan = rj(run / "plan.json")
    fill.cmd_run(run)
    assert "A01: try 1 waits for review (tools/fill.py review)" in validate.fill_status(plan, run)[1]
    fill.cmd_review(run, "A01", "fail", "logo on phone")
    assert any("make the next try" in t for t in validate.fill_status(plan, run)[1])


def test_stylise_is_experimental_and_animated_from_a_restyled_keyframe(run, fake):
    wj(run / "fill_recipe.json", {"A05": {"clip": "A05", "style": "anime-handdrawn", "fit": "convertible",
                                         "prompt": "street at night", "motion": "traffic moves", "seed": 3}})
    fill.cmd_run(run)
    i = item(run, "A05")
    assert i["experimental"] is True and i["synthetic"] is True and i["model"] == "SDXL base 1.0 + Wan 2.2 TI2V-5B"
    assert fake[0]["wf"]["7"]["inputs"]["denoise"] == 0.6 and "anime style" in fake[0]["wf"]["2"]["inputs"]["text"]
    assert probe(run / i["file"])[:3] == (1080, 1920, "30/1") and (run / "assets/generated/A05_t1.key.png").exists()


def test_stylise_refuses_long_clips_poor_stock_and_the_cinematic_grade(run, fake):
    base = {"clip": "A05", "style": "anime-handdrawn", "fit": "convertible", "motion": "x"}
    wj(run / "fill_recipe.json", {"A05": {**base, "fit": "poor"}})
    with pytest.raises(SystemExit, match="poor stock is not converted"):
        fill.cmd_run(run)
    wj(run / "fill_recipe.json", {"A05": {**base, "style": "cinematic"}})
    with pytest.raises(RuntimeError, match="a grade, not a stylise"):
        fill.cmd_run(run)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=4", "-c:v", "libx264",
                    "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(run / "assets/treated/A05_9x16.mp4")], check=True)
    wj(run / "fill_recipe.json", {"A05": base})
    with pytest.raises(RuntimeError, match="3 s or less"):
        fill.cmd_run(run)


def test_stills_offers_first_frames_and_the_chosen_one_is_animated(run, fake):
    """22 Dec plan, built 24 Dec: pick the first frame before the slow Wan step; FLUX stays in the model record."""
    rec = rj(run / "fill_recipe.json")["A01"]
    paths = fill.cmd_stills(run, "A01", 3, 20)
    assert [p.name for p in paths] == ["A01_s20.png", "A01_s21.png", "A01_s22.png"] and all(p.exists() for p in paths)
    assert [c["wf"]["1"]["inputs"]["unet_name"] for c in fake] == ["flux1-schnell-Q4_K_S.gguf"] * 3
    assert not (run / "generated.json").exists()  # choosing a frame is not a try
    rec["still"]["file"] = "assets/generated/A01_s21.png"
    wj(run / "fill_recipe.json", {"A01": rec})
    fake.clear()
    fill.cmd_run(run)
    assert len(fake) == 1 and fake[0]["image"].name == "A01_s21.png"  # Wan only, no new still
    i = item(run)
    assert i["tries"][0]["first_frame"] == "assets/generated/A01_s21.png"
    assert i["model"] == "FLUX.1 schnell + Wan 2.2 TI2V-5B" and i["still_prompt"] == rec["still"]["prompt"]


def test_stills_follow_the_route_rules(run, fake):
    wj(run / "fill_recipe.json", {"A02": {"still": {"model": "flux", "prompt": "x"}, "motion": "x"}})
    with pytest.raises(SystemExit, match="fill-gaps only makes AI routes"):
        fill.cmd_stills(run, "A02", 4, 1)
    with pytest.raises(SystemExit, match="no FLUX still"):
        fill.cmd_stills(run, "A01", 4, 1)
    assert not fake


def test_recipe_avoid_words_reach_wan(run, fake):
    rec = rj(run / "fill_recipe.json")
    rec["A01"]["avoid"] = "smiling, laughing"
    wj(run / "fill_recipe.json", rec)
    fill.cmd_run(run)
    neg = fake[1]["wf"]["6"]["inputs"]["text"]
    assert neg.startswith("smiling, laughing, ") and "morphing" in neg
