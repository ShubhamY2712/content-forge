---
name: stock-probe
description: Step 5 of Content Forge Part 1 (Shot planner) - a quick availability check of every stock-route asset before the plan is locked - short API searches with a tag filter, CLIP ranking with a setting score, a frame check of the top thumbnails, a few browser searches for Pexels and music - then rewrite or re-route assets with nothing usable. Use after plan.json validates.
---

# Stock probe (Shot planner)

## Purpose

The plan must not promise stock that does not exist. This is a look, not sourcing: only small thumbnails are saved; Part 2 does the real search, rights check and download.

## Inputs

`plan.json` (search briefs), `knowledge/sources.md`, the browser `browser1`.

## Steps

1. **API probe:** `py tools/probe.py <run>`. For every stock-route asset it runs each query on the API sources for its media (video: Pixabay; photo: Pixabay, Unsplash, Openverse; audio: Freesound CC0; music: none, see step 3), keeps results whose tags or title match `search.tags` and none of `search.avoid`, scores up to 8 previews with local CLIP against the description and against `search.context`, saves the top 3 as `probe/<asset>_1..3.jpg`, and writes `probe` into plan.json with a first status (likely 5+ kept, weak 1-4, none 0, failed when every search errored). `--assets A03,A07` probes only those. A WARN line for a source (missing key, rate limit, no network) means that source was skipped and its `searched` line carries an `error`: say so in the hand-back. **An error is not a finding:** a failed search never justifies a rewrite or a route change. If every search failed (status failed), fix the cause and probe again; if it still fails, keep the stock route and write a `GAP:` line in `probe.note` so Part 2 searches again.
2. **Frame check (you, looking at each thumbnail).** Write one short `frame_check` per top item and drop items that Part 2 would reject anyway:
   - the content does not match the description (wrong action, place, people, framing);
   - the setting is wrong when the shot needs it (not India when `context` says India);
   - any watermark;
   - a competitor's logo or product in frame (same category as the brand: for earbuds, Apple-style or other brands' earbuds); other brands' logos are fine;
   - burned-in text or captions;
   - a recognisable person who looks as if they endorse something.
   Then set the status from what survives: likely (2-3 good), weak (1 good, or only near misses: write in `probe.note` what is missing and what Part 2 should try), none.
3. **Browser.** Pexels has the strongest Indian-context footage but no API key here, so search it in `browser1` for every video asset that is weak, none, or has an Indian `context`: 1-2 short queries at `https://www.pexels.com/search/videos/<query>/?orientation=portrait`. Add each search to `probe.searched` (source "pexels", `"via": "browser"`, total = results shown, kept = usable ones) and up to 2 usable results to `probe.top`, each with a screenshot saved as `probe/<asset>_px<n>.png`, `source_id` from the video URL, and a `frame_check`. Music assets: one search on Pixabay Music or Mixkit in the browser, recorded the same way. A search-engine result about a site (`"via": "web-search"`) is not a browser search of that site. If no browser tool is available, say so in the hand-back and do not move any asset off stock. Never download media here and keep to a few searches per asset (these sites forbid bulk collection).
4. **Decide per asset:**
   - likely: keep.
   - weak: keep, with a `probe.note` that tells Part 2 where and how to search (other words, another source, a crop).
   - none: the asset may not stay on a stock route, but it may leave stock only when the API searches ran and the browser source was searched too (validate checks both). If the browser was not searched, keep the stock route with a `GAP:` note for Part 2 instead. Otherwise rewrite the shot so something findable carries it, or move the asset to the next route that can work (made in edit, then AI from reference). Add a line to `plan.rewrites` (shot, asset, change, reason), update the shot and its search brief, and probe only the changed assets again. The tool redoes only the API results and keeps your browser lines and note; frame-check the new API thumbnails.
   `stock + stylise` assets are probed like any stock asset: for content, never for the look. Light and atmosphere overlays (L9) on a stock route: look for the effect on a plain or black background.
5. `py tools/validate.py <run>` until stock-probe is OK.

## Mistakes to avoid

- Trusting counts without looking: 40 "train" results can all be toy trains.
- Leaving a stock route on an asset with nothing usable.
- Moving an asset off stock because searches failed (no network, no browser): that is a gap for Part 2, not a finding.
- Downloading videos or doing many searches per asset in the browser.

## Example

`knowledge/examples/run/plan.json`: A04 (weak, with a note and a Pexels result) and the rewrite of SH02.

## Hand-back

`probe done: <likely>/<weak>/<none>; rewrites: <list or none>; Pexels searched for <assets>; sources skipped: <list or none>`.
