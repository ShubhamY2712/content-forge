# Truth tags and routes

Every asset in a plan carries one truth tag and one route. The tag says what the viewer is allowed to believe about the asset; the route says where it will come from. `tools/validate.py` enforces the table below.

## Truth tags

| Tag | Means | Allowed routes | Must also have |
|---|---|---|---|
| **Exact** | The real product, pack, logo, price or brand footage. The viewer may take it as the real thing. | `brand kit`; `made in edit` only when built from kit items or locked facts (logo sting, price card) | `kit_ref` (a brand kit item), or `fact_refs` for a price or number |
| **Demo** | The product's action or result shown, not necessarily filmed with the real product. | `brand kit`, `stock as-is`, `stock edited`, `stock + real pack`; `stock + stylise` in a stylised run | `representative: true` unless the route is `brand kit`; `kit_ref` when the route is `stock + real pack` |
| **Mood** | Places, people, feelings, atmosphere. Nobody reads it as the product. | any route | nothing extra |
| **Text/graphics** | Words, numbers, shapes, icons, captions, buttons, motion made for this video. | `made in edit` | `fact_refs` when it states a number, rating, ranking, claim or price |

Never: stock or AI for an Exact asset; AI for a Demo asset (it would show a result the product never produced). Stylising a real stock clip of the action (`stock + stylise`) is allowed for Demo because it invents no result. **Exact assets are never stylised**: in a stylised run the real pack, logo and price stay real and are composited over the styled scene.

## Route order (generation last)

Pick the first route that can work; going further down the list needs a reason in `production_note`.

1. `brand kit`: files the brand supplied (on test runs: taken from the brand's own website and pages, marked "test only, needs brand approval").
2. `stock as-is`: a stock clip or image used with trim, crop or reframe only.
3. `stock edited`: stock with a grade, cut-out, object removal (never on a watermark), speed change or upscale.
4. `stock + real pack`: stock of the action with the real product from the kit composited in.
5. `made in edit`: text, graphics, colour blocks, icons, Lottie overlays, captions, sound design (e.g. a low-pass "noise off" effect), and the voiceover (local TTS from the script; a synthetic voice is tagged as such in the delivery).
6. `stock + stylise`: a stock clip converted to the run's style in Part 3 (local AI video-to-video; Full level only). Only in a run whose style is not Cinematic (`knowledge/styles.md`); its seconds are counted as **stylised** in the split.
7. `AI from reference`: an AI fill seeded from a neighbouring stock frame or a kit image (Full level only).
8. `fully AI`: generated from a prompt alone (Full level only).

On **Lite**, routes 6, 7 and 8 cannot run: the plan keeps them but `render_plan.py` lists them as gaps with what would fill them.

## After the stock probe

The probe gives every stock-route asset `likely`, `weak` or `none`.

- `likely`: keep.
- `weak`: keep, write in `probe.note` what is missing (e.g. "Indian context weak") and what Part 2 should try.
- `none`: the asset may not stay on a stock route. Rewrite the shot so a findable asset carries it, or move the asset down to the next route that can work and log the change in `plan.rewrites`.

## Facts

A fact is any number, rating, ranking, award, certification, price, spec or comparison that appears in text or voiceover. Each fact sits once in `plan.facts` with the exact wording and a `source_url` (brand product page, official listing, the source the brand itself cites). Assets and script lines point to it with `fact_refs`. No source, no fact.
