"""Part 3 voice-music: the voiceover, the music bed and the sound effects as stems the length of the video, plus the
word timings and the beat grid the edit uses, and the mix the edit plays (music ducked under the voice, -16 LUFS).

  python tools/audio.py voice <run>    script lines -> audio/voice.wav, words.json   (Indic Parler, Kokoro fallback)
  python tools/audio.py music <run>    music pick   -> audio/music.wav               (tempo, loop, energy, lift)
  python tools/audio.py sfx <run>      SFX picks    -> audio/sfx_<asset>.wav         (envelope, low-pass)
  python tools/audio.py mix <run>      stems     -> audio/mix.wav                  (duck, -16 LUFS, true peak -1 dBTP)
  python tools/audio.py all <run>

Voice: every voiceover line of concept.script is read on its own and placed inside its own window. A take passes when
every line ends at least 0.1 s before its window ends, its pace is not rushed (below),
and Whisper hears the words that were meant. Pace is script words / seconds of speech, at most 3.3 (English) or 3.0
(Hindi, Hinglish): the script's 2.5 / 2.2 words per second of window (writing_guide.md) leaves room for pauses. Tries, in order, until one passes: Indic Parler at the recipe pace,
Indic Parler fast-paced, a second fast-paced Parler read (Parler is random), Kokoro at speed 1.0, Kokoro at speed 1.15.
In every Parler read a line that runs long is sped up by at most 12 % (pitch kept) to fit its window. The engine used and every try are in audio.json.

audio_recipe.json (all optional; the Editor & sound writes it):
  {"voice": {"speaker": "Thoma", "pace": "moderate", "kokoro_voice": "am_michael", "say": {"800D": "eight hundred D"}},
   "music": {"use": "pick|backup", "in_s": 0},
   "mix": {"voice_db": 0, "music_db": -4, "duck_db": -10, "sfx_db": {"A35": -8}, "target_lufs": -16},
   "sfx": {"A35": {"in_s": 0, "start_s": 0, "end_s": 13.0, "points": [[0, 0], [5.5, 0], [5.8, -8]],
                   "lowpass_at": 9.5, "lowpass_hz": 800, "fade_in": 0.3, "fade_out": 0.5}}}
points are [seconds in the video, gain dB], joined by straight lines.
"""
import difflib, functools, hashlib, json, os, re, subprocess, sys, tempfile, traceback
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobs  # noqa: E402
from music_check import BPM_FIX, LIFT_RATIO, MUSIC_ASSETS, measure as _measure, nearest_bpm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
WPS = {"English": 3.3, "Hindi": 3.0, "Hinglish": 3.0}  # fastest clear ad read, measured on the speech itself
END_GAP, LEAD, MATCH = 0.1, 0.15, 0.6
MAX_TIGHTEN = 1.12  # a Parler line may be sped up this much (pitch kept) to fit its window
LEVEL_DB = {"low": -9.0, "mid": -4.5, "high": 0.0}
LIFT_DB, FADE_OUT_S = 3.0, 0.8


def measure(y, length_s):
    return _measure(y, length_s)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else None


def data_dir():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    return Path(os.environ.get("FORGE_DATA_DIR") or ROOT / "data")


def decode(path, sr=SR, channels=1, start=0.0, seconds=None, af=None):
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:g}", "-i", str(path)] + (["-t", f"{seconds:g}"] if seconds else []) + \
          (["-af", af] if af else []) + ["-ac", str(channels), "-ar", str(sr), "-f", "f32le", "-"]
    out = subprocess.run(cmd, capture_output=True, timeout=600)
    if out.returncode or not out.stdout:
        sys.exit(f"ERROR  ffmpeg could not read {path}: {out.stderr.decode(errors='ignore')[:300]}")
    y = np.frombuffer(out.stdout, dtype=np.float32)
    return y.reshape(-1, channels) if channels > 1 else y


def write(path, y):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, np.clip(y, -1, 1), SR, subtype="PCM_16")


def save_record(run, key, value):
    a = jload(run / "audio.json") or {}
    a[key] = value
    a["at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    (run / "audio.json").write_text(json.dumps(a, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ---- voice ------------------------------------------------------------------------------------------------------------

def speak_parler(lines, out_dir, voice):
    """Indic Parler-TTS runs in its own venv (venv-parler) through tools/tts_parler.py: one model load for all lines."""
    d = data_dir()
    py = d / "venv-parler" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    desc = (f"{voice['speaker']} speaks in a confident, clear Indian English voice at a {voice['pace']} pace with a moderate "
            "pitch. The recording is of very high quality, with the speaker's voice sounding clear and very close up.")
    outs = [Path(out_dir) / f"indic-parler_{voice['pace'].split()[0]}_{i}.wav" for i in range(len(lines))]
    job = Path(out_dir) / "parler_job.json"
    job.write_text(json.dumps({"description": desc, "lines": [l["say"] for l in lines], "outs": [str(o) for o in outs]}), encoding="utf-8")
    env = {**os.environ, "HF_HOME": str(d / "hf")}
    p = subprocess.run([str(py), str(ROOT / "tools" / "tts_parler.py"), str(job)], env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=1800)
    if p.returncode:
        sys.stderr.write(p.stderr)
        raise RuntimeError(f"Indic Parler failed: {(p.stderr.strip().splitlines() or ['no output'])[-1]}")
    return outs


def speak_kokoro(lines, out_dir, voice):
    os.environ.setdefault("HF_HOME", str(data_dir() / "hf"))
    from kokoro import KPipeline
    pipe, outs = KPipeline(lang_code="a"), []
    for i, l in enumerate(lines):
        chunks = [a.numpy() if hasattr(a, "numpy") else np.asarray(a) for _, _, a in pipe(l["say"], voice=voice["kokoro_voice"], speed=voice["speed"])]
        o = Path(out_dir) / f"kokoro_{voice['speed']:g}_{i}.wav"
        sf.write(o, np.concatenate(chunks), 24000)
        outs.append(o)
    return outs


ENGINES = {"indic-parler": speak_parler, "kokoro": speak_kokoro}


@functools.lru_cache(maxsize=1)
def whisper():
    os.environ.setdefault("HF_HOME", str(data_dir() / "hf"))
    from faster_whisper import WhisperModel
    return WhisperModel("small", device="cpu", compute_type="int8")


def transcribe(wav, text):
    """Word timings from faster-whisper (small, CPU int8: no CUDA libraries needed), biased to the script's spelling.
    The audio goes in as 16 kHz samples decoded by ffmpeg: faster-whisper's own decoder needs a newer PyAV."""
    segs, _ = whisper().transcribe(decode(wav, 16000), language="en", word_timestamps=True, initial_prompt=text)
    return [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)} for s in segs for w in (s.words or [])]


def norm_words(text):
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split()


def trim(y, db=-40.0):
    """Cut silence at both ends (keeps 30 ms either side)."""
    loud = np.flatnonzero(np.abs(y) > 10 ** (db / 20))
    if not len(loud):
        return y
    pad = int(0.03 * SR)
    return y[max(0, loud[0] - pad):loud[-1] + pad]


def take(run, lines, voice, lang, work):
    """Read every line with one engine and setting; returns (placed lines, problems)."""
    wavs = ENGINES[voice["engine"]](lines, work, voice)
    placed, problems = [], []
    for l, w in zip(lines, wavs):
        y = trim(decode(w))
        window = l["end_s"] - l["start_s"]
        tempo = 1.0
        if voice.get("tighten_max") and len(y) / SR > window - END_GAP:
            need = (len(y) / SR) / (window - END_GAP - 0.02)
            if need <= voice["tighten_max"]:
                tempo = round(need, 3)
                y = trim(decode(w, af=f"atempo={tempo}"))
        dur = len(y) / SR
        clean = Path(work) / f"{Path(w).stem}_clean.wav"
        write(clean, y)
        words = transcribe(clean, l["say"])
        heard = " ".join(x["w"] for x in words)
        ratio = max(difflib.SequenceMatcher(None, norm_words(heard), norm_words(t)).ratio() for t in (l["say"], l["text"]))
        wps = len(norm_words(l["text"])) / dur if dur else 0  # script words: a spelt-out "A I E N X" is one word
        if dur > window - END_GAP:
            problems.append(f"'{l['text']}' does not fit: {dur:.2f} s in a {window:g} s window")
        if wps > WPS.get(lang, 3.3):
            problems.append(f"'{l['text']}' is too fast: {wps:.2f} words/s")
        if ratio < MATCH:
            problems.append(f"'{l['text']}': what Whisper heard does not match ('{heard}')")
        start = l["start_s"] + max(0.0, min(LEAD, (window - END_GAP - dur) / 2))
        placed.append({"text": l["text"], "say": l["say"], "start": round(start, 3), "end": round(start + dur, 3),
                       "wps": round(wps, 2), "tempo": tempo, "y": y, "words": [{**x, "start": round(x["start"] + start, 3), "end": round(x["end"] + start, 3)} for x in words]})
    return placed, problems


def voice(run):
    run = Path(run)
    plan, concept, state = jload(run / "plan.json"), jload(run / "concept.json"), jload(run / "state.json") or {}
    rec = (jload(run / "audio_recipe.json") or {}).get("voice", {})
    lang = (state.get("settings") or {}).get("voice_language", "English")
    say = rec.get("say", {})
    lines = []
    for s in concept["script"]:
        if (s.get("voiceover") or "").strip():
            spoken = s["voiceover"]
            for k, v in say.items():
                spoken = spoken.replace(k, v)
            lines.append({"text": s["voiceover"], "say": spoken, "start_s": s["start_s"], "end_s": s["end_s"]})
    with tempfile.TemporaryDirectory() as work:
        v, settings, placed, tries = read(run, lines, rec, lang, work)
        track = np.zeros(int(round(plan["length_s"] * SR)), np.float32)
        out_dir = run / "audio" / "voice"
        out_dir.mkdir(parents=True, exist_ok=True)
        for i, l in enumerate(placed, 1):
            a = int(round(l["start"] * SR))
            seg = l.pop("y")[: len(track) - a]
            track[a:a + len(seg)] += seg
            write(out_dir / f"L{i:02d}.wav", seg)
            l["file"] = f"audio/voice/L{i:02d}.wav"
    write(run / "audio" / "voice.wav", track)
    (run / "words.json").write_text(json.dumps([{"line": i, "text": l["text"], "start": l["start"], "end": l["end"], "words": l.pop("words")}
                                                for i, l in enumerate(placed, 1)], indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    save_record(run, "voice", {"engine": v["engine"], "settings": settings, "file": "audio/voice.wav", "sha256": sha256(run / "audio/voice.wav"),
                               "lines": placed, "tries": tries})
    print(f"voice: {v['engine']}, {len(placed)} lines -> audio/voice.wav, words.json")


def read(run, lines, rec, lang, work):
    """Read the lines with each engine and setting in turn until one take passes; returns (voice, settings, placed lines, tries)."""
    base = {"speaker": rec.get("speaker", "Thoma"), "pace": rec.get("pace", "moderate"), "kokoro_voice": rec.get("kokoro_voice", "am_michael")}
    t = {"tighten_max": MAX_TIGHTEN}  # Parler is random: a third Parler read is a fresh sample, not a repeat
    attempts = [{**base, "engine": "indic-parler", **t}, {**base, "engine": "indic-parler", "pace": "fast-paced", **t},
                {**base, "engine": "indic-parler", "pace": "fast-paced", **t},
                {**base, "engine": "kokoro", "speed": 1.0}, {**base, "engine": "kokoro", "speed": 1.15}]
    tries = []
    for v in attempts:
        try:
            with jobs.slot(run, "gpu" if v["engine"] == "indic-parler" else "cpu", f"voice {v['engine']}"):
                placed, problems = take(run, lines, v, lang, work)
        except Exception as e:  # an engine that will not load or run counts as a failed try
            traceback.print_exc()  # the whole story goes to the log; audio.json keeps one line
            placed, problems = None, [f"{v['engine']} could not run: {str(e).strip().splitlines()[-1] if str(e).strip() else type(e).__name__}"[:400]]
        settings = {k: v[k] for k in ("speaker", "pace", "tighten_max") if v["engine"] == "indic-parler" and k in v} | ({"voice": v["kokoro_voice"], "speed": v["speed"]} if v["engine"] == "kokoro" else {})
        tries.append({"engine": v["engine"], "settings": settings, "problems": problems})
        print(f"{'OK' if not problems else 'RETRY':6} voice {v['engine']} {settings}" + "".join(f"\n        {p}" for p in problems))
        if not problems:
            return v, settings, placed, tries
    sys.exit("ERROR  no voice take passed: " + "; ".join(tries[-1]["problems"]))


# ---- music ------------------------------------------------------------------------------------------------------------

def envelope(n, points):
    """Gain per sample from [(seconds, dB), ...] joined by straight lines (held before the first and after the last)."""
    t = np.arange(n) / SR
    xs, dbs = zip(*sorted(points))
    return (10 ** (np.interp(t, xs, dbs) / 20)).astype(np.float32)


def beat_grid(mono, beat_s, length_s):
    """Beat times in the video: librosa's tracked beats (they follow the real tempo, which drifts from the rounded BPM),
    carried back over a quiet intro at their own spacing; a plain grid from the onset phase when tracking finds too few."""
    import librosa
    _, b = librosa.beat.beat_track(y=mono[::2].astype(np.float32), sr=SR // 2, units="time")
    b = b[b < length_s]
    if len(b) >= 8:
        step = float(np.median(np.diff(b)))
        lead = np.arange(b[0] - step, -1e-9, -step)[::-1]
        return [round(float(x), 3) for x in np.concatenate([lead, b])]
    phase = beat_phase(mono, beat_s)
    return [round(phase + k * beat_s, 3) for k in range(int(length_s / beat_s) + 1) if phase + k * beat_s < length_s]


def beat_phase(mono, beat_s):
    """Where the beats fall: the offset (0 to one beat) whose grid lands on the most onset strength."""
    import librosa
    sr, hop = SR // 2, 256
    env = librosa.onset.onset_strength(y=mono[::2].astype(np.float32), sr=sr, hop_length=hop)
    t = librosa.frames_to_time(np.arange(len(env)), sr=sr, hop_length=hop)
    phases = np.arange(0, beat_s, 0.005)
    scores = [np.interp(np.arange(p, t[-1], beat_s), t, env).sum() for p in phases]
    return float(phases[int(np.argmax(scores))]) if np.max(scores) > 0 else 0.0


def music(run):
    run = Path(run)
    plan, sources = jload(run / "plan.json"), jload(run / "sources.json")
    rec = (jload(run / "audio_recipe.json") or {}).get("music", {})
    a = next((x for x in plan["assets"] if x.get("asset") in MUSIC_ASSETS), None)
    if not a:
        print("music: no music asset in the plan"); return
    use = rec.get("use", "pick")
    src = sources["assets"][a["id"]][use]
    path, L, brief = run / src["file"], plan["length_s"], plan["music_brief"]
    m = measure(decode(path, 22050), L)
    lo, hi = brief["bpm"]
    bpm, dist = nearest_bpm(m["bpm"], lo, hi)
    if dist(bpm) > BPM_FIX:
        sys.exit(f"ERROR  {a['id']}: tempo {bpm:g} BPM is more than {BPM_FIX:.0%} outside {lo}-{hi}: pick another track")
    target = min(max(bpm, lo), hi)
    stretch = round(target / bpm, 4)
    y = decode(path, channels=2, start=float(rec.get("in_s", 0)), af=f"atempo={stretch}" if stretch != 1 else None)
    dur, beat_s = len(y) / SR, 60.0 / target
    loop_beats = None
    if dur < L:
        if not m["loops"]:
            sys.exit(f"ERROR  {a['id']}: track is {dur:.1f} s, the video {L:g} s, and it does not loop cleanly: pick another track")
        loop_beats = next((n for n in (32, 16, 8) if n * beat_s <= dur), None)
        if not loop_beats:
            sys.exit(f"ERROR  {a['id']}: track is shorter than 8 beats: pick another track")
        phrase, xf = int(round(loop_beats * beat_s * SR)), int(0.05 * SR)
        seg, out = y[:phrase + xf], y[:phrase].copy()
        ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
        while len(out) < L * SR:
            out[-xf:] = out[-xf:] * (1 - ramp) + seg[:xf] * ramp
            out = np.concatenate([out, seg[xf:phrase]])
        y = out
    n = int(round(L * SR))
    y = y[:n]
    pts, prev = [], None
    for e in sorted(brief.get("energy", []), key=lambda e: e["at_s"]):
        lvl = LEVEL_DB[e["level"]]
        pts += [(e["at_s"], lvl)] if prev is None else [(e["at_s"], prev), (e["at_s"] + 0.5, lvl)]
        prev = lvl
    lift = m["lift_ratio"] < LIFT_RATIO
    g = envelope(n, pts or [(0, 0)])
    if lift:  # no natural lift: add one where the brief goes high (else the last quarter)
        at = next((e["at_s"] for e in brief.get("energy", []) if e["level"] == "high"), L * 0.75)
        g *= envelope(n, [(at, 0.0), (at + 0.5, LIFT_DB)])
        pts = sorted(pts + [(at, float(np.interp(at, *zip(*pts))) if pts else 0.0)])
    g *= np.clip(np.arange(n)[::-1] / (FADE_OUT_S * SR), 0, 1).astype(np.float32)   # fade out at the end
    g *= np.clip(np.arange(n) / (0.05 * SR), 0, 1).astype(np.float32)               # no click at the start
    y = y * g[:, None]
    out = run / "audio" / "music.wav"
    write(out, y)
    beats = beat_grid(y.mean(axis=1), beat_s, L)
    save_record(run, "music", {"asset": a["id"], "use": use, "source": src["file"], "in_s": float(rec.get("in_s", 0)), "file": "audio/music.wav", "sha256": sha256(out),
                               "bpm_in": m["bpm"], "bpm_out": target, "stretch": stretch, "loop_beats": loop_beats, "lift_added": lift,
                               "energy": [[round(t, 3), round(d, 2)] for t, d in pts], "beats": beats})
    print(f"music: {a['id']} {m['bpm']:g} -> {target:g} BPM (x{stretch:g}), loop {loop_beats or 'no'}, lift added: {lift}")


# ---- sound effects ----------------------------------------------------------------------------------------------------

def sfx(run):
    from scipy.signal import butter, sosfilt
    run = Path(run)
    plan, sources = jload(run / "plan.json"), jload(run / "sources.json")
    recipe = (jload(run / "audio_recipe.json") or {}).get("sfx", {})
    L, n, done = plan["length_s"], int(round(plan["length_s"] * SR)), []
    for a in plan["assets"]:
        s = (sources.get("assets") or {}).get(a["id"]) or {}
        if not a["layer"].startswith("L13") or a.get("asset") in MUSIC_ASSETS | {"Voice-over"} or s.get("status") != "picked":
            continue
        r = {"in_s": 0.0, "start_s": 0.0, "end_s": L, "points": [[0, 0]], "lowpass_at": None, "lowpass_hz": 800,
             "fade_in": 0.3, "fade_out": 0.5, **recipe.get(a["id"], {})}
        span = r["end_s"] - r["start_s"]
        y = decode(run / s["pick"]["file"], channels=2, start=r["in_s"], seconds=span)
        y = np.vstack([y, np.zeros((max(0, int(span * SR) - len(y)), 2), np.float32)])[: int(span * SR)]
        track = np.zeros((n, 2), np.float32)
        a0 = int(round(r["start_s"] * SR))
        track[a0:a0 + len(y)] = y[: n - a0]
        if r["lowpass_at"] is not None:
            wet = sosfilt(butter(4, r["lowpass_hz"], fs=SR, output="sos"), track, axis=0).astype(np.float32)
            mix = np.clip((np.arange(n) / SR - r["lowpass_at"]) / 0.2 + 0.5, 0, 1)[:, None]
            track = track * (1 - mix) + wet * mix
        t = np.arange(n) / SR
        fade = np.clip((t - r["start_s"]) / max(r["fade_in"], 1e-3), 0, 1) * np.clip((r["end_s"] - t) / max(r["fade_out"], 1e-3), 0, 1)
        track *= (envelope(n, r["points"]) * fade.astype(np.float32))[:, None]
        out = run / "audio" / f"sfx_{a['id']}.wav"
        write(out, track)
        done.append({"asset": a["id"], "source": s["pick"]["file"], "file": f"audio/sfx_{a['id']}.wav", "sha256": sha256(out),
                     "settings": {k: r[k] for k in ("in_s", "start_s", "end_s", "points", "lowpass_at", "lowpass_hz", "fade_in", "fade_out")}})
        print(f"sfx: {a['id']} {r['start_s']:g}-{r['end_s']:g} s" + (f", low-pass from {r['lowpass_at']:g} s" if r["lowpass_at"] is not None else ""))
    save_record(run, "sfx", done)


# ---- mix --------------------------------------------------------------------------------------------------------------

def true_peak_db(y):
    """Peak of the 4x-oversampled signal (close to a true-peak meter)."""
    from scipy.signal import resample_poly
    up = resample_poly(y, 4, 1, axis=0)
    return float(20 * np.log10(np.max(np.abs(up)) + 1e-12))


def limit(y, ceiling_db=-1.2):
    """Smooth peak limiter: gain follows the oversampled peak envelope (5 ms attack, 80 ms release), no hard clips."""
    from scipy.signal import resample_poly
    ceiling = 10 ** (ceiling_db / 20)
    env = np.max(np.abs(resample_poly(y, 4, 1, axis=0)), axis=1).reshape(-1, 4).max(axis=1)[: len(y)]
    need = np.minimum(1.0, ceiling / np.maximum(env, 1e-9))
    a, r = np.exp(-1 / (0.005 * SR)), np.exp(-1 / (0.08 * SR))
    g, cur = np.empty_like(need), 1.0
    for i in range(len(need) - 1, -1, -1):  # backwards pass: gain drops before the peak arrives (look-ahead)
        cur = need[i] if need[i] < cur else a * cur + (1 - a) * need[i]
        g[i] = cur
    for i in range(1, len(g)):              # forwards pass: slow release after it
        g[i] = min(g[i], r * g[i - 1] + (1 - r) * 1.0) if g[i] >= g[i - 1] else g[i]
    return y * g[:, None].astype(np.float32)


def stem(path, n):
    """A stem as stereo samples, cut or padded with silence to n."""
    y, sr = sf.read(path, dtype="float32", always_2d=True)
    y = np.repeat(y, 2, axis=1) if y.shape[1] == 1 else y[:, :2]
    return np.vstack([y, np.zeros((max(0, n - len(y)), 2), np.float32)])[:n]


def mix(run):
    run = Path(run)
    a, n = jload(run / "audio.json") or {}, int(round(jload(run / "plan.json")["length_s"] * SR))
    rec = mixdown(run, stem(run / a["voice"]["file"], n) if "voice" in a else None, stem(run / a["music"]["file"], n) if "music" in a else None,
                  {s["asset"]: stem(run / s["file"], n) for s in a.get("sfx", [])}, jload(run / "words.json") or [], n, "audio/mix.wav")
    save_record(run, "mix", rec)


def mixdown(run, voice, music, sfx, words, n, rel):
    """Voice + ducked music + SFX (stereo samples) into the file `rel` at -16 LUFS integrated, true peak at most -1 dBTP."""
    import pyloudnorm as pyln
    r = {"voice_db": 0.0, "music_db": -4.0, "duck_db": -10.0, "sfx_db": {}, "target_lufs": -16.0,
         **(jload(run / "audio_recipe.json") or {}).get("mix", {})}
    out = np.zeros((n, 2), np.float32)
    if voice is not None:
        out += voice * 10 ** (r["voice_db"] / 20)
    if music is not None:
        pts = [(0, 0.0)]
        for l in words:  # duck under every voiced line, 0.15 s ramps
            pts += [(max(0, l["start"] - 0.15), 0.0), (l["start"], r["duck_db"]), (l["end"], r["duck_db"]), (l["end"] + 0.25, 0.0)]
        out += music * (10 ** (r["music_db"] / 20) * envelope(n, pts))[:, None]
    for aid, y in sfx.items():
        out += y * 10 ** (r["sfx_db"].get(aid, -6.0) / 20)
    meter = pyln.Meter(SR)
    out *= 10 ** ((r["target_lufs"] - meter.integrated_loudness(out)) / 20)
    if true_peak_db(out) > -1.0:
        out = limit(out)
        out *= 10 ** ((r["target_lufs"] - meter.integrated_loudness(out)) / 20)
        out = limit(out)
    f = run / rel
    write(f, out)
    y, _ = sf.read(f, dtype="float32", always_2d=True)
    lufs, tp = round(float(meter.integrated_loudness(y)), 2), round(true_peak_db(y), 2)
    print(f"mix: {lufs} LUFS, true peak {tp} dBTP -> {rel}")
    return {"file": rel, "sha256": sha256(f), "lufs": lufs, "true_peak_db": tp,
            "settings": {k: r[k] for k in ("voice_db", "music_db", "duck_db", "sfx_db", "target_lufs")}}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("voice", "music", "sfx", "mix", "all"):
        print(__doc__); sys.exit(1)
    cmd, run = sys.argv[1], sys.argv[2]
    for f in ((voice, music, sfx, mix) if cmd == "all" else ({"voice": voice, "music": music, "sfx": sfx, "mix": mix}[cmd],)):
        f(run)
