"""Search adapters (not MCPs) for Unsplash and Openverse. Same candidate shape as our MCPs.

  python tools/search_adapters.py unsplash "chai stall morning" [--orientation portrait] [-n 20]
  python tools/search_adapters.py openverse "mumbai street" [--media audio] [-n 20]

Unsplash: UNSPLASH_ACCESS_KEY in .env (demo limit 50 requests/hour). When a photo is used, call
`unsplash_track(candidate)` once (Unsplash API rule) before downloading.
Openverse: no key. Only CC0, public domain mark and CC BY are returned (no NC, ND or share-alike).
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "mcp"))
from common import candidate, get_json, keep, key  # noqa: E402

UNSPLASH = "https://api.unsplash.com/"
UNSPLASH_LICENCE = {"name": "Unsplash License", "url": "https://unsplash.com/license", "ads_ok": True, "credit": "optional",
                    "group": "A", "limits": "No implied endorsement by people shown; do not sell unaltered copies."}


def unsplash(query, orientation=None, n=20, page=1):
    params = {"query": query, "per_page": min(n, 30), "page": page}
    if orientation:
        params["orientation"] = "squarish" if orientation == "square" else orientation
    data = get_json(UNSPLASH + "search/photos", params, {"Authorization": f"Client-ID {key('UNSPLASH_ACCESS_KEY')}"})
    out = []
    for p in data.get("results", []):
        c = candidate("unsplash", p["id"], "photo", p["links"]["html"], p["user"]["name"], p["user"]["links"]["html"],
                      UNSPLASH_LICENCE, title=p.get("alt_description") or "", width=p["width"], height=p["height"],
                      preview_url=p["urls"]["small"], download_url=p["urls"]["full"],
                      files=[{"quality": "track", "url": p["links"]["download_location"]}])
        if keep(c, orientation):
            out.append(c)
    return {"source": "unsplash", "query": query, "total": data.get("total", 0), "candidates": out}


def unsplash_track(c):
    """Unsplash asks apps to report each download through its download_location link."""
    get_json(c["files"][0]["url"], headers={"Authorization": f"Client-ID {key('UNSPLASH_ACCESS_KEY')}"})


OPENVERSE = "https://api.openverse.org/v1/"
CC = {"cc0": ("CC0 1.0", "none", "A"), "pdm": ("Public Domain Mark", "none", "A"), "by": ("CC BY", "required", "B")}


def openverse(query, media="images", orientation=None, n=20, page=1):
    params = {"q": query, "license": ",".join(CC), "page_size": min(n, 20), "page": page}
    data = get_json(OPENVERSE + f"{media}/", params)
    out = []
    for r in data.get("results", []):
        if r.get("license") not in CC:
            continue
        name, credit, group = CC[r["license"]]
        lic = {"name": f"{name} {r.get('license_version') or ''}".strip(), "url": r.get("license_url") or "",
               "ads_ok": True, "credit": credit, "group": group,
               "limits": f"Hosted by {r.get('source')}; check the original page before use."}
        c = candidate("openverse", r["id"], "audio" if media == "audio" else "photo", r["foreign_landing_url"],
                      r.get("creator") or "unknown", r.get("creator_url") or "", lic, title=r.get("title") or "",
                      tags=[t["name"] for t in r.get("tags") or []], width=r.get("width"), height=r.get("height"),
                      duration_s=(r["duration"] / 1000 if r.get("duration") else None),
                      preview_url=r.get("thumbnail") or "", download_url=r["url"])
        if keep(c, orientation):
            out.append(c)
    return {"source": "openverse", "query": query, "total": data.get("result_count", 0), "candidates": out}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=["unsplash", "openverse"])
    ap.add_argument("query")
    ap.add_argument("--orientation", choices=["landscape", "portrait", "square"])
    ap.add_argument("--media", choices=["images", "audio"], default="images")
    ap.add_argument("-n", type=int, default=20)
    a = ap.parse_args()
    res = unsplash(a.query, a.orientation, a.n) if a.source == "unsplash" else openverse(a.query, a.media, a.orientation, a.n)
    print(json.dumps(res, indent=1, ensure_ascii=False))
