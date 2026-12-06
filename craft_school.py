"""THE CRAFT SCHOOL - the bot learns HOW stories are made, every day, and writes by it (owner, 6 Dec 2026, a strict
rule: "sob golpo ek rokom hochhe ... prottek din google, youtube, wikipedia, kono lekhoker lekha ... golpo ta vabe
hoyeche setar everything sikhbe, skill save korbe, sei vabei golpo banabe").

Every day (once, in the daily report run) the school studies TWO sources, a different kind each day:
  writer     - a great ghost / mystery story by a classic writer (Bengali and world: Trailokyanath, Tagore, Hemendra
               Kumar Roy, M. R. James, Poe, Le Fanu, W. W. Jacobs...) found with Google - how it is BUILT
  google     - what good writers and teachers write about horror craft (plotting, suspense, dialogue, endings)
  wikipedia  - a narrative technique article (Wikipedia API: frame story, Chekhov's gun, red herring...)
  youtube    - how the most-watched Bengali horror audio-story narrations are told (Google: reviews, descriptions,
               discussions - the delivery, the pacing, the storyteller; STYLE only, never their stories)
Gemini distils each source into SKILLS - techniques of plotting, structure, opening, suspense, twist, dialogue,
atmosphere, delivery and ending - in our own words, never a plot, a name or a sentence of the source. The skills are
saved for good in assets/craft_skills.json (the bot's skill book).

Every story then gets its OWN combination of skills (one each of plot / opening / suspense / twist-or-ending /
delivery), the least used first and never the same combination as the last stories - so no two stories are built
the same way. The writer must apply them; which skills a story used is remembered, and the skills of our best
watched videos rise (the brain's own numbers). CRAFT_SCHOOL=0 turns it off.
"""
import datetime as dt
import hashlib
import json
import os
import random
import re

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
UA = {"User-Agent": "Mozilla/5.0 (story-bot craft school)"}
KINDS = ["plot", "structure", "opening", "suspense", "twist", "dialogue", "atmosphere", "delivery", "ending"]
SLOTS_OF_STORY = [("plot", "structure"), ("opening",), ("suspense", "atmosphere"), ("twist", "ending"),
                  ("delivery", "dialogue")]
SOURCES = ["writer", "google", "wikipedia", "youtube"]
WRITERS = ["Trailokyanath Mukhopadhyay", "Rabindranath Tagore (Kshudhita Pashan, Monihara, Konkal)",
           "Hemendra Kumar Roy", "Dinendra Kumar Roy", "Sharatchandra (Srikanta's cremation-ground night)",
           "M. R. James", "Edgar Allan Poe", "Sheridan Le Fanu", "W. W. Jacobs (The Monkey's Paw)",
           "Algernon Blackwood", "Ambrose Bierce", "Charles Dickens (The Signal-Man)", "Henry James (The Turn of the Screw)",
           "Guy de Maupassant (The Horla)", "Saki (The Open Window)", "Rudyard Kipling (Indian ghost stories)",
           "Lafcadio Hearn (Kwaidan)", "Oliver Onions (The Beckoning Fair One)", "E. F. Benson", "Arthur Machen"]
WIKI_TOPICS = ["Frame story", "Chekhov's gun", "Red herring", "Foreshadowing", "In medias res", "Unreliable narrator",
               "Cliffhanger", "Plot twist", "Ghost story", "Suspense", "Dramatic irony", "MacGuffin", "Slow burn",
               "Gothic fiction", "Epistolary novel", "Ticking clock (narrative)", "Deus ex machina", "Denouement",
               "Narrative hook", "Three-act structure", "Kishōtenketsu", "Bhoot (ghost)", "Bengali ghosts",
               "Radio drama", "Show, don't tell", "Character arc", "Rule of three (writing)", "Nonlinear narrative"]
GOOGLE_ASKS = ["how to build dread and suspense in a short horror story - techniques used by the best writers",
               "how great ghost stories are plotted: cause and effect, clues, the reveal",
               "how to write a twist ending that is fair and surprising - craft advice",
               "how to write frightening dialogue in horror fiction",
               "how audio drama and radio horror keep listeners hooked - pacing, sound, narration",
               "how to open a horror story - first lines that hook",
               "how to end a ghost story - resolution and the last image",
               "how to make each horror story feel different - story shapes and structures",
               "Bengali bhooter golpo storytelling tradition - how the stories are told",
               "the craft of slow-burn horror: restraint, what is not shown"]
YT_ASKS = ["how the most popular Bengali horror audio story channels narrate - storyteller's voice, pacing, music",
           "Sunday Suspense style Bengali audio drama - how the narration and the characters' voices are performed",
           "what makes horror story narration on YouTube keep viewers watching - retention techniques",
           "how famous horror podcasts structure an episode - cold open, build, reveal"]

LEARN_PROMPT = """You are a master teacher of story CRAFT for {what}. Study the source below and teach the craft
it shows or explains. Extract 2 to 4 SKILLS - concrete, reusable techniques a writer can apply to a NEW, different
story: how the plot is built, how the opening hooks, how suspense grows, how the twist / ending works, how dialogue
or the storyteller's delivery carries fear, how the atmosphere is made. STRICT: our own words; NEVER the source's
plot, characters, names, places or sentences - only HOW it is done. Each skill must be different from these skills
we already know: {known}.
Answer ONLY JSON: {{"skills": [{{"kind": "one of {kinds}", "name": "short name (3-6 English words)",
"how": "ENGLISH, 2-3 sentences: exactly how to apply it in a new story", "check": "ENGLISH, one sentence: how an
editor can see it was applied"}}], "source_title": "the source's name"}}
SOURCE ({src}):
{text}"""


def on():
    return os.environ.get("CRAFT_SCHOOL") != "0"


def _today():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Asia/Kolkata")).date()
    except Exception:
        return dt.date.today()


def load(path):
    try:
        d = json.load(open(path, encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("skills", [])
            d.setdefault("days", {})
            d.setdefault("uses", {})
            return d
    except Exception:
        pass
    return {"skills": [], "days": {}, "uses": {}}


def save(path, d):
    d["skills"] = d["skills"][-400:]
    d["uses"] = dict(list(d["uses"].items())[-120:])
    d["days"] = dict(list(d["days"].items())[-120:])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _sid(name):
    return hashlib.sha1(re.sub(r"[^a-z]", "", name.lower()).encode()).hexdigest()[:10]


def _ask(parts, key, models, log, search=False):
    body = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.4}}
    if search:
        body["tools"] = [{"google_search": {}}]
    else:
        body["generationConfig"]["responseMimeType"] = "application/json"
    for m in models:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=300)
            if not r.ok:
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            if not search:
                m_ = re.search(r"\{.*\}", txt, re.S)
                return json.loads(m_.group(0)) if m_ else None
            return txt
        except Exception as e:
            log("  craft school:", str(e)[:100])
    return None


def _wiki(topic):
    r = requests.get("https://en.wikipedia.org/w/api.php", headers=UA, timeout=25, params={
        "action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": topic, "format": "json"})
    pages = (r.json().get("query") or {}).get("pages") or {}
    for p in pages.values():
        t = str(p.get("extract") or "")
        if len(t) > 400:
            return p.get("title", topic), t[:9000], "https://en.wikipedia.org/wiki/" + str(p.get("title", topic)).replace(" ", "_")
    return None


def _source(kind, d, rnd, key, models, log):
    """-> (title, text, url) of today's source of this kind"""
    seen = set(d.get("studied") or [])
    if kind == "wikipedia":
        for t in rnd.sample(WIKI_TOPICS, len(WIKI_TOPICS)):
            if "wiki:" + t in seen:
                continue
            got = _wiki(t)
            if got:
                d.setdefault("studied", []).append("wiki:" + t)
                return got
        return None
    if kind == "writer":
        pool = [w for w in WRITERS if "writer:" + w not in seen] or WRITERS
        w = rnd.choice(pool)
        q = (f"Find one celebrated ghost / horror / mystery story by {w}. Using the web, describe in detail HOW it is "
             "built: its opening, how the dread grows scene by scene, the clues, the turn, the ending, the narrator's "
             "voice and pacing, what makes it frightening. 300-500 words.")
        d.setdefault("studied", []).append("writer:" + w)
    elif kind == "youtube":
        q = rnd.choice(YT_ASKS) + ". Use the web. 300-500 words, concrete techniques."
    else:
        q = rnd.choice(GOOGLE_ASKS) + ". Use the web (writers' craft articles, teachers, interviews). 300-500 words."
    txt = _ask([{"text": q}], key, models, log, search=True)
    return (q[:90], txt, "") if txt and len(txt) > 300 else None


def learn_today(path, key, models, what="Bengali horror audio stories", log=print, force=False):
    """once a day: two sources -> new skills saved. -> a Bengali line for the owner (or None)"""
    if not on() or not key or os.environ.get("MOCK") == "1":
        return None
    d = load(path)
    today = _today().isoformat()
    if today in d["days"] and not force:
        return None
    rnd = random.Random(today)
    k0 = _today().toordinal() % len(SOURCES)
    kinds_today = [SOURCES[k0], SOURCES[(k0 + 2) % len(SOURCES)]]
    known = {s["id"] for s in d["skills"]}
    new_n, titles = 0, []
    for kind in kinds_today:
        try:
            src = _source(kind, d, rnd, key, models, log)
        except Exception as e:
            log(f"  craft school ({kind}) skipped:", str(e)[:100])
            src = None
        if not src:
            continue
        title, text, url = src
        names = ", ".join(s["name"] for s in d["skills"][-60:]) or "(none yet)"
        ans = _ask([{"text": LEARN_PROMPT.format(what=what, known=names, kinds=", ".join(KINDS), src=kind,
                                                 text=text[:9000])}], key, models, log)
        for sk in (ans or {}).get("skills") or []:
            name = str(sk.get("name", "")).strip()[:60]
            how = str(sk.get("how", "")).strip()[:500]
            kd = str(sk.get("kind", "")).strip().lower()
            if not name or not how or kd not in KINDS:
                continue
            sid = _sid(name)
            if sid in known:
                continue
            known.add(sid)
            d["skills"].append({"id": sid, "kind": kd, "name": name, "how": how,
                                "check": str(sk.get("check", ""))[:240], "source": kind,
                                "source_title": str((ans or {}).get("source_title") or title)[:120], "url": url,
                                "day": today, "used": 0, "score": 0.0})
            new_n += 1
        titles.append(kind)
    d["days"][today] = {"sources": titles, "new": new_n}
    save(path, d)
    log(f"  craft school: studied {', '.join(titles) or 'nothing'} - {new_n} new skill(s), {len(d['skills'])} in the book")
    bn = {"writer": "এক বিখ্যাত লেখকের গল্প", "google": "Google-এ লেখার কৌশল", "wikipedia": "Wikipedia-র গল্প-কৌশল",
          "youtube": "জনপ্রিয় অডিও-গল্পের বলার ধরন"}
    if not titles:
        return None
    return (f"📚 গল্পের স্কুল: আজ {' ও '.join(bn[t] for t in titles)} পড়ে {new_n}টা নতুন কৌশল শিখল "
            f"(মোট {len(d['skills'])}টা কৌশল সংরক্ষিত) - প্রতিটা গল্প আলাদা কৌশলে বানানো হবে।")


def pick(path, slot_key, n_recent=6):
    """the skills for ONE story: one per part of the craft, least used first, never last stories' combination"""
    d = load(path)
    if not d["skills"]:
        return []
    if slot_key in d["uses"]:
        by = {s["id"]: s for s in d["skills"]}
        return [by[i] for i in d["uses"][slot_key] if i in by]
    recent = {i for k in list(d["uses"])[-n_recent:] for i in d["uses"][k]}
    rnd = random.Random(slot_key)
    out = []
    for group in SLOTS_OF_STORY:
        cands = [s for s in d["skills"] if s["kind"] in group and s["id"] not in recent and s not in out] or \
                [s for s in d["skills"] if s["kind"] in group and s not in out]
        if not cands:
            continue
        cands.sort(key=lambda s: (s.get("used", 0) - 0.5 * float(s.get("score") or 0), rnd.random()))
        out.append(cands[0])
    for s in out:
        s["used"] = s.get("used", 0) + 1
        s["last_used"] = slot_key
    d["uses"][slot_key] = [s["id"] for s in out]
    save(path, d)
    return out


def rule(path, slot_key):
    """the writer's STRICT craft brief for this story ('' when the book is still empty)"""
    if not on():
        return ""
    sk = pick(path, slot_key)
    if not sk:
        return ""
    return ("\nTODAY'S CRAFT - A STRICT RULE (owner): the bot's craft school learnt these techniques from writers, "
            "Google, Wikipedia and the best narrations. This story MUST be built with ALL of them, visibly - and so it "
            "is built differently from our earlier stories:\n"
            + "\n".join(f"* [{s['kind'].upper()}] {s['name']}: {s['how']}" for s in sk) + "\n")


def credit(path, slot_key, good):
    """our own numbers: the skills of a well-watched story rise, of a weak one fall a little"""
    d = load(path)
    ids = set(d["uses"].get(slot_key) or [])
    if not ids:
        return
    for s in d["skills"]:
        if s["id"] in ids:
            s["score"] = round(float(s.get("score") or 0) + (1.0 if good else -0.4), 2)
    save(path, d)
