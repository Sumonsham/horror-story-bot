"""THE LOGIC ENGINE - real-world sense in every scene, before it is drawn (owner, 18 Dec 2026: "bristi porle ki bina
chata ba dokan ghor er chaal er samne bench e bose thakbe ... rastar pore mora te ki vabe bose thake? ei guloi logic";
"ultimate logic engine use korun jeno sob situation e sob kichu te logic dekhe sajabe").

TWO LAYERS
  1. THE AI'S COMMON SENSE (preprod.py, at write time): Gemini reads the whole story and, for every scene, stages it
     like real life - for every person WHERE (roadside, under a roof, at the counter, on a bench, in the doorway, on
     the cart, on a cot ...), the POSTURE (stand / sit / squat / lie / walk) and what is in the HAND (umbrella,
     lantern, torch, stick ...), the scene's LIGHT (moon / lantern / lamp post / fire / window / daylight) and whether
     people must SHELTER from rain. story.py maps it to the cast -> spec["staging"].
  2. THE HARD RULES (here, every scene, both bots and the Cartoon Studio - Scene() calls apply() first). Whatever the
     AI said, nothing impossible is drawn:
     R1 NO STOOL ON A ROAD      a mora only in a home yard / veranda / room; on a road, field, ghat, forest,
                                cremation ground people stand - or sit on a REAL seat (a shop's bench, a bus shed, a
                                cart, a vehicle, a chair the story names).
     R2 RAIN = A ROOF           people who stay put outdoors in the rain are under a roof: the place's shop gets a
                                tin AWNING (setpieces.py, drips at its edge) and everyone gathers under it; with no
                                shop a roadside tea stall stands there (the usual shelter of a Bengali road).
     R3 RAIN = AN UMBRELLA      people walking in the rain, or on open land (field, forest, river bank, cremation
                                ground) where no roof can be, hold an OPEN umbrella - never a ghost, never inside.
     R4 NOTHING WET INSIDE      the engine never adds an umbrella inside (the story's own words still win);
                                no rain falls inside (scene._raining).
     R5 NIGHT = A LIGHT         outdoors at night, walking, with no moon (rain / fog / storm), no lamp post, no fire,
                                no lit shop: the first person walking carries a hurricane LANTERN.
     R6 NO FILLER IN THE WAY    the passing toto / tram added to fill a road is dropped when the scene has a shop /
                                shelter or rain; a parked vehicle nobody rides never stands among the people or the
                                stall - it is moved out to the side.
     R7 THE ERA                 an old story (before ~1900) has no toto, auto, bus, car, tram, motorbike, phone, torch.
     R8 GHOSTS                  a ghost holds no umbrella / lantern / phone and needs no shelter.
     R9 STAGING HONOURED        the AI's posture / hand object is applied when it is possible (a sit only with a real
                                seat or at home, R1); a "stand" removes an engine-made stool.
Every decision is written to spec["_logic"]. LOGIC_ENGINE=0 off; one rule off: LOGIC_<NAME>=0 (NO_STOOL, SHELTER,
UMBRELLA, LANTERN, FILLER, ERA, STAGING)."""
import json
import os
import re

INDOOR = ("ghar", "sky", "boat", "train_inside", "bus_inside", "tram_inside", "car_inside")
OPEN_LAND = re.compile(r"field|paddy|forest|jungle|cremation|shmashan|river|bank|hill|grove|bamboo|maidan|tea_garden|"
                       r"pukur|pond|ghat|graveyard|kabar|bansh|mountain|seaside|beach", re.I)
HOMEY = re.compile(r"courtyard|uthon|uthan|yard|veranda|verandah|porch|dalan|home|bari|ashram|temple", re.I)
RAIN = ("rain", "storm", "drizzle", "monsoon", "বৃষ্টি", "বর্ষা", "ঝড়", "बारिश", "वर्षा")
DARK_WEATHER = ("rain", "storm", "fog", "mist", "cloud", "বৃষ্টি", "কুয়াশা", "ঝড়", "মেঘ")
SEAT_SETPIECES = ("tea", "sweets", "grocery", "paan", "vegetables", "fish", "tailor", "shop", "foodcart", "busstop",
                  "bench", "cart")
LIT_SETPIECES = ("tea", "sweets", "grocery", "paan", "vegetables", "fish", "tailor", "shop", "foodcart", "lamppost",
                 "shrine", "busstop")
MODERN_VEH = ("toto", "auto", "bus", "car", "tram", "bike", "motorbike", "train")
FILLER_IDS = ("toto", "tram")
GHOSTS = ("petni", "shakchunni", "brahmadaitya", "mamdo", "skandakata", "nishi", "begho", "jokkho", "dakini")
MODERN_HOLD = ("phone", "torch")
HOLDABLE = ("lantern", "torch", "stick", "basket", "bag", "book", "phone", "diya", "umbrella")


def on(rule=None):
    if os.environ.get("LOGIC_ENGINE", "1") == "0":
        return False
    return rule is None or os.environ.get("LOGIC_" + rule, "1") != "0"


def _world(spec):
    w = spec.get("world")
    return w if isinstance(w, dict) else {}


def _place_words(spec):
    w = _world(spec)
    return " ".join(str(x) for x in (spec.get("location"), w.get("kind"), w.get("place"), w.get("room"),
                                     spec.get("story_place"), w.get("setpiece")) if x)


def outdoor(spec):
    if str(spec.get("location") or "") in INDOOR:
        return False
    w = _world(spec)
    return not (w.get("room") or re.search(r"\broom\b|hall|chamber|inside|interior", str(w.get("kind") or ""), re.I))


def _txt(spec):
    w = _world(spec)
    return " ".join(str(x) for x in (spec.get("weather"), w.get("weather"), w.get("_nature"), w.get("place"),
                                     str(spec.get("part_text", ""))[:600]) if x).lower()


def raining(spec):
    """ONE truth for rain: the scene's own weather word when it is given, else the world's rain, else the words"""
    w = str(spec.get("weather") or "").lower()
    if w:
        return any(k in w for k in RAIN)
    try:
        if float(_world(spec).get("rain") or 0) > 0:
            return True
    except (TypeError, ValueError):
        pass
    return any(k in _txt(spec) for k in RAIN)


def night(spec):
    w = _world(spec)
    hs = w.get("hours")                               # [[t, hour], ...] - the hour at the scene's start
    if isinstance(hs, list) and hs and isinstance(hs[0], (list, tuple)) and len(hs[0]) > 1:
        try:
            h = float(hs[0][1]) % 24
            return h >= 18.5 or h < 5.5
        except (TypeError, ValueError):
            pass
    for k in ("hour", "_hour"):
        try:
            h = float(w.get(k))
            return h >= 18.5 or h < 5.5
        except (TypeError, ValueError):
            pass
    return str(spec.get("look", "")) in ("horror", "cinematic") or bool(spec.get("horror"))


def ghost(cid):
    c = str(cid)
    if c.endswith("__ghost") or "ghost" in c or c.split("__")[0] in GHOSTS:
        return True
    try:
        from tvtoon import characters as CH
        return str((CH.get(c) or {}).get("category", "")) == "ghost"
    except Exception:
        return False


def _end(spec):
    try:
        from tvtoon import setpieces as SP
        return SP._end(spec)
    except Exception:
        return 12.0


def _cast(spec):
    return [c for c in spec.get("cast") or [] if isinstance(c, dict) and c.get("id")]


def _beats(spec):
    return [b for b in spec.get("beats") or [] if isinstance(b, dict)]


def _riders(spec):
    return {b.get("who") for b in _beats(spec) if b.get("ride") or b.get("car_board")}


def _walkers(spec):
    return {b.get("who") for b in _beats(spec) if "walk_to" in b or b.get("arrive") or b.get("exit") or b.get("enter")}


def _stand_beat(b):
    return {"pause": 0.0 if b.get("already") else 1.0, "with_prev": True, **({"at": b["at"]} if "at" in b else {})}


def _drop_vehicle(spec, vid, notes, why):
    spec["vehicles"] = [v for v in spec.get("vehicles") or [] if v.get("id") != vid]
    spec["beats"] = [b for b in spec.get("beats") or [] if not (isinstance(b, dict) and b.get("vehicle") == vid)]
    notes.append(f"R6 the {vid} is left out ({why})")


def _hold(spec, cid, what, notes, rule):
    held = spec.setdefault("props_held", {})
    if held.get(cid) or ghost(cid):
        return
    if what == "umbrella":
        end = _end(spec)
        spec.setdefault("beats", []).append({"who": cid, "at": 0.05, "with_prev": True, "background": True, "sec": end,
                                             "_logic": True,
                                             "ix": {"kind": "use", "use": "umbrella", "who": cid, "sec": end}})
        held[cid] = "_umbrella"
    else:
        held[cid] = what
    notes.append(f"{rule} {cid} holds a {what}")


def apply(spec, log=None):
    """make the scene follow real-world sense; returns the same spec (changed in place); never raises"""
    if not isinstance(spec, dict) or spec.get("_logic") is not None or not on():
        return spec
    notes = []
    spec["_logic"] = notes
    try:
        words = _place_words(spec)
        out = outdoor(spec)
        rain = raining(spec) and out
        spec["_raining"] = rain                        # scene._raining / the world follow this one decision
        if not raining(spec) and isinstance(spec.get("world"), dict) and spec["world"].get("rain"):
            spec["world"]["rain"] = 0
            notes.append("rain: none in this scene")
        dark = night(spec)
        old = bool(spec.get("old_era"))
        stg = spec.get("staging") if isinstance(spec.get("staging"), dict) and on("STAGING") else {}
        ppl = stg.get("people") if isinstance(stg.get("people"), dict) else {}
        homey = bool(HOMEY.search(words))
        open_land = bool(OPEN_LAND.search(words))
        humans = [c["id"] for c in _cast(spec) if not ghost(c["id"])]
        riders = _riders(spec)
        walkers = (_walkers(spec) | {c for c, v in ppl.items() if (v or {}).get("posture") in ("walk", "run")}) & set(humans)
        stay = [c for c in humans if c not in walkers and c not in riders
                and (ppl.get(c) or {}).get("where") != "on_vehicle"]

        # R7 the era
        if old and on("ERA"):
            for v in list(spec.get("vehicles") or []):
                if v.get("kind") in MODERN_VEH and not any(b.get("ride") == v.get("id") for b in _beats(spec)):
                    _drop_vehicle(spec, v.get("id"), notes, "an old story")
            for v in ppl.values():
                if isinstance(v, dict) and v.get("holds") in MODERN_HOLD:
                    v["holds"] = "lantern" if v.get("holds") == "torch" else "none"

        # R2 rain + people who stay put (not at home; on open land only when the AI says they shelter) -> a roof
        sp_ = spec.get("setpiece") or spec.get("tea_stall") or {}
        shelter = False
        if rain and stay and not homey and (not open_land or stg.get("shelter")) and on("SHELTER"):
            try:
                from tvtoon import setpieces as SP
                if not sp_:
                    spec["setpiece_kind"] = spec.get("setpiece_kind") or "tea"
                    SP.plan(spec, "", "", {})
                    sp_ = spec.get("setpiece") or {}
                if sp_ and sp_.get("kind", "shop") == "shop":
                    sp_["awning"] = True
                    sp_["shelter"] = list(stay)
                    sx = float(sp_.get("x", 1600))           # together under the roof, left of the counter
                    k_ = 0
                    for c in _cast(spec):
                        if c["id"] in stay and c["id"] != sp_.get("seller"):
                            c["x"] = sx - 420 - k_ * 230
                            c["z"] = min(float(c.get("z", 0.0) or 0.0), 0.12)
                            k_ += 1
                    shelter = True
                    notes.append(f"R2 rain: {len(stay)} person(s) under the {sp_.get('what', 'shop')}'s roof")
                elif sp_ and sp_.get("what") == "busstop":
                    shelter = True
                    notes.append("R2 rain: under the bus shed")
            except Exception as e:
                notes.append(f"R2 skipped: {str(e)[:80]}")
        sp_ = spec.get("setpiece") or spec.get("tea_stall") or {}

        # R6 the filler vehicle out when there is a shop / rain; a parked vehicle never among the people
        if on("FILLER"):
            for v in list(spec.get("vehicles") or []):
                vid = v.get("id")
                ridden = any(b.get("ride") == vid for b in _beats(spec))
                if vid in FILLER_IDS and not ridden and (sp_ or rain):
                    _drop_vehicle(spec, vid, notes, "a shop / rain in the scene")
                    continue
                moving = any(b.get("vehicle") == vid and "drive_to" in b for b in _beats(spec))
                if not ridden and not moving:
                    xs = [float(c.get("x", 1600)) for c in _cast(spec)] + \
                         ([float(sp_["x"])] if sp_.get("x") is not None else [])
                    if xs and min(abs(float(v.get("x", 0)) - x) for x in xs) < 650:
                        v["x"] = max(xs) + 1100
                        notes.append(f"R6 the parked {v.get('kind')} moved out of the people's way")
        has_seat = bool(sp_ and sp_.get("what") in SEAT_SETPIECES) or bool(spec.get("chairs")) or bool(
            [v for v in spec.get("vehicles") or [] if v.get("id") not in FILLER_IDS])

        # R9 the AI's staging (R1 still guards every sit)
        if ppl:
            nb = []
            for b in _beats(spec):
                who = b.get("who")
                pst = (ppl.get(who) or {}).get("posture")
                if b.get("sit") and pst in ("stand", "walk", "run") and not b.get("throne") and who not in riders:
                    nb.append(_stand_beat(b))
                    notes.append(f"R9 {who} stands (staging)")
                    continue
                nb.append(b)
            spec["beats"] = nb
            sitting = {b.get("who") for b in _beats(spec) if b.get("sit")}
            for who, v in ppl.items():
                if who not in humans or not isinstance(v, dict):
                    continue
                if v.get("posture") == "sit" and who not in sitting and who not in riders and who not in walkers \
                        and (has_seat or homey or not out):
                    spec["beats"].insert(min(1, len(spec["beats"])),
                                         {"who": who, "sit": True, "already": True, "with_prev": True,
                                          "prop": (not out) or homey})
                    notes.append(f"R9 {who} sits (staging, a real seat)")
                h = v.get("holds")
                if h in HOLDABLE and not (h == "umbrella" and (not out or not rain)):
                    _hold(spec, who, h, notes, "R9")

        # R1 no stool on a road
        if on("NO_STOOL") and out and not homey and not has_seat:
            nb = []
            for b in _beats(spec):
                if b.get("sit") and b.get("prop", True) and not b.get("throne") and b.get("who") not in riders:
                    nb.append(_stand_beat(b))
                    notes.append(f"R1 {b.get('who')}: no stool on the {spec.get('location') or 'road'} - stands")
                else:
                    nb.append(b)
            spec["beats"] = nb

        # R3 rain + walking / open land -> an open umbrella
        if rain and on("UMBRELLA"):
            for c in humans:
                if c not in riders and (c in walkers or not shelter):
                    _hold(spec, c, "umbrella", notes, "R3 rain:")
        # R4 never an umbrella inside
        if not out:
            n0 = len(spec.get("beats") or [])
            spec["beats"] = [b for b in spec.get("beats") or [] if not (
                isinstance(b, dict) and b.get("_logic") and isinstance(b.get("ix"), dict)
                and b["ix"].get("use") == "umbrella")]                # (the story's own words always win)
            if len(spec["beats"]) < n0:
                notes.append("R4 no umbrella inside")

        # R5 night outdoors, walking, nothing lights the way -> a lantern
        if dark and out and on("LANTERN"):
            moon_ok = not any(k in _txt(spec) for k in DARK_WEATHER) and stg.get("light") in ("", "moon", None)
            lit = (sp_ and sp_.get("what") in LIT_SETPIECES) or stg.get("light") in ("lamp_post", "fire", "window") or \
                any(str(v).startswith(("lantern", "torch", "diya")) for v in (spec.get("props_held") or {}).values())
            movers = [c for c in humans if c in walkers]
            if movers and not lit and (not moon_ok or stg.get("light") in ("lantern", "none")):
                held = spec.get("props_held") or {}
                who = next((c for c in movers if not held.get(c)), None)
                if who:
                    _hold(spec, who, "lantern", notes, "R5 dark night:")
    except Exception as e:
        notes.append(f"logic error: {str(e)[:120]}")
    if spec.get("props_held"):                         # the umbrella marker is not a drawn prop (things.py draws it)
        spec["props_held"] = {k: v for k, v in spec["props_held"].items() if v != "_umbrella"}
    if notes and log:
        try:
            log("  logic: " + " | ".join(notes))
        except Exception:
            pass
    return spec


def report(spec):
    return json.dumps(spec.get("_logic") or [], ensure_ascii=False)


# ============================================================ R10 AGE = SIZE (episode level, before anything is drawn)
# (owner, 18 Dec 2026: "bama er choto belar kotha bolchen othocho bama ke apni sobar theke boro kore rekhechen ...
# jar jemon boyos sei onujayi character hobe size") - every character is drawn at the size of the age the STORY gives
# it in this episode: a person with a child form (Bama -> the boy Bama) is played by that form while a child; anyone
# else gets the body height + head count of his age (the same face). An elder is never taller than in his prime.
CHILD_FORM = {"bamakhepa": "bama_balak"}
AGE_RX = [(r"শিশু|বাচ্চা|খোকা|খুকি|baby|infant|toddler", 4), (r"বালক|বালিকা|ছোট্ট|ছোটবেলা|কিশোর|boy|girl|child|kid", 10),
          (r"কিশোরী|teen|কৈশোর", 14)]


def height_for_age(age, adult_h):
    a = float(age)
    for lim, h in ((3, 0.42), (6, 0.52), (9, 0.60), (12, 0.66), (15, 0.80), (17, 0.90)):
        if a <= lim:
            return min(h, adult_h)
    if a >= 65:
        return min(adult_h, 0.96)
    return adult_h


def heads_for_age(age, adult_heads):
    a = float(age)
    for lim, n in ((3, 3.0), (6, 3.3), (9, 3.6), (12, 4.0), (15, 4.6), (17, 5.0)):
        if a <= lim:
            return min(n, adult_heads)
    return adult_heads


def _story_age(ch):
    try:
        return float(str(ch.get("age")).split()[0].strip("+~"))
    except (TypeError, ValueError, AttributeError):
        pass
    t = " ".join(str(ch.get(k, "")) for k in ("look", "description", "role", "name")).lower()
    for rx, a in AGE_RX:
        if re.search(rx, t):
            return float(a)
    return None


def _swap_id(obj, old, new):
    if isinstance(obj, dict):
        return {k: (new if isinstance(v, str) and v == old else _swap_id(v, old, new)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_swap_id(v, old, new) for v in obj]
    return obj


# R11 EVERYONE AGES TOGETHER (owner, 18 Dec 2026: "jokhon bama boro hochhe tahole tar maa er keno boyos barche na")
# In a story told across a life (a series part, a flashback ...) every person's age follows the SAME clock: the hero's
# age in this part + how many years older each person is than him (the series' life table, else learnt the first
# time the story gives both ages - assets/life_ledger.json - else the relation: a mother ~22 years older, a father
# ~30, a grandparent ~50, an elder sibling ~5, a younger one ~-4). The age then shows: the size (R10) and the look -
# hair greying from 50, white from 65 (an elder already stoops in the engine).
REL_OFFSET = [(r"grand|দাদু|ঠাকুমা|ঠাকুরদা|দিদিমা|নানা|নানি|दादा|दादी", 50), (r"\bmother\b|\bমা\b|মাতা|জননী|माँ|मां", 22),
              (r"\bfather\b|বাবা|পিতা|पिता|बाबा", 30), (r"uncle|aunt|কাকা|কাকি|মামা|মাসি|পিসি|চাচা|चाचा|मामा", 26),
              (r"elder (?:sister|brother)|দিদি|দাদা|दीदी|भैया", 5), (r"younger|ছোট ভাই|ছোট বোন|छोटा भाई|छोटी बहन", -4),
              (r"\bguru\b|গুরু|सद्गुरु", 40)]
LIFE_LEDGER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "life_ledger.json")


def _ledger(path=LIFE_LEDGER):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def life_ages(story, log=None, path=LIFE_LEDGER):
    """R11: the story's characters get ages on one clock; returns notes; never raises"""
    notes = []
    life = story.get("_series_life") if isinstance(story.get("_series_life"), dict) else None
    if not life or not on("AGE_CLOCK"):
        return notes
    try:
        hero_age = float(life.get("hero_age"))
    except (TypeError, ValueError):
        return notes
    sid = str(life.get("id") or "series")
    led = _ledger(path)
    learnt = led.setdefault(sid, {})
    offs = {str(k).lower(): float(v) for k, v in (life.get("offsets") or {}).items()}
    heroes = [str(h).lower() for h in life.get("hero") or []]
    for ch in story.get("characters") or []:
        if not isinstance(ch, dict):
            continue
        name = str(ch.get("name") or "").lower()
        words = " ".join(str(ch.get(k, "")) for k in ("name", "name_local", "role", "look", "relation", "description")).lower()
        if any(h and h in name for h in heroes):
            ch["age"] = int(hero_age)
            continue
        off = next((v for k, v in offs.items() if k and k in words), None)
        if off is None:
            off = learnt.get(name)
        if off is None and ch.get("age") not in (None, ""):
            try:                                           # learnt once, kept for every later part
                learnt[name] = float(str(ch["age"]).split()[0]) - hero_age
                continue
            except (TypeError, ValueError):
                pass
        if off is None:
            off = next((v for rx, v in REL_OFFSET if re.search(rx, words)), None)
        if off is None:
            continue
        new_age = max(1, int(round(hero_age + off)))
        if str(ch.get("age")) != str(new_age):
            notes.append(f"R11 {ch.get('name')}: age {new_age} (the hero is {int(hero_age)})")
        ch["age"] = new_age
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(led, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    if notes and log:
        try:
            log("  logic: " + " | ".join(notes))
        except Exception:
            pass
    return notes


def _aged_hair(spec, age):
    """grey from 50, white from 65 - the hair, beard and moustache colours"""
    if age < 50:
        return {}
    col = "#9a9690" if age < 65 else "#e4e2dc"
    cols = {k: col for k in (spec.get("colours") or {}) if k in ("hair", "beard", "moustache", "brow")}
    return {"colours": cols} if cols else {}


def fit_ages(ep, story, log=None):
    """R10 + R11 for a whole planned episode (both bots, main.py after the plan); returns the notes; never raises"""
    notes = []
    if not on("AGE_SIZE") or not isinstance(ep, dict):
        return notes
    try:
        notes += life_ages(story, log)
    except Exception as e:
        notes.append(f"R11 skipped: {str(e)[:100]}")
    try:
        from tvtoon import characters as CH
        cast_map = ep.get("cast") or {}
        for ch in story.get("characters") or []:
            if not isinstance(ch, dict):
                continue
            age = _story_age(ch)
            row = cast_map.get(ch.get("name")) or next((v for k, v in cast_map.items()
                                                         if str(k).strip().lower() == str(ch.get("name", "")).strip().lower()), None)
            if age is None or not isinstance(row, dict) or not row.get("actor"):
                continue
            actor = str(row["actor"]).split("__")[0]
            spec = CH.get(actor) or {}
            try:
                a_age = float(spec.get("age") or 30)
            except (TypeError, ValueError):
                a_age = 30.0
            base_id = re.sub(r"_v[0-9a-f]{6}$", "", actor)              # (a dressed variant of the same person)
            if age < 16 and a_age >= 18 and CHILD_FORM.get(base_id) and CHILD_FORM[base_id] in CH.SPECS:
                kid = CHILD_FORM[base_id]                                 # his own child form plays him
                ep["scenes"] = [_swap_id(sc, actor, kid) for sc in ep.get("scenes") or []]
                row["actor"] = str(row["actor"]).replace(actor, kid)
                notes.append(f"R10 {ch.get('name')} is {int(age)} in this story: the child {kid} plays him")
                continue
            aged = _aged_hair(spec, age) if age >= 50 and age > a_age + 8 else {}
            if aged or (age >= 50 and abs(age - a_age) > 8):          # R11: older in this part -> grey / white hair
                patch_a = dict(aged, age=int(age))
                for sc in ep.get("scenes") or []:
                    for c in sc.get("cast") or []:
                        if str(c.get("id", "")).split("__")[0] == actor:
                            p_ = dict(c.get("patch") or {})
                            for k_, v_ in patch_a.items():
                                if isinstance(v_, dict):
                                    p_.setdefault(k_, {}).update(v_)
                                else:
                                    p_[k_] = v_
                            c["patch"] = p_
                if aged:
                    notes.append(f"R11 {ch.get('name')} at {int(age)}: hair {'white' if age >= 65 else 'greying'}")
            grown = {v: k for k, v in CHILD_FORM.items()}
            if age >= 16 and grown.get(base_id) and grown[base_id] in CH.SPECS:   # grown up: his adult form plays him
                big = grown[base_id]
                ep["scenes"] = [_swap_id(sc, actor, big) for sc in ep.get("scenes") or []]
                row["actor"] = str(row["actor"]).replace(actor, big)
                notes.append(f"R10 {ch.get('name')} is {int(age)} in this story: the grown {big} plays him")
                continue
            adult_h = float(spec.get("height") or 0.95)
            want_h = height_for_age(age, adult_h if a_age >= 18 else 0.95)
            want_n = heads_for_age(age, float(spec.get("heads") or 4.6))
            if abs(want_h - float(spec.get("height") or want_h)) / max(0.3, want_h) > 0.12:
                patch = {"height": round(want_h, 3), "heads": round(want_n, 2), "age": int(age)}
                for sc in ep.get("scenes") or []:
                    for c in sc.get("cast") or []:
                        if str(c.get("id", "")).split("__")[0] == actor:
                            c["patch"] = dict(c.get("patch") or {}, **patch)
                notes.append(f"R10 {ch.get('name')} ({actor}) drawn at age {int(age)}: height {spec.get('height')} -> {want_h}")
    except Exception as e:
        notes.append(f"R10 skipped: {str(e)[:120]}")
    if notes and log:
        try:
            log("  logic: " + " | ".join(notes))
        except Exception:
            pass
    return notes
