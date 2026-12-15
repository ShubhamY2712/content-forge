# Styles

The look of the whole video, asked once at the start of every run (`state.settings.style`) together with the model profile, format and language. **Cinematic** is the default. The full definition of each style is in `styles.json`; this page says how the parts use it.

| Style | id | Stylised in Part 3 |
|---|---|---|
| Cinematic (default) | `cinematic` | no: real footage with one grade |
| Japanese anime (hand-drawn) | `anime-handdrawn` | yes |
| Painterly anime landscape | `anime-painterly` | yes |
| 3D animated family-film look | `3d-family-film` | yes |

Styles are named by how they look, never by a studio or a film. Prompts use the style's own keywords, not studio names.

## What each style holds

`look`, `colour_contrast`, `lighting`, `clothes`, `backgrounds`, `camera`: the style guide the Copywriter, Shot planner and Creative Director write to. `prompt_keywords` / `avoid_keywords`: added to storyboard prompts (and to Part 3 stylising). `convertible_stock` / `poor_stock`: what the Sourcer and Rights & scoring look for when a clip will be stylised.

## Part 1 (Plan)

- The Copywriter writes the concept and script for the style (an anime ad can exaggerate; a cinematic one stays real).
- The Shot planner writes each shot's direction in the style's terms and sets the route of every stock asset that will be converted to `stock + stylise`. Exact assets (pack, logo, price) are never stylised: they stay real and are composited over the styled scene in Part 3.
- Storyboard frames are drawn in the style (SDXL with `prompt_keywords`; `avoid_keywords` as the negative prompt).
- Cinematic runs never use `stock + stylise`.

## Part 2 (Source)

- Stock is searched for content, not for the look: queries never contain style words (no stock site has "anime" footage of a real commute).
- For `stock + stylise` assets the scorer also judges **convertibility** on the frames: clear subject, simple motion, clean background, even light (the style's `convertible_stock`), and marks the style's `poor_stock` problems. A clip that would not convert well is not picked even with a high content score.

## Part 3 (Produce, v1.2.0)

The stylising itself (local AI video-to-video), seconds counted as **stylised** in the split, separate from stock and AI.
