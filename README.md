# Content Forge · Agent 2: Ad Video Production Agent

Content Forge turns one content idea from a [Content Radar](https://github.com/ShubhamY2712/content-radar) run into a short ad video of about 20 seconds. It builds the video mostly from material that already exists: open stock video and images, free music and sound effects, and the brand's own assets. AI is used only for shots that nothing else can cover, and every file keeps its source and licence record.

It is a plain folder of instructions, skills, schemas and Python tools, so it runs in Claude Code, OpenCode or Codex CLI.

## Status

| Part | What it does | Status |
|---|---|---|
| 1. Plan | Brief, strategy, concept and script, shot × layer × asset plan, stock probe, storyboard | Built and tested |
| 2. Source | Search, rights check, scoring, best pick and backup for every asset | In progress |
| 3. Produce | Treatment, AI gap fills, voice and music, edit, all sizes and cut-downs | In progress |

Each part ends with a human approval. Until Parts 2 and 3 are built, a run stops after the plan is approved (Approval 1).

## How a Part 1 run works

The **Executive Producer** runs the job and hands each step to one team member at a time. `tools/validate.py` checks each step's output before the next step starts.

| # | Step | Owner | Output |
|---|---|---|---|
| 0 | Run control | Executive Producer | `state.json`, `log.md`. Settings are asked once: idea, model profile, master format, voiceover language. |
| 1 | Brief intake | Strategist | `brief.json` and the brand kit in `kit/` (you confirm the brief) |
| 2 | Strategy | Strategist | `strategy.json`: audience, insight, proposition, sourced proof points |
| 3 | Concept and script | Copywriter | `concept.json`: three concepts, hooks, timed script |
| 3a | Concept gate | Creative Director | One concept and one hook chosen |
| 4 | Shot plan | Shot planner | `plan.json`: every shot, layer and asset with a truth tag and a search brief |
| 5 | Stock probe | Shot planner | Checks that each stock shot can be found; shots with no match are rewritten |
| 6 | Storyboard | Shot planner | One frame per shot and `storyboard/board.jpg` |
| 7 | Plan review | Creative Director | Six scores and notes; `plan.md` |
| | **Approval 1** | You | Plan and storyboard approved, or sent back for changes |

A diagram of this flow is in [`docs/Content_Forge_Part1_Run_Flow.html`](docs/Content_Forge_Part1_Run_Flow.html).

### Planning rules

- **Route order.** Each asset takes the first route that works: brand kit → stock as-is → stock edited → stock with the real pack → made in the edit → AI from a reference → fully AI.
- **Truth tags.** Every asset is tagged **Exact** (real product, pack, logo or price, from the brand kit only), **Demo**, **Mood** or **Text/graphics**.
- **Facts.** No number, rating, spec or price appears without a published source. Facts are copied word for word.
- **Timing.** Hook of 7 words or fewer, voiceover pace within 2.5 words/s (English) or 2.2 (Hindi/Hinglish), call to action of at least 2 s, shots of 1 to 5 s.
- **Review bar.** The plan passes when all six review scores are 3 or above and the average is at least 3.8.

## Folder structure

```
AGENTS.md            Main instructions (the Executive Producer reads this first)
agents/              Role files: Executive Producer, Creative Director, Strategist, Copywriter, Shot planner
skills/              One SKILL.md + skill.json per step; registry.json lists them
schemas/             JSON schemas for state, brief, strategy, concept, plan and stock results
knowledge/           Truth tags, layer roles, writing guide, platform specs, review rubric, sources
  radar/             Content Radar's 54 parameters and shot/layer/asset lists (copy)
  examples/          A complete Part 1 run for a made-up brand
tools/               validate, probe, storyboard, render_plan, kit tools, scorecard, setup_check
  mcp/               MCP servers for Pixabay, Pexels and Freesound
setup/               Setup scripts and per-tool config for Claude Code, OpenCode, Codex CLI, Gemini CLI
evaluation/          Skill test set: three Content Radar ideas to re-plan after changes
tests/               pytest suite (no network or GPU needed)
docs/                Run-flow diagram
```

## Setup (Windows)

Install Git, Node.js 22.19+, ffmpeg and Google Chrome first. Then double-click `setup.cmd`. It asks for:

1. **A data folder** not on C: (for example `D:\ContentForge`). Python, models, caches and run folders go there.
2. **A level:**

| Level | Includes | Needs | Disk |
|---|---|---|---|
| Lite | Plan, stock search, rights check, edit and render, upscaling, slow motion, English voice | Any recent laptop | ~8 GB |
| Full | Lite plus local AI storyboards, image and video fills, Hindi/Hinglish and extra voices | NVIDIA GPU, 8 GB+ | ~45 GB |

On Lite, shots that would need AI are reported as gaps. `setup.cmd` can be run again at any time; finished steps are skipped.

Copy `.env.example` to `.env` and add the free keys:

| Key | Where to get it |
|---|---|
| `PIXABAY_API_KEY` | pixabay.com/api/docs |
| `FREESOUND_API_KEY`, `FREESOUND_CLIENT_ID`, `FREESOUND_CLIENT_SECRET` | freesound.org/apiv2/apply, then run `python tools/mcp/freesound_mcp.py login` once |
| `UNSPLASH_ACCESS_KEY` | unsplash.com/developers |
| `HF_TOKEN` (Full only) | A Hugging Face read token; accept the terms of `ai4bharat/indic-parler-tts` and `black-forest-labs/FLUX.1-schnell` |

To run the setup check on its own:

```
<data folder>\venv\Scripts\python.exe tools/setup_check.py
```

## Run it

Open this folder in Claude Code or OpenCode and point it at a finished Content Radar run:

```
Follow AGENTS.md. Start Content Forge from the Content Radar run runs/<brand>-<date>.
```

If a run stops, type `Resume runs/<folder>`. Run folders are written to `<data folder>\runs\`. To see which steps are done and what needs fixing:

```
python tools/validate.py <run folder>
```

**Model profiles** (`setup/profiles.json`): **A** uses the strongest model for the Creative Director, Strategist and Copywriter and a balanced model for the rest. **B** uses one balanced model for every role.

## Stock sources

| Source | Media | Access |
|---|---|---|
| Pixabay | Video, photos | MCP server (official API) |
| Freesound | Sound effects (CC0 and CC BY only) | MCP server (official API) |
| Unsplash, Openverse | Photos (Openverse also audio) | Search adapters |
| Pexels | Video, photos | Browser search until an API key is added; the MCP server switches on with a key |
| Other browser-only sites | Listed in `knowledge/sources.md` | Browser search, one download per pick |

All sources return the same result shape (`schemas/candidate.schema.json`), licence fields included. The stock probe ranks results with CLIP and keeps the top three.

## Tests

```
python -m pytest tests -q
```

The suite checks the validator, stock probe, storyboard, brand kit check and the worked example on made-up data. After changing a skill, role file or knowledge guide, re-run the skill test set in `evaluation/` and compare results with `tools/scorecard.py`.

## License

All rights reserved. See [LICENSE](LICENSE).
