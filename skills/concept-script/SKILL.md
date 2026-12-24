---
name: concept-script
description: Step 3 of Content Forge Part 1 (Copywriter) - write three distinct concepts, 2-3 sound-off hooks, a timed script (visual, voiceover, on-screen text per beat) that fits its seconds, the language plan and ad copy, using only sourced facts. Use after strategy.json is written, to produce concept.json.
---

# Concept and script (Copywriter)

## Purpose

The script is the spine of the plan: the Shot planner cuts it into shots and Part 3 times the voice to it. It must fit the length exactly, sound like a person, and say only what can be proven.

## Inputs

- `knowledge/writing_guide.md` (read it fully before writing); `knowledge/hook_formulas.md` (fourteen hook shapes and how a hook is scored).
- `brief.json`, `strategy.json` (proof points in order = F01, F02 ...), `state.json` (voiceover language, style).
- `knowledge/styles.json`: the run's style; `knowledge/music_brief.md` when the video has music.
- Content Radar run: the idea in `recommendations.json`; the based-on creatives' `analysis/<id>.json` and transcripts in `creatives.json` (what their hooks said, how long their lines ran).

## Steps

1. **Three concepts** A, B, C (`concepts`), written for the run's style (a stylised look can exaggerate; Cinematic stays real): A = the idea done well; B and C = real alternatives that change the angle, structure or emotion. Each: `title` (2-5 words), `summary` (2-3 sentences: what happens, beginning to end), `why` (why it works for this audience, and what makes it hard if anything), `radar_refs`. Set `chosen` to your recommendation; the Creative Director confirms it.
2. **Hooks** H1-H3 (`hooks`, 2 or 3): draft 6-8 in different shapes from `hook_formulas.md`, score them with `py tools/hook_score.py --text "<line>"`, keep the best. The score is a second opinion: Radar evidence and the first picture come first. Each: `on_screen` (7 words or fewer, readable in one second, inside the safe zone), `visual` (what the first frame shows without the words), `spoken` if the voice starts at 0 s, `radar_refs`. Set `chosen_hook` to your pick.
3. **Script** for the chosen concept and hook (`script`), one line per beat, beats named from `knowledge/radar/breakdown.json` ("SH1 Hook", "SH2 Context / problem" ...), back to back from 0 to the brief's `length_s`:
   - `start_s`, `end_s`, `visual` (what we see), `voiceover`, `on_screen_text`, `fact_refs`.
   - **Pace:** English up to 2.5 words per second, Hindi or Hinglish up to 2.2, per line (validate checks). Leave about 0.3 s of air where cuts land. If it does not fit, cut words.
   - **Facts:** any number, rating, ranking, spec or price carries its F id. No F id, no number.
   - **CTA:** the last beat is at least 2 s; the CTA is said and shown together if the plan has a voice.
   - **Words carry the picture:** each line's `voiceover` and `on_screen_text` travel with the shots they fall in (plan.md shows them per shot, and Part 2 sources against them), so write lines a viewer can match to what is on screen at that moment.
4. **Language plan** (`language_plan`): `voiceover` = the run setting; `on_screen` = the language of the text; `notes` = script choices (Hinglish in Roman script, product words kept in English, how numbers are written and spoken).
4a. **Music mood** (when the video has music): add to `language_plan.notes` one line the Shot planner turns into the music brief: mood (2-4 words), genre, tempo feel, and where the music should dip under the voice and lift (usually the end card). One tempo and one style from start to end.
5. **Ad copy** (`ad_copy`): `primary_text` (the first 125 characters carry one benefit, one proof, one CTA) and `headline` (40 characters or fewer).
6. Read every line aloud at speed. Rewrite anything that sounds like an ad generator. Then `py tools/validate.py <run> concept.json` until OK (it checks hook length, pace per line and the CTA beat).
7. **WARN lines** in that output are the hook scores and the human check (banned words, "it's not X, it's Y", one-word triplets, empty superlatives, numbers without a source). They never block. Fix each one, or keep the line and give the reason in the hand-back; an unsourced number or ranking is always fixed. The Creative Director sees the scores in `plan.md` and the report.

## Self-check before hand-back

- Are B and C genuinely different from A?
- Does the chosen hook work with the sound off?
- Does every number have an F id? Is any "never write" word left?

## Mistakes to avoid

- Three versions of one concept. A hook over 7 words. Voiceover that only fits if read fast.
- On-screen text and voiceover saying different things. Hinglish in Devanagari, or translated product names.
- Naming a competitor; a superlative without a sourced fact.

## Example

`knowledge/examples/run/concept.json`.

## Hand-back

`concept.json OK; recommended concept <X> "<title>", hook <Hn> "<text>"; voiceover <n> words in <s> s; facts used <F ids>; hook scores <H1 n, H2 n, H3 n>; warnings kept and why: <none or list>`.

## Credit

The hook formulas and the human check are adapted from Instagram Agent Skill by Jake Schincariol (MIT); the notice is in `knowledge/hook_formulas.md`.
