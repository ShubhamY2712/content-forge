# Changelog

All notable changes to Content Forge are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned
- Part 3 (Produce): treatment, AI gap fills, voice, music and sound, edit and render in HyperFrames, all sizes and cut-downs, final review and delivery report.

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
