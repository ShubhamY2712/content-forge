"""Free the space a finished run takes, after Approval 3 and only on the user's yes.

  python tools/cleanup.py <run>          list what would go and the space it frees (deletes nothing)
  python tools/cleanup.py <run> --yes    delete it (after the user said yes to exactly that list)

Goes: downloaded originals, treated and generated files, sound stems, the HyperFrames projects and the working renders.
Stays: delivery/ (final videos, report, viewer, credits, costs), every record and recipe (plan, sources, edit, rights,
qc and the rest), the licence snapshots, the kit, the logs and reports: anything not in WORKING.
Refused: before Approval 3, or while delivery/ is missing a final video or its copy differs from the render.
"""
import hashlib, json, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hf  # noqa: E402

WORKING = {  # folder in the run: what it holds
    "assets/originals": "downloaded originals",
    "assets/treated": "treated files",
    "assets/generated": "AI tries and stills",
    "audio": "voice, music and sound stems",
    "compose": "HyperFrames project of the master",
    "compose_variants": "HyperFrames projects of the variants",
    "renders": "working renders (the finals are in delivery/)",
}
PACK = ("credits.txt", "cost_time.csv", "report_produce.html", "viewer.html")


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else None


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def problems(run):
    """Why this run may not be cleaned."""
    if (jload(run / "state.json") or {}).get("status") != "approved_3":
        return ["Approval 3 is not given yet (state.json)"]
    out = [f"delivery/{f} is missing" for f in PACK if not (run / "delivery" / f).exists()]
    renders = (jload(run / "qc/qc.json") or {}).get("renders", [])
    if not renders:
        out.append("qc/qc.json lists no final render")
    for r in renders:
        final, render = run / "delivery" / Path(r["file"]).name, run / r["file"]
        if not final.exists():
            out.append(f"delivery/{final.name} is missing: run tools/render_delivery.py first")
        elif render.exists() and sha256(final) != sha256(render):
            out.append(f"delivery/{final.name} is not the approved render: run tools/render_delivery.py first")
    return out


def listing(run):
    """[(folder, what it is, files, bytes)] of what is there to delete."""
    out = []
    for rel, what in WORKING.items():
        d = run / rel
        if d.is_symlink():  # never follow a link out of the run
            sys.exit(f"ERROR  {rel} is a link, not a folder of this run: remove it by hand")
        if d.is_dir():
            files = [f for f in d.rglob("*") if f.is_file()]
            out.append((rel, what, len(files), sum(f.stat().st_size for f in files)))
    return out


def main(run, yes=False):
    run = Path(run)
    bad = problems(run)
    if bad:
        sys.exit("ERROR  cleanup refused: " + "\n       ".join(bad))
    items = listing(run)
    total = sum(b for *_, b in items)
    for rel, what, n, size in items:
        print(f"{'DELETE' if yes else 'would go'}  {rel}/  {what}: {n} files, {size / 1e6:.1f} MB")
    if not yes:
        print(f"frees {total / 1e6:.1f} MB; nothing deleted. Stays: delivery/, all records, recipes, licences, kit, logs.")
        return total
    for rel, *_ in items:
        hf.clear(run / rel)
    rec = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "freed_bytes": total,
           "removed": [{"folder": rel, "files": n, "bytes": size} for rel, _, n, size in items]}
    (run / "cleanup.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(f"freed {total / 1e6:.1f} MB; recorded in cleanup.json")
    return total


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0].startswith("-") or set(a[1:]) - {"--yes"}:
        print(__doc__); sys.exit(1)
    main(a[0], yes="--yes" in a[1:])
