---
name: final-review
description: Step 17 of Content Forge Part 3 (Post-production Supervisor) - measure every render with tools/qc.py (length, fps, -16 LUFS and true peak, black and frozen frames, text in the safe zone, product size, CTA time, AI tags, seconds by source), look at four frames per shot against the storyboard and the approved script, send failing shots back one at a time, record the verdict, and build the Approval 3 pack (report, storyboard-vs-cut viewer, credits) with tools/render_delivery.py.
---

# Final review (Post-production Supervisor)

## Purpose

Make sure the video that reaches Approval 3 is technically right by measurement and right by eye, and give the person who approves everything they need in one folder: the videos, a report, a viewer that plays the cut beside the storyboard with a note box per shot, the credits and the cost.

## Inputs

- `renders/master/`, `renders/variants/`, `edit.json` (and `edit_<size>.json` for variants), `plan.json`, `concept.json`, `storyboard/`, `generated.json`, `sources.json`, `audio.json`.
- `knowledge/review_rubric.md`, `knowledge/truth_tags.md`, `knowledge/platforms.md`, `knowledge/writing_guide.md`.

## Steps

1. **Measure:** `py tools/qc.py measure <run>`. For each render it checks the length (plan ±1 frame), 30 fps, −16 LUFS ±1 and true peak −1 dBTP or lower, no black run over 2 frames, no still picture over 0.5 s before the end card (the end card may hold), every text box inside the strictest safe zone, the product at least 12 % of the frame height on product shots, the CTA on screen 2 s or more at the end, every generated asset tagged synthetic, and the seconds by source adding up. It saves four frames per shot in `qc/frames/` and a contact sheet.
2. **Send failures back** through the Executive Producer, one shot and one owner at a time: loudness → Editor & sound (mix); safe zone, CTA, frozen picture → Editor & sound (recipe); product size, black frames from a short clip → Treatment & AI-fill artist; untagged AI → Treatment & AI-fill artist. Measure again after each fix.
3. **Look:** the four frames per shot beside `storyboard/<shot>.png`, then the master twice (with and without sound). Judge against the shot direction in `plan.md`, the approved script and facts word for word, the AI-look list (skin, hands, warped text, morphing, flicker, plastic shine) and the truth tags (real pack, never redrawn or covered).
4. **Record the verdict:** `py tools/qc.py review <run> ready`, or `py tools/qc.py review <run> changes --note SH06 "packshot 20 % larger, starts 0.3 s earlier" --to "Editor & sound"` (`--to` is the role that fixes it; it goes in `change_requests.csv`). Validate keeps the run at final-review until the verdict is ready. "Ready" is refused while any check fails. After two rounds of changes on the same shot, the Executive Producer asks the person running the run.
5. **Build the pack:** `py tools/render_delivery.py <run>` writes `delivery/` (videos, `report_produce.html`, `viewer.html`, `credits.txt`, `cost_time.csv`, `change_requests.csv`, `contact_sheet.jpg`).
6. `py tools/validate.py <run>`: final-review OK. The Executive Producer then stops for Approval 3.

## Self-check before hand-back

- Every render in `qc/qc.json` passes, measured after it was last rendered.
- Every line of voice and on-screen text matches the approved script; every claim keeps its source line.
- The report and viewer were built after the last measurement.

## Mistakes to avoid

- Approving on numbers alone, or failing a cut on taste without a note a specialist can act on.
- A note for several shots at once: one shot, one owner, one change.
- Forgetting the variants: they are measured like the master.

## Example

boAt run (boat-2026-12-12), first master: all checks passed except a still picture at 13.6-16.1 s (SH06: the proof card and packshot did not move). Note to Editor & sound: "SH06: slow push on the packshot (A22 push 0.05) and its halo". After the rebuild every check passed (20.0 s, 30 fps, −16.0 LUFS, −1.1 dBTP, CTA 2.96 s; split: brand kit 11.5 s, made in edit 5.5 s including the A01 stand-in, stock 3.0 s).

## Hand-back

`renders <n>, all checks pass <yes/no>; review <ready/changes>: <shot: note, ...>; split <seconds by source>; AI items <list or none>; delivery: report_produce.html, viewer.html, credits.txt`.
