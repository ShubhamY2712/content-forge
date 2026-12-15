---
name: sources-review
description: Step 11 of Content Forge Part 2 (Producer) - script checks, then the Producer's quality review of every pick, backup, licence record, credit line and the stock/brand-kit/edit/AI split; writes the picks into plan.json and plan.md, renders sources.md, sends work back to its owner or gaps to Part 1, and hands a ready Part 2 to the Executive Producer for Approval 2. Use after score-pick and the downloads are OK.
---

# Sources review (Producer)

## Purpose

Approval 2 is the user's last look before production spends time on these files. The scripts prove the paperwork (licence, hash, snapshot, scored = downloaded); you judge whether the sourcing is good enough to cut a strong ad from, and whether anything in the rights record would embarrass the client later.

## Inputs

- In the run: `sources.json`, `rights.json`, `sources/scores.json`, `sources/frames/`, `plan.json`, `plan.md`, `storyboard/board.jpg`, `state.json`.
- `knowledge/licences.md`, `knowledge/truth_tags.md`, `knowledge/platforms.md`.

## Steps

1. **Checks first:** `py tools/validate.py <run>` must show source-search, rights-check, score-pick and download as OK (and `py tools/download.py verify <run>` OK). Errors go back to their owner (Sourcer for searches and downloads, Rights & scoring for rights and picks) through the Executive Producer before any review.
2. **Write the plan update:** `py tools/render_sources.py <run>`. It writes `sourced` into every asset of `plan.json` and the split (seconds carried by stock, brand kit, made in edit, AI), renders `plan.md` again, and writes `sources.md` (pool summary, picks, candidates looked at, rights manifest, credit lines, gaps) and the human-readable `report_sources.html` (Content Radar report style: frames, links to every candidate, rights record). Open the HTML report for your review: it is what the user reads at Approval 2.
3. **Review**, shot by shot, with `sources.md`, the frames of each pick and backup, and the storyboard side by side:
   - **Fit:** does the pick carry the shot as directed (action, setting, framing after the crop, length)? Would the backup really work if the pick fails?
   - **Truth:** Demo stock is representative and shows no other brand's product; Exact assets are kit files only; nothing implies an endorsement.
   - **Rights:** every file has licence, creator, snapshot and hash (or a snapshot the user waived, listed under "Waived by the user"); Group B credit lines are correct and the plan has a place to show them; nothing Group C; no clash.
   - **Pool:** were the right sources searched (Pexels for Indian settings, the probe note's angle)? A thin pool with a 2/5 pick is worth one more search round.
   - **Split:** the seconds by source read sensibly (stock, brand kit, made in edit, stylised, AI); there is no fixed target, so the question is only whether a stock-able shot went to AI or edit without reason.
   - **Layers:** every background, alternate and light or atmosphere overlay has a pick that fits the shot it goes under or over (same direction of light, a plain background for overlays).
   - **Music:** the pick keeps one tempo and style for the whole video; every `keep with note` fix is one Part 3 can really do.
   - **Style:** in a stylised run, every `stock + stylise` pick is judged good or fair for conversion; the pack, logo and price stay real.
4. **Gaps:** every gap left by score-pick goes to the Executive Producer with its proposal (rewrite the shot, or the AI route for a Mood asset). The Executive Producer routes it to the Creative Director and Shot planner in Part 1; the changed asset then comes back through source-search → rights-check → score-pick. Write each resulting plan change as one line in `sources.json.plan_changes` (Executive Producer) so Approval 2 shows it.
5. **Verdict:** write `sources.review` (`verdict` ready or changes, `notes`, `at`). Notes are instructions with the asset, the change, why and the owner ("A04: search Pexels 'covering ear train' again; the pick is 2/5 and the man looks Western - Sourcer"). Run `py tools/render_sources.py <run>` again so the review is in `sources.md`, then `py tools/validate.py <run>` until it says `resume from: done (Approval 2)`.

## Self-check before hand-back

- validate says done (Approval 2); `sources.md`, `plan.md` and both HTML reports are fresh (render_sources.py writes them).
- Every note has an owner; no gap is left on a stock route.
- You looked at the frames of every pick, not only the table.

## Mistakes to avoid

- Passing a weak pick because "Part 3 can fix it": treatment fixes colour and framing, not the wrong action or the wrong country.
- Changing picks or the plan yourself: send them back.
- Approving a backup that is the same clip, or a brand-kit backup that would not work on the footage (white vs black logo).
- Forgetting the credit lines: a Group B file without a place to show its credit cannot run in a paid ad.

## Example

Worked example: `knowledge/examples/run-part2/sources.md` and the review in `sources.json`.

Garam Bottle Co.: 9 assets sourced (5 stock, 4 brand kit), every pick 4-5/5 with a backup or a kit note; split stock 10 s / brand kit 6.5 s / made in edit 3.5 s; verdict ready with three notes for Part 3 (trim the A04 backup before the look into the lens, composite the real flask over A08, the CC BY credit if the A18 backup is used).

## Hand-back

`<ready|changes>; split stock <s> s / brand kit <s> s / edit <s> s / AI <s> s; <k> notes (<owners>); gaps sent to Part 1: <list or none>`.
