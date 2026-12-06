"""Search adapters (not MCPs) for Unsplash, Openverse and the no-key APIs. Same candidate shape as our MCPs.

  python tools/search_adapters.py unsplash "chai stall morning" [--orientation portrait] [-n 20]
  python tools/search_adapters.py openverse "mumbai street" [--media audio] [-n 20]
  python tools/search_adapters.py wikimedia "mumbai local" [--media video|photo|audio]
  python tools/search_adapters.py nasa|archive "earth" [--media video|photo|audio]
  python tools/search_adapters.py met|aic|polyhaven|ambientcg "brass"          (photos / textures only)

Unsplash: UNSPLASH_ACCESS_KEY in .env (demo limit 50 requests/hour). When a photo is used, call
`unsplash_track(candidate)` once (Unsplash API rule) before downloading.
Openverse: no key. Only CC0, public domain mark and CC BY are returned (no NC, ND or share-alike).
No-key APIs (Wikimedia Commons, NASA, Internet Archive, The Met, Art Institute of Chicago, Poly Haven, ambientCG):
the same rule: only CC0, public domain and CC BY are kept; everything else is dropped before it reaches the agent.
"""
import argparse, json, re, sys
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


def cc(url_or_code):
    """(name, credit, group) for CC0, public domain or CC BY; None for anything else (NC, ND, SA, unknown)."""
    u = (url_or_code or "").lower()
    if "publicdomain/zero" in u or u.startswith("cc0") or u == "cc-zero":
        return ("CC0 1.0", "none", "A")
    if "publicdomain/mark" in u or "licenses/publicdomain" in u or u.startswith("pd") or u == "public domain":
        return ("Public Domain", "none", "A")
    if ("/by/" in u or u.startswith("cc-by-") or u.startswith("cc by ")) and not any(x in u for x in ("-sa", "/by-sa", "nc", "nd", " sa")):
        return ("CC BY" + (" " + u.rsplit("/by/", 1)[1].strip("/") if "/by/" in u else ""), "required", "B")
    return None


def _lic(name, url, credit, group, limits):
    return {"name": name, "url": url, "ads_ok": True, "credit": credit, "group": group, "limits": limits}


WIKI = "https://commons.wikimedia.org/w/api.php"
WIKI_TYPE = {"video": "video", "photo": "bitmap", "audio": "audio"}


def wikimedia(query, media="photo", orientation=None, n=20, page=1):
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": min(n, 50),
              "gsroffset": (page - 1) * n, "gsrsearch": f"{query} filetype:{WIKI_TYPE[media]}", "prop": "imageinfo",
              "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 640}
    data = get_json(WIKI, params)
    out = []
    for pg in (data.get("query") or {}).get("pages", {}).values():
        ii = (pg.get("imageinfo") or [{}])[0]
        meta = {k: v.get("value", "") for k, v in (ii.get("extmetadata") or {}).items()}
        lic = cc(meta.get("LicenseUrl") or meta.get("License"))
        if not lic or not ii.get("url"):
            continue
        name, credit, group = lic
        creator = re.sub(r"<[^>]+>", "", meta.get("Artist", "")).strip() or "unknown"
        c = candidate("wikimedia", pg["pageid"], media, ii["descriptionurl"], creator, "",
                      _lic(meta.get("LicenseShortName") or name, meta.get("LicenseUrl", ""), credit, group,
                           "Check the file page for personality or trademark notes."),
                      title=meta.get("ObjectName") or pg["title"], tags=meta.get("Categories", "").split("|")[:15],
                      duration_s=ii.get("duration"), width=ii.get("width"), height=ii.get("height"),
                      preview_url=ii.get("thumburl", ""), download_url=ii["url"].split("?")[0])
        if keep(c, orientation):
            out.append(c)
    total = ((data.get("query") or {}).get("searchinfo") or {}).get("totalhits", len(out))
    return {"source": "wikimedia", "query": query, "total": total, "candidates": out}


NASA_LIC = _lic("NASA Media Usage Guidelines", "https://www.nasa.gov/nasa-brand-center/images-and-media/", "optional", "A",
                "Public domain in general; no NASA logo or insignia, no implied NASA endorsement, recognisable astronauts need care.")


def nasa(query, media="video", orientation=None, n=20, page=1):
    kind = {"photo": "image"}.get(media, media)
    data = get_json("https://images-api.nasa.gov/search", {"q": query, "media_type": kind, "page_size": min(n, 100), "page": page})
    col, out = data.get("collection", {}), []
    for it in col.get("items", []):
        d = (it.get("data") or [{}])[0]
        thumb = next((l["href"] for l in it.get("links", []) if l.get("render") == "image"), "")
        nid = d.get("nasa_id", "")
        c = candidate("nasa", nid, media, f"https://images.nasa.gov/details/{nid}", d.get("secondary_creator") or d.get("center") or "NASA",
                      "", NASA_LIC, title=d.get("title", ""), tags=d.get("keywords", []), preview_url=thumb,
                      download_url=it.get("href", ""))  # collection.json: lists the original files
        out.append(c)
    return {"source": "nasa", "query": query, "total": col.get("metadata", {}).get("total_hits", len(out)), "candidates": out}


IA_TYPE = {"video": "movies", "photo": "image", "audio": "audio"}


def archive(query, media="video", orientation=None, n=20, page=1):
    q = f"({query}) AND mediatype:{IA_TYPE[media]} AND (licenseurl:*publicdomain* OR licenseurl:*by*)"
    params = [("q", q), ("rows", min(n, 50)), ("page", page), ("output", "json"), ("sort[]", "downloads desc")]
    params += [("fl[]", f) for f in ("identifier", "title", "creator", "licenseurl", "subject")]
    data = get_json("https://archive.org/advancedsearch.php", params)
    out = []
    for d in data.get("response", {}).get("docs", []):
        lic = cc(d.get("licenseurl"))
        if not lic:
            continue
        name, credit, group = lic
        ident = d["identifier"]
        subj = d.get("subject") or []
        c = candidate("archive", ident, media, f"https://archive.org/details/{ident}",
                      d["creator"][0] if isinstance(d.get("creator"), list) else d.get("creator") or "unknown", "",
                      _lic(name, d["licenseurl"], credit, group, "Uploader-declared licence: confirm on the item page."),
                      title=d.get("title") or ident, tags=subj if isinstance(subj, list) else [subj],
                      preview_url=f"https://archive.org/services/img/{ident}", download_url=f"https://archive.org/metadata/{ident}")
        out.append(c)
    return {"source": "archive", "query": query, "total": data.get("response", {}).get("numFound", 0), "candidates": out}


CC0 = _lic("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/", "none", "A", "")


def met(query, media="photo", orientation=None, n=20, page=1):
    data = get_json("https://collectionapi.metmuseum.org/public/collection/v1.1/search", {"q": query, "hasImages": "true"})
    ids, out = (data.get("objectIDs") or [])[(page - 1) * n: page * n], []
    for oid in ids:
        o = get_json(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}", cache_hours=24)
        if not o.get("isPublicDomain") or not o.get("primaryImage"):
            continue
        out.append(candidate("met", oid, "photo", o["objectURL"], o.get("artistDisplayName") or "The Met", "",
                             {**CC0, "limits": "Met Open Access (CC0)."}, title=o.get("title", ""),
                             tags=[t["term"] for t in o.get("tags") or []], preview_url=o.get("primaryImageSmall", ""),
                             download_url=o["primaryImage"]))
    return {"source": "met", "query": query, "total": data.get("total", 0), "candidates": out}


def aic(query, media="photo", orientation=None, n=20, page=1):
    data = get_json("https://api.artic.edu/api/v1/artworks/search",
                    {"q": query, "limit": min(n, 50), "page": page, "query[term][is_public_domain]": "true",
                     "fields": "id,title,image_id,is_public_domain,artist_title,term_titles,thumbnail"},
                    {"AIC-User-Agent": "ContentForge (stock search)"})
    out = []
    for a in data.get("data", []):
        if not a.get("is_public_domain") or not a.get("image_id"):
            continue
        iiif = f"https://www.artic.edu/iiif/2/{a['image_id']}/full"
        th = a.get("thumbnail") or {}
        out.append(candidate("aic", a["id"], "photo", f"https://www.artic.edu/artworks/{a['id']}", a.get("artist_title") or "Art Institute of Chicago",
                             "", {**CC0, "limits": "AIC public-domain artwork (CC0)."}, title=a.get("title", ""),
                             tags=a.get("term_titles") or [], width=th.get("width"), height=th.get("height"),
                             preview_url=f"{iiif}/400,/0/default.jpg", download_url=f"{iiif}/1686,/0/default.jpg"))
    return {"source": "aic", "query": query, "total": data.get("pagination", {}).get("total", 0), "candidates": out}


def polyhaven(query, media="photo", orientation=None, n=20, page=1):
    data = get_json("https://api.polyhaven.com/assets", {"t": "textures"}, cache_hours=24)
    words = query.lower().split()
    hits = [(k, v) for k, v in data.items()
            if all(w in " ".join([k, v.get("name", "")] + v.get("tags", []) + v.get("categories", [])).lower() for w in words)]
    out = [candidate("polyhaven", k, "photo", f"https://polyhaven.com/a/{k}", ", ".join(v.get("authors", {})) or "Poly Haven", "",
                     {**CC0, "limits": "Poly Haven texture (CC0); diffuse map 4k."}, title=v.get("name", k),
                     tags=v.get("tags", []) + v.get("categories", []), width=4096, height=4096,
                     preview_url=f"https://cdn.polyhaven.com/asset_img/thumbs/{k}.png?width=512",
                     download_url=f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/4k/{k}/{k}_diff_4k.jpg")
           for k, v in hits[(page - 1) * n: page * n]]
    return {"source": "polyhaven", "query": query, "total": len(hits), "candidates": out}


def ambientcg(query, media="photo", orientation=None, n=20, page=1):
    data = get_json("https://ambientcg.com/api/v2/full_json",
                    {"q": query, "limit": min(n, 50), "offset": (page - 1) * n, "include": "imageData", "type": "Material"})
    out = []
    for a in data.get("foundAssets", []):
        aid = a["assetId"]
        out.append(candidate("ambientcg", aid, "photo", f"https://ambientcg.com/a/{aid}", "ambientCG", "",
                             {**CC0, "limits": "ambientCG material (CC0); 2K JPG zip."}, title=a.get("displayName", aid),
                             tags=a.get("tags", []), width=2048, height=2048,
                             preview_url=(a.get("previewImage") or {}).get("512-PNG", ""),
                             download_url=f"https://ambientcg.com/get?file={aid}_2K-JPG.zip"))
    return {"source": "ambientcg", "query": query, "total": data.get("numberOfResults", len(out)), "candidates": out}


NO_KEY = {"wikimedia": wikimedia, "nasa": nasa, "archive": archive, "met": met, "aic": aic, "polyhaven": polyhaven,
          "ambientcg": ambientcg}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=["unsplash", "openverse", *NO_KEY])
    ap.add_argument("query")
    ap.add_argument("--orientation", choices=["landscape", "portrait", "square"])
    ap.add_argument("--media", choices=["images", "audio", "video", "photo"], default="images")
    ap.add_argument("-n", type=int, default=20)
    a = ap.parse_args()
    if a.source in NO_KEY:
        res = NO_KEY[a.source](a.query, {"images": "photo"}.get(a.media, a.media), a.orientation, a.n)
    else:
        res = unsplash(a.query, a.orientation, a.n) if a.source == "unsplash" else openverse(a.query, a.media, a.orientation, a.n)
    print(json.dumps(res, indent=1, ensure_ascii=False))
