# Layer roles in a production plan

Content Forge plans with Content Radar's shot and layer lists (`knowledge/radar/breakdown.json`): the same 7 beats, 14 layers and asset names, so a plan can be traced back to the benchmark. This page says how each layer is used when we *make* a video rather than *read* one.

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
| L9 Lighting and finish | Grade, shadows, depth of field | asset when it needs work (e.g. one look across stock clips) | Text/graphics or Mood: made in edit |
| L10 Ad text and platform | Caption, headline field, platform button | `plan.placements` and `concept.ad_copy`, not a shot asset | written by the Copywriter |
| L11 Interactive stickers | Polls, link stickers | not made by Content Forge (added when posting) | none |
| L12 Footage type | A-roll, B-roll, stock footage, still in video | `shot.footage_type`, one per shot | none |
| L13 Audio | Voiceover, music, SFX, ambience | asset; `shot: "ALL"` for a bed under the whole video | Mood: stock (Freesound, Pixabay); Text/graphics: sound design made in edit |
| L14 Motion and edit | Cuts, transitions, kinetic type, zooms | asset | Text/graphics: made in edit |
| Full frame (L1–L9) | One stock clip that fills the frame with location and people together | asset named `Full frame` | Mood or Demo: stock |

## Rules for every plan

- Every shot has one **main asset** (`shot.main_asset`), the one that fills the frame. Its route decides how that shot's seconds are counted in the split (brand kit, stock, made in edit, AI).
- Every shot has something visible: at least one asset in L1, L2, L4 or Full frame.
- The last shot has an L8 CTA asset.
- Assets shared by several shots (a music bed, a grade) use `shot: "ALL"`.
