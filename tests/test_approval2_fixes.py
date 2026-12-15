"""Regression tests for what the Approval 2 review of the Antigravity boAt v1.1 run showed (boat-2026-12-12, reviewed 15 Dec).

1. Two Mixkit tracks share one page (Mixkit music has no page per track): the usage log could not tell them apart.
2. Browser candidates were "judged" on 5 copies of one search-page screenshot.
3. A waiver the user gave lived only in the review notes: validate could not see it.
"""
import csv, json, shutil, sys

import pytest

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import download, render_sources, rights, score, validate  # noqa: E402
from test_part2 import do_part2, img, rj, run  # noqa: E402,F401  (fixture)


def wj(p, d):
    Path(p).write_text(json.dumps(d), encoding="utf-8")


# ---- 1. usage log keyed by source:id ---------------------------------------------------------------------------------

def two_tracks_one_page(run):
    src = rj(run / "sources.json")
    a = src["assets"]["A01"]
    a["pick"]["page_url"] = a["backup"]["page_url"] = "https://mixkit.co/free-stock-music/electronic/"
    a["pick"]["key"], a["backup"]["key"] = "mixkit:729", "mixkit:126"
    wj(run / "sources.json", src)


def test_usage_log_tells_two_tracks_on_one_page_apart(run, tmp_path):
    do_part2(run)
    two_tracks_one_page(run)
    rights.log_usage(run)
    rights.log_usage(run)  # still no duplicates
    rows = rights.read_usage()
    assert [r["key"] for r in rows] == ["mixkit:729", "mixkit:126"]
    page = "https://mixkit.co/free-stock-music/electronic/"
    hit = rights.clash({"key": "mixkit:729", "page_url": page}, "Rival", "steel bottle", rows)
    assert hit and hit["key"] == "mixkit:729"
    assert rights.clash({"key": "mixkit:500", "page_url": page}, "Rival", "steel bottle", rows) is None  # another track


def test_old_usage_log_gets_the_key_column(run, tmp_path):
    old = tmp_path / "usage_log.csv"
    old.write_text("page_url,client,category,run,asset,date\nhttps://x.com/1,Rival,steel bottle,r0,A09,2026-12-06\n", encoding="utf-8")
    do_part2(run)
    rights.log_usage(run)
    with old.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == rights.USAGE_FIELDS
    assert rows[0]["page_url"] == "https://x.com/1" and rows[0]["key"] == ""   # old row kept as it was
    assert all(r["key"] for r in rows[1:]) and len(rows) == 3
    # an old row without a key still clashes by its page, as before
    assert rights.clash({"key": "pixabay:9", "page_url": "https://x.com/1"}, "Testbrand", "steel bottle", rows)


# ---- 2. frames that are all the same picture --------------------------------------------------------------------------

def test_frames_refuses_copies_of_one_picture(run):
    do_part2(run)
    one = img(run / "tmp/page.png", "grey")
    copies = []
    for i in range(5):
        p = run / f"tmp/page_{i}.png"
        shutil.copy(one, p)
        copies.append(str(p))
    with pytest.raises(SystemExit) as e:
        score.frames(run, "A01", "pixabay:2", copies)
    assert "same picture" in str(e.value)


def flatten_frames(run, key):
    """Turn a judged candidate's frames into copies of one picture (what the browser fallback saved)."""
    t = next(x for x in rj(run / "sources/scores.json")["A01"]["top"] if x["key"] == key)
    first = run / t["frames"][0]
    for f in t["frames"][1:]:
        shutil.copy(first, run / f)


def test_pick_refuses_frames_that_are_one_picture(run):
    do_part2(run)
    flatten_frames(run, "pixabay:2")
    with pytest.raises(SystemExit) as e:
        score.pick(run, "A01", "pixabay:2", "pixabay:1", None, "swap")
    assert "same picture" in str(e.value)


def test_validate_flags_a_pick_judged_on_one_picture(run):
    do_part2(run)
    flatten_frames(run, "pixabay:1")
    errs, _ = validate.pick_status(rj(run / "plan.json"), run)
    assert any("pixabay:1" in e and "same picture" in e for e in errs)


# ---- 3. waivers the user gave --------------------------------------------------------------------------------------------

def lose_snapshot(run):
    src = rj(run / "sources.json")
    src["assets"]["A01"]["backup"]["snapshot"]["licence"] = {"url": "https://www.pexels.com/license/", "error": "answered 403"}
    wj(run / "sources.json", src)


def test_a_waived_snapshot_passes_validate(run, capsys):
    do_part2(run)
    lose_snapshot(run)
    capsys.readouterr()
    assert validate.main(run) == 1                       # not waived: an error
    assert download.waive(run, "A01", "backup", "licence", "Pexels Cloudflare 403; user said move ahead") == 0
    render_sources.render(run)
    capsys.readouterr()
    assert validate.main(run) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "WAIVED" in out and "A01 backup" in out and "403" in out
    src = rj(run / "sources.json")
    assert not validate.schema_errors(src, "sources")
    assert "403" in (run / "sources.md").read_text(encoding="utf-8")   # the waiver is shown for Approval 2


def test_a_waiver_needs_a_reason_and_a_known_check(run):
    do_part2(run)
    with pytest.raises(SystemExit):
        download.waive(run, "A01", "backup", "licence", "  ")
    with pytest.raises(SystemExit):
        download.waive(run, "A01", "backup", "watermark", "looks fine")   # only snapshots can be waived
    with pytest.raises(SystemExit):
        download.waive(run, "A09", "pick", "page", "no such asset")


def test_a_waiver_does_not_cover_another_file(run, capsys):
    do_part2(run)
    lose_snapshot(run)
    download.waive(run, "A01", "pick", "licence", "wrong role")
    render_sources.render(run)
    capsys.readouterr()
    assert validate.main(run) == 1


def test_old_header_only_usage_log_gets_the_key_column(run, tmp_path):
    old = tmp_path / "usage_log.csv"
    old.write_text("page_url,client,category,run,asset,date\n", encoding="utf-8")
    do_part2(run)
    rights.log_usage(run)
    rows = rights.read_usage()
    assert old.read_text(encoding="utf-8").splitlines()[0].split(",") == rights.USAGE_FIELDS
    assert len(rows) == 2 and all(r["key"].startswith("pixabay:") for r in rows)
