---
name: variants
description: Step 16 of Content Forge Part 3 (Editor & sound) - make the other versions of the master with tools/variants.py - 1:1 and 16:9 recomposed per shot, 15 s and 6 s cut-downs that end on the CTA, and hook B (new headline and voice line on the same picture) - from the files the master already uses, then render and measure each one. Writes variants_recipe.json, variants.json, edit_<tag>.json, compose_variants/ and renders/variants/. Use after the master passes its checks, again after any change to the master, and whenever someone asks for another size, a shorter cut or a hook test.
---

# Variants (Editor & sound)

## Purpose

One approved idea has to run in several placements. Every version here is cut from the master's own files, so it costs no new sourcing, no new generation and no new rights checks, and it can say nothing the approved script does not. The tool does the arithmetic (cut lists, sound, crops, safe zones). Your part is the eye: where things sit in a new shape, and whether hook B's words belong on the opening picture.

## Inputs

- The master: `plan.json`, `treat.json`, `audio.json`, `words.json`, `edit_recipe.json`, `edit.json` and its render, passing `qc.py measure`.
- `concept.json` (hooks), `assets/originals/` (footage is cropped again from here), `knowledge/platforms.md`.

## Steps

1. **See what will be made:** `py tools/variants.py plan <run>`. It lists each version's shots, times and voice lines and writes nothing.
   Cut-downs keep the CTA (2 s or more, last), then hook and product. Voiced lines stay whole or go. Proof, offer, demo and context return in that order while they fit.
2. **Build:** `py tools/variants.py build <run>` (`--only 1x1_20s,9x16_6s` for some of them). Sizes start from the master's layout scaled into the new safe zone.
3. **Look at one frame per shot** of every size (`hyperframes snapshot --at <t,...>` in `compose_variants/<tag>/`). A square usually works as scaled. A 16:9 frame left as scaled is a narrow column in an empty picture, so put the text on one side and the product on the other.
4. **Write `variants_recipe.json`** for what should move, then build again. `py tools/variants.py` prints the keys:
   - `sizes.<size>.assets.<id>`: `box` in that size's pixels, and `v` (`align`, `size`, `pos` for where a full-frame picture is held). `groups` and `extra` are matched by position.
   - `sizes.<size>.treat.<id>`: `box`, the crop in the original's pixels, when the centre crop cuts off what the shot is about.
   - `cutdowns`: the lengths, `[15, 6]` when left out.
5. **Decide hook B.** Read the next hook's `visual` in `concept.json` and look at the master's first shot. Set `hook_b` to `{"hook": "H2", "fits": true, "why": "..."}` only when a viewer would believe the new words belong to that picture. Otherwise set `fits: false` with what it would need; the tool reports it as needing a new opening shot and does not render it. The new line is read by the master's voice (one GPU job, kept for later builds).
6. **Check, render, measure:** `py tools/variants.py check <run>`, `py tools/variants.py render <run>`, `py tools/qc.py measure <run>`. Each version is measured against its own cut list and gets `delivery/contact_sheet_<tag>.jpg`.
7. `py tools/render_delivery.py <run>`, then `py tools/validate.py <run>`: variants OK.

## Self-check before hand-back

- Every contact sheet looked at: no cropped product, no text over the product, nothing important cut off by a new crop.
- Each cut-down listened to once: no clipped word, no jump in the music, and it still makes sense to someone who never saw the long one.
- Disclosure and source lines are still there wherever their claim is.

## Mistakes to avoid

- Changing `edit_recipe.json` to fix a variant: that changes the master. Use `variants_recipe.json`.
- Making variants before the master is settled: any change to the master makes them out of date and validate refuses them.
- Marking hook B as fitting because the headline is short. The question is whether the picture shows what the words say.
- Leaving a letterboxed shot unmentioned: the tool logs it in `variants.json`; say it in the hand-back.

## Example

boAt run (boat-2026-12-12), 20 s 9:16 master. 15 s keeps hook, context, product, proof and CTA with five voice lines; the 4.5 s demo does not fit. 6 s is hook 2.5 s (voiced), packshot 1.5 s, CTA 2 s. For 16:9, `variants_recipe.json` moves the packshots right and the text left, and lowers the traffic crop so the auto-rickshaws stay in the picture.

## Hand-back

`variants: <tag: status> ...; cut-downs dropped: <beats>; letterboxed: <assets or none>; hook B: <made, or why not>; checks: <n>/<n> renders pass`.
