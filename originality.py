"""THE ORIGINALITY DESK (owner's ULTIMATE MASTER PROMPT, 11 Dec 2026, section 3 "Story Originality").

A LOCAL, deterministic check - no AI score is taken as proof. Every written story leaves its "DNA" in
assets/story_dna.json (kept 300 stories): the summary, the opening, the ending, the reveal, the ghost, the place,
the people's names and the shape (story_variety's form / haunting / ending when the story carries them). A new story
is compared with all of them:

  summary_sim   word-shingle containment of the summaries          (the posting gate blocks at 0.45)
  opening_sim   the first lines                                    (a repeated cold open)
  ending_sim    the last scene's lines                             (a repeated ending)
  reveal_sim    the ghost's reveal line / mystery answer           (a repeated horror reveal)
  dialogue      share of lines said word for word in one earlier story
  cast          same ghost name or the same 2+ people's names      (a repeated character combination)
  concept       same ghost kind + same place + same ending shape   (a repeated concept)

verdict: "repeat" (rewrite before production - the 1st AD writes it again ONCE), "close" (a note) or "original".
ORIGINALITY=0 switches the desk off."""
import json
import os
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DNA_FILE = os.path.join(HERE, "assets", "story_dna.json")
KEEP = 300
LIMITS = {"summary": 0.40, "opening": 0.55, "ending": 0.55, "reveal": 0.60, "dialogue": 0.20}


def on():
    return os.environ.get("ORIGINALITY") != "0"


def _clean(t):
    t = re.sub(r"<[^>]+>|\[[^\]]+\]", " ", str(t or ""))
    return re.sub(r"[^\wঀ-৿ऀ-ॿ]+", " ", t).lower().strip()


def shingles(t, n=3):
    w = _clean(t).split()
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))} if len(w) >= n else set(w)


def sim(a, b, n=3):
    """containment of the smaller text's shingles in the other (0..1)"""
    sa, sb = shingles(a, n), shingles(b, n)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / float(min(len(sa), len(sb)))


def _lines(story):
    out = []
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            t = _clean(ln.get("text") if isinstance(ln, dict) else ln)
            if t:
                out.append(t)
    return out


def _ghosts(story):
    g = []
    for c in story.get("characters") or []:
        if str(c.get("kind") or c.get("type") or "").lower().startswith(("ghost", "spirit", "demon")):
            g.append(str(c.get("name") or ""))
    return [x for x in g if x]


def _ghost_kind(story):
    txt = " ".join(str(c.get("look") or c.get("description") or "") for c in story.get("characters") or []
                   if str(c.get("kind") or "").lower().startswith("ghost")).lower()
    txt += " " + str(story.get("summary") or "").lower()
    kinds = {"drowned": r"drown|ডুব|জলে", "bride": r"bride|বউ|বধূ|নববধূ", "child": r"child ghost|শিশু|বাচ্চা",
             "shakchunni": r"শাঁকচুন্নি|shakchunni", "petni": r"পেত্নী|petni", "brahmadaitya": r"ব্রহ্মদৈত্য",
             "nishi": r"নিশি|nishi", "mechho": r"মেছো", "skandakata": r"স্কন্ধকাটা|headless",
             "british": r"সাহেব|british|colonial", "train": r"ট্রেন|train|rail|লোকাল", "tantrik": r"তান্ত্রিক|tantrik"}
    return sorted(k for k, rx in kinds.items() if re.search(rx, txt))


def dna(story, key=""):
    lines = _lines(story)
    last = (story.get("scenes") or [{}])[-1] if story.get("scenes") else {}
    shape = story.get("_variety") or {}
    return {
        "key": key, "t": int(time.time()), "title": str(story.get("title") or "")[:160],
        "summary": _clean(story.get("summary"))[:1200],
        "opening": " ".join(lines[:4])[:600],
        "ending": " ".join(_clean(x.get("text") if isinstance(x, dict) else x) for x in (last.get("lines") or []))[:800]
        + " " + _clean(story.get("ending_line"))[:200],
        "reveal": (_clean(story.get("mystery_answer")) + " " + _clean(story.get("ghost_reveal")))[:500],
        "lines": [x for x in lines if len(x.split()) >= 5][:220],
        "ghosts": _ghosts(story),
        "names": sorted({str(c.get("name") or "") for c in story.get("characters") or [] if c.get("name")}),
        "ghost_kind": _ghost_kind(story),
        "place": _clean(story.get("setting"))[:200],
        "shape": {k: shape.get(k) for k in ("form", "haunting", "ending") if shape.get(k)},
        "_fresh": {k: v for k, v in (story.get("_fresh_desk") or {}).items() if k != "banned"},
    }


def load():
    try:
        with open(DNA_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def record(story, key):
    """the story's DNA saved (one entry per slot key: a rewritten story replaces its own earlier entry)"""
    if not on():
        return
    db = [x for x in load() if x.get("key") != key]
    db.append(dna(story, key))
    db = db[-KEEP:]
    os.makedirs(os.path.dirname(DNA_FILE), exist_ok=True)
    with open(DNA_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=0)


def check(story, key="", history=None, db=None):
    """-> report {verdict, closest, scores, reasons}; compares with every earlier story's DNA (not its own key)
    and with the posted history's summaries"""
    me = dna(story, key)
    db = [x for x in (db if db is not None else load()) if x.get("key") != key]
    tnorm = lambda t: _clean(re.sub(r"#\w+", "", str(t or "")))[:60]
    mine = tnorm(story.get("title"))
    db = [x for x in db if tnorm(x.get("title")) != mine or not mine]          # never the story itself
    for h in history or []:                                    # posted stories that have no DNA yet
        if (tnorm(h.get("title")) == mine and mine) or (me["summary"] and h.get("summary")
                                                          and sim(me["summary"], h.get("summary")) >= 0.95):
            continue                                            # this very story, posted (its title may be reworded)
        if h.get("summary") and not any(tnorm(x.get("title")) == tnorm(h.get("title")) for x in db):
            db.append({"key": "history", "title": str(h.get("title") or ""), "summary": _clean(h.get("summary"))})
    best = {"verdict": "original", "closest": "", "scores": {}, "reasons": []}
    worst = -1.0
    my_lines = set(me["lines"])
    for o in db:
        sc = {"summary": sim(me["summary"], o.get("summary", ""))}
        if o.get("opening"):
            sc["opening"] = sim(me["opening"], o["opening"])
        if o.get("ending"):
            sc["ending"] = sim(me["ending"], o["ending"])
        if o.get("reveal") and len(me["reveal"].split()) >= 4:
            sc["reveal"] = sim(me["reveal"], o["reveal"])
        if my_lines and o.get("lines"):
            sc["dialogue"] = len(my_lines & set(o["lines"])) / float(len(my_lines))
        reasons = [f"{k} {v:.0%}" for k, v in sc.items() if v >= LIMITS[k]]
        if me["ghosts"] and set(me["ghosts"]) & set(o.get("ghosts") or []):
            reasons.append("the same ghost: " + ", ".join(sorted(set(me["ghosts"]) & set(o["ghosts"]))))
        common = set(me["names"]) & set(o.get("names") or [])
        if len(common) >= 2:
            reasons.append("the same people: " + ", ".join(sorted(common)))
        if (me["ghost_kind"] and me["ghost_kind"] == o.get("ghost_kind") and me["place"] and o.get("place")
                and sim(me["place"], o["place"], 2) > 0.6 and me["shape"].get("ending")
                and me["shape"].get("ending") == (o.get("shape") or {}).get("ending")):
            reasons.append("the same concept (ghost kind + place + ending)")
        weight = max(sc.values() or [0]) + 0.25 * len(reasons)
        if weight > worst:
            worst = weight
            best = {"closest": o.get("title", ""), "scores": {k: round(v, 3) for k, v in sc.items()},
                    "reasons": reasons}
    r = best["reasons"]
    series = bool(re.search(r"#\s*\d|পর্ব|part", str(story.get("title") or ""), re.I))   # a series keeps its people
    hard = [x for x in r if x.split()[0] in ("summary", "ending", "reveal", "dialogue") or x.startswith("the same concept")]
    if series:
        r = [x for x in r if not x.startswith(("the same people", "the same ghost"))]
        best["reasons"] = r
    best["verdict"] = "repeat" if (hard or len(r) >= 3) else ("close" if r else "original")
    return best


def note_bn(rep):
    if rep["verdict"] == "original":
        return "মৌলিকতা: আগের কোনো গল্পের সঙ্গে মিল নেই ✅"
    return (f"মৌলিকতা: '{rep['closest'][:50]}'-এর সঙ্গে মিল ({'; '.join(rep['reasons'][:3])})"
            + (" - গল্প আবার লেখা হচ্ছে" if rep["verdict"] == "repeat" else ""))
