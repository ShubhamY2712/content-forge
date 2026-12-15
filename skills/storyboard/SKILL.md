---
name: storyboard
description: Step 6 of Content Forge Part 1 (Shot planner) - one rough frame per shot so the plan can be approved by looking - SDXL frames in the run's style through ComfyUI on the Full level, probe thumbnails, brand kit images or layout sketches on Lite - plus one storyboard board image. Use after the stock probe passes.
---

# Storyboard (Shot planner)

## Purpose

People approve a plan faster and more accurately by looking at it. The frames are rough on purpose: they show composition, subject and action, not the final look, and nobody should mistake them for footage.

## Inputs

`plan.json` (shots, main assets, probe thumbnails, style), `brief.json` (kit images), `state.json` (level, master format), `knowledge/styles.json`.

## Full level

1. **Prompts** in `storyboard/prompts.json`, one per shot id: a plain visual description of the frame: subject, setting, framing, action, light. Example: `"SH01": "close-up of a young man on a crowded local train, phone pressed to his ear, eyes squeezed shut, people around him"`.
   - No brand or product names, no words to be written in the frame (SDXL cannot draw them; the real pack and text come from the kit and the edit). For a product shot describe the shape: "small earbud case held open in a hand".
   - Keep people consistent across shots: write the same short character line in every prompt that shows them ("young Indian man, short hair, blue office shirt").
   - Text-only shots (proof cards, end cards): describe the layout ("large number on the left, tall product on the right, plain background").
2. **Draw:** `py tools/storyboard.py <run>`. It starts ComfyUI headless if needed (first frame takes longer while the model loads), draws every frame with SDXL in the master format (a rough frame in the run's style, Cinematic included, from the style's prompt keywords, with its avoid keywords as the negative prompt), falls back to a reference frame for any shot that fails, writes `storyboard/SH01.png ...`, `storyboard/board.jpg` and each shot's `storyboard` entry, and stops ComfyUI again.
3. **Look at `board.jpg`.** If a frame shows the wrong subject or action, fix that prompt and redraw only that shot: `--shots SH03`. Two tries per shot, then keep it and say so in the hand-back.

## Lite level

`py tools/storyboard.py <run>` builds reference frames instead: the main asset's best probe thumbnail, else its brand kit image, else a layout sketch that names the shot's layers. No prompts needed. Look at the board the same way.

## Mistakes to avoid

- Brand names or on-screen words in prompts (they come out as gibberish letters).
- A different-looking person in every frame of the same story.
- Redrawing again and again for polish: these are sketches.

## Example

`knowledge/examples/run/storyboard_prompts.json`.

## Hand-back

`board ready: <n> sdxl, <n> reference, <n> sketch; frames still off: <list or none>`.
