"""YOUTUBE MODEL - every video is modelled on what is most watched NOW (owner, 18 Dec 2026: "youtube theke golpo neben
ebar theke facebook r youtube e deoar jonno horror r cartoon ... sei golper video youtube theke dekhe sei golper
character sheet dekhbe, sei vabe sob banabe ... horror er sob category baad ... je character thakbe na sei character
toiri hobe, prottek time character unnoti kortei hobe").

For every slot of both bots (same file in both repos):
  1. SCOUT    - this week's TRENDING / hyped YouTube video of the bot's kind (views per day since upload) (horror: Bengali ghost-story cartoons;
                cartoon: Bengali / Hindi story cartoons), most views first, never one used before; the slots of one
                day take different videos.
  2. STUDY    - Gemini WATCHES it and writes the MODEL: the kind of premise, the story's structure (beats), the hook,
                the setting + era, the mood, the CHARACTER SHEET (every character: role, gender, age, build, height,
                skin, hair, face, clothes + colours, accessories, manner), the places, vehicles and props, the ghost's
                look (horror), why it is watched - and its plot in two lines (kept ONLY for the originality check).
  3. BRIEF    - the writer gets it as a STRICT model: the same kind of premise and structure, the same kinds of
                characters (ages, builds, looks from the sheet) in the same kinds of places - but OUR OWN plot,
                names, events, lines and ending. Every character of our story carries a full 'look' (age, build,
                hair, face, clothes, colours) so the night's Character Asset Builder builds / improves it
                (tvtoon/char_studio.py).
  4. GUARD    - the finished story is compared with the model's plot: too close -> written again once (YouTube's
                reused-content and Facebook's originality rules would take the channel's money away).
Both bots: no old categories / series / classics while this is on - only the big festivals keep their specials
(a story already running in parts is finished first). YT_MODEL=0 turns it off (repo variable)."""
import datetime as dt
import json
import os
import re

QUERIES = {
    "horror": ["bhuter golpo cartoon", "ভূতের গল্প কার্টুন", "bangla bhuter cartoon", "bengali horror cartoon story",
               "bhuter golpo animation", "rupkothar bhuter golpo", "bhoot wala cartoon"],
    "cartoon": ["bangla cartoon golpo", "বাংলা কার্টুন গল্প", "bengali moral stories cartoon", "hindi kahaniya cartoon",
                "rupkothar golpo cartoon", "thakurmar jhuli cartoon", "bangla funny cartoon golpo"],
}
KIND_OK = re.compile(r"(?i)cartoon|কার্টুন|animation|animated|golpo|গল্প|kahani|कहानी|bhut|bhoot|ভূত|भूत|rupkotha|"
                     r"রূপকথা|thakurmar|ঠাকুরমার|story|stories")
KIND_BAD = re.compile(r"(?i)natok|নাটক|telefilm|prank|vlog|\blive\b|news|খবর|\bsong\b|গান|music video|full movie|"
                      r"সিনেমা|trailer|reaction|podcast|waz|ওয়াজ|tiktok|\bdj\b|gameplay|minecraft|roblox|#?shorts?\b|"
                      r"\bgta\s?\d?|free ?fire|pubg|bgmi|\bgam(e|es|ing)\b|toca|meme|status|whatsapp|edit\b|"
                      r"#short|ytshorts|viral ?shorts?")
# (19 Dec 2026: a Hindi GTA Short was taken as the horror model because its title said "cartoon") - the KIND words a
# title MUST have, per bot, and the horror bot takes only Bengali videos
MUST = {
    "horror": re.compile(r"(?i)ভূত|ভৌতিক|ভয়|ভয়|পেত্নী|পেত্নি|শাকচুন্নি|ব্রহ্মদৈত্য|ডাইনি|অশরীরী|নিশির|মামদো|bhut|bhoot|"
                         r"horror|ghost|petni|daini|bhuter|bhoutik|vuter|bhuter|haunted|bhoutik"),
    "cartoon": re.compile(r"(?i)cartoon|কার্টুন|কার্টুন|animation|animated|golpo|গল্প|kahani|कहानी|kahaniya|rupkotha|"
                          r"রূপকথা|thakurmar|ঠাকুরমার|moral|story|stories"),
}
BENGALI = re.compile(r"(?i)[\u0980-\u09ff]|bangla|bengali|bengla|bangali")


def kind_ok(bot, title):
    t = str(title or "")
    if KIND_BAD.search(t) or not (MUST.get(bot) or MUST["cartoon"]).search(t):
        return False
    return bot != "horror" or bool(BENGALI.search(t))

STUDY_PROMPT = """You are the story editor, the character designer, the background artist and the storyboard artist of a
Bengali {kind} cartoon channel. WATCH this much-watched video from the start to the end. We will make OUR OWN NEW story modelled on it - we need its recipe, not its plot.
Answer ONLY JSON:
{{"premise_kind": "the KIND of premise in general words (e.g. 'a cart driver gives a stranger a ride at night and the
   stranger is a ghost')",
 "structure": ["beat 1 in general words", "beat 2", "... 8-12 beats"],
 "hook": "how the first 10 seconds grab", "setting": "village / town / forest ... and the time of day",
 "era": "modern / 1950s village / old zamindari times ...", "mood": "...", "pacing": "...",
 "characters": [{{"role": "cart driver / old stranger (the ghost) / tea seller / wife ...", "gender": "male/female",
   "age": 35, "build": "thin / average / stout / fat / muscular", "height": "short / average / tall",
   "skin": "fair / wheatish / brown / dark", "hair": "short black, side parted / bald / white bun ...",
   "face": "thin moustache / white beard / round face ...", "clothes": "red kurta, white lungi, checked gamchha on the
   shoulder", "colours": ["#hex", "#hex"], "accessories": "glasses, sacred thread ...", "manner": "how he moves / talks",
   "ghost_form": "only for a ghost: how its scary form looks - eyes, teeth, skin, clothes (no blood)"}}],
 "places": [{{"name": "roadside tea stall", "look": "EVERY visible part: thatched / tin roof, bamboo posts, clay oven,
   kettle, glass jars on a shelf, wooden bench, hanging lantern, its colours ..."}}, ...],
 "vehicles": [{{"name": "bullock cart", "look": "parts, shape, colours, the animals pulling it"}}],
 "props": [{{"name": "hurricane lantern", "look": "shape, colours"}}, ...],
 "look": "colours, outline thickness, shading, how full the backgrounds are",
 "backgrounds": [{{"place": "village road at night", "layers": "sky / far trees / mid huts / near bushes - what is in
   each", "colours": ["#hex", ...], "light": "moon / lanterns / ...", "moving": "what moves (rain, leaves, smoke ...)"}}],
 "board": [{{"t": "0:12", "shot": "wide / medium / close / over-the-shoulder / drone ...", "place": "...", "who": "...",
   "action": "what happens and how the people move", "camera": "still / pan / push-in ..."}}  (the first ~25 shots in
   order - how the video is filmed and acted)],
 "why_watched": "one line", "plot_two_lines": "its actual plot in two lines (only for our originality check)",
 "not_our_kind": false}}
Set "not_our_kind": true if the video is NOT a {kind} cartoon story at all (a game clip, a Short, a song, live action ...)."""

GUARD_PROMPT = """Two stories. A = a popular video's plot. B = our new story. Is B a copy or a close retelling of A (the
same chain of specific events, the same twist, the same names or lines)? Sharing only the general KIND of premise,
the structure or the kinds of characters is fine (that is our method).
A: {a}
B: {b}
Answer ONLY JSON: {{"too_close": true or false, "why": "one line"}}"""


def on():
    return os.environ.get("YT_MODEL", "1") != "0"


def _today():
    return (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")


def _load(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save(p, d):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _json(x):
    if isinstance(x, dict):
        return x
    m = re.search(r"\{.*\}", str(x or ""), re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


def hype(r):
    """how hot a video is now: its views per day since it went up (a 2-day-old video with 200k beats a 7-day-old one
    with 400k)"""
    v = int(r.get("views") or 0)
    m = re.search(r"(\d+)\s*day", str(r.get("age") or ""))
    days = int(m.group(1)) if m else 3
    return v / (days + 1) ** 0.9


def model_for(assets_dir, bot, slot_key, video_fn, trending=None, log=print):
    """the slot's MODEL (cached per slot): {id, title, views, blueprint} or None"""
    path = os.path.join(assets_dir, "yt_models.json")
    mem = _load(path)
    slots = mem.setdefault("slots", {})
    if (slots.get(slot_key) or {}).get("blueprint"):
        return slots[slot_key]
    used = set(mem.get("used") or [])
    rows = []
    try:
        if trending is None:
            import extras
            trending = extras.yt_trending
        rows = trending(bot, "bn", 25, QUERIES.get(bot) or QUERIES["horror"]) or []
    except Exception as e:
        log("  youtube model: search failed:", str(e)[:120])
    rows = [r for r in rows if r.get("id") and r["id"] not in used and kind_ok(bot, r.get("title"))]
    rows.sort(key=lambda r: -hype(r))                    # trending NOW: views per day since upload, not all-time views
    for r in rows[:3]:
        try:
            bp = _json(video_fn(r["id"], STUDY_PROMPT.format(kind="horror (ghost story)" if bot == "horror" else "story")))
        except Exception as e:
            log("  youtube model: watching failed:", str(e)[:120])
            bp = None
        used.add(r["id"])
        if isinstance(bp, dict) and bp.get("characters") and str(bp.get("not_our_kind", "")).lower() not in ("true", "1", "yes"):
            rec = {"id": r["id"], "title": str(r.get("title", ""))[:140], "views": r.get("views"), "day": _today(),
                   "blueprint": bp}
            slots[slot_key] = rec
            for k in sorted(slots)[:-40]:
                slots.pop(k, None)
            mem["used"] = sorted(used)[-600:]
            _save(path, mem)
            log(f"  youtube model: '{rec['title'][:70]}' ({int(rec['views'] or 0):,} views) - "
                f"{len(bp.get('characters') or [])} characters on its sheet")
            return rec
    mem["used"] = sorted(used)[-600:]
    _save(path, mem)
    log("  youtube model: no video could be studied for this slot - the usual way")
    return None


def _sheet_line(c):
    bits = [str(c.get(k)) for k in ("role", "gender") if c.get(k)]
    if c.get("age"):
        bits.append(f"age {c['age']}")
    for k in ("build", "height", "skin", "hair", "face", "clothes", "accessories", "manner", "ghost_form"):
        if c.get(k):
            bits.append(f"{k}: {c[k]}")
    return "; ".join(bits)


def rule(rec, bot="horror"):
    """the writer's STRICT model brief"""
    bp = (rec or {}).get("blueprint") or {}
    if not bp:
        return ""
    sheet = "\n".join(f"  - {_sheet_line(c)}" for c in (bp.get("characters") or [])[:10] if isinstance(c, dict))
    beats = "\n".join(f"  {i + 1}. {b}" for i, b in enumerate((bp.get("structure") or [])[:12]))
    return (f"\nTODAY'S MODEL - A STRICT RULE (the most watched {'ghost-story' if bot == 'horror' else 'story'} cartoon "
            f"on YouTube this week; our viewers love exactly this kind of video):\n"
            f"KIND OF PREMISE: {bp.get('premise_kind', '')}\nSETTING: {bp.get('setting', '')} | ERA: {bp.get('era', '')} | "
            f"MOOD: {bp.get('mood', '')} | PACING: {bp.get('pacing', '')}\nHOOK: {bp.get('hook', '')}\n"
            f"STRUCTURE (follow these beats in general):\n{beats}\n"
            f"CHARACTER SHEET (our story has characters of THESE kinds - same roles, genders, ages, builds and kind of "
            f"look; give each OUR OWN Bengali name):\n{sheet}\n"
            f"PLACES: {', '.join(_names(bp.get('places'))[:8])} | VEHICLES: "
            f"{', '.join(_names(bp.get('vehicles'))[:4])} | PROPS: {', '.join(_names(bp.get('props'))[:8])}\n"
            "WRITE OUR OWN NEW STORY: our own events, twist, names, lines and ending - never its plot, never its names "
            "or lines (a copy would be removed from YouTube and Facebook). In the story's characters list give EVERY "
            "character a full 'look': age, build, height, skin, hair, face, clothes with colours, accessories - like "
            "the sheet above (our artists build the characters from it).\n")


def _names(xs):
    return [str(x.get("name") if isinstance(x, dict) else x) for x in (xs or []) if x]


def record(assets_dir, vid):
    """the stored model record of a video id (for the set studio at video time)"""
    for rec in (_load(os.path.join(assets_dir, "yt_models.json")).get("slots") or {}).values():
        if isinstance(rec, dict) and rec.get("id") == vid:
            return rec
    return None


def too_close(rec, story, text_fn, log=print):
    """(bool, why) - is our story a copy of the model's plot?"""
    a = ((rec or {}).get("blueprint") or {}).get("plot_two_lines")
    if not a or not text_fn:
        return False, ""
    b = " ".join([str(story.get("title", ""))] + [str(ln.get("text", "")) for sc in (story.get("scenes") or [])
                                                   for ln in (sc.get("lines") or [])[:6] if isinstance(ln, dict)])[:5000]
    try:
        js = _json(text_fn(GUARD_PROMPT.format(a=a, b=b)))
    except Exception:
        js = None
    if isinstance(js, dict) and js.get("too_close"):
        log("  youtube model: our story is too close to the model -", str(js.get("why", ""))[:120])
        return True, str(js.get("why", ""))
    return False, ""


def board_text(rec, n=25):
    """the model's backgrounds + shot board, short, for our production designer (preprod.py)"""
    bp = (rec or {}).get("blueprint") or {}
    bgs = "; ".join(f"{b.get('place', '')}: {b.get('layers', '')} | light {b.get('light', '')} | moving {b.get('moving', '')}"
                    for b in (bp.get("backgrounds") or [])[:6] if isinstance(b, dict))
    shots = " / ".join(f"{b.get('shot', '')} {b.get('place', '')}: {b.get('action', '')} ({b.get('camera', '')})"
                       for b in (bp.get("board") or [])[:n] if isinstance(b, dict))
    return (f"REFERENCE BACKGROUNDS: {bgs}\nREFERENCE SHOT BOARD (how the much-watched video is filmed and acted - make "
            f"ours at least as rich): {shots}")[:5000] if (bgs or shots) else ""


def sheet_looks(rec):
    """the model's character sheet as look texts for the character studio"""
    out = []
    for c in ((rec or {}).get("blueprint") or {}).get("characters") or []:
        if isinstance(c, dict):
            out.append({"role": str(c.get("role", "")), "gender": c.get("gender"), "age": c.get("age"),
                        "look": _sheet_line(c), "ghost_form": c.get("ghost_form")})
    return out
