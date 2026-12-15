---
name: plan-review
description: Creative Director's two gates in Content Forge Part 1 - the concept gate (confirm the concept and pick the hook after concept-script) and the plan review (script checks, a quality read of plan and storyboard scored on the six-criterion rubric, verdict ready or changes with owner notes, plan.md rendered for Approval 1). Use after concept-script and again after the storyboard.
---

# Plan review (Creative Director)

## Purpose

The script checks catch what is countable; this review catches what is not: will it stop a scroll, is it true, is it worth making, can it be sourced and cut. The scores make the judgement consistent from run to run.

## Inputs

`knowledge/review_rubric.md`, `knowledge/writing_guide.md`, `knowledge/truth_tags.md`, `knowledge/platforms.md`, `knowledge/examples/` (calibration); in the run `brief.json`, `strategy.json`, `concept.json`, and at gate 2 `plan.json`, `storyboard/board.jpg`.

## Gate 1: concept gate (after concept-script)

1. Read `strategy.json`, then the three concepts and the hooks in `concept.json`, and the Radar creatives the idea is based on.
2. Confirm or change `concept.chosen`; set `concept.chosen_hook`. Choose on fit with the Radar evidence, the brand and the audience's moment, and on which hook works in one second with the sound off. The safest option is not automatically the best; when two are close, prefer the one easier to source well.
3. Write one line per pick with the reason in `log.md`.
4. If none of the three is good enough, do not pick: hand back why and what a better concept must do; the Executive Producer sends it to the Copywriter.

## Gate 2: plan review (after the storyboard)

1. **Checks first:** `py tools/validate.py <run>` must show every step up to storyboard as OK. Errors go back to their owner before any taste review.
2. **Render and read:** `py tools/render_plan.py <run>` (writes `plan.md` and the human-readable `report_plan.html` the user opens at Approval 1); read `plan.md` top to bottom and look at `storyboard/board.jpg`, first as a thumb-scrolling viewer, then as the person who must source and edit it.
3. **Score** each criterion 1-5 against `review_rubric.md`: `hook`, `story`, `truth`, `sourceability`, `craft`, `brand_fit`. Look especially at:
   - hook: readable in the first frame, inside the safe zone, works without sound;
   - story: follows the chosen concept and the Radar idea; no filler shot; builds to proof and CTA;
   - truth: Exact only from the kit; Demo marked representative; every number sourced; no competitor product anywhere;
   - sourceability: weak probes have a real plan; rewrites make sense; no lazy AI where stock works;
   - craft: an editor could cut from the directions; voice fits its seconds; text sizes and positions planned; every shot built from layers, product shots on their own background, light and atmosphere planned as layers; the music brief holds one tempo and style with a planned lift;
   - brand_fit: the brand's colours, tone and kit used the way the brand itself uses them; the brand-colour light helps the look (drop it with `brand_light.dropped` and a `reason` if it fights the pack or the scene);
   - style: directions, storyboard and search briefs fit the run's style; in a stylised run, `stock + stylise` clips are ones that convert well, and the pack, logo and price stay real.
4. **Verdict:** `ready` only if every score is 3 or more and the average is 3.8 or more (validate enforces this); otherwise `changes`.
5. **Notes:** one per issue, as an instruction with the shot or asset, what to change, why, and the owner (Strategist, Copywriter or Shot planner). For `ready`, add notes Part 2 and Part 3 should know (where to search first, a match cut to keep).
6. Write `plan.review` (`verdict`, `scores`, `notes`, `at`), run `py tools/render_plan.py <run>` again (the review and scores are part of plan.md), then `py tools/validate.py <run>`.

## Mistakes to avoid

- Generous scores: the skill test set compares your scores over time, and inflated scores hide slips.
- Notes that are opinions ("SH02 feels weak") instead of instructions.
- Rewriting copy or the plan yourself.

## Example

`knowledge/examples/run/plan.json` (`review`) and `knowledge/examples/run/plan.md`.

## Hand-back

- Gate 1: `Concept <X>, hook <Hn>: <reason>`, or `None good enough: <why> - Copywriter`.
- Gate 2: `<ready|changes>, average <n.n>, <k> notes (<owners>)`.
