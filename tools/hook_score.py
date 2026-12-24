"""Second pair of eyes on the words of a concept: score each hook and flag machine-sounding lines. Warnings only: it never
blocks a run (validate.py prints them as WARN, plan.md and report_plan.html show the scores).

  python tools/hook_score.py <run>              scores of concept.json's hooks and every warning
  python tools/hook_score.py --text "One line"  score a line while drafting (no brief: truth and picture words are not checked)

Formulas and the meaning of each part: knowledge/hook_formulas.md. Adapted from Instagram Agent Skill (MIT, credited there).
"""
import functools, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = ("formula", "length", "specific", "tension", "truth")
STRONG, FINE, HOOK_WORDS = 8, 6, 7
# what goes wrong, or is at stake, in the kind of moment an ad opens on
TENSION = set("""again already bad breaks broken but cold cracked dead delay delayed dies dirty drained drop drops drowned dull empty
fail fails failed forgot gone hard hate hates heavy hot hurts itchy late leak leaks lose losing loses lost loud lukewarm mess messy miss missed
missing never no nobody noise noisy not pain problem ruined rush shout shouting slow sore stale stop struggle stuck sweat sweaty tangled
tired ugly waiting wasted waste weak wet without worn worst wrong don't can't won't isn't doesn't still until""".split())
RANK = re.compile(r"\bno\.? ?1\b|\bnumber one\b|#1\b", re.I)
CLAIM = re.compile(r"\bno\.? ?1\b|#1\b|\b(?:number one|best|only|first|most|longest|fastest|cheapest|lightest|loudest|leading|top)\b", re.I)
CLOCK = re.compile(r"\b\d{1,2}(?::\d\d)?\s?(?:am|pm)\b", re.I)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
COMMON = set("about after again also always because been before being both could does doing down each even every from have here into just like made make many more much only open other over people same should some such than that their them then there these they this those through time very want were what when where which while will with would your youre".split())
OPENERS = re.compile(r"^\W*(?:hey|hi|hello|welcome|guys|so,|today we|in this (?:video|reel)|did you know|introducing|imagine)\b", re.I)
PATTERNS = (  # (what it is, pattern, what to do)
    ("\"it's not X, it's Y\"", r"\b(?:it|this|that)(?:'s| is)(?: not|n't) [^.!?\n]{2,60}[,.;:]\s*(?:it|this|that)(?:'s| is)\b", "say Y"),
    ("\"not only X but also Y\"", r"\bnot (?:only|just)\b[^.!?\n]{2,80}\bbut\b", "keep the stronger half"),
    ("three one-word items in a row", r"(?:^|[.!?]\s+)(\w+)\.\s+(\w+)\.\s+(\w+)\.|\b\w+, \w+,? and \w+\b", "keep one or two"),
    ("empty superlative", r"\b(?:ultimate|perfect|amazing|incredible|unmatched|unparalleled|world-class|best-in-class|stunning|premium quality|superior|exceptional)\b", "say what it does"),
    ("em dash", r"\u2014", "use a full stop"),
    ("stacked exclamation marks", r"![^!]*!", "one at most"),
)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def jload(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else None


@functools.lru_cache(maxsize=1)
def formulas():
    return [(f["name"], re.compile(f["match"], re.I)) for f in jload(ROOT / "knowledge" / "hook_formulas.json")["formulas"]]


@functools.lru_cache(maxsize=1)
def banned():
    """The machine-copy words of writing_guide.md (one list, kept there)."""
    text = (ROOT / "knowledge" / "writing_guide.md").read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.startswith("- Words that mark machine copy:"))
    return [w.strip(" .") for w in line.split(":", 1)[1].split(",")]


def words(text):
    return re.findall(r"[\w'’]+", text.lower().replace("’", "'"))


def picture_words(strategy, brief):
    """Concrete words of this ad: the product's name and the strategy's moment and insight."""
    s, b = strategy or {}, brief or {}
    text = " ".join([b.get("brand", ""), b.get("product", "") if isinstance(b.get("product"), str) else "", (s.get("audience") or {}).get("moment", ""),
                     (s.get("audience") or {}).get("who", ""), s.get("insight", ""), s.get("proposition", "")])
    return {w for w in words(text) if len(w) >= 4 and w not in COMMON}


def unsourced(text, sources):
    """Numbers and ranking words in the line that no proof point or fact holds (a clock time is story, not a claim)."""
    said = CLOCK.sub(" ", text)
    have = {n.replace(",", "") for n in NUMBER.findall(sources)}
    out = [n for n in NUMBER.findall(re.sub(r"(?:#|\bno\.? ?)1\b", " ", said, flags=re.I)) if n.replace(",", "") not in have]
    for m in CLAIM.findall(said):
        ranked = RANK.search(m)
        if not (RANK.search(sources) if ranked else re.search(rf"\b{re.escape(m)}\b", sources, re.I)):
            out.append(m)
    return out


def score_hook(text, language="English", strategy=None, brief=None, sources=""):
    """{"parts": {part: 0-2 or None}, "total": 0-10 or None, "formula": name or None, "notes": [...]}"""
    ws, notes = words(text), []
    n = len(text.split())
    parts = dict.fromkeys(PARTS)
    parts["length"] = 0 if n > HOOK_WORDS else 1 if n < 2 else 2
    if n > HOOK_WORDS:
        notes.append(f"{n} words (at most {HOOK_WORDS})")
    loose = unsourced(text, sources) if strategy is not None or sources else []
    parts["truth"] = 0 if loose else 2
    if loose:
        notes.append(f"no source for {', '.join(repr(x) for x in loose)}")
    if language != "English":
        return {"parts": parts, "total": None, "formula": None, "notes": notes}
    name = next((f for f, p in formulas() if p.search(text.strip())), None)
    parts["formula"] = 2 if name else 1
    picture = picture_words(strategy, brief)
    near = {w for w in ws if any(w == p or (len(w) >= 5 and len(p) >= 5 and w[:5] == p[:5]) for p in picture)}
    parts["specific"] = 2 if NUMBER.search(text) or len(near) >= 2 else 1 if near else 0
    if not parts["specific"]:
        notes.append("nothing a viewer could picture: no number, no product word, no word from the strategy's moment")
    turn = "?" in text or name in ("Moment and problem", "Old way, new way", "Contrarian flip")
    parts["tension"] = 2 if TENSION & set(ws) else 1 if turn else 0
    if not parts["tension"]:
        notes.append("nothing goes wrong or is at stake")
    if OPENERS.search(text):
        notes.append("opens with a greeting or preamble")
    return {"parts": parts, "total": sum(parts.values()), "formula": name, "notes": notes}


def verdict(total):
    return "not scored" if total is None else "strong" if total >= STRONG else "fine" if total >= FINE else "weak"


def machine_marks(text, spoken=False):
    """What makes a line sound written by a machine: [(what, fix)]."""
    low = text.replace("’", "'")
    out = [(f"'{w}'", "a banned word (writing_guide.md)") for w in banned() if re.search(rf"\b{re.escape(w)}\b", low, re.I)]
    out += [(what, fix) for what, pat, fix in PATTERNS if re.search(pat, low, re.I | re.M)]
    if spoken and EMOJI.search(text):
        out.append(("emoji in a spoken line", "remove it"))
    return out


def review(concept, strategy=None, brief=None, plan=None):
    """({hook id: score}, [warning, ...]) for a whole concept.json."""
    sources = " \n".join([p["point"] for p in (strategy or {}).get("proof_points", [])]
                         + [f.get("claim") or f.get("text") or "" for f in (plan or {}).get("facts", [])])
    lang, vo = concept["language_plan"]["on_screen"], concept["language_plan"]["voiceover"]
    scores, warn = {}, []
    for h in concept["hooks"]:
        s = scores[h["id"]] = score_hook(h["on_screen"], lang, strategy, brief, sources)
        if s["notes"] or (s["total"] is not None and s["total"] < FINE):
            warn.append(f"hook {h['id']} \"{h['on_screen']}\"" + (f" scores {s['total']}/10" if s["total"] is not None else "") + (": " + "; ".join(s["notes"]) if s["notes"] else ""))
    totals = {i: s["total"] for i, s in scores.items() if s["total"] is not None}
    mine = totals.get(concept["chosen_hook"])
    if mine is not None and max(totals.values()) - mine >= 2:
        best = max(totals, key=totals.get)
        warn.append(f"chosen hook {concept['chosen_hook']} scores {mine}/10, {best} scores {totals[best]}/10: say in the hand-back why it stays")
    lines = [(f"hook {h['id']}", h.get(k), k == "spoken") for h in concept["hooks"] for k in ("on_screen", "spoken")]
    lines += [(f"script {l['beat']}", l.get(k), k == "voiceover") for l in concept["script"] for k in ("voiceover", "on_screen_text")]
    lines += [(f"ad copy {k.replace('_', ' ')}", v, False) for k, v in concept["ad_copy"].items()]
    seen = set()
    for where, text, spoken in lines:
        for what, fix in machine_marks(text or "", spoken):
            if (where, what) not in seen:
                seen.add((where, what))
                warn.append(f"{where}: {what}: {fix}")
    asks = sum("?" in (l.get("voiceover") or "") for l in concept["script"])
    if vo != "None" and asks > 1:
        warn.append(f"script: {asks} spoken questions: one at most")
    return scores, warn


def summary(s):
    """One line for plan.md and the report."""
    if s["total"] is None:
        return "not scored (word lists are English)"
    return f"{s['total']}/10, {verdict(s['total'])}" + (f", {s['formula'].lower()}" if s["formula"] else "")


def main(a):
    if len(a) == 2 and a[0] == "--text":
        s = score_hook(a[1])
        print(f"{summary(s)}: " + ", ".join(f"{k} {v}" for k, v in s["parts"].items()) + "".join(f"\n  {n}" for n in s["notes"]))
        for what, fix in machine_marks(a[1]):
            print(f"  {what}: {fix}")
        return 0
    if len(a) != 1 or a[0].startswith("-"):
        print(__doc__); return 1
    run = Path(a[0])
    concept = jload(run / "concept.json")
    if concept is None:
        print("MISSING concept.json"); return 1
    scores, warn = review(concept, jload(run / "strategy.json"), jload(run / "brief.json"), jload(run / "plan.json"))
    for h in concept["hooks"]:
        s = scores[h["id"]]
        print(f"{h['id']}{' (chosen)' if h['id'] == concept['chosen_hook'] else ''} \"{h['on_screen']}\": {summary(s)}; "
              + ", ".join(f"{k} {v}" for k, v in s["parts"].items() if v is not None))
    for w in warn:
        print("WARN   ", w)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
