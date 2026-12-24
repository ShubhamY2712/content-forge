"""Part 3 step 3: voice-music (tools/audio.py). TTS engines and the transcriber are replaced by stand-ins that
write tones of a chosen length; music and SFX processing run for real on generated audio."""
import json, shutil, subprocess, sys

import numpy as np
import pytest
import soundfile as sf

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402
try:
    import audio  # noqa: E402
except ImportError:  # before step 3 is built
    audio = None

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
SR = 48000


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def wj(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(d), encoding="utf-8")


def tone(path, seconds, freq=220.0, sr=SR, stereo=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(seconds * sr)) / sr
    y = 0.3 * np.sin(2 * np.pi * freq * t).astype(np.float32)
    sf.write(path, np.stack([y, y], 1) if stereo else y, sr)
    return path


SCRIPT = [{"start_s": 0, "end_s": 2.5, "voiceover": "Important call. Peak commute noise."},
          {"start_s": 2.5, "end_s": 5.5, "voiceover": "Every call becomes a shouting match."},
          {"start_s": 5.5, "end_s": 8.5, "voiceover": "Not with boAt Airdopes Prime 800D."},
          {"start_s": 8.5, "end_s": 10.0, "voiceover": ""}]


@pytest.fixture
def run(tmp_path, monkeypatch):
    r = tmp_path / "run"
    tone(r / "assets/originals/A34_pick.wav", 30, 330, stereo=True)
    tone(r / "assets/originals/A35_pick.wav", 30, 3000, stereo=True)
    wj(r / "state.json", {"part": 3, "status": "running", "settings": {"voice_language": "English"}})
    wj(r / "concept.json", {"script": SCRIPT})
    wj(r / "plan.json", {"length_s": 10, "shots": [{"id": "SH01", "start_s": 0, "end_s": 10}],
                         "music_brief": {"bpm": [104, 112], "mood": "m", "genre": "g", "vocals": False,
                                         "energy": [{"at_s": 0, "level": "low", "why": ""}, {"at_s": 6, "level": "high", "why": ""}]},
                         "assets": [{"id": "A33", "shot": "ALL", "layer": "L13 Audio", "asset": "Voice-over", "route": "made in edit"},
                                    {"id": "A34", "shot": "ALL", "layer": "L13 Audio", "asset": "Music (licensed)", "route": "stock as-is"},
                                    {"id": "A35", "shot": "ALL", "layer": "L13 Audio", "asset": "Ambient sound", "route": "stock edited"}]})
    wj(r / "sources.json", {"assets": {
        "A34": {"status": "picked", "pick": {"key": "mixkit:1", "media": "audio", "file": "assets/originals/A34_pick.wav", "music": {"bpm": 107.0}}},
        "A35": {"status": "picked", "pick": {"key": "freesound:2", "media": "audio", "file": "assets/originals/A35_pick.wav"}}}})
    return r


def natural(line, voice):
    """About 2.8 words a second: a clear ad read."""
    return 0.36 * len(line["say"].split())


class FakeTTS:
    """Each engine writes a tone whose length is set per call; records the texts it was asked to say."""
    def __init__(self, lengths):
        self.lengths, self.calls = lengths, []

    def __call__(self, lines, out_dir, voice):
        self.calls.append(([l["say"] for l in lines], dict(voice)))
        return [tone(Path(out_dir) / f"{voice['engine']}_{i}.wav", self.lengths(l, voice), 24000) for i, l in enumerate(lines)]


def fake_transcribe(wav, text):
    """Words spread evenly over the tone: what Whisper would return for a clean read of `text`."""
    d = sf.info(str(wav)).duration
    ws = text.replace(".", "").split()
    return [{"w": w, "start": round(i * d / len(ws), 3), "end": round((i + 1) * d / len(ws), 3)} for i, w in enumerate(ws)]


def use(monkeypatch, parler, kokoro=None, transcribe=fake_transcribe):
    monkeypatch.setattr(audio, "ENGINES", {"indic-parler": parler, "kokoro": kokoro or FakeTTS(natural)})
    monkeypatch.setattr(audio, "transcribe", transcribe)


def test_voice_lines_are_placed_in_their_windows(run, monkeypatch):
    use(monkeypatch, FakeTTS(natural))
    audio.voice(run)
    a = rj(run / "audio.json")
    assert validate.schema_errors(a, "audio") == []
    v = a["voice"]
    assert v["engine"] == "indic-parler" and len(v["lines"]) == 3  # the empty line is skipped
    for line, s in zip(v["lines"], SCRIPT):
        assert s["start_s"] <= line["start"] and line["end"] <= s["end_s"] - 0.1
    track, sr = sf.read(run / v["file"])
    assert abs(len(track) / sr - 10) < 0.01
    words = rj(run / "words.json")
    assert words[0]["words"][0]["start"] == pytest.approx(v["lines"][0]["start"], abs=0.01)  # absolute times


def test_say_map_changes_what_is_spoken_not_the_script(run, monkeypatch):
    tts = FakeTTS(natural)
    use(monkeypatch, tts)
    wj(run / "audio_recipe.json", {"voice": {"say": {"800D": "eight hundred D"}}})
    audio.voice(run)
    assert tts.calls[0][0][2] == "Not with boAt Airdopes Prime eight hundred D."
    assert rj(run / "audio.json")["voice"]["lines"][2]["text"] == "Not with boAt Airdopes Prime 800D."


def test_too_long_line_retries_faster_then_falls_back_to_kokoro(run, monkeypatch):
    parler = FakeTTS(lambda l, v: 3.4 if "shouting" in l["say"] else natural(l, v))  # too long even sped up 12 %
    kokoro = FakeTTS(lambda l, v: natural(l, v) if v.get("speed", 1) > 1 else 2.95)
    use(monkeypatch, parler, kokoro)
    audio.voice(run)
    v = rj(run / "audio.json")["voice"]
    assert v["engine"] == "kokoro"
    assert [t["engine"] for t in v["tries"]] == ["indic-parler"] * 3 + ["kokoro"] * 2
    assert "fast" in parler.calls[1][1]["pace"] and all(c[1]["tighten_max"] == audio.MAX_TIGHTEN for c in parler.calls)


def test_garbled_read_counts_as_a_failed_try(run, monkeypatch):
    def garble(wav, text):
        return fake_transcribe(wav, "something else entirely" if "indic" in Path(wav).name else text)
    use(monkeypatch, FakeTTS(natural), FakeTTS(natural), garble)
    audio.voice(run)
    v = rj(run / "audio.json")["voice"]
    assert v["engine"] == "kokoro" and any("does not match" in n for t in v["tries"] for n in t["problems"])


def test_nothing_fits_stops_with_the_reason(run, monkeypatch):
    use(monkeypatch, FakeTTS(lambda l, v: 5.0), FakeTTS(lambda l, v: 5.0))
    with pytest.raises(SystemExit, match="does not fit"):
        audio.voice(run)


def rms(y, sr, a, b):
    seg = y[int(a * sr):int(b * sr)]
    seg = seg.mean(axis=1) if seg.ndim == 2 else seg
    return float(np.sqrt(np.mean(seg ** 2)) + 1e-12)


def test_music_is_stretched_only_within_15_percent(run, monkeypatch):
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 100.0, "loops": True, "lift_ratio": 1.4, "duration_s": 30})
    audio.music(run)
    m = rj(run / "audio.json")["music"]
    assert m["bpm_in"] == 100.0 and m["bpm_out"] == 104 and m["stretch"] == pytest.approx(1.04, abs=0.001)
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 130.0, "loops": True, "lift_ratio": 1.4, "duration_s": 30})
    with pytest.raises(SystemExit, match="15%"):
        audio.music(run)


def test_short_track_is_looped_to_length(run, monkeypatch):
    tone(run / "assets/originals/A34_pick.wav", 6, 330, stereo=True)
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 108.0, "loops": True, "lift_ratio": 1.4, "duration_s": 6})
    audio.music(run)
    m = rj(run / "audio.json")["music"]
    y, sr = sf.read(run / m["file"])
    assert abs(len(y) / sr - 10) < 0.01 and m["loop_beats"] in (8, 16, 32)
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 108.0, "loops": False, "lift_ratio": 1.4, "duration_s": 6})
    with pytest.raises(SystemExit, match="does not loop"):
        audio.music(run)


def test_energy_points_and_missing_lift(run, monkeypatch):
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 108.0, "loops": True, "lift_ratio": 1.0, "duration_s": 30})
    audio.music(run)
    m = rj(run / "audio.json")["music"]
    assert m["lift_added"] is True
    y, sr = sf.read(run / m["file"])
    assert rms(y, sr, 7, 8.5) > 1.8 * rms(y, sr, 1, 5)  # high energy from 6 s, low before
    assert rms(y, sr, 9.95, 10) < rms(y, sr, 7, 8)       # fades at the end
    assert len(m["beats"]) > 10 and all(0 <= b < 10 for b in m["beats"])


def test_sfx_follows_its_envelope_and_low_pass(run, monkeypatch):
    wj(run / "audio_recipe.json", {"sfx": {"A35": {"end_s": 8.0, "points": [[0, 0], [3, 0], [3.5, -12]], "lowpass_at": 5.0, "fade_out": 0.5}}})
    audio.sfx(run)
    s = rj(run / "audio.json")["sfx"][0]
    y, sr = sf.read(run / s["file"])
    assert abs(len(y) / sr - 10) < 0.01
    assert rms(y, sr, 4, 4.9) < 0.4 * rms(y, sr, 1, 2.5)   # -12 dB after 3.5 s
    assert rms(y, sr, 6, 7) < 0.2 * rms(y, sr, 4, 4.9)     # 3 kHz tone mostly gone after the low-pass
    assert rms(y, sr, 8.6, 10) < 1e-4                       # silent after its end


def test_validate_audio_step(run, monkeypatch):
    p = rj(run / "plan.json")
    assert validate.audio_status(p, run)[1] == ["audio.json (run tools/audio.py voice|music|sfx)"]
    use(monkeypatch, FakeTTS(natural))
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 108.0, "loops": True, "lift_ratio": 1.4, "duration_s": 30})
    audio.voice(run); audio.music(run); audio.sfx(run)
    assert validate.audio_status(p, run) == ([], [])
    (run / "audio/voice.wav").write_bytes(b"x")
    errs, _ = validate.audio_status(p, run)
    assert any("voice" in e and "changed" in e for e in errs)


def test_beat_grid_follows_the_music_not_zero(run, monkeypatch):
    y = np.zeros(int(30 * SR), np.float32)
    beat = 60 / 108
    for k in range(int(29 / beat)):
        a = int((0.25 + k * beat) * SR)
        y[a:a + 400] = np.hanning(400) * 0.9
    sf.write(run / "assets/originals/A34_pick.wav", np.stack([y, y], 1), SR)
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 108.0, "loops": True, "lift_ratio": 1.4, "duration_s": 30})
    audio.music(run)
    beats = rj(run / "audio.json")["music"]["beats"]
    assert beats[0] == pytest.approx(0.25, abs=0.03) and beats[1] - beats[0] == pytest.approx(beat, abs=0.002)


def test_an_engine_that_will_not_load_is_a_failed_try(run, monkeypatch):
    def broken(lines, out_dir, voice):
        raise ImportError("No module named 'parler_tts'")
    use(monkeypatch, broken, FakeTTS(natural))
    audio.voice(run)
    v = rj(run / "audio.json")["voice"]
    assert v["engine"] == "kokoro" and "could not run" in v["tries"][0]["problems"][0]


def test_transcribe_hands_whisper_samples_not_a_file(tmp_path, monkeypatch):
    """faster-whisper's own file decoder needs a newer PyAV than the PC has: give it 16 kHz samples instead."""
    seen = {}

    class Word:
        def __init__(self, w, a, b):
            self.word, self.start, self.end = w, a, b

    class Seg:
        words = [Word(" Hello", 0.1, 0.4), Word(" there", 0.45, 0.8)]

    class Model:
        def transcribe(self, audio_in, **kw):
            seen["audio"] = audio_in
            return [Seg()], None

    monkeypatch.setattr(audio, "whisper", lambda: Model())
    w = tone(tmp_path / "x.wav", 1.0)
    words = audio.transcribe(w, "Hello there")
    assert isinstance(seen["audio"], np.ndarray) and abs(len(seen["audio"]) - 16000) < 50
    assert words == [{"w": "Hello", "start": 0.1, "end": 0.4}, {"w": "there", "start": 0.45, "end": 0.8}]


def test_pace_counts_script_words_not_spelt_out_letters(run, monkeypatch):
    wj(run / "concept.json", {"script": [{"start_s": 0, "end_s": 4.5, "voiceover": "Four AI-ENx mics keep calls clear."}]})
    wj(run / "audio_recipe.json", {"voice": {"say": {"AI-ENx": "A I E N X"}}})
    use(monkeypatch, FakeTTS(lambda l, v: 3.0))  # 7 script words (ai enx split) in 3.0 s = 2.3/s; 10 spoken = 3.3/s
    audio.voice(run)
    line = rj(run / "audio.json")["voice"]["lines"][0]
    assert line["wps"] == pytest.approx(7 / 3.0, abs=0.05)


def test_parler_take_that_runs_a_little_long_is_tightened_before_kokoro(run, monkeypatch):
    """A Parler line that overruns by up to 12 % is sped up (pitch kept) in the same take, not sent to Kokoro."""
    parler = FakeTTS(lambda l, v: 3.2 if "shouting" in l["say"] else natural(l, v))  # needs 3.2/2.9 = 1.10x
    use(monkeypatch, parler, FakeTTS(natural))
    audio.voice(run)
    v = rj(run / "audio.json")["voice"]
    assert v["engine"] == "indic-parler" and v["settings"]["tighten_max"] == audio.MAX_TIGHTEN
    assert [t["engine"] for t in v["tries"]] == ["indic-parler"]
    line = v["lines"][1]
    assert line["end"] <= 5.5 - 0.1 and line["tempo"] == pytest.approx(3.2 / 2.9, abs=0.02)
    assert all(l["tempo"] == 1.0 for i, l in enumerate(v["lines"]) if i != 1)


def test_more_than_12_percent_too_long_is_not_tightened(run, monkeypatch):
    parler = FakeTTS(lambda l, v: 3.4 if "shouting" in l["say"] else natural(l, v))  # would need 1.17x
    use(monkeypatch, parler, FakeTTS(natural))
    audio.voice(run)
    assert rj(run / "audio.json")["voice"]["engine"] == "kokoro"


def test_mix_hits_minus_16_lufs_with_headroom_and_ducks_music(run, monkeypatch):
    import pyloudnorm as pyln
    use(monkeypatch, FakeTTS(natural))
    monkeypatch.setattr(audio, "measure", lambda y, length: {"bpm": 108.0, "loops": True, "lift_ratio": 1.4, "duration_s": 30})
    audio.voice(run); audio.music(run); audio.sfx(run)
    audio.mix(run)
    m = rj(run / "audio.json")["mix"]
    y, sr = sf.read(run / m["file"], always_2d=True)
    assert abs(pyln.Meter(sr).integrated_loudness(y) - (-16)) < 0.5 and m["true_peak_db"] <= -1.0
    assert validate.schema_errors(rj(run / "audio.json"), "audio") == []
    # the music under a voiced line is about 10 dB below the music where nobody speaks (stems compared, not the sum)
    words = rj(run / "words.json")
    mus, _ = sf.read(run / "audio/music.wav", always_2d=True)
    env = audio.envelope(len(mus), [(0, 0.0)] + [p for l in words for p in ((max(0, l["start"] - 0.15), 0.0), (l["start"], -10.0), (l["end"], -10.0), (l["end"] + 0.25, 0.0))])
    mid = words[0]["start"] + 0.3
    assert 20 * np.log10(env[int(mid * SR)]) == pytest.approx(-10, abs=0.1)
