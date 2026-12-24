"""Render every HyperFrames template once, on made-up content, to see and check them together (launcher 20).

  python tools/template_gallery.py <out folder> [--render]

Builds <out>/gallery/ (one 2 s scene per template, 9:16), runs hyperframes check, and with --render writes
<out>/template_gallery.mp4. Sample pictures and the clip are drawn here: no brand material is used.
"""
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose, hf  # noqa: E402

W, H, DUR = 1080, 1920, 2.0
BRAND = {"accent": "#E91C24", "ink": "#FFFFFF", "ground": "#1A2024", "font": "Montserrat"}


def samples(assets):
    from PIL import Image, ImageDraw
    assets.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={W}x{H}:r=30:d={DUR}", "-pix_fmt", "yuv420p",
                    str(assets / "clip.mp4")], check=True)
    plate = Image.new("RGB", (W, H), (34, 52, 70))
    d = ImageDraw.Draw(plate)
    for i in range(0, H, 60):
        d.rectangle([0, i, W, i + 30], fill=(40, 62, 84))
    plate.save(assets / "plate.jpg")
    matte = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(matte).ellipse([290, 470, 790, 1700], fill=(200, 160, 130, 255))
    matte.save(assets / "matte.png")
    pack = Image.new("RGBA", (600, 600), (0, 0, 0, 0))
    ImageDraw.Draw(pack).rounded_rectangle([90, 160, 510, 520], 70, fill=(22, 24, 28, 255))
    pack.save(assets / "pack.png")
    screen = Image.new("RGB", (400, 860), (245, 245, 245))
    ImageDraw.Draw(screen).rectangle([30, 120, 370, 420], fill=(233, 28, 36))
    screen.save(assets / "screen.png")


def cases():
    words = [{"t": t, "hl": t == "clear"} for t in "Calls stay clear".split()]
    rows, bar_w = compose.wave_rows(823, 200, DUR, 1.0, "gallery", BRAND["accent"])
    return [
        ("media", [0, 0, W, H], {"src": "assets/clip.mp4", "kind": "video", "v": {"push": 0.05}}),
        ("fill", [0, 0, W, H], {"v": {"kind": "radial", "from": "#1A2024", "to": "#0E1215"}}),
        ("glow", [190, 500, 700, 700], {"v": {"opacity": 0.7}}),
        ("kinetic-text", [65, 300, 823, 200], {"text": "Calls stay clear", "size": 72, "text_words": words, "v": {"style": "pill"}}),
        ("proof-card", [65, 300, 823, 380], {"v": {"claim": "India's #1 TWS Brand*", "stat": "32.3% market share", "source": "*Made-up source line"}}),
        ("chart", [65, 1000, 823, 200], {"rows": rows, "bar_w": bar_w, "bars": [], "v": {"kind": "wave"}}),
        ("camera-move", [140, 480, 675, 640], {"src": "assets/pack.png", "hits": [0.8]}),
        ("text-behind", [0, 0, W, H], {"text": "CLEAR", "size": 260, "v": {"plate": "assets/plate.jpg", "matte": "assets/matte.png"}}),
        ("ui-overlay", [140, 420, 800, 110], {"chars": list("best earbuds for calls"), "v": {"kind": "search"}}),
        ("device-mockup", [290, 420, 500, 1000], {"src": "assets/screen.png", "kind": "image"}),
    ]


def build(out):
    proj = Path(out) / "gallery"
    (proj / "compositions").mkdir(parents=True, exist_ok=True)
    samples(proj / "assets")
    hosts = []
    for i, (name, box, extra) in enumerate(cases()):
        sid = f"T{i + 1:02d}"
        ctx = {"id": f"{sid}-x", "x": box[0], "y": box[1], "w": box[2], "h": box[3], "z": 30, "start": 0.1, "dur": DUR - 0.1,
               "text": "", "v": {}, "words": [], "brand": BRAND, "src": "", "kind": "image", "fps": 30, **extra}
        st, mk, sc = compose.render_template(name, ctx)
        label = (f'<div id="{sid}-name" class="clip" data-start="0" data-duration="{DUR}" style="position:absolute; left:65px; top:1300px; '
                 f'font:700 40px Montserrat, sans-serif; color:#fff; z-index:99;">{name}</div>')
        (proj / "compositions" / f"{sid}.html").write_text(
            f'<template>\n<style>\n#root {{ position:absolute; inset:0; overflow:hidden; background:#26303a; }}\n{st}\n</style>\n'
            f'<div id="root" data-composition-id="{sid}" data-width="{W}" data-height="{H}">\n{mk}\n{label}\n</div>\n'
            f'<script>\nconst tl = gsap.timeline({{ paused: true }});\n{sc}\nwindow.__timelines["{sid}"] = tl;\n</script>\n</template>\n', encoding="utf-8")
        hosts.append(f'<div id="{sid}" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" data-start="{i * DUR}" '
                     f'data-duration="{DUR}" data-track-index="1" data-track-kind="graphics" data-width="{W}" data-height="{H}"></div>')
    total = DUR * len(hosts)
    (proj / "index.html").write_text(
        f'<!doctype html>\n<html lang="en"><head><meta charset="UTF-8" /><script src="{compose.GSAP}"></script>'
        f'<style>* {{ margin:0; padding:0; box-sizing:border-box; }} html, body {{ width:{W}px; height:{H}px; overflow:hidden; background:#000; }}'
        f' #root {{ width:100%; height:100%; position:relative; }}</style></head><body>\n'
        f'<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">\n'
        + "\n".join(hosts) + '\n</div>\n<script>const tl = gsap.timeline({ paused: true }); window.__timelines["main"] = tl;</script>\n</body></html>\n',
        encoding="utf-8")
    return proj


def main(out, do_render):
    proj = build(out)
    p = hf.run(["check", "--json"], cwd=proj, timeout=600)
    report = json.loads(p.stdout[p.stdout.index("{"):]) if "{" in p.stdout else {}
    lint = report.get("lint", {})
    print(f"check: ok={report.get('ok')} lint errors={lint.get('errorCount')} warnings={lint.get('warningCount')}")
    for sec in ("lint", "layout", "craft", "contrast"):
        for f in (report.get(sec) or {}).get("findings", []):
            if f.get("severity") == "error":
                print(f"  ERROR {sec}: {f.get('code')} {f.get('message', '')[:160]}")
    if do_render:
        mp4 = Path(out).resolve() / "template_gallery.mp4"
        r = hf.run(["render", "--fps", "30", "--quality", "draft", "--output", str(mp4)], cwd=proj, timeout=1800)
        print(r.stdout[-600:] if r.returncode == 0 else r.stderr[-1500:])
    return report


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    rep = main(sys.argv[1], "--render" in sys.argv)
    sys.exit(0 if (rep.get("lint") or {}).get("errorCount") == 0 else 1)
