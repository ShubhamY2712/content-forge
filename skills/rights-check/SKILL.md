---
name: rights-check
description: Step 9 of Content Forge Part 2 (Rights & scoring) - the licence gate and automatic rejects for every candidate and brand-kit file before anything is scored or downloaded (Group C, unknown licences, low resolution, too short, avoid words, usage-log clashes), with credit lines for Group B and flags for what only the frames can show; writes rights.json. Use after every Sourcer has handed back, and again whenever new candidates are added.
---

# Rights check (Rights & scoring)

## Purpose

Nothing reaches the scoring step, let alone the video, unless it may legally run in a paid ad for this client. Most rejects are mechanical and the tool makes them; your job is to read what the tool cannot decide (unknown sizes, licence limits, competitor flags) and to keep the record clean, because every file in the final delivery must trace back to a licence that allowed it.

## Inputs

- `knowledge/licences.md` (the rules, in order), `knowledge/sources.md` (groups).
- In the run: `sources/candidates/*.json`, `plan.json` (search briefs: avoid words, minimum length), `brief.json` (brand, kit), the Content Radar run's `brief.json` (category) and `competitors.json`.
- `<FORGE_DATA_DIR>/usage_log.csv` (read by the tool for the clash check).

## Steps

1. `py tools/rights.py check <run>` writes `rights.json`: for every candidate `pass` or `reject` with reasons, plus flags; brand-kit files of each brand-kit asset as group `kit` (test runs: "test only, needs brand approval").
2. Read the summary lines. A `WARN <asset>: no candidate passed` goes straight to the Executive Producer in your hand-back: that asset needs more searching or will become a gap.
3. Read every **flag** on a passed candidate:
   - `size unknown`: ask (through your hand-back) the Sourcer to read the size on the page, or look yourself in the browser; a short side under 1080 px is a reject.
   - `Group B`: the credit line is written; check it reads correctly (title, creator, source, licence, link).
   - `competitor name in title/tags`: not a reject yet; note it for the frame review in score-pick.
4. Check the licence limits that a tool cannot judge: Mixkit items must be under the Free License; Coverr clips are fine for ads but not resale; NASA material must not show the NASA logo or imply NASA's endorsement; museum images must be public domain on the item page.
5. If a reject looks wrong (a source mis-labelled, a size reported wrongly), do not edit `rights.json` by hand: fix the cause (ask the Sourcer to correct the candidate) and run the check again. Rejects you made on the frames (score-pick `judge`) are kept when the check runs again.
6. `py tools/validate.py <run>`: rights-check OK.

## Self-check before hand-back

- Every candidate of every stock asset has a verdict; every brand-kit asset has its kit files.
- No Group C or `ads_ok: false` file passed; every Group B pass has a credit line.
- The clash check ran against the current usage log (the summary line gives the row count).

## Mistakes to avoid

- Passing a file because it is "probably fine": an unknown licence is a reject until the table in `licences.md` covers it.
- Treating "free to download" as "free for ads": editorial-only and non-commercial licences are common on free sites.
- Rejecting a clip only because its tags contain a word that is also a competitor's name ("noise", "boat"): the frames decide.
- Editing candidates or picks: candidates belong to the Sourcers, picks come in score-pick.

## Example

Worked example: `knowledge/examples/run-part2/rights.json`.

Garam Bottle Co.: 17 candidates checked before scoring (plus 4 brand-kit entries); A01 `pixabay:ex-103` rejected as low resolution (1280 x 720); A18 `freesound:ex-502` passes as Group B with its credit line; no clash. Three more were rejected later on their frames in score-pick (a watermark, a shot with no passenger, a competitor's flask), and the re-check kept those rejects.

## Hand-back

`rights.json: <pass> pass, <reject> rejected (<top reasons>); flags to resolve: <list or none>; assets with no pass: <list or none>`.
