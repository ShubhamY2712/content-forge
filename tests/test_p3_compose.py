"""Part 3 step 4: compose-render (tools/compose.py) and the HyperFrames templates. Fast tests build the project from
made-up files and read the HTML; slow tests (FORGE_SLOW=1, HyperFrames CLI installed) run hyperframes check on it."""
import json, os, re, shutil, sys

import pytest
from PIL import Image

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402
try:
    import compose, hf  # noqa: E402
except ImportError:  # before step 4 is built
    compose = hf = None


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


def A(aid, shot, layer, route, desc="", truth="Mood"):
    return {"id": aid, "shot": shot, "layer": layer, "route": route, "description": desc, "truth_tag": truth, "asset": "x"}


RECIPE = {"brand": {"accent": "#E91C24", "ground": "#1A2024"},
          "assets": {"A02": {"box": [65, 300, 823, 200]},
                     "A04": {"template": "camera-move", "box": [140, 480, 675, 640], "hit_words": ["airdopes"]},
                     "A05": {"box": [65, 300, 823, 160]},
                     "A06": {"template": "chart", "box": [65, 1000, 823, 200], "v": {"kind": "wave", "flat_at": 3.5}},
                     "A08": {"box": [140, 1060, 640, 120]}},
          "stand_in": {"A01": [{"template": "fill", "box": "full", "v": {"colour": "#101418"}}]}}


@pytest.fixture
def run(tmp_path):
    r = tmp_path / "run"
    for rel in ("assets/treated/A03_9x16.mp4", "audio/mix.wav"):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        (r / rel).write_bytes(b"x")
    Image.new("RGBA", (200, 200), (20, 20, 20, 255)).save(r / "assets/treated/A04_9x16.png")
    wj(r / "plan.json", {"master_format": "9:16", "length_s": 6, "brand_light": {"colour": "#E91C24"},
                         "shots": [{"id": "SH01", "start_s": 0, "end_s": 2.5}, {"id": "SH02", "start_s": 2.5, "end_s": 6.0}],
                         "assets": [A("A01", "SH01", "Full frame (L1–L9)", "AI from reference"),
                                    A("A02", "SH01", "L5 On-creative text", "made in edit", "'Important call. Peak commute noise.'"),
                                    A("A03", "SH02", "L1 Background", "stock edited"),
                                    A("A04", "SH02", "L2 Product", "brand kit", "", "Exact"),
                                    A("A05", "SH02", "L5 On-creative text", "made in edit", "'boAt Airdopes Prime 800D'"),
                                    A("A06", "SH02", "L6 Graphic elements", "made in edit"),
                                    A("A07", "SH02", "L9 Lighting and finish", "made in edit", "Soft boAt Red (#E91C24) rim glow"),
                                    A("A08", "SH02", "L8 CTA", "made in edit", "'Shop now' pill button"),
                                    A("A09", "ALL", "L13 Audio", "made in edit")]})
    wj(r / "treat.json", {"size": "9:16", "items": [
        {"asset": "A03", "source": "assets/originals/A03.mp4", "out": "assets/treated/A03_9x16.mp4", "media": "video"},
        {"asset": "A04", "source": "kit/K01.png", "out": "assets/treated/A04_9x16.png", "media": "kit"}]})
    wj(r / "audio.json", {"mix": {"file": "audio/mix.wav"}, "music": {"beats": [0.5, 1.05, 1.6, 2.15, 2.55, 3.1]}})
    wj(r / "words.json", [{"line": 1, "text": "Not with boAt Airdopes", "start": 2.8, "end": 4.0, "words": [
        {"w": "Not", "start": 2.8, "end": 3.0}, {"w": "with", "start": 3.0, "end": 3.2}, {"w": "boAt", "start": 3.2, "end": 3.5},
        {"w": "Airdopes", "start": 3.5, "end": 4.0}]}])
    wj(r / "brief.json", {"brand": "boAt"})
    wj(r / "state.json", {"idea_number": 2})
    wj(r / "edit_recipe.json", RECIPE)
    return r


def scene(r, sid):
    return (r / "compose" / "compositions" / f"{sid}.html").read_text(encoding="utf-8")


def recipe(r, change):
    d = rj(r / "edit_recipe.json")
    change(d)
    wj(r / "edit_recipe.json", d)


def test_builds_one_scene_per_shot_with_matching_ids(run):
    compose.build(run)
    index = (run / "compose" / "index.html").read_text(encoding="utf-8")
    for sid in ("SH01", "SH02"):
        assert f'<div id="{sid}" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html"' in index
        html = scene(run, sid)
        assert f'data-composition-id="{sid}"' in html and f'window.__timelines["{sid}"] = tl;' in html
        assert html.startswith("<template>") and html.rstrip().endswith("</template>")
    ids = re.findall(r'id="([^"]+)"', scene(run, "SH01") + scene(run, "SH02"))
    ids = [i for i in ids if i != "root"]
    assert len(ids) == len(set(ids))
    assert '<audio id="mix"' in index and (run / "compose/assets/mix.wav").exists()


def test_edit_json_lists_every_layer(run):
    compose.build(run)
    e = rj(run / "edit.json")
    assert validate.schema_errors(e, "edit") == []
    layers = {l["asset"]: l for s in e["shots"] for l in s["layers"]}
    assert {"A01s1", "A02", "A03", "A04", "A05", "A06", "A07", "A08"} <= set(layers) and "A09" not in layers
    assert layers["A03"]["box"] == [0, 0, 1080, 1920] and layers["A04"]["kit"] is True
    assert layers["A07"]["template"] == "glow" and layers["A02"]["text"] == "Important call. Peak commute noise."


def test_camera_move_hits_land_on_the_spoken_word(run):
    compose.build(run)
    html = scene(run, "SH02")
    # Airdopes starts at 3.5 s in the film = 1.0 s into SH02; the sweep starts 0.1 s before the word
    assert 'tl.to("#SH02-A04-s", {opacity:1, backgroundPosition:"120% 0"' in html and "}, 0.9);" in html


def test_glow_takes_its_colour_from_the_description(run):
    compose.build(run)
    assert "#E91C24 0%" in scene(run, "SH02")


@pytest.mark.parametrize("change,expect", [
    (lambda d: d["assets"]["A02"].update(box=[0, 100, 900, 200]), "A02: text box"),
    (lambda d: d["assets"].pop("A05"), "A05: needs a box"),
    (lambda d: d["assets"]["A04"].pop("box"), "A04: needs a box"),
    (lambda d: d["assets"]["A06"].pop("template"), "A06: an L6 graphic needs a template"),
    (lambda d: d["assets"]["A02"].update(box=[65, 300, 300, 40]), "cannot fit its box"),
    (lambda d: d.pop("stand_in"), "A01: no generated file yet"),
])
def test_refuses_what_would_break_the_film(run, change, expect):
    recipe(run, change)
    with pytest.raises(SystemExit, match=expect):
        compose.build(run)


def test_cuts_move_to_the_beat_only_within_two_frames(run):
    recipe(run, lambda d: d.update(cuts_on_beat=True))
    e = compose.build(run)
    assert [(s["start"], s["end"]) for s in e["shots"]] == [(0, 2.55), (2.55, 6.0)]  # 2.5 -> beat 2.55 (1.5 frames)
    wj(run / "audio.json", {"mix": {"file": "audio/mix.wav"}, "music": {"beats": [2.62]}})  # 3.6 frames away: stays
    e = compose.build(run)
    assert e["shots"][0]["end"] == 2.5 and e["moved_cuts"] == []


def test_extra_layers_follow_the_text_rules(run):
    recipe(run, lambda d: d.update(extra={"SH02": [{"text": "MIC 1", "box": [439, 588, 170, 54]}]}))
    e = compose.build(run)
    assert any(l.get("extra") and l["text"] == "MIC 1" for l in e["shots"][1]["layers"])
    recipe(run, lambda d: d.update(extra={"SH02": [{"text": "MIC 1", "box": [10, 588, 170, 54]}]}))
    with pytest.raises(SystemExit, match="SH02 extra 1: text box"):
        compose.build(run)


TEMPLATE_CASES = {
    "media": {"src": "assets/a.mp4", "kind": "video", "v": {"push": 0.05, "blend": "screen", "opacity": 0.3}},
    "fill": {"v": {"kind": "radial", "from": "#1A2024", "to": "#0E1215"}},
    "glow": {"v": {"kind": "sweep"}},
    "kinetic-text": {"text": "Hello there", "size": 64, "text_words": [{"t": "Hello", "hl": True}, {"t": "there", "hl": False}], "v": {"style": "pill"}},
    "proof-card": {"v": {"claim": "India's #1", "stat": "32.3%", "source": "*IDC"}},
    "chart": {"bar_w": 10, "rows": [], "bars": [{"x": 40, "top": 60, "h": 100, "colour": "#fff", "label": "A", "value": 32, "suffix": "%"}], "v": {"kind": "bars"}},
    "camera-move": {"src": "assets/k.png", "hits": [0.4, 1.2]},
    "text-behind": {"text": "CLEAR", "size": 220, "v": {"plate": "assets/p.jpg", "matte": "assets/m.png"}},
    "ui-overlay": {"chars": list("boat earbuds"), "v": {"kind": "search"}},
    "device-mockup": {"src": "assets/s.png", "kind": "image"},
}


@pytest.mark.parametrize("name", sorted(TEMPLATE_CASES))
def test_every_template_renders_style_markup_and_script(name):
    ctx = {"id": "SH09-T1", "x": 65, "y": 300, "w": 823, "h": 400, "z": 40, "start": 0.2, "dur": 2.0, "text": "", "v": {},
           "words": [], "brand": {"accent": "#E91C24", "ink": "#fff", "ground": "#111", "font": "Montserrat"}, "src": "",
           "kind": "image", "fps": 30, **TEMPLATE_CASES[name]}
    st, mk, sc = compose.render_template(name, ctx)
    assert "#SH09-T1" in st and 'id="SH09-T1' in mk and 'class="clip"' in mk and 'data-duration="2.0"' in mk
    assert "Undefined" not in st + mk + sc and "{{" not in st + mk + sc
    assert sc == "" or sc.count("tl.") >= 1


def test_seven_own_templates_and_three_helpers_exist():
    names = {p.name.split(".")[0] for p in (ROOT / "templates/hf").glob("*.html.j2")}
    assert {"proof-card", "chart", "kinetic-text", "text-behind", "ui-overlay", "device-mockup", "camera-move"} <= names
    assert {"media", "fill", "glow"} <= names


def test_validate_compose_step(run):
    p = rj(run / "plan.json")
    assert validate.compose_status(p, run)[1] == ["edit.json (run tools/compose.py build)"]
    compose.build(run)
    errs, missing = validate.compose_status(p, run)
    assert errs == [] and missing == ["renders/master/boAt_idea2_9x16_6s.mp4 (run tools/compose.py render)"]
    (run / "renders/master").mkdir(parents=True)
    (run / "renders/master/boAt_idea2_9x16_6s.mp4").write_bytes(b"x")
    assert validate.compose_status(p, run) == ([], [])
    import time
    time.sleep(0.05)
    recipe(run, lambda d: d["assets"]["A02"].update(box=[65, 320, 823, 200]))
    errs, _ = validate.compose_status(p, run)
    assert any("older than edit_recipe.json" in e for e in errs)


slow = pytest.mark.skipif(os.environ.get("FORGE_SLOW") != "1", reason="slow: set FORGE_SLOW=1 (HyperFrames CLI needed)")


@slow
def test_hyperframes_check_passes_on_the_built_project(run):
    if not Path(hf.cli()).exists():
        pytest.skip("HyperFrames CLI not installed")
    import shutil, subprocess
    clip = run / "assets/treated/A03_9x16.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=1080x1920:r=30:d=4", "-pix_fmt", "yuv420p", str(clip)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=6", "-ar", "48000", str(run / "audio/mix.wav")], check=True)
    compose.build(run)
    p = hf.run(["check", "--json"], cwd=run / "compose", timeout=600)
    assert json.loads(p.stdout[p.stdout.index("{"):])["lint"]["errorCount"] == 0, p.stdout[-2000:]
    shutil.rmtree(run / "compose" / ".hyperframes", ignore_errors=True)


@pytest.mark.parametrize("status,layer", [("review", "A01s1"), ("failed", "A01s1"), ("pass", "A01")])
def test_a_generated_file_replaces_the_stand_in_only_after_it_passes_review(run, status, layer):
    (run / "assets/generated").mkdir(parents=True)
    (run / "assets/generated/A01_t1.mp4").write_bytes(b"x")
    wj(run / "generated.json", {"items": [{"asset": "A01", "file": "assets/generated/A01_t1.mp4", "media": "video",
                                           "status": status, "synthetic": True}]})
    compose.build(run)
    layers = {l["asset"]: l for s in rj(run / "edit.json")["shots"] for l in s["layers"]}
    assert layer in layers and ({"A01", "A01s1"} - {layer}).isdisjoint(layers)
    if status == "pass":
        assert layers["A01"]["file"] == "assets/generated/A01_t1.mp4" and layers["A01"]["box"] == [0, 0, 1080, 1920]


# ---- stock + real pack ------------------------------------------------------------------------------------------------

def with_pack(r, box=(300, 600, 400, 500)):
    p = rj(r / "plan.json")
    p["assets"][2].update(layer="L2 Product", route="stock + real pack", kit_ref="K01", truth_tag="Demo")
    wj(r / "plan.json", p)
    t = rj(r / "treat.json")
    t["items"][0]["pack"] = {"kit_ref": "K01", "source": "kit/K01.png", "out": "assets/treated/A04_9x16.png"}
    wj(r / "treat.json", t)
    rec = {**RECIPE["assets"], "A03": {"box": "full", **({"pack": {"box": list(box), "in": 0.5, "out": 2.0}} if box else {})}}
    wj(r / "edit_recipe.json", {**RECIPE, "assets": rec})


def test_the_real_pack_sits_over_its_clip(run):
    with_pack(run)
    e = compose.build(run)
    clip, pack = [l for l in e["shots"][1]["layers"] if l["asset"] == "A03"]
    assert clip["file"].endswith("A03_9x16.mp4") and not clip["kit"]
    assert pack["kit"] and pack["box"] == [300, 600, 400, 500] and pack["z"] > clip["z"] and (pack["in"], pack["out"]) == (0.5, 2.0)
    assert validate.schema_errors(e, "edit") == []
    html = scene(run, "SH02")
    assert 'id="SH02-A03"' in html and 'id="SH02-A03p"' in html


def test_a_clip_that_needs_the_real_pack_is_refused_without_it(run):
    with_pack(run, box=None)
    with pytest.raises(SystemExit) as e:
        compose.build(run)
    assert "A03" in str(e.value) and "pack" in str(e.value)


# --- found by the first agent run (24 Dec) ---

@pytest.mark.parametrize("h", [155, 170, 200])
@pytest.mark.parametrize("size", [24, 28])
def test_wave_labels_never_touch_the_bars(h, size):
    rows, _ = compose.wave_rows(823, h, 4.2, 1.0, "A17", label_size=size)
    noise, voice = rows
    for r in rows:
        assert r["label_top"] >= 0 and r["label_top"] + 1.2 * size <= r["mid"] - r["amp"] and r["amp"] >= 12
    assert noise["mid"] + noise["amp"] < voice["label_top"] and voice["mid"] + voice["amp"] <= h


def test_glow_can_fade_out():
    ctx = {"id": "G", "x": 0, "y": 0, "w": 10, "h": 10, "z": 29, "start": 0.2, "dur": 1.0, "text": "", "words": [], "src": "", "fps": 30, "kind": "image",
           "brand": {"accent": "#E91C24", "ink": "#fff", "ground": "#111", "font": "Montserrat"}}
    before = compose.render_template("glow", {**ctx, "v": {}})
    after = compose.render_template("glow", {**ctx, "v": {"fade_out": 0.25}})
    assert "opacity:0, duration:0.25" in after[2] and "}, 0.95);" in after[2] and before[2].count("tl.") == 1
    assert before[:2] == after[:2]


def test_a_folder_that_is_briefly_locked_is_cleared(tmp_path, monkeypatch):
    d = tmp_path / "compose"; (d / "a").mkdir(parents=True)
    real, calls = shutil.rmtree, []

    def locked(p, *a, **k):
        calls.append(p)
        if len(calls) < 3:
            raise PermissionError(32, "in use")
        real(p)
    monkeypatch.setattr(hf.shutil, "rmtree", locked)
    monkeypatch.setattr(hf.time, "sleep", lambda s: None)
    hf.clear(d)
    assert not d.exists() and len(calls) == 3


def test_a_folder_that_stays_locked_says_what_to_do(tmp_path, monkeypatch):
    def locked(p, *a, **k):
        raise PermissionError(32, "in use")
    monkeypatch.setattr(hf.shutil, "rmtree", locked)
    monkeypatch.setattr(hf.time, "sleep", lambda s: None)
    with pytest.raises(SystemExit, match="another program"):
        hf.clear(tmp_path)
