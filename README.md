# Content Forge · Agent 2 — Ad Video Production Agent

**Version 1.2.0** · [Changelog](CHANGELOG.md)

Give it a finished [Content Radar](https://github.com/ShubhamY2712/content-radar) run and one of its content ideas. It writes the brief, concept and script, plans every shot layer by layer, finds stock footage, images, music and sound effects, checks the rights on every file, fills only the missing shots with AI, then edits a 20-second ad video in every size, which it reviews before asking for your approval.

The agent is a folder, not an app: Markdown instructions, a skill registry, knowledge files, video templates and Python tools. It runs in Claude Code, OpenCode, Codex CLI or Antigravity CLI. The AI you run it in does the thinking; images, clips and voices are made on your own computer with open models, so no paid AI key is needed.

The run flow is in [`docs/Content_Forge_Run_Flow.html`](docs/Content_Forge_Run_Flow.html) (download it and open it in a browser).

## How a run works

| # | Step (skill) | Output | Done by |
|---|---|---|---|
| | **Part 1: Plan** | | |
| 0 | run-control | `state.json`, `log.md` (settings asked once) | Executive Producer |
| 1 | brief-intake | `brief.json`, `kit/` (you confirm the brief) | Strategist |
| 2 | strategy | `strategy.json` | Strategist |
| 3 | concept-script | `concept.json` | Copywriter; Creative Director picks the concept and hook |
| 4 | shot-plan | `plan.json` | Shot planner |
| 5 | stock-probe | stock check in `plan.json`, `probe/` | Shot planner |
| 6 | storyboard | `storyboard/` | Shot planner |
| 7 | plan-review | `plan.md`, `report_plan.html` | Creative Director |
| | **Approval 1** | plan and storyboard | you |
| | **Part 2: Source** | | |
| 8 | source-search | `sources/candidates/`; after your yes, `assets/originals/` | Sourcers, up to 4 in parallel |
| 9 | rights-check | `rights.json` | Rights & scoring |
| 10 | score-pick | `sources.json`: best pick and a backup per asset | Rights & scoring |
| 11 | sources-review | `sources.md`, `report_sources.html` | Producer |
| | **Approval 2** | picked sources | you |
| | **Part 3: Produce** | | |
| 12 | treat-assets | `treat.json`, `assets/treated/` | Treatment & AI-fill artist |
| 13 | fill-gaps | `generated.json`, `assets/generated/` | Treatment & AI-fill artist |
| 14 | voice-music | `audio.json`, `audio/` | Editor & sound |
| 15 | compose-render | `edit.json`, `renders/master/` | Editor & sound |
| 16 | variants | `variants.json`, `renders/variants/` | Editor & sound |
| 17 | final-review | `qc/qc.json`, `delivery/` | Post-production Supervisor (master first, then every version) |
| | **Approval 3** | final videos | you |

Everything a run writes goes to `<data folder>\runs\<brand>-<date>\`, so a stopped run resumes where it left off. If you ask for a change to the final video, only the shots it affects are rendered again. After Approval 3 you are asked once whether to delete the working files; the videos, reports, rights record and data files stay.

What you get in `delivery/`:

- The 20 s video in the size you chose, plus 1:1, 16:9, 15 s, 6 s and second-hook versions.
- `report_produce.html`: the videos, seconds by source, every shot with its layers and sources, the measured checks and the AI items.
- `viewer.html`: plays the video beside its storyboard, with a note box per shot.
- `credits.txt` and `cost_time.csv`.

The reports for all three approvals are self-contained HTML files in Content Radar's report style, so each opens offline as one file.

Quality and rights features: existing material comes first (brand kit, then stock, then graphics made in the edit, then AI); the real pack, logo and price come only from the brand kit and are never generated or restyled; every number and claim needs a published source; only licences that allow ads pass, and every file keeps its source, licence copy and SHA-256; real frames of the top candidates are looked at before a pick; every render is measured for length, loudness, black and frozen frames; every AI clip and synthetic voice is labelled.

Cinematic is the default style. Two anime styles are experimental, and the 3D animated look is on hold until its samples are good enough.

## Folder structure

```
AGENTS.md              the agent: role, setup check, 3-part run, team, rules (read by every AI)
CLAUDE.md, GEMINI.md   pointers to AGENTS.md
setup.cmd              Windows installer (double-click)
requirements.txt       Python packages for the tools
.env.example           settings and API keys template (copied to .env; never commit .env)
agents/                11 role files: Executive Producer, 3 leads, 7 specialists
.opencode/agents/      the team registered as OpenCode sub-agents
setup/                 install scripts, model profiles, and team and browser files for the other AI tools
skills/                18 skills (SKILL.md + skill.json each) and registry.json
knowledge/             truth tags, layers, styles, music, writing, platforms, sources, licences, hooks, motion
  radar/               Content Radar's 54 parameters and shot, layer and asset lists (copy)
  examples/            a complete run, Parts 1 to 3, for a made-up brand
schemas/               JSON schemas for the files a run writes
templates/hf/          HyperFrames templates for the edit
workflows/             ComfyUI workflows for AI stills and clips
report_kit/            HTML report kit: styles, scripts, fonts, icons and page layouts
tools/                 Python tools (see "Tools"); mcp/ holds the Pixabay, Pexels and Freesound servers
evaluation/            skill test set: three Content Radar ideas to plan again after a change
tests/                 test suite
runs/                  a note only; run folders are written to the data folder
docs/                  run-flow diagram for readers
```

## Before your first run

### Setup (Windows)

1. Install Git, Node.js, ffmpeg and Google Chrome (see the table below).
2. Double-click `setup.cmd`. It asks for a data folder outside C: (Python, models, caches and runs go there) and a level. It can be run again at any time; finished steps are skipped.

   | Level | Includes | Needs | Disk |
   |---|---|---|---|
   | Lite | Planning, sourcing, editing, English voice | Any recent laptop | ~8 GB |
   | Full | Lite plus local AI images and video, Hindi and Hinglish voice | NVIDIA GPU, 8 GB+ | ~45 GB |

   On Lite, shots that would need AI are reported as gaps.
3. Add your free keys to `.env` (copy `.env.example` if the file is not there).
4. Run the setup check in this folder. It lists what is ready and what is missing, says what each gap costs the run, and fixes what it can by itself:

```
<data folder>\venv\Scripts\python.exe tools/setup_check.py --fix
```

The agent runs the check before every run and does not start until it prints `READY`.

| Item | Needed? | If missing | How to set it up |
|---|---|---|---|
| Content Radar folder with a finished run | Required | Nothing to produce from | Set `CONTENT_RADAR_DIR` in `.env` to the Content Radar folder |
| Node.js 22.19+ | Required | No editing or rendering | `winget install OpenJS.NodeJS.LTS` |
| ffmpeg + ffprobe | Required | No cutting, encoding or checks | `winget install Gyan.FFmpeg` |
| Google Chrome | Required | Pexels, Mixkit and other browser-only sites are not searched | google.com/chrome |
| Git | Required | Setup cannot fetch the ComfyUI add-ons | `winget install Git.Git` |
| Python 3.12, HyperFrames, models | Required | No renders, voices or AI fills | Installed by `setup.cmd` |
| Free disk space (15 GB+ after setup) | Required | Renders and AI fills may fail | Free some space on the data drive |
| `PIXABAY_API_KEY` | Required | No Pixabay search | pixabay.com/api/docs |
| `UNSPLASH_ACCESS_KEY` | Required | No Unsplash search | unsplash.com/developers |
| `FREESOUND_API_KEY` | Required | No Freesound search | freesound.org/apiv2/apply |
| `FREESOUND_CLIENT_ID`, `FREESOUND_CLIENT_SECRET` | Recommended | Only mp3 previews of sounds are downloaded | Same Freesound page, then run `python tools/mcp/freesound_mcp.py login` once |
| `HF_TOKEN` | Required for Full | FLUX and the Hindi voice cannot download | Hugging Face read token; accept the terms of `ai4bharat/indic-parler-tts` and `black-forest-labs/FLUX.1-schnell` |
| `PEXELS_API_KEY` | Optional | Pexels is searched in the browser | Pexels has paused new keys |

If `--fix` copied team or browser files, restart the AI tool so it loads them.

During a run keep the computer awake and plugged in. If a run stops (sleep, usage limit, network), say "Resume runs/<run folder>": it continues from the last finished step.

`.env` holds your keys: never share it or commit it (it is in `.gitignore`).

## Run it

Ask: **"Follow AGENTS.md. Start Content Forge from the Content Radar run runs/<brand>-<date>."** It then asks once for the idea, model profile, video size, voiceover language and style.

| AI | How |
|---|---|
| Claude Code | Open this folder (the setup check copies the team, browser and permission files). |
| OpenCode | Run `opencode` in this folder. It reads `AGENTS.md`, the skills and the sub-agents in `.opencode/agents/`. |
| Codex CLI | Run `codex` in this folder (the setup check copies the team to `.codex/agents/`). |
| Antigravity CLI | Open this folder in it (the setup check copies the team to `.agents/agents/`). |

Model profile **A** uses the strongest model for the creative and review roles and a fast one for searching; **B** uses one balanced model for every role. Both are set in `setup/profiles.json`.

## Team: Executive Producer and workers

The Executive Producer runs the job, hands each step to its owner and is the only one who asks you questions:

- **Part 1:** the Creative Director leads the Strategist, Copywriter and Shot planner, one at a time.
- **Part 2:** the Producer leads the Sourcers (one asset and one browser each) and Rights & scoring. An asset with no usable source goes back to Part 1 and is never forced.
- **Part 3:** the Post-production Supervisor leads the Treatment & AI-fill artist and Editor & sound, with one GPU job at a time.

Each worker writes only its own files, and `tools/validate.py` checks them before the next step starts. In a tool without sub-agents, the Executive Producer does each role's step itself, one after another.

## Tools

Run them with the data folder's Python (`<data folder>\venv\Scripts\python.exe`); `<run>` is the run folder.

```
python tools/setup_check.py [--fix]                what this machine is missing before a run; fixes what it can
python tools/registry.py list | search <text> | show <name> | check | build    skill registry
python tools/model_profile.py A | B | show         set or show each role's model
python tools/validate.py <run> [<file>]            steps done, errors, where to resume; or one file

python tools/fetch_kit.py <run> <K01> <url>        save a logo, pack photo or product image to the brand kit
python tools/kit_check.py <run>                    check the brand kit files and colours
python tools/hook_score.py <run>                   hook scores and wording warnings
python tools/probe.py <run>                        can each stock shot be found?
python tools/storyboard.py <run>                   one frame per shot and the board
python tools/render_plan.py <run>                  build plan.md

python tools/source_search.py search <run> <asset>    candidates for one asset from the free APIs
python tools/rights.py check <run>                 licence gate and automatic rejects
python tools/score.py rank <run>                   rank the candidates and pull frames of the top 3
python tools/music_check.py check <run> <asset> <key>    tempo, length, loop and lift of a track
python tools/download.py plan | run <run>          list, then download, the picks and backups
python tools/render_sources.py <run>               build sources.md and write the picks into the plan
python tools/render_report.py <run> [plan | sources]     build the Part 1 and Part 2 HTML reports

python tools/treat.py <run>                        trim, crop, grade and cut out the picked files
python tools/fill.py run <run>                     local AI fills through ComfyUI
python tools/audio.py voice | music | sfx | mix <run>    voiceover, music, sound effects and the mix
python tools/compose.py build | check | render <run>     the edit, rendered shot by shot
python tools/variants.py plan | build | check | render <run>    other sizes, cut-downs and second hook
python tools/qc.py measure <run>                   measured checks and review frames
python tools/render_delivery.py <run>              report, viewer, credits and cost log
python tools/cleanup.py <run> [--yes]              after Approval 3: list, then delete, the working files
```

## Quality check

```
python -m pytest tests -q
python tools/scorecard.py <run> <run> <run> --save
```

The test suite covers every step on made-up data and needs no network or GPU. After changing a skill, role file or guide, plan the three ideas in `evaluation/cases.json` again: the scorecard adds their review scores to `evaluation/results.csv`, so a drop shows up against earlier runs. The steps and pass rule are in [`evaluation/README.md`](evaluation/README.md).

## Knowledge source

`knowledge/radar/` is a copy of Content Radar's parameters and shot, layer and asset lists. When Content Radar changes, copy it again instead of editing the files:

```
python tools/setup_check.py --fix
```

## Data and sharing

- On the web the agent only searches and downloads: it never posts, buys or types a password.
- Before your yes, only small previews are saved from stock sites; after it, only the picks and backups are downloaded.
- A usage log in the data folder (links and dates, no media) keeps one clip from going to two competing brands.

## License

All rights reserved. See [`LICENSE`](LICENSE).
