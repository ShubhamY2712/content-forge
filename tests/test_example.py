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
