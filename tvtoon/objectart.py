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
    story["_objects"] = objs
    if objs:
        log(f"  prop master: {len(objs)} things the story names - " + ", ".join(o["en"] for o in objs)[:300])
    return objs


def _png(oid):
    return os.path.join(DIR, f"{oid}.png")


def art(obj, log=print, text_fn=None):
    """the object's drawing (PNG path) - drawn once by Gemini as a checked SVG, kept for good"""
    p = _png(obj["id"])
    if os.path.exists(p):
        return p
    text_fn = text_fn or _text_fn()
    if not text_fn:
        return None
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
        log("  object drawing skipped:", obj.get("id"), str(e)[:80])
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
            break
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


def draw(ctx, scene, t):
    import cairo
    for ob in getattr(scene, "objects", None) or []:
        if ob["id"] in (getattr(scene, "ix_owner", None) or {}):
            continue                                     # picked up / given: interact.py draws it (ground or hand)
        s = ob["h"] / ob["surf"].get_height()
        ctx.save()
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
