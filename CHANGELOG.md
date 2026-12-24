# Changelog

All notable changes to Content Forge are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.2.0] - 2026-12-24

Part 3, Produce: a run now goes from an approved plan and approved sources to finished videos. Run folders from 1.1.0 still work and can continue into Part 3.

### Added
- **Part 3, Produce.** Skills treat-assets, fill-gaps, voice-music, compose-render, variants and final-review; run-control extended to Approval 3, shot-by-shot redo and cleanup.
- **Treatment.** Every pick trimmed, cropped and graded to one look; kit files cut out and cleaned of baked labels, never recoloured. A `stock + real pack` clip gets the real product laid over the stock one, in every size.
- **AI gap fills.** Only for what nothing else covers, on the user's own computer: a FLUX.1 schnell still, animated with Wan 2.2. Two tries at most, each reviewed and tagged synthetic; after that the edit's stand-in stays.
- **Stylising.** Japanese anime (hand-drawn) and Painterly anime landscape as experimental looks, 3 s clips at most.
- **Voice, music and sound.** Indic Parler-TTS with Kokoro as the fallback, fitted to the script's timing and checked with Whisper; music stretched, looped and lifted to the brief; -16 LUFS mix.
- **Edit.** HyperFrames project from our own templates, text inside the strictest safe zone, cuts on the beat, rendered shot by shot so a change renders only its own shot.
- **Variants.** 1:1 and 16:9 recomposed, 15 s and 6 s cut-downs that keep voiced lines whole and end on the call to action, and a second hook.
- **Final review and delivery.** Eleven measured checks on every render, review frames, a produce report, a storyboard-vs-cut viewer with notes per shot, and a credits file that names AI clips and the synthetic voice.
- **Cleanup.** After Approval 3 the working files can be deleted once the user says yes; videos, rights record and data files stay.
- **Hook score and wording check** in Part 1 (warnings only), adapted from Instagram Agent Skill by Jake Schincariol (MIT).
- **Team.** Post-production Supervisor, Treatment & AI-fill artist and Editor & sound, with files for Claude Code, OpenCode, Codex CLI and Antigravity CLI and models in both profiles.
- The worked example (Garam Bottle Co.) runs through Approval 3; the run-flow diagram covers all three parts.
- 249 tests (406 in all).

### Changed
- `styles.json` gives each style a status: ready, experimental or held.
- Claude Code settings let one command run up to an hour (an AI fill takes about 22 minutes) and allow the tools in PowerShell as well as Bash.
- Every role file and host file carries the rule for any code a worker writes (Karpathy guidelines).
- Skills concept-script 1.3.0 and run-control 1.4.3.

### Held back
- 3D animated family-film look: the sample looked painted, not 3D, and added objects. Existing runs with this style still open, with a warning.

## [1.1.0] - 2026-12-15

Layered shots, styles, a music brief with a measured music check, and the script's words carried into sourcing. Run folders from 1.0.0 still read; their plans need the new layering and brand-light fields before they validate again.

### Added
- **Layered shots.** Every shot is a subject layer plus at least one layer on top; a product shot sits on its own L1 background (or a `stock + real pack` plate) and is never one full-frame clip. New L9 assets `Light / sun`, `Time of day`, `Atmosphere` and `Brand-colour light` (`knowledge/forge_assets.json`; Radar's lists stay an exact copy).
- **Alternate backgrounds.** Up to 2 per background (`alt_of`), only when the brief or concept needs other settings; sourced with a pick and a backup like any asset.
- **Brand-colour light.** `plan.brand_light` with the kit colour, on at least one product shot or the end shot; the Creative Director may drop it with a reason.
- **Styles.** A run setting asked at the start: Cinematic (default), Japanese anime (hand-drawn), Painterly anime landscape, 3D animated family-film look (`knowledge/styles.json`). Directions and storyboard frames follow the style; stock to be converted gets the route `stock + stylise` (converted in Part 3, counted as "stylised" in the split); Exact assets are never stylised; scoring judges how well each clip would convert.
- **Music brief and check.** Part 1 writes BPM range, mood, genre, vocals and an energy curve; `tools/music_check.py` measures each candidate track (tempo, length, loop point, lift) with librosa: keep, keep with a note for the edit (time-stretch up to 15 %, loop, add the lift) or reject. A track needs a passing check to be picked.
- **Script words in sourcing.** `tools/lines.py` gives the voiceover and on-screen text of each shot; plan.md, both reports, the Sourcer's search output and scores.json show them.
- **Codex CLI team.** Agent-role files in `setup/codex/agents/` with each role's model from profile A or B; a role whose model is not on the user's plan runs on the session model, logged.
- **Antigravity CLI.** The setup check writes `.agents/mcp_config.json` (stock MCPs and browsers) and copies team files from `setup/antigravity/agents/` to `.agents/agents/`; profile A gives leaders and specialists the `pro` tier and Sourcers `flash`, profile B `pro` for all. Antigravity reads AGENTS.md and `.agents/skills` itself.
- 37 tests, plus 29 regression tests from the boAt test runs and the Antigravity setup (157 in all).

### Changed
- `validate.py`: layering, alternates, brand-colour light, style and route, music brief, convertibility and music verdict on picks.
- Skills run-control 1.3.2, shot-plan 1.2.0, concept-script 1.2.0, storyboard 1.3.0, plan-review 1.2.0, stock-probe 1.2.0, source-search 1.1.1, score-pick 1.1.1, sources-review 1.1.1; role files of the team.
- The worked example (Garam Bottle Co.) follows the new rules.
- `librosa` and `pytest` added to the requirements.
- Cinematic storyboard frames are drawn as film stills from the style's keywords, like the other styles (no more marker sketches).
- An asset may leave a stock route at the probe only after the API searches ran and the browser source (Pexels, Mixkit) was searched; otherwise it stays stock with a GAP note for Part 2. A search-engine result does not count as searching a site.

### Fixed
Found in the boAt regression run in Codex CLI:
- Codex CLI's sandbox blocked the network, so every stock search failed: `setup/codex/config.toml` now sets the workspace-write sandbox with network access and the data folder as a writable root.
- The Playwright browsers did not start in time in Codex CLI: MCP servers get a longer startup timeout.
- A failed search was recorded as "found nothing": the probe now marks errors and gives the status `failed` when every search errored, and `validate.py` refuses a route change after one.
- A brand kit file saved under another kit id is now an error.
- The sources summary counted brand kit files as downloads.

Found in the boAt re-test in Antigravity CLI:
- Two Mixkit tracks share one page (Mixkit music has no page per track), so the usage log could not tell them apart: it now records the source and id of every file, and the clash check matches on them (older rows still match by page).
- Browser candidates could be judged on copies of one page screenshot: `score.py` refuses video frames that are all the same picture, and `validate.py` flags a pick judged on them.
- A snapshot the user agreed to skip (a site that blocks scripts) left `validate.py` failing: `download.py waive` records the user's yes in `sources.json`, validate shows it as WAIVED and `sources.md` lists it for Approval 2.

## [1.0.0] - 2026-12-06

First release: Part 1 (Plan) and Part 2 (Source), tested end to end on a public-brand test run (boAt, 20 s, 9:16), with both approvals given.

### Added
- **Part 1, Plan.** Skills brief-intake, strategy, concept-script, shot-plan, stock-probe, storyboard and plan-review; run-control for settings, state, resume and Approval 1.
- **Part 2, Source.** Skills source-search, rights-check, score-pick and sources-review; run-control extended for the facts recheck, parallel Sourcers, the single download question, gap send-backs to Part 1 and Approval 2.
- **Team.** Executive Producer; Creative Director, Strategist, Copywriter and Shot planner; Producer, Sourcer and Rights & scoring. Host files for Claude Code and OpenCode; model profiles A (mixed) and B (one model).
- **Rights.** Licence table, automatic rejects (watermark, competitor logo or product, endorsement face, burned-in text, low resolution), CC BY credit lines, SHA-256 and a saved licence page for every downloaded file, a check that the downloaded file is the one scored, and a usage log that prevents clashes between competing clients.
- **Search.** MCP servers for Pixabay, Pexels and Freesound; search adapters for Unsplash, Openverse, Wikimedia Commons, NASA, Internet Archive, The Met, the Art Institute of Chicago, Poly Haven and ambientCG; browser routes for Pexels, Mixkit and other browser-only sites.
- **Scoring.** Local CLIP pre-rank of every candidate, then 4-6 real frames of the top 3 per asset, with tool flags for faces, text, watermarks and logos.
- **Reports.** One self-contained HTML report per part (`report_plan.html`, `report_sources.html`) in Content Radar's report style, with links to every candidate and file.
- **Checks.** `validate.py` for every step of both parts; 90 tests on made-up data (no network or GPU); a worked example for a made-up brand covering both parts; a skill test set for Part 1.
- **Setup.** One-step Windows installer with Lite and Full levels; setup check that writes the MCP configuration for Claude Code, OpenCode, Codex CLI and Gemini CLI.
