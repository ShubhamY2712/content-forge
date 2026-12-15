# Music brief and music check

Music should hold one tempo and one style from the first second to the end card, and its energy should follow the edit: down under the voiceover, up at the end. Part 1 writes what the track must do; Part 2 measures every candidate track against it.

## The brief (Part 1, `plan.music_brief`)

Written by the Copywriter with the concept, checked by the Shot planner against the shot timings. Required whenever the plan has a music asset (L13 `Music (licensed)` / `Music (original)` / `Music (trending)`).

| Field | Example | Notes |
|---|---|---|
| `bpm` | `[96, 112]` | Range the edit can cut to; follow the shot rhythm (2 s shots at ~100 BPM land a cut every ~3 beats). |
| `mood` | `"confident, light, urban"` | 2-4 words. |
| `genre` | `"lo-fi hip hop"` | One genre; never "any". |
| `vocals` | `false` | Voice-free tracks only when there is a voiceover. |
| `energy` | see below | One point per section, in seconds from the start. |

`energy` is a list of `{ "at_s": 0, "level": "low" | "mid" | "high", "why": "..." }`, for example: low at 0 s (hook, voice on), mid at 6 s (problem), low at 12 s (voice carries the proof), **high at 16 s (end card, music lifts)**. `lift_at_s` is the first time the level steps up to `high`; when no point is `high`, the brief asks for no lift.

## The check (Part 2, `tools/music_check.py`)

Measured with librosa on the downloaded preview or file:

- **Tempo**: the track's BPM (also half or double time, whichever is nearest the range).
- **Length**: seconds; and whether a clean **loop point** exists (a bar where the sound repeats closely enough to loop without a jump).
- **Lift**: loudness (RMS) of the last quarter of the planned length against the rest.

| Result | When | Verdict |
|---|---|---|
| fits | BPM in range, long enough, lift present when asked | `keep` |
| fixable in the edit | BPM off by **15 % or less** (time-stretch); shorter than the ad **but loops cleanly**; **lift missing** (the edit adds it with volume, a riser or a hit) | `keep with note`: each fix goes to Part 3 as an edit note |
| not usable | BPM off by **more than 15 %**; shorter and **no clean loop**; **mood or genre wrong** (judged by Rights & scoring from the listen notes and tags) | `reject` |

The edit notes are written into the candidate (`music.fixes`) and shown in the Part 2 report next to the pick.
