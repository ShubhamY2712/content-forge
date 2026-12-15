---
name: shot-plan
description: Step 4 of Content Forge Part 1 (Shot planner) - cut the chosen script into a shot x layer x asset production plan with timings, direction per shot, truth tags and routes, production notes, short search briefs with tags and context, sourced facts and placement specs with safe zones. Use after the concept gate, to write plan.json.
---

# Shot plan (Shot planner)

## Purpose

The document Part 2 sources from and Part 3 edits from. Someone who never saw this run must be able to find every asset and cut the video from it without asking a question.

## Inputs

- `knowledge/truth_tags.md`, `knowledge/layer_roles.md`, `knowledge/radar/breakdown.json` and `knowledge/forge_assets.json` (exact beat, layer and asset names), `knowledge/styles.json` (the run's style), `knowledge/music_brief.md`, `knowledge/platforms.md`, `knowledge/sources.md`.
- `brief.json` (kit, platforms, length), `strategy.json` (proof points), `concept.json` (chosen concept, chosen hook, script), `state.json` (master format, level, plan version).

## Steps

1. **Header:** `version` = `state.plan_version`; `concept` = `concept.chosen`; `hook` = `concept.chosen_hook`; `length_s` = the brief; `master_format` = the run setting; `style` = the run setting (`cinematic` if none).
2. **Shots** (`shots`), in time order, ids SH01, SH02 ...:
   - Cut each script line into one or more shots of 1-5 s, back to back from 0 to `length_s`. The hook shot is at most 2.5 s; the last shot is at least 2 s and carries the CTA.
   - `beat`: the script line's beat name. `summary`: what we see, one line.
   - `direction`: one short paragraph covering framing and camera move, action, light and mood, sound, text placement, and how it cuts to the next shot. Write it in the style's terms (`look`, `lighting`, `camera` in styles.json), and make the picture work under the words said in that shot (the script line; plan.md prints it under each direction).
   - `footage_type`: one L12 asset (Stock footage, B-roll, Still image in video, Animation / 3D ...).
   - `main_asset`: the asset that fills the frame (layer L1, L2, L4 or Full frame); its route decides how the shot's seconds count in the split.
3. **Assets** (`assets`), ids A01, A02 ... For every shot, go through the layers in `layer_roles.md` and list what each one needs. Shared assets (music bed, ambience, voiceover, one grade, the cutting style) use `shot: "ALL"`.
   - `layer`, `asset`: exact names from breakdown.json. A stock clip that carries place and people together = layer `Full frame (L1–L9)`, asset `Full frame`.
   - `description`: who, where, doing what, light, framing. "Indian woman 25-35 on a crowded city bus, phone to her ear, frowning, morning light, medium close-up", never "commuter".
   - `truth_tag` and `route`: the first route in the order of `truth_tags.md` that can really work. Exact only from the kit (`kit_ref`); Demo from stock is `representative: true`, and shows the real product by compositing a kit image (`stock + real pack`, `kit_ref`); claims, numbers, ratings and prices carry `fact_refs`; a price is Exact.
   - `production_note`: what Part 2 or 3 must do: crop and reframe ("landscape: crop to 9:16 keeping the face in the upper third"), compositing ("cut out K02, place in the right hand"), sound ("low-pass the ambience from 4.2 s"), text position against the safe zone.
   - `radar_refs` where an asset reuses a proven pattern.
   - **Layer every shot** (`layer_roles.md` > "Every shot is layered"): the main asset is the subject layer; at least one more visible layer goes on top (light L9, text L5, graphics L6, brand L7, CTA L8 or props L3). A shot that shows the product, or needs a setting the clip does not have, puts the product or subject on its own layer over its own **L1 Background**; with `stock + real pack` the stock clip is that plate. A product shot is never a `Full frame` clip.
   - **Light, time of day, atmosphere**: plan them as their own L9 assets (`Light / sun`, `Time of day`, `Atmosphere`) instead of hoping one clip has them all: e.g. "warm late-afternoon sun flare from top left, light leak on black" as a stock overlay, or "dust in the sun shaft" made in edit.
   - **Alternate backgrounds**: only when the concept or brief needs the same shot in other settings, add up to 2 more L1 assets with `alt_of` = the main background's id, each with its own description and search brief. Never by default.
   - **Brand-colour light**: `plan.brand_light.colour` = the brand kit colour (`kit_ref` of that kit item), and an L9 `Brand-colour light` asset (Mood, made in edit) on at least one product shot or the end shot: where the light falls, how strong, and that it never tints the pack. Only the Creative Director drops it (`dropped: true`, `reason`).
   - **Stylised runs** (style with `stylise: true`): every stock asset that will be converted to the style gets route `stock + stylise` (Mood, or Demo with `representative: true`), and its description and search brief ask for footage that converts well (the style's `convertible_stock`: clear subject, simple motion, clean background, even light). Exact assets (pack, logo, price) stay real: `brand kit`, never stylised. Cinematic runs never use `stock + stylise`.
   - Disclosure lines ("Dramatisation", "Representative", "Visuals for illustration", a claim's source line, conditions) are layer `L5 On-creative text`, asset `Disclaimer`, so Part 3 and the delivery report can find every disclosure.
4. **Search briefs** (every stock-route asset, `search`):
   - `media`: video, photo, audio or music.
   - `queries`: 2-6 queries of 1-3 words each, from different angles ("local train", "train window", "india commute"). Pixabay matches any single word of a long query, so long queries return noise.
   - `tags`: words of which at least one must appear in a result's tags or title (the real filter).
   - `avoid`: words that disqualify a result: competitor brand and product names (for audio brands e.g. "airpods"), "watermark", and anything in the brief's avoid list. Logos of brands that do not compete with the client need no avoid word. Never a format word ("portrait", "vertical", "landscape"): stock sites tag every clip with its format, so it rejects good clips; for faces write "headshot" or "close-up face".
   - `context`: the setting the shot needs, when it matters ("Indian city street, Indian people"). The probe ranks results in that setting first.
   - `orientation`: portrait for a 9:16 master, unless a landscape crop works ("any"). `min_duration_s`: shot length + 1 s for video.
4a. **Music brief** (`music_brief`, whenever there is a music asset), with the Copywriter's mood from `concept.json`: `bpm` range from the shot rhythm, `mood`, `genre`, `vocals` (false when there is a voiceover), and `energy` points from 0 s to the end card: low under the voiceover, a lift (`high`) where the end card lands. See `knowledge/music_brief.md`.
5. **Facts** (`facts`): copy `strategy.proof_points` in the same order (F01, F02 ...), wording unchanged, `source_url`, `checked_on` = today. Open each source again first; if the page no longer says it, drop the fact and tell the Executive Producer (the script may need a change).
6. **Placements** (`placements`): one per platform in the brief, at least one in the master format, with `size_px`, `safe_zone` in pixels and `notes` naming `knowledge/platforms.md` and its date. If that file is more than 90 days old, check its sources again and update it first. Plan every text, logo and CTA inside the strictest safe zone among the placements.
7. **Lite level:** routes "stock + stylise", "AI from reference" and "fully AI" cannot run on Lite. Plan them only where nothing else can work; `render_plan.py` lists them as gaps.
8. `py tools/validate.py <run> plan.json` until OK (it checks timings, shot lengths, the CTA shot, names, tags and routes, kit and fact links, query length, layering, alternates, brand-colour light, style and route, music brief).

## Self-check before hand-back

- Could an editor cut each shot from its direction alone?
- Could a sourcer search each stock asset from its brief alone?
- Is any Exact or Demo shot showing a product that is not the real one?
- Is every shot built from layers, and does every product shot have its own background?
- In a stylised run, would each `stock + stylise` clip convert cleanly (one clear subject, little motion)?

## Mistakes to avoid

- Vague descriptions; long queries; missing tags; no context on shots that need India.
- Text planned in the bottom third of a 9:16 frame (inside the Reels/Shorts UI).
- A shot over 5 s because the script line was long: split it.
- Stock or AI standing in for the product.
- One "perfect" clip asked of stock (sunset + crowd + product + rain) instead of a plate plus light and atmosphere layers.
- Style words in search queries ("anime train"): stock is searched for content; the look is made in Part 3.

## Example

`knowledge/examples/run/plan.json` (look at A04: a weak probe with a clear note, and the rewrite in `rewrites`).

## Hand-back

`plan.json OK; <n> shots, <m> assets, <k> stock assets to probe, <f> facts`.
