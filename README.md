# Content Forge · Agent 2: Ad Video Production Agent

**Version 1.2.0** · [Changelog](CHANGELOG.md)

Content Forge turns one content idea from a [Content Radar](https://github.com/ShubhamY2712/content-radar) run into a short ad video of about 20 seconds. It builds the video mostly from material that already exists: open stock video and images, free music and sound effects, and the brand's own assets. AI is used only for shots that nothing else can cover, and every file keeps its source and licence record.

It is a plain folder of instructions, skills, schemas and Python tools, so it runs in Claude Code, OpenCode, Codex CLI or Antigravity CLI.

## Status

| Part | What it does | Status |
|---|---|---|
| 1. Plan | Brief, strategy, concept and script, shot × layer × asset plan, stock probe, storyboard | Released in 1.0.0; layers, styles and music brief in 1.1.0; hook score in 1.2.0 |
| 2. Source | Search, rights check, scoring, best pick and backup for every asset, downloads with licence records | Released in 1.0.0; music check and style-aware scoring in 1.1.0 |
| 3. Produce | Treatment, AI gap fills, voice and music, edit, all sizes and cut-downs, final review, delivery pack | Released in 1.2.0 |

Each part ends with a human approval.

## How a run works

The **Executive Producer** runs the job and hands each step to its owner. `tools/validate.py` checks each step's output before the next step starts, and tells a stopped run where to resume.

### Part 1: Plan

| # | Step | Owner | Output |
|---|---|---|---|
| 0 | Run control | Executive Producer | `state.json`, `log.md`. Settings are asked once: idea, model profile, master format, voiceover language, style. |
| 1 | Brief intake | Strategist | `brief.json` and the brand kit in `kit/` (you confirm the brief) |
| 2 | Strategy | Strategist | `strategy.json`: audience, insight, proposition, sourced proof points |
| 3 | Concept and script | Copywriter | `concept.json`: three concepts, hooks, timed script |
| 3a | Concept gate | Creative Director | One concept and one hook chosen |
| 4 | Shot plan | Shot planner | `plan.json`: every shot built from layers, each asset with a truth tag and a search brief; the music brief |
| 5 | Stock probe | Shot planner | Checks that each stock shot can be found; shots with no match are rewritten |
| 6 | Storyboard | Shot planner | One frame per shot and `storyboard/board.jpg` |
| 7 | Plan review | Creative Director | Six scores and notes; `plan.md` and `report_plan.html` |
| | **Approval 1** | You | Plan and storyboard approved, or sent back for changes |

### Part 2: Source

| # | Step | Owner | Output |
|---|---|---|---|
| 0 | Facts recheck | Executive Producer | Every fact's source page checked again |
| 8 | Search | Sourcers, up to 4 at once | Candidates per asset from the free APIs and a few browser searches |
| 9 | Rights check | Rights & scoring | Licence gate and automatic rejects; credit lines for CC BY |
| 10 | Score and pick | Rights & scoring | Local CLIP rank, then 4-6 real frames of the top 3 looked at; every music track measured against the brief; best pick and a backup per asset |
| | Download question | You | One yes for the listed files; nothing is downloaded before it |
| 8b | Downloads | Sourcers | Picks and backups only, each with SHA-256 and a saved copy of its licence page |
| 11 | Sources review | Producer | Picks and seconds by source written into the plan; `sources.md` and `report_sources.html` |
| | **Approval 2** | You | Sources approved, or sent back; then the usage log is updated |

An asset with no usable source goes back to Part 1 through the Executive Producer (a rewritten shot, or AI for a mood shot); it is never forced.

### Part 3: Produce

| # | Step | Owner | Output |
|---|---|---|---|
| 12 | Treat | Treatment & AI-fill artist | Every picked file trimmed, cropped and graded to one look; the real pack cut out, never recoloured |
| 13 | Fill gaps | Treatment & AI-fill artist | Local AI clips for what nothing else covers, two tries at most, each one reviewed and tagged synthetic |
| 14 | Voice and music | Editor & sound | Voiceover fitted to the script's timing, music at the brief's tempo and energy, sound effects |
| 15 | Edit and render | Editor & sound | The master: one scene per shot, text inside every platform's safe zone, -16 LUFS |
| 16 | Variants | Editor & sound | 1:1, 16:9, 15 s, 6 s and a second hook, from the same files |
| 17 | Final review | Post-production Supervisor | Every render measured, then looked at beside the storyboard; the delivery pack |
| | **Approval 3** | You | Videos approved, or changed shot by shot; only the changed shots are rendered again |

The video is built with HyperFrames (HTML to video) from this repo's own templates. AI clips use FLUX.1 schnell and Wan 2.2 through ComfyUI; the voice is Indic Parler-TTS, with Kokoro as the fallback. All of it runs on your own computer. After Approval 3 the working files can be deleted (you are asked once); the videos, the rights record and the run's data files stay.

A diagram of all three parts is in [`docs/Content_Forge_Run_Flow.html`](docs/Content_Forge_Run_Flow.html).

### Reports

Each approval comes with one self-contained HTML report in the run folder, in the same style as Content Radar's (it opens offline and can be sent as a single file):

- `report_plan.html`: brief, concept and hooks, script, storyboard, every shot with its layers and assets, facts with their source pages, the review scores.
- `delivery/report_produce.html`: the videos, seconds by source, every shot with its layers and sources, the measured checks, AI items and credits. `delivery/viewer.html` plays the cut beside the storyboard, with a note box per shot.
- `report_sources.html`: seconds by source, the pick and backup for every asset with the frames that were judged and links to both files, every candidate found with its link and rights verdict, and the rights record.

### Rules

- **Route order.** Each asset takes the first route that works: brand kit → stock as-is → stock edited → stock with the real pack → made in the edit → stock converted to the run's style → AI from a reference → fully AI.
- **Layers.** Every shot is a subject plus layers on top. A product shot sits on its own background. Sun, night, dust and haze are their own light layers, and a shot can have up to 2 alternate backgrounds when the brief needs other settings. A light in the brand's colour goes on a product shot or the end shot.
- **Style.** One look per run: Cinematic (default), Japanese anime (hand-drawn), Painterly anime landscape or 3D animated family-film look. The two anime looks are experimental (3 s clips, about 20 to 30 minutes each on an 8 GB card); the 3D look is held back until its samples are good enough. Stock is found for its content and converted in production; the real pack, logo and price are never stylised.
- **Music.** The plan sets the tempo range, mood, genre and where the music dips and lifts. Each track is measured (tempo, length, loop point, lift) before it can be picked; small gaps (up to 15 % off tempo, a loop, a missing lift) go to the edit as notes.
- **Truth tags.** Every asset is tagged **Exact** (real product, pack, logo or price, from the brand kit only), **Demo**, **Mood** or **Text/graphics**.
- **Facts.** No number, rating, spec or price appears without a published source. Facts are copied word for word.
- **Timing.** Hook of 7 words or fewer, voiceover pace within 2.5 words/s (English) or 2.2 (Hindi/Hinglish), call to action of at least 2 s, shots of 1 to 5 s.
- **Review bar.** The plan passes when all six review scores are 3 or above and the average is at least 3.8.
- **Rights.** Only licences that allow ads (CC0, public domain, CC BY with its credit line, the stock sites' own free licences). Automatic rejects: any watermark, a competitor's logo or product, a face that implies endorsement, burned-in text, low resolution. Logos of brands that do not compete are fine. Rules in [`knowledge/licences.md`](knowledge/licences.md).
- **Best per asset.** Each asset gets its own best file and a backup; the edit makes them sit together.
- **No fixed stock/AI ratio.** The split is reported in seconds, never targeted.

## Folder structure

```
AGENTS.md            Main instructions (the Executive Producer reads this first)
agents/              Role files: Executive Producer; Creative Director, Strategist, Copywriter, Shot planner;
                     Producer, Sourcer, Rights & scoring; Post-production Supervisor, Treatment & AI-fill artist,
                     Editor & sound
skills/              One SKILL.md + skill.json per step; registry.json lists them
schemas/             JSON schemas for state, brief, strategy, concept, plan, candidates, rights, sources
                     and the Part 3 records treat, audio and edit
knowledge/           Truth tags, layer roles, styles, music brief, writing guide, platform specs, review rubric, sources, licences,
                     hook formulas, motion recipes
  radar/             Content Radar's 54 parameters and shot/layer/asset lists (copy)
  examples/          A complete run, Parts 1 to 3, for a made-up brand
tools/               validate, probe, storyboard, source search, rights, scoring, downloads, renderers, setup check;
                     treatment, AI fills, sound, edit, variants, checks, delivery, cleanup
  mcp/               MCP servers for Pixabay, Pexels and Freesound
templates/hf/        HyperFrames templates for the edit
workflows/           ComfyUI workflows for AI stills and clips
report_kit/          Report styles, fonts, icons and layouts (from Content Radar)
setup/               Setup scripts and per-tool config for Claude Code, OpenCode, Codex CLI, Gemini CLI, Antigravity CLI
evaluation/          Skill test set: three Content Radar ideas to re-plan after changes
tests/               pytest suite (no network or GPU needed)
docs/                Run-flow diagram
```

## Setup (Windows)

Install Git, Node.js 22.19+, ffmpeg and Google Chrome first. Then double-click `setup.cmd`. It asks for:

1. **A data folder** not on C: (for example `D:\ContentForge`). Python, models, caches, run folders and the usage log go there.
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

Open this folder in Claude Code, OpenCode, Codex CLI or Antigravity CLI and point it at a finished Content Radar run:

```
Follow AGENTS.md. Start Content Forge from the Content Radar run runs/<brand>-<date>.
```

If a run stops, type `Resume runs/<folder>`. Run folders are written to `<data folder>\runs\`. To see which steps are done and what needs fixing:

```
python tools/validate.py <run folder>
```

**Model profiles** (`setup/profiles.json`): **A** uses the strongest model for the Creative Director, Strategist, Copywriter and Post-production Supervisor, a fast model for the Sourcers and a balanced model for the rest. **B** uses one balanced model for every role.

## Stock sources

| Source | Media | Access |
|---|---|---|
| Pixabay | Video, photos | MCP server (official API) |
| Freesound | Sound effects (CC0 and CC BY only) | MCP server (official API) |
| Unsplash, Openverse | Photos (Openverse also audio and music) | Search adapters |
| Wikimedia Commons, NASA, Internet Archive | Video, photos, audio | Search adapters, no key |
| The Met, Art Institute of Chicago, Poly Haven, ambientCG | Photos, textures | Search adapters, no key, when a shot asks for them |
| Pexels, Mixkit, Coverr, Pixabay Music | Video, photos, music, sound effects | Browser: a few searches per asset, one download per pick |

Browser searches run through the Playwright MCP on Google Chrome: a few searches per asset and one download per pick, never bulk collection. Pexels is searched this way while its new API keys are paused; the Pexels MCP server switches on when a key is added. The same MCP setup is written for Claude Code, OpenCode, Codex CLI, Gemini CLI and Antigravity CLI by `tools/setup_check.py --fix`.

All sources return the same result shape (`schemas/candidate.schema.json`), licence fields included. Every file used keeps its source, page, creator, licence, a saved copy of the licence and item pages, and its SHA-256. A small usage log (page, client, category, date; no media) stops one clip going to two competing brands.

## Tests

```
python -m pytest tests -q
```

The suite checks the validator, stock probe, storyboard, brand kit check, every Part 2 step (search, rights, picks, downloads, plan update, reports), every Part 3 step (treatment, fills, sound, edit, variants, checks, delivery, cleanup) and the worked example, on made-up data without network or GPU. After changing a skill, role file or knowledge guide, re-run the skill test set in `evaluation/` and compare results with `tools/scorecard.py`.

## Credits

The hook formulas and the wording check are adapted from [Instagram Agent Skill](https://github.com/Jakeschincariol/instagram-agent-skill) by Jake Schincariol (MIT); the notice is in [`knowledge/hook_formulas.md`](knowledge/hook_formulas.md).

## Never committed

`.env`, keys and tokens, run folders, the usage log, downloaded models, `.mcp.json`, `.claude/`, `.codex/`, `.gemini/`, `.agents/`, generated `opencode.jsonc`, `__pycache__`.

## Versioning

Content Forge follows [Semantic Versioning](https://semver.org/). A new part or skill is a minor release, a fix is a patch, and a change that breaks existing run folders is a major release. Releases are tagged on GitHub (`v1.0.0`) and listed in the [changelog](CHANGELOG.md). Each skill also carries its own version in `skill.json`.

## License

All rights reserved. See [LICENSE](LICENSE).
