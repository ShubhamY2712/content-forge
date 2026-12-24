"""Part 3 step 8: one-shot redo (tools/compose.py renders shot by shot) and the cleanup after Approval 3 (tools/cleanup.py)."""
import json, shutil, subprocess, sys
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import compose, hf, validate  # noqa: E402
try:
    import cleanup  # noqa: E402
except ImportError:  # before step 8 is built
    cleanup = None


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


# ---- one-shot redo ----------------------------------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch):
    """A three-shot run; HyperFrames is replaced by ffmpeg colour clips of the asked length."""
    r = tmp_path / "run"
    wj(r / "plan.json", {"master_format": "9:16", "length_s": 4,
                         "shots": [{"id": "SH01", "start_s": 0, "end_s": 1.31}, {"id": "SH02", "start_s": 1.31, "end_s": 2.7}, {"id": "SH03", "start_s": 2.7, "end_s": 4}],
                         "assets": [{"id": f"A{i}", "shot": f"SH0{i}", "layer": "L5 On-creative text", "route": "made in edit", "asset": "Headline",
                                     "description": f"'Line number {i}'", "truth_tag": "Text/graphics"} for i in (1, 2, 3)]})
    wj(r / "edit_recipe.json", {"assets": {f"A{i}": {"box": [65, 300, 823, 200]} for i in (1, 2, 3)}})
    wj(r / "brief.json", {"brand": "Garam"})
    wj(r / "state.json", {"idea_number": 1})
    (r / "audio").mkdir()
    sf.write(r / "audio/mix.wav", 0.2 * np.sin(np.arange(4 * 48000) / 30).astype(np.float32), 48000)
    wj(r / "audio.json", {"mix": {"file": "audio/mix.wav"}})
    calls = []

    def fake(args, cwd=None, timeout=0):
        o = dict(zip(args[1::2], args[2::2]))
        n = round((float(o["--end"]) - float(o["--start"])) * 30)
        calls.append((Path(cwd).name, float(o["--start"]), float(o["--end"])))
        colour = f"0x{len(calls) * 24 % 256:02x}4060"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s=108x192:r=30", "-f", "lavfi", "-i", "sine=r=48000",
                        "-frames:v", str(n), "-t", f"{n / 30:.4f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", o["--output"]], check=True)
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(hf, "run", fake)
    return SimpleNamespace(dir=r, calls=calls)


def parts(r):
    return {p.name: p.read_bytes() for p in (r / "renders/parts").glob("*.mp4")}


needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


@needs_ffmpeg
def test_render_covers_every_frame_once(run):
    compose.build(run.dir)
    out = compose.render(run.dir)
    assert [c[1:] for c in run.calls] == [(0.0, pytest.approx(40 / 30, abs=1e-5)), (pytest.approx(40 / 30, abs=1e-5), 2.7), (2.7, 4.0)]
    assert compose.frame_count(out) == 120 and out.name == "Garam_idea1_9x16_4s.mp4"
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,start_time:format=duration", "-of", "json", str(out)], capture_output=True, text=True)
    d = json.loads(info.stdout)
    assert all(float(s["start_time"]) < 0.001 for s in d["streams"])  # picture and sound start together
    assert {s["codec_type"] for s in d["streams"]} == {"video", "audio"} and abs(float(d["format"]["duration"]) - 4) <= 1 / 30 + 1e-3


@needs_ffmpeg
def test_a_change_to_one_shot_renders_that_shot_alone(run, capsys):
    compose.build(run.dir)
    compose.render(run.dir)
    before = parts(run.dir)
    rec = rj(run.dir / "edit_recipe.json")
    rec["assets"]["A2"]["text"] = "Another line"
    wj(run.dir / "edit_recipe.json", rec)
    run.calls.clear()
    compose.build(run.dir)
    compose.render(run.dir)
    assert len(run.calls) == 1 and run.calls[0][2] == 2.7
    after = parts(run.dir)
    assert {k: after[k] for k in before} == before and len(after) == 4  # the other shots are the same bytes
    assert "rendered SH02; unchanged SH01, SH03" in capsys.readouterr().out


@needs_ffmpeg
def test_new_sound_renders_no_picture_and_a_new_picture_file_does(run):
    compose.build(run.dir)
    compose.render(run.dir)
    run.calls.clear()
    sf.write(run.dir / "audio/mix.wav", np.zeros(4 * 48000, np.float32), 48000)
    compose.build(run.dir)
    compose.render(run.dir)
    assert run.calls == []
    project = run.dir / "compose"
    shot, html = rj(run.dir / "edit.json")["shots"][0], project / "compositions/SH01.html"
    html.write_text(html.read_text(encoding="utf-8") + '<img src="assets/x.png">', encoding="utf-8")
    (project / "assets/x.png").write_bytes(b"one")
    a = compose.shot_key(project, shot, "9:16", "delivery")
    (project / "assets/x.png").write_bytes(b"two")
    assert compose.shot_key(project, shot, "9:16", "delivery") != a
    assert compose.shot_key(project, shot, "9:16", "draft") != compose.shot_key(project, shot, "9:16", "delivery")


@needs_ffmpeg
def test_a_part_with_missing_frames_is_refused_and_not_kept(run, monkeypatch):
    real = hf.run
    monkeypatch.setattr(hf, "run", lambda args, **k: real([*args[:args.index("--end") + 1], str(float(args[args.index("--end") + 1]) - 0.1), *args[args.index("--end") + 2:]], **k))
    compose.build(run.dir)
    with pytest.raises(SystemExit, match="SH01: rendered 37 frames, expected 40"):
        compose.render(run.dir)
    assert not [p for p in parts(run.dir) if not p.endswith(".tmp.mp4")]


# ---- cleanup ----------------------------------------------------------------------------------------------------------

KEEP = ["plan.json", "sources.json", "edit.json", "edit_1x1_4s.json", "rights.json", "generated.json", "edit_recipe.json", "variants.json", "plan.md", "sources.md",
        "log.md", "report_plan.html", "sources/licences/A01.html", "kit/K01.png", "delivery/credits.txt", "delivery/cost_time.csv", "delivery/report_produce.html",
        "delivery/viewer.html", "delivery/G_idea1_9x16_4s.mp4"]
GO = ["assets/originals/A01.mp4", "assets/treated/A01_9x16.mp4", "assets/generated/A02_t1.mp4", "audio/voice.wav", "audio/voice/L01.wav", "compose/assets/a.mp4",
      "compose_variants/1x1_4s/index.html", "renders/master/G_idea1_9x16_4s.mp4", "renders/parts/SH01_x.mp4"]


@pytest.fixture
def done(tmp_path):
    r = tmp_path / "run"
    for f in KEEP + GO:
        (r / f).parent.mkdir(parents=True, exist_ok=True)
        (r / f).write_bytes(b"video" if f.endswith("9x16_4s.mp4") else b"x" * 1000)
    wj(r / "state.json", {"status": "approved_3", "part": 3})
    wj(r / "qc/qc.json", {"renders": [{"file": "renders/master/G_idea1_9x16_4s.mp4", "ok": True}]})
    return r


def files(r):
    return {p.relative_to(r).as_posix() for p in r.rglob("*") if p.is_file()}


def test_without_yes_nothing_is_deleted(done, capsys):
    before = files(done)
    total = cleanup.main(done)
    out = capsys.readouterr().out
    assert files(done) == before and "nothing deleted" in out and "assets/originals/" in out
    assert total == sum((done / f).stat().st_size for f in GO)


def test_yes_deletes_the_working_files_and_nothing_else(done):
    before = files(done)
    cleanup.main(done, yes=True)
    assert files(done) == (before - set(GO)) | {"cleanup.json"} and set(KEEP) <= files(done)
    assert rj(done / "cleanup.json")["freed_bytes"] > 0


@pytest.mark.parametrize("status", ["running", "awaiting_approval_3", "approved_2"])
def test_refused_before_approval_3(done, status):
    wj(done / "state.json", {"status": status})
    before = files(done)
    with pytest.raises(SystemExit, match="Approval 3 is not given"):
        cleanup.main(done, yes=True)
    assert files(done) == before


@pytest.mark.parametrize("breakit,why", [
    (lambda r: (r / "delivery/G_idea1_9x16_4s.mp4").unlink(), "G_idea1_9x16_4s.mp4 is missing"),
    (lambda r: (r / "delivery/G_idea1_9x16_4s.mp4").write_bytes(b"older"), "is not the approved render"),
    (lambda r: (r / "delivery/credits.txt").unlink(), "credits.txt is missing"),
    (lambda r: (r / "qc/qc.json").unlink(), "lists no final render"),
])
def test_refused_while_the_pack_is_not_complete(done, breakit, why):
    breakit(done)
    with pytest.raises(SystemExit, match=why):
        cleanup.main(done, yes=True)
    assert (done / "assets/originals/A01.mp4").exists()


def test_validate_knows_a_cleaned_run_is_finished(done, capsys):
    cleanup.main(done, yes=True)
    assert validate.main(done) == 0
    assert "done (Approval 3; working files cleaned" in capsys.readouterr().out
    (done / "delivery/viewer.html").unlink()
    assert validate.main(done) == 1
