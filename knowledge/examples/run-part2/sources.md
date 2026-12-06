# Garam Bottle Co. (made-up example brand) · Tapri Steel Flask 750 ml: sources for plan v1

9 of 9 assets have a pick (5 stock, 4 brand kit); 0 gap(s); 14 files downloaded with SHA-256 and licence snapshot.

## Seconds by source (after Part 2)

| Source | Seconds | Share |
|---|---|---|
| stock | 10 | 50% |
| brand kit | 6.5 | 32% |
| made in edit | 3.5 | 18% |

## Pool summary

| Asset | Shot | Media | Searches | Candidates | Passed rights | Rejected (why) | CLIP-ranked | Result |
|---|---|---|---|---|---|---|---|---|
| A01 | SH01 | video | 4 API, 1 browser | 5 | 3 | 1 frame: watermark, 1 low resolution | 5 | picked |
| A04 | SH02 | video | 3 API, 2 browser | 4 | 3 | 1 frame: content | 4 | picked |
| A07 | SH03 | photo | 4 API, 0 browser | 3 | 3 | none | 3 | picked |
| A08 | SH04 | video | 3 API, 1 browser | 3 | 2 | 1 frame: competitor | 3 | picked |
| A18 | ALL | audio | 2 API, 0 browser | 2 | 2 | none | 2 | picked |

## Picks

| Asset | Shot | What it is for | Pick | Backup | CLIP | Frame score | Why |
|---|---|---|---|---|---|---|---|
| A01 | SH01 | Close-up: hands pour milky chai from a steel pan into a steel flask, kitchen at dawn, warm window light, Indian home | [pexels:ex-104](https://example.com/pexels/ex-104) | [pexels:ex-105](https://example.com/pexels/ex-105) | 0.312 | 5 | The only clip with a steel flask and the dawn light of the plan; ex-105 keeps the action if it fails. |
| A04 | SH02 | Indian man 25-40 at a train window, fields passing, checks his watch, bored | [pexels:ex-203](https://example.com/pexels/ex-203) | [pexels:ex-204](https://example.com/pexels/ex-204) | 0.301 | 4 | Indian man at a sleeper window checking his watch, as directed; ex-204 needs a trim before his look into the lens. |
| A06 | SH03 | Tapri flask front view | [kit:K02](https://example.com/tapri-flask) | no second kit file of this type: the brand supplies one |  |  | Exact asset: brand kit only |
| A07 | SH03 | Train table by the window, afternoon light, no objects | [unsplash:ex-301](https://example.com/unsplash/ex-301) | [unsplash:ex-302](https://example.com/unsplash/ex-302) | 0.288 | 4 | Clean table with room for the pack on the left third. |
| A08 | SH04 | Steaming chai poured from a steel flask into a steel cup, dusk light, inside a train | [pixabay:ex-401](https://example.com/pixabay/ex-401) | [pixabay:ex-402](https://example.com/pixabay/ex-402) | 0.319 | 4 | Dusk pour with steam and an unbranded flask, ready for the real pack; ex-402 is the same action in landscape. |
| A13 | SH05 | Flask beside the numbers | [kit:K02](https://example.com/tapri-flask) | no second kit file of this type: the brand supplies one |  |  | Exact asset: brand kit only |
| A14 | SH06 | Tapri flask hero | [kit:K02](https://example.com/tapri-flask) | no second kit file of this type: the brand supplies one |  |  | Exact asset: brand kit only |
| A15 | SH06 | Garam Bottle wordmark | [kit:K01](https://example.com/press) | no second kit file of this type: the brand supplies one |  |  | Exact asset: brand kit only |
| A18 | ALL | Train interior ambience, low under the voice | [freesound:ex-501](https://example.com/freesound/ex-501) | [freesound:ex-502](https://example.com/freesound/ex-502) |  | 4 | Long CC0 bed without voices; ex-502 is CC BY (credit line ready). |

## Candidates looked at (top 3 per asset)

| Asset | Candidate | CLIP | Setting | Frames | Tool flags | Verdict | Note |
|---|---|---|---|---|---|---|---|
| A01 | pexels:ex-104 | 0.312 | 0.274 | 5 | none | ok 5 | Hands pour from a steel pan into a steel flask, dawn window light, no marks; crops to 9:16 with the pour centred. |
| A01 | pexels:ex-105 | 0.298 | 0.281 | 5 | none | ok 4 | Same action, wider; a steel tumbler instead of a flask, needs a tighter crop. |
| A01 | pixabay:ex-101 | 0.305 | 0.262 | 5 | none | reject 2 | Small stock-site watermark bottom right in every frame. |
| A04 | pexels:ex-203 | 0.301 | 0.296 | 5 | none | ok 4 | Indian man 30s at a sleeper-coach window checks his watch, fields passing; portrait, face upper third. |
| A04 | pexels:ex-204 | 0.287 | 0.29 | 5 | none | ok 3 | Right setting and man; he looks into the lens for half a second at 0:06, trim before it. |
| A04 | pixabay:ex-202 | 0.262 | 0.301 | 5 | none | reject 2 | No passenger: an exterior shot of the train, not the moment the shot needs. |
| A07 | unsplash:ex-301 | 0.288 | 0.241 | 5 | none | ok 4 | Clean table by the window, warm light, room for the flask on the left third. |
| A07 | unsplash:ex-302 | 0.266 | 0.252 | 5 | none | ok 3 | Usable, busier background; needs a blur behind the pack. |
| A08 | pixabay:ex-401 | 0.319 |  | 5 | none | ok 4 | Steel flask pour with steam at dusk; flask has no brand mark, the real pack is composited over it. |
| A08 | pixabay:ex-402 | 0.296 |  | 5 | none | ok 3 | Good steam, landscape: crops tight but keeps the pour. |
| A08 | pexels:ex-404 | 0.29 |  | 5 | none | reject 2 | The flask shows another bottle brand's logo in focus (same category). |
| A18 | freesound:ex-501 |  |  |  | none | ok 4 | 62 s, steady train interior with fan hum, no voices or announcements; CC0. |
| A18 | freesound:ex-502 |  |  |  | none | ok 3 | 45 s, lower rumble; CC BY, so the credit line must show. |

## Rights manifest

| Asset | Role | File | Source | Creator | Licence | Group | SHA-256 | Snapshot |
|---|---|---|---|---|---|---|---|---|
| A01 | pick | assets/originals/A01_pick_pexels_ex-104.mp4 | pexels | Arjun S | Pexels License | A | 592269d4984be76c | licence 03a10ae9, page d659432e |
| A01 | backup | assets/originals/A01_backup_pexels_ex-105.mp4 | pexels | Ritu P | Pexels License | A | 3d1d91ea54d1879a | licence 03a10ae9, page 84626dde |
| A04 | pick | assets/originals/A04_pick_pexels_ex-203.mp4 | pexels | Kabir T | Pexels License | A | 09e8a30964d2e83e | licence 03a10ae9, page f870dbd0 |
| A04 | backup | assets/originals/A04_backup_pexels_ex-204.mp4 | pexels | Nikhil R | Pexels License | A | aa6b38ed1ffe04e0 | licence 03a10ae9, page 7ba702fb |
| A06 | pick | kit/K02_flask_front.png | kit | Garam Bottle Co. (made-up example brand) | Brand kit | kit | bea6abd9ed7ca4d1 | page 6958c971 |
| A07 | pick | assets/originals/A07_pick_unsplash_ex-301.jpg | unsplash | Sana M | Unsplash License | A | 9b4bdf1b6b5d6e4b | licence 4b2b6e68, page b82f0196 |
| A07 | backup | assets/originals/A07_backup_unsplash_ex-302.jpg | unsplash | Dev P | Unsplash License | A | 953351c24e6f11db | licence 4b2b6e68, page 16d182c3 |
| A08 | pick | assets/originals/A08_pick_pixabay_ex-401.mp4 | pixabay | golden_hour | Pixabay Content License | A | 0fa82c33369a73f9 | licence 22e5da4a, page c28a76e6 |
| A08 | backup | assets/originals/A08_backup_pixabay_ex-402.mp4 | pixabay | outdoorbrew | Pixabay Content License | A | 4b08ff1d3bad2131 | licence 22e5da4a, page 7d57ae26 |
| A13 | pick | kit/K02_flask_front.png | kit | Garam Bottle Co. (made-up example brand) | Brand kit | kit | bea6abd9ed7ca4d1 | page 6958c971 |
| A14 | pick | kit/K02_flask_front.png | kit | Garam Bottle Co. (made-up example brand) | Brand kit | kit | bea6abd9ed7ca4d1 | page 6958c971 |
| A15 | pick | kit/K01_logo.png | kit | Garam Bottle Co. (made-up example brand) | Brand kit | kit | bea6abd9ed7ca4d1 | page 6958c971 |
| A18 | pick | assets/originals/A18_pick_freesound_ex-501.wav | freesound | fieldrec_in | CC0 1.0 | A | 2dfd58f302f05e2d | licence 70bcaa35, page 06c0cc9a |
| A18 | backup | assets/originals/A18_backup_freesound_ex-502.wav | freesound | rail_sounds | CC BY | B | 6f790bb758d5e4a9 | licence d975d590, page cf8be0ec |

## Credit lines

- "sleeper coach rumble" by rail_sounds (freesound), CC BY, https://creativecommons.org/licenses/by/4.0/
- Brand material: test only, needs brand approval

## Producer's review

Verdict: ready

- A04: trim the backup before 0:06 if it is used (the man looks into the lens) - Editor & sound, Part 3.
- A08: composite K03 over the unbranded flask from 0:02; keep the steam layer on top - Treatment & AI-fill artist, Part 3.
- A18: the pick is CC0; if the backup is used, its credit line goes in the caption.
