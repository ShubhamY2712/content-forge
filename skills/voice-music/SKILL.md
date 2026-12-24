---
name: voice-music
description: Step 14 of Content Forge Part 3 (Editor & sound) - make the voiceover (Indic Parler, Kokoro fallback, each script line placed in its own window, word timings from Whisper), the music bed (tempo stretch within 15 %, loop, energy points, lift) and the sound effects (envelope, low-pass) as stems the length of the video, with tools/audio.py. Writes audio/, words.json and audio.json. Use after treat-assets.
---

# Voice and music (Editor & sound)

## Purpose

Give the edit three clean stems that already sit in time: a voiceover whose every line lands inside its shot, a music bed shaped to the brief's energy, and sound effects that follow the production note. Word timings (`words.json`) let captions and camera moves land on the spoken word; the beat grid lets cuts land on the music. Mixing, ducking and the −16 LUFS master happen at compose-render and final-review.

## Inputs

- `concept.json` (script: each line's voiceover and window), `plan.json` (length, music brief, audio assets and production notes), `sources.json` (audio picks and their music check), `state.json` (voice language).
- `knowledge/writing_guide.md`, `knowledge/music_brief.md`.

## Steps

1. **Write `audio_recipe.json`** (`py tools/audio.py` prints the keys):
   - `voice.say`: spoken forms of numbers, model names and web addresses ("800D" → "eight hundred D", "boat-lifestyle.com" → "boat lifestyle dot com"). The script itself is never changed.
   - `voice.speaker` / `voice.pace` (Indic Parler; English speakers Thoma or Mary), `voice.kokoro_voice` for the fallback.
   - `music.in_s` when the track's opening does not suit the first shot; `music.use: "backup"` when the pick fails.
   - `sfx.<asset>`: the production note as numbers: `start_s`, `end_s`, `points` ([seconds, dB] joined by straight lines), `lowpass_at` and `lowpass_hz`, fades.
2. **Run** `py tools/audio.py all <run>` (or `voice`, `music`, `sfx` alone).
   - Voice: every line is read on its own, trimmed and placed in its window. A take passes when every line ends 0.1 s or more before its window ends, the pace is at most 3.3 spoken words a second (Hindi, Hinglish 3.0), and Whisper hears the words meant. Tries in order: Indic Parler at the recipe pace, Parler fast-paced, a second fast-paced Parler read (Parler is random), Kokoro speed 1.0, Kokoro 1.15. In every Parler read a line that runs long is sped up by at most 12 % (pitch kept). If none passes it stops with the reasons: shorten the line through the Copywriter, never by cutting words yourself.
   - Music: tempo moved to the brief's range only when 15 % or less away (pitch kept), looped at 32, 16 or 8 beats when shorter than the video (a track that does not loop is refused), energy points low −9 dB / mid −4.5 dB / high 0 dB, +3 dB lift at the high point only when the music check found none, fade at the end. Beat times go into audio.json.
   - SFX: each picked sound effect, cut from `in_s`, shaped by its points, low-passed from `lowpass_at`, silent outside its span.
3. **Listen** to `audio/voice.wav`, `audio/music.wav` and each `audio/sfx_*.wav`. Check brand and product names, clipped first or last words, the music start and the lift on the end card. Fix the recipe and run that part again.
4. `py tools/validate.py <run>`: voice-music OK.

## Self-check before hand-back

- Every voiceover line in the script is in audio.json with its start and end inside its window; the engine and every try are recorded.
- The music's high-energy point lands where the brief says (the end card on most ads).
- No SFX plays where the note says it should be gone.

## Mistakes to avoid

- Writing spoken forms into the script, or shortening a line to make it fit.
- Accepting a take you have not listened to: Whisper can hear "boat" where the brand is "boAt" and still pass.
- Hand-editing audio.json or words.json.

## Example

boAt run (boat-2026-12-12):

```json
{"voice": {"speaker": "Thoma", "pace": "moderate", "kokoro_voice": "am_michael",
           "say": {"800D": "eight hundred D", "AI-ENx": "A I E N X", "TWS": "T W S", "boat-lifestyle.com": "boat lifestyle dot com"}},
 "sfx": {"A35": {"in_s": 5.0, "start_s": 0, "end_s": 13.0, "points": [[0, 0], [5.5, 0], [5.8, -8], [9.4, -8], [9.6, -18]],
                 "lowpass_at": 9.5, "lowpass_hz": 800, "fade_in": 0.2, "fade_out": 0.5}}}
```

The A35 points follow its note: full under SH01-SH02, ducked behind SH03-SH04, dropped −18 dB with a low-pass at 9.5 s as the AI Noise Reduction waveform flattens, gone by 13 s. The music (A34, 107.7 BPM, inside 104-112) needs no stretch or loop; its own lift carries the end card.

## Hand-back

`voice: <engine> (<tries> tries), <n> lines, slowest/fastest <wps>; music: <bpm in> -> <bpm out>, loop <beats or no>, lift added <yes/no>; sfx: <assets>; problems: <list or none>`.
