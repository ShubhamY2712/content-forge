"""tools/probe.py with fake sources (no network, no CLIP)."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import probe  # noqa: E402


def cand(i, tags, title=""):
    return {"source": "fake", "source_id": str(i), "page_url": f"https://example.com/{i}", "title": title, "tags": tags,
            "preview_url": f"https://example.com/{i}.jpg"}


def run_probe(tmp_path, monkeypatch, results, media="video", context=None):
    plan = {"assets": [{"id": "A01", "shot": "SH01", "asset": "Full frame", "route": "stock as-is", "description": "busy train",
                        "search": {"media": media, "queries": ["train", "local train"], "tags": ["train"], "avoid": ["toy"],
                                   "orientation": "any", **({"context": context} if context else {})}},
                       {"id": "A02", "shot": "SH02", "asset": "Packshot", "route": "brand kit", "description": "pack"}]}
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(probe, "searchers", lambda: {media: [("fake", lambda q, o, n: results)]})
    monkeypatch.setattr(probe, "fetch_thumb", lambda url, dest: dest.write_bytes(b"x") or True)
    monkeypatch.setattr(probe, "clip_scores", lambda texts, paths: [[round(0.1 * i, 3) for i in range(len(paths))]] +
                        [[0.9 if i == 0 else 0.0 for i in range(len(paths))] for _ in texts[1:]])
    monkeypatch.setattr(sys, "argv", ["probe.py", str(tmp_path)])
    assert probe.main() == 0
    return json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))["assets"]


def test_tag_filter_status_and_top3(tmp_path, monkeypatch):
    res = {"total": 50, "candidates": [cand(i, ["train", "india"]) for i in range(6)] + [cand(9, ["lipstick"]),
                                                                                       cand(10, ["toy", "train"])]}
    a, kit = run_probe(tmp_path, monkeypatch, res)
    p = a["probe"]
    assert p["status"] == "likely"                       # 6 unique kept (same ids from both queries counted once)
    assert [s["kept"] for s in p["searched"]] == [6, 6]  # lipstick and toy train dropped
    assert [t["clip_score"] for t in p["top"]] == [0.5, 0.4, 0.3]   # best CLIP first
    files = sorted(f.name for f in (tmp_path / "probe").glob("*.jpg"))
    assert files == ["A01_1.jpg", "A01_2.jpg", "A01_3.jpg"]
    assert "probe" not in kit                            # brand kit assets are not probed


def test_none_and_weak(tmp_path, monkeypatch):
    a, _ = run_probe(tmp_path, monkeypatch, {"total": 3, "candidates": [cand(1, ["flower"])]})
    assert a["probe"]["status"] == "none" and a["probe"]["top"] == []
    a, _ = run_probe(tmp_path, monkeypatch, {"total": 3, "candidates": [cand(1, [], "Old train at dusk")]})
    assert a["probe"]["status"] == "weak"                # tag found in the title


def test_context_score_lifts_right_setting(tmp_path, monkeypatch):
    res = {"total": 50, "candidates": [cand(i, ["train"]) for i in range(6)]}
    a, _ = run_probe(tmp_path, monkeypatch, res, context="Indian train, Indian people")
    top = a["probe"]["top"]
    assert top[0]["source_id"] == "0" and top[0]["context_score"] == 0.9   # 0.0 + 0.9 beats the best plain match 0.5


def test_reprobe_keeps_browser_results_and_note(tmp_path, monkeypatch):
    res = {"total": 50, "candidates": [cand(i, ["train"]) for i in range(2)]}
    run_probe(tmp_path, monkeypatch, res)
    plan = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))
    p = plan["assets"][0]["probe"]
    p["searched"].append({"source": "pexels", "query": "mumbai train", "total": 0, "kept": 1})
    p["top"].insert(0, {"source": "pexels", "source_id": "99", "page_url": "https://www.pexels.com/video/99/",
                        "thumb": "probe/A01_px1.png", "frame_check": "good"})
    p["note"] = "decided at Approval 1"
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(sys, "argv", ["probe.py", str(tmp_path)])
    assert probe.main() == 0
    p = json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))["assets"][0]["probe"]
    assert p["note"] == "decided at Approval 1" and p["top"][0]["source_id"] == "99"
    assert any(x["source"] == "pexels" for x in p["searched"]) and len(p["top"]) == 3
