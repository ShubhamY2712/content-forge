---
name: fill-gaps
description: Step 13 of Content Forge Part 3 (Treatment & AI-fill artist) - make the shots nothing else could fill, on this PC only (Rs 0) - a FLUX schnell first frame animated by Wan 2.2 TI2V-5B for "AI from reference" and "fully AI" assets, and a restyled keyframe animated by Wan for "stock + stylise" clips of 3 s or less - with tools/fill.py; review every try, stop after two failed tries.
---

# Fill gaps (Treatment & AI-fill artist)

## Purpose

Fill only the assets the approved plan routes to AI or stylise, locally and for free, so they look filmed for the brand and say nothing the script does not. A shot that cannot be made well keeps its edit stand-in: no shot is worth a fake-looking frame.

## Inputs

- `plan.json` (route, description, production note, shot length per asset), `state.json` (`run_type`), `treat.json` and `assets/treated/` (clips to stylise, `look.cube`), `storyboard/`.
- `knowledge/styles.json` (prompt and avoid keywords), `knowledge/truth_tags.md`, `knowledge/review_rubric.md`, `knowledge/licences.md`.

## Steps

1. **List the gaps:** assets whose route is "AI from reference", "fully AI" or "stock + stylise". Anything else is not yours (made in edit comes first).
2. **Write `fill_recipe.json`.** For an AI asset: the first frame (`still`: FLUX prompt from the description and production note: who, where, light, framing, what must not be there; or `file` for a reference frame in the run), the `motion` (one move, from the shot direction), a `seed` and, when needed, `avoid` (words for what must not happen, such as "smiling, laughing"). For a stylise asset: the treated `clip` (3 s or less), the `style` (one whose `status` in `knowledge/styles.json` is not `held`), `fit` ("convertible" only after checking the style's convertible_stock list against frames of the clip), the keyframe `prompt` and the `motion`.
3. **Choose the first frame** when a person or hands are in it: `py tools/fill.py stills <run> A01` makes 4 in about 3 minutes. Look at each against the production note (where the phone, hands and eyes are), then put the best one in the recipe as `still.file`, keeping `model` and `prompt`. A fault in the first frame stays for the whole clip, and a Wan try takes about 20 minutes.
4. **Make one try:** `py tools/fill.py run <run> [--only A01]`. It waits for the GPU slot, starts ComfyUI if needed, and writes `assets/generated/<asset>_t<n>.mp4` at the master size, 30 fps, the shot length plus 0.5 s (AI) or the clip length (stylise), graded with the run look for Cinematic. `generated.json` records model, licence, seed, prompts and `synthetic: true`; stylised clips are also `experimental: true`.
5. **Review it:** frames at the start, middle and end (and the first frame) against the production note and the AI-look list: skin, hands, eyes, warped text or logos, morphing, flicker, plastic shine, earbuds or competitor products. Then `py tools/fill.py review <run> A01 pass` or `fail --note "what is wrong"`.
6. **After a fail,** change what caused it (the still prompt, the motion, or nothing and let the seed move) and run again. **After two fails** the tool stops: ask for a fresh stock search for that asset (source-search `--only`); if nothing fits, the edit stand-in in `edit_recipe.json` stays and the seconds count as made in edit.
7. **A passed try** replaces the stand-in in the next compose build automatically. `py tools/validate.py <run>`: fill-gaps OK.

## Self-check before hand-back

- Every gap is passed, waiting for review, or covered by a stand-in; none was skipped silently.
- No paid engine, no model outside the approved list, Rs 0 in `generated.json`.
- Nothing generated shows the product: the real pack always comes from the kit.

## Mistakes to avoid

- Generating the product, a logo, a price or on-screen text: those are kit and edit layers.
- A still prompt that asks for several actions or camera moves: Wan keeps one.
- Calling a try good from the first frame: watch the whole clip; hands and faces fail mid-way.
- A third try instead of a stock search.

## Example

boAt run (boat-2026-12-12), A01 (SH01, 2.5 s, Indian commuter on a phone in a crowded local train at night, no earbuds): no stock matched in Part 2. Recipe: FLUX still "tight close-up of an Indian man in his late twenties in a crowded Mumbai local train at night, pressing a smartphone to his ear, frowning, no earbuds, warm practical light, shallow depth of field", motion "he presses the phone closer and winces at the noise, gentle handheld sway", seed 7. Wan made a 3.0 s clip at 704x1280, scaled to 1080x1920 and graded with look.cube. If two tries fail review, Part 2 searches stock again for any Indian commuter on a phone before the street-photo stand-in is kept.

## Hand-back

`<asset>: try <n> <pass/fail/waiting> (model, seed, <s> s to make); stylised: <asset: style> or none; stopped after 2 fails: <list or none>; AI seconds in the cut: <s>`.
