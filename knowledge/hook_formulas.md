# Hook formulas (Copywriter)

Fourteen shapes a hook can take in a short brand ad, and how `tools/hook_score.py` scores one. The scores are a second pair of eyes, not a gate: they print warnings, never errors, and they cannot tell which of two decent hooks will do better. The Radar evidence and the picture decide that.

## The formulas

The patterns that recognise each one are in `hook_formulas.json`. Examples are for a made-up steel flask.

| Formula | Shape | Example | Good for | How it goes wrong |
|---|---|---|---|---|
| Statistic | {N}% of {people like them} {surprising fact}. | 4 in 5 flasks leak by winter. | Proof-led ads with a published source on screen. | A figure you cannot source: leave it out. |
| Head to head | {A} or {B}? / {A} vs {B} | Steel or plastic? | Two options they are already weighing. | Naming a competitor: compare types, never brands. |
| The objection | "{What they say when they don't buy}" | "Flasks always leak." | People who said no before. | An objection you made up. Take it from reviews or comments. |
| You do not need | You don't need {what they think they need}. | You don't need a canteen stop. | Removing a cost or a step. | Taking something away and not saying what replaces it. |
| Stop doing this | Stop {the habit they recognise}. | Stop drinking cold chai. | A habit with an easy replacement. | A habit nobody has, or a scolding tone. |
| If this is you | If {specific situation}, {promise}. | If your chai goes cold by noon... | Cutting a wide audience down to the buyers. | A situation so wide it fits everyone. |
| Old way, new way | {Old way}. {New way}. | Then: lukewarm. Now: steaming. | A change that shows in two frames. | Two changes at once. Show one. |
| The callout | {Specific group}: {one line for them}. | Night-train regulars: this one's yours. | Placements where the audience is broad. | A group as wide as 'everyone'. |
| The reveal | This is {the new thing} {what it changes}. | This is 12-hour steel. | A product whose look carries the ad. | A reveal with nothing at stake: that is only a packshot. |
| Watch this | Watch {what happens}. | Watch the steam at 6 pm. | A demo with a result inside two seconds. | A result that comes late: cut to it. |
| Bold number | {Number and unit}. {What it gives}. | 12 hours. Still hot. | A spec that surprises. Reads fastest with the sound off. | A number without a source, or one that means nothing without a second number beside it. |
| The question they already have | {The worry, asked the way they would ask it}? | Will it last till Pune? | People who already know the problem. | A question nobody asks, or one answered by 'no'. |
| Contrarian flip | {A saying they know, turned round}. | Slow trains win. | Stopping a thumb: they check whether they misread it. | Turning round a saying nobody knows. |
| Moment and problem | {The moment}. {What goes wrong in it}. | Long train day. Cold chai. | Problem call-out with no product yet: the viewer recognises the scene before the ad asks for anything. | Two lines that say the same thing. The second one has to turn the first. |

## The score (10 points)

| Part | 2 | 1 | 0 |
|---|---|---|---|
| Formula | matches a shape above | no known shape | |
| Length | 2 to 7 words on screen | 1 word | over 7 words (validate refuses it) |
| Specific | a number, or two concrete words from the brief or the strategy's moment | one concrete word | nothing a viewer could picture |
| Tension | says what goes wrong, or what is at stake | asks or contrasts, nothing at stake | neither |
| Truth | every number and ranking is in the strategy's proof points or the plan's facts | | a number or ranking without a source |

8 or more is strong, 6 or 7 is fine, under 6 gets a warning. A clock time ("6 am") is part of the story, not a claim. Hindi and Hinglish hooks are scored on length and truth only: the word lists are English.

## The human check

The same tool reads every hook, script line and ad copy for the marks of machine copy: the "Never write" words in `writing_guide.md`, "it's not X, it's Y", "not only X but also Y", three one-word items in a row, empty superlatives, em dashes, stacked exclamation marks, emoji in a voiceover, greetings and preambles, more than one question in a script.

## Source and licence

Adapted for brand ads from **Instagram Agent Skill** by Jake Schincariol (https://github.com/Jakeschincariol/instagram-agent-skill, licence read again on 24 December 2026): the idea of matching hooks to named formulas, the five-part score and several sentence patterns of its humanizer. Creator-only formulas (personal losses, follower counts, "steal this") were left out, and the scoring is our own.

```
MIT License

Copyright (c) 2026 Jake Schincariol

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
