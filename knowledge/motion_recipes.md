# Motion recipes (Part 3, compose-render)

Effects people ask for, mapped to what Content Forge already has inside HyperFrames: GSAP (timeline tweens), CSS
(gradients, masks, blend modes) and Lottie (lottie-web is installed). Nothing here needs a new install. Timings follow
the HyperFrames motion craft (`.agents/skills/hyperframes/references/motion.md`): arrive slow, leave clean, exits
40-50 % shorter than entrances, a landed title stays still.

| Effect | How | Template / where |
|---|---|---|
| Headline pill, word by word | per word opacity 0 to 1 and blur 6 px to 0 in 0.13 s, 0.067 s apart; pill fades and scales 0.96 to 1 in 0.4 s `expo.out` | kinetic-text (`style: pill`) |
| One word in the brand colour | `highlight: ["clear"]` in the recipe; one highlighted word per line, and it must carry meaning | kinetic-text |
| CTA button | `style: button`, accent fill, last 2 s of the film at least, no exit (`exit: false`) | kinetic-text |
| Number count-up | GSAP tweens a plain object and writes the rounded value on update (timeline-driven, so every render is the same) | chart (`kind: bars`) |
| Stagger a list | `stagger: 0.04-0.08` on the items' child elements, never on the `.clip` | any |
| Packshot slide-in + slow push | wrapper rises 160 px with opacity 0 to 1 in 0.6 s `expo.out`, then scale 1 to 1.05 over the rest of the shot `power1.inOut` | camera-move |
| Light sweep on a word | a masked gradient crosses the packshot in 0.45 s starting 0.1 s before the voiceover word (`hit_words`) | camera-move |
| Ken Burns on a still or clip | scale on the wrapper, never on the timed media (`push: 0.03-0.06`) | media |
| Brand-colour light, rim glow | radial gradient in the brand colour, screen blend, fades to 0.5-0.7 in 0.5 s; sits behind the product (`z` below 30) and never over the pack | glow |
| Light sweep across the frame | `kind: sweep`, 0.9 s `power2.inOut`, once per shot at most | glow |
| Vignette, shadow fall-off | `kind: vignette` (radial, 0.1-0.7) or `kind: shadow` (linear, multiply) | glow |
| Gradient or solid ground | `kind: radial | linear`, or a solid from the description's hex | fill |
| Stock light plate (streaks, dust) | treated plate on screen blend at the production note's opacity | media (`blend: screen`) |
| Proof card | card rises 40 px in 0.5 s, accent bar grows top-down, claim blurs in, stat and source fade after it; source line 28 px or more | proof-card |
| Noise-to-clean waveform | two rows of bars; the noise row flattens at `flat_at` (film seconds), the voice row stays steady | chart (`kind: wave`) |
| Text behind the subject | the word sits between the plate and a cut-out (matte) of the subject; 30-55 % of it covered reads best | text-behind |
| Search bar typing | letters appear 0.06 s apart after the bar drops in | ui-overlay (`kind: search`) |
| App screen on a phone | phone frame tilts in from -4 degrees and rises 80 px in 0.65 s | device-mockup |
| Labels on a diagram | per-shot `extra` text layers, 36 px or more, placed where the baked labels were | edit_recipe `extra` |
| Lottie overlay | `<div>` + lottie-web player seeked by the timeline (load the JSON locally; no network); licence per file (LottieFiles: check each) | not templated yet (P1) |
| 3D product spin | not with these assets: a real 3D model would be needed; use camera-move on the packshot instead | none |

Rules that keep renders identical and the look on brand:
- Everything visible is a function of timeline time: no timers, no unseeded random, no network after the GSAP script.
- Never tween `display`, `visibility` or `autoAlpha` on a `.clip`; animate a child or a wrapper.
- Grades and blur on footage happen in treat-assets (ffmpeg), not in CSS.
- Exact assets (pack, logo, price) are placed, pushed and lit around, never recoloured or redrawn.
