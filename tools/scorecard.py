"""Scorecard for finished Part 1 runs: one row per run, so a skill change can be compared with earlier runs.

  python tools/scorecard.py <run folder> [<run folder> ...] [--save]

Columns: validate result, Creative Director scores and average, shots, assets, stock assets and how many probed
likely / weak / none, rewrites after the probe, facts, seconds by route (brand kit / stock / made in edit / AI).
--save appends the rows to evaluation/results.csv with today's date and the skill versions from skills/registry.json.
"""
import contextlib, csv, io, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import validate  # noqa: E402
from render_plan import bucket  # noqa: E402

FIELDS = ["date", "run", "validate", "hook", "story", "truth", "sourceability", "craft", "brand_fit", "average",
          "shots", "assets", "stock", "likely", "weak", "none", "rewrites", "facts",
          "s_brand_kit", "s_stock", "s_made_in_edit", "s_AI", "skills"]


def row(run):
    run = Path(run)
    with contextlib.redirect_stdout(io.StringIO()):
        ok = validate.main(run) == 0
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    assets = {a["id"]: a for a in plan["assets"]}
    sc = (plan.get("review") or {}).get("scores", {})
    stock = [a for a in plan["assets"] if a["route"] in {"stock as-is", "stock edited", "stock + real pack"}]
    status = [(a.get("probe") or {}).get("status") for a in stock]
    secs = {"brand kit": 0, "stock": 0, "made in edit": 0, "AI": 0}
    for s in plan["shots"]:
        secs[bucket(assets[s["main_asset"]]["route"])] += s["end_s"] - s["start_s"]
    reg = json.loads((ROOT / "skills" / "registry.json").read_text(encoding="utf-8"))
    return {"date": time.strftime("%Y-%m-%d"), "run": run.name, "validate": "OK" if ok else "ERROR", **sc,
            "average": round(sum(sc.values()) / len(sc), 2) if sc else "", "shots": len(plan["shots"]),
            "assets": len(plan["assets"]), "stock": len(stock), "likely": status.count("likely"),
            "weak": status.count("weak"), "none": status.count("none"), "rewrites": len(plan.get("rewrites", [])),
            "facts": len(plan["facts"]), **{f"s_{k.replace(' ', '_')}": round(v, 1) for k, v in secs.items()},
            "skills": " ".join(f"{s['name']}@{s['version']}" for s in reg["skills"])}


def main(args):
    save = "--save" in args
    runs = [a for a in args if a != "--save"]
    if not runs:
        print(__doc__); return 1
    rows = [row(r) for r in runs]
    show = [f for f in FIELDS if f not in ("date", "skills")]
    print(" | ".join(show))
    for r in rows:
        print(" | ".join(str(r.get(f, "")) for f in show))
    if save:
        out = ROOT / "evaluation" / "results.csv"
        new = not out.exists()
        with out.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerows(rows)
        print(f"saved to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
