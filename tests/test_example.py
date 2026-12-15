"""The worked example in knowledge/examples/ must always pass validate.py: it is the quality bar the team copies."""
import json, shutil, sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import render_plan, validate  # noqa: E402


def test_example_run_validates(tmp_path, capsys):
    ex = ROOT / "knowledge" / "examples"
    run = tmp_path / "run"
    shutil.copytree(ex / "run", run)
    radar = tmp_path / "radar-run"
    shutil.copytree(ex / "radar-run", radar)
    for name in ("state", "brief"):
        d = json.loads((run / f"{name}.json").read_text(encoding="utf-8"))
        d["radar_run"] = str(radar)
        (run / f"{name}.json").write_text(json.dumps(d), encoding="utf-8")
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    brief = json.loads((run / "brief.json").read_text(encoding="utf-8"))
    files = [k["file"] for k in brief["brand_kit"] if k.get("file")]
    files += [t["thumb"] for a in plan["assets"] for t in (a.get("probe") or {}).get("top", []) if t["thumb"]]
    files += [s["storyboard"]["frame"] for s in plan["shots"]] + ["storyboard/board.jpg"]
    for f in files:
        (run / f).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (64, 64), "white").save(run / f, format="PNG" if f.endswith(".png") else "JPEG")
    md = render_plan.render(run).read_text(encoding="utf-8")
    assert validate.main(run) == 0, capsys.readouterr().out
    assert "## Shot × layer × asset" in md and "6 am" in md


def test_scorecard_on_example(tmp_path, capsys):
    import scorecard
    test_example_run_validates(tmp_path, capsys)
    capsys.readouterr()
    r = scorecard.row(tmp_path / "run")
    assert r["validate"] == "OK" and r["average"] == 4.17 and r["weak"] == 1 and r["s_stock"] == 10.0


def test_example_part2_validates(tmp_path, capsys):
    """The Part 2 example (run-part2/ laid over run/) reaches Approval 2. Media files are stand-ins made here, so
    their hashes are written in again; everything else is checked as shipped."""
    import hashlib, render_sources
    test_example_run_validates(tmp_path, capsys)
    run = tmp_path / "run"
    shutil.copytree(ROOT / "knowledge" / "examples" / "run-part2", run, dirs_exist_ok=True)
    st = json.loads((run / "state.json").read_text(encoding="utf-8"))
    st["radar_run"] = str(tmp_path / "radar-run")
    (run / "state.json").write_text(json.dumps(st), encoding="utf-8")
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    src = json.loads((run / "sources.json").read_text(encoding="utf-8"))
    scores = json.loads((run / "sources" / "scores.json").read_text(encoding="utf-8"))
    cands = [c for p in (run / "sources" / "candidates").glob("*.json") for c in json.loads(p.read_text(encoding="utf-8"))["candidates"]]
    stand_ins = [f for a in scores.values() for t in a["top"] for f in t["frames"]] + [c["thumb"] for c in cands if c["thumb"]]
    for i, f in enumerate(stand_ins):  # a different picture per frame, as frames of a playing clip are
        (run / f).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (64, 64), (i % 256, 255 - i % 256, 128)).save(run / f, format="PNG")
    for s in src["assets"].values():
        for e in (s["pick"], s["backup"]):
            if not e:
                continue
            p = run / e["file"]
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(e["key"].encode())
            e["sha256"] = sha(p)
            for sn in e["snapshot"].values():
                (run / sn["file"]).parent.mkdir(parents=True, exist_ok=True)
                (run / sn["file"]).write_text(sn["url"], encoding="utf-8")
                sn["sha256"] = sha(run / sn["file"])
    (run / "sources.json").write_text(json.dumps(src), encoding="utf-8")
    render_sources.render(run)
    capsys.readouterr()
    assert validate.main(run) == 0, capsys.readouterr().out
    md = (run / "sources.md").read_text(encoding="utf-8")
    assert "frame: watermark" in md and "## Credit lines" in md and "rail_sounds" in md
