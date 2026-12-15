"""What is said and shown in words during each shot: the voiceover and on-screen text of the script lines that
overlap the shot's time. Used to give the Sourcer, the scorer and the reports the script's context per shot."""
import json
from pathlib import Path


def shot_lines(plan, concept):
    """{shot id: {"voiceover": str, "on_screen": str}} from concept.script by time overlap (empty strings if none)."""
    out = {}
    for s in plan.get("shots", []):
        vo, txt = [], []
        for line in (concept or {}).get("script", []):
            if line["start_s"] < s["end_s"] and line["end_s"] > s["start_s"]:
                if line.get("voiceover") and line["voiceover"] not in vo:
                    vo.append(line["voiceover"])
                if line.get("on_screen_text") and line["on_screen_text"] not in txt:
                    txt.append(line["on_screen_text"])
        out[s["id"]] = {"voiceover": " / ".join(vo), "on_screen": " / ".join(txt)}
    return out


def for_run(run):
    run = Path(run)
    load = lambda n: json.loads((run / n).read_text(encoding="utf-8-sig")) if (run / n).exists() else {}
    return shot_lines(load("plan.json"), load("concept.json"))


def text(line):
    """One readable string: 'VO: ... · On screen: ...' (empty when the shot has no words)."""
    parts = ([f"VO: \"{line['voiceover']}\""] if line.get("voiceover") else []) + \
            ([f"On screen: \"{line['on_screen']}\""] if line.get("on_screen") else [])
    return " · ".join(parts)
