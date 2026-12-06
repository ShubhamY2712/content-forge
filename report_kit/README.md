# Report kit

The report kit from Content Radar, so both agents' reports look and read the same. It builds one self-contained HTML file per report: fonts, icons, styles, script and pictures are embedded, so the file opens offline and can be sent as a single attachment.

| Part | What it is |
|---|---|
| `kit.css`, `kit.js`, `kit.py` | Same as Content Radar: warm paper, ink text, forest and ochre accents, Fraunces headings, IBM Plex Sans body; `render(layout, context)`, `icon(name)`, `image_uri(path)`. |
| `layouts/base.html.j2`, `layouts/components.html.j2` | Page shell (contents on the left) and building blocks, as in Content Radar. |
| `layouts/content_forge_plan.html.j2` | Part 1 report (`report_plan.html`): brief, concept and hooks, script, storyboard, shots × layers × assets, facts and placements, review. |
| `layouts/content_forge_sources.html.j2` | Part 2 report (`report_sources.html`): summary with seconds by source, pick and backup per asset with their frames and links, every candidate found with its rights verdict, the rights record, plan changes and the Producer's notes. |
| `fonts/` | Fraunces and IBM Plex (SIL Open Font License, licence files included). |
| `icons/phosphor-regular/` | The Phosphor icons these layouts use (MIT licence). Add more from Content Radar's kit or the Phosphor set when a layout needs them. |

`tools/render_report.py` builds the reports from a run's own files; `render_plan.py` and `render_sources.py` call it, so a report is always as fresh as `plan.md` and `sources.md`.
