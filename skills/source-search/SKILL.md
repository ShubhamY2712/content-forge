---
name: source-search
description: Step 8 of Content Forge Part 2 (Sourcer, up to 4 at once, one asset each) - search every allowed source for one stock-route asset of the approved plan (free APIs and our MCPs through tools/source_search.py, then a few browser searches on Pexels, Mixkit and the music sites), record every search and usable result in sources/candidates/<asset>.json; later, after the user's yes, download that asset's pick and backup with hash and licence snapshot. Use when the Executive Producer starts a Sourcer on an asset, and again for the download round.
---

# Source search (Sourcer)

## Purpose

Find what already exists for one asset, from every source the rules allow, so the Rights & scoring role has real choice. A thin pool forces a weak pick or an AI fill later; a pool full of toy trains wastes everyone's time. You search wide but short, filter hard, and record everything you did so the pool summary can show it.

You work on **one asset**. Up to four Sourcers run at once, each on its own asset and its own browser (`browser<N>`, N = the slot in your prompt), so never touch another asset's file.

## Inputs

- In the run: `plan.json` (your asset: description, search brief, probe results and note from Part 1, production note), `state.json`.
- `knowledge/sources.md` (which sources, which route), `knowledge/licences.md` (licence per source).
- The Part 1 probe: its `note` often says exactly where to look next. Start there.
- The words said or shown in your asset's shot: `search` prints them as a `LINE` (also under the shot's direction in plan.md). The clip has to work under those words: a man saying "Can you hear me?" needs a phone at his ear, not a man listening to music.
- Alternate backgrounds (`alt_of`): same framing and light as the main background, a different setting. Light and atmosphere overlays (L9 `Light / sun`, `Atmosphere`): search for the effect on a plain or black background ("light leak", "dust particles", "sun flare") so it can be laid over the shot.
- Stylised runs (`stock + stylise` assets): search for content only, never for the look (no "anime", "cartoon" in queries); prefer one clear subject, simple motion, clean backgrounds and even light (the style's `convertible_stock` in `knowledge/styles.json`).

## Steps: search round

1. **API sources:** `py tools/source_search.py search <run> <asset>`. It runs the asset's 1-3 word queries (plus "indian …" variants when the shot needs an Indian setting) on the API sources for the media (video: Pixabay, Wikimedia, NASA, Internet Archive, plus Pexels if a key is set; photo: Pixabay, Unsplash, Openverse, Wikimedia; audio: Freesound, Openverse; music: Openverse, Internet Archive) and keeps results whose title or tags match `search.tags` and none of `search.avoid`. Museum and texture sources (Met, AIC, Poly Haven, ambientCG) are searched only when `search.sources` names them. A `WARN` line means a source was skipped (key missing, rate limit): say so in the hand-back.
2. **Browser** (`browser<N>`), a few searches, never bulk:
   - video and photo: Pexels first (strongest for Indian settings), e.g. `https://www.pexels.com/search/videos/<query>/?orientation=portrait`; then Mixkit or Coverr if Pexels is thin;
   - sound effects: Pixabay sound effects, Mixkit sound effects;
   - music: Pixabay Music, Mixkit music, YouTube Audio Library (only "no attribution required"); instrumental only; follow `plan.music_brief` (tempo range, mood, genre; sites with a BPM or mood filter: use it). For Pixabay tracks marked "Content ID Registered", note it in `--note` (Rights & scoring decides).
   Use 2-4 short queries per asset, different angles from the API queries (a setting word, an action word, a mood word). Record **every** search, including the empty ones: `py tools/source_search.py browse <run> <asset> --source pexels --query "mumbai local" --total 40`.
3. **Add usable browser results** (up to 6 per asset): open the item page, read the creator, size and length, save a screenshot of the item as `sources/thumbs/<asset>/<source>_<id>.png`, then
   `py tools/source_search.py add <run> <asset> --source pexels --id <id> --page <item url> --title "<title>" --creator "<name>" --width <w> --height <h> --duration <s> --thumb sources/thumbs/<asset>/pexels_<id>.png --query "<query>" --note "<what you saw: the moment, faces, marks>"`. The title is the page's own title; your observations go in `--note`, so reports stay readable.
   "Usable" means it could carry the shot: right action, right setting, framing that survives the crop to the master format. Skip what Rights & scoring would reject anyway: any watermark, a competitor's product, burned-in text, a person presenting to camera.
4. **Check:** `py tools/source_search.py status <run>` shows your asset with candidates; `py tools/validate.py <run>` shows no error for your asset under source-search (Pexels searched for video, an Indian-setting query when the shot needs one).

## Steps: download round (only after the Executive Producer says the user agreed)

The Executive Producer asks the user once, with `py tools/download.py plan <run>` (sources and file count). Downloads start only when `state.json` has `downloads_ok_at`.

1. API sources: `py tools/download.py run <run> --assets <asset>`. A clip that is the pick or backup of more than one asset is downloaded once; the others point to the same file. downloads the pick and the backup into `assets/originals/`, hashes them (SHA-256), saves the licence page and the item page (the licence snapshot) and compares a frame of the download with the frame that was scored.
2. Browser sources: download the one file from the item page (the free licence option; for Mixkit, check it says Free License, not Restricted), then `py tools/download.py register <run> <asset> pick|backup <downloaded file>`. If the snapshot cannot be fetched (the site blocks scripts), save the licence page and the item page from the browser as files and add `--snapshot <licence page file> <item page file>`. If the site will not show the page at all (a Cloudflare 403), stop and ask the Executive Producer: only on the user's yes, `py tools/download.py waive <run> <asset> pick|backup licence|page --reason "<what happened; user said go ahead>"`.
3. If the match check fails, look at `sources/frames/<asset>/<role>_download_*.jpg` next to the scored frames. A different clip: delete it, find the right file. The same clip (for example a page screenshot that includes the player's frame): register again with `--checked-by-eye "<what you compared>"`.
4. `py tools/download.py verify <run>` must end with `OK`.

## Self-check before hand-back

- Every search you ran is in the file, browser ones included, with an honest result count.
- The browser results you added have a screenshot, a size and a length; you did not add anything you would reject yourself.
- You searched the angle the Part 1 probe note asked for.
- Download round: one file per pick and backup, originals untouched, `verify` OK.

## Mistakes to avoid

- Long queries: Pixabay matches any single word, so "man talking on phone in crowded train" returns lipstick and puppies. Keep to 1-3 words and let the tags filter narrow.
- Clicking through dozens of result pages or downloading to "have a look": the sites forbid bulk collection, and the scoring step looks at previews, not downloads.
- Writing to another asset's file, or to `rights.json` / `sources.json` (not yours).
- Stopping after an empty API search: most Indian-context video comes from the browser.
- Picking: you collect, Rights & scoring picks.

## Example

Worked example: `knowledge/examples/run-part2/sources/candidates/A04.json` (API and browser searches, Pexels results added with screenshots).

Asset A01 (Indian man on a call in a crowded local-train doorway, video, portrait): the API round finds 2 candidates (a Kolkata EMU clip on Wikimedia, an archive film); the probe note says Pexels "train commuter doorway" and "man talking phone train" first; the browser round records 3 Pexels searches (40, 12, 0 results) and adds two clips with screenshots, sizes and lengths; status shows A01 with 4 candidates.

## Hand-back

- Search round: `<asset>: <n> candidates (<by source>); searches <api>/<browser>; sources skipped: <list or none>; note: <anything Rights & scoring should know>`.
- Download round: `<asset>: pick and backup downloaded, verify OK` or the exact error line.
