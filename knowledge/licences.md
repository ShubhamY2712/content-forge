# Licences, rights checks and credit lines (Part 2)

How the Rights & scoring role decides whether a file may be used in an ad, what is recorded for every file, and how credit lines are written. Source groups are in `sources.md`; this file is the rule book the tools (`tools/rights.py`, `tools/download.py`) and the Part 2 skills follow.

## Licence per source

| Source | Licence | Group | Ads | Credit | Limits to check on the frame |
|---|---|---|---|---|---|
| Pexels | Pexels License | A | yes | optional | no implied endorsement by people shown; trademarks and logos not in focus |
| Pixabay | Pixabay Content License | A | yes | optional | no implied endorsement; recognisable people, logos and trademarks; music marked "Content ID Registered" is never the pick, at most the backup with a note (the artist's Content ID can claim the ad on YouTube or Meta) |
| Unsplash | Unsplash License | A | yes | optional | no implied endorsement; report the download (API rule) |
| Mixkit | Mixkit Free License only (Restricted = never) | A | yes | none | read the licence type on the item page (music has no page per track: the genre page is the page; the usage log tells tracks apart by id) |
| Coverr | Coverr License | A | yes | none | no resale of the clip itself |
| Freesound, Openverse, Wikimedia, Internet Archive | CC0 or Public Domain → A; CC BY → B | A / B | yes | none / required | CC BY-SA, NC, ND and Sampling+ never reach the agent |
| NASA | NASA Media Usage Guidelines | A | yes | optional | no NASA logo or insignia, no implied NASA endorsement |
| The Met, Art Institute of Chicago | Open Access CC0 | A | yes | none | public-domain works only |
| Poly Haven, ambientCG | CC0 | A | yes | none | textures and materials |
| Brand kit | brand's own material | kit | test only | none | "test only, needs brand approval" until the brand supplies it |
| Anything else (editorial-only, NC, ND, BBC Sound Effects, ElevenLabs free plan, "publicly visible") | | C | **never** | | rejected before scoring |

A source missing from this table is not used until the Producer adds it here with its licence page.

## Automatic rejects (in this order)

1. **Licence**: Group C, `ads_ok: false`, or a licence the table does not know.
2. **Low resolution**: video or photo whose short side is under 1080 px (the master is 1080 wide). Unknown size (a browser result without width/height) is not rejected: the Sourcer must read the size on the page.
3. **Too short**: video shorter than the brief's `min_duration_s`.
4. **Avoid words**: one of the asset's `search.avoid` words in the title or tags. A competitor's name (from the Content Radar run's `competitors.json`) in the title or tags of a video or photo is a **flag**, not a reject, because some brand names are common words ("Noise"): the frames decide.
5. **Clash**: the file's page URL is in the usage log for a different client in the same category (`<FORGE_DATA_DIR>/usage_log.csv`).
6. **On the frames** (Rights & scoring, looking at 4-6 real frames; the tools only raise flags):
   - any watermark (stock-site marks, channel bugs, "preview" stamps);
   - a competitor's logo or product (same category as the client: for earbuds, any other brand's earbuds or AirPods-style stems). Logos of brands that do not compete are fine;
   - a recognisable face that implies endorsement (looking into the lens, presenting, holding a product as if recommending it);
   - burned-in text, captions or subtitles;
   - visibly low quality (heavy compression, blur, interlacing) even when the size passes.

A reject always records the reason; rejected files are never downloaded.

## What every file keeps

Recorded in `sources.json` for each pick and backup, and shown in the rights manifest of `sources.md`:

source, page URL, source id, title, creator (and creator URL), licence name and URL, group, credit line (Group B), the file path in `assets/originals/`, bytes, **SHA-256** of the file, the **licence snapshot** (the licence page and the item page saved as text at download time, with their own SHA-256), and the download time. Originals are never edited: Part 3 works on copies.

**Downloaded = scored.** A frame of the downloaded file is compared with the preview frame that was scored (difference hash). A distance above 12 of 64 bits means a different file came down: it is deleted and the step fails.

## Credit lines

Group B files may be used only where the credit can be shown (organic posts, the ad's caption or the landing page). Format:

`"<title>" by <creator> (<source>), <licence name>, <licence URL>`

Group A credits are optional; the delivery report lists them anyway. Brand kit files carry "Brand material: test only, needs brand approval" on test runs.

## Usage log and clash check

`<FORGE_DATA_DIR>/usage_log.csv` holds one row per file used: `page_url, client, category, run, asset, date`. No media is stored. Rows are added when Approval 2 is given (picks and backups). The clash check rejects a file already used for **another** client in the **same** category, so competing brands never get the same clip; reuse for the same client is fine. The file lives outside `runs/`, so the run cleanup never removes it, and it is never committed to Git.

## Previews used for scoring

To look at real frames, the scoring tool fetches the smallest preview rendition of the top 3 video candidates (Pixabay "tiny"), takes frames with ffmpeg and deletes the preview. Browser-only sources (Pexels, Mixkit): the Rights & scoring role takes 4 screenshots of the page's own player instead. These are views, not downloads; only picks and backups are downloaded, one at a time.
