"""Every THING the story names is drawn and shown when it is named (owner, 20 Dec 2026: "Ei gulo sob nikhut vabe kore duto
bot ei push korun" - the narration spoke of a sal-leaf packet, an old iron spinning top, a carved wooden chest, a jar of
nolen gur, a palm-leaf manuscript, a well, a broken boat ... and the picture never showed them).

1. `catalogue(story)` - once per story, Gemini reads the production bible's SHOW lists (what each scene must show) and
   the story's own lines and returns the PHYSICAL objects our drawings do not already have: an id, the English name,
   the EXACT words the story uses for it (Bengali / Hindi / English), its real size (hand / small / medium / large /
   huge) and where it is (hand / ground / table / wall / background / water). Light, mist, faces, feelings, sky are
   not objects and are left out. Saved in story["_objects"].
2. `art(obj)` - each object is drawn ONCE as a flat 2D cartoon SVG by Gemini (set_studio's checked SVG pipeline),
   rendered to PNG and kept for good in assets/object_art/<id>.png (the next story that names it draws it at once).
3. `for_part(story, part_text)` - the objects whose words occur in a part -> spec["objects"]; the scene stands each one at
   its real size beside / behind the people (`place`, `draw`), the camera goes to it while a line names it
   (scene._vary_shots), and a person who picks it up / holds / gives it holds THIS drawing (props.draw falls back to it).
Free: Gemini text only, cached; at most OBJECT_ART_MAX (12) new drawings a story. OBJECT_ART=0 = off.
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(HERE, "assets", "object_art")
SURF = {}            # id -> cairo ImageSurface (filled by the scene that uses it)
CURRENT = []         # the part being planned: its objects (actions.py picks the held thing from them)
SIZE_K = {"hand": 0.10, "small": 0.22, "medium": 0.5, "large": 0.95, "huge": 1.6}   # of a standing person's height

KNOWN = ("fireplace table chair curtain almirah wardrobe clock portrait painting mirror bookshelf book candle lantern lamp "
         "chandelier bed trunk cobweb piano telephone phone rack stairs door window diya umbrella broom drum bell money "
         "notes plate rice tea glass cup kettle stove fire letter diary pen tubewell shrine bus stop lamp post "
         "haystack bullock cart post box bench car bus auto toto rickshaw bicycle motorbike palm banana bamboo "
         "bag stick lathi torch")

PROMPT = """You are the prop master of a Bengali 2D cartoon. Below are the story's lines and, per scene, what the
director wants SEEN. List the PHYSICAL OBJECTS the story names that a viewer must see when the narrator or a character
speaks of them (a sal-leaf packet, an iron spinning top, a carved chest, a jar, a manuscript, a broken boat, a well ...).
Leave out: light, glow, mist, smoke, darkness, sky, weather, sounds, smells, feelings, faces, expressions, body parts,
people, animals, ghosts, clothes being worn, rooms, floors, walls, roads, and these things we already draw: {known}.
For each object answer:
- "id": short ascii snake_case
- "en": its name in English (a few words, what it looks like: material, colour, old/new)
- "words": the EXACT words / phrases of the story text that name it (copy them from the text; 1-4 of them)
- "size": hand (fits in a hand) | small (up to knee) | medium (up to waist / chest) | large (person-size) | huge (bigger)
- "where": hand | ground | table | wall | background | water
At most {n} objects, the most important first. Answer ONLY JSON: {{"objects": [...]}}

STORY TEXT:
{text}

DIRECTOR'S SHOW LISTS:
{show}"""


def on():
    return os.environ.get("OBJECT_ART", "1") != "0"


def _text_fn():
    try:
        import set_studio as SS
        return SS.gemini_text
    except Exception:
        return None


def _json(txt):
    m = re.search(r"\{[\s\S]*\}", str(txt or ""))
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _story_text(story, cap=9000):
    out = []
    for sc in story.get("scenes") or []:
        out.append("# " + str(sc.get("place", "")))
        for ln in sc.get("lines") or []:
            out.append(str(ln.get("text", "")))
    return "\n".join(out)[:cap]


def catalogue(story, log=print, text_fn=None):
    """-> list of objects (also kept in story["_objects"])"""
    if not on():
        return []
    if isinstance(story.get("_objects"), list):
        return story["_objects"]
    text_fn = text_fn or _text_fn()
    bib = story.get("_preprod") if isinstance(story.get("_preprod"), dict) else {}
    show = "\n".join(f"scene {s.get('i')}: {', '.join(map(str, s.get('show') or []))}" for s in (bib.get("scenes") or [])
                     if s.get("show"))[:3000]
    objs = []
    if text_fn:
        try:
            r = _json(text_fn(PROMPT.format(known=KNOWN, n=int(os.environ.get("OBJECT_ART_MAX", "12")),
                                            text=_story_text(story), show=show or "-")))
            txt = _story_text(story, 40000)
            for o in (r or {}).get("objects") or []:
                words = [w for w in (o.get("words") or []) if isinstance(w, str) and len(w.strip()) >= 2 and w.strip() in txt]
                oid = re.sub(r"[^a-z0-9_]", "", str(o.get("id") or "").lower())[:40]
                if not oid or not words:
                    continue                             # an object the story does not really name is not drawn
                objs.append({"id": oid, "en": str(o.get("en") or oid)[:80], "words": words[:4],
                             "size": o.get("size") if o.get("size") in SIZE_K else "small",
                             "where": str(o.get("where") or "ground")})
        except Exception as e:
            log("  prop master skipped:", str(e)[:100])
    if not objs:                                         # no Gemini: the story's own words for things we can draw
        objs = _rules_catalogue(story)
    story["_objects"] = objs
    if objs:
        log(f"  prop master: {len(objs)} things the story names - " + ", ".join(o["en"] for o in objs)[:300])
    return objs


SIZE_OF = {"chest": "small", "pot": "small", "bottle": "hand", "bundle": "hand", "book": "hand", "stick": "medium",
           "top": "hand", "ball": "hand", "boat": "huge", "dish": "hand", "jewel": "hand", "tool": "small", "lamp": "hand",
           "basket": "small", "bucket": "small", "cloth": "small", "idol": "small", "clock": "hand"}


def _rules_catalogue(story):
    """the things the story names, found by our own word lists (Bengali / Hindi / English) - when Gemini cannot help"""
    txt = _story_text(story, 40000)
    out, seen = [], set()
    for fam, rx in FAMILY:
        for m in re.finditer(rx, txt, re.I):
            w = m.group(0)
            if len(w) < 2 or fam in seen:
                continue
            seen.add(fam)
            # the whole word as the story writes it (a Bengali word with its ending)
            m2 = re.search(re.escape(w) + r"[ঀ-৿ऀ-ॿa-z]*", txt[m.start():m.start() + 40], re.I)
            word = m2.group(0) if m2 else w
            out.append({"id": f"{fam}_{hashlib.md5(word.encode()).hexdigest()[:6]}", "en": f"{w} ({fam})", "words": [w],
                        "size": SIZE_OF.get(fam, "small"), "where": "ground", "_fam": fam})
            break
    return out[:10]


def _png(oid):
    return os.path.join(DIR, f"{oid}.png")


def art(obj, log=print, text_fn=None):
    """the object's drawing (PNG path) - drawn once by Gemini as a checked SVG, kept for good"""
    p = _png(obj["id"])
    if os.path.exists(p):
        return p
    text_fn = text_fn or _text_fn()
    if not text_fn or os.environ.get("OBJECT_ART_GEMINI", "1") == "0":
        return own_drawing(obj, log)
    try:
        import set_studio as SS
        from PIL import Image
        why = ""
        for t in range(2):
            svg = SS.svg_clean(text_fn(SS.ELEMENT_PROMPT.format(
                name=obj["en"], desc=f"a single object, seen from the front at eye level, {obj['size']} size",
                when="neutral light", colours="its own natural colours", style=SS.STYLE)
                + (f"\nThe last drawing failed the check: {why}. Fix that." if why else "")))
            img = SS.render_svg(svg, 400) if svg else None
            ok, why = SS.element_qc(img)
            if ok:
                os.makedirs(DIR, exist_ok=True)
                Image.fromarray(img).save(p)
                return p
    except Exception as e:
        log("  Gemini could not draw", obj.get("id"), "-", str(e)[:80])
    return own_drawing(obj, log)


def own_drawing(obj, log=print):
    """(owner, 20 Dec 2026: "Gemini na parle onno vabei baniye ditey hobe") our own drawing of it"""
    try:
        from PIL import Image
        os.makedirs(DIR, exist_ok=True)
        p = _png(obj["id"])
        Image.fromarray(procedural(obj)).save(p)
        return p
    except Exception as e:
        log("  own drawing failed:", obj.get("id"), str(e)[:80])
        return None


def prepare(story, log=print):
    """catalogue + drawings for the whole story (one call, before the parts are made)"""
    objs = catalogue(story, log=log)
    n_new = 0
    for o in objs:
        if os.path.exists(_png(o["id"])):
            o["png"] = _png(o["id"])
            continue
        if n_new >= int(os.environ.get("OBJECT_ART_MAX", "12")):
            p = own_drawing(o, log)                      # over the Gemini budget: our own drawing, never left out
            if p:
                o["png"] = p
            continue
        p = art(o, log=log)
        n_new += 1
        if p:
            o["png"] = p
    have = [o for o in objs if o.get("png")]
    if objs:
        log(f"  prop master: {len(have)} of {len(objs)} things drawn ({n_new} new drawings)")
    return have


def for_part(story, part_text):
    t = str(part_text or "")
    return [dict(o) for o in (story.get("_objects") or []) if o.get("png") and any(w in t for w in o.get("words") or [])]


# ------------------------------------------------------------------------------------ in the scene
def load(o):
    if o["id"] in SURF:
        return SURF[o["id"]]
    try:
        import cairo
        s = cairo.ImageSurface.create_from_png(o["png"])
        SURF[o["id"]] = s
        return s
    except Exception:
        return None


def place(scene):
    """stand each of the part's objects at its real size: big things behind / beside the people, small ones on the
    ground near them, wall things on the wall -> scene.objects = [dict(x, y, h, w, surf, rx)]"""
    scene.objects = []
    objs = scene.spec.get("objects") or []
    if not objs or not scene.order:
        return
    xs = [scene.perf[c].x_at(0.0) for c in scene.order]
    mid = (min(xs) + max(xs)) / 2
    left, right = min(xs), max(xs)
    try:
        ph = max(scene.reach(c, 0.0) for c in scene.order)
    except Exception:
        ph = 900.0
    gy = scene.gy(scene.order[0])
    for i, o in enumerate(objs[:6]):
        surf = load(o)
        if surf is None:
            continue
        h = ph * SIZE_K.get(o.get("size"), 0.22)
        w = h * surf.get_width() / max(1, surf.get_height())
        side = -1 if i % 2 == 0 else 1
        where = o.get("where", "ground")
        if o.get("size") in ("large", "huge") or where == "background":
            x = (left - 420 - 260 * (i // 2) - w / 2) if side < 0 else (right + 420 + 260 * (i // 2) + w / 2)
            y, back = gy - 40, True
        elif where == "wall":
            x, y, back = mid + side * (360 + 200 * i), gy - ph * 0.55, True
        else:
            x = (left - 190 - 150 * (i // 2)) if side < 0 else (right + 190 + 150 * (i // 2))
            y, back = gy + 6, False
        rx = "|".join(re.escape(w_) for w_ in o.get("words") or [])
        scene.objects.append({"id": o["id"], "x": x, "y": y, "h": h, "w": w, "surf": surf, "rx": rx, "back": back})


OBJ_MOTION = {"spin_top", "push", "pull", "throw", "row", "lift", "dig", "stir", "hammer", "wipe", "wash"}


def _motion(scene, ob, t):
    """(dx, dy, rot, sx) of an object worked on by someone's motion now (a top spins, a boat is pushed off ...)"""
    import math
    for cid in scene.order:
        pf = scene.perf.get(cid)
        for g in getattr(pf, "gestures", None) or []:
            name = g[2]
            if name not in OBJ_MOTION or not (g[0] <= t <= g[1] + (6.0 if name == "spin_top" else 0.6)):
                continue
            try:
                if abs(pf.x_at(t) - ob["x"]) > 900:
                    continue
            except Exception:
                pass
            u = max(0.0, min(1.0, (t - g[0]) / max(0.3, g[1] - g[0])))
            dirx = 1.0 if ob["x"] >= pf.x_at(t) else -1.0
            if name == "spin_top":                        # thrown down at the end of the wind-up, then it spins
                if t < g[0] + 0.7 * (g[1] - g[0]):
                    return None
                sp = t - (g[0] + 0.7 * (g[1] - g[0]))
                return (0.0, 0.0, 0.10 * math.sin(sp * 9.0) * max(0.2, 1 - sp / 7), 0.75 + 0.25 * abs(math.cos(sp * 22.0)))
            if name == "push":
                return (dirx * 160 * u, 0.0, 0.0, 1.0)
            if name == "pull":
                return (-dirx * 120 * u, 0.0, 0.0, 1.0)
            if name == "throw":
                return (dirx * 500 * u, -300 * math.sin(math.pi * u), 3.0 * u, 1.0)
            if name == "lift":
                return (0.0, -0.4 * ob["h"] * u, 0.0, 1.0)
            if name == "row":
                return (0.0, 6 * math.sin(t * 3.0), 0.03 * math.sin(t * 1.5), 1.0)
            return (0.0, 0.0, 0.03 * math.sin(t * 12.0), 1.0)   # worked on: a small shake (dig, stir, hammer, wash)
    return None


def draw(ctx, scene, t):
    import cairo
    for ob in getattr(scene, "objects", None) or []:
        if ob["id"] in (getattr(scene, "ix_owner", None) or {}):
            continue                                     # picked up / given: interact.py draws it (ground or hand)
        s = ob["h"] / ob["surf"].get_height()
        mo = None
        try:
            mo = _motion(scene, ob, t)
        except Exception:
            mo = None
        ctx.save()
        if mo:
            dx_, dy_, rot_, sx_ = mo
            ctx.translate(ob["x"] + dx_, ob["y"] + dy_)
            ctx.rotate(rot_)
            ctx.scale(sx_, 1.0)
            ctx.translate(-ob["x"], -ob["y"])
        ctx.translate(ob["x"] - ob["w"] / 2, ob["y"] - ob["h"])
        ctx.scale(s, s)
        ctx.set_source_surface(ob["surf"], 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint()
        ctx.restore()
        ctx.save()                                       # a soft contact shadow
        ctx.translate(ob["x"], ob["y"])
        ctx.scale(ob["w"] * 0.55, 10)
        ctx.arc(0, 0, 1, 0, 6.2832)
        ctx.set_source_rgba(0, 0, 0, 0.18)
        ctx.fill()
        ctx.restore()


def draw_held(ctx, oid, s):
    """props.draw's fallback: this object in a hand (grip at the origin, hanging down), s = the prop size"""
    surf = SURF.get(oid)
    if surf is None:
        return False
    import cairo
    k = s * 0.9 / max(surf.get_width(), surf.get_height())
    ctx.save()
    ctx.translate(-surf.get_width() * k / 2, -surf.get_height() * k * 0.15)
    ctx.scale(k, k)
    ctx.set_source_surface(surf, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint()
    ctx.restore()
    return True


# ------------------------------------------------------------------------------------ our own drawing (no Gemini)
MATERIAL = [(r"\bgold|golden|brass|সোনা|পিতল", (0.86, 0.66, 0.22)), (r"silver|রুপো|রূপো", (0.78, 0.80, 0.84)),
            (r"copper|তামা", (0.72, 0.42, 0.24)), (r"iron|metal|steel|tin|লোহা|লোহার|টিন", (0.42, 0.44, 0.48)),
            (r"clay|earthen|terracotta|mud|মাটির", (0.70, 0.40, 0.26)), (r"\bsal\b|leaf|শালপাতা|পাতার", (0.42, 0.58, 0.28)),
            (r"bamboo|jute|straw|cane|বাঁশ|পাট|খড়", (0.78, 0.64, 0.38)), (r"paper|palm-leaf|palm leaf|পুঁথি|কাগজ", (0.90, 0.84, 0.66)),
            (r"glass|কাচ", (0.70, 0.84, 0.90)), (r"stone|পাথর", (0.62, 0.60, 0.56)), (r"wood|wooden|কাঠ", (0.52, 0.34, 0.20)),
            (r"\bred\b|লাল", (0.76, 0.18, 0.16)), (r"\bblue\b|নীল", (0.22, 0.38, 0.70)), (r"\bgreen\b|সবুজ", (0.24, 0.56, 0.30)),
            (r"\bwhite\b|সাদা", (0.92, 0.92, 0.88)), (r"\bblack\b|কালো", (0.16, 0.15, 0.15)), (r"yellow|হলুদ", (0.92, 0.78, 0.22))]
FAMILY = [("chest", r"chest|trunk|box|crate|case|casket|sinduk|সিন্দুক|বাক্স|পেটি"),
          ("pot", r"\bjar|pot\b|pitcher|handi|kolshi|kalash|vase|urn|হাঁড়ি|কলসি|ঘটি|মটকা"),
          ("bottle", r"bottle|flask|vial|শিশি|বোতল"),
          ("bundle", r"\bbag|sack|packet|bundle|pouch|parcel|package|ঠোঙা|পুঁটলি|থলে|বস্তা"),
          ("book", r"book|manuscript|diary|notebook|ledger|scroll|letter|paper|map|পুঁথি|খাতা|বই|চিঠি"),
          ("stick", r"stick|staff|\brod\b|\bcane\b|\bpole\b|spear|lathi|oar|paddle|trident|লাঠি|দাঁড়|বৈঠা|লগি|ত্রিশূল"),
          ("top", r"spinning top|\btop\b|লাট্টু"), ("ball", r"ball|fruit|stone|egg|mango|coconut|বল|ফল|ডিম|নারকেল"),
          ("boat", r"boat|canoe|dinghy|নৌকা|ডিঙি"), ("dish", r"plate|bowl|dish|tray|thali|থালা|বাটি"),
          ("jewel", r"coin|ring|necklace|bead|bangle|jewel|mala|locket|মালা|আংটি|কয়েন|পয়সা|বালা"),
          ("tool", r"knife|sickle|axe|spade|hoe|tool|chisel|dagger|sword|কাস্তে|কুড়ুল|কোদাল|ছুরি|তলোয়ার"),
          ("lamp", r"lamp|lantern|torch|candle|প্রদীপ|লণ্ঠন|মশাল"), ("basket", r"basket|cage|ঝুড়ি|খাঁচা|ঝাঁকা"),
          ("bucket", r"bucket|pail|বালতি"), ("cloth", r"cloth|shawl|scarf|sari|saree|rag|blanket|চাদর|কাপড়|শাড়ি|গামছা"),
          ("idol", r"doll|idol|statue|figurine|মূর্তি|পুতুল"), ("clock", r"clock|watch|compass|ঘড়ি")]


def procedural(obj):
    """a clean flat-2D drawing of the object from its name alone (the family of its shape + its material's colour) -
    used when Gemini cannot draw it, so a named thing is never left out -> RGBA uint8 400x400"""
    import math
    import cairo
    import numpy as np
    name = f"{obj.get('en', '')} {' '.join(obj.get('words') or [])}".lower()
    fam = next((f for f, rx in FAMILY if re.search(rx, name)), "chest")
    col = next((c for rx, c in MATERIAL if re.search(rx, name)), (0.55, 0.40, 0.28))
    if re.search(r"old|ancient|rusty|পুরনো|পুরোনো|জং", name):
        col = tuple(v * 0.8 for v in col)
    dark = tuple(v * 0.62 for v in col)
    line = (0.106, 0.078, 0.063)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 400)
    c = cairo.Context(surf)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)

    def fs(fill, lw=5):
        c.set_source_rgb(*fill)
        c.fill_preserve()
        c.set_source_rgb(*line)
        c.set_line_width(lw)
        c.stroke()

    def ell(x, y, rx, ry):
        c.save()
        c.translate(x, y)
        c.scale(rx, ry)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
    if fam == "chest":
        c.rectangle(50, 200, 300, 195)
        fs(col)
        c.move_to(50, 200)
        c.curve_to(80, 120, 320, 120, 350, 200)
        c.close_path()
        fs(dark)
        for x in (95, 285):
            c.rectangle(x, 150, 22, 245)
            fs((0.55, 0.50, 0.40), 3)
        c.rectangle(185, 240, 30, 42)
        fs((0.85, 0.68, 0.25), 3)
    elif fam in ("pot", "bottle"):
        if fam == "pot":
            ell(200, 290, 130, 105)
            fs(col)
            c.rectangle(150, 150, 100, 60)
            fs(dark)
            ell(200, 150, 70, 16)
            fs(col)
            for k in range(3):
                c.move_to(85 + k * 6, 260 + k * 30)
                c.curve_to(150, 275 + k * 30, 250, 275 + k * 30, 315 - k * 6, 260 + k * 30)
                c.set_source_rgb(*dark)
                c.set_line_width(4)
                c.stroke()
        else:
            c.move_to(150, 395)
            c.line_to(150, 220)
            c.curve_to(150, 180, 180, 170, 180, 140)
            c.line_to(180, 60)
            c.line_to(220, 60)
            c.line_to(220, 140)
            c.curve_to(220, 170, 250, 180, 250, 220)
            c.line_to(250, 395)
            c.close_path()
            fs(col)
            c.rectangle(175, 40, 50, 26)
            fs((0.55, 0.38, 0.22))
    elif fam == "bundle":
        c.move_to(90, 395)
        c.curve_to(40, 300, 80, 170, 170, 150)
        c.line_to(230, 150)
        c.curve_to(320, 170, 360, 300, 310, 395)
        c.close_path()
        fs(col)
        c.move_to(160, 150)
        c.line_to(200, 95)
        c.line_to(240, 150)
        c.close_path()
        fs(dark)
        c.move_to(150, 165)
        c.line_to(250, 165)
        c.set_source_rgb(*line)
        c.set_line_width(7)
        c.stroke()
    elif fam == "book":
        if re.search(r"scroll|manuscript|পুঁথি|palm", name):
            for k in range(6):
                c.rectangle(40, 250 + k * 22, 320, 20)
                fs(col, 3)
            c.rectangle(30, 240, 340, 14)
            fs(dark, 3)
            c.move_to(200, 240)
            c.line_to(200, 395)
            c.set_source_rgb(*(0.7, 0.2, 0.2))
            c.set_line_width(6)
            c.stroke()
        else:
            c.rectangle(70, 260, 260, 135)
            fs(dark)
            c.rectangle(80, 250, 240, 120)
            fs((0.94, 0.90, 0.80))
            for k in range(5):
                c.move_to(100, 275 + k * 18)
                c.line_to(300, 275 + k * 18)
            c.set_source_rgb(0.5, 0.45, 0.4)
            c.set_line_width(2)
            c.stroke()
    elif fam == "stick":
        c.move_to(190, 395)
        c.line_to(210, 20)
        c.set_source_rgb(*line)
        c.set_line_width(26)
        c.stroke()
        c.move_to(190, 395)
        c.line_to(210, 20)
        c.set_source_rgb(*col)
        c.set_line_width(17)
        c.stroke()
        if re.search(r"oar|paddle|বৈঠা|দাঁড়", name):
            ell(193, 360, 34, 60)
            fs(col)
    elif fam == "top":
        c.move_to(200, 395)
        c.line_to(110, 250)
        c.curve_to(130, 170, 270, 170, 290, 250)
        c.close_path()
        fs(col)
        ell(200, 250, 90, 22)
        fs((0.8, 0.25, 0.2))
        c.rectangle(188, 130, 24, 60)
        fs(dark)
    elif fam == "ball":
        ell(200, 300, 95, 92)
        fs(col)
        ell(170, 270, 26, 18)
        c.set_source_rgba(1, 1, 1, 0.35)
        c.fill()
    elif fam == "boat":
        c.move_to(10, 260)
        c.curve_to(120, 400, 280, 400, 390, 260)
        c.line_to(340, 300)
        c.line_to(60, 300)
        c.close_path()
        fs(col)
        c.move_to(60, 300)
        c.line_to(340, 300)
        c.set_source_rgb(*line)
        c.set_line_width(5)
        c.stroke()
        if re.search(r"broken|ভাঙা|wreck", name):
            c.move_to(260, 300)
            c.line_to(240, 340)
            c.line_to(280, 360)
            c.set_line_width(4)
            c.stroke()
    elif fam == "dish":
        ell(200, 340, 170, 46)
        fs(col)
        ell(200, 332, 120, 28)
        fs(dark, 3)
    elif fam == "jewel":
        for k in range(5):
            ell(120 + k * 40, 340 - (k % 2) * 30, 34, 34)
            fs(col, 4)
    elif fam == "tool":
        c.move_to(180, 395)
        c.line_to(200, 160)
        c.set_source_rgb(*(0.52, 0.34, 0.20))
        c.set_line_width(22)
        c.stroke()
        c.move_to(200, 170)
        c.curve_to(300, 120, 330, 60, 300, 30)
        c.curve_to(290, 90, 240, 140, 200, 150)
        c.close_path()
        fs((0.62, 0.64, 0.68))
    elif fam == "lamp":
        ell(200, 300, 80, 90)
        fs((0.95, 0.88, 0.62))
        c.rectangle(130, 370, 140, 25)
        fs(col)
        c.rectangle(150, 190, 100, 22)
        fs(col)
    elif fam == "basket":
        c.move_to(70, 230)
        c.line_to(330, 230)
        c.line_to(290, 395)
        c.line_to(110, 395)
        c.close_path()
        fs(col)
        for k in range(1, 6):
            c.move_to(70 + k * 6, 230 + k * 28)
            c.line_to(330 - k * 6, 230 + k * 28)
        c.set_source_rgb(*dark)
        c.set_line_width(4)
        c.stroke()
    elif fam == "bucket":
        c.move_to(110, 200)
        c.line_to(290, 200)
        c.line_to(265, 395)
        c.line_to(135, 395)
        c.close_path()
        fs(col)
        c.arc(200, 200, 90, math.pi, 2 * math.pi)
        c.set_source_rgb(*line)
        c.set_line_width(6)
        c.stroke()
    elif fam == "cloth":
        c.move_to(60, 395)
        c.curve_to(40, 250, 120, 180, 200, 170)
        c.curve_to(290, 180, 360, 250, 340, 395)
        c.close_path()
        fs(col)
        for k in range(4):
            c.move_to(120 + k * 50, 200)
            c.curve_to(110 + k * 50, 280, 130 + k * 50, 330, 115 + k * 50, 395)
        c.set_source_rgb(*dark)
        c.set_line_width(4)
        c.stroke()
    elif fam == "idol":
        c.rectangle(120, 340, 160, 55)
        fs(dark)
        c.move_to(150, 340)
        c.curve_to(130, 240, 270, 240, 250, 340)
        c.close_path()
        fs(col)
        ell(200, 200, 45, 50)
        fs(col)
    elif fam == "clock":
        ell(200, 280, 110, 110)
        fs(col)
        ell(200, 280, 85, 85)
        fs((0.95, 0.92, 0.82), 3)
        c.move_to(200, 280)
        c.line_to(200, 215)
        c.move_to(200, 280)
        c.line_to(245, 300)
        c.set_source_rgb(*line)
        c.set_line_width(5)
        c.stroke()
    a = np.ndarray((400, 400, 4), np.uint8, surf.get_data()).copy()
    rgb = a[..., [2, 1, 0]].astype(np.float32)
    al = a[..., 3:4].astype(np.float32)
    rgb = np.where(al > 0, rgb * 255.0 / np.maximum(al, 1), 0)
    return np.concatenate([np.clip(rgb, 0, 255).astype(np.uint8), a[..., 3:4]], -1)
