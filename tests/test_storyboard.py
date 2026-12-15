"""tools/storyboard.py: reference frames + board on the synthetic run, and the SDXL path against a fake ComfyUI."""
import io, json, sys, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import storyboard, validate  # noqa: E402
from test_validate import files, radar, write  # noqa: E402


def make_run(tmp_path):
    data = files(radar(tmp_path))
    for s in data["plan"]["shots"]:
        s.pop("storyboard")
    run = tmp_path / "run"
    write(run, data)
    Image.new("RGB", (640, 360), "red").save(run / "probe" / "A01_1.jpg")   # a real thumb for SH01
    Image.new("RGB", (500, 500), "blue").save(run / "kit" / "K01.png")      # kit packshot for SH02
    (run / "storyboard" / "board.jpg").unlink()
    return run


def test_reference_board_then_validate(tmp_path, monkeypatch, capsys):
    run = make_run(tmp_path)
    monkeypatch.setattr(sys, "argv", ["storyboard.py", str(run), "--kind", "reference"])
    assert storyboard.main() == 0
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    assert [s["storyboard"]["source"] for s in plan["shots"]] == ["pixabay 1", "brand kit K01"]
    assert Image.open(run / "storyboard" / "SH01.png").size == (768, 1344)
    assert (run / "storyboard" / "board.jpg").exists()
    (run / "plan.md").touch()
    (run / "report_plan.html").touch()
    assert validate.main(run) == 0, capsys.readouterr().out


def test_sketch_when_nothing_to_show(tmp_path, monkeypatch):
    run = make_run(tmp_path)
    (run / "probe" / "A01_1.jpg").unlink()
    monkeypatch.setattr(sys, "argv", ["storyboard.py", str(run), "--kind", "reference", "--shots", "SH01"])
    storyboard.main()
    sb = json.loads((run / "plan.json").read_text(encoding="utf-8"))["shots"][0]["storyboard"]
    assert sb["kind"] == "sketch"


class FakeComfy(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def _send(self, body, ctype="application/json"):
        self.send_response(200); self.send_header("Content-Type", ctype); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        wf = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["prompt"]
        FakeComfy.seen.append(wf)
        self._send(json.dumps({"prompt_id": "p1"}).encode())

    def do_GET(self):
        if self.path.startswith("/system_stats"):
            self._send(b"{}")
        elif self.path.startswith("/history"):
            self._send(json.dumps({"p1": {"status": {"status_str": "success"}, "outputs": {"9": {"images": [
                {"filename": "x.png", "subfolder": "", "type": "output"}]}}}}).encode())
        else:
            buf = io.BytesIO(); Image.new("RGB", (768, 1344), "white").save(buf, "PNG"); self._send(buf.getvalue(), "image/png")


@pytest.fixture
def comfy():
    srv = HTTPServer(("127.0.0.1", 0), FakeComfy)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_sdxl_path(tmp_path, monkeypatch, comfy):
    run = make_run(tmp_path)
    (run / "storyboard" / "prompts.json").write_text(json.dumps({"SH01": "man at a train window", "SH02": "bottle on a table"}))
    monkeypatch.setattr(storyboard, "COMFY_URL", comfy)
    monkeypatch.setattr(storyboard.time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", ["storyboard.py", str(run), "--kind", "sdxl"])
    assert storyboard.main() == 0
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    assert {s["storyboard"]["kind"] for s in plan["shots"]} == {"sdxl"}
    wf = FakeComfy.seen[0]
    assert wf["5"]["inputs"]["width"] == 768 and "train window" in wf["6"]["inputs"]["text"]


def test_sdxl_needs_every_prompt(tmp_path, monkeypatch, capsys):
    run = make_run(tmp_path)
    (run / "storyboard" / "prompts.json").write_text(json.dumps({"SH01": "x"}))
    monkeypatch.setattr(sys, "argv", ["storyboard.py", str(run), "--kind", "sdxl"])
    assert storyboard.main() == 1
    assert "no prompt for ['SH02']" in capsys.readouterr().out


def test_render_plan_then_validate(tmp_path, monkeypatch, capsys):
    import render_plan
    run = make_run(tmp_path)
    monkeypatch.setattr(sys, "argv", ["storyboard.py", str(run), "--kind", "reference"])
    storyboard.main()
    md = render_plan.render(run).read_text(encoding="utf-8")
    for part in ("## Shot × layer × asset", "## Assets to source", "## Seconds by route", "![Storyboard]", "needs brand approval"):
        assert part in md
    assert validate.main(run) == 0, capsys.readouterr().out


def test_render_plan_refreshes_board(tmp_path, monkeypatch):
    import render_plan
    run = make_run(tmp_path)
    monkeypatch.setattr(sys, "argv", ["storyboard.py", str(run), "--kind", "reference"])
    storyboard.main()
    before = (run / "storyboard" / "board.jpg").read_bytes()
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    plan["version"] = 2
    plan["assets"][0]["route"] = "stock edited"
    (run / "plan.json").write_text(json.dumps(plan))
    render_plan.render(run)
    assert (run / "storyboard" / "board.jpg").read_bytes() != before
