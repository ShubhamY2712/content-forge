---
name: compose-render
description: Step 15 of Content Forge Part 3 (Editor & sound) - mix the stems (music ducked under the voice, -16 LUFS), write edit_recipe.json (box, template and timing per asset), build the HyperFrames project with tools/compose.py (one scene per shot, our own templates), check it and render the master. Writes audio/mix.wav, compose/, edit.json and renders/master/. Use after voice-music.
---

# Compose and render (Editor & sound)

## Purpose

Turn the treated files, the voiceover, the music and the plan's made-in-edit layers into the master video. The recipe holds every creative choice (where each thing sits, when it enters, which template carries it); compose.py turns it into HyperFrames files the same way every time and refuses anything that would break the film (text outside the safe zone, text too small, a kit file with no place, a gap with nothing in it).

## Inputs

- `plan.json` (shots, layers, production notes, brand light), `treat.json`, `audio.json` and `words.json`, `generated.json` (fills, step 13), `sources.md` ("For the edit": words in each shot).
- `templates/hf/README.md`, `knowledge/motion_recipes.md`, `knowledge/platforms.md` (safe zones), `knowledge/truth_tags.md`.

## Steps

1. **Mix:** `py tools/audio.py mix <run>`. Voice at 0 dB, music −4 dB and ducked a further −10 dB under every voiced line (0.15 s ramps), SFX at their recipe level, the sum at −16 LUFS with true peak at most −1 dBTP (a smooth limiter only when needed). Change levels in `audio_recipe.json` `mix`.
2. **Write `edit_recipe.json`** (`py tools/compose.py` prints the keys):
   - `brand`: accent (the plan's brand light), ground, font (bundled fonts only, or one in `assets/fonts/`).
   - `assets.<id>`: `box` [x, y, w, h] for every text, kit file and graphic, taken from the production note's x/y ranges; `template` where the default is not right (packshots: `camera-move` with `hit_words` from the voiceover; graphics: `chart`, `ui-overlay`, `device-mockup`, `text-behind`); `in` / `out` inside the shot; `z` to put a glow behind the pack; `v` for template settings (README).
   - `assets.<id>.pack` on a `stock + real pack` clip: `box`, `in`, `out` of the real product over the stock one. The stock product must never show: open frames across the whole shot. The build stops without it.
   - `groups`: assets that make one graphic together (a proof card's bar, claim and source).
   - `extra`: per-shot layers the notes ask for that are not plan assets (labels on a diagram).
   - `stand_in`: what fills an AI asset until fill-gaps has made it (step 13), or for good when it falls back to the edit.
   - `cuts_on_beat`: true moves a cut to the music's beat when it is within 2 frames of one.
3. **Build:** `py tools/compose.py build <run>`. One scene per shot in `compose/compositions/`, the mix as one track, `edit.json` with every layer's box and time.
4. **Check:** `py tools/compose.py check <run>` (hyperframes check, telemetry off). Fix every error; weigh the warnings (a line on screen for less than its reading time, type under 28 px). "Too many timed elements in one file" is advice, not a fault.
5. **Look:** snapshot a frame per shot (`hyperframes snapshot --at <t,...>` inside `compose/`) before the full render; fix the recipe, rebuild.
6. **Render:** `py tools/compose.py render <run>` (`--draft` while iterating). The master goes to `renders/master/<brand>_idea<n>_<size>_<length>s.mp4`. Shots are rendered one by one into `renders/parts/` and joined, so after a change only the changed shots are rendered; the line it prints says which.
7. `py tools/validate.py <run>`: compose-render OK.

## Self-check before hand-back

- Every voiced line has its on-screen text or picture in the same shot; the CTA is on screen for its last 2 s or more.
- The real pack, logo and price are never covered, recoloured or cropped.
- The hook text is readable in the first second; no line leaves before its reading time.

## Mistakes to avoid

- Boxes copied from a 16:9 habit onto 9:16: keep text between x 65 and 888, y 288 and 1248 (strictest Meta and YouTube margins).
- A glow or light plate over the product (z above 30) that tints the pack, or one that is cut off on one frame: give it `v.fade_out` (0.2-0.3 s), not extra layers.
- Editing files in `compose/` by hand: they are rebuilt from the recipe every time.

## Example

boAt run (boat-2026-12-12): `edit_recipe.json` in the run. SH03 puts K04 in `camera-move` with a sweep on "Airdopes"; SH04 places K06 at [65, 420, 823, 680] on a ground of its own background colour (#F3FBFE) with four `extra` MIC labels where the baked ones were painted out; SH05 runs the `chart` waveform that flattens at 9.5 s; SH06 is a `proof-card` group of A23-A25; SH07 ends on the CTA button with no exit. A01 has a `stand_in` (blurred street photo with a vignette) until fill-gaps.

## Hand-back

`master: <file> (<length> s, <size>); scenes <n>, layers <n>; check: <errors> errors, <warnings> warnings (<kinds>); cuts moved to the beat: <n>; mix <lufs> LUFS / <tp> dBTP; stand-ins: <assets or none>`.
