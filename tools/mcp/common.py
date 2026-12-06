"""Shared parts of our stock MCP servers and search adapters.

Every search returns candidates in one shape (see `candidate`), so Part 2 can pool results
from all sources and the rights check reads the same licence fields everywhere.
Keys and FORGE_DATA_DIR come from the .env in the Content Forge folder.
"""
import hashlib, json, logging, os, re, time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver.exceptions import ToolError  # message reaches the agent as-is

logging.getLogger("httpx").setLevel(logging.WARNING)  # request lines carry API keys in the URL; never log them

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", encoding="utf-8-sig")

DATA_DIR = Path(os.environ.get("FORGE_DATA_DIR") or ROOT / "data")
CACHE_DIR = DATA_DIR / "cache" / "stock"
RUNS_DIR = DATA_DIR / "runs"  # run working files live on the data drive, not in the code folder
UA = {"User-Agent": "ContentForge/0.1 (stock search)"}

# What each source's licence allows. ads_ok = may be used in paid ads; credit = attribution needed.
LICENCES = {
    "pexels": {"name": "Pexels License", "url": "https://www.pexels.com/license/", "ads_ok": True, "credit": "optional", "group": "A",
               "limits": "No implied endorsement by people shown; do not sell unaltered copies; no trademarks or logos in focus."},
    "pixabay": {"name": "Pixabay Content License", "url": "https://pixabay.com/service/license-summary/", "ads_ok": True,
                "credit": "optional", "group": "A",
                "limits": "No implied endorsement by people shown; do not sell unaltered copies; check trademarks, logos and recognisable people."},
}


def key(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ToolError(f"{name} is not set in {ROOT / '.env'}")
    return value


def get_json(url, params=None, headers=None, cache_hours=0):
    """GET a JSON API. With cache_hours, the answer is kept on disk and reused (Pixabay asks for 24 h)."""
    path = None
    if cache_hours:
        tag = hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()[:24]
        path = CACHE_DIR / f"{tag}.json"
        if path.exists() and time.time() - path.stat().st_mtime < cache_hours * 3600:
            return json.loads(path.read_text(encoding="utf-8"))
    try:
        r = httpx.get(url, params=params, headers={**UA, **(headers or {})}, timeout=30, follow_redirects=True)
    except httpx.HTTPError as e:
        raise ToolError(f"cannot reach {url}: {e}")
    if r.status_code == 429:
        raise ToolError(f"rate limit reached at {url}; wait and retry")
    if r.status_code >= 400:
        raise ToolError(f"{url} answered {r.status_code}: {r.text[:200]}")
    data = r.json()
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
    return data


def candidate(source, id, media_type, page_url, creator, creator_url, licence, *, title="", tags=None,
              duration_s=None, width=None, height=None, fps=None, preview_url="", download_url="", files=None):
    """One search result in the shape shared by every source."""
    return {
        "source": source, "source_id": str(id), "media_type": media_type, "title": title, "tags": tags or [],
        "page_url": page_url, "creator": creator, "creator_url": creator_url,
        "duration_s": duration_s, "width": width, "height": height, "fps": fps,
        "orientation": orientation(width, height),
        "preview_url": preview_url, "download_url": download_url, "files": files or [],
        "licence": licence,
    }


def orientation(w, h):
    if not w or not h:
        return None
    r = w / h
    return "square" if 0.9 <= r <= 1.1 else "landscape" if r > 1 else "portrait"


def keep(c, orient=None, min_height=None, min_dur=None, max_dur=None):
    """Filters the APIs cannot apply themselves."""
    if orient and c["orientation"] and c["orientation"] != orient:
        return False
    if min_height and c["width"] and c["height"] and min(c["width"], c["height"]) < min_height:
        return False
    d = c["duration_s"]
    return not ((min_dur and d is not None and d < min_dur) or (max_dur and d is not None and d > max_dur))


def download(url, run_folder, filename, headers=None):
    """Save a picked file into <run>/assets/originals/ and return its path, size and SHA-256.
    Only run folders under this Content Forge are allowed; originals are never edited afterwards."""
    run = Path(run_folder)
    run = (run if run.is_absolute() else RUNS_DIR / run.name).resolve()
    if RUNS_DIR.resolve() not in run.parents:
        raise ToolError(f"run_folder must be inside {RUNS_DIR}")
    name = re.sub(r"[^\w.\-]", "_", filename)
    dest = run / "assets" / "originals" / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")  # a failed download never leaves a half file under the real name
    sha = hashlib.sha256()
    with httpx.stream("GET", url, headers={**UA, **(headers or {})}, timeout=120, follow_redirects=True) as r:
        if r.status_code >= 400:
            raise ToolError(f"download answered {r.status_code}: {url}")
        with part.open("wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
                sha.update(chunk)
    part.replace(dest)
    return {"path": str(dest), "bytes": dest.stat().st_size, "sha256": sha.hexdigest(),
            "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
