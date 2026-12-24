"""Part 2 (Source) on a synthetic run: search, rights check, frames and picks, downloads with hash and snapshot,
the plan update and validate.py's Part 2 steps. No network, no GPU: sources and files are made up.

  python -m pytest tests -q
"""
import copy, csv, json, sys, time
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import download, render_sources, rights, score, source_search, validate  # noqa: E402
from test_validate import files, radar, write  # noqa: E402

LIC_A = {"name": "Pixabay Content License", "url": "https://pixabay.com/license", "ads_ok": True, "credit": "optional", "group": "A", "limits": ""}
LIC_B = {"name": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/", "ads_ok": True, "credit": "required", "group": "B", "limits": ""}
LIC_C = {"name": "CC BY-NC", "url": "https://creativecommons.org/licenses/by-nc/4.0/", "ads_ok": False, "credit": "n/a", "group": "C", "limits": ""}


def cand(i, title, tags, w=1920, h=1080, lic=LIC_A, dur=10, source="pixabay"):
    return {"source": source, "source_id": str(i), "media_type": "video", "title": title, "tags": tags,
            "page_url": f"https://example.com/{source}/{i}", "creator": f"maker{i}", "creator_url": "", "duration_s": dur,
            "width": w, "height": h, "fps": 25, "orientation": "landscape", "preview_url": "", "download_url": f"https://example.com/f/{i}.mp4",
            "files": [], "licence": lic}


FAKE = [cand(1, "commuter train window india", ["train", "india"]),
        cand(2, "train at dusk", ["train"], lic=LIC_B),
        cand(3, "toy train", ["train"], w=640, h=360),
        cand(4, "train with watermark", ["train", "watermark"]),
        cand(5, "train ride", ["train"], lic=LIC_C),
        cand(6, "short train", ["train"], dur=1),
        cand(7, "noise of the train", ["train", "noise"])]


@pytest.fixture
def run(tmp_path, monkeypatch):
    rd = radar(tmp_path)
    (rd / "brief.json").write_text(json.dumps({"brand": "Testbrand", "product_type": "steel bottle"}))
    (rd / "competitors.json").write_text(json.dumps({"competitors": [{"name": "Noise"}, {"name": "Otherbrand"}]}))
    data = files(rd)
    data["state"]["status"] = "approved_1"
    a01 = data["plan"]["assets"][0]
    a01["search"].update(context="Indian train, Indian people", min_duration_s=3)
    r = tmp_path / "run"
    write(r, data)
    for rel in ("kit/K01.png", "storyboard/SH01.png", "storyboard/SH02.png"):
        Image.new("RGB", (64, 64), "red").save(r / rel)
    monkeypatch.setattr(source_search, "sources_for", lambda s, k: ["pixabay"])
    monkeypatch.setattr(source_search, "searcher", lambda src, media: lambda q, o, n: {"total": 50, "candidates": copy.deepcopy(FAKE)})
    monkeypatch.setattr(rights, "usage_path", lambda: tmp_path / "usage_log.csv")
    monkeypatch.setattr(score, "flag_probs", lambda paths: {k: None for k in score.FLAG_NAMES})  # no CLIP in tests
    return r


def img(path, colour):
    """A test frame: a fixed random pattern per colour name, so the same name gives the same picture."""
    import random
    path.parent.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(colour)
    im = Image.new("L", (64, 64))
    im.putdata([rnd.randrange(256) for _ in range(64 * 64)])
    im.convert("RGB").save(path)
    return path


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ---- search -------------------------------------------------------------------------------------------------------

def test_queries_add_indian_variants():
    s = {"queries": ["local train", "man phone train", "india commute"], "context": "Indian local train"}
    assert source_search.queries(s) == ["local train", "man phone train", "india commute", "indian local train"]
    assert source_search.queries({"queries": ["office"], "context": "quiet room"}) == ["office"]


def test_search_filters_and_keeps_browser_lines(run):
    assert source_search.search(run, "A01") == 0
    d = rj(run / "sources/candidates/A01.json")
    keys = {c["key"] for c in d["candidates"]}
    assert "pixabay:4" not in keys and d["dropped"]["avoid word: watermark"] >= 1
    assert "pixabay:7" in keys  # competitor names are not search filters ("noise" is a common tag)
    assert any(x["query"].startswith("indian ") for x in d["searched"])
    source_search.browse(run, "A01", "pexels", "mumbai train", 30)
    img(run / "sources/thumbs/A01/pexels_99.png", "blue")
    a = source_search.main(["add", str(run), "A01", "--source", "pexels", "--id", "99", "--page", "https://www.pexels.com/video/99/",
                            "--title", "indian commuter on train", "--creator", "P", "--width", "1080", "--height", "1920",
                            "--duration", "8", "--thumb", "sources/thumbs/A01/pexels_99.png", "--query", "mumbai train"])
    assert a == 0
    source_search.search(run, "A01")  # API part redone, browser lines kept
    d = rj(run / "sources/candidates/A01.json")
    assert any(c["key"] == "pexels:99" for c in d["candidates"])
    assert any(x["by"] == "browser" and x["kept"] == 1 for x in d["searched"])
    assert not validate.schema_errors(d, "candidates")


def test_add_refuses_unknown_browser_source(run):
    with pytest.raises(SystemExit):
        source_search.main(["add", str(run), "A01", "--source", "randomsite", "--id", "1", "--page", "https://x.com/1",
                            "--title", "t", "--creator", "c"])


# ---- rights -------------------------------------------------------------------------------------------------------

def test_rights_rules(run):
    search = {"avoid": ["watermark"], "min_duration_s": 3}
    j = lambda c, rows=(): rights.judge(c, search, "Testbrand", "steel bottle", ["noise"], list(rows))
    assert j(FAKE[0])[0] == "pass"
    assert "low resolution" in j(FAKE[2])[1][0]
    assert "avoid word" in j(FAKE[3])[1][0]
    assert "not allowed in ads" in j(FAKE[4])[1][0]
    assert "too short" in j(FAKE[5])[1][0]
    v, reasons, flags = j(FAKE[6])
    assert v == "pass" and any("competitor name 'noise'" in f for f in flags)
    other = {"page_url": FAKE[0]["page_url"], "client": "Rival", "category": "steel bottle", "run": "r", "asset": "A01", "date": "2026-12-01"}
    assert "clash" in j(FAKE[0], [other])[1][0]
    same = dict(other, client="Testbrand")
    assert j(FAKE[0], [same])[0] == "pass"  # reuse for the same client is fine
    elsewhere = dict(other, category="shoes")
    assert j(FAKE[0], [elsewhere])[0] == "pass"  # another category does not compete


def test_rights_check_file(run):
    source_search.search(run, "A01")
    rights.check(run)
    r = rj(run / "rights.json")
    assert not validate.schema_errors(r, "rights")
    assert r["assets"]["A01"]["pixabay:2"]["credit_line"].startswith('"train at dusk" by maker2')
    assert r["assets"]["A02"]["kit:K01"]["group"] == "kit"
    assert r["category"] == "steel bottle" and r["competitors"] == ["noise", "otherbrand"]


# ---- the whole Part 2 -----------------------------------------------------------------------------------------------

def do_part2(run, backup=True):
    source_search.search(run, "A01")
    source_search.browse(run, "A01", "pexels", "india train", 12)
    rights.check(run)
    for key, colour in (("pixabay:1", "green"), ("pixabay:2", "yellow")):
        # 4 different frames (a clip playing); the middle one is the scored frame the download is matched against
        shots = [img(run / f"tmp/{key.replace(':', '_')}_{i}.png", colour if i == 2 else f"{colour} {i}") for i in range(4)]
        score.frames(run, "A01", key, [str(p) for p in shots])
        score.judge(run, "A01", key, "ok", 4, "Indian commuter, clean frame", None)
    score.pick(run, "A01", "pixabay:1", "pixabay:2" if backup else None, None if backup else "only one usable", "best setting")
    score.kit(run)
    st = rj(run / "state.json")
    st["downloads_ok_at"] = "2026-12-06T12:00:00"
    (run / "state.json").write_text(json.dumps(st))
    (run / "sources/licences").mkdir(parents=True, exist_ok=True)
    (run / "sources/licences/kit_product_page.html").write_text("<html>product</html>")  # kit snapshot taken: no network
    snaps = [run / "tmp/lic.html", run / "tmp/page.html"]
    for p in snaps:
        p.write_text("<html>licence</html>")
    for role, colour in (("pick", "green"), ("backup", "yellow")):
        if role == "backup" and not backup:
            continue
        dl = img(run / f"tmp/download_{role}.png", colour)
        assert download.register(run, "A01", role, str(dl), [str(p) for p in snaps]) == 0
    assert download.run_downloads(run) == 0  # only the kit file is left: hashed in place
    render_sources.render(run)
    src = rj(run / "sources.json")
    src["review"] = {"verdict": "ready", "notes": [], "at": "2026-12-06T12:30"}
    (run / "sources.json").write_text(json.dumps(src))
    time.sleep(0.01)
    render_sources.render(run)


def test_full_part2_reaches_approval_2(run, capsys):
    do_part2(run)
    capsys.readouterr()
    assert validate.main(run) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    plan, src = rj(run / "plan.json"), rj(run / "sources.json")
    assert plan["split"] == {"stock": 4.0, "brand kit": 4.0, "made in edit": 0.0, "AI": 0.0}
    assert plan["assets"][0]["sourced"]["pick"]["key"] == "pixabay:1"
    assert src["assets"]["A01"]["pick"]["match"]["ok"] and len(src["assets"]["A01"]["pick"]["sha256"]) == 64
    md = (run / "sources.md").read_text(encoding="utf-8")
    for part in ("## Pool summary", "## Picks", "## Candidates looked at", "## Rights manifest", "## Credit lines", "maker2"):
        assert part in md
    assert "## Sources (Part 2)" in (run / "plan.md").read_text(encoding="utf-8")
    html = (run / "report_sources.html").read_text(encoding="utf-8")
    for url in ("https://example.com/pixabay/1", "https://example.com/pixabay/2", "https://example.com/pixabay/7", "https://pixabay.com/license"):
        assert url in html  # pick, backup, a candidate that was not picked, the licence page
    assert "maker2" in html and (run / "report_plan.html").exists()
    assert not validate.schema_errors(plan, "plan") and not validate.schema_errors(src, "sources")


def test_part1_waiting_for_approval_does_not_check_part2(run, capsys):
    st = rj(run / "state.json")
    st["status"] = "awaiting_approval_1"
    (run / "state.json").write_text(json.dumps(st))
    validate.main(run)
    out = capsys.readouterr().out
    assert "resume from: done (Approval 1)" in out and "source-search" not in out


def test_downloads_wait_for_the_users_yes(run, capsys):
    source_search.search(run, "A01")
    rights.check(run)
    score.kit(run)
    assert download.run_downloads(run) == 1
    assert "has not said yes" in capsys.readouterr().out


def test_pick_needs_a_judged_frame_and_a_pass(run):
    source_search.search(run, "A01")
    rights.check(run)
    with pytest.raises(SystemExit):
        score.pick(run, "A01", "pixabay:1", None, "x", "why")  # not judged
    shots = [img(run / f"tmp/f{i}.png", f"green {i}") for i in range(4)]
    score.frames(run, "A01", "pixabay:1", [str(p) for p in shots])
    score.judge(run, "A01", "pixabay:1", "reject", 2, "stock watermark bottom right", "watermark")
    r = rj(run / "rights.json")["assets"]["A01"]["pixabay:1"]
    assert r["verdict"] == "reject" and r["reasons"][-1].startswith("frame: watermark")
    rights.check(run)  # a re-check keeps the frame reject
    assert rj(run / "rights.json")["assets"]["A01"]["pixabay:1"]["verdict"] == "reject"
    with pytest.raises(SystemExit):
        score.pick(run, "A01", "pixabay:1", None, "x", "why")


@pytest.mark.parametrize("break_it, expect", [
    (lambda r: (r / "assets/originals").glob("A01_pick_*").__next__().write_bytes(b"edited"), "SHA-256 differs"),
    (lambda r: patch(r, "sources.json", lambda d: d["assets"]["A01"]["pick"].update(credit_line="", group="B")), "Group B needs"),
    (lambda r: patch(r, "sources/scores.json", lambda d: d["A01"]["top"][0].update(frames=d["A01"]["top"][0]["frames"][:2])), "look at 4-6 real frames"),
    (lambda r: patch(r, "sources.json", lambda d: d["assets"].update(A01={"status": "gap", "pick": None, "backup": None,
                                                                          "gap": {"reason": "none", "proposal": "rewrite"}})), "still a gap"),
    (lambda r: patch(r, "sources/candidates/A01.json", lambda d: d.update(searched=[x for x in d["searched"] if x["source"] != "pexels"])), "no Pexels search"),
    (lambda r: patch(r, "sources.json", lambda d: d["assets"]["A01"]["pick"]["snapshot"].pop("licence")), "no licence snapshot"),
    (lambda r: patch(r, "sources.json", lambda d: d["assets"]["A01"].update(backup=None)), "no backup and no backup_note"),
])
def test_part2_errors(run, capsys, break_it, expect):
    do_part2(run)
    break_it(run)
    capsys.readouterr()
    assert validate.main(run) == 1
    assert expect in capsys.readouterr().out


def patch(run, rel, fn):
    p = run / rel
    d = json.loads(p.read_text(encoding="utf-8"))
    fn(d)
    p.write_text(json.dumps(d))


def test_backup_note_allowed(run, capsys):
    do_part2(run, backup=False)
    capsys.readouterr()
    assert validate.main(run) == 0, capsys.readouterr().out


def test_download_match_fails_on_a_different_file(run):
    do_part2(run)
    other = img(run / "tmp/other.png", "a different clip")
    assert download.register(run, "A01", "pick", str(other), [str(run / "tmp/lic.html"), str(run / "tmp/page.html")]) == 1
    assert not rj(run / "sources.json")["assets"]["A01"]["pick"]["match"]["ok"]


def test_usage_log(run, tmp_path):
    do_part2(run)
    rights.log_usage(run)
    rights.log_usage(run)  # no duplicates
    rows = list(csv.DictReader((tmp_path / "usage_log.csv").open(encoding="utf-8")))
    assert len(rows) == 2 and rows[0]["client"] == "Testbrand" and rows[0]["category"] == "steel bottle"


def test_licence_mapping():
    import search_adapters as sa
    assert sa.cc("https://creativecommons.org/publicdomain/zero/1.0/")[2] == "A"
    assert sa.cc("http://creativecommons.org/licenses/publicdomain/")[2] == "A"
    assert sa.cc("cc-by-4.0")[2] == "B"
    for bad in ("cc-by-sa-4.0", "https://creativecommons.org/licenses/by-nc/4.0/", "https://creativecommons.org/licenses/by-nd/4.0/", ""):
        assert sa.cc(bad) is None


def test_a_new_pick_needs_a_new_review(run, capsys):
    do_part2(run)
    score.pick(run, "A01", "pixabay:2", "pixabay:1", None, "swap after the Producer's note")
    assert "review" not in rj(run / "sources.json")


# ---- fixes found on the first boAt Part 2 run (6 Dec 2026) -----------------------------------------------------------

def test_every_licence_table_has_a_group():
    """The bug that rejected every Pixabay result: an API licence without a group."""
    import common, search_adapters as sa
    tables = list(common.LICENCES.values()) + list(source_search.BROWSER.values()) + [sa.UNSPLASH_LICENCE, sa.NASA_LIC, sa.CC0]
    assert all(t.get("group") in ("A", "B") for t in tables)


def test_old_candidate_without_group_still_passes():
    old = dict(FAKE[0], licence={k: v for k, v in LIC_A.items() if k != "group"})
    assert rights.judge(old, {"avoid": []}, "T", "c", [], [])[0] == "pass"


def test_a_negated_avoid_word_is_not_a_hit():
    c = dict(FAKE[0], title="indian platform crowd, no watermark")
    assert rights.judge(c, {"avoid": ["watermark"]}, "T", "c", [], [])[0] == "pass"
    c = dict(FAKE[0], title="platform crowd with watermark")
    assert rights.judge(c, {"avoid": ["watermark"]}, "T", "c", [], [])[0] == "reject"


def test_browse_refuses_unknown_source(run):
    with pytest.raises(SystemExit):
        source_search.browse(run, "A01", "pixabay-music", "upbeat", 10)


def test_validate_checks_part2_while_running(run, capsys):
    do_part2(run)
    st = rj(run / "state.json")
    st.update(status="running", part=2)
    (run / "state.json").write_text(json.dumps(st))
    capsys.readouterr()
    validate.main(run)
    assert "source-search" in capsys.readouterr().out


def test_audio_download_skips_the_frame_match(run):
    e = {"media": "audio", "scored_frame": "sources/frames/A25/x_1.jpg"}
    img(run / e["scored_frame"], "x")
    assert download.match(run, "A25", "pick", e, run / "a.mp3")["ok"]


def test_file_extension_comes_from_the_url_path(run, monkeypatch):
    got = {}
    monkeypatch.setattr(download, "source_url", lambda e: "https://prod-1.storage.jamendo.com/download/track/1670594/mp32/?trackid=1670594&from=app.com")
    import common
    monkeypatch.setattr(common, "download", lambda url, folder, name: got.setdefault("name", name) and {"path": str(run / name)})
    download.fetch_file(run, "A27", "pick", {"source": "openverse", "source_id": "3b45", "media": "music"})
    assert got["name"].endswith(".mp3")


def test_snapshot_given_as_the_snapshot_file_itself(run):
    folder = run / "sources" / "licences"
    folder.mkdir(parents=True, exist_ok=True)
    for w in ("licence", "page"):
        (folder / f"A06_pick_{w}.html").write_text(w)
    e = {"licence": {"url": "https://www.pexels.com/license/"}, "page_url": "https://www.pexels.com/video/1/"}
    snap = download.snapshot(run, "A06", "pick", e, [str(folder / "A06_pick_licence.html"), str(folder / "A06_pick_page.html")])
    assert snap["licence"]["file"].endswith("A06_pick_licence.html") and len(snap["page"]["sha256"]) == 64


def test_parallel_writers_keep_each_others_entries(run):
    do_part2(run)
    stale = rj(run / "sources.json")  # a second Sourcer read the file earlier
    src = rj(run / "sources.json")
    src["assets"]["A02"]["pick"]["note"] = "written by Sourcer 1"
    (run / "sources.json").write_text(json.dumps(src))
    download.save_entry(run, "A01", "pick", stale["assets"]["A01"]["pick"])
    now = rj(run / "sources.json")
    assert now["assets"]["A02"]["pick"]["note"] == "written by Sourcer 1"


def test_kit_entry_with_failed_snapshot_is_retried():
    src = {"assets": {"A02": {"pick": {"source": "kit", "sha256": "0" * 64, "snapshot": {"page": {"url": "u", "error": "answered 429"}}},
                              "backup": None}}}
    assert [(a, r) for a, r, _ in download.todo(src)] == [("A02", "pick")]


def test_files_removed_by_the_cleanup_are_downloaded_again(run, monkeypatch):
    do_part2(run)
    before = rj(run / "sources.json")["assets"]["A01"]["pick"]
    held = {f.name: f.read_bytes() for f in (run / "assets/originals").iterdir()}
    for f in (run / "assets/originals").iterdir():
        f.unlink()

    def fetch(r, aid, role, e):
        name = next(n for n in held if n.startswith(f"{aid}_{role}_"))
        (run / "assets/originals" / name).write_bytes(held[name])
        return run / "assets/originals" / name
    monkeypatch.setattr(download, "fetch_file", fetch)
    assert download.run_downloads(run) == 0
    now = rj(run / "sources.json")["assets"]["A01"]["pick"]
    assert (run / now["file"]).exists() and now["sha256"] == before["sha256"] and now["match"]["ok"]


def test_one_clip_for_two_assets_is_downloaded_once(run):
    do_part2(run)
    src = rj(run / "sources.json")
    twin = dict(src["assets"]["A01"]["pick"])
    for k in ("file", "bytes", "sha256", "downloaded_at", "match", "snapshot"):
        twin.pop(k)
    src["assets"]["A99"] = {"status": "picked", "pick": twin, "backup": None, "backup_note": "x", "why": "x"}
    (run / "sources.json").write_text(json.dumps(src))
    assert download.run_downloads(run) == 0
    now = rj(run / "sources.json")["assets"]
    assert now["A99"]["pick"]["file"] == now["A01"]["pick"]["file"]


def test_audio_pick_has_no_scored_frame(run):
    source_search.search(run, "A01")
    rights.check(run)
    sc = score.load_scores(run)
    sc["A01"] = {"media": "audio", "passed": 1, "ranked": [], "no_thumb": [], "top": [{"key": "pixabay:1", "frames": [], "flags": {}, "review": None}]}
    score.wj(score.scores_path(run), sc)
    score.judge(run, "A01", "pixabay:1", "ok", 4, "steady bed", None)
    cands = json.loads((run / "sources/candidates/A01.json").read_text(encoding="utf-8"))
    for c in cands["candidates"]:
        c["media_type"] = "audio"
    (run / "sources/candidates/A01.json").write_text(json.dumps(cands))
    assert score.entry(run, "A01", "pixabay:1")["scored_frame"] == ""


def test_format_words_cannot_be_avoid_words(tmp_path, capsys):
    rd = radar(tmp_path)
    data = files(rd)
    data["plan"]["assets"][0]["search"]["avoid"] = ["portrait", "watermark"]
    write(tmp_path / "run", data)
    capsys.readouterr()
    validate.main(tmp_path / "run")
    assert "format tags on stock sites" in capsys.readouterr().out
