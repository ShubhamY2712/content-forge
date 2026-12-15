"""Model profile A (mixed) or B (same model for all roles): writes each role's model into the team files.

  python tools/model_profile.py A|B       write the models of that profile
  python tools/model_profile.py show      print the model each role file has now

Models per tier and roles per profile live in setup/profiles.json (edit there, not here).
Claude Code: setup/claude-code/agents/*.md (and .claude/agents/*.md when present); the Executive Producer is the
main session, so its model is the one chosen in Claude Code, and it also passes each worker's model when it starts
one. OpenCode: .opencode/agents/*.md; OpenCode reads them at start, so restart it after a change. Codex CLI:
setup/codex/agents/*.toml (and .codex/agents/*.toml when present); the Executive Producer is the main Codex session.
Antigravity CLI: setup/antigravity/agents/*.md (and .agents/agents/*.md when present); only the tiers pro and flash
exist there; the Executive Producer is the main session.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "setup" / "profiles.json").read_text(encoding="utf-8"))
FOLDERS = {"claude": [ROOT / "setup/claude-code/agents", ROOT / ".claude/agents"], "opencode": [ROOT / ".opencode/agents"],
           "codex": [ROOT / "setup/codex/agents", ROOT / ".codex/agents"],
           "antigravity": [ROOT / "setup/antigravity/agents", ROOT / ".agents/agents"]}
EXT = {"claude": "md", "opencode": "md", "codex": "toml", "antigravity": "md"}


def models(profile):
    """role -> {"claude": ..., "opencode": ...}"""
    return {role: CFG["tiers"][tier] for role, tier in CFG["profiles"][profile].items()}


def set_model(path, model):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".toml":
        new = re.sub(r'(?m)^model = ".*"$', f'model = "{model}"', text, count=1)
        if new == text and not re.search(r'(?m)^model = ', text):
            new = f'model = "{model}"\n' + text
        if new != text:
            path.write_text(new, encoding="utf-8")
            return True
        return False
    new, n = re.subn(r"(?m)^model: .*$", f"model: {model}", text, count=1)
    if n == 0:  # no model line yet: add it before the closing --- of the front matter
        new = re.sub(r"(?s)\A(---\n.*?\n)---\n", lambda m: f"{m[1]}model: {model}\n---\n", text, count=1)
    if new != text:
        path.write_text(new, encoding="utf-8")
        return True
    return False


def main(args):
    if args[:1] == ["show"]:
        for tool, folders in FOLDERS.items():
            for folder in folders:
                for f in sorted(folder.glob(f"*.{EXT[tool]}")) if folder.exists() else []:
                    m = re.search(r'(?m)^model(?:: | = )"?([^"\n]*)"?$', f.read_text(encoding="utf-8"))
                    print(f"{tool:8} {f.relative_to(ROOT)}: {m[1] if m else '(session model)'}")
        return 0
    if len(args) != 1 or args[0] not in CFG["profiles"]:
        print(__doc__); return 1
    changed = []
    for role, m in models(args[0]).items():
        for tool, folders in FOLDERS.items():
            if tool in ("claude", "codex", "antigravity") and role == "executive-producer":
                continue  # main session: model chosen in Claude Code / Codex / Antigravity
            for folder in folders:
                f = folder / f"{role}.{EXT[tool]}"
                if f.exists() and set_model(f, m[tool]):
                    changed.append(str(f.relative_to(ROOT)))
    print(f"profile {args[0]}: {len(changed)} file(s) changed" + (": " + ", ".join(changed) if changed else ""))
    if any(c.startswith(".opencode") for c in changed):
        print("OpenCode: restart it so the new models load, then type: Resume runs/<folder>")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
