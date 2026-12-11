"""THE FRESHNESS DESK (owner, 11 Dec 2026: "golper style sob somoy unique hobe. Kokhono ekta golpo r ekta golper sathe
kono jaigai mil thakbe na ... Karon sob golpoi ek rokom lagche").

Why the stories felt alike (found in the last stories, 11 Dec 2026): Kurseong three times in two days; the same
constable and boatman in two stories of one day; every story at midnight in winter fog or a storm (the real
weather of a December night was forced into every story); a door knocked at night, a police outpost, a brass
object, a deadline at twelve, titles with 'সেই', 'শেষ', 'অভিশপ্ত', 'কুয়াশা', endings 'আজও ... ভেসে আসে'.

The desk reads the REAL recent stories (story DNA, the posted history and the other story written the same night)
and gives the writer ONE short, decisive brief that wins over every softer style hint:
  * what it must NOT use: the recent towns / places, the recent people's names, the elements that came back in two
    or more of the last 8 stories, the recent title words, the 'আজও ...' ending when it was used lately;
  * what THIS story is: its own time + weather, its own world (crowded city, small town, village, hills, sea ...),
    its own opening device and its own ending device - chosen from the date / slot AND never one of the last 6.
After writing, `stale()` counts what was used anyway; too much = the 1st AD writes the story again once.
FRESHNESS=0 switches the desk off."""
import datetime as dt
import os
import re
import unicodedata


def N(t):
    """one spelling for য়/ড়/ঢ় (typed composed or decomposed)"""
    return unicodedata.normalize("NFC", str(t or ""))

WEATHER_TIME = [
    "a blazing Baishakh afternoon with hot loo wind (bright daylight horror)",
    "a bright, sunny winter morning - fear in full daylight",
    "a monsoon noon with a steady downpour and flooded lanes",
    "a spring evening on the day of Dol / Holi, colours still on the walls",
    "a crowded Durga Puja night full of lights, dhak and people",
    "a wedding night with shehnai, lights and a full house",
    "dawn at a busy fish market",
    "a hot, humid power-cut evening in summer",
    "a clear moonlit night - no fog, no storm",
    "an autumn afternoon with kash flowers swaying",
    "a Chaitra fair evening with a giant wheel and stalls",
    "a Kalbaishakhi storm that breaks suddenly in the afternoon",
    "a quiet Sunday lunch-time in a joint family house",
    "a busy office day in a Kolkata high-rise",
]
WORLD = [
    "a crowded Kolkata metro / suburban train in rush hour", "a new high-rise flat complex", "a night-shift call centre",
    "a hospital canteen and lift", "a shopping mall after closing", "a small-town cinema hall", "a village pond and paddy",
    "a coastal fishing village", "a Purulia hill village", "a north-Bengal border town", "a college campus",
    "an old north-Kolkata para with narrow lanes", "a highway dhaba", "a river ferry ghat by day",
    "a school on exam day", "a pilgrim town (Tarapith / Nabadwip)",
]
OPENING = [
    "a phone call already in progress", "a child's strange question at dinner", "a small newspaper advertisement",
    "someone cooking a family recipe", "a WhatsApp voice note played aloud", "an exam hall", "a shraddha feast",
    "a game of cards among old friends", "a radio song request", "a doctor reading a strange report",
    "a lost-and-found notice", "a job interview", "a photograph being developed", "a quarrel over a property deed",
]
ENDING = [
    "a twist line of dialogue that changes everything", "the narrator's own quiet revelation",
    "a calm morning that reveals one wrong detail", "a letter found at the end", "a detail in a photograph",
    "a kind act that ends the haunting", "the ghost's own last words", "the hero chooses to stay", "a court verdict",
    "the same scene from the start, now understood", "a phone that rings again", "a child who knows the truth",
]
# elements that came back too often (the desk counts them in the last stories; 2+ of the last 8 = banned now)
ELEMENTS = {
    "fog": r"কুয়াশা|কুয়াশ|fog|mist",
    "storm / rain at night": r"ঝড়|দুর্যোগ|storm|cyclone",
    "midnight / twelve o'clock": r"মাঝরাত|মাঝ রাত|রাত বারোটা|বারোটা|midnight",
    "new-moon night": r"অমাবস্যা|amavas",
    "Agrahayan / late-autumn chill": r"অগ্রহায়ণ|অঘ্রাণ|agrahayan|কনকনে",
    "a police outpost / constable": r"থানা|কনস্টেবল|দারোগা|outpost|constable",
    "a train / station / last local": r"ট্রেন|স্টেশন|লোকাল|কামরা|প্ল্যাটফর্ম|train|station|railway",
    "a bell": r"ঘণ্টার শব্দ|ঘণ্টাধ্বনি|ঘণ্টা বাজ|ঘণ্টাটা|\bbells?\b",
    "a brass object": r"পিতল|পেতল|brass",
    "an old register / ledger": r"খাতা|ledger|register",
    "a telegram / ticket": r"টেলিগ্রাম|টিকিট|telegram|ticket",
    "a river sandbar / boatman": r"(?<![ঀ-৿])চর(?:ের|ে)?(?![ঀ-৿])|মাঝি|খেয়া|sandbar|boatman|\bchar\b",
    "a dak-bungalow / colonial bungalow": r"ডাকবাংলো|বাংলো|bungalow",
    "a hurricane lantern": r"হারিকেন|লণ্ঠন|lantern",
    "a knock on the door at night": r"কড়া নাড়|দরজায় ধাক্কা|knock",
    "a church / Anglo-Indian school": r"চার্চ|ফাদার|church|convent|boarding",
    "a curse": r"অভিশপ্ত|অভিশাপ|curse",
    "a tantrik": r"তান্ত্রিক|tantrik",
}
TITLE_WORDS_RAW = ["সেই", "শেষ", "অভিশপ্ত", "কুয়াশা", "রহস্য", "রাত", "অন্ধকার", "মাঝরাতে", "ছায়া", "প্রেত", "ডাক"]
TITLE_WORDS = [N(w) for w in TITLE_WORDS_RAW]
ELEMENTS = {k: N(v) for k, v in ELEMENTS.items()}
ECHO_END = r"আজও|এখনও .*ভেসে|আজও .*শোনা"


def on():
    return os.environ.get("FRESHNESS") != "0"


def _txt(e):
    return N(" ".join(str(e.get(k) or "") for k in ("title", "summary", "opening", "ending", "place", "reveal"))).lower()


def _places(e):
    found = set()
    s = str(e.get("place") or "") + " " + str(e.get("title") or "")
    generic = {"bengal", "west", "rural", "british", "victorian", "gothic", "indian", "kolkata", "the", "pitch",
               "dense", "late", "cold", "vintage", "night", "river", "old", "mystery", "outpost", "horror", "story",
               "ghost", "haunted", "dark", "winter", "summer", "monsoon", "village", "house", "school", "station",
               "a", "an", "set", "during", "along", "storm", "swept", "colonial", "railway", "himalayan"}
    for w in re.findall(r"\b[A-Z][a-z]{3,}(?:\s[A-Z][a-z]{2,})?\b", str(e.get("place") or "")):
        if not set(w.lower().split()) & generic:
            found.add(w)
    try:
        import thumb_story as TS
        for p in TS.PLACES:
            if p in s:
                found.add(p)
    except Exception:
        pass
    return found


def recent(db, history=None, n=8):
    """what the last n stories used (db = originality.load() entries, newest last)"""
    last = list(db or [])[-n:]
    for h in (history or [])[-n:]:
        if h.get("summary") and not any(str(x.get("title")) == str(h.get("title")) for x in last):
            last.append({"title": h.get("title", ""), "summary": h.get("summary", "")})
    last = last[-n:]
    count = {k: sum(1 for e in last if re.search(rx, _txt(e), re.I)) for k, rx in ELEMENTS.items()}
    places, names = set(), set()
    for e in last[-6:]:
        places |= _places(e)
        names |= set(e.get("names") or [])
    tw = {w: sum(1 for e in last if w in N(e.get("title"))) for w in TITLE_WORDS}
    echo = sum(1 for e in last[-3:] if re.search(ECHO_END, str(e.get("ending") or "")))
    used = {"weather": [e.get("_fresh", {}).get("weather") for e in last if e.get("_fresh")],
            "world": [e.get("_fresh", {}).get("world") for e in last if e.get("_fresh")],
            "opening": [e.get("_fresh", {}).get("opening") for e in last if e.get("_fresh")],
            "ending": [e.get("_fresh", {}).get("ending") for e in last if e.get("_fresh")]}
    return {"elements": sorted(k for k, c in count.items() if c >= 2), "places": sorted(places),
            "names": sorted(names), "title_words": sorted(w for w, c in tw.items() if c >= 2), "echo_end": echo >= 1,
            "used": used}


def _pick(seq, n, k, avoid):
    for step in range(len(seq)):
        c = seq[(n * k + 1 + step) % len(seq)]
        if c not in avoid:
            return c
    return seq[(n * k + 1) % len(seq)]


def choose(slot_key, rec):
    m = re.match(r"(\d{4}-\d{2}-\d{2})@(\d+)", str(slot_key or ""))
    d = dt.date.fromisoformat(m.group(1)) if m else dt.date.today()
    n = d.toordinal() * 3 + (int(m.group(2)) % 7 if m else 0)
    u = rec.get("used") or {}
    return {"weather": _pick(WEATHER_TIME, n, 5, set(u.get("weather", [])[-6:])),
            "world": _pick(WORLD, n, 7, set(u.get("world", [])[-6:])),
            "opening": _pick(OPENING, n, 3, set(u.get("opening", [])[-6:])),
            "ending": _pick(ENDING, n, 5, set(u.get("ending", [])[-6:]))}


def brief(slot_key, db, history=None, universe=False, series=False):
    """-> (english brief for the writer, the choices)  ('' when off)"""
    if not on():
        return "", {}
    rec = recent(db, history)
    ch = choose(slot_key, rec)
    places = [p for p in rec["places"] if not (universe and "কুয়াশাপুর" in p)]
    names = [] if series else rec["names"]
    lines = [
        "\nFRESHNESS DESK - A STRICT RULE (it wins over any softer style hint above where they clash). Our last "
        "stories started to feel alike; THIS story must feel like nothing we told before.",
        f"* Its time and weather: {ch['weather']}.",
        f"* Its world: {ch['world']} (unless the chosen subject / series makes that impossible - then an equally "
        "fresh world, never one of the places below).",
        f"* It opens with: {ch['opening']}.  It ends with: {ch['ending']}.",
    ]
    if places:
        lines.append("* NOT these towns / places (used in the last stories): " + ", ".join(places[:14]) + ".")
    if names:
        lines.append("* NOT these people's names (used in the last stories) - new names for everyone: "
                     + ", ".join(names[:20]) + ".")
    if rec["elements"]:
        lines.append("* NOT these elements, they came back in two or more of our last stories: "
                     + "; ".join(rec["elements"]) + ".")
    if rec["title_words"]:
        lines.append("* The title must NOT use: " + ", ".join(rec["title_words"]) + ".")
    if rec["echo_end"]:
        lines.append("* No 'আজও ... ভেসে আসে / শোনা যায়' echo ending this time.")
    lines.append("* Give at least one thing a listener has never met in a Bengali ghost story.")
    return "\n".join(lines) + "\n", {**ch, "banned": rec}


def stale(story, banned, universe=False, series=False):
    """what the finished story used anyway -> (score, reasons); score >= 3 = too stale (rewrite once)"""
    if not banned:
        return 0, []
    txt = " ".join([str(story.get("title") or ""), str(story.get("summary") or ""), str(story.get("setting") or ""),
                    str(story.get("ending_line") or "")])
    first = []
    for sc in (story.get("scenes") or [])[:1]:
        first += [str(ln.get("text") or "") for ln in (sc.get("lines") or [])[:4]]
    txt = N(txt)
    txt_l = N(txt + " " + " ".join(first)).lower()
    reasons, score = [], 0
    for k in banned.get("elements") or []:
        if re.search(ELEMENTS[k], txt_l, re.I):
            reasons.append(k)
            score += 1
    for p in banned.get("places") or []:
        if universe and "কুয়াশাপুর" in p:
            continue
        if p and N(p) in txt:
            reasons.append(f"place {p}")
            score += 2
    if not series:
        names = {str(c.get("name") or "") for c in story.get("characters") or []}
        same = names & set(banned.get("names") or [])
        if same:
            reasons.append("names " + ", ".join(sorted(same)))
            score += 2 * len(same)
    for w in banned.get("title_words") or []:
        if w in N(story.get("title")):
            reasons.append(f"title word {w}")
            score += 1
    return score, reasons
