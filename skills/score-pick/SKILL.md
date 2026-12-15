---
name: score-pick
description: Step 10 of Content Forge Part 2 (Rights & scoring) - local CLIP pre-rank of every candidate that passed the rights check, then a look at 4-6 real frames of the top 3 per asset (watermark, competitor product, endorsement face, burned-in text, quality, fit), then the best pick and one backup per asset with the reason, brand-kit picks, and gaps sent back to Part 1. Use after rights-check is OK.
---

# Score and pick (Rights & scoring)

## Purpose

Pick the best file **for each asset**, plus a backup that could replace it without a reshoot. The goal is the best clip per asset, not a matching set for the whole video: the edit in Part 3 makes them sit together. The CLIP rank is cheap and sees everything; your eyes are expensive and see only the top 3, so the rank decides what you look at and your eyes decide what is used.

## Inputs

- `rights.json`, `sources/candidates/*.json`, `plan.json` (description, context, production note, probe note per asset), `knowledge/licences.md` (frame rejects), `knowledge/platforms.md` (safe zones, master format).
- The asset's storyboard frame (`storyboard/SH0x.png`): what the shot should feel like.

## Steps

1. **Rank:** `py tools/score.py rank <run> --assets <id>`, one asset per call: a whole run (hundreds of sounds, preview downloads) can outlast a tool's time limit, and a stopped rank leaves half-written frames. For every passed candidate it scores the thumbnail with CLIP against the asset description and against `search.context` (setting counts as much as content), keeps the order in `sources/scores.json`, and for the top 3 takes 5 frames from a small preview (Pixabay/Pexels renditions, Wikimedia transcodes, NASA and Internet Archive previews; the preview is deleted after). It adds tool flags per candidate: faces (count, largest face share), and CLIP's guess at watermark, text and logo. Sounds and music have no frames: they are ranked in search order.
2. **Fill missing frames:** for every top-3 video with fewer than 4 frames (browser sources, previews too big), open the item page in your browser, play the clip, take 4-6 screenshots of the playing clip at different points (never the search page or the page around the player: `frames` refuses copies of one picture), and add them: `py tools/score.py frames <run> <asset> <key> <shot1.png> … <shot5.png>`. A browser candidate ranked outside the top 3 can be added the same way when you have reason to think CLIP under-ranked it (screenshots often score lower than clean thumbnails).
3. **Look at every frame** of each top candidate and judge it: `py tools/score.py judge <run> <asset> <key> --verdict ok|reject --score 1-5 --note "<what you saw>" [--reason watermark|competitor|endorsement|text|quality|content]`.
   Reject for: any watermark or channel mark; a competitor's logo or product (same category: for earbuds, any other brand's earbuds or AirPods-style stems; other brands' logos are fine); a recognisable person who seems to endorse something (looking into the lens and presenting, holding a product up); burned-in text or subtitles; visible low quality; or content that does not match the shot (wrong action, place, era, people). A reject is written into `rights.json` too, so the file can never be picked.
   Score the ok ones 1-5 on fit: action and setting (Indian setting when the context asks), framing after the crop to the master format with the safe zones clear, light and mood next to the storyboard frame, usable length, and how much treatment it needs.
   Sounds and music: judge on title, tags, length, licence and the preview link (listen in the browser when you can); the user hears the picks at Approval 2.
   **Music:** before judging a track ok, measure it: `py tools/music_check.py check <run> <asset> <key>` (or `--file <audio>` for a browser track you could only play). It measures tempo, length, a clean loop point and the lift at the end against `plan.music_brief`: `keep`, `keep with note` (time-stretch up to 15 %, loop to length, or add the lift in the edit; the fixes travel with the pick to Part 3) or `reject` (more than 15 % off tempo, too short with no loop). Mood and genre are yours: a track in the wrong mood or genre is a reject, reason `content`. A track needs a passing music check to be picked. A Pixabay track marked "Content ID Registered" (the Sourcer notes it) is never the pick: at most the backup, and its note says so (`score.py pick` refuses it as a pick).
   **Words in the shot:** `scores.json` carries each asset's `line` (voiceover and on-screen text of its shot); a clip that fights those words is not a fit, however clean.
   **Stylised runs** (`stock + stylise` assets): also judge how well the clip would convert to the style: `--convert good|fair|poor` (scores.json shows the style's `convert` notes: what converts well and what does not). Poor = crowds, fast shake, motion blur, small text, busy patterns, dark scenes. A clip judged poor cannot be picked.
4. **Pick:** `py tools/score.py pick <run> <asset> --pick <key> --backup <key> --why "<one line>"`. The backup must be a different file that could carry the same shot. If only one candidate survives, use `--backup-note "<why there is no second>"` and say it in the hand-back: the Producer decides whether more searching is worth it.
5. **Brand kit:** `py tools/score.py kit <run>` picks the planned kit file for every brand-kit asset and, as backup, another kit file of the same type (a logo in another colour or format). Look at the pairs: a black logo is no backup for a white logo on dark footage; then say so in the hand-back.
6. **Gaps:** an asset with no usable candidate after the browser round: `py tools/score.py gap <run> <asset> --reason "<what is missing>" --proposal rewrite|"AI route"`. Demo assets cannot go to AI (truth rules): propose a rewrite. You do not change the plan: the Executive Producer sends the gap back to Part 1.
7. `py tools/validate.py <run>`: score-pick OK.

## Self-check before hand-back

- Every stock asset has a pick with a judged-ok frame set (4+ frames for video) and a backup or a backup note; every brand-kit asset has its kit pick.
- Every reject you made has a reason a person could check on the frame.
- The why line says what makes the pick better than the backup.

## Mistakes to avoid

- Trusting the CLIP order without looking: CLIP likes clean, generic frames and does not see small watermarks or a competitor's earbud.
- Picking for a "consistent look" across shots at the cost of the best clip for each asset; grading in Part 3 unifies the look.
- A backup that is the same clip in another size, or a clip from a different action that would need a new script.
- Rejecting a good clip for a non-competing logo in the background (allowed).

## Example

Worked example: `knowledge/examples/run-part2/sources/scores.json` and `sources.json` (A01: a watermark reject; A08: a competitor's flask rejected on the frames).

A01 (crowded local-train doorway, call): CLIP ranks a Pexels clip first (0.31 + setting 0.28); its 5 frames show an Indian man in a doorway, no marks, earbud dark and unbranded → ok 4/5. Second, a Pexels platform clip, ok 3/5 (establishing plate; the shot would start wider). Third, a Wikimedia Kolkata EMU exterior, reject content (no person, wrong framing). Pick the doorway clip, backup the platform clip, why "only clip with the caller in the doorway; platform clip keeps the train story if the pick fails".

## Hand-back

`picked <n>/<m> stock assets (+<k> kit); rejected on frames: <n> (<reasons>); no backup: <list or none>; gaps: <asset: proposal, ...> or none`.
