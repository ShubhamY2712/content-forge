"""Rights check (Part 2, Rights & scoring): licence gate and automatic rejects for every candidate, before scoring;
and the usage log that stops one clip going to two competing clients.

  python tools/rights.py check <run>        every candidate in sources/candidates/*.json -> rights.json
  python tools/rights.py log-usage <run>    after Approval 2: add each pick and backup to <FORGE_DATA_DIR>/usage_log.csv
  python tools/rights.py clashes <run>      list candidates already used by another client in the same category

Rules (knowledge/licences.md): Group C, ads_ok false or an unknown licence -> reject; video/photo short side under
1080 px -> reject (unknown size -> flag for the Sourcer); shorter than the brief's min_duration_s -> reject; an avoid
word in the title or tags -> reject (a competitor's name -> flag: the frames decide); a clash in the usage log -> reject. Rejects found on the
frames (watermark, competitor product, endorsement face, burned-in text, poor quality) are written by
`score.py judge` and kept when this check runs again.
"""
import csv, json, os, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_SIDE = 1080
GROUPS = {"A", "B", "kit"}
KNOWN_A = {"Pixabay Content License", "Pexels License"}
USAGE_FIELDS = ["page_url", "client", "category", "run", "asset", "date", "key"]  # key = source:id (Mixkit music shares one page)


def data_dir():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    return Path(os.environ.get("FORGE_DATA_DIR") or ROOT / "data")


def usage_path():
    return data_dir() / "usage_log.csv"


def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def write_json(p, data):
    Path(p).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def client_of(run):
    """(client, category, competitor names) from brief.json and the Content Radar run."""
    brief, state = read_json(run / "brief.json"), read_json(run / "state.json")
    radar = Path(state.get("radar_run", ""))
    rb = read_json(radar / "brief.json") if (radar / "brief.json").exists() else {}
    comp = read_json(radar / "competitors.json") if (radar / "competitors.json").exists() else {}
    category = rb.get("product_type") or brief.get("category") or brief["product"]
    return brief["brand"], category.lower(), sorted({c["name"].lower() for c in comp.get("competitors", [])})


def credit_line(c):
    lic = c["licence"]
    return f"\"{c.get('title') or c['source_id']}\" by {c.get('creator') or 'unknown'} ({c['source']}), {lic['name']}, {lic.get('url', '')}".strip(", ")


def read_usage(path=None):
    p = Path(path or usage_path())
    if not p.exists():
        return []
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def same_item(c, r):
    """The same clip or track: by source:id when the row has one, else by page (rows logged before 15 Dec)."""
    return r["key"] == c.get("key") if r.get("key") else r["page_url"] == c["page_url"]


def clash(c, client, category, rows):
    """A row for the same item, another client, same category -> that row; else None."""
    for r in rows:
        if same_item(c, r) and r["client"].lower() != client.lower() and r["category"].lower() == category.lower():
            return r
    return None


def judge(c, search, client, category, competitors, rows):
    """(verdict, reasons, flags) for one candidate, before anyone looks at its frames."""
    reasons, flags, lic = [], [], dict(c.get("licence") or {})
    if not lic.get("group") and lic.get("name") in KNOWN_A:  # Pexels/Pixabay API candidates carried no group
        lic["group"] = "A"
    if lic.get("group") not in GROUPS or not lic.get("ads_ok"):
        reasons.append(f"licence: {lic.get('name', 'unknown')} (group {lic.get('group', '?')}) is not allowed in ads")
    media = c.get("media_type")
    if media in ("video", "photo"):
        w, h = c.get("width"), c.get("height")
        if w and h:
            if min(w, h) < MIN_SIDE:
                reasons.append(f"low resolution: {w}x{h} (short side under {MIN_SIDE} px)")
        else:
            flags.append("size unknown: read it on the page")
    need = search.get("min_duration_s")
    if media == "video" and need and c.get("duration_s") is not None and c["duration_s"] < need:
        reasons.append(f"too short: {c['duration_s']:g} s (needs {need:g} s)")
    text = " ".join([c.get("title") or ""] + list(c.get("tags") or [])).lower()
    # a Sourcer's note "no watermark" / "without watermark" says the word is absent: not an avoid hit
    text = re.sub(r"\b(?:no|not|without|non|zero)[ -]+(?:visible[ -]+)?(\w+)", "", text)
    hit = next((w for w in search.get("avoid", []) if re.search(rf"\b{re.escape(w.lower())}\b", text)), None)
    if hit:
        reasons.append(f"avoid word in title/tags: {hit}")
    comp = next((w for w in competitors if re.search(rf"\b{re.escape(w)}\b", text)), None)
    if comp and media in ("video", "photo"):
        flags.append(f"competitor name '{comp}' in title/tags: check the frames for its logo or product")
    hit = clash(c, client, category, rows)
    if hit:
        reasons.append(f"clash: used for {hit['client']} ({hit['category']}) on {hit['date']}")
    if lic.get("group") == "B":
        flags.append("Group B: credit line must show wherever the ad runs")
    return ("reject" if reasons else "pass"), reasons, flags


def check(run):
    run = Path(run)
    plan = read_json(run / "plan.json")
    brief = read_json(run / "brief.json")
    client, category, competitors = client_of(run)
    rows = read_usage()
    old = read_json(run / "rights.json") if (run / "rights.json").exists() else {"assets": {}}
    out = {"client": client, "category": category, "competitors": competitors,
           "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "assets": {}}
    kit = {k["id"]: k for k in brief["brand_kit"]}
    n_pass = n_rej = 0
    for a in plan["assets"]:
        if a["route"] == "brand kit" and a.get("kit_ref"):
            k = kit[a["kit_ref"]]
            test = k["status"].startswith("test only")
            out["assets"][a["id"]] = {f"kit:{kid}": {
                "verdict": "pass", "reasons": [], "flags": ["test only, needs brand approval"] if test else [], "group": "kit",
                "licence": {"name": "Brand kit", "url": kk["source_url"], "ads_ok": True, "credit": "none", "group": "kit",
                            "limits": kk["status"]},
                "credit_line": "Brand material: test only, needs brand approval" if test else ""}
                for kid, kk in kit.items() if kid == a["kit_ref"] or (kk.get("file") and kk["type"] == k["type"])}
            continue
        p = run / "sources" / "candidates" / f"{a['id']}.json"
        if not p.exists():
            continue
        items = {}
        for c in read_json(p)["candidates"]:
            if not c["licence"].get("group") and c["licence"].get("name") in KNOWN_A:
                c["licence"] = {**c["licence"], "group": "A"}
            verdict, reasons, flags = judge(c, a["search"], client, category, competitors, rows)
            prev = old["assets"].get(a["id"], {}).get(c["key"], {})
            frame = [r for r in prev.get("reasons", []) if r.startswith("frame:")]
            if frame:
                verdict, reasons = "reject", reasons + frame
            items[c["key"]] = {"verdict": verdict, "reasons": reasons, "flags": flags, "group": c["licence"].get("group"),
                               "licence": c["licence"], "credit_line": credit_line(c) if c["licence"].get("group") == "B" else ""}
            n_pass += verdict == "pass"
            n_rej += verdict == "reject"
        out["assets"][a["id"]] = items
    write_json(run / "rights.json", out)
    print(f"OK     rights.json: {n_pass} pass, {n_rej} rejected; client {client}, category {category}, "
          f"{len(competitors)} competitors, {len(rows)} usage-log rows")
    for aid, items in out["assets"].items():
        ok = sum(v["verdict"] == "pass" for v in items.values())
        if not ok:
            print(f"WARN   {aid}: no candidate passed the rights check")
    return 0


def log_usage(run):
    run = Path(run)
    src, state = read_json(run / "sources.json"), read_json(run / "state.json")
    client, category, _ = client_of(run)
    rows, path = read_usage(), usage_path()
    have = {(r.get("key") or r["page_url"], r["client"], r["run"], r["asset"]) for r in rows}
    new = []
    for aid, s in src["assets"].items():
        for role in ("pick", "backup"):
            e = s.get(role)
            if not e or e["source"] == "kit":
                continue
            row = {"page_url": e["page_url"], "client": client, "category": category, "run": state["run"], "asset": aid,
                   "date": time.strftime("%Y-%m-%d"), "key": e["key"]}
            if (e["key"], client, row["run"], aid) not in have:
                new.append(row)
                have.add((e["key"], client, row["run"], aid))
    path.parent.mkdir(parents=True, exist_ok=True)
    header = path.read_text(encoding="utf-8").splitlines()[:1] if path.exists() else []
    if header and "key" not in header[0].split(","):  # a log from before the key column: rewrite with the new header
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=USAGE_FIELDS, restval="")
            w.writeheader()
            w.writerows(rows)
    first = not path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=USAGE_FIELDS)
        if first:
            w.writeheader()
        w.writerows(new)
    print(f"OK     usage log: {len(new)} row(s) added -> {path}")
    return 0


def clashes(run):
    run = Path(run)
    client, category, _ = client_of(run)
    rows, n = read_usage(), 0
    for p in sorted((run / "sources" / "candidates").glob("*.json")):
        for c in read_json(p)["candidates"]:
            hit = clash(c, client, category, rows)
            if hit:
                n += 1
                print(f"CLASH  {p.stem} {c['key']}: used for {hit['client']} on {hit['date']}")
    print(f"OK     {n} clash(es)")
    return 0


if __name__ == "__main__":
    cmds = {"check": check, "log-usage": log_usage, "clashes": clashes}
    if len(sys.argv) != 3 or sys.argv[1] not in cmds:
        print(__doc__); sys.exit(1)
    sys.exit(cmds[sys.argv[1]](sys.argv[2]))
