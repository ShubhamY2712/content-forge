---
name: treat-assets
description: Step 12 of Content Forge Part 3 (Treatment & AI-fill artist) - fit every picked stock clip, stock photo and brand kit file to the edit with tools/treat.py: trim to the shot, crop to the master shape, scale, grade footage with the run look, and for kit files crop, cut out and paint out baked text without touching the product. Writes assets/treated/ and treat.json; originals are never changed. Use after Approval 2.
---

# Treat assets (Treatment & AI-fill artist)

## Purpose

Part 2 picked the best file for each asset; it did not make them fit. This step gives the editor files that already have the right length, shape and look, so compose-render only places and animates. The real product is never altered: kit files are cropped, cut out or cleaned of baked labels, never graded or redrawn.

## Inputs

- `plan.json`: shots (times), assets (layer, route, truth tag, production note), `master_format`, `style`.
- `sources.json`: the pick and backup per asset with its file and hash; `sources.md` "For the edit (Part 3)".
- `assets/originals/`, `kit/`, `storyboard/`; `knowledge/truth_tags.md`, `knowledge/platforms.md`, `knowledge/styles.json`.

## Steps

1. **Look.** For each picked visual, open 3-5 frames (video) or the file (photo, kit) next to its storyboard frame and production note.
2. **Write `treat_recipe.json`** only where the defaults are not enough (`py tools/treat.py` with no arguments prints the keys):
   - video/photo: `in_s` (where the useful moment starts), `box` (the part of the frame to keep, in source pixels; treat.py narrows it to the master shape around its centre), `rotate`, `blur` (background plates, radius in output px), `darken` (0-1), `grade: false` to skip the look on a plate.
   - kit: `crop`, `remove` (each `{"box", "why", "white_only"}`: baked labels, rings, small text the plan names; boxes in the kit file's own pixels, not the crop's), `cutout: true` (rembg) for packs that sit on another background.
   - `pack`: for a `stock + real pack` clip, how to cut the real product from its kit file (`crop`, `remove`, `cutout`). treat.py writes it to `assets/treated/<asset>_pack.png`; the editor lays it over the stock product. Choose the part of the clip (`in_s`) where the stock product is held still or can stay covered.
   - `use: "backup"` when the pick fails here (say why in the hand-back).
3. **Run** `py tools/treat.py <run>` (master size). It trims each clip to its shot + 0.5 s handle, holds the last frame if the clip is shorter (never slows it), crops, scales, grades footage (Full frame, L1, L4) with `assets/treated/look.cube`, leaves L9 plates and all kit files ungraded, and writes `treat.json` with every operation and both file hashes. It refuses: a video crop that needs over 2x upscale (photos go through Real-ESRGAN instead), grading a kit file, and any paint-out whose reason is a watermark.
4. **Check the output.** Open the middle frame of every treated clip and every treated kit file: subject inside the safe zone, nothing cut that the plan needs, kit labels gone and the pack untouched (open each painted-out file at full size: a label still there means a wrong box). Fix the recipe and redo only those assets: `py tools/treat.py <run> --only A05,A13`.
5. `py tools/validate.py <run>`: treat-assets OK.

## Self-check before hand-back

- Every picked visual is in `treat.json`; no file in `assets/originals/` or `kit/` changed (validate checks the hashes).
- Every held last frame is noted, and the shot still works with it (or you propose the backup).
- Kit files: only crop, cut-out and named paint-outs; no grade.

## Mistakes to avoid

- Cropping to the centre when the subject is at the side: give a `box`.
- Blurring or darkening a plate the plan wants sharp, or grading a light plate (it changes the light colour the plan chose).
- Painting out anything on a stock clip to hide a mark: that clip should have been rejected in Part 2.
- Editing `treat.json` by hand.

## Example

boAt run (boat-2026-12-12, master 9:16):

```json
{"A38": {"box": [1150, 0, 770, 1080], "blur": 20, "darken": 0.1},
 "A09": {"blur": 24, "darken": 0.15},
 "A08": {"cutout": true},
 "A13": {"crop": [100, 380, 1700, 1360], "remove": [{"box": [985, 732, 125, 48], "why": "baked MIC 1 label (too small at 800 px; new label in the edit)"}]},
 "A16": {"crop": [430, 835, 680, 510]}}
```

A38's traffic is on the right of a 16:9 clip, so the box keeps the right half. A13 crops K06 to the earbuds and leader lines and paints out the four baked MIC labels (one shown), which the edit replaces with readable text. A16 is only cropped: at this size the spatial-audio dots read as grain, and painting them out would smear skin.

A05 and A07 are native 9:16 and need nothing. A03 and A07 are light plates: not graded. A29 (logo SVG) is copied.

## Hand-back

`treated <n> assets (<video> clips, <photo> photos, <kit> kit, <svg> svg); look: <lut or none>; held last frame: <list or none>; paint-outs: <asset: what> or none; refused: <list or none>`.
