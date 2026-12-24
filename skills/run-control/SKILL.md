---
name: run-control
description: Start, steer, stop and resume a Content Forge run as the Executive Producer - setup check, pick the Content Radar run and idea, ask the run settings, keep state.json and log.md, hand each step to its owner (Part 1 one at a time, Part 2 up to 4 Sourcers at once), ask once before downloads, route Part 2 gaps back to Part 1, run Part 3 with one GPU and one CPU job at a time, run Approvals 1, 2 and 3, redo only the shots the user wants changed, offer the cleanup once, and resume after any stop. Use at the start of every run, after every step, and whenever the user says "Resume runs/<folder>".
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
   - **style**: Cinematic (default: real footage, one grade) or one of the stylised looks in `knowledge/styles.json` whose `status` is not `held` (today Japanese anime (hand-drawn) and Painterly anime landscape), one line each from its `look`; say that a stylised look is experimental, is converted from stock in Part 3 (about 20 to 30 minutes a clip) and needs the Full level
   - one line saying this is a **test run** (₹0, public brand, free and local tools only) unless they say it is a client run
   The level (Full or Lite) is not asked: it comes from `FORGE_LEVEL` in `.env` (empty = full).
4. **Run folder** `<FORGE_DATA_DIR>/runs/<brand-slug>-<YYYY-MM-DD>/` (slug: lowercase, hyphens; add `-2`, `-3` if it exists).
5. **state.json** (schema `schemas/state.schema.json`): run, radar_run (absolute path), idea_number, settings, `part: 1`, `step: "run-control"`, `status: "running"`, `plan_version: 1`, `approvals: []`, started_at, updated_at.
6. **log.md**: first lines = setup check result (and any WARN the user accepted), settings, Radar run path. Then one line per event: `HH:MM  step  who  result` (HH:MM read from the system clock at the moment you write the line, so the log stays in order), with a `start` and an `end` line for every step (the later delivery report and the user's tracker read the times), every question and answer, every assumption a worker reported, and every send-back.
   `settings.style` holds the style id (`cinematic` when the user does not choose).
7. **Models.** Claude Code: pass each worker's model when you start it (profile map in `setup/profiles.json`). OpenCode: if the profile differs from the agent files, run `py tools/model_profile.py A|B`, then ask the user to restart OpenCode and type `Resume runs/<folder>`. Codex CLI: the roles in `.codex/agents/` carry the profile's models (`py tools/model_profile.py A|B` writes them); start each worker with its role name. If Codex refuses a role's model (not on the user's plan), start that worker without a role model (the session model) and log `HH:MM  models  EP  FALLBACK <role>: <model> not available, session model used`; never stop the run for it.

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
2. Tell the user, briefly: concept and hook; shot list with timings; seconds by route (from plan.md); every weak, none or failed probe and every Lite gap; the report to open first, `report_plan.html` (the whole plan with the storyboard, one file), then the paths of `plan.md` and `storyboard/board.jpg`; and the question "Approve the plan, or what should change?"
3. Stop. Do nothing else until the user answers.

On the answer:
- **Approved:** append `{part: 1, plan_version, verdict: "approved", at}` to `approvals`, set `status: "approved_1"`, `part: 2`, log it, and start Part 2 (section 4).
- **Changes:** append the approval with `verdict: "changes"` and the user's words in `notes`; add 1 to `plan_version` and to `plan.version`; route the changes as in a review send-back; come back to Approval 1.

## 4. Run Part 2 (Source), step by step

Leader: the Producer. Nothing is spent on a test run. The plan is not changed in Part 2 except by Part 1's owners when a gap is sent back.

| Order | Step (skill) | Owner | Done when |
|---|---|---|---|
| 0 | facts recheck | you | every `plan.facts` source page still says the fact word for word; `checked_on` updated; changes go to the Creative Director |
| 8 | source-search (search round) | Sourcer, one per stock asset, up to 4 at once | validate: source-search OK |
| 9 | rights-check | Rights & scoring | validate: rights-check OK |
| 10 | score-pick | Rights & scoring | validate: score-pick OK (gaps allowed here) |
| | **download question** | you, to the user | user's yes in `state.downloads_ok_at` |
| 8b | source-search (download round) | Sourcer, one per asset, up to 4 at once | validate: download OK |
| 11 | sources-review | Producer | validate: `resume from: done (Approval 2)` |

1. **Facts recheck** (before any search; Part 2 can take a day): open each fact's `source_url` and check the wording is still there. Unchanged: set `checked_on` to today (the one field you write in plan.json), then `py tools/render_plan.py <run>` so plan.md stays fresh. Changed or gone: stop and send it to the Creative Director (the script and end card depend on it).
2. **Sourcers in parallel.** One Sourcer per stock-route asset, at most 4 at a time, each with its own browser slot: `browser1` to `browser4`. The prompt names the asset and the slot ("Asset: A04. Browser: browser2. Round: search."). Start the next asset when one hands back. Assets with media `audio` or `music` need no Pexels browser; give them the remaining slots.
3. **Rights & scoring** runs once all Sourcers of the round are back: rights-check, then score-pick. Its flags to resolve (an unknown size, a missing screenshot) go to the Sourcer of that asset, then rights-check runs again.
4. **The download question, asked once.** Run `py tools/download.py plan <run>` and send the user one message: the files to download by source and their count, the browser-only items listed separately, and "Download these <n> files? Nothing else is downloaded." On yes, write `downloads_ok_at` (system clock) in `state.json` and log it; then start the download round (same parallel rule). On no or changes, log the answer and ask what to change.
5. **Gaps** (from score-pick, or the Producer's review): a gap is never fixed inside Part 2. Send it to the Creative Director with the reason and proposal: the Shot planner rewrites the shot or moves a Mood asset to the AI route; the Creative Director reviews the change (plan-review gate 2 on the changed shots only); `plan_version` and `plan.version` go up by 1; write one line per change in `sources.json.plan_changes`; then the changed asset goes through source-search → rights-check → score-pick again. A Demo asset is never moved to AI. If the change alters what the ad says or shows beyond that shot, ask the user before it goes ahead.
6. **Producer review send-backs** go to their owner (Sourcer or Rights & scoring), at most two rounds, then ask the user.

## 5. Approval 2

When validate prints `resume from: done (Approval 2)`:

1. Set `status: "awaiting_approval_2"`.
2. Tell the user, briefly: the pick and backup per asset (one line each with source and licence), seconds by source (stock / brand kit / made in edit / AI, from `sources.md`), every Group B credit line, every plan change made for a gap, anything the Producer flagged, the report to open first, `report_sources.html` (every pick and backup with its frames and links, every candidate found, the rights record), then the paths of `sources.md` and `plan.md` and the folder `assets/originals/`, and the question "Approve the sources, or what should change?"
3. Stop. Do nothing else until the user answers.

On the answer:
- **Approved:** append `{part: 2, plan_version, verdict: "approved", at}`, set `status: "approved_2"`, run `py tools/rights.py log-usage <run>` (adds every pick and backup to the usage log for the clash check, by source and id), log it. Then set `part: 3`, `status: "running"` and start Part 3 (section 6).
- **Changes:** append the approval with `verdict: "changes"` and the user's words in `notes`; route each change to its owner (a different pick: Rights & scoring; more searching: Sourcer; a shot change: Part 1 as in 4.5); come back to Approval 2.

## 6. Run Part 3 (Produce), step by step

Leader: the Post-production Supervisor. Nothing is spent on a test run. The script, the facts and the picks are fixed: Part 3 decides how they look and sound.

| Order | Step (skill) | Owner | Done when |
|---|---|---|---|
| 12 | treat-assets | Treatment & AI-fill artist | validate: treat-assets OK |
| 13 | fill-gaps | Treatment & AI-fill artist | validate: fill-gaps OK (passed, or covered by a stand-in) |
| 14 | voice-music | Editor & sound | validate: voice-music OK |
| 15 | compose-render (master) | Editor & sound | validate: compose-render OK |
| 17 | final-review of the master | Post-production Supervisor | verdict `ready` |
| 16 | variants | Editor & sound | every version rendered, or skipped with a reason |
| 17 | final-review of every render, delivery pack | Post-production Supervisor | validate: `resume from: done (Approval 3)` |

1. **Two workers at most, one GPU job and one CPU job.** Treatment (CPU) can run beside the voice (GPU); an AI fill (GPU, about 20 minutes a try) beside the mix or the edit. The tools hold the slots (`tools/jobs.py`), so a second GPU job waits instead of running out of memory.
2. **Long jobs** (an AI fill about 22 minutes, a full render several, stills 3): run the command in the foreground with a timeout of 60 minutes. A worker never hands back while its command runs: some hosts stop the command when the worker ends. No output for a while is normal; do not start the same job again. If the host cuts the command off anyway, run it yourself in the background and wait for it to end.
3. **The master first.** Variants are cut from it, so they start only once the Supervisor calls it ready; any later change to the master makes them out of date.
4. **An AI shot shows a person or is realistic:** show the user the first frames and each try before it counts as passed. After two failed tries, one fresh stock search, then the edit stand-in stays.
5. **Send-backs** from the review go to one owner, one shot at a time, at most two rounds per shot, then ask the user.
6. **Scratch files and backups** (test frames, copies of a recipe before a change) go in `<FORGE_DATA_DIR>/tmp/<run>/`, never in the run folder: cleanup keeps everything there it does not know.

## 7. Approval 3

When validate prints `resume from: done (Approval 3)`:

1. Set `status: "awaiting_approval_3"`.
2. Tell the user, briefly: the videos (master, sizes, cut-downs, hook B or why it was not made), seconds by source, every AI item and the synthetic voice, Group B credit lines, anything letterboxed or left out of a cut-down, the Supervisor's notes, cost. The file to open first is `delivery/report_produce.html`; then `delivery/viewer.html`, which plays the cut beside the storyboard and has a note box per shot. Ask: "Approve the videos, or what should change, shot by shot?"
3. Stop. Do nothing else until the user answers.

On the answer:
- **Approved:** append `{part: 3, plan_version, verdict: "approved", at}`, set `status: "approved_3"`, log it, then ask the cleanup question (section 8).
- **Changes to shots:** append the approval with `verdict: "changes"` and the user's words in `notes` (or the rows of the `change_requests.csv` the viewer saved), then redo only those shots:
  1. Set `status: "running"`. Each note goes to its owner: picture and position to Editor & sound (`edit_recipe.json`), crop, cut-out or AI fill to the Treatment & AI-fill artist (`--only <asset>`), voice and music to Editor & sound.
  2. `py tools/compose.py build <run>` and `render <run>`. The render line names what was rendered and what stayed; a shot nobody asked about must be under "unchanged". If it is not, find out why before going on.
  3. `py tools/variants.py build <run>` and `render <run>` (again only the changed shots), `py tools/qc.py measure <run>`, the Supervisor looks at the changed shots, `py tools/render_delivery.py <run>`, validate, and back to Approval 3 with one line per change.
- **A change to what the ad says, shows or uses** (script, a new shot, another clip) is not a Part 3 change: a new clip goes back to Part 2 (score-pick or source-search, Approval 2 for the changed picks), a new line or shot to Part 1 (Creative Director, `plan_version` + 1, Approval 1 for the changed shots). Say which before starting, because it costs an approval.

## 8. Cleanup, asked once after Approval 3

1. Run `py tools/cleanup.py <run>` (deletes nothing) and ask, with its numbers: "Delete this run's working files? Frees <n> MB. Keeps the final videos, the rights record and all the run's data files."
2. **Yes:** `py tools/cleanup.py <run> --yes`, log what it freed. **No, or no clear answer:** log it and leave everything. Do not ask again.
3. A redo after a cleanup starts with `py tools/download.py run <run>`: it fetches the missing picks again and checks each against its scored frames; browser-only sources are listed for the Sourcer. Then Part 3 from treat-assets.

## 9. Resume

On `Resume runs/<folder>` (or a run folder name): read `state.json` and `log.md`, run `py tools/validate.py <run>`, say in one line where the run is, and continue from the step validate names. If `status` is `awaiting_approval_1`, `_2` or `_3`, show that approval message again instead. If it is `approved_2` (a run from before Part 3, or stopped right after the approval), set `part: 3` and `status: "running"` and start section 6. If it is `approved_3`, the run is finished: ask the cleanup question only if `log.md` has no answer to it. If validate stops at `download` with "the user's yes", ask the download question (4.4). The user may switch the model profile on resume: update `settings.model_profile` and apply it as in 1.7.

## 10. Skill test-set runs

When the user starts a run "for the test set" (`evaluation/cases.json`), use the case's Radar run, idea, length and settings without asking, stop at Approval 1 (the test set covers Part 1), and tell the user to run `py tools/scorecard.py <run folders> --save` once all cases are done (`evaluation/README.md`).

## Mistakes to avoid

- Asking questions one at a time across several messages.
- Moving on before validate says OK for the step.
- Answering a worker's question for the user, or editing a worker's file yourself.
- Continuing past any of the three approvals without an explicit approval.
- Downloading anything before the user's yes, or asking the download question more than once.
- Fixing a gap inside Part 2 (a new query is fine; a new shot is a Part 1 change).
- Running `cleanup.py --yes` on anything but a clear yes to the cleanup question. "Approved" is not that yes.
