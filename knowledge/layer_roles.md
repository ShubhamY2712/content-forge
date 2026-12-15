# Layer roles in a production plan

Content Forge plans with Content Radar's shot and layer lists (`knowledge/radar/breakdown.json`): the same 7 beats, 14 layers and asset names, so a plan can be traced back to the benchmark. Content Forge adds a few asset names of its own in `knowledge/forge_assets.json` (the Radar copy is never edited). This page says how each layer is used when we *make* a video rather than *read* one.

| Layer | Role in the plan | Planned as | Usual tags and routes |
|---|---|---|---|
| L1 Background | Where the shot happens: location, set, colour field | asset | Mood: stock, AI; Text/graphics: colour or gradient made in edit |
| L2 Product | The product itself | asset | Exact: brand kit; Demo: stock + real pack |
| L3 Props and set | Objects around the product or person | asset | Mood: stock, made in edit |
| L4 People / characters | Who is on screen | asset | Mood: stock; never implies the person endorses the brand |
| L5 On-creative text | Headline, numbers, captions, disclaimer | asset | Text/graphics: made in edit; numbers and claims need `fact_refs`; price = Exact; every disclosure line (dramatisation, representative, a claim's source line) is the asset `Disclaimer` |
| L6 Graphic elements | Badges, icons, callouts, charts | asset | Text/graphics: made in edit; seals and ratings need `fact_refs` |
| L7 Brand | Logo, wordmark, brand colours | asset | Exact: brand kit |
| L8 CTA | Button, CTA text, end card | asset | Text/graphics: made in edit (the logo inside an end card is an L7 asset) |
| L9 Lighting and finish | Grade, shadows, depth of field; and the light layers Content Forge adds: `Light / sun` (sun, sunset glow, flare, light leak), `Time of day` (dusk, night, golden hour), `Atmosphere` (dust, clouds, rain, haze, smoke), `Brand-colour light` | asset when it needs work (e.g. one look across stock clips), and every light layer the shot needs | Mood: stock overlay (`stock as-is`, e.g. a dust-particle or light-leak clip on black) or made in edit; `Brand-colour light`: made in edit |
| L10 Ad text and platform | Caption, headline field, platform button | `plan.placements` and `concept.ad_copy`, not a shot asset | written by the Copywriter |
| L11 Interactive stickers | Polls, link stickers | not made by Content Forge (added when posting) | none |
| L12 Footage type | A-roll, B-roll, stock footage, still in video | `shot.footage_type`, one per shot | none |
| L13 Audio | Voiceover, music, SFX, ambience | asset; `shot: "ALL"` for a bed under the whole video | Mood: stock (Freesound, Pixabay); Text/graphics: sound design made in edit |
| L14 Motion and edit | Cuts, transitions, kinetic type, zooms | asset | Text/graphics: made in edit |
| Full frame (L1–L9) | One stock clip that fills the frame with location and people together | asset named `Full frame` | Mood or Demo: stock |

## Every shot is layered

A shot is built from layers, not taken whole from one clip.

- **Subject layer**: the main asset (`shot.main_asset`). A stock clip of a person in a place counts as the subject layer and keeps its own background.
- **Separate background**: a shot that shows the product (any L2 asset), or that needs a setting the clip does not have, puts the product or subject on its own layer over a separate **L1 Background** asset. With `stock + real pack` the stock clip is that plate and the real pack is composited onto it. Such a shot never uses `Full frame` as its main asset.
- **On top**: every shot has at least one more visible layer over the subject: light (L9), text (L5), graphics (L6), brand (L7), CTA (L8) or props (L3).
- **Light, time of day, atmosphere**: plan them as their own L9 assets (a sunset glow, night, dust in the sun) instead of searching for one clip that already has everything.

## Alternate backgrounds

A layered shot can have **1 main background and up to 2 alternates**, only when the concept or the brief needs the same shot in other settings. An alternate is an L1 asset of the same shot with `alt_of` set to the main background's asset id; it gets its own search brief, and Part 2 sources it like any other asset (pick + backup). The main background is the one in the master edit.

## Brand-colour light

At least one product shot or the end shot carries a `Brand-colour light` asset (L9, made in edit): a light accent in the brand's kit colour (`plan.brand_light.colour`, from the brand kit). It colours the light in the scene, never the real pack. The Creative Director may drop it (`plan.brand_light.dropped: true` with a `reason`) when it hurts the look.

## Rules for every plan

- Every shot has one **main asset** (`shot.main_asset`), the one that fills the frame. Its route decides how that shot's seconds are counted in the split (brand kit, stock, made in edit, AI).
- Every shot has something visible: at least one asset in L1, L2, L4 or Full frame.
- Every shot is layered (above): a product shot has its own L1 background and is never `Full frame`; every shot has a second visible layer.
- At most 2 alternates per background; `alt_of` points to an L1 asset of the same shot.
- The last shot has an L8 CTA asset.
- Assets shared by several shots (a music bed, a grade) use `shot: "ALL"`.
