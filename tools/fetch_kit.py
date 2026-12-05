"""Save one brand kit file (logo, packshot, product image or brand footage) into <run>/kit/.

  python tools/fetch_kit.py <run folder> <K01> <url>

Only for files the brand itself publishes (its website, product pages, official social pages) or supplies.
Prints the saved path and its SHA-256; the caller adds the item to brief.json brand_kit.
"""
import hashlib, re, sys
from pathlib import Path
from urllib.parse import urlparse

import httpx

TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/svg+xml": ".svg", "video/mp4": ".mp4"}
MAX_BYTES = 200 * 1024 * 1024


def main(run, kid, url):
    if not re.fullmatch(r"K\d{2}", kid) or not url.startswith("https://"):
        print("usage: fetch_kit.py <run folder> <K01> <https url>"); return 1
    headers = {"User-Agent": "ContentForge/0.1 (brand kit)",
               "Accept": "image/png,image/jpeg,video/mp4,*/*;q=0.5"}  # no AVIF: Pillow may not read it; no WebP: CDNs (Shopify) then send a lossy re-encode instead of the original
    r = httpx.get(url, timeout=60, follow_redirects=True, headers=headers)
    ctype = r.headers.get("content-type", "").split(";")[0].strip()
    if r.status_code != 200 or ctype not in TYPES:
        print(f"ERROR  {url} answered {r.status_code} ({ctype or 'no type'}); need an image or mp4"); return 1
    if len(r.content) > MAX_BYTES:
        print("ERROR  file over 200 MB"); return 1
    stem = re.sub(r"[^\w\-]", "_", Path(urlparse(url).path).stem)[:40] or "file"
    dest = Path(run) / "kit" / f"{kid}_{stem}{TYPES[ctype]}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    print(f"OK     kit/{dest.name}  sha256 {hashlib.sha256(r.content).hexdigest()}  {len(r.content)} bytes")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__); sys.exit(1)
    sys.exit(main(*sys.argv[1:]))
