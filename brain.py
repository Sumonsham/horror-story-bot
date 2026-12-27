"""THE BOT'S BRAIN (owner, 30 Nov 2026: "give the bot a real brain: it watches my channel in both places all the
time, searches YouTube, Google and Wikipedia, REMEMBERS what is trending and uses it later, finds good trending
stories and learns their STYLE from YouTube - all automatically").

The daily trend search (extras.trending_topics), the title/thumbnail style (extras.trend_style) and the video doctor
(doctor.py) each look at ONE day. The brain keeps what they found for WEEKS (assets/brain.json) and adds:
  1. OUR CHANNEL, BOTH PLACES - every day the best and the weakest of our own last 30 videos, by YouTube views /
     average % watched and Facebook views / seconds watched (the numbers refresh_stats already reads);
  2. YOUTUBE - the titles of the week's most watched videos of our kind (already fetched with the channel's own
     quota) are remembered day after day; the WORDS that keep coming back on many days are what viewers keep wanting;
  3. YOUTUBE STYLE - once a day Gemini WATCHES the first 4 minutes of one much-watched video of our kind (Gemini's own
     YouTube-link feature; nothing is downloaded) and writes down only HOW it tells: the hook, the pacing, the
     narrator, the sound. A short playbook (max 6 rules) is updated from it. Never its plot, people or lines;
  4. GOOGLE - what people type into Google about our kind of story (Google's public search suggestions), counted
     over the days;
  5. WIKIPEDIA - once a week documented folklore / public-domain subjects (title + link) are stored; one unused
     subject is offered to the writer as background, never as a copied story;
  6. LESSONS - every diagnosis of the video doctor is kept with its day, so a lesson learnt once is not forgotten.
The writer gets brain.rule() in its brief; the owner gets one short Bengali line a day and, on Sundays, the two
links to set by hand (weekly_links: end screen of the week's best video, related video of the week's best Short).

Never touches keys, uploads, schedules or approvals. Off with the repo variable BRAIN=0 (BRAIN_WATCH=0 = no video
watching). Free sources only; every call is wrapped so a failure only means "nothing new learnt today"."""
import datetime as dt
import json
import os
import re
from collections import Counter

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (compatible; StoryBotBrain/1.0)"}

SEEDS = {
    "horror": {"bn": ["bhuter golpo", "ভূতের গল্প", "sotti ghotona bhuter", "ভৌতিক গল্প", "tantrik golpo"],
               "hi": ["bhoot ki kahani", "horror story hindi", "sacchi ghatna bhoot"]},
    "cartoon": {"bn": ["bangla cartoon golpo", "gopal bhar", "thakurmar jhuli", "রূপকথার গল্প", "moral story bangla"],
                "hi": ["hindi kahani cartoon", "panchatantra kahani", "akbar birbal", "moral stories hindi"]},
}
WIKI = {
    "horror": [("en", "Bengali folklore ghosts"), ("en", "Bhoot folklore"), ("en", "Indian ghost folklore"),
               ("en", "reportedly haunted locations in India"), ("bn", "বাংলার লোককথা ভূত"), ("en", "Dakini Bengali")],
    "cartoon": [("en", "Bengali folk tales"), ("en", "Panchatantra"), ("en", "Jataka tales"), ("en", "Tenali Rama"),
                ("en", "Gopal Bhar"), ("en", "Indian folklore trickster"), ("bn", "ঠাকুরমার ঝুলি")],
}
STOP = set("""bhuter golpo bhoot ki kahani story stories video videos full new episode part ep bangla bengali hindi
horror cartoon kahaniya kahani golper golpe the a of in and to with for best real sotti sacchi ghatna ghotona
shorts short live 2024 2025 2026 2027 #shorts ভূতের গল্প গল্প নতুন পর্ব সত্যি ঘটনা ভৌতিক কার্টুন বাংলা ও আর এক""".split())


def _today():
    return dt.datetime.now(IST).date()


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(path, mem):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _words(text):
    out = []
    for w in re.split(r"[\s\|\-:,।!?\.\(\)\[\]#\"'“”‘’/]+", str(text).lower()):
        w = w.strip()
        if len(w) >= 3 and w not in STOP and not w.isdigit() and not re.fullmatch(r"[\W_]+", w):
            out.append(w)
    return out


def _count_days(bag, items, today):
    """bag[x] = {"days": n, "first": day, "last": day} - every thing is counted at most once a day"""
    for x in set(items):
        e = bag.get(x) or {"days": 0, "first": today}
        if e.get("last") != today:
            e["days"] = int(e.get("days", 0)) + 1
            e["last"] = today
        bag[x] = e
    old = (_today() - dt.timedelta(days=60)).isoformat()
    for x in [k for k, v in bag.items() if v.get("last", "") < old]:
        del bag[x]
    if len(bag) > 600:
        for x, _v in sorted(bag.items(), key=lambda kv: (kv[1].get("days", 0), kv[1].get("last", "")))[:len(bag) - 600]:
            del bag[x]


def _date(h):
    try:
        t = dt.datetime.fromisoformat(str(h.get("date"))[:25])
        return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(IST)
    except Exception:
        return None


# ------------------------------------------------------------------------------------------- 1. our own channel
def own_channel(history):
    """best and weakest of our last 30 measured videos (YouTube + Facebook together)"""
    rows = []
    for h in history[-60:]:
        st = h.get("stats") or {}
        if not (h.get("youtube") or h.get("facebook")) or not st.get("checked"):
            continue
        views = int(st.get("views") or 0) + int(st.get("fb_views") or 0)      # YouTube + Facebook
        rows.append({"title": str(h.get("title", ""))[:80], "kind": h.get("category"), "slot": h.get("slot"),
                     "views": views, "yt_pct": st.get("yt_avg_pct"),
                     "fb_s": round(st["avg_watch_ms"] / 1000) if isinstance(st.get("avg_watch_ms"), (int, float)) else None,
                     "likes": st.get("likes"), "comments": st.get("comments"), "opening": h.get("hook_style")})
    rows = rows[-30:]
    if len(rows) < 4:
        return {}
    by = sorted(rows, key=lambda r: (r["views"], r.get("yt_pct") or 0), reverse=True)
    kinds = Counter()
    for r in by[:max(3, len(by) // 4)]:
        if r["kind"]:
            kinds[r["kind"]] += 1
    return {"best": by[:3], "weak": by[-3:], "best_kinds": [k for k, _n in kinds.most_common(3)], "n": len(rows)}


# ------------------------------------------------------------------------------------- 2. YouTube's week, remembered
def absorb_trends(mem, kind, lang, assets_dir, today):
    data = _load(os.path.join(assets_dir, "trends.json"))
    real, topics = {}, []
    for k, d in data.items():
        if not (isinstance(d, dict) and k.startswith(f"{kind}_{lang}") and d.get("date") == today):
            continue
        for v in d.get("real") or []:
            if isinstance(v, dict) and v.get("id"):
                real[v["id"]] = v
        topics += [str(t) for t in d.get("topics") or []]
    words = []
    for v in real.values():
        words += _words(v.get("title", ""))
    _count_days(mem.setdefault("yt_words", {}), words, today)
    vids = mem.setdefault("yt_seen", {})
    for vid, v in real.items():
        e = vids.get(vid) or {"title": str(v.get("title", ""))[:120], "first": today}
        e["views"] = max(int(e.get("views") or 0), int(v.get("views") or 0))
        e["last"] = today
        vids[vid] = e
    for vid in [k for k, e in vids.items() if e.get("last", "") < (_today() - dt.timedelta(days=45)).isoformat()]:
        del vids[vid]
    ideas = mem.setdefault("ideas", [])
    have = {i["t"] for i in ideas}
    for t in topics:
        if t not in have:
            ideas.append({"t": t[:200], "day": today, "offered": 0})
    mem["ideas"] = ideas[-120:]
    return len(real), len(topics)


# ------------------------------------------------------------------------------------- 3. learn HOW a video tells
WATCH_PROMPT = """You are a story editor studying HOW a much-watched {what} video tells its story, so that our own
channel ({lang}) can tell OUR OWN original stories with the same craft. You see the first 4 minutes.
Strict rule: do NOT retell or note its plot, its characters, its names, its lines or its title - only the CRAFT.
Our current playbook (rules learnt from earlier videos):
{playbook}
Answer ONLY JSON:
{{"hook": "how the first 15 seconds grab the viewer (one sentence)",
  "pacing": "speed of speech, pauses, how fast the story moves (one sentence)",
  "narrator": "the narrator's manner - grave / warm / dramatic, whisper, direct address (one sentence)",
  "sound": "music and sound effects and silence (one sentence)",
  "visuals": "what the picture does while the voice tells (one sentence)",
  "keeps_watching": "the one thing that most makes people keep watching",
  "avoid": "one thing it does that we should NOT copy (cheap trick, policy risk, copied material) or ''",
  "playbook": ["the UPDATED playbook: at most 6 short imperative English rules about craft (merge the old rules with
               what this video teaches; drop weak or repeated ones; nothing about plot)"]}}"""


GEM_KEY_NAMES = ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4", "GEMINI_API_KEY_5",
                 "GEMINI_API_KEY_6")
KEY_OUT = set()       # keys that answered 429 on every model this run: the next key is used at once


def gemini_keys():
    """(owner, 19 Dec 2026: "multiple gemini api ... switch korar bebostha") every configured Gemini text key, the
    ones that ran out in this run last"""
    ks = list(dict.fromkeys(os.environ.get(n) for n in GEM_KEY_NAMES if os.environ.get(n)))
    return [k for k in ks if k not in KEY_OUT] + [k for k in ks if k in KEY_OUT]


def gemini_any(parts, log, video=False, models_fn=None):
    """_gemini on every key in turn until one answers (a refused / exhausted key -> the next key)"""
    for n, k in enumerate(gemini_keys()):
        if k in KEY_OUT and n:
            continue
        models = list(models_fn(k)) if models_fn else ["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"]
        r = _gemini(parts, k, models, log, video)
        if r is not None:
            return r
        log(f"  brain: Gemini key {n + 1} gave no answer - the next key is tried")
    return None


def _gemini(parts, key, models, log, video=False):
    cfg = {"temperature": 0.3, "responseMimeType": "application/json"}
    if video:
        cfg["mediaResolution"] = "MEDIA_RESOLUTION_LOW"
    n429 = 0
    for m in models:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": parts}], "generationConfig": cfg}, timeout=300)
            if not r.ok:
                log(f"  brain: {m} answered {r.status_code}")
                if r.status_code in (429, 403):
                    n429 += 1
                    if n429 == len(models):
                        KEY_OUT.add(key)
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            m_ = re.search(r"\{.*\}", txt, re.S)
            if m_:
                return json.loads(m_.group(0))
        except Exception as e:
            log("  brain:", str(e)[:100])
    return None


def watch_one(mem, what, lang, key, models, log, today):
    """watch one much-watched video of our kind (not watched before) and learn its craft"""
    seen = mem.setdefault("watched", [])
    done = {w.get("id") for w in seen}
    cands = sorted(((vid, e) for vid, e in (mem.get("yt_seen") or {}).items()
                    if vid not in done and int(e.get("views") or 0) >= int(os.environ.get("BRAIN_MIN_VIEWS") or 3000)),
                   key=lambda kv: -int(kv[1].get("views") or 0))
    if not cands:
        return None
    vid, e = cands[0]
    pb = mem.get("playbook") or []
    parts = [{"fileData": {"fileUri": f"https://www.youtube.com/watch?v={vid}"},
              "videoMetadata": {"startOffset": "0s", "endOffset": "240s"}},
             {"text": WATCH_PROMPT.format(what=what, lang=lang, playbook="\n".join(f"- {x}" for x in pb) or "- (none yet)")}]
    ans = _gemini(parts, key, models, log, video=True)
    seen.append({"id": vid, "day": today, "views": e.get("views"), "ok": isinstance(ans, dict)})
    mem["watched"] = seen[-200:]
    if not isinstance(ans, dict):
        log("  brain: the video could not be studied today")
        return None
    note = {k: str(ans.get(k, ""))[:240] for k in ("hook", "pacing", "narrator", "sound", "visuals", "keeps_watching", "avoid")}
    note.update({"day": today, "views": e.get("views")})
    mem["craft"] = (mem.get("craft") or [])[-11:] + [note]
    new_pb = [str(x)[:200] for x in (ans.get("playbook") or []) if str(x).strip()][:6]
    if new_pb:
        mem["playbook"] = new_pb
        mem["playbook_day"] = today
    log(f"  brain: studied the craft of a much-watched video ({int(e.get('views') or 0):,} views) - playbook {len(new_pb)} rule(s)")
    return note


# ----------------------------------------------------------------------------------------- 4. Google suggestions
def google_suggest(mem, kind, lang, today, log):
    phrases = []
    for q in (SEEDS.get(kind) or {}).get(lang, [])[:5]:
        try:
            r = requests.get("https://suggestqueries.google.com/complete/search", timeout=15, headers=UA,
                             params={"client": "firefox", "q": q, "hl": lang, "gl": "in"})
            for s in (r.json()[1] if r.ok else [])[:8]:
                s = str(s).strip().lower()
                if s and s != q.lower():
                    phrases.append(s[:80])
        except Exception:
            continue
    if phrases:
        _count_days(mem.setdefault("google", {}), phrases, today)
    return len(phrases)


# ------------------------------------------------------------------------------------------------- 5. Wikipedia
def wiki_library(mem, kind, today, log):
    lib = mem.setdefault("library", [])
    if mem.get("wiki_day") and (_today() - dt.date.fromisoformat(mem["wiki_day"])).days < 7:
        return 0
    have, n = {x["url"] for x in lib}, 0
    for lang, q in WIKI.get(kind, []):
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php", headers=UA, timeout=20, params={
                "action": "query", "list": "search", "srsearch": q, "srlimit": 8, "format": "json"})
            for it in (r.json().get("query") or {}).get("search", []) if r.ok else []:
                url = f"https://{lang}.wikipedia.org/wiki/" + it["title"].replace(" ", "_")
                if url in have:
                    continue
                snip = re.sub(r"<[^>]+>", "", it.get("snippet", ""))[:200]
                lib.append({"title": it["title"][:100], "url": url, "snip": snip, "day": today, "offered": 0})
                have.add(url)
                n += 1
        except Exception:
            continue
    mem["library"] = lib[-250:]
    mem["wiki_day"] = today
    return n


# ---------------------------------------------------------------------------------------------- daily + rule
def daily(history, kind, lang, assets_dir, key, models, what, log=print):
    """once a day: learn and remember -> one Bengali line for the owner's daily message (or None)"""
    if os.environ.get("BRAIN") == "0":
        return None
    path = os.path.join(assets_dir, "brain.json")
    mem = _load(path)
    today = _today().isoformat()
    if mem.get("day") == today:
        return None
    got = {}
    for name, fn in (("yt", lambda: absorb_trends(mem, kind, lang, assets_dir, today)),
                     ("google", lambda: google_suggest(mem, kind, lang, today, log)),
                     ("wiki", lambda: wiki_library(mem, kind, today, log)),
                     ("own", lambda: mem.__setitem__("own", own_channel(history) or mem.get("own") or {}))):
        try:
            got[name] = fn()
        except Exception as e:
            log(f"  brain ({name}) skipped:", str(e)[:100])
    try:
        doc = (_load(os.path.join(assets_dir, "coach.json")).get("doctor") or {})
        les = mem.setdefault("lessons", [])
        for r in doc.get("rules") or []:
            if r not in [x["r"] for x in les]:
                les.append({"r": r, "day": doc.get("day", today)})
        mem["lessons"] = les[-20:]
    except Exception:
        pass
    note = None
    if key and models and os.environ.get("BRAIN_WATCH") != "0":
        try:
            note = watch_one(mem, what, "Bengali" if lang == "bn" else "Hindi", key, models, log, today)
        except Exception as e:
            log("  brain (watch) skipped:", str(e)[:100])
    mem["day"] = today
    _save(path, mem)
    yt_n, _tp = got.get("yt") or (0, 0)
    keep = [w for w, e in (mem.get("yt_words") or {}).items() if e.get("days", 0) >= 3][:5]
    line = (f"🧠 বটের মগজ: আজ YouTube-এর {yt_n}টা জনপ্রিয় ভিডিও, Google-এর {got.get('google') or 0}টা খোঁজ মনে রাখল"
            + (f", Wikipedia থেকে {got['wiki']}টা লোককথার বিষয়" if got.get("wiki") else "")
            + ("; একটা জনপ্রিয় ভিডিও দেখে গল্প বলার কায়দা শিখল" if note else "") + "।")
    if keep:
        line += " বারবার ফিরে আসছে: " + ", ".join(keep) + "।"
    return line


def rule(assets_dir, today_topics=()):
    """the long memory for the next story's brief ('' when there is nothing yet). Marks what it offered."""
    if os.environ.get("BRAIN") == "0":
        return ""
    path = os.path.join(assets_dir, "brain.json")
    mem = _load(path)
    if not mem:
        return ""
    today = _today()
    out = []
    words = sorted(((w, e) for w, e in (mem.get("yt_words") or {}).items()
                    if e.get("days", 0) >= 3 and e.get("last", "") >= (today - dt.timedelta(days=14)).isoformat()),
                   key=lambda kv: -kv[1]["days"])[:8]
    if words:
        out.append("Words that keep returning in the most watched titles of our kind, day after day (lasting viewer "
                   "interest, not a one-day spike): " + ", ".join(w for w, _e in words) + ".")
    gq = sorted(((q, e) for q, e in (mem.get("google") or {}).items() if e.get("days", 0) >= 2),
                key=lambda kv: -kv[1]["days"])[:5]
    if gq:
        out.append("What people keep typing into Google about this: " + "; ".join(q for q, _e in gq) + ".")
    fresh = [i for i in mem.get("ideas") or [] if i.get("day") != today.isoformat() and i.get("offered", 0) < 2
             and i["t"] not in today_topics and i.get("day", "") >= (today - dt.timedelta(days=21)).isoformat()]
    if fresh:
        pick = fresh[-2:]
        for i in pick:
            i["offered"] = i.get("offered", 0) + 1
        out.append("Remembered trend ideas from earlier days (use one only if it fits today's kind; our own story, "
                   "never a copy): " + " | ".join(i["t"] for i in pick) + ".")
    lib = [x for x in mem.get("library") or [] if x.get("offered", 0) < 1]
    if lib:
        x = lib[0]
        x["offered"] = 1
        out.append(f"Documented folklore subject you MAY use as background (Wikipedia: {x['title']} - {x['snip']}); "
                   "only the folk idea, our own characters and events, no claims beyond the source.")
    if mem.get("playbook"):
        out.append("STORYTELLING CRAFT learnt by watching much-watched videos of our kind (craft only): "
                   + " ".join(f"({k + 1}) {r}" for k, r in enumerate(mem["playbook"])))
    own = mem.get("own") or {}
    if own.get("best"):
        b = own["best"][0]
        out.append(f"Our own best recent video: '{b['title']}' ({b['views']} views"
                   + (f", {b['yt_pct']}% watched" if b.get("yt_pct") else "") + ") - keep what worked, do not repeat its story."
                   + (f" Our best kinds lately: {', '.join(own['best_kinds'])}." if own.get("best_kinds") else ""))
    if mem.get("drop_lessons"):                   # (autopilot: where viewers leave, line by line)
        out.append("Where OUR viewers leave (YouTube's retention laid over our own lines) - avoid this: "
                   + " ".join(f"- {r}" for r in mem["drop_lessons"]))
    if mem.get("growth_notes"):                   # (11 Dec 2026, growth_report: the platforms' own numbers, >= 5 a group)
        out.append("What OUR numbers show (patterns from enough episodes, not rules): "
                   + " ".join(f"- {r}" for r in mem["growth_notes"]))
    if mem.get("engine_notes"):                   # (16 Dec 2026, growth_engines: competitors, audience, length, ideas)
        out.append("The growth engines (search phrases, this week's most watched of our kind, our audience): "
                   + " ".join(f"- {r}" for r in mem["engine_notes"]))
    if mem.get("target_notes"):                   # (26 Dec 2026, target_gap: what the trending target video does better)
        out.append("What the TARGET (trending) video of our kind does better - take the CRAFT, never its plot / names / lines: "
                   + " ".join(f"- {r}" for r in mem["target_notes"]))
    if mem.get("own_patterns"):                   # (27 Dec 2026, own_data: what OUR numbers reward)
        out.append("What OUR channel's numbers reward (title words + length): " + " ".join(f"- {r}" for r in mem["own_patterns"]))
    gaps = [g for g in mem.get("gaps") or [] if g.get("offered", 0) < 2]
    if gaps:
        g = gaps[0]
        g["offered"] = g.get("offered", 0) + 1
        out.append(f"A CONTENT GAP (people search '{g['q']}' but few strong videos exist): if it fits today's kind, "
                   "make our story answer that search (our own original story).")
    les = [x["r"] for x in mem.get("lessons") or []
           if x.get("day", "") < (today - dt.timedelta(days=7)).isoformat()][-3:]
    if les:
        out.append("Older lessons from our own numbers, still valid: " + " ".join(f"- {r}" for r in les))
    if not out:
        return ""
    _save(path, mem)
    return "\nTHE BOT'S LONG MEMORY (weeks of our channel, YouTube, Google and Wikipedia):\n" + "\n".join(f"* {x}" for x in out) + "\n"


# ---------------------------------------------------------------------------------- Sundays: the two hand links
def weekly_links(history, assets_dir, yt_stats=None, log=print, force=False):
    """Sundays: the week's most watched full video (-> what to put in its end screen) and the most watched Short
    (-> which full video to link as its related video). Bengali lines or None."""
    if os.environ.get("WEEKLY_LINKS") == "0":
        return None
    now = dt.datetime.now(IST)
    path = os.path.join(assets_dir, "brain.json")
    mem = _load(path)
    if not force and (now.weekday() != 6 or mem.get("links_day") == now.date().isoformat()):
        return None
    week = [h for h in history if (_date(h) or now - dt.timedelta(days=99)) >= now - dt.timedelta(days=7)]
    older = [h for h in history[-90:] if h.get("youtube")]
    if not week:
        return None
    ids = list(dict.fromkeys([x for h in week for x in (h.get("youtube"), h.get("yt_short")) if x]
                             + [h["youtube"] for h in older[::-1]]))
    st = {}
    if yt_stats and ids:
        try:
            st = yt_stats(ids[:50]) or {}
        except Exception as e:
            log("  weekly links: YouTube numbers not read:", str(e)[:100])

    def views(vid, h=None):
        if vid in st:
            return int(st[vid].get("views") or 0)
        return int(((h or {}).get("stats") or {}).get("views") or 0) if h and vid == h.get("youtube") else 0

    fulls = sorted((h for h in week if h.get("youtube")), key=lambda h: -views(h["youtube"], h))
    shorts = sorted((h for h in week if h.get("yt_short")), key=lambda h: -views(h["yt_short"]))
    lines = ["🔗 এই সপ্তাহের ২টো হাতের কাজ (৫ মিনিট, ইচ্ছে হলে):"]
    if fulls:
        top = fulls[0]
        # the best OTHER video of the last weeks = what a viewer who finished the top video should see next
        nxt = max((h for h in older if h.get("youtube") != top["youtube"]),
                  key=lambda h: views(h["youtube"], h), default=None)
        lines += [f"১) সবচেয়ে বেশি দেখা ভিডিও: «{str(top.get('title', ''))[:70]}» ({views(top['youtube'], top):,} বার)",
                  f"   YouTube Studio-তে খুলুন: https://studio.youtube.com/video/{top['youtube']}/edit -> End screen ->"
                  + (f" ভিডিও দিন «{str(nxt.get('title', ''))[:60]}» (youtu.be/{nxt['youtube']})" if nxt else " 'Best for viewer'")
                  + " + Subscribe।"]
    if shorts:
        s = shorts[0]
        lines += [f"২) সবচেয়ে বেশি দেখা Short ({views(s['yt_short']):,} বার) - «{str(s.get('title', ''))[:60]}»",
                  f"   খুলুন: https://studio.youtube.com/video/{s['yt_short']}/edit -> Related video ->"
                  + (f" পুরো গল্প youtu.be/{s['youtube']}" if s.get("youtube") else " এই গল্পের পুরো ভিডিও") + "।"]
    if len(lines) == 1:
        return None
    mem["links_day"] = now.date().isoformat()
    _save(path, mem)
    return lines
