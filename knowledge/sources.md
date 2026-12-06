# Source groups and licence rules

- Group A (free for ads, no credit, no permission; searched first): Video: Pexels, Pixabay, Mixkit (Free licence only; not Restricted), Coverr (no resale), Life of Vids, Vidlery, Internet Archive/Prelinger, NASA/ESA. Images: Unsplash, Pexels (no implied endorsement by people shown), Pixabay, StockSnap, ISO Republic, Life of Pix, Burst, Kaboompics, Gratisography, museum open access (Smithsonian, The Met, Art Institute of Chicago, Rijksmuseum). Music: Mixkit, Pixabay music, YouTube Audio Library (no-credit tracks), Musopen; no vocals. SFX: Freesound (CC0 filter), Pixabay SFX, Mixkit SFX, Sonniss GDC packs, Orange Free Sounds. 3D/textures/light: Poly Haven, ambientCG, Kenney, Smithsonian 3D (CC0). Overlays: Mixkit, LottieFiles. Fonts/icons: Google Fonts, Fontshare, Phosphor, Lucide. Indexes: Openverse, LibreStock, Wikimedia Commons.
- Group B (credit required; organic posts, paid ads only if credit can show): Videezy, Vidsplay, Dareful, Incompetech, ccMixter, Free Music Archive, Zapsplat free tier.
- Group C (never): NC, ND, editorial-only, BBC Sound Effects, ElevenLabs free-plan audio, "publicly visible" only.
- Risks no licence covers: watermarks, a competitor's logo or product in frame (same category as the brand), recognisable faces implying endorsement → auto-reject. Logos of brands that do not compete with the client are allowed (rule changed 2 Dec 2026).
- Pexels is NOT CC0 (own Pexels License); Pixabay has its own Content License.


## API notes

- Pixabay API: video and image only (no music or sound effects); answers cached 24 h; no bulk downloads; 100 requests/min.
- Pexels API: 200 requests/hour, 20,000/month; show a Pexels credit link where results are shown, credit creators when possible.
- Freesound API: search with the key; original files need OAuth2; previews (hq mp3) otherwise. NonCommercial and Sampling+ never used.
- Unsplash API: demo limit 50 requests/hour; report each download through `download_location`.
- Openverse: no key; only CC0, Public Domain Mark and CC BY are searched (share-alike, NC and ND excluded).
- The Met collection API: search moved to `/public/collection/v1.1/search` (v1 search answers 410 since late 2026); object and department endpoints are still v1.
- Orpheus weights are a fine-tune of Llama 3.2 3B: check the Llama 3.2 Community License terms for client work.
- Dia2 (Apache 2.0) uses Kyutai's Mimi codec, which carries its own licence.
- Mixkit (checked 2 Dec 2026): no API. Free License = commercial use incl. online ads, no credit; Restricted License = personal, non-commercial only (never used). Terms forbid scripts or bots that mass-download items or scrape the library. So Mixkit stays browser-only: search pages opened one at a time, one pick downloaded per asset, licence type read from the item page. No Mixkit MCP.

## Search routes (decided 2 Dec 2026)

| Source | Route |
|---|---|
| Pixabay, Freesound, Unsplash | Free API keys (our MCPs / adapters) |
| Openverse, Wikimedia Commons, NASA, Internet Archive, The Met, Art Institute of Chicago, Poly Haven, ambientCG | APIs without a key |
| Pexels (new API keys paused since late 2026), Mixkit, the other browser-only sites | Browser (Playwright MCP, `browser1`-`browser4`): a few searches per asset, one pick downloaded at a time, licence page recorded. Never bulk or systematic collection: Pexels and Mixkit terms forbid robots for mass collection. |

Pexels: browser route; the Pexels MCP (`tools/mcp/`) switches on when a key is added to `.env`.

Part 2 licence rules, automatic rejects and credit lines: `licences.md`.
