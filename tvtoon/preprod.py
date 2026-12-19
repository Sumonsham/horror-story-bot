"""THE PRE-PRODUCTION ENGINE - the production house's art department + director's shot list (owner, 16 Dec 2026 18:46:
"background sob video te same thakche ... Ekta rajbarir sova hole seta rajbarir vitore scene hobe, tar agey ekta
rajbarir drone shot dekhabe tar por tar vitorer scene ... prottek golper jonno ageyi golpo wise sob asset toiri kore
rakhbe ... brain with logic er engine ... Tokhon tarapith ekta sosan chilo ... Ki rokom shot hobe tar logic engine").
Same file in both repos (tvtoon/).

Before a story is drawn - at the night write / asset run, else at the start of the video run - Gemini reads the WHOLE
story (its place lines, its people, its events, the era a true story / series lives in) and writes the production
bible, saved with the story (story['_preprod']) and in assets/preprod/:

  * the ERA and whether modern things may be seen (no toto, tram, bus, electric poles in 1850 Tarapith);
  * for every scene: the drawn WORLD it plays in (only our own worlds: shmashan, zamindar_bari, temple, market,
    pukur_ghat, village_road, room kinds ...), the ROOM kind when inside, the EXTERIOR the interior belongs to and
    whether the camera must first show that building from a drone (the first time the story enters it), the hour, the
    weather, the set pieces that must stand there (a tea stall, a shrine, a well ...), a royal throne, the SHOT STYLE
    (calm / tense / intimate / epic / reverent / comic) and one camera note;
  * a VARIANT for every world, from the story + place, so the same kind of place never looks the same in two stories.

Without Gemini (or when it fails) the same bible is made by rules from the story's words, so nothing stops.
TVTOON_PREPROD=0 off (then the old word lists alone decide).
"""
import hashlib
import json
import os
import re
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
STYLES = ("calm", "tense", "intimate", "epic", "reverent", "comic")
WEATHERS = ("clear", "rain", "storm", "fog", "wind")
WORLD_INFO = {
    "village_courtyard": "a Bengal village homestead's open courtyard (mud houses, thatch, tulsi, trees)",
    "village_road": "a village road / path between fields and trees (people walk, carts pass)",
    "city_street": "a Kolkata street (old buildings, shops, a tram line) - modern / colonial city only",
    "shmashan": "a riverside cremation ground (burning ghat, banyan, pyres, river) - also old Tarapith",
    "zamindar_bari": "the OUTSIDE of an old zamindar house / rajbari / palace / mansion (gate, pillars, courtyard)",
    "bansh_bon": "a bamboo grove / forest / jungle",
    "pukur_ghat": "a pond or river bank with bathing steps (ghat), boats moored",
    "station": "a railway station platform (after 1854 only)",
    "market": "a village market / haat / mela with stalls",
    "temple": "a temple courtyard (temple building, bell, lamps) - outside the temple",
    "mountain": "mountains / hills / Kailash / heaven / a battlefield plain",
    "seaside": "a sea beach",
    "school": "a school building and its yard",
    "sky": "up in the sky (someone flies)",
    "boat": "on a boat on the river",
    "ghar": "INSIDE a building - choose the room kind",
    "train_inside": "inside a train carriage", "bus_inside": "inside a bus", "tram_inside": "inside a tram",
    "car_inside": "INSIDE a car (people sitting in it, seen through the windshield) - parked or driving",
}
ROOMS = ("bedroom", "kitchen", "hall", "hospital", "office", "studio", "corridor", "shed", "flat", "classroom",
         "hold", "palki")
EXTERIOR_OF = {"hall": "zamindar_bari"}       # rules: an inside whose outside we can show from a drone
MODERN_LOCS = ("city_street", "station", "train_inside", "bus_inside", "tram_inside", "car_inside", "school")


def on():
    return os.environ.get("TVTOON_PREPROD", "1") != "0"


def _key(story):
    sc = story.get("scenes") or []
    raw = json.dumps([story.get("title"), [s.get("place") for s in sc], len(sc)], ensure_ascii=False)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def variant_of(story, loc):
    """1..96, the same for one place in one story, different between stories"""
    return 1 + zlib.crc32(f"{story.get('title', '')}|{loc}".encode("utf-8")) % 96


def _story_text(story, max_lines=8):
    out = [f"TITLE: {story.get('title', '')}"]
    for k in ("setting", "premise", "logline", "summary", "_setting_hint"):
        if story.get(k):
            out.append(f"{k.upper()}: {str(story[k])[:600]}")
    for i, sc in enumerate(story.get("scenes") or []):
        lines = " / ".join(str(l.get("text", ""))[:140] for l in (sc.get("lines") or [])[:max_lines])
        out.append(f"SCENE {i}: place='{sc.get('place', '')}' mood='{sc.get('mood', '')}' :: {lines}")
    return "\n".join(out)[:14000]


def _prompt(story, bot):
    worlds = "\n".join(f"  {k}: {v}" for k, v in WORLD_INFO.items())
    try:
        from tvtoon import setpieces as SP
        sets = ", ".join(sorted(list(SP.SHOPS) + list(SP.THINGS)))
    except Exception:
        sets = "tea, sweets, grocery, shop, tubewell, well, shrine, busstop, lamppost, haystack, cart, postbox, bench"
    kind = "a Bengali horror story (night, grown-ups)" if bot == "horror" else "a Bengali family cartoon story"
    return f"""You are the production designer AND the director of {kind} drawn as a 2D cartoon. Read the WHOLE story
and plan every scene the way a film production house would, so the pictures follow the story exactly.

{_story_text(story)}
{story.get("_yt_board") or ""}

Our drawn WORLDS (choose only these ids):
{worlds}
Room kinds when world = ghar: {", ".join(ROOMS)} (hall = a rajbari / palace / zamindar hall or a royal court).
Set pieces we can stand in a place: {sets}.

Rules:
- The real place of each scene from what HAPPENS there (a royal court / sabha = ghar + hall + throne; inside a temple =
  temple; a cremation ground = shmashan; a pond / river = pukur_ghat ...). Inside vs outside exactly as the story.
- exterior: when a scene is INSIDE a building we can show from outside (a rajbari / zamindar house -> zamindar_bari,
  a temple -> temple, a house -> village_courtyard, a station building -> station), give that outside world, and
  establish=true the FIRST time the story enters it (the drone shot of the building, then the inside).
- era: the time the story lives in. modern=false for any story before ~1900 or a village untouched by modern things:
  then no city_street / station / bus / tram / toto in it.
- shot_style: calm | tense | intimate | epic | reverent | comic - from what the scene feels like.
- hour 0-24 (horror scenes are night unless the story says day), weather: clear | rain | storm | fog | wind.
- setpieces: only those that the story puts there (a tea stall where people drink tea at a stall ...). Max 1 a scene.
- Never invent places the story does not have. But do not leave the story in ONE kind of room: whenever the words of a
  scene go out (yard, door, path, field, river, pond, grove, roof, road, market, ghat, temple, cremation ground) the scene
  is that outside place, not the room.

- STAGING (the logic of real life - think like a real person in that place, hour and weather): for every person of
  the scene say where he / she is, the posture and what is in the hand. Nobody sits on a stool in the middle of a road;
  in rain people stand / sit under a roof (a shop's awning, a veranda, a bus shed) or hold an umbrella while walking;
  at night outdoors someone carries a lantern or torch unless a lamp / moon / fire lights the place; a cart driver sits
  on his cart; a shopkeeper stands behind his counter; an elder may hold a stick; a sick person lies on a cot; people
  who talk stand near each other. where: open_ground | roadside | under_roof | at_counter | on_bench | doorway |
  veranda | on_vehicle | on_cot | on_floor | in_water_edge. posture: stand | sit | squat | lie | walk | run.
  holds: none | umbrella | lantern | torch | stick | basket | bag | book | phone | diya. light (the scene's light):
  moon | lantern | lamp_post | fire | window | daylight | none. shelter: true when people must be out of the rain.

- SHOW: for every scene list the THINGS and ACTIONS the words name that the viewer must SEE (owner: "choto choto
  jinis gulo keo detailing e dekhate hobe"): e.g. "clay cups of tea in their hands", "turns the key in the ignition",
  "an ash-filled clay bowl on the armrest", "claw marks on the rear glass". Short English phrases, max 6 a scene.

Answer ONLY JSON: {{"era": "...", "modern": true, "scenes": [{{"i": 0, "world": "...", "room": "", "exterior": "",
"show": ["..."],
"establish": false, "throne": false, "hour": 21.5, "weather": "clear", "setpiece": "", "shot_style": "calm",
"camera": "one short line", "staging": {{"light": "moon", "shelter": false,
"people": {{"<name as in the story>": {{"where": "roadside", "posture": "stand", "holds": "none"}}}}}}}}]}}"""


WHERE = ("open_ground", "roadside", "under_roof", "at_counter", "on_bench", "doorway", "veranda", "on_vehicle", "on_cot",
         "on_floor", "in_water_edge")
POSTURES = ("stand", "sit", "squat", "lie", "walk", "run")
HOLDS = ("none", "umbrella", "lantern", "torch", "stick", "basket", "bag", "book", "phone", "diya")
LIGHTS = ("moon", "lantern", "lamp_post", "fire", "window", "daylight", "none")


def _ask(prompt):
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY_2")
    if not key or os.environ.get("MOCK") == "1":
        return None
    try:
        from tvtoon import director_ai as DA
        for k in dict.fromkeys(os.environ.get(x) for x in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4", "GEMINI_API_KEY_5", "GEMINI_API_KEY_6")):
            if k:
                r = DA._call(prompt, k, timeout=120)
                if isinstance(r, dict) and r.get("scenes"):
                    return r
    except Exception:
        return None
    return None


OLD_RX = re.compile(r"18[0-9]{2}|17[0-9]{2}|রাজা|মহারাজ|জমিদার|নবাব|পাল্কি|পালকি|তারাপীঠ|সাধক|তন্ত্র|মহাভারত|রামায়ণ|"
                    r"পুরাণ|দেবতা|ঠাকুরমার|king|raja|zamindar|nawab|palanquin|ancient|mythology|purana|"
                    r"राजा|महाराज|ज़मींदार|पालकी", re.I)
# (20 Dec 2026) Bengali words only as whole words: 'ভালোবাসে' (loves) had made Bama's 1840s story 'modern' (a bus)
MODERN_RX = re.compile(r"(?<![ঀ-৿])(মোবাইল|ফোন|টোটো|অটোতে|অটোয়|বাসে|বাসস্ট্যান্ড|ট্রেন|কম্পিউটার|মোটরগাড়ি)|\bmobile\b|\bphone\b|"
                       r"\btoto\b|\bauto-?rickshaw\b|\bbus\b|\btrain\b|\bcar\b|\bcomputer\b|\blaptop\b|মেট্রো|"
                       r"मोबाइल|फोन|बस|ट्रेन", re.I)
YEAR_RX = re.compile(r"(1[5-8][0-9]{2})")


def rules(story, bot="horror"):
    """the bible by rules (no Gemini): the old word lists + establishing exteriors + era + styles"""
    from tvtoon import story as STY
    hint = " ".join(str(story.get(k, "")) for k in ("_setting_hint", "setting"))
    scenes_txt = _story_text(dict(story, _setting_hint="", setting=""), max_lines=20)
    yrs = [int(y) for y in YEAR_RX.findall(hint + " " + scenes_txt)]
    modern = not ((yrs and min(yrs) < 1900) or (OLD_RX.search(hint + " " + scenes_txt) and not MODERN_RX.search(scenes_txt)))
    out = {"era": "modern" if modern else "old", "modern": modern, "scenes": [], "by": "rules"}
    seen_ext = set()
    for i, sc in enumerate(story.get("scenes") or []):
        place = str(sc.get("place", ""))
        first = " ".join(str(l.get("text", "")) for l in (sc.get("lines") or [])[:3])
        loc = STY.place_of(place + " " + first) if not place else STY.place_of(place)
        txt_ = place + " " + first
        if re.search(r"দরবার|রাজসভা|সভাঘর|সভায়|নাচঘর|বৈঠকখানা|সিংহাসন|durbar|darbar|royal court|throne|court of|"
                     r"palace hall|grand hall|दरबार|राजसभा|सिंहासन", txt_, re.I):
            loc = "ghar"                                   # a royal court / a palace hall is INSIDE
        elif loc != "ghar" and re.search(r"ঘরের ভেতর|ঘরে ঢুক|ভেতরে|ভিতরে|কামরা|কক্ষ|শোবার ঘর|inside the|in the room|"
                                         r"bedroom|chamber|कमरे|अंदर", txt_, re.I) \
                and not re.search(r"মন্দিরের ভেতর|temple", txt_, re.I):
            loc = "ghar"
        room = STY.room_kind(txt_) if loc == "ghar" else ""
        if loc == "ghar" and re.search(r"রাজবাড়ি|জমিদার|প্রাসাদ|মহল|palace|rajbari|zamindar|mansion|haveli|महल|हवेली", txt_, re.I) \
                and room == "bedroom" and not re.search(r"শোবার|শয়ন|বিছানা|খাট|bedroom|bed ", txt_, re.I):
            room = "hall"
        if loc == "village_courtyard" and re.search(r"পথ(?![ঀ-৿])|পথে|রাস্তা|\broad\b|\bpath\b|रास्ते|सड़क", place, re.I):
            loc = "village_road"
        ext = EXTERIOR_OF.get(room, "")
        if loc == "ghar" and re.search(r"রাজবাড়ি|জমিদার|প্রাসাদ|palace|rajbari|zamindar|mansion|haveli|महल|हवेली", txt_, re.I):
            ext = "zamindar_bari"
        if loc == "ghar" and re.search(r"মন্দির|temple|mandir|मंदिर", place + first, re.I):
            loc, room, ext = "temple", "", ""
        est = bool(ext) and ext not in seen_ext
        if ext:
            seen_ext.add(ext)
        mood = str(sc.get("mood", "")).lower()
        style = ("tense" if bot == "horror" and mood in ("scare", "eerie", "creepy", "tense", "fear") else
                 "comic" if mood in ("funny", "comic", "happy") else
                 "reverent" if re.search(r"দেব|ঠাকুর|পুজো|প্রার্থনা|god|pray|puja|मां|देव", first, re.I) else
                 "intimate" if len({l.get("speaker") for l in (sc.get("lines") or [])}) <= 3 else "calm")
        out["scenes"].append({"i": i, "world": loc, "room": room, "exterior": ext, "establish": est,
                              "throne": bool(re.search(r"সভা|দরবার|সিংহাসন|sabha|darbar|court|throne|सभा|दरबार", place + first, re.I)),
                              "hour": None, "weather": "", "setpiece": "", "shot_style": style, "camera": ""})
    return out


def _clean(bible, story, bot):
    from tvtoon import locations as LOC
    try:
        LOC._register_interiors()
    except Exception:
        pass
    worlds = set(LOC.LOCATIONS) | {"ride"}
    n = len(story.get("scenes") or [])
    fb = rules(story, bot)
    got = {int(s.get("i", -1)): s for s in (bible or {}).get("scenes") or [] if isinstance(s, dict)}
    modern = bool((bible or {}).get("modern", fb["modern"]))
    scenes = []
    for i in range(n):
        s = dict(fb["scenes"][i])
        g = got.get(i) or {}
        if g.get("world") in worlds:
            s["world"] = g["world"]
        if s["world"] == "ghar":
            s["room"] = g.get("room") if g.get("room") in ROOMS else (s.get("room") or "bedroom")
        else:
            s["room"] = ""
        if not modern and s["world"] in MODERN_LOCS:
            s["world"] = "village_road" if s["world"] != "school" else "village_courtyard"
        ext = g.get("exterior", s.get("exterior", ""))
        s["exterior"] = ext if ext in worlds and ext not in ("ghar", "sky") and s["world"] in (
            "ghar", "train_inside", "bus_inside", "tram_inside", "car_inside") else ""
        s["establish"] = bool(g.get("establish", s.get("establish"))) and bool(s["exterior"])
        s["throne"] = bool(g.get("throne", s.get("throne"))) and s["room"] == "hall"
        try:
            h = float(g.get("hour"))
            s["hour"] = h if 0 <= h <= 24 else None
        except (TypeError, ValueError):
            s["hour"] = None
        s["weather"] = g.get("weather") if g.get("weather") in WEATHERS else ""
        s["setpiece"] = str(g.get("setpiece") or "")[:20]
        s["shot_style"] = g.get("shot_style") if g.get("shot_style") in STYLES else s["shot_style"]
        s["camera"] = str(g.get("camera") or "")[:160]
        st_ = g.get("staging") if isinstance(g.get("staging"), dict) else {}     # (18 Dec 2026) the logic engine's
        ppl = {}                                                                  # real-life staging (logic.py)
        for nm, v in (st_.get("people") or {}).items() if isinstance(st_.get("people"), dict) else []:
            if isinstance(v, dict):
                ppl[str(nm)[:40]] = {"where": v.get("where") if v.get("where") in WHERE else "",
                                     "posture": v.get("posture") if v.get("posture") in POSTURES else "",
                                     "holds": v.get("holds") if v.get("holds") in HOLDS else ""}
        if ppl or st_.get("light") or st_.get("shelter"):
            s["staging"] = {"people": ppl, "light": st_.get("light") if st_.get("light") in LIGHTS else "",
                            "shelter": bool(st_.get("shelter"))}
        s["show"] = [str(x)[:80] for x in (g.get("show") or []) if str(x).strip()][:6] if isinstance(g.get("show"), list) else []
        s["variant"] = variant_of(story, f"{s['world']}|{s['room']}")
        scenes.append(s)
    run, prev = 0, None                                    # (18 Dec 2026) the same place scene after scene: another ANGLE each
    for s in scenes:
        key = (s["world"], s["room"])
        run = run + 1 if key == prev else 0
        prev = key
        s["angle"] = run % 6
        if run:
            s["variant"] = variant_of(story, f"{s['world']}|{s['room']}|{run}")
        if (os.environ.get("PREPROD_REESTABLISH", "1") != "0" and run and run % 3 == 0 and s["world"] == "ghar"
                and modern and s["room"] in ("bedroom", "kitchen", "shed", "hold")):
            s["exterior"] = s["exterior"] or ("village_courtyard" if "village_courtyard" in worlds else "")
            s["establish"] = bool(s["exterior"])         # every 4th scene in one room: the house seen from outside first
            s["_again"] = True
    seen = set()                                           # the drone shot only the first time a building is entered
    for s in scenes:
        if s["establish"] and s["exterior"] in seen and not s.get("_again"):
            s["establish"] = False
        if s["exterior"]:
            seen.add(s["exterior"])
    return {"era": str((bible or {}).get("era") or fb["era"])[:60], "modern": modern, "scenes": scenes,
            "by": "gemini" if bible else "rules", "key": _key(story)}


def build(story, bot="horror", log=print, cache_dir=None):
    """-> the production bible (also kept in story['_preprod'] and assets/preprod/<key>.json)"""
    if not on() or not story.get("scenes"):
        return None
    k = _key(story)
    have = story.get("_preprod")
    if isinstance(have, dict) and have.get("key") == k and have.get("scenes"):
        return have
    cache_dir = cache_dir or os.path.join(os.path.dirname(HERE), "assets", "preprod")
    path = os.path.join(cache_dir, f"{k}.json")
    try:
        with open(path, encoding="utf-8") as f:
            bib = json.load(f)
        if bib.get("scenes"):
            story["_preprod"] = bib
            return bib
    except Exception:
        pass
    raw = _ask(_prompt(story, bot))
    bib = _clean(raw, story, bot)
    story["_preprod"] = bib
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(bib, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    try:
        missing_ledger(bib, log)
    except Exception:
        pass
    try:
        log(f"  pre-production ({bib['by']}): era {bib['era']}, worlds "
            + ", ".join(f"{s['world']}{'/' + s['room'] if s['room'] else ''}{'+drone ' + s['exterior'] if s['establish'] else ''}"
                        for s in bib["scenes"]))
    except Exception:
        pass
    return bib


# ------------------------------------------------------------------------- what our engine cannot show yet
# (owner, 19 Dec 2026: "ja golpe bolche sei sob kichui dekhachhe na, sei sob asset toiri hoito hochhe na") every thing /
# action a story names that none of our drawings / acts covers is counted in assets/missing_assets.json - the daily
# check builds the most frequent ones first.
def known_words():
    words = set()
    try:
        from tvtoon import props as PR
        words |= set(PR.HELD)
        for k, ws in getattr(PR, "WORDS", []) or []:
            words.add(k)
    except Exception:
        pass
    try:
        from tvtoon import things as TH
        words |= set(TH.USES)
    except Exception:
        pass
    try:
        from tvtoon import setpieces as SP
        words |= set(getattr(SP, "NAMES_EN", {}).values()) | set(getattr(SP, "SHOPS", {}) or {}) | set(getattr(SP, "THINGS", {}) or {})
    except Exception:
        pass
    words |= {"tea", "cup", "glass", "car", "bus", "train", "boat", "bullock cart", "rickshaw", "toto", "auto", "bicycle",
              "motorbike", "table", "chair", "cot", "bed", "door", "window", "lamp", "fire", "pyre", "steering", "wheel",
              "ignition", "key", "dashboard", "vent", "smoke", "fog", "rain", "lightning", "moon", "tree", "umbrella"}
    return {w.lower() for w in words if w}


def missing_ledger(bib, log=print):
    kw = known_words()
    path = os.path.join(os.path.dirname(HERE), "assets", "missing_assets.json")
    try:
        db = json.load(open(path, encoding="utf-8"))
    except Exception:
        db = {}
    new = 0
    for s in bib.get("scenes") or []:
        for ph in s.get("show") or []:
            low = ph.lower()
            if any(re.search(r"\b" + re.escape(w) + r"s?\b", low) for w in kw):
                continue
            k = " ".join(re.findall(r"[a-z]+", low)[:5])
            if not k:
                continue
            e = db.setdefault(k, {"n": 0, "examples": []})
            e["n"] += 1
            if len(e["examples"]) < 3:
                e["examples"].append(f"{bib.get('key', '')}: {ph}")
            new += 1
    if new:
        db = dict(sorted(db.items(), key=lambda kv: -kv[1]["n"])[:300])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=1)
        log(f"  pre-production: {new} thing(s) the story shows that we cannot draw yet -> assets/missing_assets.json")

