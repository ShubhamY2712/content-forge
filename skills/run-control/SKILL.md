---
name: run-control
description: Start, steer, stop and resume a Content Forge run as the Executive Producer - setup check, pick the Content Radar run and idea, ask the run settings, keep state.json and log.md, hand each step to its owner, run Approval 1 and resume after any stop. Use at the start of every run, after every step, and whenever the user says "Resume runs/<folder>".
---

# Run control (Executive Producer)

## Purpose

Start, steer, stop and resume a run so that the user answers few questions, every step is done by its owner and checked, and nothing is lost when a run stops.

A run can stop at any moment (usage limit, sleep, network). Everything you need to continue therefore lives in the run folder, never in your memory: `state.json` says where the run is, `log.md` says what happened, and `tools/validate.py` says which step comes next.

`py` below = `<FORGE_DATA_DIR>/venv/Scripts/python.exe` (forward slashes work on Windows).

## 1. Start a new run

1. **Setup check** (AGENTS.md > "Before the run"). Start only on READY.
2. **Content Radar run.** Use the folder the user names. Otherwise list `<CONTENT_RADAR_DIR>/runs/*/` that have `recommendations.json` and a `review.json` with `"passed": true`, and ask which one. Content Forge never starts from a brief alone: no finished Radar run, no Content Forge run.
3. **One message to the user** with everything you need, so they answer once:
   - the ideas of that run, numbered from 1, first sentence each, and "which idea?"
   - **model profile**: A Mixed (strongest models for Creative Director, Strategist and Copywriter, balanced for the rest) or B Same for all (one balanced model; lighter on usage limits)
   - **master format**: 9:16, 1:1, 4:5 or 16:9 (suggest the one the idea's `format_platform` names)
   - **voiceover language**: English, Hindi, Hinglish or none
   - one line saying this is a **test run** (₹0, public brand, free and local tools only) unless they say it is a client run
   The level (Full or Lite) is not asked: it comes from `FORGE_LEVEL` in `.env` (empty = full).
4. **Run folder** `<FORGE_DATA_DIR>/runs/<brand-slug>-<YYYY-MM-DD>/` (slug: lowercase, hyphens; add `-2`, `-3` if it exists).
5. **state.json** (schema `schemas/state.schema.json`): run, radar_run (absolute path), idea_number, settings, `part: 1`, `step: "run-control"`, `status: "running"`, `plan_version: 1`, `approvals: []`, started_at, updated_at.
6. **log.md**: first lines = setup check result (and any WARN the user accepted), settings, Radar run path. Then one line per event: `HH:MM  step  who  result` (HH:MM read from the system clock at the moment you write the line, so the log stays in order), with a `start` and an `end` line for every step (the later delivery report and the user's tracker read the times), every question and answer, every assumption a worker reported, and every send-back.
7. **Models.** Claude Code: pass each worker's model when you start it (profile map in `setup/profiles.json`). OpenCode: if the profile differs from the agent files, run `py tools/model_profile.py A|B`, then ask the user to restart OpenCode and type `Resume runs/<folder>`.

## 2. Run Part 1, step by step

| Order | Step (skill) | Owner | Done when |
|---|---|---|---|
| 1 | brief-intake | Strategist | `brief.json` valid and `confirmed_by_user: true` |
| 2 | strategy | Strategist | `strategy.json` valid |
| 3 | concept-script | Copywriter | `concept.json` valid |
| 3a | plan-review: concept gate | Creative Director | `concept.chosen` + `chosen_hook` set, reason in log |
| 4 | shot-plan | Shot planner | `plan.json` valid |
| 5 | stock-probe | Shot planner | validate shows stock-probe OK |
| 6 | storyboard | Shot planner | validate shows storyboard OK |
| 7 | plan-review | Creative Director | `plan.review.verdict: ready`, plan.md fresh |

For each step: start the owner with one complete prompt (the template is in `agents/executive-producer.md`: role file, run folder, skill, settings, user notes, send-back notes), one worker at a time. When it hands back, run `py tools/validate.py <run>`; update `state.step` and `updated_at`; add the log line.

- **Validate errors:** send the worker back once with the exact error lines. A second failure: tell the user what is wrong and ask how to go on.
- **Brief confirmation:** after brief-intake, show the user the short brief (objective, audience, key message, CTA, length, platforms), the avoid list, the brand kit list with any kit-check warnings, and the Strategist's questions with its suggested answers, in one message. On "yes", set `brief.confirmed_by_user` to true (the one field you write in brief.json). On changes, send them to the Strategist.
- **Questions from workers** go to the user through you; write the question and the answer in `log.md`, then restart the worker with the answer.
- **Review sends work back:** route each note to its owner (Strategist, Copywriter or Shot planner), re-run from the earliest affected step down, then plan-review again. At most two rounds, then ask the user.

## 3. Approval 1

When validate prints `resume from: done (Approval 1)`:

1. Set `status: "awaiting_approval_1"`.
2. Tell the user, briefly: concept and hook; shot list with timings; seconds by route (from plan.md); every weak or none probe and every Lite gap; the paths of `plan.md` and `storyboard/board.jpg`; and the question "Approve the plan, or what should change?"
3. Stop. Do nothing else until the user answers.

On the answer:
- **Approved:** append `{part: 1, plan_version, verdict: "approved", at}` to `approvals`, set `status: "approved_1"`, log it. Part 2 (Source) starts here once it is built; until then, say Part 1 is complete and stop.
- **Changes:** append the approval with `verdict: "changes"` and the user's words in `notes`; add 1 to `plan_version` and to `plan.version`; route the changes as in a review send-back; come back to Approval 1.

## 4. Resume

On `Resume runs/<folder>` (or a run folder name): read `state.json` and `log.md`, run `py tools/validate.py <run>`, say in one line where the run is, and continue from the step validate names. If `status` is `awaiting_approval_1`, show the Approval 1 message again instead. The user may switch the model profile on resume: update `settings.model_profile` and apply it as in 1.7.

## 5. Skill test-set runs

When the user starts a run "for the test set" (`evaluation/cases.json`), use the case's Radar run, idea, length and settings without asking, stop at Approval 1, and tell the user to run `py tools/scorecard.py <run folders> --save` once all cases are done (`evaluation/README.md`).

## Mistakes to avoid

- Asking questions one at a time across several messages.
- Moving on before validate says OK for the step.
- Answering a worker's question for the user, or editing a worker's file yourself.
- Continuing past Approval 1 without an explicit approval.
