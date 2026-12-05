---
name: strategy
description: Step 2 of Content Forge Part 1 (Strategist) - turn the confirmed brief and the Content Radar evidence into audience and moment, insight, proposition, hook direction, sourced proof points and mandatories, every choice traced to creative IDs or parameter codes. Use after brief-intake is confirmed, to write strategy.json.
---

# Strategy (Strategist)

## Purpose

One page that tells the Copywriter and the Shot planner what the video must make the viewer believe, in which moment, and what it may truthfully say. Short, specific, provable.

## Inputs

- `brief.json` (confirmed).
- Content Radar run: `synthesis.json` (market patterns, headline findings, brand vs market), the idea's `parameters` and `based_on` in `recommendations.json`, `analysis/<id>.json` for each based-on creative (their hook type, proof, structure, CTA), `knowledge/radar/parameters.md` for what each code means.
- The brand's product page, opened again now.

## Steps

1. **Audience** (`audience`):
   - `who`: people in a situation ("people who take work calls on crowded local trains"), not an age band.
   - `moment`: where they are and what they are doing when the ad reaches them.
   - `awareness`: problem-aware, solution-aware, product-aware or most-aware.
   - `funnel_stage`: one option of parameter B10 (Awareness, Consideration, Action, Full funnel), matching the brief's objective.
2. **Insight** (`insight`): one sentence naming the tension in that moment, about the person, not the product. Test: would the viewer nod?
3. **Proposition** (`proposition`): the one thing to believe after watching, in plain words, 12 words or fewer.
4. **Hook direction** (`hook_direction`): what the first second must do with the sound off (show the problem, a number, a face, a surprising picture) and why, from the Radar evidence (B01, B02 on the based-on creatives).
5. **Proof points** (`proof_points`): every fact the video may state, word for word as published, each with the `source_url` where it is published today: the brand's product page or official listing, or the source the brand itself cites for a ranking or award. No source, no proof point. The order becomes F01, F02 ... for the Copywriter and the Shot planner, so put the strongest first.
6. **Mandatories** (`mandatories`): lines that must appear (the source line under a ranking, an asterisk disclaimer the brand uses) and brand rules from the brief.
7. **Evidence** (`evidence`): each strategic choice with the Radar refs it rests on, e.g. `{"choice": "open on the noisy commute", "radar_refs": ["C2-5", "B02"]}`. Refs are creative IDs from `creatives.json` or parameter codes B01-B29, S01-S25. A choice with no evidence is fine if you say it is a judgement call in the choice text.
8. `py tools/validate.py <run> strategy.json` until OK.

## Self-check before hand-back

- Could the Copywriter write a hook from `hook_direction` alone?
- Is every proof point a quote from a page you opened today?
- Does every choice point to evidence or say it is a judgement call?

## Mistakes to avoid

- An insight that is a feature ("ANC blocks noise") instead of a human tension.
- Rounded or reworded facts ("12+ hours"), facts from retailers or reviews, a ranking without the brand's cited source.
- A strategy that recreates one competitor's ad. Borrow patterns, not ads.

## Example

`knowledge/examples/run/strategy.json`.

## Hand-back

`strategy.json OK; proposition: "<...>"; <n> proof points; refs used: <list>`.
