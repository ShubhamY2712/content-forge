"""Download picks and backups (Part 2, Sourcer), each with its SHA-256 and a licence snapshot, and prove that the
file that came down is the one that was scored.

  python tools/download.py plan <run>                 what will be downloaded: sources and file count (for the one
                                                      question the Executive Producer asks before downloads)
  python tools/download.py run <run> [--assets A01]   API sources: download every pick and backup not yet downloaded
  python tools/download.py register <run> <asset> pick|backup <file> [--snapshot <saved licence page> <saved item page>]
                                                      [--checked-by-eye "same clip: ..."]
                                                      a file downloaded in the browser (Pexels, Mixkit ...): moved into
                                                      assets/originals/, hashed, snapshot taken (or the pages you saved)
  python tools/download.py verify <run>               re-hash every file and re-check every snapshot
  python tools/download.py waive <run> <asset> pick|backup licence|page --reason "..."
                                                      only after the user said yes: record that one file goes ahead
                                                      without that snapshot (validate shows it as WAIVED, not ERROR)

Nothing is downloaded until state.json has `downloads_ok_at` (the user's yes, written by the Executive Producer).
Originals are never edited. Brand-kit files are already in kit/: they are hashed in place.
"""
import argparse, hashlib, json, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "mcp"))
sys.path.insert(0, str(ROOT / "tools"))
API = {"pixabay", "pexels", "unsplash", "openverse", "wikimedia", "nasa", "archive", "met", "aic", "polyhaven", "ambientcg", "freesound"}
MATCH_MAX = 12  # of 64 dHash bits
UA = {"User-Agent": "ContentForge/0.1 (licence snapshot)"}


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def wj(p, d):
    Path(p).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(run, p):
    return str(Path(p).resolve().relative_to(Path(run).resolve())).replace("\\", "/")


def todo(src):
    """(asset, role, entry) for every pick/backup without a file yet (kit files included)."""
    for aid, s in sorted(src["assets"].items()):
        for role in ("pick", "backup"):
            e = s.get(role)
            failed_kit_snap = e and e["source"] == "kit" and any("error" in v for v in (e.get("snapshot") or {}).values())
            if e and (not e.get("sha256") or failed_kit_snap):  # a kit page snapshot that failed is retried
                yield aid, role, e


def save_entry(run, aid, role, e):
    """Write one pick/backup into sources.json as it is now on disk, so parallel Sourcers do not undo each other."""
    src = rj(run / "sources.json")
    src["assets"][aid][role] = e
    wj(run / "sources.json", src)


def plan(run):
    src = rj(run / "sources.json")
    by, n, browser = {}, 0, []
    for aid, role, e in todo(src):
        if e["source"] == "kit":
            continue
        n += 1
        by[e["source"]] = by.get(e["source"], 0) + 1
        if e["source"] not in API:
            browser.append(f"{aid} {role} {e['source']} {e['page_url']}")
    gaps = [a for a, s in src["assets"].items() if s["status"] == "gap"]
    print(f"{n} file(s) to download: " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
    for b in browser:
        print(f"  browser: {b}")
    if gaps:
        print(f"gaps (nothing to download): {', '.join(gaps)}")
    return 0


def dhash(img):
    from PIL import Image
    g = Image.open(img).convert("L").resize((9, 8))
    px = list(g.tobytes())
    return [px[r * 9 + c] > px[r * 9 + c + 1] for r in range(8) for c in range(8)]


def frames_of(path, stem, n=9):
    """Comparable stills: the file itself for photos, n frames from 10% to 90% for videos; [] for audio or unreadable."""
    p = Path(path)
    if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
        return [p]
    if p.suffix.lower() not in (".mp4", ".mov", ".webm", ".m4v", ".mkv"):
        return []
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                   capture_output=True, text=True, timeout=60).stdout.strip())
    except (ValueError, OSError, subprocess.SubprocessError):
        return []
    out = []
    for i in range(n):
        f = Path(f"{stem}_{i + 1}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{dur * (0.1 + 0.8 * i / (n - 1)):.2f}", "-i", str(p),
                        "-frames:v", "1", "-vf", "scale=480:-2", str(f)], capture_output=True, timeout=60)
        if f.exists():
            out.append(f)
    return out


def match(run, aid, role, e, path, by_eye=None):
    """Compare the downloaded file with the frame that was scored: the closest of 9 frames must be within MATCH_MAX."""
    if by_eye:
        return {"ok": True, "how": f"checked by eye: {by_eye}"}
    scored = e.get("scored_frame")
    if e.get("media") in ("audio", "music") or not scored or not (run / scored).exists():
        return {"ok": True, "how": "no scored frame (audio or kit): same source id"}
    stem = run / "sources" / "frames" / aid / f"{role}_download"
    stem.parent.mkdir(parents=True, exist_ok=True)
    got = frames_of(path, stem)
    if not got:
        return {"ok": False, "how": "could not read a frame from the download"}
    ref = dhash(run / scored)
    d = min(sum(x != y for x, y in zip(ref, dhash(f))) for f in got)
    ok = d <= MATCH_MAX
    return {"ok": ok, "how": f"dHash distance {d} of 64 (at most {MATCH_MAX})" + ("" if ok else
            f"; compare {rel(run, got[0].parent)}/{role}_download_*.jpg with {scored} and register again with --checked-by-eye if it is the same clip"),
            "distance": d}


def snapshot(run, aid, role, e, saved=None):
    """Save the licence page and the item page as they are now; with `saved`, use the pages the agent saved."""
    import httpx
    out, folder = {}, run / "sources" / "licences"
    folder.mkdir(parents=True, exist_ok=True)
    for what, url, given in (("licence", e["licence"].get("url", ""), saved[0] if saved else None),
                             ("page", e["page_url"], saved[1] if saved else None)):
        dest = folder / f"{aid}_{role}_{what}{Path(given).suffix if given else '.html'}"
        if given:
            if Path(given).resolve() != dest.resolve():
                shutil.copy(given, dest)
        else:
            try:
                r = httpx.get(url, timeout=30, follow_redirects=True, headers=UA)
                if r.status_code != 200 or not r.content:
                    out[what] = {"url": url, "error": f"answered {r.status_code}"}; continue
                dest.write_bytes(r.content)
            except Exception as ex:
                out[what] = {"url": url, "error": str(ex)[:120]}; continue
        out[what] = {"url": url, "file": rel(run, dest), "sha256": sha256(dest), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    return out


def source_url(e):
    """The real file URL for sources whose search result points at a listing."""
    import httpx
    s, url = e["source"], e.get("download_url", "")
    if s == "nasa":
        files = httpx.get(url, timeout=30, headers=UA).json()
        pref = ("~orig.mp4", "~orig.mov", "~large.mp4", "~orig.jpg", "~large.jpg", "~orig.mp3", "~orig.wav")
        return next((f for p in pref for f in files if f.endswith(p)), files[0]).replace("http://", "https://")
    if s == "archive":
        meta = httpx.get(url, timeout=30, headers=UA).json()
        want = {"video": (".mp4",), "photo": (".jpg", ".jpeg", ".png"), "audio": (".mp3", ".wav", ".flac")}[e.get("media") or "video"]
        files = [f for f in meta.get("files", []) if f["name"].lower().endswith(want)]
        if not files:
            raise RuntimeError("no file of the right type in the item")
        f = max(files, key=lambda f: int(f.get("size") or 0))
        return f"https://archive.org/download/{meta['metadata']['identifier']}/{f['name']}"
    if s == "unsplash" and e.get("track_url"):
        import search_adapters as sa
        sa.unsplash_track({"files": [{"url": e["track_url"]}]})  # Unsplash API rule: report each download
    return url


def fetch_file(run, aid, role, e):
    from common import download
    name = f"{aid}_{role}_{e['source']}_{re.sub(r'[^0-9A-Za-z_-]', '', str(e['source_id']))[:40]}"
    if e["source"] == "freesound":
        import freesound_mcp as fs
        out = fs.download_pick(sound_id=str(e["source_id"]), run_folder=str(run), filename=name)
    else:
        url = source_url(e)
        from urllib.parse import urlparse
        ext = Path(urlparse(url).path).suffix.lower() or {"video": ".mp4", "photo": ".jpg", "audio": ".mp3", "music": ".mp3"}.get(e.get("media"), ".bin")
        out = download(url, str(run), name + ext)
    return Path(out["path"])


def finish(run, aid, role, e, path, saved=None, by_eye=None):
    e["file"] = rel(run, path)
    e["bytes"] = Path(path).stat().st_size
    e["sha256"] = sha256(path)
    e["downloaded_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    e["match"] = match(run, aid, role, e, path, by_eye)
    e["snapshot"] = snapshot(run, aid, role, e, saved)
    return e


def reuse(src, e):
    """One clip used by several assets is downloaded once: copy the record of the asset that already has it."""
    have = next((x for s in src["assets"].values() for x in (s.get("pick"), s.get("backup"))
                 if x and x is not e and x["key"] == e["key"] and x.get("sha256")), None)
    if not have:
        return False
    for k in ("file", "bytes", "sha256", "downloaded_at", "match", "snapshot"):
        e[k] = have[k]
    return True


def run_downloads(run, only=None):
    state = rj(run / "state.json")
    if not state.get("downloads_ok_at"):
        print("STOP   the user has not said yes to the downloads (state.downloads_ok_at is empty)"); return 1
    src, bad = rj(run / "sources.json"), 0
    for s in src["assets"].values():  # a file removed by cleanup.py is downloaded again
        for e in (s.get("pick"), s.get("backup")):
            if e and e["source"] != "kit" and e.get("sha256") and not (run / e["file"]).exists():
                for k in ("file", "bytes", "sha256", "downloaded_at"):
                    e.pop(k, None)
    for aid, role, e in list(todo(src)):
        if only and aid not in only:
            continue
        if e["source"] == "kit":
            p = run / e["file"]
            e["bytes"], e["sha256"], e["downloaded_at"] = p.stat().st_size, sha256(p), time.strftime("%Y-%m-%dT%H:%M:%S")
            e["match"] = {"ok": True, "how": "brand kit file, hashed in place"}
            e["snapshot"] = kit_snapshot(run)
            save_entry(run, aid, role, e)
            print(f"OK     {aid} {role} kit {e['source_id']}: hashed")
            continue
        if reuse(src, e):
            save_entry(run, aid, role, e)
            print(f"OK     {aid} {role} {e['key']}: same file as another asset, not downloaded again ({e['file']})"); continue
        if e["source"] not in API:
            print(f"BROWSER {aid} {role} {e['source']}: download it on {e['page_url']}, then 'register'"); continue
        try:
            path = fetch_file(run, aid, role, e)
        except Exception as ex:
            print(f"ERROR  {aid} {role} {e['key']}: {str(ex)[:160]}"); bad += 1; continue
        finish(run, aid, role, e, path)
        if not e["match"]["ok"]:
            Path(path).unlink(missing_ok=True)
            for k in ("file", "bytes", "sha256", "downloaded_at"):
                e.pop(k, None)
            print(f"ERROR  {aid} {role} {e['key']}: downloaded file is not the scored one ({e['match']['how']}); deleted"); bad += 1
        else:
            miss = [k for k, v in e["snapshot"].items() if "error" in v]
            print(f"OK     {aid} {role} {e['key']}: {e['bytes'] // 1024} KB, sha256 {e['sha256'][:12]}, {e['match']['how']}"
                  + (f"; snapshot failed for {', '.join(miss)}: save the page(s) in the browser and 'register' again" if miss else ""))
        save_entry(run, aid, role, e)  # after each file, so a stop loses nothing
    return 1 if bad else 0


def kit_snapshot(run):
    """Brand material has no licence page: one snapshot of the brand's product page stands for its source."""
    import httpx
    url = rj(run / "brief.json")["product_page"]
    p = run / "sources" / "licences" / "kit_product_page.html"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            r = httpx.get(url, timeout=30, follow_redirects=True, headers=UA)
            if r.status_code != 200:
                return {"page": {"url": url, "error": f"answered {r.status_code}"}}
            p.write_bytes(r.content)
        except Exception as ex:
            return {"page": {"url": url, "error": str(ex)[:120]}}
    return {"page": {"url": url, "file": rel(run, p), "sha256": sha256(p), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}}


def register(run, aid, role, file, saved=None, by_eye=None):
    src = rj(run / "sources.json")
    e = (src["assets"].get(aid) or {}).get(role)
    if not e:
        sys.exit(f"ERROR  {aid} has no {role} in sources.json")
    if not rj(run / "state.json").get("downloads_ok_at"):
        sys.exit("STOP   the user has not said yes to the downloads")
    f = Path(file)
    dest = run / "assets" / "originals" / f"{aid}_{role}_{e['source']}_{re.sub(r'[^0-9A-Za-z_-]', '', str(e['source_id']))[:40]}{f.suffix.lower()}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if f.resolve() != dest.resolve():
        shutil.move(str(f), dest)
    finish(run, aid, role, e, dest, saved, by_eye)
    save_entry(run, aid, role, e)
    print(f"{'OK' if e['match']['ok'] else 'ERROR':7}{aid} {role} {e['key']}: {e['match']['how']}; sha256 {e['sha256'][:12]}")
    return 0 if e["match"]["ok"] else 1


def verify(run):
    src, bad = rj(run / "sources.json"), 0
    for aid, s in src["assets"].items():
        for role in ("pick", "backup"):
            e = s.get(role)
            if not e:
                continue
            p = run / e.get("file", "")
            if not e.get("sha256") or not p.is_file():
                print(f"MISSING {aid} {role}"); bad += 1; continue
            if sha256(p) != e["sha256"]:
                print(f"ERROR  {aid} {role}: file changed since download (sha256 differs)"); bad += 1
            for what, sn in (e.get("snapshot") or {}).items():
                if sn.get("file") and (not (run / sn["file"]).exists() or sha256(run / sn["file"]) != sn["sha256"]):
                    print(f"ERROR  {aid} {role}: {what} snapshot missing or changed"); bad += 1
    print(f"{'OK' if not bad else 'ERROR':7}verify: {bad} problem(s)")
    return 1 if bad else 0


WAIVABLE = ("licence", "page")  # only a snapshot the site would not give; every other check stays a rule


def waive(run, aid, role, what, reason):
    src = rj(run / "sources.json")
    if what not in WAIVABLE:
        sys.exit(f"ERROR  only a {' or '.join(WAIVABLE)} snapshot can be waived, not '{what}'")
    if not (src["assets"].get(aid) or {}).get(role):
        sys.exit(f"ERROR  {aid} has no {role} in sources.json")
    if not reason.strip():
        sys.exit("ERROR  give the reason and that the user said yes (--reason)")
    check = f"{what} snapshot"
    w = [x for x in src.get("waivers", []) if (x["asset"], x["role"], x["check"]) != (aid, role, check)]
    w.append({"asset": aid, "role": role, "check": check, "reason": reason.strip(), "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    src["waivers"] = w
    wj(run / "sources.json", src)
    print(f"OK     {aid} {role}: {check} waived ({reason.strip()})")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("run")
    r = sub.add_parser("run"); r.add_argument("run"); r.add_argument("--assets")
    g = sub.add_parser("register"); g.add_argument("run"); g.add_argument("asset"); g.add_argument("role", choices=["pick", "backup"])
    g.add_argument("file"); g.add_argument("--snapshot", nargs=2, metavar=("LICENCE_PAGE", "ITEM_PAGE"))
    g.add_argument("--checked-by-eye", metavar="NOTE", help="you compared the download's frames with the scored frames")
    v = sub.add_parser("verify"); v.add_argument("run")
    w = sub.add_parser("waive"); w.add_argument("run"); w.add_argument("asset"); w.add_argument("role", choices=["pick", "backup"])
    w.add_argument("what", choices=list(WAIVABLE)); w.add_argument("--reason", required=True)
    a = ap.parse_args(argv)
    run = Path(a.run)
    if a.cmd == "plan":
        return plan(run)
    if a.cmd == "run":
        return run_downloads(run, set(a.assets.split(",")) if a.assets else None)
    if a.cmd == "register":
        return register(run, a.asset, a.role, a.file, a.snapshot, a.checked_by_eye)
    if a.cmd == "waive":
        return waive(run, a.asset, a.role, a.what, a.reason)
    return verify(run)


if __name__ == "__main__":
    sys.exit(main())
