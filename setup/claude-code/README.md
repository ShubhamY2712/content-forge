Claude Code files for Content Forge. `tools/setup_check.py --fix` copies them into place with this machine's paths:
- `agents/*.md` → `.claude/agents/` (the workers of all three parts; the Executive Producer is the main session)
- `mcp.json` → `.mcp.json` (stock MCPs and browsers)
- `settings.json` → `.claude/settings.json` (lets a run work in FORGE_DATA_DIR\runs and run the tools without stopping for approvals, and lets one command run up to an hour: an AI fill takes about 22 minutes)
