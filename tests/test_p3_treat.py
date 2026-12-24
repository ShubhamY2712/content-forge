"""Part 3 step 2: treat-assets (tools/treat.py) on tiny clips and pictures made by ffmpeg and Pillow in the test.
rembg and Real-ESRGAN are replaced by stand-ins; ffmpeg runs for real."""
import hashlib, json, os, shutil, subprocess, sys

import pytest
from PIL import Image

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402
try:
    import treat  # noqa: E402
except ImportError:  # before step 2 is built
    treat = None

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


def clip(path, w, h, seconds, colour="testsrc"):
    path.parent.mkdir(parents=True, exist_ok=True)
    src = f"testsrc=size={w}x{h}:rate=25:duration={seconds}" if colour == "testsrc" else f"color=c={colour}:size={w}x{h}:rate=25:duration={seconds}"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    return d["streams"][0]["width"], d["streams"][0]["height"], float(d["format"]["duration"])


SMALL = {"9:16": (108, 192), "1:1": (108, 108), "16:9": (192, 108)}


def asset(aid, shot, layer, route, truth="Mood"):
    return {"id": aid, "shot": shot, "layer": layer, "route": route, "truth_tag": truth}


def pick(rel, media, digest):
    return {"status": "picked", "pick": {"key": f"x:{rel}", "media": media, "file": rel, "sha256": digest}}


@pytest.fixture
def run(tmp_path, monkeypatch):
    r = tmp_path / "run"
    v1 = clip(r / "assets/originals/A01_pick.mp4", 640, 360, 4)        # landscape, long enough
    v2 = clip(r / "assets/originals/A02_pick.mp4", 360, 640, 1)        # portrait, too short for its shot
    ph = r / "assets/originals/A03_pick.jpg"
    Image.new("RGB", (400, 600), (90, 120, 150)).save(ph)
    pl = clip(r / "assets/originals/A04_pick.mp4", 640, 360, 4, "orange")  # light plate
    kit = r / "kit/K01_pack.png"
    kit.parent.mkdir(parents=True)
    im = Image.new("RGB", (200, 200), "white")
    im.paste((20, 20, 20), (60, 60, 140, 140))
    im.save(kit)
    (r / "kit/K02_logo.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
    wj(r / "state.json", {"part": 3, "status": "running", "step": "treat-assets", "settings": {"master_format": "9:16", "style": "cinematic"}})
    wj(r / "plan.json", {"master_format": "9:16", "style": "cinematic", "length_s": 6,
                         "shots": [{"id": "SH01", "start_s": 0, "end_s": 2.0}, {"id": "SH02", "start_s": 2.0, "end_s": 4.0},
                                   {"id": "SH03", "start_s": 4.0, "end_s": 6.0}],
                         "assets": [asset("A01", "SH01", "Full frame (L1–L9)", "stock as-is"),
                                    asset("A02", "SH02", "Full frame (L1–L9)", "stock edited"),
                                    asset("A03", "SH03", "L1 Background", "stock edited"),
                                    asset("A04", "SH01", "L9 Lighting and finish", "stock as-is"),
                                    asset("A05", "SH03", "L2 Product", "brand kit", "Exact"),
                                    asset("A06", "SH03", "L7 Brand", "brand kit", "Exact"),
                                    asset("A07", "SH03", "L5 On-creative text", "made in edit", "Text/graphics"),
                                    asset("A08", "ALL", "L13 Audio", "stock as-is")]})
    wj(r / "sources.json", {"assets": {
        "A01": pick("assets/originals/A01_pick.mp4", "video", sha(v1)), "A02": pick("assets/originals/A02_pick.mp4", "video", sha(v2)),
        "A03": pick("assets/originals/A03_pick.jpg", "photo", sha(ph)), "A04": pick("assets/originals/A04_pick.mp4", "video", sha(pl)),
        "A05": pick("kit/K01_pack.png", "photo", sha(kit)), "A06": pick("kit/K02_logo.svg", "photo", sha(r / "kit/K02_logo.svg")),
        "A08": pick("assets/originals/A08_pick.mp3", "audio", "0" * 64)}})
    monkeypatch.setattr(treat, "cut_out", lambda im: im.convert("RGBA"))  # rembg stand-in
    monkeypatch.setattr(treat, "SIZES", SMALL)  # a tenth of the real sizes: fast, same shapes
    return r


def originals(r):
    return {p.name: sha(p) for p in (r / "assets/originals").glob("*") if p.is_file()} | {p.name: sha(p) for p in (r / "kit").glob("*")}


def test_treats_every_picked_visual_and_leaves_originals_alone(run):
    before = originals(run)
    treat.main(run)
    t = rj(run / "treat.json")
    assert validate.schema_errors(t, "treat") == []
    assert [i["asset"] for i in t["items"]] == ["A01", "A02", "A03", "A04", "A05", "A06"]  # no text, no audio
    assert originals(run) == before
    for i in t["items"]:
        assert sha(run / i["out"]) == i["sha256_out"] and i["sha256_in"] == sha(run / i["source"])


def test_video_is_trimmed_to_its_shot_and_reframed_to_9x16(run):
    treat.main(run)
    a01 = next(i for i in rj(run / "treat.json")["items"] if i["asset"] == "A01")
    w, h, d = probe(run / a01["out"])
    assert (w, h) == (108, 192)
    assert abs(d - 2.5) < 0.1  # 2.0 s shot + 0.5 s handle
    assert [o["op"] for o in a01["ops"]][:2] == ["trim", "crop"]


def test_short_clip_holds_its_last_frame_instead_of_slowing(run):
    treat.main(run)
    a02 = next(i for i in rj(run / "treat.json")["items"] if i["asset"] == "A02")
    assert abs(probe(run / a02["out"])[2] - 2.5) < 0.1
    assert "hold" in [o["op"] for o in a02["ops"]] and any("shorter than its shot" in n for n in a02["notes"])


def test_footage_is_graded_but_plates_and_kit_are_not(run):
    treat.main(run)
    t = rj(run / "treat.json")
    graded = {i["asset"] for i in t["items"] if any(o["op"] == "grade" for o in i["ops"])}
    assert graded == {"A01", "A02", "A03"}
    assert t["lut"] == "assets/treated/look.cube" and (run / t["lut"]).exists()


def test_kit_is_never_graded_even_when_asked(run):
    wj(run / "treat_recipe.json", {"A05": {"grade": True}})
    with pytest.raises(SystemExit, match="A05.*never graded"):
        treat.main(run)


def test_kit_crop_and_non_ai_paint_out(run):
    wj(run / "treat_recipe.json", {"A05": {"crop": [40, 40, 120, 120], "remove": [{"box": [44, 44, 12, 12], "why": "baked label"}]}})
    treat.main(run)
    a05 = next(i for i in rj(run / "treat.json")["items"] if i["asset"] == "A05")
    im = Image.open(run / a05["out"])
    assert im.size == (120, 120) and im.mode == "RGBA"
    assert [o["op"] for o in a05["ops"]] == ["remove", "crop"]
    assert im.getpixel((60, 60))[:3] == (20, 20, 20)  # the pack itself is untouched


def test_paint_out_boxes_are_in_the_photo_s_own_pixels(run):
    """24 Dec run test: the worker gave boxes in source pixels, as documented, and the tool read them after the crop."""
    im = Image.new("RGB", (200, 200), "white")
    im.paste((20, 20, 20), (60, 60, 140, 140))
    im.paste((0, 60, 160), (150, 100, 170, 110))  # a baked label beside the pack
    im.save(run / "kit/K01_pack.png")
    src = rj(run / "sources.json")
    src["assets"]["A05"]["pick"]["sha256"] = sha(run / "kit/K01_pack.png")
    wj(run / "sources.json", src)
    wj(run / "treat_recipe.json", {"A05": {"crop": [40, 40, 150, 150], "remove": [{"box": [147, 97, 26, 16], "why": "baked label"}]}})
    treat.main(run)
    im = Image.open(run / "assets/treated/A05_9x16.png")
    assert min(im.getpixel((120, 65))[:3]) > 240  # source (160, 105): the label is gone
    assert im.getpixel((60, 60))[:3] == (20, 20, 20)
    wj(run / "treat_recipe.json", {"A05": {"remove": [{"box": [190, 10, 30, 10], "why": "baked label"}]}})
    with pytest.raises(SystemExit, match="A05.*outside"):
        treat.main(run)


def test_paint_out_is_refused_on_a_watermark(run):
    wj(run / "treat_recipe.json", {"A05": {"remove": [{"box": [0, 0, 20, 20], "why": "Shutterstock watermark"}]}})
    with pytest.raises(SystemExit, match="watermark"):
        treat.main(run)


def test_cutout_and_svg(run):
    wj(run / "treat_recipe.json", {"A05": {"cutout": True}})
    treat.main(run)
    items = {i["asset"]: i for i in rj(run / "treat.json")["items"]}
    assert "cutout" in [o["op"] for o in items["A05"]["ops"]]
    assert items["A06"]["media"] == "svg" and items["A06"]["out"].endswith(".svg")


def test_blur_darken_and_box_follow_the_recipe(run):
    wj(run / "treat_recipe.json", {"A01": {"box": [200, 0, 203, 360], "in_s": 1.0}, "A03": {"blur": 24, "darken": 0.2}})
    treat.main(run)
    items = {i["asset"]: i for i in rj(run / "treat.json")["items"]}
    ops01 = {o["op"]: o["settings"] for o in items["A01"]["ops"]}
    assert ops01["trim"]["in_s"] == 1.0 and ops01["crop"]["box"][0] == 200
    assert {"blur", "darken"} <= {o["op"] for o in items["A03"]["ops"]}


def test_video_upscale_over_2x_is_refused(run):
    wj(run / "treat_recipe.json", {"A01": {"box": [0, 0, 40, 71]}})  # 71 px tall -> 192 is 2.7x
    with pytest.raises(SystemExit, match="A01.*upscale"):
        treat.main(run)


def test_photo_upscale_over_2x_goes_through_real_esrgan(run, monkeypatch):
    calls = []

    def fake(src, dst):
        calls.append(src)
        Image.open(src).resize((Image.open(src).width * 4, Image.open(src).height * 4)).save(dst)

    monkeypatch.setattr(treat, "realesrgan", fake)
    wj(run / "treat_recipe.json", {"A03": {"box": [0, 0, 40, 71]}})
    treat.main(run)
    a03 = next(i for i in rj(run / "treat.json")["items"] if i["asset"] == "A03")
    assert calls and "upscale" in [o["op"] for o in a03["ops"]]


def test_only_redoes_named_assets(run):
    treat.main(run)
    first = {i["asset"]: i["sha256_out"] for i in rj(run / "treat.json")["items"]}
    wj(run / "treat_recipe.json", {"A03": {"darken": 0.5}})
    treat.main(run, only={"A03"})
    again = {i["asset"]: i["sha256_out"] for i in rj(run / "treat.json")["items"]}
    assert again["A03"] != first["A03"] and {k: v for k, v in again.items() if k != "A03"} == {k: v for k, v in first.items() if k != "A03"}


def test_validate_reports_missing_and_changed_outputs(run):
    errs, missing = validate.treat_status(rj(run / "plan.json"), run)
    assert missing == ["treat.json (run tools/treat.py)"]
    treat.main(run)
    assert validate.treat_status(rj(run / "plan.json"), run) == ([], [])
    t = rj(run / "treat.json")
    (run / t["items"][0]["out"]).write_bytes(b"changed")
    errs, _ = validate.treat_status(rj(run / "plan.json"), run)
    assert any("A01" in e and "changed" in e for e in errs)


def test_validate_flags_an_untreated_asset(run):
    treat.main(run)
    t = rj(run / "treat.json")
    t["items"] = [i for i in t["items"] if i["asset"] != "A03"]
    wj(run / "treat.json", t)
    errs, _ = validate.treat_status(rj(run / "plan.json"), run)
    assert any(e.startswith("A03") and "not treated" in e for e in errs)


def test_other_sizes_do_not_overwrite_the_master_record(run):
    treat.main(run)
    master = rj(run / "treat.json")
    treat.main(run, size="1:1")
    assert rj(run / "treat.json") == master
    sq = rj(run / "treat_1x1.json")
    assert sq["size"] == "1:1" and all(i["out"].endswith(("_1x1.mp4", "_1x1.png", "_1x1.svg")) for i in sq["items"])


def test_unknown_recipe_key_is_refused(run):
    wj(run / "treat_recipe.json", {"A03": {"darkn": 0.2}})
    with pytest.raises(SystemExit, match="A03.*darkn"):
        treat.main(run)


def test_recipe_for_an_asset_that_is_not_treated_is_refused(run):
    wj(run / "treat_recipe.json", {"A3": {"darken": 0.2}})
    with pytest.raises(SystemExit, match="A3"):
        treat.main(run)


# ---- stock + real pack ------------------------------------------------------------------------------------------------

@pytest.fixture
def packed(run):
    """SH01's clip shows a stock product, so the real pack (K01) goes over it."""
    p = rj(run / "plan.json")
    p["assets"][0].update(route="stock + real pack", kit_ref="K01", truth_tag="Demo")
    wj(run / "plan.json", p)
    wj(run / "brief.json", {"brand_kit": [{"id": "K01", "file": "kit/K01_pack.png"}]})
    wj(run / "treat_recipe.json", {"A01": {"pack": {"crop": [40, 40, 120, 120], "cutout": True}}})
    return run


def test_stock_with_the_real_pack_gets_both_files(packed):
    before = originals(packed)
    treat.main(packed)
    t = rj(packed / "treat.json")
    a01 = t["items"][0]
    assert validate.schema_errors(t, "treat") == [] and a01["media"] == "video"
    pk = a01["pack"]
    assert pk["kit_ref"] == "K01" and pk["source"] == "kit/K01_pack.png" and [o["op"] for o in pk["ops"]] == ["crop", "cutout"]
    assert Image.open(packed / pk["out"]).size == (120, 120) and sha(packed / pk["out"]) == pk["sha256_out"]
    assert originals(packed) == before


def test_the_pack_file_is_the_same_in_every_size(packed):
    treat.main(packed)
    first = rj(packed / "treat.json")["items"][0]["pack"]
    treat.main(packed, size="1:1")
    assert rj(packed / "treat_1x1.json")["items"][0]["pack"] == first and sha(packed / first["out"]) == first["sha256_out"]


def test_the_real_pack_is_never_graded_and_must_exist(packed):
    wj(packed / "treat_recipe.json", {"A01": {"pack": {"grade": True}}})
    with pytest.raises(SystemExit, match="never graded"):
        treat.main(packed)
    wj(packed / "treat_recipe.json", {})
    wj(packed / "brief.json", {"brand_kit": []})
    with pytest.raises(SystemExit, match="K01.*no file"):
        treat.main(packed)


def test_validate_wants_the_pack_file(packed):
    treat.main(packed)
    plan = rj(packed / "plan.json")
    assert validate.treat_status(plan, packed) == ([], [])
    t = rj(packed / "treat.json")
    (packed / t["items"][0]["pack"]["out"]).write_bytes(b"changed")
    assert any("A01" in e and "pack" in e for e in validate.treat_status(plan, packed)[0])
    del t["items"][0]["pack"]
    wj(packed / "treat.json", t)
    assert any("A01" in e and "real pack" in e for e in validate.treat_status(plan, packed)[0])


# ---- models and programs on the data drive ------------------------------------------------------------------------------

def test_tools_look_on_the_data_drive_not_in_the_user_folder(tmp_path, monkeypatch):
    """24 Dec run test: rembg downloaded its model to C: although the setup had put it on the data drive."""
    import types
    monkeypatch.setenv("FORGE_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("U2NET_HOME", "x")
    monkeypatch.delenv("U2NET_HOME")  # restored after the test
    seen = {}
    monkeypatch.setitem(sys.modules, "rembg", types.SimpleNamespace(new_session=lambda *a, **k: seen.update(home=os.environ.get("U2NET_HOME"))))
    treat.rembg_session.cache_clear()
    treat.rembg_session()
    treat.rembg_session.cache_clear()
    assert Path(seen["home"]) == tmp_path / "models" / "u2net"
