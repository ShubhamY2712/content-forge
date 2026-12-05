# Skill test set

The team's quality can slip without anyone noticing when a SKILL.md, a role file or a knowledge guide changes. This set catches that: the same three Content Radar ideas are planned again and compared with the earlier results.

## When

After any change to `skills/`, `agents/` or `knowledge/` that could change a plan, and before pushing to GitHub.

## How

1. For each case in `cases.json`, start a Content Forge run in Claude Code with the case's Radar run, idea, length and settings, and say "test-set run, stop at Approval 1".
2. `py tools/scorecard.py <run folder 1> <run folder 2> <run folder 3> --save` adds one row per run to `results.csv` (with the skill versions used).
3. Open each `plan.md` and the board yourself for one minute: the Creative Director scores its own team's plan, so a person's look is the real check.

## Pass rule

- Every run: validate OK, every rubric score 3 or more.
- Average score not lower than the last saved row for the same case, and no new `none` probes left on a stock route.
- If a case gets worse, the change is reverted or fixed before it is kept.
