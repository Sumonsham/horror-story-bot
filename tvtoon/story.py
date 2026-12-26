"""STORY -> EPISODE (23 Nov 2026): turns one of the bot's own stories (assets/today_scripts.json, the 'story' with
'characters' and 'scenes' -> 'lines') into a tvtoon episode automatically:

  * every story character gets an actor from the horror cast by kind (ghost / human), gender and age - each actor
    is used once, the story's own name is shown in the subtitles;
  * every story scene gets a location from its 'place' text (station, cremation ground, bamboo grove, pond, road,
    Kolkata street, old house / palace, a room) and the time of day from its words (night, dusk, day);
  * lines become dialogue (with the right listener), the narrator becomes a voice-over, emotions are mapped to the
    acting the engine knows, ghosts float in at their first line, a door opens when a ghost first appears in a room;
  * trains arrive at stations, a tram crosses a Kolkata street, a cycle or toto passes on a village road.

Nothing here invents story content: only what the story says is shown. Manual edits of the result are possible
(it is a normal episode spec)."""
import json
import os
import re

from tvtoon import characters as CH

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PLACE_WORDS = [  # first match wins (inside a vehicle before the station / street words)
    ("car_inside", ["inside the car", "in the car", "car interior", "inside car", "inside moving", "inside parked",
                    "inside red car", "hatchback", "sedan", "car cabin", "back seat", "driver's seat", "front seat",
                    "গাড়ির ভেতর", "গাড়ির ভিতর", "গাড়িতে বসে", "গাড়ির সিটে", "স্টিয়ারিং"]),
    ("train_inside", ["compartment", "inside the train", "inside train", "in the train", "on the train", "train journey",
                      "coach of", "railway carriage", "train carriage", "passenger carriage", "ট্রেনের কামরা", "কামরা", "ট্রেনে"]),
    ("bus_inside", ["inside the bus", "in the bus", "on the bus", "bus journey", "night bus", "বাসে", "বাসের ভেতর"]),
    ("tram_inside", ["inside the tram", "in the tram", "on the tram", "tram ride", "ট্রামে"]),
    ("ride", ["auto", "toto", "rickshaw", "e-rickshaw", "টোটো", "অটো", "রিকশা"]),
    ("station", ["station", "platform", "স্টেশন", "প্ল্যাটফর্ম"]),
    ("shmashan", ["cremation", "shmashan", "burning ghat", "pyre", "graveyard", "cemetery", "শ্মশান", "কবর"]),
    ("bansh_bon", ["bamboo", "forest", "jungle", "woods", "grove", "বাঁশ", "জঙ্গল"]),
    ("pukur_ghat", ["pond", "ghat", "lake", "river", "pukur", "পুকুর", "ঘাট", "নদী"]),
    ("city_street", ["kolkata street", "city street", "tram", "street", "lane", "market", "কলকাতা"]),
    ("village_road", ["road", "highway", "path", "field", "paddy", "bridge", "railway", "track", "cutting", "jeep",
                      "mountain", "hill", "রাস্তা", "মাঠ"]),
    ("ghar", ["room", "bedroom", "chamber", "office", "studio", "flat", "apartment", "kitchen", "hall", "interior", "inside", "veranda",
              "doorway", "hearth", "corridor", "attic", "ঘর", "বারান্দা"]),
    # (owner, 20 Dec 2026: "bama ra doridro chilo, raja noi") an ordinary house / home / বাড়ি is NOT a zamindar's
    # mansion - only the words of a rich house are; a plain home is the village courtyard (inside: a room)
    ("zamindar_bari", ["palace", "mansion", "zamindar", "haveli", "bungalow", "rajbari", "fort", "ruin",
                       "জমিদার", "রাজবাড়ি", "প্রাসাদ", "অট্টালিকা", "haunted house", "abandoned house", "old house",
                       "পুরনো বাড়ি", "পুরোনো বাড়ি", "পরিত্যক্ত বাড়ি", "ভুতুড়ে বাড়ি", "পোড়ো বাড়ি"]),
    ("village_courtyard", ["courtyard", "village", "house", "home", "hut", "cottage", "উঠোন", "গ্রাম", "বাড়ি", "কুঁড়েঘর",
                           "মাটির ঘর"]),
]
NIGHT = ["night", "midnight", "dark", "moon", "lantern", "bedtime", "bed time", "রাত", "অন্ধকার", "ঘুমের সময়"]
DUSK = ["evening", "dusk", "sunset", "twilight", "সন্ধ্যা"]

EMO = {"scared": "scared", "terrified": "scared", "scare": "scared", "choking": "scared", "panic": "scared",
       "angry": "angry", "shout": "angry", "furious": "angry", "crying": "crying", "tragic": "sad", "sad": "sad",
       "happy": "happy", "laugh": "laughing", "laughing": "laughing", "surprised": "surprised", "shocked": "surprised"}
GHOST_EMO = {"eerie": "angry", "creepy": "laughing", "malicious": "laughing", "chilling": "angry", "ominous": "angry"}

ACTORS = {  # (kind, gender, age) -> actors in order of preference
    ("ghost", "female"): ["petni", "shakchunni"],
    ("ghost", "male"): ["brahmadaitya", "mechho_bhoot"],
    ("human", "male", "old"): ["shibu_dadu", "ojha", "bhattacharya"],
    ("human", "male", "adult"): ["abhishek", "ramu_chowkidar", "bhattacharya", "ojha"],
    ("human", "male", "young"): ["sayan", "abhishek"],
    ("human", "male", "child"): ["sayan", "bappa"],
    ("human", "female", "old"): ["mokkhoda", "sarala_thakuma"],
    ("human", "female", "adult"): ["parul", "riya", "lumi_didi"],
    ("human", "female", "young"): ["riya", "parul"],
    ("human", "female", "child"): ["kishori", "mili"],
}


def _age(a):
    a = str(a or "adult").lower()
    if a.isdigit():
        n = int(a)
        return "child" if n < 13 else "young" if n < 25 else "adult" if n < 58 else "old"
    if any(w in a for w in ("child", "kid", "boy", "girl")):
        return "child"
    if any(w in a for w in ("old", "elder", "aged")):
        return "old"
    if any(w in a for w in ("young", "teen")):
        return "young"
    return "adult"


def cast_story(characters, reveal=None, use_library=True, build=True):
    """story character name -> (actor id, name shown). A MALE ghost that first comes as an ordinary man (the story
    has a 'ghost_reveal' for him) is played by a human actor of his age, whose ghost form is that same man as a
    ghost ('<actor>__ghost'): the dead person himself. Female ghosts keep the designed ghosts (petni, shakchunni),
    which have their own ordinary-woman disguise."""
    used, out = set(), {}
    reveal = reveal or {}
    for ch in characters:
        name = ch.get("name")
        if not name or name.lower() in ("narrator", "কথক"):
            continue
        kind = "ghost" if str(ch.get("kind", "human")).lower() in ("ghost", "spirit", "demon", "entity") else "human"
        g = "female" if str(ch.get("gender", "male")).lower().startswith("f") else "male"
        if use_library:                                     # built for this name at night (prep.py): that character
            try:
                from tvtoon import prep as _PRP
                lib_ = _PRP.actor_for(name, "horror", g, look=ch.get("look")) or \
                    _PRP.actor_for(ch.get("name_local"), "horror", g, look=ch.get("look"))
            except Exception:
                lib_ = None
            if lib_ and lib_.split("__")[0] not in used:
                used.add(lib_.split("__")[0])
                out[name] = (lib_, ch.get("name_local") or name)
                continue
        if kind == "human" and str(ch.get("look", "")).strip():
            # (owner, 24 Nov 2026) a person the script DESCRIBES is drawn exactly so: the character built for this
            # name and look at night (prep.py) - or built now; build=False (the night scout): marked as new
            if not build:
                out[name] = ("NEW", ch.get("name_local") or name)
                continue
            try:
                from tvtoon import prep as _PRP
                made_ = _PRP.ensure(ch, "horror", story_title="")
            except Exception:
                made_ = None
            if made_ and made_.split("__")[0] not in used:
                used.add(made_.split("__")[0])
                out[name] = (made_, ch.get("name_local") or name)
                continue
        if kind == "ghost" and g == "male" and name in reveal:
            prefs = [a for a in ACTORS.get(("human", "male", _age(ch.get("age"))), []) if a not in used and a in CH.SPECS]
            if prefs:
                used.add(prefs[0])
                out[name] = (prefs[0] + "__ghost", ch.get("name_local") or name)
                continue
        prefs = ACTORS.get((kind, g)) if kind == "ghost" else ACTORS.get((kind, g, _age(ch.get("age"))))
        prefs = list(prefs or []) + (["petni", "shakchunni"] if g == "female" and kind == "ghost" else [])
        age = _age(ch.get("age"))
        pool = [a for a in prefs if a not in used] or \
            [a for a in CH.library() if a not in used and CH.profile(a) == (kind, g, age if kind == "human" else CH.profile(a)[2])]
        if pool:
            actor = pool[0]
        else:                                               # nobody in the library suits the role: a NEW character
            import hashlib as _hl
            cid = "ep_" + _hl.sha1(str(name).encode()).hexdigest()[:8]
            if cid not in CH.SPECS:
                CH.new_character(cid, ch.get("name_local") or name, g, age, ch.get("look", ""), seed=len(used))
                from tvtoon import voices as VO
                VO.VOICE.setdefault(cid, ("Kore" if g == "female" else "Orus", f"a Bengali {age} {'woman' if g == 'female' else 'man'}"))
                if g == "female":
                    VO.FEMALE.add(cid)
            actor = cid + ("__ghost" if kind == "ghost" else "")
        if kind == "ghost" and str(ch.get("look", "")).strip() and build and actor.split("__")[0] in ("petni", "shakchunni",
                                                                                                    "brahmadaitya", "mechho_bhoot"):
            try:                                            # the designed ghost, dressed as the script says (black saree...)
                from tvtoon import prep as _PRP
                actor = _PRP.dressed(actor, ch.get("look", ""), ch) or actor
            except Exception:
                pass
        used.add(actor.split("__")[0])
        out[name] = (actor, ch.get("name_local") or name)
    return out


BOAT = ["boat", "deck", "launch", "ferry", "steamer", "bilge", "hull", "middle of the river", "river channel", "tidal river",
        "roaring river", "waves", "নৌকা", "বজরা", "লঞ্চ", "ডিঙি"]
HOLD = ["bilge", "lower deck", "under floorboards", "under the floor", "hold of", "cabin of the boat", "inside the boat", "নৌকার খোল", "নৌকোর খোল"]
PALKI = ["palanquin", "palki", "পালকি"]
INDOOR = ["classroom", "kitchen", "ward", "hospital", "clinic", "office", "study", "studio", "recording", "radio", "corridor", "hallway",
          "passage", "lobby", "shed", "store room", "storeroom", "godown", "attic", "cellar", "basement", "bedroom", "room",
          "chamber", "interior", "inside", "apartment", "flat ", "flat,", "doorway", "doorstep", "entrance", "living",
          "police station", "thana", "রান্নাঘর", "হাসপাতাল", "ঘর", "অফিস"]
ROOM_KINDS = [  # first match wins
    ("palki", PALKI),
    ("hold", HOLD),
    ("classroom", ["classroom", "class room", "ক্লাসঘর", "ক্লাসরুম"]),
    ("kitchen", ["kitchen", "stove", "hearth", "রান্নাঘর", "হেঁশেল", "উনুন", "sweet shop", "sweetshop", "bakery", "tea shop",
                 "tea stall", "মিষ্টির দোকান", "ময়রা", "চায়ের দোকান", "मिठाई की दुकान", "हलवाई"]),
    ("shed", ["grocery", "general store", "shop", "store", "দোকান", "दुकान"]),
    ("hospital", ["hospital", "ward", "clinic", "nursing", "হাসপাতাল"]),
    ("studio", ["studio", "radio", "recording", "tape"]),
    ("office", ["office", "study", "desk", "library", "police station", "thana", "অফিস", "থানা"]),
    ("corridor", ["corridor", "hallway", "passage", "lobby", "stair", "বারান্দা-পথ"]),
    ("shed", ["shed", "store room", "storeroom", "godown", "barn", "attic", "cellar", "basement", "গুদাম"]),
    ("hall", ["বড় ঘর", "বড় ঘর", "বৈঠকখানা", "জমিদারবাড়ি", "জমিদার বাড়ি", "নাচঘর", "grand hall", "durbar", "darbar", "palace hall", "hall of", "stone hall", "nat mandir", "mandir", "temple",
              "palace living", "palace office", "palace secret", "দরবার", "royal court", "king's court", "'s court", "court of",
              "throne", "royal hall", "রাজসভা", "রাজদরবার", "दरबार", "राजसभा"]),
    ("flat", ["flat ", "flat,", "flat.", "apartment", "tower", "kolkata bedroom", "kolkata apartment", "ফ্ল্যাট"]),
]


OUTDOOR_WORDS = [
    ("seaside", ["sea", "beach", "seaside", "shore", "digha", "puri", "সমুদ্র", "সৈকত"]),
    ("mountain", ["mountain", "darjeeling", "hill station", "himalaya", "peak", "dooars", "kalimpong", "পাহাড়",
                  # 29 Nov 2026: the gods' places were drawn as a village road (the Kali story)
                  "celestial", "heaven", "heavenly", "swarga", "svarga", "kailash", "kailasa", "summit", "plateau",
                  "battlefield", "স্বর্গ", "কৈলাস", "যুদ্ধক্ষেত্র", "स्वर्ग", "कैलाश"]),
    ("market", ["market", "bazaar", "bazar", "haat", "fair", "mela", "বাজার", "হাট", "মেলা"]),
    ("temple", ["temple", "mandir", "shrine", "kali bari", "kalibari", "মন্দির", "কালীবাড়ি"]),
    ("school", ["school", "স্কুল", "বিদ্যালয়"]),
]


def room_kind(text):
    """which room an indoor place is (rooms.py): bedroom, kitchen, hall, hospital, office, studio, corridor, shed,
    flat, hold (inside a boat), palki (inside a palanquin)"""
    t = (text or "").lower()
    for kind, words in ROOM_KINDS:
        if any(w in t for w in words):
            return kind
    if any(w in t for w in ("palace", "rajbari", "zamindar", "mansion", "haveli")) and \
            not any(w in t for w in ("bed", "chamber")):
        return "hall"
    return "bedroom"


def place_of(text, outdoor_guess=True):
    loc = _place_of(text, outdoor_guess)
    if loc == "ghar":                                       # (15 Dec 2026) a shrine, a hand pump, a bus stop ... stand
        try:                                                # outdoors (setpieces.py), unless the words say inside
            from tvtoon import setpieces as _SP
            t = (text or "").lower()
            f = _SP.find(t)
            if f and f[0] == "shop" and not re.search(r"ভেতরে|ভিতরে|inside|indoor", t):
                return "city_street" if _SP.CITY.search(t) else "village_road"   # a shop / stall stands by the road
            if f and f[0] == "thing" and not re.search(r"ঘরে|ঘরের ভেতর|ভেতরে|ভিতরে|room|inside|indoor", t):
                if f[1] in ("busstop", "lamppost", "postbox", "bench"):
                    return "city_street" if _SP.CITY.search(t) else "village_road"
                return "village_courtyard"
        except Exception:
            pass
    return loc


def _place_of(text, outdoor_guess=True):
    t = (text or "").lower()
    try:                                                    # (2 Dec 2026) the SKY is a place of its own (flight.py)
        from tvtoon import flight as _FL
        if _FL.is_sky(t):
            return "sky"
    except Exception:
        pass
    if any(w in t for w in PALKI) and not any(w in t for w in ("inside", "interior", "cramped", "ভেতর")) and \
            any(w in t for w in BOAT):
        return "boat"                                       # the palanquin standing on the boat's deck
    if any(w in t for w in PALKI):
        return "ghar"
    if any(w in t for w in HOLD):
        return "ghar"
    if any(w in t for w in BOAT) and not (any(w in t for w in ("ghat", "ঘাট", "bank", "shore", "পাড়")) and
                                          any(w in t for w in ("moored", "tied", "docked", "beside", "near", "বাঁধা"))):
        return "boat"                                       # (a boat MOORED at the ghat: the scene is on the ghat)
    if any(w in t for w in BOAT):
        return "pukur_ghat"
    if "radio station" in t or "police station" in t:
        return "ghar"
    for loc, words in PLACE_WORDS[:4]:                      # inside a train / bus / tram, or riding
        if loc in ("ride", "car_inside"):                   # (22 Dec 2026) whole words: 'inside the carriage' is no car
            if any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) for w in words):
                return loc
        elif any(w in t for w in words):
            return loc
    indoor = any(w in t for w in INDOOR)
    if indoor and not any(w in t for w in ("platform", "waiting room", "station")):
        return "ghar"                                       # a room of some kind (room_kind says which)
    if any(w in t for w in ("verandah", "veranda", "বারান্দা")):
        return "village_courtyard"
    for loc, words in OUTDOOR_WORDS:                        # the other outdoor worlds (outdoors.py), whole words
        if any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) for w in words):
            return loc
    for loc, words in PLACE_WORDS:
        if loc in ("ride", "car_inside"):                   # whole words only ('auto' is not 'autumn', 'car' not 'carriage')
            if any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) for w in words):
                return loc
        elif any(w in t for w in words):
            return loc
    # (24 Nov 2026: "Iron gate outside Dormitory #3 under towering old trees" was drawn as a room) - an OUTDOOR place
    # the lists above do not name goes to the nearest outdoor world, never to a room
    if outdoor_guess and any(w in t for w in OUTSIDE_WORDS):
        if any(w in t for w in ("dormitor", "hostel", "boarding", "campus", "compound", "school", "ছাত্রাবাস", "হস্টেল")):
            return "school"
        if any(w in t for w in ("river", "ghat", "নদী", "ঘাট")):
            return "pukur_ghat"
        if any(w in t for w in ("forest", "jungle", "woods", "bamboo", "banyan", "trees", "জঙ্গল", "বন", "গাছ")):
            return "bansh_bon"
        if any(w in t for w in ("mansion", "zamindar", "rajbari", "জমিদার", "রাজবাড়ি")):
            return "zamindar_bari"
        if any(w in t for w in ("road", "path", "lane", "street", "রাস্তা", "পথ")):
            return "village_road"
        return "village_courtyard"
    return "ghar"


OUTSIDE_WORDS = ["outside", "outdoor", "gate", "under the", "trees", "path", "road", "lane", "field", "garden", "compound",
                 "courtyard", "yard", "fog", "mist", "open air", "sky", "বাইরে", "উঠোন", "মাঠ", "রাস্তা", "পথ", "গাছতলা"]


def hours_of(text, mood="", inherit=None):
    """the time of day: what the place text says wins; when it says nothing the scene keeps the time of the scene
    before it (a night story stays night), and only the very first scene falls back to the story's words / mood"""
    t = (text or "").lower()
    groups = [  # (hour, words) - the time word that comes FIRST in the text wins ("বিকেলে ... রাত নামল" = afternoon)
        (21.5, ["রাত বারোটা", "মাঝরাত", "মধ্যরাত", "গভীর রাত", "midnight"]),
        (6.0, ["ভোর", "dawn", "daybreak", "sunrise", "সূর্যোদয়"]),
        (9.0, ["সকাল", "morning"]),
        (13.0, ["দুপুর", "noon", "daytime", "sunlight", "sunny", "sunshine", "daylight", "in the sun", "bright day"]),
        (16.5, ["বিকেল", "বিকাল", "afternoon"]),
        (18.2, DUSK),
        (21.5, NIGHT),
    ]
    best = None
    for hour, words in groups:
        for w in words:
            if re.fullmatch(r"[ঀ-৿]{1,4}", w):          # a short Bengali word as a WORD ('রাত', 'রাতে' - not 'রাতারাতি')
                m = re.search(r"(?<![ঀ-৿])" + re.escape(w) + r"(?:ে|ের|্রি|্রে|টা|ভর|ের|বেলা|বেলায়)?(?![ঀ-৿])", t)
                i = m.start() if m else -1
            else:
                i = t.find(w)
            if i >= 0 and (best is None or i < best[0]):
                best = (i, hour)
    if best is not None:
        return best[1]
    if inherit is not None:
        return inherit
    return 21.0 if str(mood).lower() in ("scare", "eerie", "creepy") else 15.5


MOVE_RX = re.compile(r"গেল|গেলেন|গিয়ে|গিয়ে|পৌঁছ|এসে দাঁড়া|এসে পড়|ঢুকল|ঢুকলেন|ঢুকে|বেরিয়ে|বেরোল|ফিরে এল|ফিরে গেল|"
                     r"হাজির|নামল|উঠল|\bwent\b|\breached\b|\barrived\b|\bentered\b|walked (?:in)?to|came to|"
                     r"returned to|stepped (?:in)?to|made (?:his|her|their) way|गया|गई|पहुँच|पहुंच|घुस", re.I)


def named_place(text):
    """the drawn world a line NAMES (only when one of the place words really occurs - not the 'ghar' default)"""
    t = (text or "").lower()
    for loc_, words in PLACE_WORDS:
        if any(w in t for w in words):
            return place_of(text)
    return None


def split_by_place(story):
    """(owner, 20 Dec 2026: "jokhoni golpe kono scene bola hochhe songe songe sei scene dekhate hobe") a scene whose
    narration MOVES the people to another place ("they reached the ghat", "she went into the kitchen") is cut there:
    from that line on the picture is the new place. -> a list of (original scene index, scene). STORY_SPLIT=0 = off."""
    out = []
    for si, sc in enumerate(story.get("scenes") or []):
        lines = list(sc.get("lines") or [])
        if os.environ.get("STORY_SPLIT", "1") == "0" or len(lines) < 4:
            out.append((si, sc))
            continue
        cur = place_of(str(sc.get("place", "")))
        start, pieces = 0, []
        for k, ln in enumerate(lines):
            if k < 1 or k - start < 2 or len(pieces) >= 3:
                continue
            txt = str(ln.get("text", "")) + " " + str(ln.get("en", ""))
            if str(ln.get("speaker") or "").lower() not in ("", "narrator", "কথক", "storyteller", "none") and \
                    not ln.get("narrator"):
                continue
            if not MOVE_RX.search(txt):
                continue
            new = named_place(txt)
            if not new or new == cur or new in ("ride", "sky"):
                continue
            if len(lines) - k < 2:
                break
            pieces.append((start, k, cur))
            start, cur = k, new
        if not pieces:
            out.append((si, story["scenes"][si]))
            continue
        pieces.append((start, len(lines), cur))
        orig = story["scenes"][si]
        for j, (a_, b_, loc_) in enumerate(pieces):
            piece = dict(orig)
            piece["lines"] = lines[a_:b_]
            if j > 0:
                piece["place"] = str(lines[a_].get("en") or lines[a_].get("text") or "")[:200]
                piece["_split_from"] = si
                piece["sounds"] = []                        # the scene's sounds stay with its first piece (line sfx travel)
            out.append((si, piece))
    return out


def split_story(story, log=print):
    """the story with its scenes cut where the narration moves the people to another place (split_by_place); the
    production bible, the ghost reveals and the scene numbers follow. Called by both bots BEFORE the video parts are
    made, so the sound, the pictures and the drawn places stay together, scene by scene."""
    pairs = split_by_place(story)
    if len(pairs) <= len(story.get("scenes") or []):
        return story
    new = dict(story)
    new["scenes"] = [dict(sc, _pp_i=osi) for osi, sc in pairs]
    first = {}
    for ni, (osi, sc) in enumerate(pairs):
        first.setdefault(osi, ni)
    bib = story.get("_preprod") if isinstance(story.get("_preprod"), dict) else None
    if bib and bib.get("scenes"):
        nb = dict(bib)
        nb["scenes"] = []
        for ni, (osi, sc) in enumerate(pairs):
            src = dict(bib["scenes"][osi]) if osi < len(bib["scenes"]) else {}
            if "_split_from" in sc:                       # the new place the narration went to
                w_ = place_of(str(sc.get("place", "")))
                src.update({"world": w_, "room": room_kind(str(sc.get("place", ""))) if w_ == "ghar" else "",
                            "exterior": "", "establish": False, "setpiece": "", "throne": False})
            src["i"] = ni
            nb["scenes"].append(src)
        new["_preprod"] = nb
    if isinstance(story.get("ghost_reveal"), dict):
        new["ghost_reveal"] = {k: first.get(int(v) - 1, int(v) - 1) + 1 for k, v in story["ghost_reveal"].items()
                               if str(v).lstrip("-").isdigit()}
    try:
        log(f"  the story's places: {len(story.get('scenes') or [])} scenes -> {len(new['scenes'])} "
            f"(cut where the narration goes to another place)")
    except Exception:
        pass
    return new


def episode_from_story(story, max_scenes=None, max_lines=None, aspect="16:9", cast=None):
    ghosts_seen = set()
    # the bot's story says in which scene the LISTENERS first learn that a character is a ghost ("ghost_reveal":
    # {name: scene number, 1 = first}). Before that scene the ghost comes as an ordinary person (its disguise); in
    # that scene (or the first later one where it speaks) the disguise falls in front of everyone.
    reveal = {}
    for n_, v_ in (story.get("ghost_reveal") or {}).items():
        try:
            reveal[n_] = int(v_)
        except (TypeError, ValueError):
            pass
    revealed = set()
    cast = cast if cast is not None else cast_story(story.get("characters", []), reveal)   # (studio: its own casting)
    scenes = []
    whole = " ".join(str(story.get(k, "")) for k in ("title", "logline", "premise", "setting", "summary")).lower()
    hour = None
    if story.get("_horror") or any(w in whole for w in NIGHT):   # a night story: every scene is night unless it says otherwise
        hour = 21.5
    bib = story.get("_preprod") if isinstance(story.get("_preprod"), dict) else None   # (16 Dec 2026) preprod.py
    for si, sc in enumerate(story.get("scenes", [])[: max_scenes or 999]):
        place = sc.get("place", "")
        loc = place_of(place)
        pp_ = (bib.get("scenes") or [])[si] if bib and si < len(bib.get("scenes") or []) else None
        if pp_ and pp_.get("world") and loc not in ("ride", "car_inside"):   # the production bible's world wins
            # (a place that says 'inside the car' stays in the car - a bible made before car_inside existed said 'ghar')
            loc = pp_["world"]
        rk_ = (pp_.get("room") if pp_ and pp_.get("room") else None) or room_kind(place)
        ride_kind = None
        if loc == "ride":                                   # a scene IN an auto / toto / rickshaw: on the road
            pl_ = place.lower()
            ride_kind = ("bullock_cart" if any(w in pl_ for w in ("bullock", "ox cart", "oxcart", "গরুর গাড়ি", "গরুর গাড়ি",
                                                                    "গোরুর", "बैलगाड़ी")) else
                         "auto" if any(w in pl_ for w in ("auto", "অটো")) else
                         "toto" if any(w in pl_ for w in ("toto", "টোটো", "e-rickshaw")) else
                         "rickshaw" if any(w in pl_ for w in ("rickshaw", "রিকশা", "রিক্সা", "रिक्शा")) else "toto")
            city = any(w in place.lower() for w in ("kolkata", "city", "street", "কলকাতা"))
            loc = "city_street" if city else "village_road"
        lines = [ln for ln in sc.get("lines", []) if (ln.get("text") or "").strip()][: max_lines or 999]
        speakers = []
        for ln in lines:
            sp = ln.get("speaker")
            if sp in cast and sp not in speakers:
                speakers.append(sp)
        speakers = speakers[:4] if not ride_kind else speakers[:3]
        if len(speakers) < (3 if ride_kind else 4):          # someone the narration says DOES something is there too
            from tvtoon import actions as AC
            nm = AC.name_map(cast)
            for ln in lines:
                if ln.get("speaker") in cast:
                    continue
                low = str(ln.get("text", "")).lower() + " " + str(ln.get("en", "")).lower()
                for n_, a_ in sorted(nm.items(), key=lambda r: -len(r[0])):
                    sp_ = next((k for k, v in cast.items() if v[0] == a_), None)
                    if sp_ and sp_ not in speakers and len(n_) >= 2 and re.search(AC.B + re.escape(n_.lower()), low) \
                            and AC.cues(low) and len(speakers) < (3 if ride_kind else 4):
                        speakers.append(sp_)
        if loc == "car_inside" and speakers:              # (19 Dec 2026) the one the story says drives sits at the wheel
            _drv_txt = (str(sc.get("action", "")) + " " + str(story.get("plot_outline", "")) + " " +
                        " ".join(str(l_.get("text", "")) + " " + str(l_.get("en", "")) for l_ in (sc.get("lines") or [])))
            _drv = next((sp_ for sp_ in speakers if re.search(
                re.escape(str(sp_)) + r"\W{0,3}(?:\w+\W+){0,3}(?:drives|driving|drove|at the wheel|steers)", _drv_txt, re.I)
                or re.search(re.escape(str(cast[sp_][1])) + r"\S*\s+(?:\S+\s+){0,3}(?:গাড়ি\s+)?(?:চালা|স্টিয়ারিং)", _drv_txt)),
                None)
            if _drv and speakers[0] != _drv:
                speakers.remove(_drv)
                speakers.insert(0, _drv)
        inside = loc.endswith("_inside") or (loc == "ghar" and rk_ in ("palki", "hold"))   # people sit
        offs = [-280, 280, -760, 760]
        cast_spec, ids = [], {}
        disguised = {sp for sp in speakers if sp in reveal and sp not in revealed and CH.get(cast[sp][0]).get("ghost") is not None}
        change_here = {sp for sp in disguised if si + 1 >= reveal[sp]}
        for k, sp in enumerate(speakers):
            actor, shown = cast[sp]
            ghost = CH.get(actor).get("ghost") is not None and sp not in disguised
            if inside and loc == "car_inside":              # (19 Dec 2026) front row facing us, the back row behind
                cast_spec.append({"id": actor, "x": [1300, 1900, 1420, 1790][k], "z": [0.0, 0.0, 1.0, 1.0][k],
                                  "name_bn": shown})
            elif inside:                                    # benches facing each other across the carriage
                cast_spec.append({"id": actor, "x": [1250, 1950, 700, 2500][k], "z": 0.0, "name_bn": shown})
            elif ride_kind:
                cast_spec.append({"id": actor, "x": 600, "z": 0.0, "name_bn": shown})
            else:
                if os.environ.get("TVTOON_CINE_TALK", "1") != "0":
                    # (owner, 15 Dec 2026) staged like a film, not a line-up on a stage: people who talk stand
                    # closer, the second one a little deeper in the place (smaller, higher), the third nearer again
                    cine_x = [-220, 230, -620, 640][k]
                    cine_z = [0.0, 0.16, 0.06, 0.24][k]
                    cast_spec.append({"id": actor, "x": 1600 + cine_x, "z": 0.45 if ghost else cine_z, "name_bn": shown})
                else:
                    cast_spec.append({"id": actor, "x": 1600 + offs[k], "z": 0.45 if ghost else 0.05 * k, "name_bn": shown})
            if sp in disguised:
                cast_spec[-1]["disguise"] = True
            if CH.SPECS.get(actor, {}).get("cast") not in (None, "kids", "horror", "library") or actor.startswith(("ka_", "kp_", "new_")):
                cast_spec[-1]["spec"] = CH.SPECS[actor]           # (made for this story: its look travels with the plan)
            ids[sp] = actor
        # 26 Nov 2026 (the cartoon bot: "পরদিন সকালে" scenes were drawn at night): when the place says no time,
        # the scene's own first lines are asked ("next morning ...") before the hour of the scene before is kept
        _first = " ".join(str(l_.get("text", "")) + " " + str(l_.get("en", "")) for l_ in (sc.get("lines") or [])[:2])
        _h_place = hours_of(place, "", inherit=-1.0)
        hour = _h_place if _h_place >= 0 else hours_of(_first, sc.get("mood", ""), inherit=hour)
        if pp_ and pp_.get("hour") is not None:
            hour = float(pp_["hour"])
        world = {"hours": [[0, hour]], "wind": 0.5}
        if pp_:
            world["variant"] = int(pp_.get("variant") or 0)
            world["angle"] = int(pp_.get("angle") or 0)
            if bib and not bib.get("modern", True):
                world["old_era"] = True
            if pp_.get("exterior") == "zamindar_bari":
                world["royal"] = True
            if pp_.get("throne"):
                world["throne"] = True
        pl = place.lower() + " " + str((pp_ or {}).get("weather") or "")
        indoor_loc = loc == "ghar" or loc.endswith("_inside")
        if loc == "ghar":                                   # which room (rooms.py), its look chosen by the place text
            world["kind"] = rk_
            world["text"] = f"{story.get('title', '')}|{world['kind']}"   # the same room looks the same all story
            # (19 Dec 2026) the scene's own words furnish the room (tvtoon/roomprops.py: fireplace, table, curtains ...)
            world["things_text"] = (place + " " + " ".join(str(l_.get("text", "")) + " " + str(l_.get("en", ""))
                                                          for l_ in (sc.get("lines") or [])[:30]))[:4000]
        if loc == "boat":
            world["storm"] = 1.0 if any(w in pl for w in ("storm", "roaring", "torrential", "tidal", "waves", "ঝড়")) else 0.0
            world["palki"] = any(w in pl for w in PALKI)
        if any(w in pl for w in ("rain", "storm", "বৃষ্টি", "ঝড়")) and not indoor_loc:   # (no rain falls inside a room)
            world["rain"] = [[0.0, 9999.0]]
            world["wind"] = 0.9 if "storm" in pl or "ঝড়" in pl else 0.6
        if any(w in pl for w in ("mist", "fog", "কুয়াশা")) and not indoor_loc:
            world["fog"] = 0.45
        if any(w in pl for w in ("storm", "thunder", "lightning", "ঝড়", "বাজ", "বিদ্যুৎ চমক")):
            world["lightning"] = 1.0                        # flashes through the sky / the windows
        beats = [{"pause": 1.4}]
        vehicles = []
        if inside:
            for k, sp in enumerate(speakers):
                if loc == "car_inside":                     # seated, facing the windshield (us)
                    beats.append({"who": ids[sp], "sit": True, "prop": False, "already": True, "with_prev": True})
                else:
                    beats.append({"who": ids[sp], "sit": True, "prop": False, "already": True, "side": True,
                                  "with_prev": True})
            if loc == "car_inside":
                _ct = (place + " " + _first).lower()
                world["moving"] = not any(w in _ct for w in ("parked", "stopped", "stalled", "দাঁড়িয়ে", "থেমে", "পার্ক"))
                world["colour"] = next((c for w, c in (("red", "#b3262a"), ("লাল", "#b3262a"), ("white", "#d8d8d8"),
                                                       ("সাদা", "#d8d8d8"), ("black", "#1c1c1c"), ("কালো", "#1c1c1c"),
                                                       ("blue", "#2a4f9a"), ("নীল", "#2a4f9a"),
                                                       ("yellow", "#d9a81e"), ("হলুদ", "#d9a81e"))
                                        if w in (str(story.get("title", "")) + " " + _ct + " " +
                                                 str(story.get("setting", ""))).lower()), "#3a4a6a")
                world["driver_x"] = 1300
            if any(CH.get(ids[sp]).get("ghost") is not None and sp not in disguised for sp in speakers):
                world["flicker"] = [[1.6, 2.8]]             # the lamps fail when the ghost is in the carriage
        elif ride_kind:
            vehicles.append({"id": "ride", "kind": ride_kind, "x": -600, "z": 0.0})
            drv = next((sp for sp in speakers if re.search(r"ওয়ালা|চালক|ড্রাইভার|driver|wala", str(sp).lower())), None)
            if drv is None:                                 # nobody in the story drives it: a silent driver who does
                taken = {v[0].split("__")[0] for v in cast.values()}
                extra = next((a for a in ("ramu_chowkidar", "haripada", "bhattacharya", "abhishek") if a not in taken), None)
                if extra:
                    cast_spec.append({"id": extra, "x": 600, "z": 0.0, "name_bn": "চালক"})
                    beats.append({"who": extra, "ride": "ride", "seat": 0, "with_prev": True})
            seat = 1
            for sp in speakers:
                if sp == drv:
                    beats.append({"who": ids[sp], "ride": "ride", "seat": 0, "with_prev": True})
                else:
                    beats.append({"who": ids[sp], "ride": "ride", "seat": seat, "with_prev": True})
                    seat += 1
            beats.append({"vehicle": "ride", "drive_to": 3700, "sec": "end", "background": True,
                          "shot": {"type": "track", "who": "ride"}})
        elif loc == "station":
            vehicles.append({"id": "train", "kind": "train", "x": -5200, "cars": 3, "lane": "tracks"})
            beats.append({"vehicle": "train", "drive_to": 1600, "sec": 5.0, "with_prev": True})
        elif bib and not bib.get("modern", True) and loc in ("city_street", "village_road"):
            pass                                            # (an old story: no tram / toto passing by)
        elif loc == "city_street":
            vehicles.append({"id": "tram", "kind": "tram", "x": -1500, "z": 0.45})
            beats.append({"vehicle": "tram", "drive_to": 4700, "sec": 9.0, "with_prev": True, "shot": "establish"})
        elif loc == "village_road":
            vehicles.append({"id": "toto", "kind": "toto", "x": 4300, "z": 0.4, "facing": -1})
            beats.append({"vehicle": "toto", "drive_to": -900, "sec": 7.0, "with_prev": True, "shot": "establish"})
        if world.get("throne") and loc == "ghar" and os.environ.get("TVTOON_THRONE_SIT", "1") != "0":
            king = next((sp for sp in speakers if re.search(
                r"রাজা|মহারাজ|সম্রাট|নবাব|বাদশাহ|জমিদার|রাজ|king|raja|maharaja|emperor|nawab|zamindar|राजा|महाराज", str(sp).lower())), None)
            if king and king in ids:                        # (18 Dec 2026) the raja SITS on his throne
                for c_ in cast_spec:
                    if c_.get("id") == ids[king]:
                        c_["x"], c_["z"], c_["throne"] = 1600, 0.0, True
                beats.append({"who": ids[king], "sit": True, "prop": False, "already": True, "throne": True, "with_prev": True})
                world["throne_sit"] = True                   # the wall's own throne is left empty (his stands at his size)
                throne_sit_id = ids[king]
        last = None
        from tvtoon import actions as AC                   # the story moves the characters (actions.py)
        fixed = [b["who"] for b in beats if b.get("sit") or b.get("ride")]
        dr = AC.Director(cast_spec, AC.name_map({k: v for k, v in cast.items() if k in ids}), fixed=fixed,
                         still=loc == "boat" or (loc == "ghar" and rk_ in ("palki", "hold")))
        dr.prepare(lines, lambda ln_: ids.get(ln_.get("speaker")))
        n_lines = {sp: sum(1 for ln in lines if ln.get("speaker") == sp) for sp in change_here}
        said = {sp: 0 for sp in change_here}
        for ln in lines:
            sp = ln.get("speaker")
            text = ln["text"].strip()
            raw = str(ln.get("emotion") or "").lower()
            if sp not in ids:
                items, _g, _e = dr.line(ln, None)
                beats += AC.in_order(items, {"narrate": text, "shot_type": "wide"})
                continue
            actor = ids[sp]
            if sp in change_here:                           # the change: before its last line (or after its only one)
                said[sp] += 1
                if n_lines[sp] >= 2 and said[sp] == n_lines[sp]:
                    beats.append({"who": actor, "transform": True})
                    disguised.discard(sp)
                    revealed.add(sp)
            is_ghost = CH.get(actor).get("ghost") is not None and sp not in disguised
            emo = (GHOST_EMO.get(raw) if is_ghost else None) or EMO.get(raw) or ("scared" if raw in GHOST_EMO else None)
            if is_ghost and actor not in ghosts_seen:
                ghosts_seen.add(actor)
                if loc == "ghar":
                    world["door_open_at"] = 1.2                 # the door opens before the ghost is there
            to = last if last and last != actor else next((ids[o] for o in speakers if ids[o] != actor), None)
            b = {"who": actor, "say": text, "to": to}
            items, g_, e_ = dr.line(ln, actor, to)
            emo = emo or (None if is_ghost else e_)
            if emo:
                b["emotion"] = emo
            if g_:
                b["gesture"] = g_
            beats += AC.in_order(items, b)
            last = actor
            if sp in change_here and n_lines[sp] == 1 and sp not in revealed:
                beats.append({"who": actor, "transform": True})
                disguised.discard(sp)
                revealed.add(sp)
        beats.append({"pause": 0.9})
        if not cast_spec:                                   # a scene with only narration: an empty place
            cast_spec = []
        nat_ = sc.get("nature") if isinstance(sc.get("nature"), dict) else {}   # (5 Dec 2026) the scene's own wind
        w_ = {"calm": 0.2, "breeze": 0.6, "strong": 1.0, "storm": 1.35}.get(str(nat_.get("wind", "")).strip().lower())
        if w_ is not None and "_wind" not in world:
            world["_wind"] = w_
        if sc.get("blocking"):
            world["_blocking"] = str(sc["blocking"])[:300]
        if nat_:                                            # (14 Dec 2026) the sky / weather / moving things the
            world["_nature"] = " ".join(str(v) for v in nat_.values() if v)[:400]   # writer named -> skyfx
        if world.get("throne_sit") and "throne_sit_id" in locals():
            world["throne_sit"] = True
        scenes.append({"location": loc, "fps": 24, "aspect": aspect, "subtitles": True, "world": world,
                       "cast": cast_spec, "vehicles": vehicles, "beats": beats, "story_place": place})
        if world.get("throne_sit") and "throne_sit_id" in locals():
            scenes[-1]["throne_sit"] = throne_sit_id
        if pp_:                                             # the bible's drone shot, set piece and shot style
            if pp_.get("establish") and pp_.get("exterior"):
                scenes[-1]["establish_ext"] = pp_["exterior"]
            if pp_.get("setpiece"):
                scenes[-1]["setpiece_kind"] = pp_["setpiece"]
            if pp_.get("shot_style"):
                scenes[-1]["shot_style"] = pp_["shot_style"]
            if pp_.get("camera"):
                scenes[-1]["camera_note"] = pp_["camera"]
            if isinstance(pp_.get("staging"), dict):        # (18 Dec 2026) the logic engine's staging, by cast id
                stg_ = dict(pp_["staging"])
                by_id = {}
                for nm, v in (stg_.get("people") or {}).items():
                    nm_l = str(nm).strip().lower()
                    hit = next((ids[k] for k in ids if str(k).strip().lower() == nm_l), None) or next(
                        (ids[k] for k in ids if nm_l and (nm_l in str(k).lower() or str(k).lower() in nm_l)), None)
                    if hit:
                        by_id[hit] = v
                stg_["people"] = by_id
                scenes[-1]["staging"] = stg_
            if bib and not bib.get("modern", True):
                scenes[-1]["old_era"] = True
    beh = {str(c.get("name", "")).strip().lower(): str(c.get("behaviour") or "")[:200]
           for c in story.get("characters") or [] if isinstance(c, dict)}       # (5 Dec 2026) how each one acts
    return {"title": story.get("title", ""), "fade": 0.6, "scenes": scenes,
            "cast": {k: {"actor": v[0], "shown": v[1], **({"behaviour": beh[str(k).lower()]} if beh.get(str(k).lower()) else {})}
                     for k, v in cast.items()}}


def latest_story(path=None, key=None):
    path = path or os.path.join(ROOT, "assets", "today_scripts.json")
    d = json.load(open(path, encoding="utf-8"))
    k = key if key in d else sorted(d)[-1]
    return k, d[k]["story"]
