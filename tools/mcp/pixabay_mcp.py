"""Pixabay stock MCP: video and image search through the official free API (key: PIXABAY_API_KEY).

Pixabay's API has no music or sound-effect endpoint; those come from the browser fallback.
API rules kept here: answers cached 24 h, no bulk downloading (download picks only).
"""
from typing import Annotated, Literal

from pydantic import Field
from mcp.server import MCPServer

from mcp.server.mcpserver.exceptions import ToolError
from common import LICENCES, candidate, download, get_json, keep, key

API = "https://pixabay.com/api/"
mcp = MCPServer("pixabay")
Orientation = Literal["landscape", "portrait", "square"] | None


def _video(h):
    files = [{"quality": q, "width": v["width"], "height": v["height"], "bytes": v["size"], "url": v["url"]}
             for q, v in h["videos"].items() if v.get("url")]
    best = max(files, key=lambda f: f["width"] * f["height"])
    thumb = next((v.get("thumbnail") for v in h["videos"].values() if v.get("thumbnail")), "")
    return candidate("pixabay", h["id"], "video", h["pageURL"], h["user"],
                     f"https://pixabay.com/users/{h['user']}-{h['user_id']}/", LICENCES["pixabay"],
                     tags=[t.strip() for t in h["tags"].split(",")], duration_s=h["duration"],
                     width=best["width"], height=best["height"], preview_url=thumb, download_url=best["url"], files=files)


def _image(h):
    return candidate("pixabay", h["id"], "photo", h["pageURL"], h["user"],
                     f"https://pixabay.com/users/{h['user']}-{h['user_id']}/", LICENCES["pixabay"],
                     tags=[t.strip() for t in h["tags"].split(",")], width=h["imageWidth"], height=h["imageHeight"],
                     preview_url=h["webformatURL"], download_url=h.get("largeImageURL", h["webformatURL"]))


@mcp.tool()
def search_videos(
    query: Annotated[str, Field(description="Search words, e.g. 'mumbai local train crowd'.")],
    orientation: Orientation = None,
    min_height: Annotated[int, Field(description="Shortest side in px, e.g. 1080.")] = 720,
    min_duration_s: float | None = None,
    max_duration_s: float | None = None,
    per_page: Annotated[int, Field(ge=3, le=200)] = 20,
    page: Annotated[int, Field(ge=1)] = 1,
) -> dict:
    """Search Pixabay videos. Returns total hits and candidates (largest file as download_url)."""
    data = get_json(API + "videos/", {"key": key("PIXABAY_API_KEY"), "q": query[:100], "per_page": per_page,
                                      "page": page, "safesearch": "true"}, cache_hours=24)
    found = [_video(h) for h in data.get("hits", []) if any(v.get("url") for v in h["videos"].values())]
    return {"source": "pixabay", "query": query, "total": data.get("totalHits", 0),
            "candidates": [c for c in found if keep(c, orientation, min_height, min_duration_s, max_duration_s)]}


@mcp.tool()
def search_images(
    query: str,
    orientation: Orientation = None,
    min_height: int = 1080,
    per_page: Annotated[int, Field(ge=3, le=200)] = 20,
    page: Annotated[int, Field(ge=1)] = 1,
) -> dict:
    """Search Pixabay photos (no illustrations or vectors)."""
    params = {"key": key("PIXABAY_API_KEY"), "q": query[:100], "image_type": "photo", "per_page": per_page,
              "page": page, "safesearch": "true"}
    if orientation in ("landscape", "portrait"):
        params["orientation"] = "horizontal" if orientation == "landscape" else "vertical"
    data = get_json(API, params, cache_hours=24)
    found = [_image(h) for h in data.get("hits", [])]
    return {"source": "pixabay", "query": query, "total": data.get("totalHits", 0),
            "candidates": [c for c in found if keep(c, orientation, min_height)]}


@mcp.tool()
def download_pick(
    url: Annotated[str, Field(description="download_url (or a files[].url) of a picked candidate.")],
    run_folder: Annotated[str, Field(description="Run folder name, e.g. boat-2026-12-02.")],
    filename: Annotated[str, Field(description="e.g. SH02-L1_pixabay_12345.mp4")],
) -> dict:
    """Download one picked file into the run's assets/originals. Returns path, bytes, sha256."""
    if not url.startswith(("https://cdn.pixabay.com/", "https://pixabay.com/")):
        raise ToolError("not a Pixabay file URL")
    return download(url, run_folder, filename)


if __name__ == "__main__":
    mcp.run()
