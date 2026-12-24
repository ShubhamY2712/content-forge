# Content Forge

**Version 1.2.0** · [Changelog](CHANGELOG.md)

Content Forge is an AI agent team that turns a content idea from [Content Radar](https://github.com/ShubhamY2712/content-radar) into a 20-second ad video. It builds the ad mostly from stock footage, free music and the brand's own assets. AI fills only the shots that nothing else can cover, and every file keeps its source and licence record.

It runs in Claude Code, OpenCode, Codex CLI or Antigravity CLI.

## How it works

| Part | What happens | What you approve |
|---|---|---|
| 1. Plan | Brief, strategy, concept and script, then every shot broken into layers and assets, with a storyboard | **Approval 1:** plan and storyboard |
| 2. Source | Each asset is searched, rights-checked and scored; the best file and a backup are downloaded | **Approval 2:** picked sources |
| 3. Produce | Assets are treated, gaps filled, voice and music added, and the video edited, rendered and checked | **Approval 3:** final videos |

An Executive Producer agent runs the job, three leads review the parts and seven specialists do the work. Each approval comes with an HTML report that opens offline. If you ask for a change to the final video, only the shots it affects are rendered again.

[`docs/Content_Forge_Run_Flow.html`](docs/Content_Forge_Run_Flow.html) shows the full flow; download it and open it in a browser.

## What you get

The run's `delivery/` folder holds:

- The 20 s video in the format you chose, plus 1:1, 16:9, 15 s, 6 s and second-hook versions
- A report with the measured checks and the seconds by source
- A viewer that plays the video beside its storyboard
- Credits, licence details and a cost log

## Rules it follows

- **Existing material first.** Brand kit, then stock, then graphics made in the edit, then AI.
- **Real product only.** The pack, logo and price come from the brand kit and are never generated or restyled.
- **Sourced facts.** Every number, price and claim needs a published source.
- **Licences that allow ads.** Watermarks, competitor logos and faces that imply endorsement are rejected. See [`knowledge/licences.md`](knowledge/licences.md).
- **AI is labelled.** Every AI clip and the synthetic voice are named in the credits.

Cinematic is the default style. Two anime styles are experimental.

## Setup (Windows)

1. Install Git, Node.js 22.19+, ffmpeg and Google Chrome.
2. Double-click `setup.cmd` and choose a data folder outside C: and a level:

   | Level | Includes | Needs | Disk |
   |---|---|---|---|
   | Lite | Planning, sourcing, editing, English voice | Any recent laptop | ~8 GB |
   | Full | Lite plus local AI images and video, Hindi and Hinglish voice | NVIDIA GPU, 8 GB+ | ~45 GB |

3. Add your free keys to `.env` (copy `.env.example` if the file is not there):

   | Key | Where to get it |
   |---|---|
   | `PIXABAY_API_KEY` | pixabay.com/api/docs |
   | `UNSPLASH_ACCESS_KEY` | unsplash.com/developers |
   | `FREESOUND_API_KEY`, `FREESOUND_CLIENT_ID`, `FREESOUND_CLIENT_SECRET` | freesound.org/apiv2/apply, then run `python tools/mcp/freesound_mcp.py login` once |
   | `HF_TOKEN` (Full only) | Hugging Face read token; accept the terms of `ai4bharat/indic-parler-tts` and `black-forest-labs/FLUX.1-schnell` |

4. Check the setup: `<data folder>\venv\Scripts\python.exe tools/setup_check.py`

Pexels, Mixkit and Coverr need no key; they are searched in the browser.

## Run it

Open this folder in your AI tool and point it at a finished Content Radar run:

```
Follow AGENTS.md. Start Content Forge from the Content Radar run runs/<brand>-<date>.
```

To continue a stopped run, type `Resume runs/<folder>`. To see which steps are done:

```
python tools/validate.py <run folder>
```

## Folders

| Folder | Contents |
|---|---|
| `AGENTS.md` | Main instructions, read first |
| `agents/`, `skills/` | Team roles and one skill per step |
| `knowledge/` | Guides, rules and a complete worked example |
| `tools/`, `schemas/` | Python tools and data formats |
| `templates/`, `workflows/`, `report_kit/` | Video templates, ComfyUI workflows and report layouts |
| `setup/` | Installer and settings for each AI tool |
| `tests/`, `evaluation/` | Test suite and skill test set |

## Tests

```
python -m pytest tests -q
```

The tests use made-up data and need no network or GPU.

## License

All rights reserved. See [LICENSE](LICENSE).
