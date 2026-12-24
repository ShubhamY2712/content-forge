# Worked example (made-up brand)

A complete run (Parts 1 to 3) for **Garam Bottle Co.**, a brand invented for this example (all links point to example.com). It shows the level of detail every role is expected to reach: read it before your first step, copy its depth, never its content.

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

**Part 3** is in `run-part3/` (laid over the other two; media files are not shipped). It was built with the real tools on **stand-in media**: drawn shapes instead of footage, and tones the length of speech instead of a voice. Copy the recipes and the shape of the records; the voice scores and takes say nothing about a real voice.

| File | Written by | Look at |
|---|---|---|
| `run-part3/treat_recipe.json`, `treat.json` | Treatment & AI-fill artist | defaults left alone; the real flask (K03) cut out for A08, whose clip shows an unbranded one |
| `run-part3/audio_recipe.json`, `audio.json`, `words.json` | Editor & sound | "6 am" spoken as "six A M"; the train sound dips for "Not in this one." and is gone by the proof card |
| `run-part3/edit_recipe.json`, `edit.json` | Editor & sound | every box inside the safe zone; the pack box on A08; a source line on the proof card; "Representative demo" on the pour |
| `run-part3/variants_recipe.json`, `variants.json`, `edit_<tag>.json` | Editor & sound | 16:9 moved to two columns where it needs it; hook B with the reason its first shot fits |
| `run-part3/qc/qc.json` | Post-production Supervisor | what was measured on each render, and the verdict |
| `run-part3/delivery/credits.txt`, `cost_time.csv` | render_delivery.py | every source, the brand material and the synthetic voice named |

The plan has no AI asset, so fill-gaps passes with nothing to do: that is the result to hope for.

`tests/test_example.py` and `tests/test_p3_example.py` check that all parts always pass `tools/validate.py`, so the example stays in step with the rules.
