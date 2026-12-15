"""Regression tests for the bugs the Codex boAt v1.1 run showed (boat-2026-12-08, reviewed 12 Dec)."""
import copy, json, sys, tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
import probe, render_sources, setup_check, storyboard, validate  # noqa: E402
from test_part2 import do_part2, run  # noqa: E402,F401  (fixture)
from test_probe import run_probe  # noqa: E402


# ---- B1/B2: Codex had no network and dropped the browser MCPs ---------------------------------------------------------

def codex_config(pexels=False):
    return tomllib.loads(setup_check.mcp_config(ROOT / "setup/codex/config.toml", r"S:\ContentForge", pexels))


def test_codex_sandbox_has_network_and_the_data_folder():
    c = codex_config()
    assert c["sandbox_mode"] == "workspace-write"
    assert c["sandbox_workspace_write"]["network_access"] is True
    assert c["sandbox_workspace_write"]["writable_roots"] == [r"S:\ContentForge"]


def test_codex_mcp_servers_get_time_to_start():
    servers = codex_config(pexels=True)["mcp_servers"]
    for name in ("browser1", "browser2", "browser3", "browser4"):
        assert servers[name]["startup_timeout_sec"] >= 120  # npx @latest on a cold start
    assert servers["pixabay"]["startup_timeout_sec"] >= 60 and servers["freesound"]["startup_timeout_sec"] >= 60
    assert "pexels" in servers                           # appended table still parses


# ---- B3: a failed search was recorded as "found nothing" -------------------------------------------------------------

def failing(q, o, n):
    raise OSError("getaddrinfo failed")


def probe_with(tmp_path, monkeypatch, fn):
    import test_probe
    monkeypatch.setattr(test_probe.probe, "searchers", lambda: {"video": [("fake", fn)]})
    plan = {"assets": [{"id": "A01", "shot": "SH01", "asset": "Full frame", "route": "stock as-is", "description": "train",
                        "search": {"media": "video", "queries": ["train", "local train"], "tags": ["train"], "avoid": [],
                                   "orientation": "any"}}]}
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    monkeypatch.setattr(sys, "argv", ["probe.py", str(tmp_path)])
    assert probe.main() == 0
    return json.loads((tmp_path / "plan.json").read_text(encoding="utf-8"))["assets"][0]["probe"]


def test_every_search_failing_is_failed_not_none(tmp_path, monkeypatch):
    p = probe_with(tmp_path, monkeypatch, failing)
    assert p["status"] == "failed"
    assert all(x["via"] == "api" and "getaddrinfo" in x["error"] for x in p["searched"])


def test_one_working_search_is_a_real_result(tmp_path, monkeypatch):
    calls = []
    def half(q, o, n):
        calls.append(q)
        if len(calls) == 1:
            raise OSError("timeout")
        return {"total": 3, "candidates": []}
    p = probe_with(tmp_path, monkeypatch, half)
    assert p["status"] == "none" and "error" in p["searched"][0] and "error" not in p["searched"][1]


def probed(route, status, searched, asset="Full frame", media="video", note=None):
    a = {"id": "A01", "shot": "SH01", "asset": asset, "route": route,
         "probe": {"status": status, "searched": searched, "top": [], **({"note": note} if note else {})}}
    if route in validate.STOCK:
        a["search"] = {"media": media}
    return {"assets": [a]}


API_OK = {"source": "pixabay", "query": "train", "total": 40, "kept": 0, "via": "api"}
API_ERR = {"source": "pixabay", "query": "train", "total": 0, "kept": 0, "via": "api", "error": "getaddrinfo failed"}
OLD_API = {"source": "pixabay", "query": "train", "total": 40, "kept": 0}           # probes before 12 Dec have no via
PEXELS = {"source": "pexels", "query": "mumbai train", "total": 30, "kept": 0, "via": "browser"}
WEB = {"source": "web-search:pexels-domain", "query": "mumbai train", "total": 1, "kept": 0, "via": "web-search"}


@pytest.mark.parametrize("plan, expect", [
    (probed("fully AI", "failed", [API_ERR, PEXELS]), "API searches did not run"),
    (probed("fully AI", "none", [API_OK]), "no browser search"),
    (probed("fully AI", "none", [OLD_API, WEB]), "no browser search"),          # boat-2026-12-08 A01: web search is not the site
    (probed("made in edit", "none", [WEB], asset="Music (original)"), "no browser search"),
    (probed("made in edit", "weak", [API_ERR, PEXELS], asset="Sound design / ambient"), "API searches did not run"),
])
def test_leaving_stock_needs_real_searches(plan, expect):
    errs, _ = validate.probe_status(plan, ".")
    assert len(errs) == 1 and expect in errs[0] and "keep the stock route" in errs[0]


@pytest.mark.parametrize("plan", [
    probed("fully AI", "none", [API_OK, PEXELS]),
    probed("fully AI", "none", [OLD_API, PEXELS]),
    probed("made in edit", "none", [{**PEXELS, "source": "mixkit"}], asset="Music (original)"),  # music: no API source
])
def test_leaving_stock_after_real_searches_is_allowed(plan):
    assert validate.probe_status(plan, ".") == ([], [])


def test_failed_probe_on_stock_needs_a_gap_note():
    errs, _ = validate.probe_status(probed("stock as-is", "failed", [API_ERR]), ".")
    assert len(errs) == 1 and "every search failed" in errs[0]
    ok = probed("stock as-is", "failed", [API_ERR], note="GAP: no network at the probe; Part 2 searches again")
    assert validate.probe_status(ok, ".") == ([], [])


def test_plan_schema_takes_failed_status_via_and_error():
    s = json.loads((ROOT / "schemas/plan.schema.json").read_text(encoding="utf-8"))
    pr = s["properties"]["assets"]["items"]["properties"]["probe"]["properties"]
    assert "failed" in pr["status"]["enum"]
    item = pr["searched"]["items"]["properties"]
    assert set(item["via"]["enum"]) == {"api", "browser", "web-search"} and item["error"]["type"] == "string"


# ---- storyboard: Cinematic frames are film stills, not marker sketches (approved 12 Dec) ------------------------------

def test_cinematic_storyboard_uses_the_style_keywords():
    pre, neg = storyboard.style_prompt({"style": "cinematic"})
    assert "35mm film look" in pre and "marker" not in pre and "illustration" in neg


# ---- B4: kit file under the wrong id; "files downloaded" counted kit files --------------------------------------------

def test_kit_file_must_carry_its_own_id(run):  # noqa: F811
    brief = json.loads((run / "brief.json").read_text(encoding="utf-8"))
    (run / "kit/K04_logo.png").write_bytes((run / "kit/K01.png").read_bytes())
    brief["brand_kit"][0]["file"] = "kit/K04_logo.png"                    # boat-2026-12-08: K03 logo saved as K04_logo.png
    (run / "brief.json").write_text(json.dumps(brief))
    r = validate.Run(run)
    assert any("K01: file kit/K04_logo.png belongs to another kit id" in e for e in validate.brief_errors(r.ok("brief"), r))
    brief["brand_kit"][0]["file"] = "kit/K01.png"                         # a supplied file named just by its id is fine
    (run / "brief.json").write_text(json.dumps(brief))
    r = validate.Run(run)
    assert not any("kit id" in e for e in validate.brief_errors(r.ok("brief"), r))


def test_sources_header_counts_downloads_and_kit_files_apart(run):  # noqa: F811
    do_part2(run)
    head = (run / "sources.md").read_text(encoding="utf-8").splitlines()[2]
    assert "2 files downloaded and 1 brand kit files recorded" in head


# ---- Antigravity CLI support (approved 12 Dec): MCP config + team files --------------------------------------------

AGY_TOOLS = {"read_file", "edit_file", "write_file", "run_command", "send_message"}


def front(path):
    import re
    fm = re.match(r"(?s)\A---\n(.*?)\n---\n", path.read_text(encoding="utf-8"))[1]
    return dict(line.split(": ", 1) for line in fm.splitlines())


def test_antigravity_team_files_match_the_roles():
    agy = sorted((ROOT / "setup/antigravity/agents").glob("*.md"))
    assert [f.name for f in agy] == sorted(f.name for f in (ROOT / "setup/claude-code/agents").glob("*.md"))
    for f in agy:
        fm = front(f)
        assert fm["name"] == f.stem and fm["description"] and fm["mainAgent"] == "false" and fm["subagent"] == "true"
        assert fm["model"] in ("pro", "flash")
        assert set(fm["tools"].strip("[]").split(", ")) <= AGY_TOOLS     # a misspelled tool name can hang the worker


def test_model_profile_sets_antigravity_tiers(tmp_path, monkeypatch):
    import shutil, model_profile
    folder = tmp_path / "agy"
    shutil.copytree(ROOT / "setup/antigravity/agents", folder)
    monkeypatch.setattr(model_profile, "FOLDERS", {"antigravity": [folder]})
    monkeypatch.setattr(model_profile, "ROOT", tmp_path)                 # changed files are printed relative to ROOT
    assert model_profile.main(["B"]) == 0
    assert {front(f)["model"] for f in folder.glob("*.md")} == {"pro"}
    assert model_profile.main(["A"]) == 0
    assert front(folder / "sourcer.md")["model"] == "flash" and front(folder / "copywriter.md")["model"] == "pro"


def test_antigravity_mcp_config_is_written_in_its_format():
    text = setup_check.mcp_config(ROOT / "setup/claude-code/mcp.json", r"S:\ContentForge", True)
    servers = json.loads(text)["mcpServers"]
    assert {"pixabay", "freesound", "pexels", "browser1", "browser4"} <= set(servers)
    assert servers["browser1"]["command"] == "cmd" and servers["pixabay"]["command"].startswith("S:\\ContentForge")
    src = (ROOT / "tools/setup_check.py").read_text(encoding="utf-8")
    assert '".agents/mcp_config.json", "Antigravity CLI"' in src
