"""Freesound MCP: sound-effect search through the official APIv2.

Search needs only FREESOUND_API_KEY. Full-quality downloads need OAuth2 (one-time sign-in:
`python tools/mcp/freesound_mcp.py login`); without it, download_pick saves the high-quality mp3 preview
and says so. Licence rules: CC0 = Group A (no credit); CC BY = Group B (credit required);
NonCommercial and Sampling+ are never used.
"""
import base64, hashlib, json, os, secrets, sys, time
from typing import Annotated
from urllib.parse import urlencode

import httpx
from pydantic import Field
from mcp.server import MCPServer

from mcp.server.mcpserver.exceptions import ToolError
from common import DATA_DIR, UA, candidate, download, get_json, key

API = "https://freesound.org/apiv2/"
TOKEN_FILE = DATA_DIR / "secrets" / "freesound_token.json"
REDIRECT = os.environ.get("FREESOUND_REDIRECT_URI", "https://freesound.org/home/app_permissions/permission_granted/")
FIELDS = "id,name,tags,username,license,duration,previews,url,samplerate,channels,type"
mcp = MCPServer("freesound")


def _auth():
    return {"Authorization": f"Token {key('FREESOUND_API_KEY')}"}  # header, so the key never sits in a URL


def licence(url):
    u = url.lower()
    if "publicdomain/zero" in u:
        return {"name": "CC0 1.0", "url": url, "ads_ok": True, "credit": "none", "group": "A", "limits": ""}
    if "/by/" in u:
        return {"name": "CC BY", "url": url, "ads_ok": True, "credit": "required", "group": "B",
                "limits": "Credit the creator and link the licence wherever the ad is published."}
    return {"name": url.rsplit("/", 3)[-3] if "/" in url else url, "url": url, "ads_ok": False, "credit": "n/a",
            "group": "C", "limits": "NonCommercial or Sampling+: never used."}


def _sound(s):
    return candidate("freesound", s["id"], "audio", s["url"], s["username"],
                     f"https://freesound.org/people/{s['username']}/", licence(s["license"]), title=s["name"],
                     tags=s.get("tags", []), duration_s=s.get("duration"),
                     preview_url=s["previews"]["preview-hq-mp3"], download_url=f"{API}sounds/{s['id']}/download/",
                     files=[{"quality": "original", "type": s.get("type"), "samplerate": s.get("samplerate"),
                             "channels": s.get("channels")}])


@mcp.tool()
def search_sounds(
    query: Annotated[str, Field(description="Search words, e.g. 'train interior ambience india'.")],
    cc0_only: Annotated[bool, Field(description="True = Group A only. False adds CC BY (credit needed).")] = True,
    min_duration_s: float | None = None,
    max_duration_s: float | None = None,
    page_size: Annotated[int, Field(ge=1, le=150)] = 20,
    page: Annotated[int, Field(ge=1)] = 1,
) -> dict:
    """Search Freesound. NonCommercial sounds are always filtered out."""
    filters = ['license:"Creative Commons 0"' if cc0_only else
               '(license:"Creative Commons 0" OR license:"Attribution")']
    if min_duration_s or max_duration_s:
        filters.append(f"duration:[{min_duration_s or 0} TO {max_duration_s or '*'}]")
    data = get_json(API + "search/", {"query": query, "filter": " ".join(filters), "fields": FIELDS,
                                      "page_size": page_size, "page": page}, _auth())
    found = [_sound(s) for s in data.get("results", [])]
    return {"source": "freesound", "query": query, "total": data.get("count", 0),
            "candidates": [c for c in found if c["licence"]["ads_ok"]],
            "full_quality_download": _has_oauth()}


def _save(tok):
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 86400)) - 60
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(tok), encoding="utf-8")
    return tok["access_token"]


def access_token():
    """A valid OAuth2 token, refreshed when expired; None if login was never done or refresh failed."""
    if not TOKEN_FILE.exists():
        return None
    tok = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
    if time.time() < tok.get("expires_at", 0):
        return tok["access_token"]
    r = httpx.post(API + "oauth2/access_token/", headers=UA, timeout=30, data={
        "client_id": key("FREESOUND_CLIENT_ID"), "grant_type": "refresh_token", "refresh_token": tok["refresh_token"]})
    return _save(r.json()) if r.status_code == 200 else None


def _has_oauth():
    try:
        return access_token() is not None
    except ToolError:  # FREESOUND_CLIENT_ID missing: previews only
        return False


@mcp.tool()
def download_pick(
    sound_id: Annotated[str, Field(description="source_id of the picked sound.")],
    run_folder: Annotated[str, Field(description="Run folder name, e.g. boat-2026-12-02.")],
    filename: Annotated[str, Field(description="e.g. SH03-sfx_freesound_12345 (extension added).")],
) -> dict:
    """Download one picked sound into assets/originals: the original file with OAuth2, else the hq mp3 preview."""
    if not sound_id.isdigit():
        raise ToolError("sound_id must be the numeric Freesound id")
    s = get_json(f"{API}sounds/{sound_id}/", {"fields": FIELDS}, _auth())
    if not licence(s["license"])["ads_ok"]:
        raise ToolError(f"licence not allowed for ads: {s['license']}")
    token = access_token()
    if token:
        out = download(f"{API}sounds/{s['id']}/download/", run_folder, f"{filename}.{s.get('type') or 'wav'}",
                       headers={"Authorization": f"Bearer {token}"})
        out["quality"] = "original"
    else:
        out = download(s["previews"]["preview-hq-mp3"], run_folder, f"{filename}.mp3")
        out["quality"] = "preview-hq-mp3 (OAuth2 login not done)"
    return out


def login():
    """One-time OAuth2 sign-in (PKCE): open the printed link, allow access, paste the code shown."""
    client_id = key("FREESOUND_CLIENT_ID")
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    print("Open this link, sign in to Freesound and allow access:\n")
    print("https://freesound.org/apiv2/oauth2/authorize/?" + urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT, "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"}))
    code = input("\nPaste the code Freesound shows: ").strip()
    data = {"client_id": client_id, "grant_type": "authorization_code", "code": code,
            "redirect_uri": REDIRECT, "code_verifier": verifier}
    if os.environ.get("FREESOUND_CLIENT_SECRET"):
        data["client_secret"] = os.environ["FREESOUND_CLIENT_SECRET"]
    r = httpx.post(API + "oauth2/access_token/", data=data, headers=UA, timeout=30)
    r.raise_for_status()
    _save(r.json())
    print(f"Saved. Full-quality downloads are on (token in {TOKEN_FILE}).")


if __name__ == "__main__":
    login() if sys.argv[1:] == ["login"] else mcp.run()
