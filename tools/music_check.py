"""Music check (Part 2, Rights & scoring): measure a candidate track against the plan's music brief
(knowledge/music_brief.md): tempo, length, a clean loop point, and the lift at the end.

  python tools/music_check.py check <run> <asset> <key> [--file <audio>]
        measures the track (its preview or download, or --file) and writes the result into
        sources/scores.json under that candidate as "music"; prints keep / keep with note / reject

The verdict is a measurement plus rules; mood and genre are judged by you when you record the verdict with
'score.py judge' (a wrong mood or genre is a reject there, reason 'content').
"""
import argparse, subprocess, sys, tempfile, time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
SR = 22050
BPM_FIX = 0.15        # off by at most 15 %: time-stretch in the edit
LOOP_SIM = 0.85       # mean cosine similarity of beat chroma one phrase apart
LIFT_RATIO = 1.25     # end quarter at least ~2 dB louder than the rest
MUSIC_ASSETS = {"Music (licensed)", "Music (original)", "Music (trending)"}


def is_music(asset):
    return asset["asset"] in MUSIC_ASSETS or (asset.get("search") or {}).get("media") == "music"


def decode(path):
    """Mono float audio at SR via ffmpeg (handles mp3/ogg/m4a/webm alike)."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, timeout=300)
    if out.returncode != 0 or not out.stdout:
        raise ValueError(f"ffmpeg could not read {path}: {out.stderr.decode(errors='ignore')[:200]}")
    return np.frombuffer(out.stdout, dtype=np.float32)


def nearest_bpm(bpm, lo, hi):
    """The track's tempo, or its half or double time, whichever lies nearest the brief's range."""
    def dist(b):
        return 0.0 if lo <= b <= hi else min(abs(b - lo) / lo, abs(b - hi) / hi)
    return min((bpm, bpm / 2, bpm * 2), key=dist), dist


def measure(y, length_s):
    import librosa
    dur = len(y) / SR
    onset = librosa.onset.onset_strength(y=y, sr=SR)
    bpm = float(np.atleast_1d(librosa.feature.tempo(onset_envelope=onset, sr=SR))[0])
    _, beats = librosa.beat.beat_track(onset_envelope=onset, sr=SR, bpm=bpm)
    chroma = librosa.feature.chroma_stft(y=y, sr=SR)
    loop = 0.0
    if len(beats) >= 12:
        sync = librosa.util.sync(chroma, beats)
        sync = sync / (np.linalg.norm(sync, axis=0, keepdims=True) + 1e-9)
        for lag in (8, 16, 32):  # 2, 4, 8 bars of 4/4
            if sync.shape[1] > lag + 4:
                loop = max(loop, float(np.mean(np.sum(sync[:, :-lag] * sync[:, lag:], axis=0))))
    rms = librosa.feature.rms(y=y[: int(min(dur, length_s) * SR)])[0]
    q = max(1, len(rms) * 3 // 4)
    lift = float(np.mean(rms[q:]) / (np.mean(rms[:q]) + 1e-9)) if len(rms) > 4 else 0.0
    return {"bpm": round(bpm, 1), "duration_s": round(dur, 2), "loop_similarity": round(loop, 3),
            "loops": loop >= LOOP_SIM, "lift_ratio": round(lift, 2)}


def verdict(m, brief, length_s):
    """keep / keep with note / reject from the measures and the brief; fixes are notes for the edit (Part 3)."""
    lo, hi = brief["bpm"]
    bpm, dist = nearest_bpm(m["bpm"], lo, hi)
    fixes, reasons = [], []
    off = dist(bpm)
    if off > BPM_FIX:
        reasons.append(f"tempo {bpm:g} BPM is {off:.0%} outside {lo}-{hi} (more than {BPM_FIX:.0%})")
    elif off > 0:
        target = lo if bpm < lo else hi
        fixes.append(f"time-stretch {bpm:g} -> {target} BPM ({off:.0%})")
    if m["duration_s"] < length_s:
        if m["loops"]:
            fixes.append(f"loop to {length_s:g} s (track is {m['duration_s']:g} s; loops cleanly)")
        else:
            reasons.append(f"{m['duration_s']:g} s is shorter than the {length_s:g} s ad and has no clean loop point")
    wants_lift = any(p["level"] == "high" for p in brief.get("energy", []))
    if wants_lift and m["lift_ratio"] < LIFT_RATIO:
        at = next(p["at_s"] for p in brief["energy"] if p["level"] == "high")
        fixes.append(f"add the lift at {at:g} s in the edit (volume, riser or hit): the track itself stays flat")
    v = "reject" if reasons else ("keep with note" if fixes else "keep")
    return {"bpm_used": bpm, "verdict": v, "fixes": fixes, "reasons": reasons}


def check(run, aid, key, file=None):
    import score
    plan = score.rj(run / "plan.json")
    a = next((x for x in plan["assets"] if x["id"] == aid), None)
    if not a or not is_music(a):
        sys.exit(f"ERROR  {aid} is not a music asset")
    brief = plan.get("music_brief")
    if not brief:
        sys.exit("ERROR  plan.json has no music_brief (Part 1 writes it with the concept)")
    scores = score.load_scores(run)
    t = next((x for x in scores.get(aid, {}).get("top", []) if x["key"] == key), None)
    if not t:
        sys.exit(f"ERROR  {key} is not in the top of {aid}: run 'score.py rank' first")
    if file:
        y = decode(Path(file) if Path(file).is_absolute() else run / file)
    else:
        c = score.candidates(run, aid)[key]
        urls = [u for u in (c.get("preview_url"), c.get("download_url")) if u]
        y = None
        with tempfile.TemporaryDirectory() as tmp:
            for u in urls:
                dest = Path(tmp) / ("track" + (Path(u.split("?")[0]).suffix or ".mp3"))
                if score.fetch(u, dest):
                    try:
                        y = decode(dest); break
                    except ValueError:
                        continue
        if y is None:
            sys.exit(f"ERROR  could not fetch audio for {key}: download it by hand and pass --file")
    m = measure(y, plan["length_s"])
    m.update(verdict(m, brief, plan["length_s"]))
    m["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    t["music"] = m
    score.wj(score.scores_path(run), scores)
    print(f"OK     {aid} {key}: {m['verdict']} ({m['bpm']} BPM, {m['duration_s']} s, loop {m['loop_similarity']}, "
          f"lift x{m['lift_ratio']})" + (f"; fixes: {'; '.join(m['fixes'])}" if m["fixes"] else "")
          + (f"; why: {'; '.join(m['reasons'])}" if m["reasons"] else ""))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("run"); c.add_argument("asset"); c.add_argument("key"); c.add_argument("--file")
    a = ap.parse_args(argv)
    return check(Path(a.run), a.asset, a.key, a.file)


if __name__ == "__main__":
    sys.exit(main())
