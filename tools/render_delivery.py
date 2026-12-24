"""Part 3 delivery pack, after qc.py measure (and the Supervisor's review): what goes to the reviewer at Approval 3.

  python tools/render_delivery.py <run>

Writes delivery/: the renders, credits.txt (from the rights record of every file in the cut), cost_time.csv,
change_requests.csv, report_produce.html (Content Radar report style, opens offline) and viewer.html (the master
beside each shot's storyboard frame, a note box per shot that downloads change_requests.csv).
"""
import base64, csv, io, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from report_kit import kit  # noqa: E402
from render_report import SPLIT_COLORS, img, rj, sections, toc  # noqa: E402

CHECK_NAMES = {"duration": "Length", "fps": "Frame rate", "loudness": "Loudness", "true_peak": "True peak", "black_frames": "Black frames",
               "frozen": "Frozen picture", "safe_zone": "Text in safe zone", "pack_size": "Product size", "cta": "CTA time",
               "synthetic_tags": "AI tags", "split": "Seconds by source"}


def used_files(run, plan, treat, audio):
    """(asset, role, record) for every sourced file that is in the cut: treated visuals and the audio picks."""
    src = (rj(run / "sources.json") or {}).get("assets", {})
    out = []
    for i in treat.get("items", []):
        rec = (src.get(i["asset"]) or {}).get(i["use"])
        if rec:
            out.append((i["asset"], i["use"], rec))
    for part in ([audio["music"]] if audio.get("music") else []) + audio.get("sfx", []):
        rec = (src.get(part["asset"]) or {}).get(part.get("use", "pick"))
        if rec:
            out.append((part["asset"], part.get("use", "pick"), rec))
    return out


def voice_name(voice):
    name = {"indic-parler": "Indic Parler-TTS", "kokoro": "Kokoro"}.get(voice["engine"], voice["engine"])
    speaker = (voice.get("settings") or {}).get("speaker") or (voice.get("settings") or {}).get("voice")
    return f"{name}, speaker {speaker}" if speaker else name


def credits(run, plan, treat, audio, generated):
    rows = {}  # file key: [the assets that use it, its line]
    files = used_files(run, plan, treat, audio)
    for grp in ("B", "A", "kit"):
        for aid, role, r in files:
            if r.get("group") != grp:
                continue
            if r["key"] in rows:
                rows[r["key"]][0].append(aid)
                continue
            lic = r["licence"]["name"]
            who = f" by {r['creator']}" if r.get("creator") else ""
            line = r.get("credit_line") or f"{r['source'].title()} {r['key'].split(':', 1)[-1]}{who} ({lic})"
            rows[r["key"]] = [[aid], f"{line}  {r.get('page_url', '')}"]
    kit = {k["id"]: k for k in (rj(run / "brief.json") or {}).get("brand_kit", [])}
    for i in treat.get("items", []):
        if i.get("pack"):
            k = kit.get(i["pack"]["kit_ref"], {})
            rows.setdefault(f"kit:{i['pack']['kit_ref']}", [[], f"Brand material: {k.get('status', 'brand kit')}  {k.get('source_url', '')}"])[0].append(i["asset"])
    lines = [f"{', '.join(dict.fromkeys(ids))}  {line}".rstrip() for ids, line in rows.values()]
    for g in generated.get("items", []):
        lines.append(f"{g['asset']}  AI-generated with {g['model']} ({g.get('licence', '')}), seed {g.get('seed', '')}: synthetic")
    voice = audio.get("voice")
    if voice:
        lines.append(f"Voice-over  synthetic voice made with {voice_name(voice)}: say so where the platform asks about AI-generated audio at upload")
    head = ["Credits and rights record for the files in this video.",
            "Group B lines must be shown where the video is posted; group A and brand kit lines are kept for the record.", ""]
    return "\n".join(head + lines) + "\n"


def cost_time(run, plan, state, audio, generated):
    rows = [("step", "finished_at", "engine_or_model", "rupees")]
    for step, f, eng in (("treat-assets", "treat.json", "ffmpeg, OpenCV, rembg"),
                         ("voice-music", "audio.json", (audio.get("voice") or {}).get("engine", "")),
                         ("fill-gaps", "generated.json", ", ".join(sorted({g["model"] for g in generated.get("items", [])}))),
                         ("compose-render", "edit.json", "HyperFrames"),
                         ("final-review", "qc/qc.json", "ffmpeg, Supervisor")):
        d = rj(run / f)
        if d:
            cost = sum(g.get("cost_inr", 0) for g in generated.get("items", [])) if step == "fill-gaps" else 0
            rows.append((step, d.get("at", ""), eng, cost))
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()


def change_requests(qc):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["shot", "note", "owner"])
    for n in ((qc.get("review") or {}).get("notes") or []):
        w.writerow([n["shot"], n["note"], n.get("owner", "Executive Producer")])
    return buf.getvalue()


def viewer(run, plan, edit, video_name):
    sb = []
    for s in edit["shots"]:
        p = run / "storyboard" / f"{s['id']}.png"
        sb.append({"id": s["id"], "start": s["start"], "end": s["end"],
                   "beat": next((x.get("beat", "") for x in plan["shots"] if x["id"] == s["id"]), ""),
                   "img": kit.image_uri(p, max_w=540) if p.exists() else ""})
    data = json.dumps(sb)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Storyboard and cut</title>
<style>
body{{margin:0;background:#1b1d1f;color:#eee;font:15px/1.4 system-ui,sans-serif}}
.wrap{{display:grid;grid-template-columns:auto auto 1fr;gap:20px;padding:20px;align-items:start}}
video,.sb{{height:78vh;aspect-ratio:9/16;border-radius:10px;background:#000;object-fit:contain}}
.sb{{display:flex;align-items:center;justify-content:center;overflow:hidden}} .sb img{{width:100%;height:100%;object-fit:contain}}
h2{{margin:0 0 6px;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#aaa}}
.shot{{padding:10px 12px;border-radius:8px;margin-bottom:8px;background:#26292c;cursor:pointer}}
.shot.on{{outline:2px solid #e91c24}} .shot b{{display:block}} textarea{{width:100%;min-height:44px;margin-top:6px;background:#111;color:#eee;border:1px solid #444;border-radius:6px}}
button{{margin-top:6px;padding:8px 14px;border:0;border-radius:6px;background:#e91c24;color:#fff;font-weight:600;cursor:pointer}}
</style></head><body><div class="wrap">
<div><h2>Our cut</h2><video id="v" src="{video_name}" controls></video></div>
<div><h2>Storyboard</h2><div class="sb" id="sb"></div></div>
<div><h2>Notes per shot</h2><div id="list"></div><button id="dl">Download change_requests.csv</button></div>
</div><script>
const S={data};const v=document.getElementById('v'),sb=document.getElementById('sb'),list=document.getElementById('list');
S.forEach((s,i)=>{{const d=document.createElement('div');d.className='shot';d.id='s'+i;
d.innerHTML='<b>'+s.id+' &middot; '+s.start.toFixed(2)+'-'+s.end.toFixed(2)+' s</b><small>'+s.beat+'</small><textarea placeholder="What to change in '+s.id+'"></textarea>';
d.onclick=e=>{{if(e.target.tagName!=='TEXTAREA'){{v.currentTime=s.start+0.01;}}}};list.appendChild(d);}});
let cur=-1;function show(){{const t=v.currentTime;const i=S.findIndex(s=>t>=s.start&&t<s.end);const k=i<0?S.length-1:i;
if(k!==cur){{cur=k;sb.innerHTML=S[k].img?'<img src="'+S[k].img+'">':'<p>No storyboard frame</p>';
document.querySelectorAll('.shot').forEach((e,j)=>e.classList.toggle('on',j===k));}}}}
v.addEventListener('timeupdate',show);v.addEventListener('seeked',show);show();
document.getElementById('dl').onclick=()=>{{const q=x=>'"'+x.replace(/"/g,'""')+'"';let out='shot,note,owner\\n';
S.forEach((s,i)=>{{const n=document.querySelector('#s'+i+' textarea').value.trim();if(n)out+=s.id+','+q(n)+',reviewer\\n';}});
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([out],{{type:'text/csv'}}));a.download='change_requests.csv';a.click();}};
</script></body></html>
"""


def report(run, plan, edit, qc, audio, treat, generated):
    brief = rj(run / "brief.json") or {"brand": "", "product": ""}
    S = sections(("summary", "Summary"), ("checks", "Measured checks"), ("shots", "Shot by shot"), ("rights", "Credits and AI"))
    assets = {a["id"]: a for a in plan["assets"]}
    shots = []
    for s in edit["shots"]:
        frames = [img(run, f"qc/frames/{s['id']}_{k}.jpg", 300) for k in range(1, 5)]
        shots.append({"id": s["id"], "time": f"{s['start']:g}-{s['end']:g} s",
                      "beat": next((x.get("beat", "") for x in plan["shots"] if x["id"] == s["id"]), ""),
                      "frames": [f for f in frames if f],
                      "layers": [{"asset": l["asset"], "what": (assets.get(l["asset"]) or {}).get("asset", "") or ("stand-in for " + l["stand_in_for"] if l.get("stand_in_for") else ("label" if l.get("extra") else "group " + "+".join(l.get("group", [])))),
                                  "template": l["template"], "file": l.get("file", ""), "text": l.get("text", "")} for l in s["layers"]]})
    master = qc["renders"][0]
    split = qc["split"]
    total = sum(split.values()) or plan["length_s"]
    stand = sorted({l["stand_in_for"] for s in edit["shots"] for l in s["layers"] if l.get("stand_in_for")})
    review = qc.get("review") or {}
    ctx = {"page_title": f"{brief['brand']} · {brief.get('product', '')}: the finished video", "side_title": f"{brief['brand']} · production",
           "side_sub": "Content Forge · Part 3 Produce", "toc": toc(S), "S": S,
           "cover": {"eyebrow": "Content Forge · Part 3 · Produce", "title": "The finished video",
                     "dek": f"A {plan['length_s']:g} s {edit['size']} master built from the approved plan and sources, measured against every "
                            "technical check, with its rights record, ready for Approval 3.",
                     "meta": [{"icon": "storefront", "text": f"{brief['brand']} · {brief.get('product', '')}"},
                              {"icon": "film-slate", "text": f"{len(qc['renders'])} render(s)"},
                              {"icon": "seal-check", "text": f"Supervisor: {review.get('verdict', 'not reviewed')}"}]},
           "summary": {"stats": [{"icon": "check-circle", "value": sum(r["ok"] for r in qc["renders"]), "of": len(qc["renders"]), "label": "renders pass every check"},
                                 {"icon": "film-slate", "value": len(edit["shots"]), "label": "shots"},
                                 {"icon": "list-checks", "value": sum(c["ok"] for c in master["checks"]), "of": len(master["checks"]), "label": "checks passed on the master"},
                                 {"icon": "tag", "value": sum(g.get("cost_inr", 0) for g in generated.get("items", [])), "label": "rupees spent"}],
                       "split": [{"label": k, "s": f"{v:.1f}", "pct": round(100 * v / total), "color": SPLIT_COLORS.get(k, "var(--ink-3)"), "light": False}
                                 for k, v in split.items() if v],
                       "length": f"{plan['length_s']:g}", "contact": img(run, "delivery/contact_sheet.jpg", 1400),
                       "voice": voice_name(audio["voice"]) if audio.get("voice") else "", "stand": stand},
           "checks": [{"render": r["file"].split("/")[-1], "rows": [{"name": CHECK_NAMES.get(c["id"], c["id"]), "ok": c["ok"],
                       "value": json.dumps(c["value"], ensure_ascii=False) if isinstance(c["value"], (list, dict)) else c["value"], "limit": c["limit"]}
                      for c in r["checks"]]} for r in qc["renders"]],
           "shots": shots, "review": review,
           "credits": (run / "delivery" / "credits.txt").read_text(encoding="utf-8").splitlines()[3:],
           "ai": [{"asset": g["asset"], "model": g["model"], "licence": g.get("licence", "")} for g in generated.get("items", [])]}
    return kit.render("content_forge_produce.html.j2", ctx)


def main(run):
    run = Path(run)
    plan, edit, qc = rj(run / "plan.json"), rj(run / "edit.json"), rj(run / "qc" / "qc.json")
    if not qc:
        sys.exit("ERROR  run tools/qc.py measure first")
    audio, treat = rj(run / "audio.json", {}), rj(run / "treat.json", {"items": []})
    generated, state = rj(run / "generated.json", {"items": []}), rj(run / "state.json", {})
    generated = {"items": [g for g in generated["items"] if g.get("status", "pass") == "pass"]}  # only what is in the cut
    d = run / "delivery"
    d.mkdir(exist_ok=True)
    for r in qc["renders"]:
        shutil.copyfile(run / r["file"], d / Path(r["file"]).name)
    (d / "credits.txt").write_text(credits(run, plan, treat, audio, generated), encoding="utf-8")
    (d / "cost_time.csv").write_text(cost_time(run, plan, state, audio, generated), encoding="utf-8")
    (d / "change_requests.csv").write_text(change_requests(qc), encoding="utf-8")
    (d / "viewer.html").write_text(viewer(run, plan, edit, Path(qc["renders"][0]["file"]).name), encoding="utf-8")
    (d / "report_produce.html").write_text(report(run, plan, edit, qc, audio, treat, generated), encoding="utf-8")
    print(f"delivery/: {len(qc['renders'])} video(s), credits.txt, cost_time.csv, change_requests.csv, viewer.html, report_produce.html")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__); sys.exit(1)
    main(sys.argv[1])
