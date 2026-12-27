"""SET STUDIO - every story gets its OWN freshly made, purely vector sets (owner, 18 Dec 2026: "youtube theke golpo
bar korben ... ja ja character, element, janbahon, background toiri hoyeche sob kichu daily besis toiri hobe ...
character chara sob kichui notun kore nebe purano delete kore").

  1. REFERENCE SCOUT (once a day per bot) - the week's most watched Bengali cartoon of our kind on YouTube
     (extras.yt_trending); Gemini WATCHES its first minutes and writes the REFERENCE BLUEPRINT: the look (palette,
     outline, light, how dense the backgrounds are), the places, the vehicles, the props, the character types.
     Never the same video twice. Only kinds of things + the look are kept - never its plot, names or drawings.
  2. SET PLAN (per story) - Gemini reads OUR whole story + the blueprint and lists, scene by scene, the place, hour,
     weather, palette and every element of the place in four depth layers (far / mid / near / ground) with a short
     visual description each, plus the story's vehicles and props.
  3. ELEMENT ARTIST (per story) - every element is drawn NEW as a small SVG by Gemini in the reference look (flat
     fills, one cel shade, bold dark outline, vivid colours), rendered with cairosvg and checked (draws, not empty,
     has an outline, enough colours, no text); a failed element is drawn once more, then our own procedural drawing
     of its kind is used (tree, palm, banana, bamboo, bush, hut, fence, moon, lamp post, rock, temple, well ...).
  4. SET COMPOSER - sky (gradient, stars, moon / sun, clouds), a far tree line, the far / mid / near elements placed
     at their depth and size with the middle of the ground left OPEN for the cast, a path / road when the scene has
     one, and the story's light; saved as the scene's set picture -> world["_bg_image"] -> the existing engine makes
     it live (leaves sway, water, depth parallax, lamps, rain, lightning, camera).
  5. DELETE THE OLD - every story's sets + elements live in assets/story_sets/<story key>/; at the start of a new
     story every older folder is deleted (characters are NOT touched - see char_studio.py).

Switch: STORY_SETS=1 (repo variable; the test mode set_test turns it on for its run). Without Gemini the plan is made
by rules and every element is our procedural drawing (still new placements, sizes and colours each story)."""
import hashlib
import json
import math
import os
import random
import re
import shutil

import numpy as np

W0, H0 = 1920, 1080

STYLE = ("flat 2D Bengali TV cartoon look like the most watched Bengali animated story channels: solid flat colour "
         "fills, at most one darker cel-shade tone per shape, a bold dark outline (stroke #1b1410, 4-6 px) round every "
         "shape and its main inner parts, vivid saturated colours (bright leaf greens, warm browns, deep night blues), "
         "simple readable shapes, no gradients except the sky, no text, no people, no animals")

# the reference's own palette (measured from the owner's reference video, 18 Dec 2026)
# (owner, 19 Dec 2026: "eto deep color noi, cinematic color korun") muted, film-like palettes
NIGHT = {"sky_top": "#0c1424", "sky_bot": "#2a3a55", "far": "#22343a", "ground": "#34342f", "path": "#4e4638",
         "leaf": "#3c6a4a", "leaf2": "#284c3a", "trunk": "#5a4232", "wall": "#7a6650", "roof": "#64483a",
         "light": "#ffc27a"}
DAY = {"sky_top": "#7aa7c8", "sky_bot": "#dfe7e6", "far": "#7d9a84", "ground": "#a89878", "path": "#c8b392",
       "leaf": "#6f9a58", "leaf2": "#4f7a4a", "trunk": "#6e5440", "wall": "#cdb592", "roof": "#8e5e44",
       "light": "#fff1c8"}
EVENING = {"sky_top": "#33355a", "sky_bot": "#d9926a", "far": "#4a5552", "ground": "#6e6250", "path": "#8e7558",
           "leaf": "#5a7a50", "leaf2": "#3e5a42", "trunk": "#5e4636", "wall": "#b0906c", "roof": "#7c5640",
           "light": "#ffcc88"}

KINDS = ["tree", "palm", "banana", "bamboo", "bush", "hut", "house", "fence", "rock", "lamp", "temple", "well",
         "haystack", "grass", "pond", "cloud", "boat", "shop", "wall", "gate", "cremation", "stump"]
_KIND_WORDS = [
    ("palm", r"palm|তাল|নারকেল|coconut|date"), ("banana", r"banana|কলা"), ("bamboo", r"bamboo|বাঁশ"),
    ("bush", r"bush|shrub|ঝোপ|hedge|fern"), ("haystack", r"hay|খড়|straw"), ("hut", r"hut|কুঁড়ে|mud house|thatch|কুটির"),
    ("house", r"house|building|বাড়ি|bungalow|mansion|rajbari|zamindar"), ("temple", r"temple|মন্দির|shrine|thakur"),
    ("well", r"well|কুয়ো|কুয়া"), ("fence", r"fence|বেড়া|railing"), ("lamp", r"lamp|lantern|লণ্ঠন|light post|bulb"),
    ("rock", r"rock|stone|পাথর|boulder"), ("pond", r"pond|পুকুর|lake|water|river|নদী|dighi"),
    ("boat", r"boat|নৌকা"), ("shop", r"shop|stall|দোকান|tea"), ("gate", r"gate|ফটক|দরজা"),
    ("cremation", r"pyre|cremation|শ্মশান|chita|চিতা"), ("stump", r"stump|log|গুঁড়ি"), ("cloud", r"cloud|মেঘ"),
    ("grass", r"grass|ঘাস|reed|paddy|ধান"), ("wall", r"wall|দেওয়াল|ruin|ভাঙা"), ("tree", r"tree|গাছ|banyan|বট|peepal|অশ্বত্থ|mango|আম|forest|জঙ্গল"),
]


def on():
    return os.environ.get("STORY_SETS", "0") == "1"


def _log(log, *a):
    try:
        (log or print)(*a)
    except Exception:
        pass


def _load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(p, d):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _json(txt):
    if isinstance(txt, (dict, list)):
        return txt
    m = re.search(r"[\[{].*[\]}]", str(txt or ""), re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _hex(c, fb="#808080"):
    c = str(c or "").strip()
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else fb


def _rgb(c):
    c = _hex(c)
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def _shade(c, k):
    r, g, b = _rgb(c)
    return (max(0, min(1, r * k)), max(0, min(1, g * k)), max(0, min(1, b * k)))


def kind_of(text):
    t = str(text or "").lower()
    for k, rx in _KIND_WORDS:
        if re.search(rx, t):
            return k
    return "bush"


_OUT = set()


def gemini_text(prompt, timeout=180):
    """a plain text answer from Gemini (any configured key, a few models) - for a bot without its own writer call"""
    import requests
    keys = list(dict.fromkeys(os.environ.get(k) for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3",
                                                           "GEMINI_API_KEY_4", "GEMINI_API_KEY_5", "GEMINI_API_KEY_6")
                              if os.environ.get(k)))
    if not keys or os.environ.get("MOCK") == "1":
        return None
    why = []
    for ki, key in enumerate(keys):                     # (owner, 19 Dec 2026) every key in turn: one runs out -> next
        for model in ("gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-2.0-flash"):
            if (key, model) in _OUT:
                continue
            try:
                gc = {"temperature": 0.7, "maxOutputTokens": 16000}
                if (model, "think") not in _OUT:
                    gc["thinkingConfig"] = {"thinkingBudget": 0}
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                r = requests.post(url, headers={"x-goog-api-key": key}, timeout=timeout,
                                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gc})
                if r.status_code == 400 and "thinkingConfig" in gc:
                    # (21 Dec 2026) gemini-flash-lite-latest answered 400 to every set-studio request: a thinking-only
                    # model refuses thinkingBudget 0 -> ask again without it (remembered for this run)
                    _OUT.add((model, "think"))
                    gc.pop("thinkingConfig")
                    r = requests.post(url, headers={"x-goog-api-key": key}, timeout=timeout,
                                      json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gc})
                if r.ok:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    if txt.strip():
                        return txt
                    why.append(f"{model}: empty")
                else:
                    why.append(f"key{ki + 1} {model}: {r.status_code}"
                               + (f" {r.text[:120]!r}" if r.status_code == 400 else ""))
                    if r.status_code in (429, 403, 404):
                        _OUT.add((key, model))         # (not asked again in this run)
            except Exception as e:
                why.append(f"{model}: {str(e)[:40]}")
                continue
    if why:
        print("  set studio: Gemini gave no answer -", "; ".join(why[:4]))
    return None


# ===================================================================================== 1. the reference scout
REF_QUERIES = {
    "horror": ["bhuter cartoon", "ভূতের কার্টুন", "bangla bhuter golpo cartoon", "bengali horror cartoon",
               "ssoftoons bhuter golpo", "rupkothar bhuter golpo"],
    "cartoon": ["bangla cartoon golpo", "বাংলা কার্টুন", "bengali moral stories cartoon", "rupkothar golpo cartoon",
                "thakurmar jhuli cartoon", "hindi kahaniya cartoon"],
}

WATCH_PROMPT = """You are the art director of a Bengali animation studio. WATCH this much-watched Bengali {kind}
cartoon. We will make OUR OWN, different story - we only want to learn its LOOK and the KINDS of things its world is
made of. Never copy its plot, names, lines or exact drawings.
Answer ONLY JSON:
{{"look": {{"palette_night": ["#hex", ...6], "palette_day": ["#hex", ...6], "outline": "how thick / what colour",
           "shading": "flat / one cel shade / ...", "background_density": "how full the backgrounds are",
           "light": "how night and lamps are lit", "camera": "typical shots"}},
 "places": [{{"kind": "village road at night / tea stall / cremation ground / ...", "elements": ["banana trees",
            "palm row", "thatched hut", ...]}}],
 "vehicles": ["bullock cart", ...], "props": ["hurricane lantern", "kettle", ...],
 "characters": [{{"role": "cart driver", "age": "30s", "gender": "man", "look": "red kurta, gamchha on the shoulder,
                 lungi"}}, ...],
 "ghost_look": "how the ghost / scary form is drawn (eyes, teeth, clothes) - no blood",
 "why_watched": "one line"}}"""


def scout(assets_dir, bot, video_fn, log=print, trending=None):
    """the day's reference blueprint (cached per day); video_fn(vid, prompt) -> dict or None"""
    import datetime as dt
    today = (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
    path = os.path.join(assets_dir, "set_studio_refs.json")
    mem = _load(path) or {}
    days = mem.setdefault("days", {})
    if (days.get(today) or {}).get("blueprint"):
        return days[today]["blueprint"]
    used = {d.get("id") for d in days.values() if isinstance(d, dict)}
    rows = []
    try:
        if trending is None:
            import extras
            trending = extras.yt_trending
        rows = trending(bot, "bn", 20, REF_QUERIES.get(bot) or REF_QUERIES["horror"]) or []
    except Exception as e:
        _log(log, "  set studio: trend search failed:", str(e)[:120])
    rows = [r for r in rows if r.get("id") and r["id"] not in used]
    bp = None
    for r in rows[:3]:
        try:
            bp = _json(video_fn(r["id"], WATCH_PROMPT.format(kind="horror" if bot == "horror" else "story")))
        except Exception as e:
            _log(log, "  set studio: watching failed:", str(e)[:120])
            bp = None
        if isinstance(bp, dict) and bp.get("look"):
            days[today] = {"id": r["id"], "title": str(r.get("title", ""))[:120], "views": r.get("views"),
                           "blueprint": bp}
            for k in sorted(days)[:-30]:
                days.pop(k, None)
            _save(path, mem)
            _log(log, f"  set studio: reference of the day = {str(r.get('title', ''))[:70]} ({r.get('views') or 0:,} views)")
            return bp
    _log(log, "  set studio: no reference video could be watched today - the house look is used")
    return {}


# ===================================================================================== 2. the set plan
PLAN_PROMPT = """You are the production designer of a Bengali 2D TV cartoon. Design the SETS for OUR story below.
Look of the channel: {style}.
Today's reference look and kinds of things (learn from it, never copy its plot): {ref}
The places, vehicles and props of the reference come with a description of every visible part: when our scene has
the same kind of place or thing (a tea stall, a bullock cart, a lantern ...), describe our element with THOSE parts,
shapes and colours, in its look - so it looks just as rich and right (drawn new by us, never traced).
For EVERY scene of the story give the place it happens in (a place the story's words go to - a road, a yard, a
field, a ghat, a cremation ground, a tea stall... is that OUTSIDE place, not a room), and fill it so it looks RICH and
specific to THIS story (the reference's backgrounds are full of trees, bushes, huts, posts, lamps). Keep the middle of
the ground open: the characters stand there. No people, no animals in the set.
Answer ONLY JSON:
{{"sets": [{{"scene": 1, "place": "village earth road beside paddy fields", "indoor": false, "hour": 21.5,
            "weather": "clear / rain / fog / storm", "path": "earth road / footpath / none",
            "palette": {{"sky_top": "#hex", "sky_bot": "#hex", "ground": "#hex", "leaf": "#hex", "light": "#hex"}},
            "far": [{{"name": "row of palm trees", "desc": "tall thin palms against the sky", "count": 4}}],
            "mid": [{{"name": "thatched mud hut", "desc": "mud walls, straw roof, a small lit window", "count": 1}}],
            "near": [{{"name": "banana plants", "desc": "big torn leaves", "count": 2}}],
            "ground": [{{"name": "puddles", "desc": "small rain puddles on the road", "count": 3}}]}}],
 "vehicles": ["bullock cart"], "props": ["hurricane lantern"]}}
Scenes that happen in one same place may share one set (give it again with the same "place").
THE STORY:
{story}"""


def _story_text(story, scenes):
    out = [f"TITLE: {story.get('title', '')}"]
    for i, s in enumerate(scenes or story.get("scenes") or []):
        lines = " ".join(str(l.get("text", "")) for l in (s.get("lines") or [])[:12] if isinstance(l, dict))
        out.append(f"SCENE {i + 1} | {s.get('place', '')} | {lines[:700]}")
    return "\n".join(out)[:14000]


KIDS_NOTE = (" A COLOURFUL children's cartoon: bright sunny daylight unless the story says night, rich saturated "
             "greens, blues, yellows and reds, cheerful clean shapes.")


def plan(story, scenes, ref, text_fn, log=print, bot="horror"):
    """the story's set plan {sets: [...], vehicles, props}; rules when Gemini does not answer"""
    js = None
    if text_fn:
        try:
            js = _json(text_fn(PLAN_PROMPT.format(style=STYLE + (KIDS_NOTE if bot != "horror" else ""),
                                                  ref=json.dumps(ref or {}, ensure_ascii=False)[:3000],
                                                  story=_story_text(story, scenes))))
        except Exception as e:
            _log(log, "  set studio: plan failed:", str(e)[:120])
    sets = (js or {}).get("sets") if isinstance(js, dict) else None
    if not isinstance(sets, list) or not sets:
        sets = [rule_set(s, i, bot) for i, s in enumerate(scenes or [])]
        js = {"sets": sets, "vehicles": [], "props": []}
        _log(log, f"  set studio: plan by rules ({len(sets)} sets)")
    else:
        _log(log, f"  set studio: production designer planned {len(sets)} sets")
    return js


def rule_set(scene, i, bot="horror"):
    words = json.dumps(scene, ensure_ascii=False).lower()
    night = bool(re.search(r"রাত|night|সন্ধ্যা|evening|অন্ধকার", words)) if bot != "horror" else \
        not re.search(r"সকাল|দুপুর|morning|noon|day|দিনের", words)
    indoor = bool(re.search(r"\broom\b|ঘরের ভেতর|ঘরে|inside|hall|chamber", words))
    far = [{"name": "palm trees", "desc": "", "count": 3}, {"name": "tree line", "desc": "", "count": 1}]
    mid = [{"name": "mango tree", "desc": "", "count": 1}, {"name": "thatched hut", "desc": "", "count": 1}]
    near = [{"name": "bushes", "desc": "", "count": 2}, {"name": "banana plant", "desc": "", "count": 1}]
    if re.search(r"শ্মশান|cremation|chita", words):
        mid = [{"name": "cremation pyre", "desc": "", "count": 1}, {"name": "banyan tree", "desc": "", "count": 1}]
    if re.search(r"দোকান|shop|stall|চা", words):
        mid = [{"name": "tea shop", "desc": "", "count": 1}, {"name": "lamp post", "desc": "", "count": 1}]
    if re.search(r"পুকুর|pond|নদী|river|ghat", words):
        mid.append({"name": "pond", "desc": "", "count": 1})
    return {"scene": i + 1, "place": scene.get("place", ""), "indoor": indoor, "hour": 21.5 if night else 11.0,
            "weather": "rain" if re.search(r"বৃষ্টি|rain", words) else "clear",
            "path": "earth road" if re.search(r"রাস্তা|road|path|পথ", words) else "none",
            "palette": {}, "far": far, "mid": mid, "near": near, "ground": []}


# ===================================================================================== 3. the element artist
ELEMENT_PROMPT = """Draw ONE element for a background of a Bengali 2D TV cartoon as a single SVG.
Element: {name} - {desc}. Time: {when}. Main colours to use: {colours}.
Look: {style}.
Rules: viewBox="0 0 400 400"; the element stands on the bottom edge (its base touches y=400) and fills most of the
box; transparent background (no rect covering the whole box); only <svg>, <g>, <path>, <rect>, <circle>, <ellipse>,
<polygon>, <polyline>, <line>; every shape has fill and stroke="#1b1410" with stroke-width 4-6; leaves / thatch /
bricks drawn as separate shapes so it is rich, not a blob; no text, no people, no animals, no filters, no images.
Answer with the SVG only."""

_SVG_OK = re.compile(r"<svg[\s\S]*</svg>", re.I)
_SVG_BAD = re.compile(r"<(script|image|foreignObject|text|use|filter|style)\b|href\s*=|url\(", re.I)


def svg_clean(txt):
    m = _SVG_OK.search(str(txt or ""))
    if not m:
        return None
    s = m.group(0)
    if _SVG_BAD.search(s):
        s = re.sub(r"<(script|foreignObject|style|filter)\b[\s\S]*?</\1>", "", s, flags=re.I)
        s = re.sub(r"<(image|use|text)\b[^>]*/>", "", s, flags=re.I)
        s = re.sub(r"<text\b[\s\S]*?</text>", "", s, flags=re.I)
        s = re.sub(r"\s(?:xlink:)?href\s*=\s*\"[^\"]*\"", "", s)
        if _SVG_BAD.search(s):
            return None
    if "xmlns" not in s[:200]:
        s = s.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    return s


def render_svg(svg, size=400):
    """SVG text -> RGBA uint8 array (size x size) or None"""
    try:
        import cairosvg
        from io import BytesIO
        from PIL import Image
        png = cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=size, output_height=size)
        return np.array(Image.open(BytesIO(png)).convert("RGBA"))
    except Exception:
        return None


def element_qc(rgba):
    """(ok, why) - draws, not empty, not a full box, has a dark outline, enough colours"""
    if rgba is None:
        return False, "does not draw"
    a = rgba[..., 3]
    cover = float((a > 40).mean())
    if cover < 0.06:
        return False, f"almost empty ({cover:.2f})"
    if cover > 0.93:
        return False, "fills the whole box"
    px = rgba[a > 200][:, :3].astype(int)
    if len(px) < 200:
        return False, "too thin"
    dark = float((px.sum(1) < 150).mean())
    if dark < 0.02:
        return False, "no outline"
    if dark > 0.75:
        return False, "almost all black"
    q = (px // 32)
    colours = len({tuple(c) for c in q[:: max(1, len(q) // 4000)]})
    if colours < 4:
        return False, f"too few colours ({colours})"
    return True, "ok"


def element_art(el, when, pal, text_fn, out_dir, idx, log=print, tries=2):
    """one element -> (rgba array, how) ; Gemini SVG first, then our procedural drawing of its kind"""
    name = str(el.get("name") or "bush")[:80]
    kd_ = kind_of(name + " " + str(el.get("desc") or ""))
    try:                                     # (19 Dec 2026) trees / palms / bushes / grass: our professional drawings
        import set_art as SA                 # (painted with light and volume) instead of a flat Gemini SVG
        if SA.on() and kd_ in SA.DRAW:
            return draw_kind(kd_, pal, random.Random(hash(name) & 0xffff ^ idx)), "procedural"
    except Exception:
        pass
    if text_fn:
        colours = ", ".join(_hex(pal.get(k)) for k in ("leaf", "leaf2", "trunk", "wall", "roof", "light") if pal.get(k))
        why = ""
        for t in range(tries):
            try:
                svg = svg_clean(text_fn(ELEMENT_PROMPT.format(name=name, desc=str(el.get("desc") or "")[:200],
                                                              when=when, colours=colours, style=STYLE)
                                        + (f"\nThe last drawing failed the check: {why}. Fix that." if why else "")))
            except Exception:
                svg = None
            img = render_svg(svg, 400) if svg else None
            ok, why = element_qc(img)
            if ok:
                try:
                    with open(os.path.join(out_dir, f"el_{idx:02d}.svg"), "w", encoding="utf-8") as f:
                        f.write(svg)
                except Exception:
                    pass
                return img, "gemini"
    return draw_kind(kind_of(name + " " + str(el.get("desc") or "")), pal, random.Random(hash(name) & 0xffff ^ idx)), "procedural"


# ------------------------------------------------------------------- our own procedural drawings (the fallback)
def _ctx(size=400):
    import cairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    c = cairo.Context(surf)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, c


def _fs(c, fill, lw=5):
    c.set_source_rgb(*fill)
    c.fill_preserve()
    c.set_source_rgb(0.106, 0.078, 0.063)
    c.set_line_width(lw)
    c.stroke()


def _blob(c, cx, cy, r, rng, n=9, j=0.22):
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        rr = r * (1 + rng.uniform(-j, j))
        pts.append((cx + rr * math.cos(a), cy + rr * 0.85 * math.sin(a)))
    c.move_to(*pts[0])
    for k in range(n):
        p0, p1 = pts[k], pts[(k + 1) % n]
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        c.curve_to(p0[0], p0[1], p0[0], p0[1], mx, my)
    c.close_path()


def _to_rgba(surf):
    a = np.ndarray((surf.get_height(), surf.get_width(), 4), np.uint8, surf.get_data()).copy()
    rgb = a[..., [2, 1, 0]].astype(np.float32)
    al = a[..., 3:4].astype(np.float32)
    rgb = np.where(al > 0, rgb * 255.0 / np.maximum(al, 1), 0)
    return np.concatenate([np.clip(rgb, 0, 255).astype(np.uint8), a[..., 3:4]], -1)


def draw_kind(kind, pal, rng, night=None):
    try:                                     # (19 Dec 2026) the professional drawings (set_art.py) where they exist
        import set_art as SA
        if SA.on():
            if night is None:
                night = sum(_rgb(pal.get("sky_top", "#000000"))) < 0.6
            el = SA.draw(kind, {k_: _rgb(v_) for k_, v_ in pal.items()}, rng, night)
            if el is not None:
                return el
    except Exception:
        pass
    surf, c = _ctx()
    leaf, leaf2, trunk = _rgb(pal.get("leaf", "#2fae3a")), _rgb(pal.get("leaf2", "#1d7a2c")), _rgb(pal.get("trunk", "#6b4424"))
    wall, roof, light = _rgb(pal.get("wall", "#8a6a44")), _rgb(pal.get("roof", "#7a5230")), _rgb(pal.get("light", "#ffb347"))
    hue = rng.uniform(0.85, 1.12)
    leaf = tuple(min(1, x * hue) for x in leaf)
    if kind == "palm":
        bend = rng.uniform(-40, 40)
        c.move_to(196, 400); c.curve_to(196 + bend * 0.3, 280, 200 + bend * 0.8, 160, 200 + bend, 90)
        c.line_to(212 + bend, 92); c.curve_to(214 + bend * 0.8, 160, 210 + bend * 0.3, 280, 214, 400); c.close_path()
        _fs(c, trunk)
        for k in range(9):
            a = math.pi * (0.05 + k / 8 * 0.9) + rng.uniform(-0.1, 0.1)
            tx, ty = 206 + bend + 150 * math.cos(a + math.pi), 90 - 110 * math.sin(a) + 40
            c.move_to(206 + bend, 90)
            c.curve_to(206 + bend + (tx - 206 - bend) * 0.4, 50, tx, ty - 30, tx, ty)
            c.curve_to(tx + 10, ty - 50, 206 + bend + (tx - 206 - bend) * 0.5, 70, 206 + bend, 96)
            c.close_path()
            _fs(c, leaf if k % 2 else leaf2, 4)
    elif kind == "banana":
        c.rectangle(186, 230, 28, 170); _fs(c, _shade("#7a8a3a", 1.0))
        for k in range(7):
            s = -1 if k % 2 else 1
            y = 120 + k * 22
            c.move_to(200, y + 60)
            c.curve_to(200 + s * 60, y - 40, 200 + s * 170, y - 10, 200 + s * 190, y + 50)
            c.curve_to(200 + s * 120, y + 40, 200 + s * 60, y + 70, 200, y + 80)
            c.close_path()
            _fs(c, leaf if k % 3 else leaf2, 4)
    elif kind == "bamboo":
        for k in range(rng.randint(4, 6)):
            x = 110 + k * 45 + rng.uniform(-10, 10)
            c.rectangle(x, 30 + rng.uniform(0, 60), 16, 400); _fs(c, _shade("#7aa040", hue), 4)
            for y in range(80, 400, 60):
                c.move_to(x, y); c.line_to(x + 16, y); c.set_line_width(3); c.stroke()
            for y in range(60, 300, 70):
                c.move_to(x + 8, y); c.curve_to(x + 40, y - 20, x + 70, y - 10, x + 80, y + 5)
                c.curve_to(x + 50, y + 5, x + 30, y + 8, x + 8, y + 6); c.close_path(); _fs(c, leaf2, 3)
    elif kind in ("bush", "grass"):
        n = rng.randint(4, 7)
        for k in range(n):
            cx = 70 + k * 260 / max(1, n - 1) + rng.uniform(-15, 15)
            r = rng.uniform(60, 95) * (0.7 if kind == "grass" else 1)
            _blob(c, cx, 400 - r * 0.7, r, rng)
            _fs(c, leaf if k % 2 else leaf2)
    elif kind == "stump":
        c.move_to(130, 400); c.line_to(150, 260); c.line_to(250, 260); c.line_to(270, 400); c.close_path(); _fs(c, trunk)
        c.save(); c.translate(200, 262); c.scale(50, 14); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); _fs(c, _shade(pal.get("trunk", "#6b4424"), 1.4))
    elif kind in ("hut", "shop"):
        c.rectangle(80, 210, 240, 190); _fs(c, wall)
        c.move_to(50, 220); c.line_to(200, 90); c.line_to(350, 220); c.close_path(); _fs(c, roof)
        for k in range(8):
            c.move_to(70 + k * 37, 205); c.line_to(200, 100); c.set_line_width(2); c.stroke()
        c.rectangle(170, 280, 60, 120); _fs(c, _shade(pal.get("trunk", "#6b4424"), 0.6))
        c.rectangle(250, 260, 45, 40); _fs(c, light if kind == "shop" or rng.random() < 0.6 else _shade("#202030", 1))
        if kind == "shop":
            c.rectangle(60, 300, 280, 22); _fs(c, trunk)
    elif kind == "house":
        c.rectangle(60, 150, 280, 250); _fs(c, _shade(pal.get("wall", "#8a6a44"), 1.15))
        c.rectangle(45, 130, 310, 30); _fs(c, roof)
        for k in range(3):
            c.rectangle(85 + k * 90, 200, 50, 70); _fs(c, light if rng.random() < 0.5 else (0.12, 0.13, 0.2))
        c.rectangle(170, 300, 60, 100); _fs(c, trunk)
    elif kind == "temple":
        c.rectangle(110, 230, 180, 170); _fs(c, _shade("#c8a070", 1))
        c.move_to(110, 235); c.line_to(200, 60); c.line_to(290, 235); c.close_path(); _fs(c, _shade("#b07040", 1))
        c.move_to(200, 60); c.line_to(200, 20); c.set_line_width(4); c.stroke()
        c.move_to(200, 22); c.line_to(240, 32); c.line_to(200, 42); c.close_path(); _fs(c, (0.95, 0.5, 0.1), 3)
        c.rectangle(175, 300, 50, 100); _fs(c, (0.15, 0.1, 0.08))
    elif kind == "well":
        c.rectangle(110, 300, 180, 100); _fs(c, _shade("#9a8a7a", 1))
        for y in (325, 350, 375):
            c.move_to(110, y); c.line_to(290, y); c.set_line_width(2); c.stroke()
        c.rectangle(120, 180, 14, 120); _fs(c, trunk); c.rectangle(266, 180, 14, 120); _fs(c, trunk)
        c.rectangle(110, 170, 180, 16); _fs(c, trunk)
    elif kind == "fence":
        for k in range(8):
            c.rectangle(20 + k * 48, 260 + rng.uniform(-10, 10), 14, 140); _fs(c, trunk, 4)
        c.rectangle(10, 290, 380, 10); _fs(c, trunk, 3); c.rectangle(10, 340, 380, 10); _fs(c, trunk, 3)
    elif kind == "lamp":
        c.rectangle(192, 120, 16, 280); _fs(c, (0.25, 0.25, 0.28))
        c.rectangle(160, 110, 80, 14); _fs(c, (0.25, 0.25, 0.28))
        c.save(); c.translate(225, 140); c.scale(20, 16); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); _fs(c, light, 3)
    elif kind == "rock":
        for k in range(rng.randint(2, 3)):
            _blob(c, 120 + k * 90, 360, rng.uniform(40, 70), rng, 7, 0.3); _fs(c, _shade("#7a7a80", rng.uniform(0.8, 1.1)))
    elif kind == "haystack":
        c.move_to(90, 400); c.curve_to(90, 200, 310, 200, 310, 400); c.close_path(); _fs(c, (0.86, 0.7, 0.32))
        c.move_to(195, 160); c.line_to(205, 160); c.line_to(205, 230); c.line_to(195, 230); c.close_path(); _fs(c, trunk, 3)
    elif kind == "cremation":
        for k in range(5):
            c.rectangle(110, 360 - k * 16, 180, 14); _fs(c, trunk, 3)
        for k in range(6):
            x = 130 + k * 28
            c.move_to(x, 290); c.curve_to(x - 14, 240, x + 6, 210, x + 10, 170 - rng.uniform(0, 40))
            c.curve_to(x + 22, 220, x + 26, 250, x + 18, 290); c.close_path(); _fs(c, (1.0, 0.55 + k % 2 * 0.2, 0.1), 3)
    elif kind == "boat":
        c.move_to(40, 330); c.curve_to(120, 400, 280, 400, 360, 330); c.line_to(40, 330); c.close_path(); _fs(c, trunk)
        c.move_to(110, 330); c.curve_to(150, 270, 250, 270, 290, 330); c.close_path(); _fs(c, roof)
    elif kind == "pond":
        c.save(); c.translate(200, 360); c.scale(180, 36); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); _fs(c, (0.12, 0.3, 0.5))
        for k in range(3):
            c.save(); c.translate(120 + k * 80, 360 + rng.uniform(-10, 10)); c.scale(18, 6); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
            _fs(c, leaf2, 2)
    elif kind == "gate" or kind == "wall":
        c.rectangle(40, 200, 320, 200); _fs(c, _shade("#9a6a4a", 1))
        for y in range(220, 400, 30):
            for x in range(40 + (y // 30 % 2) * 20, 360, 40):
                c.rectangle(x, y, 40, 30); c.set_line_width(2); c.set_source_rgb(0.3, 0.18, 0.12); c.stroke()
        if kind == "gate":
            c.rectangle(150, 260, 100, 140); _fs(c, trunk)
    elif kind == "cloud":
        for k in range(4):
            _blob(c, 110 + k * 60, 220 + (k % 2) * 20, 60, rng, 8, 0.12)
            _fs(c, (0.75, 0.78, 0.9), 3)
    else:   # tree
        c.move_to(180, 400); c.curve_to(185, 320, 170, 260, 150, 220); c.line_to(175, 215); c.curve_to(190, 240, 200, 250, 205, 230)
        c.curve_to(215, 250, 230, 230, 250, 215); c.line_to(262, 225); c.curve_to(235, 260, 222, 320, 226, 400); c.close_path()
        _fs(c, trunk)
        for k in range(rng.randint(7, 10)):
            a = rng.uniform(0, 2 * math.pi)
            _blob(c, 200 + 95 * math.cos(a) * rng.uniform(0.2, 1), 150 + 65 * math.sin(a) * rng.uniform(0.2, 1),
                  rng.uniform(55, 80), rng)
            _fs(c, leaf if k % 2 else leaf2)
        if rng.random() < 0.4:   # mangoes / fruit
            for k in range(6):
                c.arc(140 + rng.uniform(0, 120), 140 + rng.uniform(0, 90), 7, 0, 2 * math.pi)
                _fs(c, (0.95, 0.55, 0.15), 2)
    surf.flush()
    return _to_rgba(surf)


# ===================================================================================== 4. the set composer
def _pal(sp):
    h = float(sp.get("hour") or 21.5)
    base = dict(NIGHT if (h >= 19 or h < 5) else EVENING if (h >= 17 or h < 7) else DAY)
    for k, v in (sp.get("palette") or {}).items():
        if k in base and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v or "")):
            base[k] = v
    return base


SWAY = None          # (19 Dec 2026) the set's sway map while a set is composed: R weight, G phase, B kind
HAZE = None          # the air's colour (aerial perspective)
DEPTH = None         # (27 Dec 2026) the set's TRUE depth map (near = 255): every element one flat depth, so nothing bends
DEPTH_HZ = [0]
SWAY_AMP = {"tree": 1.0, "palm": 1.0, "banana": 0.8, "bamboo": 1.0, "bush": 0.45, "grass": 0.7, "cloud": 0.0}


def _paste(canvas, rgba, cx, base_y, height, flip=False, dark=1.0, kind=None, haze=0.0, rng=None):
    """alpha-paste an element with its base at base_y, centred on cx, scaled to height px; a swaying kind also goes
    into the sway map (0 at its root, full at its top, its own phase) so it moves ON ITS OWN in the film"""
    import cv2
    h = max(8, int(height))
    w = max(8, int(rgba.shape[1] * h / rgba.shape[0]))
    el = cv2.resize(rgba, (w, h), interpolation=cv2.INTER_AREA)
    if flip:
        el = el[:, ::-1]
    x0, y0 = int(cx - w / 2), int(base_y - h)
    H, W = canvas.shape[:2]
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xb <= xa or yb <= ya:
        return
    sub = el[ya - y0:yb - y0, xa - x0:xb - x0].astype(np.float32)
    a = sub[..., 3:4] / 255.0
    rgb = sub[..., :3] * dark
    if haze > 0 and HAZE is not None:                 # far things take the air's colour - lighter, never darker
        rgb = rgb * (1 - haze) + np.array(HAZE, np.float32) * haze
    canvas[ya:yb, xa:xb] = (canvas[ya:yb, xa:xb] * (1 - a) + rgb * a).astype(np.uint8)
    if DEPTH is not None and kind not in (None, "cloud"):          # one flat depth per element, from where it stands
        try:
            hz_, H_ = DEPTH_HZ[0], canvas.shape[0]
            dv = 0.12 + 0.80 * max(0.0, min(1.0, (base_y - hz_) / max(1.0, H_ - hz_)))
            if kind in ("house", "hut", "temple", "gate", "shop", "wall"):
                dv = min(dv, 0.34)                                   # a building is a flat wall at its own distance
            reg_ = DEPTH[ya:yb, xa:xb]
            mm_ = a[..., 0] > 0.35
            reg_[mm_] = np.maximum(reg_[mm_], int(dv * 255)) if kind in ("bush", "grass") else int(dv * 255)
        except Exception:
            pass
    if SWAY is not None and kind is not None:
        amp = SWAY_AMP.get(kind, 0.0) if kind != "pond" else 0.0
        rows = (1.0 - (np.arange(ya - y0, yb - y0, dtype=np.float32) / max(1, h))) ** 1.5    # 0 at the root
        wgt = (rows[:, None] * amp * 255.0)
        ph = (rng.random() if rng else 0.5) * 255.0
        m = a[..., 0] > 0.35
        reg = SWAY[ya:yb, xa:xb]
        if kind == "pond":
            reg[..., 2][m] = 160
        elif amp > 0:
            reg[..., 0][m] = np.maximum(reg[..., 0][m], wgt.repeat(xb - xa, 1)[m]).astype(np.uint8)
            reg[..., 1][m] = int(ph)
            reg[..., 2][m] = 60


# (owner, 19 Dec 2026: "kokhono gacher pata manush er theke ki kore boro hoi. Logic use korun") every element at
# its REAL size next to a person standing at the same depth: metres -> the set's pixels (a 1.7 m person on the feet
# line 0.86 H is ~0.27 H tall in the set), smaller toward the horizon, a little bigger in the foreground
REAL_M = {"tree": 8.0, "palm": 9.0, "banana": 3.2, "bamboo": 7.0, "bush": 1.0, "grass": 0.45, "hut": 4.0, "house": 6.5,
          "temple": 8.0, "well": 1.2, "fence": 1.2, "lamp": 4.0, "rock": 0.6, "haystack": 2.2, "boat": 1.0, "shop": 3.5,
          "wall": 2.5, "gate": 3.2, "cremation": 1.0, "stump": 0.6, "cloud": 0.0, "pond": 0.0}


def real_size(kind, base_y, hz, H, fallback):
    if os.environ.get("SET_REAL_SIZE", "1") == "0" or not REAL_M.get(kind):
        return fallback
    persp = max(0.22, min(1.25, (base_y - hz) / max(1.0, 0.86 * H - hz)))
    return REAL_M[kind] / 1.7 * 0.27 * H * persp


def _pond(img, sp, pal, rng, hz, W, H, open_l, open_r, night):
    """(owner, 19 Dec 2026: "pukur thakbe, pukur paar thakbe, pukure chaya porbe") a real pond: an earthen bank with
    grass, the water mirroring what stands behind it (sky, trees), ripple lines; marked as water for the film"""
    import cv2
    left = rng.random() < 0.5
    cx = rng.uniform(W * 0.10, open_l * 0.75) if left else rng.uniform(open_r * 1.25, W * 0.90)
    cy = hz + H * rng.uniform(0.12, 0.16)
    rx, ry = W * rng.uniform(0.22, 0.28), H * rng.uniform(0.065, 0.085)
    bank = tuple(int(v * 0.72) for v in np.array(_rgb(pal["ground"])) * 255)
    cv2.ellipse(img, (int(cx), int(cy + ry * 0.25)), (int(rx * 1.07), int(ry * 1.35)), 0, 0, 360, bank, -1, cv2.LINE_AA)
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.ellipse(mask, (int(cx), int(cy)), (int(rx), int(ry)), 0, 0, 360, 255, -1, cv2.LINE_AA)
    y0, y1 = int(cy - ry), int(cy + ry)
    x0, x1 = max(0, int(cx - rx)), min(W, int(cx + rx))
    src_h = int((y1 - y0) * 2.2)                       # what stands above the water's far edge, mirrored
    sy0 = max(0, y0 - src_h)
    above = img[sy0:y0, x0:x1]
    if above.size:
        refl = cv2.resize(above[::-1], (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        refl = cv2.GaussianBlur(refl, (0, 0), 1.6)
        wc = np.array(_rgb("#24384a" if night else "#5d7f8e"), np.float32) * 255
        refl = (refl.astype(np.float32) * 0.55 + wc * 0.45) * (0.78 if night else 0.9)
        for k in range(y1 - y0):                        # ripple lines break the mirror a little
            if k % 7 == 0:
                refl[k] = refl[k] * 0.85 + 255 * 0.08
        sub = img[y0:y1, x0:x1].astype(np.float32)
        m = (mask[y0:y1, x0:x1] / 255.0)[..., None]
        img[y0:y1, x0:x1] = (sub * (1 - m) + refl * m).astype(np.uint8)
    cv2.ellipse(img, (int(cx), int(cy)), (int(rx), int(ry)), 0, 0, 360, tuple(int(v * 0.6) for v in bank), 3, cv2.LINE_AA)
    gc = np.array(_rgb(pal["leaf2"])) * 255
    for k in range(90):                                 # grass on the bank
        a = rng.uniform(0, 2 * math.pi)
        x = cx + rx * 1.04 * math.cos(a)
        y = cy + ry * 1.25 * math.sin(a) + ry * 0.2
        if y < cy - ry * 0.6:
            continue
        hh = rng.uniform(5, 14)
        cv2.line(img, (int(x), int(y)), (int(x + rng.uniform(-4, 4)), int(y - hh)),
                 tuple(int(v * rng.uniform(0.75, 1.1)) for v in gc), 2, cv2.LINE_AA)
    if SWAY is not None:
        SWAY[..., 2][mask > 128] = 160


JUNGLE_RX = re.compile(r"jungle|forest|woods|woodland|জঙ্গল|জংগল|অরণ্য|বনের|বনে\b|বনভূমি|সুন্দরবন|sundarban|bamboo grove|বাঁশবন", re.I)


def is_jungle(sp):
    if sp.get("indoor") or os.environ.get("SET_JUNGLE", "1") == "0":
        return False
    txt = " ".join(str(sp.get(k) or "") for k in ("place", "desc", "name")) + " " + \
        " ".join(str(e.get("name", "")) for L_ in ("far", "mid", "near", "ground") for e in (sp.get(L_) or []) if isinstance(e, dict))
    return bool(JUNGLE_RX.search(txt))


def _jungle(img, sp, pal, rng, hz, W, H, night):
    """(27 Dec 2026, owner: "jongol jemon hoi, jongol er modhye diye rasta jemon hoi") a real forest: rows of trunks
    and bushes in perspective on BOTH sides of a winding path that runs through them into the distance, a canopy
    hanging from the top, undergrowth along the path edge, fallen leaves, light shafts / mist. Returns (centre(t), half(t))."""
    import cv2
    ph = rng.uniform(0, 6.28)
    amp = rng.uniform(0.10, 0.17)

    def cx(t):                                   # t: 0 at the horizon, 1 at the bottom of the picture
        return W * (0.5 + amp * math.sin(3.0 * t + ph) * (0.25 + t))

    def half(t):
        return 26 + t * W * 0.20
    pc = np.array(_rgb(pal["path"] if "path" in pal else pal["ground"])) * 255
    pc = tuple(int(v) for v in pc * (0.9 if night else 1.0))
    ys = list(range(hz + 2, H + 1, 6))
    left = [(cx((y - hz) / (H - hz)) - half((y - hz) / (H - hz)), y) for y in ys]
    right = [(cx((y - hz) / (H - hz)) + half((y - hz) / (H - hz)), y) for y in ys]
    cv2.fillPoly(img, [np.array(left + right[::-1], np.int32)], pc, cv2.LINE_AA)
    for side in (left, right):                                    # the soft dark edge of the path
        cv2.polylines(img, [np.array(side, np.int32)], False, tuple(int(v * 0.6) for v in pc), 4, cv2.LINE_AA)
    for k in range(60):                                           # stones, roots, fallen leaves on the path
        y = rng.uniform(hz + 12, H - 6)
        t = (y - hz) / (H - hz)
        x = cx(t) + rng.uniform(-0.8, 0.8) * half(t)
        col = tuple(int(v * rng.uniform(0.6, 0.85)) for v in pc) if k % 3 else tuple(int(v) for v in np.array(_rgb(pal["leaf2"])) * 150)
        cv2.ellipse(img, (int(x), int(y)), (int(3 + 12 * t), int(1 + 4 * t)), rng.uniform(-20, 20), 0, 360, col, -1, cv2.LINE_AA)
    kinds = ["tree", "bamboo", "tree", "palm", "tree", "banana"]
    cache = {k: [draw_kind(k, pal, random.Random(rng.randrange(10 ** 6))) for _ in range(2)] for k in set(kinds + ["bush", "grass"])}
    rows = [(hz + H * 0.012 + (H - hz) * (i / 9.0) ** 1.7 * 0.92) for i in range(10)]
    for ri, by in enumerate(rows):                                # far -> near, so near trunks cover far ones
        t = (by - hz) / (H - hz)
        haze_ = max(0.0, 0.5 - t * 0.7)
        for side in (-1, 1):
            n = 3 if ri < 5 else 2
            xe = cx(t) + side * (half(t) + 40 + 90 * t)           # the path's edge on this row
            for j in range(n):
                k = rng.choice(kinds if t < 0.62 else ["banana", "bamboo", "banana", "tree", "palm"])
                x = xe + side * (j * W * (0.07 + 0.12 * t) + rng.uniform(0, W * 0.05 * (0.4 + t)))
                sz = real_size(k, by, hz, H, H * 0.3) * rng.uniform(0.8, 1.1) * (0.8 if k in ("tree", "palm") else 1.0)
                sz = min(sz, H * (0.34 + 0.5 * t))
                _paste(img, rng.choice(cache[k]), x, by + rng.uniform(-6, 6), sz, rng.random() < 0.5,
                       (0.92 if night else 1.0) * (0.78 + 0.22 * t), k, haze_, rng)
            for j in range(2):                                    # undergrowth hugging the path edge
                x = xe + side * rng.uniform(-10, 70) * (0.3 + t)
                _paste(img, rng.choice(cache["bush"]), x, by + 8, real_size("bush", by, hz, H, H * 0.07) * rng.uniform(1.0, 1.7),
                       rng.random() < 0.5, 1.0 if not night else 0.9, "bush", haze_ * 0.6, rng)
            if ri > 3:
                for j in range(3):
                    x = xe + side * rng.uniform(0, 150) * (0.3 + t)
                    _paste(img, rng.choice(cache["grass"]), x, by + 14, real_size("grass", by, hz, H, H * 0.05) * rng.uniform(1.0, 1.6),
                           rng.random() < 0.5, 1.0, "grass", 0.0, rng)
    can = np.array(_rgb(pal["leaf2"])) * 255 * (0.35 if night else 0.55)    # the canopy: dark leaf masses hanging from the top
    lay = np.zeros_like(img)
    msk = np.zeros(img.shape[:2], np.uint8)
    x = -40
    while x < W + 60:
        r_ = rng.uniform(50, 110)
        cv2.ellipse(msk, (int(x), int(rng.uniform(-10, H * 0.10))), (int(r_), int(r_ * rng.uniform(0.55, 0.9))), 0, 0, 360, 255, -1, cv2.LINE_AA)
        x += r_ * 0.8
    for _ in range(14):                                           # hanging creepers
        vx = rng.uniform(0, W)
        vy = rng.uniform(H * 0.10, H * 0.30)
        cv2.line(msk, (int(vx), 0), (int(vx + rng.uniform(-14, 14)), int(vy)), 255, 3, cv2.LINE_AA)
    msk = cv2.GaussianBlur(msk, (0, 0), 1.2).astype(np.float32)[..., None] / 255.0
    img[:] = (img * (1 - msk * 0.92) + can * msk * 0.92).astype(np.uint8)
    # light shafts through the leaves by day, a cold mist near the ground at night
    sh = np.zeros_like(img, np.float32)
    for _ in range(5 if not night else 3):
        x0 = rng.uniform(0, W)
        pts = np.array([(x0, 0), (x0 + 60, 0), (x0 + 60 + rng.uniform(150, 320), H * 0.85), (x0 + rng.uniform(100, 260), H * 0.85)], np.int32)
        cv2.fillPoly(sh, [pts], (255, 240, 190) if not night else (150, 170, 230))
    sh = cv2.GaussianBlur(sh, (0, 0), 28)
    img[:] = np.clip(img.astype(np.float32) + sh * (0.10 if not night else 0.06), 0, 255).astype(np.uint8)
    return cx, half


def compose(sp, arts, out_path, seed=0, W=W0, H=H0):
    """one set picture from the plan + its element drawings {layer: [(rgba, count), ...]}"""
    import cv2
    global SWAY, HAZE, DEPTH
    rng = random.Random(seed)
    pal = _pal(sp)
    night = float(sp.get("hour") or 21.5) >= 19 or float(sp.get("hour") or 21.5) < 5
    SWAY = np.zeros((H, W, 3), np.uint8)
    HAZE = tuple(float(v) * 255 for v in _rgb(pal["sky_bot"]))
    hz = int(H * rng.uniform(0.62, 0.67))      # the horizon (19 Dec 2026: lower - houses / trees behind the heads in close shots)
    DEPTH_HZ[0] = hz
    DEPTH = np.zeros((H, W), np.uint8)                              # sky = far; the ground gets nearer toward the bottom
    _yy = np.arange(H, dtype=np.float32)
    DEPTH[:] = (np.where(_yy > hz, 0.12 + 0.80 * np.clip((_yy - hz) / max(1.0, H - hz), 0, 1), 0.04)[:, None] * 255).astype(np.uint8)
    img = np.zeros((H, W, 3), np.uint8)
    top, bot = np.array(_rgb(pal["sky_top"])) * 255, np.array(_rgb(pal["sky_bot"])) * 255
    for y in range(hz + 40):
        t = min(1.0, y / max(1, hz))
        img[y] = (top * (1 - t) + bot * t)
    if night:                                                       # stars + moon
        for _ in range(140):
            x, y = rng.randrange(W), rng.randrange(int(hz * 0.8))
            cv2.circle(img, (x, y), rng.choice([1, 1, 2]), (235, 235, 255), -1, cv2.LINE_AA)
        if str(sp.get("weather", "clear")) in ("clear", "") and rng.random() < 0.8:
            mx, my = int(W * rng.uniform(0.12, 0.88)), int(hz * rng.uniform(0.15, 0.35))
            cv2.circle(img, (mx, my), 70, tuple(int(v) for v in bot * 0.6 + 80), -1, cv2.LINE_AA)
            cv2.circle(img, (mx, my), 44, (250, 245, 215), -1, cv2.LINE_AA)
    else:
        cv2.circle(img, (int(W * rng.uniform(0.1, 0.9)), int(hz * 0.25)), 46, (255, 240, 170), -1, cv2.LINE_AA)
    # ground + far tree line
    gcol = np.array(_rgb(pal["ground"])) * 255
    for y in range(hz, H):
        t = (y - hz) / max(1, H - hz)
        img[y] = gcol * (0.75 + 0.35 * t)
    far = np.array(_rgb(pal["far"])) * 255
    pts = [(0, hz)]
    x = 0
    while x < W:
        x += rng.randint(40, 110)
        pts.append((x, hz - rng.randint(30, 110)))
    pts += [(W, hz), (W, hz + 10), (0, hz + 10)]
    cv2.fillPoly(img, [np.array(pts, np.int32)], tuple(int(v) for v in far), cv2.LINE_AA)
    cv2.polylines(img, [np.array(pts[:-3], np.int32)], False, (20, 16, 27), 3, cv2.LINE_AA)
    # the path / road into the distance
    path = str(sp.get("path") or "none").lower()
    jungle_ = None
    if is_jungle(sp):
        jungle_ = _jungle(img, sp, pal, rng, hz, W, H, night)
        path = "none"
    _ptxt = (str(sp.get("place") or "") + " " + path).lower()
    city = bool(re.search(r"city|town|kolkata|street|market|bazar|highway|শহর|কলকাতা|রাস্তা পাকা|বাজার|মহানগর|tarmac|asphalt", _ptxt))
    if path not in ("none", "", "no") and not sp.get("indoor") and city and os.environ.get("SET_ROADS", "1") != "0":
        # (owner, 19 Dec 2026: "gram er rasta, sohorer rasta alada") a TOWN road: dark tarmac, a dashed centre line,
        # kerbs and a paved footpath on both sides
        cx = W * rng.uniform(0.42, 0.58)
        tar = (62, 64, 68) if night else (96, 98, 102)
        foot = np.array([(cx - 70, hz + 4), (cx + 70, hz + 4), (W * 1.15, H), (-W * 0.15, H)], np.int32)
        cv2.fillPoly(img, [foot], (120, 116, 108) if not night else (70, 70, 72), cv2.LINE_AA)
        road = np.array([(cx - 46, hz + 4), (cx + 46, hz + 4), (W * 0.98, H), (W * 0.02, H)], np.int32)
        cv2.fillPoly(img, [road], tar, cv2.LINE_AA)
        for sx in (-1, 1):                                          # the kerbs
            cv2.line(img, (int(cx + sx * 46), hz + 4), (int(W * (0.5 + sx * 0.48)), H), (170, 168, 160), 6, cv2.LINE_AA)
        y = hz + 10
        while y < H:                                                # the dashed centre line, longer near us
            t0 = (y - hz) / (H - hz)
            L = 8 + 60 * t0
            cv2.line(img, (int(cx), int(y)), (int(cx), int(min(H, y + L))), (225, 222, 205), max(1, int(2 + 6 * t0)),
                     cv2.LINE_AA)
            y += L * 2.2
        path = "none"
    if path not in ("none", "", "no") and not sp.get("indoor"):
        pc = tuple(int(v) for v in np.array(_rgb(pal["path"] if "path" in pal else pal["ground"])) * 255)
        cx = W * rng.uniform(0.35, 0.65)
        road = np.array([(cx - 40, hz + 4), (cx + 40, hz + 4), (W * 0.95, H), (W * 0.05, H)], np.int32)
        cv2.fillPoly(img, [road], pc, cv2.LINE_AA)
        cv2.polylines(img, [road], True, (40, 30, 22), 3, cv2.LINE_AA)
        if os.environ.get("SET_ROADS", "1") != "0":                # a VILLAGE path: grass along both edges, two ruts
            for sx in (-1, 1):
                for k_ in range(70):
                    t_ = rng.random()
                    yy_ = hz + 6 + t_ * (H - hz)
                    xe = cx + sx * (40 + t_ * (W * 0.45 - 40)) + rng.uniform(-6, 6) * (0.3 + t_)
                    hh_ = 4 + 22 * t_
                    gc = tuple(int(v) for v in np.array(_rgb(pal["leaf2"])) * 255 * rng.uniform(0.8, 1.1))
                    cv2.line(img, (int(xe), int(yy_)), (int(xe + rng.uniform(-4, 4) * (0.5 + t_)), int(yy_ - hh_)), gc,
                             max(1, int(1 + 2 * t_)), cv2.LINE_AA)
            for sx in (-0.22, 0.22):
                cv2.line(img, (int(cx + sx * 60), hz + 6), (int(cx + sx * W * 0.8), H),
                         tuple(int(v * 0.78) for v in pc), 5, cv2.LINE_AA)
        for _ in range(26):                                         # ruts / stones
            yy = rng.uniform(hz + 20, H - 10)
            t = (yy - hz) / (H - hz)
            xx = cx + (rng.uniform(-0.4, 0.4)) * (80 + t * W * 0.8)
            cv2.ellipse(img, (int(xx), int(yy)), (int(4 + 14 * t), int(2 + 4 * t)), 0, 0, 360,
                        tuple(int(v * 0.7) for v in pc), -1, cv2.LINE_AA)
    # the layers: far (small, on the horizon), mid (behind the open middle), near (the frame's sides), ground
    open_l, open_r = W * 0.30, W * 0.70                            # the cast's open floor
    def xs(n, side_only, edge=False):
        out = []
        for k in range(n):
            if edge:                                                 # the foreground: only at the picture's edges,
                out.append(rng.uniform(-W * 0.05, W * 0.12) if k % 2 == 0 else rng.uniform(W * 0.88, W * 1.05))
            elif side_only:
                out.append(rng.uniform(-W * 0.04, open_l * 0.85) if k % 2 == 0 else rng.uniform(open_r * 1.08, W * 1.04))
            else:
                out.append(W * (k + rng.uniform(0.15, 0.85)) / max(1, n))
        return out
    lay = {"far": (hz + 6, H * 0.24, False, 0.78), "mid": (hz + H * 0.10, H * 0.50, True, 0.92),
           "near": (H + H * 0.04, H * 0.58, True, 1.0), "ground": (H * 0.93, H * 0.08, True, 1.0)}
    # DENSITY like the reference (its backgrounds are full): a far row of small trees / palms all along the horizon
    # and a continuous hedge of bushes on the horizon, before the story's own elements
    if not sp.get("indoor") and os.environ.get("SET_DENSE", "1") != "0" and not jungle_:
        fr = random.Random(seed + 1)
        kinds_ = ("palm", "tree", "palm", "banana")
        fill = [draw_kind(k, pal, random.Random(seed + 10 + j)) for j, k in enumerate(kinds_)]
        for k in range(fr.randint(9, 14)):
            _paste(img, fill[k % 4], fr.uniform(0, W), hz + 4,
                   real_size(kinds_[k % 4], hz + 4, hz, H, H * 0.2) * fr.uniform(0.8, 1.15), fr.random() < 0.5, 1.0,
                   kinds_[k % 4], 0.45, fr)
        hedge = draw_kind("bush", pal, random.Random(seed + 20))
        x = -60
        while x < W + 60:
            _paste(img, hedge, x, hz + H * 0.035, real_size("bush", hz + H * 0.035, hz, H, H * 0.07) * fr.uniform(0.8, 1.2),
                   fr.random() < 0.5, 1.0, "bush", 0.3, fr)
            x += fr.randint(110, 170)
        tuft = draw_kind("grass", pal, random.Random(seed + 30))
        for k in range(10):                                         # grass tufts on the ground's sides
            side = fr.uniform(0, open_l * 0.9) if k % 2 == 0 else fr.uniform(open_r * 1.05, W)
            gy_ = fr.uniform(hz + H * 0.12, H * 0.95)
            _paste(img, tuft, side, gy_, real_size("grass", gy_, hz, H, H * 0.05) * fr.uniform(0.8, 1.2), fr.random() < 0.5,
                   1.0, "grass", 0.0, fr)
    lm = sp.get("_landmark") if isinstance(sp.get("_landmark"), dict) else None
    if lm:                                                          # the building the place IS, centred behind
        try:
            import set_art as SA
            art_ = SA.landmark(lm["kind"], night=night, old=bool(lm.get("old")), gate=bool(lm.get("gate")), seed=seed)
            _lx = W * 0.5 + rng.uniform(-W * 0.06, W * 0.06)
            _paste(img, art_, _lx, hz + H * 0.07, H * 0.52, rng.random() < 0.5, 1.0, "house", 0.12, rng)
            _cols = np.where(art_[..., 3].max(axis=0) > 40)[0]          # (27 Dec 2026) the building's real width on the set
            if len(_cols):
                _sc = H * 0.52 / art_.shape[0]
                lm["_x0"], lm["_x1"] = _lx + (_cols[0] - art_.shape[1] / 2) * _sc, _lx + (_cols[-1] - art_.shape[1] / 2) * _sc
            arts = {k_: [it for it in (v_ or []) if not (len(it) > 2 and it[2] in ("house", "hut", "temple", "gate"))]
                    for k_, v_ in arts.items()}
        except Exception:
            pass
    hz_k = {"far": 0.42, "mid": 0.14, "ground": 0.0, "near": 0.0}
    want_pond = any((len(it) > 2 and it[2] == "pond") for L_ in arts.values() for it in (L_ or [])) or \
        bool(re.search(r"pond|পুকুর|dighi|দিঘি|lake|ghat|ঘাট", _ptxt))
    for name in ("far", "mid", "ground", "near"):
        base_y, size, sides, dark = lay[name]
        if jungle_ and name in ("far", "mid", "near"):
            arts_keep = [it for it in (arts.get(name) or []) if len(it) > 2 and it[2] not in
                         ("tree", "palm", "banana", "bamboo", "bush", "grass")]
            arts = dict(arts, **{name: arts_keep})
        if name == "ground" and want_pond and os.environ.get("SET_POND2", "1") != "0":
            _pond(img, sp, pal, rng, hz, W, H, open_l, open_r, night)
        for item in arts.get(name) or []:
            rgba, count = item[0], item[1]
            kind_ = item[2] if len(item) > 2 else None
            if kind_ == "pond" and os.environ.get("SET_POND2", "1") != "0":
                continue
            n = max(1, min(6, int(count or 1)))
            for x in xs(n, sides, name == "near"):                  # never in front of the people
                if lm and name == "mid" and abs(x - W * 0.5) < W * 0.27:
                    continue                                        # nor through the building the place is
                if lm and name in ("mid", "ground") and lm.get("_x0") is not None and lm["_x0"] - H * 0.12 < x < lm["_x1"] + H * 0.12:
                    continue                                        # (27 Dec 2026) no tree / bush stands on the building's veranda
                k = rng.uniform(0.85, 1.15)
                by_ = base_y + rng.uniform(-H * 0.02, H * 0.02)
                _paste(img, rgba, x, by_, real_size(kind_, by_, hz, H, size) * k, rng.random() < 0.5,
                       1.0 if name in ("far", "mid") else (0.9 if night else 1.0), kind_, hz_k[name], rng)
    if night:                                                       # the night's moonlight
        img = cv2.addWeighted(img, 0.90, np.full_like(img, (30, 40, 62)), 0.10, 0)
    if str(sp.get("weather", "")) in ("fog", "mist"):
        fog = np.zeros_like(img)
        fog[int(hz - H * 0.1):int(hz + H * 0.2)] = (200, 200, 215)
        fog = cv2.GaussianBlur(fog, (0, 0), 60)
        img = cv2.addWeighted(img, 1.0, fog, 0.35, 0)
    try:                                                            # (19 Dec 2026) the cinematic colour
        import set_art as SA
        if SA.on() and os.environ.get("SET_CINEMATIC", "1") != "0":
            img = SA.cinematic(img, night, bool(sp.get("_kids")))
    except Exception:
        pass
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    cv2.imwrite(out_path, img[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 93])
    if DEPTH is not None:
        try:
            cv2.imwrite(out_path + ".depth.png", cv2.GaussianBlur(DEPTH, (0, 0), 2.0))
        except Exception:
            pass
    DEPTH = None
    if SWAY is not None and SWAY.any():                             # every element sways on its own (tvtoon/livebg)
        cv2.imwrite(out_path + ".sway.png", SWAY)
    SWAY = None
    try:                                    # (19 Dec 2026) the engine is TOLD where the ground is (paintbg.floor_line
        with open(out_path + ".floor.json", "w") as f:   # reads this) - a guess had people floating
            json.dump({"feet": 0.86, "measured": 0.86, "floor_top": round(hz / H, 3),
                       "stand": ([[round(max(0.0, jungle_[0](0.86) - jungle_[1](0.86)) / W, 3), round(min(W, jungle_[0](0.86) + jungle_[1](0.86)) / W, 3)]] if jungle_ else [[round(open_l / W, 3), round(open_r / W, 3)]]), "by": "set_studio"}, f)
    except Exception:
        pass
    return out_path


# ===================================================================================== 5. the whole studio
def story_key(story):
    return hashlib.sha1(json.dumps([story.get("title", ""), len(story.get("scenes") or [])],
                                   ensure_ascii=False).encode()).hexdigest()[:10]


def fresh_dir(assets_dir, story):
    """this story's own folder; every OLDER story's sets are deleted (characters live elsewhere and stay)"""
    root = os.path.join(assets_dir, "story_sets")
    key = story_key(story)
    os.makedirs(root, exist_ok=True)
    for d in os.listdir(root):
        if d != key:
            shutil.rmtree(os.path.join(root, d), ignore_errors=True)
    out = os.path.join(root, key)
    os.makedirs(out, exist_ok=True)
    return out


def _apply_hint(sp, hint):
    """the cartoon plan's own decision for the scene (hour, weather, indoor) wins over the set plan's guess"""
    if not isinstance(hint, dict):
        return sp
    sp = dict(sp)
    for k in ("hour", "weather", "indoor"):
        if hint.get(k) not in (None, ""):
            sp[k] = hint[k]
    return sp


def hints_from_ep(ep):
    """per scene {hour, weather, indoor} from the planned tvtoon episode"""
    out = []
    for sc in (ep or {}).get("scenes") or []:
        w = sc.get("world") if isinstance(sc.get("world"), dict) else {}
        h = None
        try:
            hs = w.get("hours")
            h = float(hs[0][1]) % 24 if hs else (float(w["hour"]) if w.get("hour") is not None else None)
        except Exception:
            h = None
        txt = json.dumps([sc.get("weather"), w.get("weather"), w.get("_nature")], ensure_ascii=False).lower()
        try:
            wet = float(w.get("rain") or 0) > 0
        except (TypeError, ValueError):
            wet = False
        weather = "rain" if wet or re.search(r"rain|storm|বৃষ্টি|ঝড়", txt) else \
            "fog" if re.search(r"fog|mist|কুয়াশা", txt) else "clear"
        indoor = sc.get("location") in ("ghar", "zamindar_bari", "train_inside", "bus_inside", "tram_inside") or \
            bool(w.get("room"))
        out.append({"hour": h, "weather": weather, "indoor": indoor})
    return out


def build(story, scenes, assets_dir, text_fn=None, video_fn=None, bot="horror", log=print, ref=None, trending=None,
          hints=None):
    """every scene's set picture path [str|None] + the report; never raises"""
    report = {"ok": False, "sets": [], "elements": {"gemini": 0, "procedural": 0}}
    try:
        out = fresh_dir(assets_dir, story)
        if ref is None:
            ref = scout(assets_dir, bot, video_fn, log, trending) if video_fn else {}
        pl = plan(story, scenes, ref, text_fn, log, bot)
        sets = pl.get("sets") or []
        paths, made = [], {}
        cache = {}
        idx = 0
        for i, s in enumerate(scenes):
            sp = next((x for x in sets if int(x.get("scene") or 0) == i + 1), None) or (sets[min(i, len(sets) - 1)] if sets else rule_set(s, i, bot))
            sp = _apply_hint(sp, (hints or [None] * (i + 1))[i] if hints and i < len(hints) else None)
            if sp.get("indoor"):                    # a room is drawn by the engine's own rooms (they have doors,
                paths.append(None)                  # windows, lamps that work) - the set studio paints outdoors
                continue
            place = (str(sp.get("place") or "").strip().lower() + f"|{int(float(sp.get('hour') or 0))}|"
                     f"{sp.get('weather', '')}")
            if place and place in made:
                paths.append(made[place])
                continue
            pal = _pal(sp)
            when = "night" if float(sp.get("hour") or 21.5) >= 19 or float(sp.get("hour") or 21.5) < 5 else "day"
            arts = {}
            for layer in ("far", "mid", "near", "ground"):
                for el in (sp.get(layer) or [])[:5]:
                    if not isinstance(el, dict):
                        el = {"name": str(el)}
                    ck = (str(el.get("name", "")).lower(), when)
                    if ck not in cache:
                        cache[ck] = element_art(el, when, pal, text_fn, out, idx, log)
                        report["elements"][cache[ck][1]] += 1
                        idx += 1
                    arts.setdefault(layer, []).append((cache[ck][0], el.get("count") or 1,
                                                       kind_of(str(el.get("name", "")) + " " + str(el.get("desc") or ""))))
            seed0 = int(hashlib.sha1((story_key(story) + place).encode()).hexdigest()[:8], 16)
            sp["_kids"] = bot != "horror"
            try:                                    # (owner, 19 Dec 2026) a place that IS a building: drawn big behind
                import set_art as _SA               # the people (a bungalow entrance was a village yard with palms)
                _txt = " ".join([str(sp.get("place") or ""), str(s.get("place") or "")] +
                                [str(l.get("text", "")) + " " + str(l.get("en", "")) for l in (s.get("lines") or [])[:6]
                                 if isinstance(l, dict)])
                _lk, _gate = _SA.landmark_of(str(sp.get("place") or "") + " " + str(s.get("place") or ""))
                if not _lk:
                    _lk, _gate = _SA.landmark_of(_txt)
                if _lk and os.environ.get("SET_LANDMARK", "1") != "0":
                    _old = bool(re.search(r"পুরনো|পুরোনো|পরিত্যক্ত|ভাঙা|জীর্ণ|১৯\d\d|old|abandoned|ruin|haunted|derelict|colonial|19\d\d",
                                          _txt, re.I)) or bot == "horror"
                    sp["_landmark"] = {"kind": _lk, "gate": _gate or bool(re.search(_SA.GATE_RX, _txt, re.I)), "old": _old}
            except Exception:
                pass
            p = compose(sp, arts, os.path.join(out, f"set_{i + 1:02d}.jpg"), seed=seed0)
            try:                                    # (owner, 18 Dec 2026) never the same set twice (tvtoon/unique.py)
                import cv2
                from tvtoon import unique as UQ
                for k_ in range(1, 12):
                    h_ = UQ.dhash(cv2.imread(p))
                    if not UQ.set_seen(h_):
                        UQ.set_add([h_], story_key(story))
                        break
                    p = compose(sp, arts, p, seed=seed0 + 7919 * k_)
            except Exception:
                pass
            made[place] = p
            paths.append(p)
            report["sets"].append({"scene": i + 1, "place": sp.get("place"), "hour": sp.get("hour"),
                                   "weather": sp.get("weather"), "file": os.path.basename(p)})
        report.update({"ok": True, "dir": out, "vehicles": pl.get("vehicles") or [], "props": pl.get("props") or [],
                       "reference": bool(ref)})
        _save(os.path.join(out, "set_report.json"), report)
        _log(log, f"  set studio: {len(set(paths))} new sets for {len(scenes)} scenes "
                  f"({report['elements']['gemini']} elements drawn by Gemini, {report['elements']['procedural']} by our own drawings)")
        return paths, report
    except Exception as e:
        _log(log, "  set studio failed:", str(e)[:200])
        report["error"] = str(e)[:300]
        return [None] * len(scenes or []), report
