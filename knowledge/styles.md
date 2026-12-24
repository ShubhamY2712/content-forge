# Styles

The look of the whole video, asked once at the start of every run (`state.settings.style`) together with the model profile, format and language. **Cinematic** is the default. The full definition of each style is in `styles.json`; this page says how the parts use it.

| Style | id | Stylised in Part 3 | Status |
|---|---|---|---|
| Cinematic (default) | `cinematic` | no: real footage with one grade | ready |
| Japanese anime (hand-drawn) | `anime-handdrawn` | yes | experimental |
| Painterly anime landscape | `anime-painterly` | yes | experimental |
| 3D animated family-film look | `3d-family-film` | yes | held back |

**Experimental**: offered with a warning. In the samples of 24 Dec 2026 both anime looks held steady for 3 s, but the scene was redrawn: vehicles turned round and most of the traffic went. Use them for mood shots where the exact scene does not matter, from bright, simple clips. **Held back**: not offered; `fill.py run` refuses it and validate warns (the sample looked painted, not 3D).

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

`fill-gaps` converts each clip on this PC: one frame is restyled (SDXL), then animated (Wan), 3 s at most, about 20 to 30 minutes a clip on an 8 GB card. Every converted clip is marked experimental and synthetic, and its seconds are counted as **stylised** in the split, separate from stock and AI.
