"""tools/kit_check.py on made-up kit files."""
import json, sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import kit_check  # noqa: E402


def kit(tmp_path, items):
    (tmp_path / "kit").mkdir()
    (tmp_path / "brief.json").write_text(json.dumps({"brand_kit": items}))
    return tmp_path


def item(id, type, **kw):
    return {"id": id, "type": type, "description": "d", "source_url": "https://example.com", "status": "test only, needs brand approval", **kw}


def test_good_kit(tmp_path, capsys):
    run = kit(tmp_path, [item("K01", "logo", file="kit/K01.png"), item("K02", "packshot", file="kit/K02.jpg"),
                         item("K03", "colour", value="#C8102E")])
    logo = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    logo.paste((200, 16, 46, 255), (50, 50, 350, 150))
    logo.save(run / "kit/K01.png")
    Image.new("RGB", (1200, 1500), "grey").save(run / "kit/K02.jpg")
    assert kit_check.check(run) == 0
    out = capsys.readouterr().out
    assert "WARN" not in out and "#C8" in out


def test_warnings_and_errors(tmp_path, capsys):
    run = kit(tmp_path, [item("K01", "logo", file="kit/K01.jpg"), item("K02", "packshot", file="kit/K02.jpg"),
                         item("K03", "colour", value="#0000FF"), item("K04", "packshot", file="kit/missing.png")])
    Image.new("RGB", (400, 200), (200, 16, 46)).save(run / "kit/K01.jpg")
    Image.new("RGB", (600, 600), "grey").save(run / "kit/K02.jpg")
    assert kit_check.check(run) == 1
    out = capsys.readouterr().out
    assert "no transparent background" in out and "600 px" in out and "#0000FF not found" in out and "file missing" in out
