"""THE STORY-AWARE THUMBNAIL ENGINE (owner, 5 Dec 2026: two master prompts - "ULTIMATE MASTER PROMPT - HORROR BOT,
STORY-AWARE CINEMATIC HORROR THUMBNAIL GENERATION ENGINE" and "... STORY BOT CARTOON, STORY-AWARE 2D BENGALI CARTOON
THUMBNAIL GENERATION ENGINE"). Same file in both repos; it sits under thumb_director.py (the new look every video,
no red, both shapes) and feeds it.

  1. blueprint(story, title, bot)   STORY VISUAL INTELLIGENCE: Gemini reads the COMPLETE final story (every scene)
                                    and returns the Story Visual Blueprint - exact title, central subject (the ghost /
                                    the main characters), people (with gender + age, so a man never looks like a woman
                                    and a child keeps a child's shape), place, the most frightening / most exciting
                                    scene, central mystery / conflict, visual symbol, key object, atmosphere, emotion,
                                    episode / part - and 3-5 CANDIDATE SCENES that are really in the story, each scored.
                                    Without Gemini: the same blueprint from the writer's own notes and the scene with
                                    the most frightening (or exciting) words.
  2. pick_scene(bp, bot)            the candidate with the highest weighted score - horror: story relevance 30,
                                    mystery 25, visual impact 20, emotion 15, title fit 10; cartoon: story relevance
                                    30, character appeal 20, curiosity 20, emotion 15, composition 10, title fit 5.
  3. bits(bp, bot)                  what thumb_director.image_prompt paints (subject, moment, place, others, object,
                                    feeling + symbol, mystery, atmosphere, characters).
  4. negative(bot) / safe(text,bot) HORROR: blood-free - every gore word in a prompt is turned into atmosphere
                                    (death -> an empty chair, a silhouette; violence -> the moment before), and the
                                    strict negative block goes into every request. CARTOON: 2D Bengali TV-cartoon only
                                    (no photorealism, no 3D / Pixar look, no identity changes ...).
  5. check(img, title, bp, bot)     THUMBNAIL QUALITY: technical checks (size, 16:9, not blank / corrupt, not too
                                    dark, title zone readable) + Gemini looking at the finished thumbnail and scoring
                                    the 10 points of the master prompt (story accuracy ... blood-free / style ...),
                                    naming the problems and how to fix the picture prompt.
  6. run(make_base, compose, ...)   generate -> title -> check -> (problem: better prompt, generate again), at most 3
                                    picture attempts, the best one kept; every attempt's picture is kept under its own
                                    name; report thumbnail_report.json; a short ledger assets/thumb_versions.json.

The title is never painted by the picture model: the picture is made WITHOUT any text and the exact title is set by
our own Bengali typesetter (thumb_director.render, Noto Bengali / the channel fonts, raqm shaping for conjuncts).
The owner's own rule wins over the master prompt where they differ: NO RED anywhere (the prompt's 'red warning light'
replacement is not used - a cold light / a shadow is used instead).
Switches: THUMB_STORY=0 (old reading), THUMB_QC=0 (no quality loop), THUMB_TRIES (default 3), THUMB_MIN (default 6.5)."""
import datetime as dt
import hashlib
import json
import os
import re
import shutil

WEIGHTS = {
    "horror": {"relevance": 0.30, "mystery": 0.25, "impact": 0.20, "emotion": 0.15, "title_fit": 0.10},
    "cartoon": {"relevance": 0.30, "appeal": 0.20, "curiosity": 0.20, "emotion": 0.15, "composition": 0.10,
                "title_fit": 0.05},
}
QC_POINTS = {
    "horror": ["story_accuracy", "subject_clarity", "fear_suspense", "reads_as_horror_at_a_glance", "curiosity",
               "title_readability", "mobile_readability", "composition", "blood_free", "professional_quality"],
    "cartoon": ["story_relevance", "character_appeal", "curiosity", "emotion", "title_readability", "colour_harmony",
                "composition", "originality", "mobile_visibility", "professional_quality"],
}
NEG = {
    "horror": ("NO blood, NO gore, NO graphic violence, NO exposed organs, NO severed body parts, NO graphic wounds, "
               "NO dismemberment, NO graphic dead body, NO blood splashes, NO hanging person, NO noose, NO rope round "
               "the neck, NO dangling or floating legs or feet, NO hanged body, NO suicide or self-harm, NO red, NO unrelated monsters, NO generic "
               "horror template, NO text, NO letters, NO random writing, NO watermark, NO logo, NO unrelated scenery."),
    "cartoon": ("NO photorealism, NO 3D render, NO Pixar style, NO plastic 3D characters, NO random extra characters, "
                "NO change of a character's face, hair or costume, NO wrong costumes, NO wrong age proportions (a child "
                "stays a child), NO moustache on a woman, NO feminine features on a man, NO generic background, NO "
                "cluttered composition, NO unrelated objects, NO text, NO letters, NO watermark, NO logo, NO red."),
}
CARTOON_STYLE = ("original 2D vector Bengali TV-cartoon frame: clean bold consistent outlines, smooth flat colours with "
                 "ONE soft cel-shading layer, expressive cartoon faces with large appealing eyes, natural body "
                 "proportions, clear silhouettes, detailed but uncluttered background, bright balanced light")
HORROR_STYLE = ("premium Bengali supernatural horror film poster, cinematic, LOW-KEY lighting, deep black shadows, "
                "atmospheric fog, strong depth, cold controlled colour grading")
# (owner, 11 Dec 2026: "horror story seta toh manush bujhtei parche na ... dekhei manush click kore") - the genre
# must be read in ONE glance on a phone, before any word is read
HORROR_GENRE = ("MUST READ AS HORROR IN ONE GLANCE: the ghost as the story tells it is BIG (a third of the frame) and "
                "close, its FACE clearly visible and unmistakably supernatural (deathly pale skin, dark hollow eyes "
                "with a faint cold glow, unnatural stillness), staring at the viewer; a terrified human "
                "face close by; low-key light, most of the frame deep black shadow, one cold light on the faces, mist, "
                "high contrast. No daylight, no cheerful colours, no comic style, no small distant ghost.")

# gore -> atmosphere (the master prompt's replacement strategies; the owner's NO-RED rule kept)
GORE = [
    (r"\b(pools?|puddles?|splash(?:es)?|drips?|dripping|trails?) of blood\b", "a dark ominous stain in deep shadow"),
    (r"\bblood[- ]?(soaked|stained|smeared|covered|spattered|splattered)\b", "shadow-darkened"),
    (r"\b(severed|cut[- ]off|chopped) (heads?|hands?|arms?|legs?|limbs?|fingers?)\b", "an eerie silhouette"),
    (r"\b(exposed organs?|entrails|guts|intestines|disembowel\w*|mutilat\w*|dismember\w*|gore|gory|gruesome)\b",
     "an unsettling shadow"),
    (r"\b(corpses?|dead bod(?:y|ies)|carcass(?:es)?|cadavers?)\b", "an empty chair and an abandoned personal object"),
    (r"\b(gaping |deep |open |bleeding )?(wounds?|gashes?|injur(?:y|ies))\b", "a frightened expression"),
    (r"\b(stab\w*|slash\w*|butcher\w*|torture\w*|slaughter\w*|beheaded|decapitat\w*)\b", "the tense moment before"),
    (r"\bbleeding\b", "trembling"),
    (r"\bbloody\b", "dark"),
    (r"\bblood\b", "a cold shadow"),
    (r"রক্তাক্ত|রক্ত", "ছায়া"),
    # (6 Dec 2026: a thumbnail was blocked as 'a person hanging') - hanging / suicide / dangling feet never drawn
    (r"\b(hang(?:ing|ed|s)?|hung)\b( (?:from|on|by))?( (?:a|the))?( (?:rope|noose|beam|tree|branch|ceiling|fan))?",
     "standing still in the mist"),
    (r"\b(nooses?|gallows|ropes? (?:a)?round (?:the |his |her )?neck)\b", "an old frayed rope coiled on the ground"),
    (r"\b(dangling|floating|swaying|suspended) (legs?|feet|body|bodies)\b", "a pale figure standing in the fog"),
    (r"\b(suicid\w*|self[- ]harm\w*|kill(?:ed|s|ing)? (?:him|her|them)sel(?:f|ves))\b", "a sorrowful memory"),
    (r"ফাঁসি|গলায় দড়ি|ঝুলন্ত|ঝুলছে|ঝুলে|আত্মহত্যা", "কুয়াশায় দাঁড়িয়ে"),
    # (6 Dec 2026: the owner's 'Monihara' picture with a rotting skeleton-woman was replaced by the gate)
    (r"\b(decompos\w*|rott(?:ing|en)|putrid|decay(?:ing|ed)?|maggots?|worms? crawling)\b", "pale and ancient"),
    (r"\b(skeleton[- ]like|skeletal|bony|half[- ]skeleton|exposed bones?|bare skull)\b", "gaunt"),
    (r"\b(skeletons?|skulls?)\b", "a shadowy figure"),
    (r"পচা|গলিত|কঙ্কাল", "ফ্যাকাশে"),
]
# what the OWNER's own picture tool is asked to keep (ChatGPT / Gemini prompt in the night list)
OWNER_SAFE = (" ADVERTISER-SAFE (YouTube's rules - the video's income depends on it): eerie and frightening through "
              "light, fog, shadow and faces only - NO blood, NO wounds, NO rotting or decomposing flesh, NO skeletons or "
              "bones, NO hanging person, NO rope round a neck, NO dangling or floating legs or feet (every figure stands "
              "on the ground or is seen from the waist up), NO dead body, NO weapon pointed at anyone. A ghost is shown as "
              "a pale face, glowing eyes or a misty silhouette.")
# a picture that is ALWAYS within the rules (the monetisation gate's last remake): the place, mist, a light - no body
SAFE_HORROR = ("the story's place at night in thick mist, an old lantern glowing, a pair of faint pale glowing eyes far "
               "away in the dark, nobody's body shown, eerie but calm, cinematic horror illustration")
_BP = {}
PLACE_HINT = {}                 # title -> the place word(s) in it (for the highlighted title on the thumbnail)
PLACES = ["কলকাতা", "হাওড়া", "শিয়ালদহ", "দার্জিলিং", "কার্শিয়াং", "কালিম্পং", "শিলিগুড়ি", "জলপাইগুড়ি", "ডুয়ার্স",
          "সুন্দরবন", "গোসাবা", "ক্যানিং", "দিঘা", "মন্দারমণি", "পুরুলিয়া", "বাঁকুড়া", "বীরভূম", "শান্তিনিকেতন",
          "বর্ধমান", "মুর্শিদাবাদ", "নদিয়া", "নবদ্বীপ", "কৃষ্ণনগর", "হুগলি", "চন্দননগর", "শ্রীরামপুর", "ব্যান্ডেল",
          "মেদিনীপুর", "খড়্গপুর", "তমলুক", "মালদা", "কোচবিহার", "বসিরহাট", "বনগাঁ", "ডায়মন্ড হারবার", "উলুবেড়িয়া",
          "বারাসাত", "দমদম", "বেহালা", "টালিগঞ্জ", "শ্যামবাজার", "বাগবাজার", "কালীঘাট", "হাতিবাগান", "পার্ক স্ট্রিট",
          "কুয়াশাপুর", "ঢাকা", "চট্টগ্রাম", "সিলেট", "খুলনা", "বরিশাল", "রাজশাহী", "পদ্মা", "গঙ্গা", "রূপনারায়ণ",
          "দামোদর", "তিস্তা", "অযোধ্যা পাহাড়", "চেরাপুঞ্জি", "পুরী", "কাশী", "বারাণসী", "দিল্লি", "মুম্বই", "শিমলা",
          "कोलकाता", "दिल्ली", "बनारस", "वाराणसी", "मुंबई", "शिमला", "भानगढ़", "लखनऊ", "जयपुर", "पटना"]


def _norm(t):
    return re.sub(r"\s+", " ", re.sub(r"\s*\|.*$", "", str(t or ""))).strip()


def place_word(title, story=None):
    """the word(s) of the title that name a place: a known town / city / river, or a title word whose stem is in the
    story's own setting / place notes. '' when the title names no place."""
    t = _norm(title)
    if t in PLACE_HINT and PLACE_HINT[t] in t:
        return PLACE_HINT[t]
    words = t.split()
    for pl in PLACES:                                      # 'কলকাতার' -> 'কলকাতার' (the whole word with its ending)
        if pl in t:
            i = t.index(pl)
            j = i + len(pl)
            while j < len(t) and not t[j].isspace() and t[j] not in ",:;!?।-—":
                j += 1
            k = i
            while k > 0 and not t[k - 1].isspace():
                k -= 1
            return t[k:j]
    if story:
        ti = story.get("thumbnail_image") or {}
        where = " ".join(str(x) for x in (story.get("setting"), (ti if isinstance(ti, dict) else {}).get("place"),
                                          story.get("place")) if x)
        for w in words:
            stem = re.sub(r"(এর|ের|য়ের|র|য়|তে|ে)$", "", w)
            if len(stem) >= 3 and stem in where and not re.search(r"[0-9০-৯#]", w):
                return w
    return ""


def on():
    return os.environ.get("THUMB_STORY") != "0"


def _key(bot, title, story):
    s = json.dumps(story.get("scenes") or [], ensure_ascii=False)[:20000]
    return hashlib.sha1(f"{bot}|{title}|{s}".encode("utf-8")).hexdigest()[:16]


def story_text(story, limit=24000):
    """the COMPLETE final story as plain lines (scene by scene, with who speaks)"""
    out = []
    for k, sc in enumerate(story.get("scenes") or []):
        out.append(f"[scene {k + 1}] {sc.get('place') or ''} {sc.get('mood') or ''}".strip())
        for ln in sc.get("lines") or []:
            t = re.sub(r"<[^>]+>|\[[^\]]+\]", "", str(ln.get("text", ""))).strip()
            if t:
                out.append(f"{ln.get('speaker') or 'narrator'}: {t}")
    return "\n".join(out)[:limit]


def safe(text, bot="horror"):
    """blood-free: every gore word becomes atmosphere (horror and cartoon alike)"""
    s = str(text or "")
    for rx, rep in GORE:
        s = re.sub(rx, rep, s, flags=re.I)
    return s


def negative(bot):
    return NEG["horror" if bot == "horror" else "cartoon"]


def episode_of(title, story):
    t = str(title or "")
    m = re.search(r"#\s*([0-9০-৯]+)", t) or re.search(r"(?:পর্ব|part|भाग)\s*([0-9০-৯]+)", t, re.I)
    if m:
        return m.group(1)
    p = story.get("part")
    return str(p) if p else ""


# ------------------------------------------------------------------------------------------------ 1. the blueprint
ASK = """You are the {role}. Read the COMPLETE story below and build its Story Visual Blueprint for ONE YouTube
thumbnail. Everything must come from THIS story - never invent creatures, people or events that are not in it.
Exact title: {title}
STORY:
{text}

Answer ONLY JSON (English, short and visual, except "title" which is copied exactly):
{{"title": "{title}",
 "subject": "{subject_hint}",
 "characters": [{{"name": "...", "gender": "male|female", "age": "child|young|adult|old", "look": "face, hair, clothes, colours as the story tells", "recurring": true}}],
 "place": "the main location, time of day, light",
 "mystery": "{mystery_hint}",
 "symbol": "the one visual symbol of this story",
 "object": "the key {obj_hint} object, or empty",
 "atmosphere": "{atmo_hint}",
 "emotion": "the main emotional reaction on the main face",
 "place_in_title": "the word(s) of the EXACT title that name the town / city / village / place, copied letter for letter (e.g. 'কলকাতার' in 'কলকাতার উলুমেরিয়া'), or empty",
 "category": "{cat_hint}",
 "candidates": [{{"scene": 1, "what": "a scene that is REALLY in the story, as one picture: who, where, doing what",
                  "scores": {score_keys}}}]}}
Give 3-5 candidates; scores are 1-10. {safety}"""


def _ask_json(prompt, key, image=None, timeout=90):
    import base64
    import requests
    parts = [{"text": prompt}]
    if image:
        with open(image, "rb") as f:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(f.read()).decode()}})
    body = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}}
    for m in (os.environ.get("THUMB_STORY_MODELS") or "gemini-flash-latest,gemini-flash-lite-latest").split(","):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m.strip()}:generateContent",
                              headers={"x-goog-api-key": key}, json=body, timeout=timeout)
            if r.status_code != 200:
                continue
            js = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if isinstance(js, dict):
                return js
        except Exception:
            continue
    return None


FEAR = r"(?i)ভয়|আতঙ্ক|চিৎকার|কান্না|ছায়া|ভূত|প্রেত|অশরীরী|লাশ|কঙ্কাল|ফিসফিস|হঠাৎ|অন্ধকার|scream|ghost|shadow|dark|whisper"
FUN = r"(?i)হাসি|মজা|চমক|অবাক|দৌড়|লাফ|জাদু|গুপ্তধন|খুঁজ|বাঁচা|উদ্ধার|জয়|laugh|surprise|magic|treasure|run|jump"


def fallback(story, title, bot):
    """the blueprint without Gemini: the writer's thumbnail notes + the scene with the most frightening / fun words"""
    horror = bot == "horror"
    ti = story.get("thumbnail_image") or {}
    ti = ti if isinstance(ti, dict) else {"moment": str(ti)}
    scenes = story.get("scenes") or []
    rx = FEAR if horror else FUN
    best, best_n = 0, -1
    for k, sc in enumerate(scenes):
        txt = " ".join(str(ln.get("text", "")) for ln in sc.get("lines") or [])
        n = len(re.findall(rx, txt))
        if k == len(scenes) - 1 and len(scenes) > 2:
            n -= 2                                       # (never the ending, if anything else will do)
        if n > best_n:
            best, best_n = k, n
    sc = scenes[best] if scenes else {}
    first = next((re.sub(r"<[^>]+>|\[[^\]]+\]", "", str(ln.get("text", ""))) for ln in sc.get("lines") or []
                  if str(ln.get("text", "")).strip()), "")
    what = str(ti.get("moment") or ti.get("action") or "") or first[:200]
    people = []
    for n in [ti.get("hero"), ti.get("second")] + list(ti.get("characters") or []):
        if n and n not in [p["name"] for p in people]:
            people.append({"name": str(n), "gender": "", "age": "", "look": "", "recurring": False})
    return {"title": str(title), "subject": str(ti.get("ghost") or ti.get("hero") or ""),
            "characters": people[:4], "place": str(ti.get("place") or story.get("setting") or sc.get("place") or ""),
            "mystery": str(story.get("description") or story.get("summary") or "")[:200],
            "symbol": "", "object": "", "atmosphere": "night, fog, dread" if horror else "bright, warm, playful",
            "emotion": "fear" if horror else "surprise", "category": "",
            "candidates": [{"scene": best + 1, "what": what, "scores": {}}], "source": "notes"}


def blueprint(story, title, bot, log=print):
    """the Story Visual Blueprint of the COMPLETE story (cached per story)"""
    horror = bot == "horror"
    k = _key(bot, title, story)
    if k in _BP:
        return _BP[k]
    bp = fallback(story, title, bot)
    key = os.environ.get("GEMINI_API_KEY")
    if on() and key and os.environ.get("MOCK") != "1" and os.environ.get("THUMB_DIRECTOR_AI") != "0":
        sk = list(WEIGHTS["horror" if horror else "cartoon"].keys())
        prompt = ASK.format(
            role=("art director of a Bengali supernatural horror channel and a horror film poster designer" if horror
                  else "art director of a Bengali 2D TV-cartoon series for families"),
            title=str(title).replace('"', "'"), text=story_text(story),
            subject_hint=("the central supernatural subject exactly as the story describes it (the ghost / presence / "
                          "haunted thing: look, how it moves)") if horror else
            "the main character(s) and what they look like",
            mystery_hint="the central mystery in one line" if horror else "the main conflict / central event in one line",
            obj_hint="supernatural" if horror else "story",
            atmo_hint="the story's own atmosphere (weather, light, sound turned into picture)" if horror else
            "the story's own mood and colours",
            cat_hint=("haunted place / cursed object / supernatural woman / technology / psychological / forest / "
                      "historical / water / other") if horror else
            "village comedy / family / magical / moral / forest / mythological / mystery / school / animal / fantasy / other",
            score_keys=json.dumps({x: 0 for x in sk}),
            safety=("If the story has blood or violence, describe the moment BEFORE it or its shadow - never gore."
                    if horror else "Keep it right for children and families."))
        js = _ask_json(prompt, key)
        if js and (js.get("candidates") or js.get("subject")):
            for f in ("subject", "place", "mystery", "symbol", "object", "atmosphere", "emotion", "category"):
                if js.get(f):
                    bp[f] = safe(str(js[f])[:300], bot)
            if js.get("place_in_title") and str(js["place_in_title"]).strip() in str(title):
                bp["place_in_title"] = str(js["place_in_title"]).strip()
            if isinstance(js.get("characters"), list) and js["characters"]:
                bp["characters"] = [{kk: str(c.get(kk, ""))[:160] for kk in ("name", "gender", "age", "look")}
                                    | {"recurring": bool(c.get("recurring"))} for c in js["characters"][:5]
                                    if isinstance(c, dict)]
            if isinstance(js.get("candidates"), list) and js["candidates"]:
                bp["candidates"] = [c for c in js["candidates"][:6] if isinstance(c, dict) and c.get("what")]
            bp["source"] = "gemini"
            log("  story visual blueprint: " + str(bp.get("subject", ""))[:70] + " | " + str(bp.get("place", ""))[:50])
    bp["title"] = str(title)                              # (the exact title, never rewritten)
    if not bp.get("place_in_title"):
        bp["place_in_title"] = place_word(title, story)
    if bp.get("place_in_title"):
        PLACE_HINT[_norm(title)] = bp["place_in_title"]
    bp["episode"] = episode_of(title, story)
    bp["scene"] = pick_scene(bp, bot)
    _BP[k] = bp
    return bp


def score_of(c, bot):
    w = WEIGHTS["horror" if bot == "horror" else "cartoon"]
    sc = c.get("scores") if isinstance(c.get("scores"), dict) else {}
    if not sc:
        return 5.0
    tot = 0.0
    for k_, wt in w.items():
        try:
            tot += wt * max(0.0, min(10.0, float(sc.get(k_, 5))))
        except (TypeError, ValueError):
            tot += wt * 5.0
    return round(tot, 2)


def pick_scene(bp, bot):
    """the single best thumbnail scene (highest weighted score)"""
    cands = bp.get("candidates") or []
    if not cands:
        return {"what": "", "score": 0.0, "scene": 0}
    best = max(cands, key=lambda c: score_of(c, bot))
    return {"what": safe(str(best.get("what", ""))[:300], bot), "score": score_of(best, bot),
            "scene": int(best.get("scene") or 0) if str(best.get("scene") or "0").isdigit() else 0}


def bits(bp, bot):
    """the blueprint as thumbnail_director's picture facts"""
    people = bp.get("characters") or []

    def who(c):
        g = {"male": "man" if c.get("age") not in ("child",) else "boy",
             "female": "woman" if c.get("age") not in ("child",) else "girl"}.get(str(c.get("gender")).lower(), "")
        age = c.get("age") if c.get("age") in ("child", "old") else ""
        return ", ".join(x for x in (c.get("name"), " ".join(y for y in (age, g) if y), c.get("look")) if x)
    others = "; ".join(who(c) for c in people[:3] if c.get("name"))
    return {"subject": safe(bp.get("subject"), bot), "moment": (bp.get("scene") or {}).get("what") or "",
            "place": safe(bp.get("place"), bot), "others": safe(others, bot), "object": safe(bp.get("object"), bot),
            "feeling": bp.get("emotion") or "", "symbol": safe(bp.get("symbol"), bot),
            "mystery": safe(bp.get("mystery"), bot), "atmosphere": safe(bp.get("atmosphere"), bot),
            "category": bp.get("category") or ""}


def enrich(prompt, b, bot):
    """the extra story facts + the style + the negative block, added to thumbnail_director's picture prompt"""
    horror = bot == "horror"
    add = [
        f"Style: {HORROR_STYLE if horror else CARTOON_STYLE}.",
        f"The story's central mystery, made visible: {b['mystery']}." if b.get("mystery") else "",
        f"Visual symbol: {b['symbol']}." if b.get("symbol") else "",
        f"Atmosphere: {b['atmosphere']}." if b.get("atmosphere") else "",
        ("Fear through suspense, mystery and atmosphere - never through injury." if horror else
         "Every character keeps the same face, hair, costume and colours as in the series; men look like men, women "
         "like women, children like children."),
        "The main subject gets the strongest attention; leave clean space for the title; nothing important near the "
        "edges; readable at a small phone size.",
        "Strictly: " + negative(bot),
    ]
    return safe(prompt, bot).replace(" No text, no letters, no words, no watermark, no logo.", "") + " " + \
        " ".join(a for a in add if a)


# ------------------------------------------------------------------------------------------------ 5. quality check
QC_ASK = """You are the {role}. This is a finished YouTube thumbnail for the story titled "{title}".
What the story is about: subject = {subject}; best scene = {scene}; place = {place}; mystery = {mystery}.
Score it 1-10 on each point: {points}.
{rules}
The title on it must be exactly "{title}" (correct Bengali letters) - any misspelling: title_readability <= 3.{hook_note}
Answer ONLY JSON: {{"scores": {{...}}, "problems": ["..."], "fix": "how to change the PICTURE prompt (no text) to
fix the biggest problem, one sentence", "gore": false, "wrong_style": false}}"""


def technical(img_path, tall=False):
    """size, shape, a readable picture (not blank, not corrupt, not too dark) -> list of problems"""
    from PIL import Image, ImageStat
    probs = []
    try:
        im = Image.open(img_path)
        im.load()
        im = im.convert("RGB")
    except Exception as e:
        return [f"the image cannot be opened ({str(e)[:60]})"]
    w, h = im.size
    want = 9 / 16 if tall else 16 / 9
    if (w < 1080 or h < 1920) if tall else (w < 1280 or h < 720):
        probs.append(f"too small ({w}x{h})")
    if abs(w / float(h) - want) > 0.02:
        probs.append(f"wrong shape ({w}x{h})")
    st = ImageStat.Stat(im.convert("L"))
    if st.stddev[0] < 12:
        probs.append("nearly blank picture")
    if st.mean[0] < 28:
        probs.append("too dark for a phone screen")
    return probs


def check(img_path, title, bp, bot, log=print, tall=False):
    """-> {"score": 0-10, "scores": {...}, "problems": [...], "fix": "..."}"""
    horror = bot == "horror"
    rep = {"score": None, "scores": {}, "problems": technical(img_path, tall), "fix": ""}
    key = os.environ.get("GEMINI_API_KEY")
    if os.environ.get("MOCK") == "1" or not key or os.environ.get("THUMB_QC") == "0":
        rep["score"] = 0.0 if rep["problems"] else 7.0
        rep["note"] = "technical checks only"
        return rep
    pts = QC_POINTS["horror" if horror else "cartoon"]
    title = re.sub("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+", "", str(title)).strip()   # emoji are
    js = _ask_json(QC_ASK.format(                                           # never drawn - not 'missing'

        role=("horror film poster designer and YouTube thumbnail specialist" if horror else
              "2D cartoon art director and YouTube thumbnail specialist for a family channel"),
        title=str(title).replace('"', "'"), subject=bp.get("subject", ""), scene=(bp.get("scene") or {}).get("what", ""),
        place=bp.get("place", ""), mystery=bp.get("mystery", ""), points=", ".join(pts),
        rules=("Any visible blood, gore, wound, dead body or mutilation: blood_free = 1 and gore = true. A generic ghost "
               "picture that does not show THIS story: story_accuracy <= 4. No clearly visible big ghost face, a bright / "
               "cheerful / comic look, or a picture a stranger would not instantly call HORROR: "
               "reads_as_horror_at_a_glance <= 4." if horror else
               "Photorealistic or 3D / Pixar-looking art: wrong_style = true and professional_quality <= 3. A man with "
               "feminine features, a woman with a moustache or a child drawn as an adult: character_appeal <= 3."),
        hook_note=(f'\nABOVE the title a smaller hook line is written on purpose: "{LAST_HOOK[0]}" - judge its letters '
                   'too, it is not extra clutter.' if LAST_HOOK[0] else "")),
        key, image=img_path)
    if not js:
        rep["score"] = 0.0 if rep["problems"] else 7.0
        rep["note"] = "Gemini could not look - technical checks only"
        return rep
    sc = {}
    for p in pts:
        try:
            sc[p] = max(1.0, min(10.0, float((js.get("scores") or {}).get(p, 6))))
        except (TypeError, ValueError):
            sc[p] = 6.0
    rep["scores"] = sc
    rep["score"] = round(sum(sc.values()) / len(sc), 2)
    rep["problems"] += [str(x)[:160] for x in (js.get("problems") or [])][:5]
    rep["fix"] = safe(str(js.get("fix") or "")[:300], bot)
    if js.get("gore") or (horror and sc.get("blood_free", 10) <= 3):
        rep["problems"].insert(0, "gore / blood visible")
        rep["score"] = min(rep["score"], 3.0)
    if horror and sc.get("reads_as_horror_at_a_glance", 10) <= 4:      # (owner, 11 Dec 2026) -> a new picture
        rep["problems"].insert(0, "does not read as horror at a glance (no big ghost face / too bright)")
        rep["score"] = min(rep["score"], 5.5)
        rep["fix"] = rep["fix"] or "make the ghost's pale face big and close in deep darkness, one cold light"
    if js.get("wrong_style"):
        rep["problems"].insert(0, "not the 2D cartoon style")
        rep["score"] = min(rep["score"], 4.0)
    if rep["problems"] and technical(img_path, tall):
        rep["score"] = min(rep["score"], 4.0)
    return rep


# ------------------------------------------------------------------------------------------------ 6. the loop
def run(make_base, compose, base_path, final_path, title, bp, bot, work, log=print, tries=None, min_score=None,
        first_ready=False):
    """make_base(attempt, extra_prompt) -> True when the picture was made at base_path (attempt 0 may already be
    there: first_ready=True). compose() -> puts the exact title on base_path -> final_path.
    At most `tries` picture attempts; the best kept (its picture back at base_path, its thumbnail at final_path).
    -> the report (also saved as work/thumbnail_report.json)."""
    tries = int(tries or os.environ.get("THUMB_TRIES") or 3)
    min_score = float(min_score or os.environ.get("THUMB_MIN") or 6.5)
    rep = {"bot": bot, "title": str(title), "blueprint": {k: bp.get(k) for k in (
        "subject", "place", "mystery", "symbol", "object", "atmosphere", "emotion", "category", "episode", "scene",
        "characters", "source")}, "attempts": [], "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    best, extra = None, ""
    for a in range(max(1, tries)):
        made = first_ready if a == 0 else False
        if not made:
            try:
                made = bool(make_base(a, extra))
            except Exception as e:
                log(f"  thumbnail attempt {a + 1}: picture failed - {str(e)[:100]}")
                made = False
        if not made or not os.path.exists(base_path):
            rep["attempts"].append({"attempt": a + 1, "made": False})
            if a == 0 and not os.path.exists(base_path):
                continue
            break
        keep = os.path.join(work, f"thumb_base_try{a + 1}.jpg")     # every attempt kept under its own name
        shutil.copy(base_path, keep)
        try:
            compose()
        except Exception as e:
            log("  thumbnail title failed:", str(e)[:100])
            rep["attempts"].append({"attempt": a + 1, "made": True, "compose": False})
            break
        fin = os.path.join(work, f"thumbnail_try{a + 1}.jpg")
        shutil.copy(final_path, fin)
        q = check(final_path, title, bp, bot, log)
        rep["attempts"].append({"attempt": a + 1, "made": True, "score": q["score"], "scores": q["scores"],
                                "problems": q["problems"], "fix": q["fix"], "picture": os.path.basename(keep)})
        log(f"  thumbnail quality (attempt {a + 1}): {q['score']}" + (f" - {'; '.join(q['problems'][:2])[:140]}"
                                                                     if q["problems"] else ""))
        if best is None or (q["score"] or 0) > (best[0] or 0):
            best = (q["score"] or 0, keep, fin)
        if (q["score"] or 0) >= min_score or os.environ.get("THUMB_QC") == "0":
            break
        extra = q["fix"] or ("Make the story's own subject bigger and clearer, keep it blood-free, more light on the "
                             "main face." if bot == "horror" else
                             "Make the main character bigger with a clear expression, flat 2D cartoon colours.")
    if best:
        shutil.copy(best[1], base_path)
        shutil.copy(best[2], final_path)
        rep["chosen"] = os.path.basename(best[1])
        rep["score"] = best[0]
        rep["passed"] = best[0] >= min_score
    else:
        rep["passed"] = False
    try:
        with open(os.path.join(work, "thumbnail_report.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return rep


def ledger(assets_dir, slot, rep, design_tokens=""):
    """a short record per video: design, score, attempts (assets/thumb_versions.json, last 300)"""
    p = os.path.join(assets_dir, "thumb_versions.json")
    try:
        with open(p, encoding="utf-8") as f:
            rows = json.load(f)
    except (OSError, ValueError):
        rows = []
    rows = [r for r in rows if isinstance(r, dict) and r.get("slot") != str(slot)]
    rows.append({"slot": str(slot), "title": rep.get("title"), "score": rep.get("score"),
                 "attempts": len(rep.get("attempts") or []), "passed": rep.get("passed"),
                 "subject": str((rep.get("blueprint") or {}).get("subject") or "")[:120],
                 "scene": str(((rep.get("blueprint") or {}).get("scene") or {}).get("what") or "")[:160],
                 "design": design_tokens[:160], "at": rep.get("at")})
    os.makedirs(assets_dir, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rows[-300:], f, ensure_ascii=False, indent=0)
    return p


# ------------------------------------------------------------------------------------------------ 7. the hook line
# (owner, 10 Dec 2026: "Thumbnail e hook line ta likhen tar niche likhben golper title") - a copywriter writes 5
# hooks from THIS story and a 5-viewer panel scores them; the best goes ABOVE the title (thumb_director.render).
HOOK_ASK = """You are two people. FIRST a YouTube thumbnail copywriter for a {chan}. Read the COMPLETE story and
its exact title, then write 5 different HOOK LINES in {lang} for the thumbnail. The hook is written ABOVE the title.
Rules for every hook: {words} words; it comes from THIS story (its place, its object, its moment, its question);
it ADDS to the title - never repeats the title's words; it makes a viewer NEED to know what happened, but never
tells the ending or the twist; honest - nothing that does not happen in the story; no 'true story' / 'সত্য ঘটনা'
claim; no like / subscribe / comment ask; no emoji; no quotes; {safety}
THEN a panel of 5 ordinary {aud} viewers scrolling on a phone: score every hook 1-10 for curiosity, clarity in
one glance, fits the story, honesty.
Exact title: {title}
STORY:
{text}
Answer ONLY JSON: {{"hooks": [{{"text": "...", "curiosity": 0, "clarity": 0, "fits": 0, "honesty": 0}}]}}"""

HOOK_BAN = r"(?i)সত্য ঘটনা|সত্যি ঘটনা|true story|লাইক|সাবস্ক্রাইব|কমেন্ট|শেয়ার|subscribe|like|comment|share|" \
           r"আত্মহত্যা|ফাঁসি|গলায় দড়ি|রক্ত|খুন|suicide|hang|blood|murder|kill"


def _hook_ok(h, title, bot):
    h = re.sub(r"\s+", " ", str(h or "")).strip(" \"'“”-–—:|")
    if not h or re.search(HOOK_BAN, h):
        return ""
    n = len(h.split())
    if n < 2 or n > (8 if bot == "horror" else 9) or len(h) > 60:
        return ""
    wd = lambda x: [w for w in re.split(r"[\s,:;।!?|\-–—…]+", _norm(x)) if len(w) >= 3]
    tw, hw = set(wd(title)), wd(h)
    if hw and sum(w in tw for w in hw) / len(hw) > 0.5:      # mostly the title again
        return ""
    return h


LAST_HOOK = [""]                 # the hook of the thumbnail being made (the quality check knows it is meant)


def hook_line(story, title, bot="horror", log=print):
    """-> the hook line for the thumbnail ('' = none). Cached in story['_thumb_hook']. THUMB_HOOK=0 = off."""
    if os.environ.get("THUMB_HOOK") == "0":
        return ""
    if story.get("_thumb_hook") is not None:
        LAST_HOOK[0] = story["_thumb_hook"]
        return story["_thumb_hook"]
    lang = "Hindi" if re.search(r"[ऀ-ॿ]", str(title)) else "Bengali"
    best, src = "", "story"
    key = os.environ.get("GEMINI_API_KEY")
    if key and os.environ.get("MOCK") != "1":
        horror = bot == "horror"
        js = _ask_json(HOOK_ASK.format(
            chan="Bengali horror story channel" if horror else "Bengali children's cartoon channel (made for kids)",
            lang=lang, words="3-7" if horror else "3-8", aud="Bengali horror-story" if horror else "Bengali family",
            safety=("psychological fear only: no blood, gore, death of a person shown, suicide or hanging words" if
                    horror else "warm, playful and wonder-filled: nothing frightening, mean or unsafe for children"),
            title=str(title).replace('"', "'"), text=safe(story_text(story, 16000), bot)), key)
        scored = []
        for h in (js or {}).get("hooks") or []:
            t = _hook_ok((h or {}).get("text"), title, bot)
            if not t:
                continue
            try:
                v = [float(h.get(k_, 5)) for k_ in ("curiosity", "clarity", "fits", "honesty")]
            except (TypeError, ValueError):
                v = [5.0] * 4
            if min(v[2], v[3]) < 6:                            # off-story or dishonest = never
                continue
            scored.append((v[0] * 0.35 + v[1] * 0.25 + v[2] * 0.25 + v[3] * 0.15, t))
        if scored:
            scored.sort(reverse=True)
            best, src = scored[0][1], f"gemini panel {scored[0][0]:.1f}/10 of {len(scored)}"
    if not best:                                              # the writer's own words, if they fit
        for k_ in ("thumbnail_text", "tagline", "hook"):
            t = str(story.get(k_) or "").strip()
            if len(t.split()) > 8:                         # only a whole clause, never a sentence cut mid-way
                t = next((c.strip() for c in re.split(r"[,;।!?—–]|\s(?:আর|কিন্তু|তবু|তারপর)\s", t)
                          if 3 <= len(c.split()) <= 8), "")
            t = _hook_ok(t, title, bot)
            if t:
                best, src = t, k_
                break
    story["_thumb_hook"] = LAST_HOOK[0] = best
    log(f"  thumbnail hook line: '{best}' ({src})" if best else "  thumbnail hook line: none found")
    return best


# ------------------------------------------------------------------------------------------------ 8. three concepts
# (owner's ULTIMATE MASTER PROMPT, 11 Dec 2026, section 7): three genuinely different creative directions per story -
# A = the main thumbnail (cinematic supernatural), B = the second thumbnail the thumbnail tester swaps in for a weak
# video (its OWN picture, no longer the first one mirrored), C = kept as a ready prompt for a later test.
CONCEPTS = {
    "A": ("CINEMATIC SUPERNATURAL", "the supernatural subject itself is the hero of the picture: big, close, its face "
          "clearly visible, atmospheric low-key light, deep shadows, fog, cinematic composition"),
    "B": ("PSYCHOLOGICAL FEAR", "the HUMAN face is the hero: an extreme close-up of the story's main character frozen "
          "in fear (wide eyes, held breath), lit by one cold light; ONE unsettling detail from the story is wrong in the "
          "frame behind them (a pale shape, a hand, eyes in the dark) - the ghost only half seen"),
    "C": ("MYSTERY AND CURIOSITY", "the story's place at night with ONE mysterious silhouette or a hidden visual clue "
          "(the story's key object, a door ajar, a light where none should be), strong sense of mystery, nobody's face "
          "fully shown, deep shadow and mist"),
}


def concept_prompt(base_prompt, key, b=None):
    """the picture prompt turned towards concept A / B / C (the story facts stay; only the creative direction
    changes); 1990 letters at most"""
    name, how = CONCEPTS[key]
    facts = ""
    if b:
        facts = " ".join(x for x in (
            f"The story's main person: {b.get('others')}." if b.get("others") else "",
            f"Key object: {b.get('object')}." if b.get("object") else "",
            f"Place: {b.get('place')}." if b.get("place") else "") if x)
    head = f"THUMBNAIL CONCEPT {key} - {name}: {how}. {facts} "
    return (head + str(base_prompt))[:1990]


def concepts_note(base_prompt, b, path, log=print):
    """all three concept prompts saved next to the video (work/thumbnail_concepts.json) for the owner / later tests"""
    try:
        out = {k: {"name": v[0], "prompt": concept_prompt(base_prompt, k, b)} for k, v in CONCEPTS.items()}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log("  thumbnail concepts note skipped:", str(e)[:80])
