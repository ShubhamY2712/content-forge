"""Part 3 step 10: the team, its files for every host, and the worked example through Approval 3."""
import hashlib, json, os, re, shutil, sys, time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import audio, compose, fill, render_delivery, treat, validate, variants  # noqa: E402
from test_example import test_example_part2_validates as part2_example  # noqa: E402

EX = ROOT / "knowledge" / "examples" / "run-part3"
ROLES = sorted(p.stem for p in (ROOT / "agents").glob("*.md"))
WORKERS = [r for r in ROLES if r != "executive-producer"]
PART3 = {"post-production-supervisor", "treatment-artist", "editor-sound"}
HOSTS = {"setup/claude-code/agents": "md", ".opencode/agents": "md", "setup/codex/agents": "toml", "setup/antigravity/agents": "md"}
SKILLS = json.loads((ROOT / "skills/registry.json").read_text(encoding="utf-8"))
STYLES = {s["id"]: s for s in json.loads((ROOT / "knowledge/styles.json").read_text(encoding="utf-8"))["styles"]}


def rj(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


# ---- the team -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("role", ROLES)
def test_every_role_file_names_its_skills_and_carries_the_code_rule(role):
    text = read(f"agents/{role}.md")
    skills = SKILLS["skills"] if isinstance(SKILLS, dict) else SKILLS
    for s in skills:
        if s["used_by"] == role:
            assert f"`{s['name']}`" in text, s["name"]
    assert "Karpathy guidelines" in text


@pytest.mark.parametrize("folder", HOSTS)
def test_every_host_has_every_worker(folder):
    for role in WORKERS:
        f = ROOT / folder / f"{role}.{HOSTS[folder]}"
        assert f.exists(), f
        text = f.read_text(encoding="utf-8")
        assert f"agents/{role}.md" in text and "Karpathy guidelines" in text and "Never ask the user" in text


def test_codex_starts_every_role_and_profiles_cover_all():
    import tomllib
    cfg = tomllib.loads(read("setup/codex/config.toml"))
    assert set(cfg["agents"]) == set(WORKERS)
    for role, a in cfg["agents"].items():
        assert a["config_file"] == f"./agents/{role}.toml"
        assert tomllib.loads(read(f"setup/codex/agents/{role}.toml"))["model"]
    prof = rj(ROOT / "setup/profiles.json")
    assert all(set(p) == set(ROLES) and set(p.values()) <= set(prof["tiers"]) for p in prof["profiles"].values())


def test_registry_and_main_docs_cover_part_3():
    skills = SKILLS["skills"] if isinstance(SKILLS, dict) else SKILLS
    assert {s["order"]: s["used_by"] for s in skills if s["part"] == 3} == {
        12: "treatment-artist", 13: "treatment-artist", 14: "editor-sound", 15: "editor-sound", 16: "editor-sound", 17: "post-production-supervisor"}
    version = read("VERSION").strip()
    agents, readme = read("AGENTS.md"), read("README.md")
    assert f"Version **{version}**" in agents and f"Version {version}" in readme and f"## [{version}]" in read("CHANGELOG.md")
    for s in skills:
        assert s["part"] != 3 or s["name"] in agents, s["name"]
    assert "Approval 3" in readme and "Approval 3" in read("agents/executive-producer.md")
    assert "Post-production Supervisor" in agents and "(Produce) is planned" not in agents
    for link in re.findall(r"\]\((docs/[^)]+)\)", readme) + ["docs/Content_Forge_Run_Flow.html"]:
        assert (ROOT / link).exists(), link


# ---- styles held back ---------------------------------------------------------------------------------------------------

def test_the_3d_look_is_held_and_the_anime_looks_are_experimental():
    assert {i: s["status"] for i, s in STYLES.items()} == {
        "cinematic": "ready", "anime-handdrawn": "experimental", "anime-painterly": "experimental", "3d-family-film": "held"}


def test_a_held_style_converts_no_clip():
    a = {"id": "A05", "route": "stock + stylise"}
    assert "held back" in fill.check_asset("A05", {"clip": "A05", "style": "3d-family-film", "fit": "convertible"}, a, {})
    assert not fill.check_asset("A05", {"clip": "A05", "style": "anime-handdrawn", "fit": "convertible"}, a, {})


def test_validate_warns_about_a_held_style(tmp_path, capsys):
    run = tmp_path / "run"
    shutil.copytree(ROOT / "knowledge/examples/run", run)
    st = rj(run / "state.json")
    st["settings"]["style"] = "3d-family-film"
    (run / "state.json").write_text(json.dumps(st), encoding="utf-8")
    validate.main(run)
    assert "WARN    style 3D animated family-film look is held back" in capsys.readouterr().out


# ---- the worked example -------------------------------------------------------------------------------------------------

@pytest.fixture
def example(tmp_path, capsys):
    """run/ + run-part2/ + run-part3/. Media is not shipped: stand-in files are written here and their hashes put in."""
    part2_example(tmp_path, capsys)
    run = tmp_path / "run"
    sources = (run / "sources.json").read_bytes()
    shutil.copytree(EX, run, dirs_exist_ok=True)
    assert (run / "sources.json").read_bytes() == sources  # Part 3 never changes Part 2's record
    st = rj(run / "state.json")
    st["radar_run"] = str(tmp_path / "radar-run")
    (run / "state.json").write_text(json.dumps(st), encoding="utf-8")

    def stand_in(rel):
        f = run / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(rel.encode())
        return hashlib.sha256(rel.encode()).hexdigest()
    src = rj(run / "sources.json")["assets"]
    for name in ("treat.json", "treat_1x1.json", "treat_16x9.json"):
        t = rj(run / name)
        for i in t["items"]:
            i["sha256_out"], i["sha256_in"] = stand_in(i["out"]), src[i["asset"]][i["use"]]["sha256"]
            if i.get("pack"):
                i["pack"]["sha256_out"] = stand_in(i["pack"]["out"])
        (run / name).write_text(json.dumps(t), encoding="utf-8")
    a = rj(run / "audio.json")
    for s in [a["voice"], a["mix"], *a["sfx"]]:
        s["sha256"] = stand_in(s["file"])
    (run / "audio.json").write_text(json.dumps(a), encoding="utf-8")
    now = time.time()
    order = [["treat.json", "audio.json", "edit_recipe.json"], ["edit.json"], ["variants.json", *(f"edit_{i['tag']}.json" for i in rj(run / "variants.json")["items"])]]
    stand_in("compose/index.html")
    for s in rj(run / "edit.json")["shots"]:
        stand_in(f"compose/compositions/{s['id']}.html")
    renders = [r["file"] for r in rj(run / "qc/qc.json")["renders"]]
    for f in renders:
        stand_in(f)
    order += [renders, ["qc/qc.json"], ["delivery/credits.txt", "delivery/viewer.html", "delivery/report_produce.html"]]
    for f in ("cost_time.csv", "change_requests.csv", "contact_sheet.jpg", "viewer.html", "report_produce.html", "credits.txt"):
        if not (run / "delivery" / f).exists():
            stand_in(f"delivery/{f}")
    for k, group in enumerate(order):
        for f in group:
            os.utime(run / f, (now - 60 + k * 5,) * 2)
    capsys.readouterr()
    return run


def test_the_example_reaches_approval_3(example, capsys):
    assert validate.main(example) == 0, capsys.readouterr().out
    out = capsys.readouterr().out
    assert "resume from: done (Approval 3)" in out and "ERROR" not in out and "MISSING" not in out


def test_every_example_file_fits_its_schema(example):
    for f in [example / "treat.json", example / "audio.json", *example.glob("treat_[0-9]*.json"), *(p for p in example.glob("edit*.json") if "recipe" not in p.name)]:
        assert validate.schema_errors(rj(f), f.stem.split("_")[0]) == [], f.name


def test_the_example_recipes_still_build_the_shipped_cut(example, monkeypatch):
    """The recipes are what a reader copies: compose must turn them into the same cut lists as shipped."""
    shipped = {p.name: rj(p) for p in EX.glob("edit*.json") if "recipe" not in p.name}
    same = lambda e: [(s["id"], s["start"], s["end"], s["layers"]) for s in e["shots"]]  # noqa: E731
    assert same(compose.build(example)) == same(shipped["edit.json"])
    plan, sound, words = rj(example / "plan.json"), rj(example / "audio.json"), rj(example / "words.json")
    master = rj(example / "treat.json")["items"]
    for size in ("1:1", "16:9"):
        tag = size.replace(":", "x")
        over = rj(example / "variants_recipe.json")["sizes"][size]
        recipe = variants.relayout(rj(example / "edit_recipe.json"), "9:16", size, {k: v for k, v in over.items() if k != "treat"})
        cropped = {i["asset"]: i for i in rj(example / f"treat_{tag}.json")["items"]}  # kit files are the master's
        e = compose.build(example, {"tag": f"{tag}_20s", "size": size, "plan": plan, "treat": {"size": size, "items": [cropped.get(i["asset"], i) for i in master]},
                                    "audio": sound, "words": words, "recipe": recipe})
        assert same(e) == same(shipped[f"edit_{tag}_20s.json"])


def test_the_example_shows_the_real_pack_and_names_its_stand_ins(example):
    a08 = next(i for i in rj(example / "treat.json")["items"] if i["asset"] == "A08")
    assert a08["pack"]["kit_ref"] == "K03"
    credits = render_delivery.credits(example, rj(example / "plan.json"), rj(example / "treat.json"), rj(example / "audio.json"), {})
    assert "A08  Brand material" in credits and "synthetic voice" in credits
    readme = read("knowledge/examples/README.md")
    assert "run-part3/" in readme and "stand-in" in readme


# ---- long jobs and old runs in an agent ---------------------------------------------------------------------------------

def test_claude_code_lets_an_ai_fill_finish():
    """A Wan try takes about 22 minutes; Claude Code stops a command at 10 unless the ceiling is raised, and uses PowerShell on Windows."""
    s = rj(ROOT / "setup/claude-code/settings.json")
    assert int(s["env"]["BASH_MAX_TIMEOUT_MS"]) >= 3_600_000 and s["env"]["HYPERFRAMES_NO_TELEMETRY"] == "1"
    allow = s["permissions"]["allow"]
    assert "PowerShell({PY} tools/*)" in allow and 'PowerShell(& "{PY}" tools/*)' in allow


def test_run_control_waits_for_long_jobs_and_takes_an_approved_run_on():
    text = read("skills/run-control/SKILL.md")
    assert "Long jobs" in text and "approved_2" in text.split("## 9. Resume")[1]
