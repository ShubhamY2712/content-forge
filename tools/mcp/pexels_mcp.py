"""Pexels stock MCP: video and photo search through the official free API (key: PEXELS_API_KEY).

Limits: 200 requests/hour, 20,000/month. Pexels asks for a visible credit link where results are
shown and creator credit when possible; both are carried in each candidate for the credits file.
"""
from typing import Annotated, Literal

from pydantic import Field
from mcp.server import MCPServer

from mcp.server.mcpserver.exceptions import ToolError
from common import LICENCES, candidate, download, get_json, keep, key

API = "https://api.pexels.com/"
mcp = MCPServer("pexels")
Orientation = Literal["landscape", "portrait", "square"] | None


def _headers():
    return {"Authorization": key("PEXELS_API_KEY")}


def _video(v):
    files = [{"quality": f.get("quality"), "width": f.get("width"), "height": f.get("height"), "fps": f.get("fps"),
              "type": f.get("file_type"), "url": f["link"]} for f in v["video_files"] if f.get("width")]
    mp4 = [f for f in files if f["type"] == "video/mp4"] or files
    best = max(mp4, key=lambda f: f["width"] * f["height"])
    return candidate("pexels", v["id"], "video", v["url"], v["user"]["name"], v["user"]["url"], LICENCES["pexels"],
                     title=v["url"].rstrip("/").split("/")[-1], duration_s=v["duration"], width=best["width"],
                     height=best["height"], fps=best["fps"], preview_url=v["image"], download_url=best["url"], files=files)


def _photo(p):
    return candidate("pexels", p["id"], "photo", p["url"], p["photographer"], p["photographer_url"], LICENCES["pexels"],
                     title=p.get("alt", ""), width=p["width"], height=p["height"], preview_url=p["src"]["medium"],
                     download_url=p["src"]["original"])


def _params(query, orientation, per_page, page, locale):
    params = {"query": query, "per_page": per_page, "page": page}
    if orientation:
        params["orientation"] = orientation
    if locale:
        params["locale"] = locale
    return params


@mcp.tool()
def search_videos(
    query: Annotated[str, Field(description="Search words, e.g. 'indian man phone call traffic'.")],
    orientation: Orientation = None,
    min_height: Annotated[int, Field(description="Shortest side in px.")] = 720,
    min_duration_s: float | None = None,
    max_duration_s: float | None = None,
    per_page: Annotated[int, Field(ge=1, le=80)] = 20,
    page: Annotated[int, Field(ge=1)] = 1,
    locale: Annotated[str | None, Field(description="e.g. 'en-US'; Pexels has no Hindi locale.")] = None,
) -> dict:
    """Search Pexels videos. Returns total hits and candidates (largest mp4 as download_url)."""
    data = get_json(API + "videos/search", _params(query, orientation, per_page, page, locale), _headers())
    found = [_video(v) for v in data.get("videos", []) if v.get("video_files")]
    return {"source": "pexels", "query": query, "total": data.get("total_results", 0),
            "candidates": [c for c in found if keep(c, orientation, min_height, min_duration_s, max_duration_s)]}


@mcp.tool()
def search_photos(
    query: str,
    orientation: Orientation = None,
    min_height: int = 1080,
    per_page: Annotated[int, Field(ge=1, le=80)] = 20,
    page: Annotated[int, Field(ge=1)] = 1,
    locale: str | None = None,
) -> dict:
    """Search Pexels photos."""
    data = get_json(API + "v1/search", _params(query, orientation, per_page, page, locale), _headers())
    found = [_photo(p) for p in data.get("photos", [])]
    return {"source": "pexels", "query": query, "total": data.get("total_results", 0),
            "candidates": [c for c in found if keep(c, orientation, min_height)]}


@mcp.tool()
def download_pick(
    url: Annotated[str, Field(description="download_url (or a files[].url) of a picked candidate.")],
    run_folder: Annotated[str, Field(description="Run folder name, e.g. boat-2026-12-02.")],
    filename: Annotated[str, Field(description="e.g. SH02-L1_pexels_12345.mp4")],
) -> dict:
    """Download one picked file into the run's assets/originals. Returns path, bytes, sha256."""
    if not url.startswith(("https://videos.pexels.com/", "https://images.pexels.com/", "https://www.pexels.com/")):
        raise ToolError("not a Pexels file URL")
    return download(url, run_folder, filename)


if __name__ == "__main__":
    mcp.run()
