---
name: brief-intake
description: Step 1 of Content Forge Part 1 (Strategist) - read the finished Content Radar run, copy the chosen idea, pre-fill the short brief (objective, audience, key message, CTA, length, platforms), collect and check the brand kit (logo, packshots, colours) in the run folder. Use when a new run has its settings and needs brief.json.
---

# Brief intake (Strategist)

## Purpose

The plan can only be as true as its brief. This step fixes what the video is for and which brand files are real, so no later step guesses. The user confirms the brief before anything creative starts.

## Inputs

- `state.json`: `radar_run` (absolute path), `idea_number` (counted from 1), `settings`.
- Content Radar run: `brief.json`, `competitors.json` (the `brand` block: product name, product page, website, social links), `recommendations.json`, `synthesis.json` (`brand_baseline`, `market_patterns`).
- The brand's own website and product page, opened live.

## Steps

1. **Copy the idea.** Take `recommendations[idea_number - 1].idea` and paste it into `idea` exactly (validate compares the text).
2. **Brand and product.** `brand`; `product` = the product the Radar run matched in `competitors.json` (a model name such as "Airdopes Prime 800D", not only the range); `product_page`; `market`.
3. **Short brief** (pre-filled for the user to confirm):
   - `objective`: what the viewer should do, matching the idea's funnel stage (B10). Example: "Get daily commuters to buy the 800D from the website (action stage)."
   - `audience`: the idea's audience in plain words, a group of people in a situation, not an age band.
   - `key_message`: one sentence a viewer could repeat.
   - `cta`: from the idea's offer/CTA, with where it leads ("Shop now on the website").
   - `length_s`: one number. The idea's length if it gives one; inside its range if it gives a range, with your reason. Content Forge is built around ~20 s ads: if the idea asks for more, say so and suggest 20 s as a question for the user.
   - `platforms`: from the idea's format/platform line, named as placements: "Instagram Reels", "YouTube Shorts", "Instagram Feed", "YouTube in-stream".
4. **Avoid list.** What the user said not to use (styles, claims, music, words). Empty if they said nothing. Never invent preferences.
5. **Brand kit** (ids K01, K02 ...). Everything the plan may show as the real product or brand:
   - **Test run:** only files the brand itself publishes: its website, product pages, official social pages (links in the Radar `competitors.json`). Never retailers (Amazon, Flipkart), competitors, review sites or image search. Collect:
     - the logo, SVG or PNG on a clear background (save an SVG and, if the site has one, a PNG);
     - 2-4 product images: product alone (front), product with its case or pack, product in use if the brand shows it;
     - brand colours as hex (from the logo and the site's main colours);
     - the brand font name, if the site uses a named one;
     - product footage, only if a brand page hosts an mp4.
     Save each file with `py tools/fetch_kit.py <run> K01 <url>`; status `"test only, needs brand approval"`.
   - **Client run:** the user supplies the kit. Copy the files into `kit/`, status `"brand supplied"`.
   - `source_url` is the page or file the item came from. Colours and fonts have a `value` and no file.
6. **Check the kit:** `py tools/kit_check.py <run>`. It opens every file, flags logos without a transparent background, product images under 1000 px on the short side, and brief colours that do not appear in the logo (it prints the logo's measured colours). Fix what you can: find a better file, correct a hex value to the measured one. Report what you cannot fix (it becomes Part 3 work, e.g. a cut-out).
7. **Write `brief.json`** with `confirmed_by_user: false`, then `py tools/validate.py <run> brief.json` until OK.

## Self-check before hand-back

- Could the user confirm the short brief in one read without asking what something means?
- Is every kit file from the brand's own pages, with its source URL?
- Did kit_check pass, or is every remaining WARN explained?

## Mistakes to avoid

- Changing the idea text, or naming a range when the Radar run matched one model.
- A length the idea did not ask for, without telling the user.
- Kit images from marketplaces or search results; a logo screenshot with a background.

## Hand-back

`brief.json OK; kit K01-Kn (<types>); kit check: <OK / warnings>`, then the short brief, the avoid list and the kit list (id, type, what it shows) for the user, plus questions with your suggested answers (for example the length). Only the Executive Producer sets `confirmed_by_user: true`, after the user says yes.
