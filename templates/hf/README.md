# Content Forge HyperFrames templates (Part 3, compose-render)

Each `*.html.j2` file renders one layer of a shot scene. tools/compose.py fills it and splits it at the markers
`<!--@markup-->` and `<!--@script-->` into the scene's style, markup and timeline script.

Context every template gets: `id` (unique in the film), `x y w h` (box in output px), `start dur` (seconds inside the
shot), `text`, `v` (the recipe's vars), `words` (voiceover words inside the shot: `{w, start, end}` in shot time),
`brand` (`accent`, `ink`, `ground`, `font`), `src` (media path for media-type templates), `fps`.
Script lines add tweens to the scene timeline `tl`; nothing else may own it. Motion follows the HyperFrames motion
craft (arrive slow, leave clean, exits shorter than entrances, titles still once landed): see knowledge/motion_recipes.md.

| Template | Layer | Used for |
|---|---|---|
| media | footage, photo, kit, plate | full-frame or boxed video/picture, blend and opacity, optional slow push |
| fill | L1 made in edit | solid, linear or radial background |
| glow | L9 made in edit | brand-colour light, rim glow, vignette, light sweep; `v.fade_out` (seconds) ends it softly instead of on one frame |
| kinetic-text | L5, L8 | headline pill, plain line, disclaimer, CTA button: word-by-word blur-in |
| proof-card | L5 + L6 group | claim card with accent bar, big stat and source line |
| chart | L6 | bars with count-up, or a dual waveform that flattens at a time |
| camera-move | L2 kit packshot | word-timed push and highlight sweeps over a packshot |
| text-behind | L5 over L4 | a word between the plate and a matte of the subject |
| ui-overlay | L6 | search bar typing, notification card |
| device-mockup | L2/L6 | phone frame holding a picture or clip |
