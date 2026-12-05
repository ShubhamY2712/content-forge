"""Check the brand kit in brief.json: every file opens, logos have a transparent background, product images are big
enough for a 1080 px frame, and the brand colours in the brief match colours measured from the logo.

  python tools/kit_check.py <run folder>

Prints OK / WARN / ERROR per kit item and writes kit/kit_check.json (the measured colours included).
WARN = usable, but Part 3 will need work (a cut-out, an upscale) or the brief should change; ERROR = cannot be used.
Exit 1 on any ERROR.
"""
import json, sys
from pathlib import Path

import numpy as np
from PIL import Image

MIN_SIDE = 1000          # px, shortest side of a product image for a 1080 px wide frame
COLOUR_DIST = 60         # RGB distance under which a brief colour counts as found in the logo
IMAGE_TYPES = {"logo", "packshot", "product image"}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def main_colours(img, n=4):
    """Most used colours of the visible pixels, ignoring transparency and near-white or near-black background."""
    rgba = img.convert("RGBA")
    rgba.thumbnail((200, 200))
    a = np.asarray(rgba).reshape(-1, 4)
    rgb = a[:, :3]
    keep = (a[:, 3] > 128) & ~(rgb > 240).all(axis=1) & ~(rgb < 15).all(axis=1)
    px = rgb[keep]
    if not len(px):
        return []
    small = Image.fromarray(px.reshape(1, -1, 3).astype("uint8"), "RGB")
    pal = small.quantize(colors=n)
    counts = sorted(pal.getcolors(), reverse=True)
    palette = pal.getpalette()
    return [("#%02X%02X%02X" % tuple(palette[i * 3:i * 3 + 3]), round(c / len(px), 2)) for c, i in counts if c / len(px) >= 0.05]


def check(run):
    run = Path(run)
    brief = json.loads((run / "brief.json").read_text(encoding="utf-8"))
    out, measured, bad = [], [], 0
    for k in brief["brand_kit"]:
        res = {"id": k["id"], "type": k["type"], "status": "OK", "notes": []}
        if k["type"] in IMAGE_TYPES:
            f = run / k.get("file", "")
            if not k.get("file") or not f.is_file():
                res["status"], res["notes"] = "ERROR", ["file missing"]
            elif f.suffix.lower() == ".svg":
                res["status"] = "WARN"
                res["notes"].append("SVG: cannot be measured here; keep it for the edit and save a PNG copy as another kit item")
            else:
                try:
                    img = Image.open(f)
                    img.load()
                except OSError as e:
                    res["status"], res["notes"] = "ERROR", [f"not a readable image ({e})"]
                else:
                    res["size_px"] = list(img.size)
                    alpha = img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info
                    has_clear = alpha and img.convert("RGBA").getextrema()[3][0] < 128
                    if k["type"] == "logo":
                        if not has_clear:
                            res["status"] = "WARN"
                            res["notes"].append("no transparent background: needs a clean cut-out before it goes over footage")
                        measured += main_colours(img)
                    elif min(img.size) < MIN_SIDE:
                        res["status"] = "WARN"
                        res["notes"].append(f"shortest side {min(img.size)} px (under {MIN_SIDE}): needs an upscale or a bigger image")
        elif k["type"] == "product footage":
            if not (run / k.get("file", "")).is_file():
                res["status"], res["notes"] = "ERROR", ["file missing"]
        out.append(res)
    for k, res in zip(brief["brand_kit"], out):
        if k["type"] == "colour" and k.get("value"):
            try:
                want = hex_rgb(k["value"])
            except ValueError:
                res["status"], res["notes"] = "ERROR", [f"not a hex colour: {k['value']}"]
                continue
            if measured and min(dist(want, hex_rgb(h)) for h, _ in measured) > COLOUR_DIST:
                res["status"] = "WARN"
                res["notes"].append(f"{k['value']} not found in the logo (logo colours: {', '.join(h for h, _ in measured)})")
    (run / "kit").mkdir(exist_ok=True)
    (run / "kit" / "kit_check.json").write_text(json.dumps({"items": out, "logo_colours": measured}, indent=1), encoding="utf-8")
    for res in out:
        print(f"{res['status']:7}{res['id']} {res['type']}" + (f": {'; '.join(res['notes'])}" if res["notes"] else ""))
        bad += res["status"] == "ERROR"
    if measured:
        print("logo colours: " + ", ".join(f"{h} ({int(s * 100)}%)" for h, s in measured))
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    sys.exit(check(sys.argv[1]))
