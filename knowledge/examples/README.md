# Worked example (made-up brand)

A complete Part 1 run for **Garam Bottle Co.**, a brand invented for this example (all links point to example.com). It shows the level of detail every role is expected to reach: read it before your first step, copy its depth, never its content.

| File | Written by | Look at |
|---|---|---|
| `run/brief.json` | Strategist | a short brief a person can confirm in one read; a kit that names every file and its source |
| `run/strategy.json` | Strategist | an insight about a moment, a proposition in plain words, proof points with sources, every choice traced to Radar refs |
| `run/concept.json` | Copywriter, Creative Director | three genuinely different concepts, hooks of 4-5 words, a script whose voice fits its seconds |
| `run/plan.json` | Shot planner, Creative Director | concrete asset descriptions, short searches with tags and context, production notes an editor can follow, a rewrite after the probe, a scored review |
| `run/storyboard_prompts.json` | Shot planner | plain visual prompts with no brand names or on-screen words |
| `run/plan.md` | render_plan.py | the Approval 1 document |
| `radar-run/` | (stub) | the two Content Radar files the example refers to |

**Part 2** of the same run is in `run-part2/` (laid over `run/`; media files are not shipped):

| File | Written by | Look at |
|---|---|---|
| `run-part2/sources/candidates/*.json` | Sourcers | short queries, Indian-context variants, Pexels searched in the browser and recorded even when thin |
| `run-part2/rights.json` | Rights & scoring | rejects with reasons (low resolution, avoid words, a watermark and a competitor's flask found on the frames), CC BY credit line |
| `run-part2/sources/scores.json` | Rights & scoring | CLIP rank, 5 frames per top candidate, a verdict note someone else could check |
| `run-part2/sources.json` | Rights & scoring, Sourcers, Producer | pick + backup per asset with a reason, hashes, licence snapshots, the Producer's notes for Part 3 |
| `run-part2/sources.md`, `run-part2/plan.md` | render_sources.py | the Approval 2 document and the plan with its sources and seconds by source |

`tests/test_example.py` checks that both parts always pass `tools/validate.py`, so the example stays in step with the rules.
