"""THE THUMBNAIL ART DIRECTOR (owner, 4 Dec 2026: "je thumbnail banaben se gulor style always jeno unique different hoi
... assistant engine use korun jeno se golpo ta pore thik sei vabe thumbnail toiri kore, red color use korben na,
horror e always ghost er image thakbe r golper title thakbe, 2 to ratio te auto adjust ... ek rokom kono kichui
jeno na hoi ... telegram e je prompt ta pathachhen sekhane title tao likhe deben").

  1. READS THE STORY (Gemini, the bot's own key): the ghost exactly as the story tells it, the one most gripping
     moment, the place, who else is in the frame, the feeling. Without a key: the writer's own thumbnail notes.
  2. A NEW LOOK EVERY TIME: six choices - picture style, camera, colour set, where the title stands, how the letters
     look, the frame effect - are taken from the video's own date and slot so that two videos one after another never
     share ANY of them, and the same full combination comes back only after ~72 thousand videos (the six list
     lengths have no common factor). Same story = same design in the night list, the morning picture and the run.
  3. NO RED anywhere: the colour sets have none, the picture prompt forbids it, and any red left in the painted
     picture is turned into the design's own colour before the title goes on.
  4. HORROR: a ghost is always clearly in the picture, and the story's title is always on it.
  5. BOTH SHAPES: 16:9 (YouTube) and 9:16 (Facebook / Reels / Shorts) each get their own layout - the subject is
     kept in the tall crop, the title moves to where there is room.
  6. YOUR PROMPT on Telegram carries the same design AND the title to be written on the picture.

THUMB_DIRECTOR=0 brings the old formula back; THUMB_DIRECTOR_AI=0 = no Gemini reading (the writer's notes only)."""
import datetime as dt
import hashlib
import json
import math
import os
import re

from PIL import Image, ImageDraw, ImageFilter, ImageStat

# ------------------------------------------------------------------------------------------------ the choices
H_STYLES = [          # (owner, 11 Dec 2026: "horror story seta toh manush bujhtei parche na") - every style is a
    # DARK, low-key horror look; variety stays in camera / colour / letters, never at the cost of the genre
    "ultra-realistic cinematic horror film still, low-key lighting, shallow depth of field, anamorphic lens",
    "dark hand-painted horror film poster, deep black shadows, oil paint texture, single cold light",
    "photoreal night scene, harsh torch beam in total darkness, heavy film grain",
    "vintage 1970s Indian horror film poster, painted, deep black background, sickly pale light on faces",
    "eerie moonlit night photograph, silver light, deep black shadows, heavy grain",
    "found-footage night-vision camera frame, green phosphor glow, VHS noise, total darkness around",
    "dark high-end 3D render, volumetric fog, ray-traced moonlight, black shadows",
    "candle-lit chiaroscuro, one small flame against crushing black darkness",
    "cold blue cinematic horror still, mist, deep shadow, high contrast",
    "dark digital matte painting, gothic Bengal night, fog banks, cold rim light",
    "realistic horror movie key art, backlit silhouette, smoke, deep black",
    "grainy black-and-white horror photograph with one cold blue tint, deep shadows",
]
C_STYLES = [
    "glossy 3D animated feature-film look, soft global illumination",
    "storybook watercolour illustration with soft paper texture",
    "flat vector illustration with bold shapes and clean outlines",
    "claymation stop-motion look, handmade clay textures",
    "paper cut-out collage with layered coloured paper",
    "Pattachitra-inspired painted folk art with decorative borders (respectful)",
    "Kalighat-pat-inspired bold brush outlines, flat bright colours",
    "comic-book panel with halftone dots and dynamic speed lines",
    "pastel crayon children's picture-book drawing",
    "low-poly 3D toy diorama look",
    "gouache poster art, matte colours, crisp edges",
    "cel-shaded animation look, crisp shadows, bright highlights",
]
H_CAMERAS = [         # the GHOST is always big and its face readable (owner, 11 Dec 2026)
    "an extreme close-up of the ghost's face filling half the frame, eyes on the viewer",
    "a low angle looking up at the ghost towering above, its face lit from below",
    "over the shoulder of a frightened person, the ghost's face big and close behind them",
    "the ghost's pale face emerging from total darkness right next to a terrified person's face",
    "a dutch-tilted medium close-up, the ghost leaning into the frame towards the viewer",
    "the ghost's face in a mirror / window right behind a frightened person",
    "the ghost standing right behind an unaware person, its face much bigger and closer",
    "a pale hand reaching towards the viewer, the ghost's face big behind it",
    "a medium close-up, the ghost lit from below by a lantern, a frightened face at the frame edge",
    "split frame: a terrified human face on one side, the ghost's face on the other",
    "the ghost's face pressed against the glass, a frightened person inside in the foreground",
]
C_CAMERAS = [
    "a big expressive close-up of the main character's face",
    "a low hero angle, the main character proud and tall",
    "two characters face to face in the funniest moment",
    "a wide shot of the whole scene with the characters in action",
    "a dynamic tilted action shot, mid-movement",
    "a top-down playful view of the scene",
    "the main character peeking around a corner, curious",
    "the main character holding the story's key object up to the viewer",
    "a group shot, everyone reacting with big surprised faces",
    "an over-the-shoulder view onto the surprising thing",
    "a cosy medium shot with warm eye contact to the viewer",
]
# name, words for the picture, light colour, main colour, dark colour (the title), - none of them red
H_PALETTES = [        # dark horror sets only - no sunny yellow / bright green pictures, never red
    ("moonlight", "silver-white moonlight, ice blue and deep navy darkness", (240, 248, 255), (150, 205, 255), (8, 18, 40)),
    ("toxic", "sickly green glow in pitch black", (225, 255, 190), (120, 235, 60), (5, 20, 5)),
    ("candle", "one small candle flame of amber light against total black", (255, 240, 180), (245, 185, 40), (30, 18, 0)),
    ("violet-cyan", "deep violet shadows with cold cyan highlights", (220, 250, 255), (150, 110, 255), (20, 5, 45)),
    ("teal", "dark teal shadows, a cold pale light on faces", (225, 255, 250), (40, 200, 190), (0, 30, 35)),
    ("bone-indigo", "bone white faces in deep indigo darkness", (250, 245, 230), (210, 200, 175), (20, 15, 60)),
    ("grave green", "dark graveyard green and pale grey mist", (235, 250, 225), (110, 200, 120), (0, 30, 15)),
    ("frost", "frosty white mist and pale cyan in black", (255, 255, 255), (170, 235, 245), (10, 30, 40)),
    ("ash", "ash grey, charcoal black and one cold white light", (245, 245, 245), (190, 200, 210), (18, 18, 22)),
    ("ultraviolet", "ultraviolet purple glow in blackness", (235, 225, 255), (120, 80, 255), (10, 5, 40)),
    ("sepia-cyan", "old sepia darkness with a cold cyan glow", (240, 255, 255), (90, 215, 230), (40, 25, 10)),
    ("deep sea", "drowned deep-blue darkness, cold aqua light", (225, 245, 255), (60, 170, 230), (0, 15, 35)),
    ("lantern", "a weak yellow lantern pool in blue-black night", (255, 245, 200), (240, 200, 90), (5, 10, 30)),
]
C_PALETTES = [
    ("sunny", "sunshine yellow and sky blue", (255, 250, 200), (255, 210, 30), (20, 60, 140)),
    ("mint", "fresh mint and purple", (230, 255, 240), (80, 220, 170), (70, 20, 120)),
    ("orange-teal", "bright orange and teal", (255, 235, 190), (255, 150, 30), (0, 80, 90)),
    ("lime-navy", "lime green and navy", (240, 255, 200), (150, 230, 40), (10, 30, 90)),
    ("magenta-cyan", "magenta and cyan pop colours", (255, 230, 255), (230, 60, 230), (0, 70, 110)),
    ("sky", "soft sky blue and white clouds", (255, 255, 255), (90, 190, 255), (10, 50, 120)),
    ("gold-green", "golden yellow and leaf green", (255, 245, 190), (250, 200, 40), (20, 80, 30)),
    ("lavender", "lavender and lemon yellow", (255, 255, 210), (180, 150, 255), (50, 30, 110)),
    ("turquoise", "turquoise sea and sand", (255, 250, 230), (40, 210, 200), (0, 70, 80)),
    ("peach-blue", "peach and cornflower blue", (255, 240, 220), (255, 180, 110), (30, 50, 140)),
    ("grape", "grape purple and sunflower yellow", (255, 245, 170), (255, 215, 40), (60, 10, 100)),
    ("aqua-lime", "aqua and lime", (235, 255, 235), (60, 220, 230), (10, 70, 60)),
    ("cocoa", "warm cocoa brown and cream", (255, 245, 225), (230, 180, 110), (60, 35, 15)),
]
# title zone (16:9) -> where the subject goes
LAYOUTS = [("left", "right"), ("right", "left"), ("bottom", "center"), ("top", "center"), ("left_low", "right"),
           ("band", "center"), ("split", "center")]
TEXTFX = ["gradient_3d", "neon_glow", "outline_hollow", "stamp_box", "grunge", "split_color", "long_shadow", "metal"]
FRAMEFX = ["vignette", "border", "corner_brackets", "light_leak", "grain", "spotlight", "duotone", "fog_band",
           "scanlines"]
TALL_LAYOUTS = ["top", "bottom", "middle", "top_left"]       # the 9:16 picture's own title places
TALL_WORDS = {"top": ("the subject in the middle and lower part", "the top quarter calm for a big title", "at the top"),
              "bottom": ("the subject in the upper and middle part", "the bottom quarter calm for a big title",
                         "at the bottom"),
              "middle": ("the subject above and below a calm middle strip", "a calmer strip across the middle for "
                         "a title band", "on a band across the middle"),
              "top_left": ("the subject in the middle and right, lower part", "the upper-left area calm for a big "
                           "title", "at the upper left")}
SUBJECT_X = {"left": 0.30, "right": 0.70, "center": 0.50}
LAYOUT_WORDS = {
    "left": ("the subject on the RIGHT side", "the LEFT 45% calm and darker for a big title"),
    "right": ("the subject on the LEFT side", "the RIGHT 45% calm and darker for a big title"),
    "bottom": ("the subject in the middle and upper part", "the BOTTOM third calm for a big title"),
    "top": ("the subject in the middle and lower part", "the TOP third calm for a big title"),
    "left_low": ("the subject on the RIGHT side", "the lower-left area calm for a big title"),
    "band": ("the subject in the centre", "a calmer strip across the lower third for a title band"),
    "split": ("the subject in the centre", "calm corners top-left and bottom-right for the title words"),
}
TEXTFX_WORDS = {
    "gradient_3d": "bold 3D letters with a light-to-deep colour gradient and a thick dark outline",
    "neon_glow": "glowing neon-tube letters with a soft halo",
    "outline_hollow": "dark letters with a thick bright outline",
    "stamp_box": "dark letters on a solid coloured block",
    "grunge": "rough, scratched, weathered letters",
    "split_color": "each line in a different colour of the palette",
    "long_shadow": "letters casting a long diagonal shadow",
    "metal": "polished metallic letters with a bright edge",
}


def on():
    return os.environ.get("THUMB_DIRECTOR", "1") != "0"


def _n(bot, slot_key=None, hours=(14, 20)):
    """the video's running number from its date and slot ('2026-12-04@20')"""
    s = str(slot_key or "")
    m = re.match(r"(\d{4}-\d{2}-\d{2})@(\d+)", s)
    if m:
        d = dt.date.fromisoformat(m.group(1))
        h = int(m.group(2))
    else:
        now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
        d, h = now.date(), now.hour
    hs = sorted(hours)
    idx = hs.index(h) if h in hs else (h % 3)
    return d.toordinal() * 3 + idx


def design(bot, slot_key=None, hours=(14, 20), shift=0):
    """the six choices for this video (consecutive videos differ in every one of them)"""
    horror = bot == "horror"
    n = _n(bot, slot_key, hours) + shift
    styles, cams, pals = (H_STYLES, H_CAMERAS, H_PALETTES) if horror else (C_STYLES, C_CAMERAS, C_PALETTES)
    # list lengths 12, 11, 13, 7, 8, 9 (lcm 72 072): a step that is coprime with each length walks through all of it
    pick = lambda seq, k: seq[(n * k + 3) % len(seq)]
    lay = pick(LAYOUTS, 3)
    pal = pick(pals, 5)
    return {"bot": bot, "n": n, "style": pick(styles, 5), "camera": pick(cams, 4), "palette": pal[0],
            "palette_words": pal[1], "light": pal[2], "main": pal[3], "dark": pal[4], "layout": lay[0],
            "subject": lay[1], "textfx": pick(TEXTFX, 3), "framefx": pick(FRAMEFX, 2),
            "tall_layout": pick(TALL_LAYOUTS, 3)}


def mirrored(d, bot, slot_key=None, hours=(14, 20)):
    """the SECOND thumbnail (its picture is the first one mirrored): the next design's colours and letters, the
    title mirrored with the picture so it never lands on the ghost / the characters"""
    flip = {"left": "right", "right": "left"}
    nx = design(bot, slot_key, hours, shift=1)
    return {**nx, "layout": flip.get(d["layout"], d["layout"]), "subject": flip.get(d["subject"], d["subject"]),
            "tall_layout": d.get("tall_layout", "top")}


def tokens(d):
    return (f"{d['style'][:28]} | {d['camera'][:26]} | {d['palette']} | title {d['layout']} / tall "
            f"{d.get('tall_layout')} | {d['textfx']} | {d['framefx']}")


# ------------------------------------------------------------------------------------------------ reading the story
_READ = {}
READ_ASK = """You are the art director of a {kind} YouTube channel. Read this story and describe the ONE thumbnail
picture that would make people click - true to THIS story (nothing that is not in it).
Title: {title}
Story (start):
{text}
Answer ONLY JSON (English, short, visual): {{"subject": "{subj_hint}", "moment": "the single most gripping moment
to show", "place": "the place, its time of day and light", "others": "anyone else in the frame and what they do",
"object": "one key object of the story, or empty", "feeling": "the one feeling the viewer must get"}}"""


def read_story(story, title, bot, log=print):
    """the story's own thumbnail facts (Gemini reads it; else the writer's thumbnail notes)"""
    horror = bot == "horror"
    ti = story.get("thumbnail_image") or {}
    ti = ti if isinstance(ti, dict) else {"moment": str(ti)}
    base = {"subject": str(ti.get("ghost") or ti.get("hero") or ""), "moment": str(ti.get("moment") or
                                                                                    ti.get("action") or ""),
            "place": str(ti.get("place") or story.get("setting") or ""), "others": str(ti.get("second") or ""),
            "object": "", "feeling": "dread" if horror else "fun and wonder"}
    key = hashlib.sha1((bot + str(title)).encode()).hexdigest()[:12]
    if key in _READ:
        return _READ[key]
    try:                                   # (5 Dec 2026) the story-aware engine reads the COMPLETE story
        import thumb_story as TS
        if TS.on():
            bp = TS.blueprint(story, title, bot, log)
            b = TS.bits(bp, bot)
            for k_, v_ in b.items():
                if v_:
                    base[k_] = v_
                elif k_ not in base:
                    base[k_] = ""
            if not base.get("subject"):
                base["subject"] = str(ti.get("ghost") or ti.get("hero") or "")
            base["_bp"] = bp
            _READ[key] = base
            return base
    except Exception as e:
        log("  story-aware thumbnail reading skipped:", str(e)[:100])
    gk = os.environ.get("GEMINI_API_KEY")
    if gk and os.environ.get("MOCK") != "1" and os.environ.get("THUMB_DIRECTOR_AI") != "0":
        try:
            import requests
            lines = []
            for sc in (story.get("scenes") or [])[:6]:
                for ln in sc.get("lines") or []:
                    lines.append(re.sub(r"<[^>]+>|\[[^\]]+\]", "", str(ln.get("text", ""))))
            text = "\n".join(lines)[:6000]
            prompt = READ_ASK.format(kind="Bengali horror story" if horror else "Bengali family cartoon",
                                     title=title, text=text,
                                     subj_hint=("the ghost exactly as the story describes it (face, body, clothes, "
                                                "how it moves)") if horror else
                                     "the main character(s) and what they look like")
            body = {"contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}}
            for m in ("gemini-flash-lite-latest", "gemini-flash-latest"):
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  headers={"x-goog-api-key": gk}, json=body, timeout=60)
                if r.status_code != 200:
                    continue
                js = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                if isinstance(js, dict) and js.get("subject"):
                    base.update({k: str(v)[:300] for k, v in js.items() if k in base and v})
                    log("  thumbnail director read the story: " + base["moment"][:90])
                break
        except Exception as e:
            log("  thumbnail director: reading skipped -", str(e)[:100])
    _READ[key] = base
    return base


# ------------------------------------------------------------------------------------------------ the prompts
def _clean_red(s):
    return re.sub(r"(?i)\b(blood[- ]?red|crimson|scarlet|red|blood)\b", "shadow", str(s or ""))


def image_prompt(d, bits, tall=False):
    """the picture prompt (no words in it - the bot writes the title itself)"""
    horror = d["bot"] == "horror"
    try:
        import thumb_story as TS
    except Exception:
        TS = None
    cut = lambda v, n=220: (TS.safe(_clean_red(v), d["bot"]) if TS else _clean_red(v))[:n].strip()
    subj = cut(bits.get("subject"), 260) or ("a terrifying ghost" if horror else "the cheerful main characters")
    if horror and not re.search(r"(?i)ghost|spirit|phantom|wraith|witch|demon|presence|apparition|shadow|figure|"
                                r"ভূত|প্রেত", subj):
        subj = f"the supernatural presence - {subj}"
    where, room = LAYOUT_WORDS[d["layout"]]
    if tall:
        where, room, _z = TALL_WORDS[d.get("tall_layout", "top")]
    story_aware = bool(bits.get("mystery") or bits.get("symbol") or bits.get("atmosphere"))
    parts = [
        f"{'Tall portrait 9:16' if tall else 'Wide landscape 16:9'} thumbnail picture. Art style: {d['style']}"
        + (f" - {TS.HORROR_STYLE if horror else TS.CARTOON_STYLE}." if TS and story_aware else "."),
        (TS.HORROR_GENRE if horror and TS and os.environ.get("HORROR_GENRE") != "0" else ""),   # never cut off
        f"Shot: {d['camera']}.",
        f"{'The supernatural subject' if horror else 'Main subject'}: {subj}.",
        f"The ONE scene from the story: {cut(bits.get('moment'), 300)}." if bits.get("moment") else "",
        f"Place: {cut(bits.get('place'))}." if bits.get("place") else "",
        f"Also in the frame: {cut(bits.get('others'), 260)}." if bits.get("others") else "",
        f"Key object: {cut(bits.get('object'), 120)}." if bits.get("object") else "",
        f"The mystery, visible: {cut(bits.get('mystery'), 160)}." if bits.get("mystery") else "",
        f"Symbol: {cut(bits.get('symbol'), 100)}." if bits.get("symbol") else "",
        f"Atmosphere: {cut(bits.get('atmosphere'), 120)}." if bits.get("atmosphere") else "",
        f"The viewer must feel: {cut(bits.get('feeling'), 60) or ('dread' if horror else 'joy')}.",
        f"Colour palette: {d['palette_words']} - ABSOLUTELY NO RED anywhere: no red, no crimson, no blood.",
        f"Composition: {where}; {room}. Keep the main face inside the middle 40% of the width so a tall crop keeps it."
        if not tall else f"Composition: {where}; {room}.",
        ("The supernatural subject must be clearly visible and unmistakable - fear through suspense, mystery and "
         "atmosphere, never gore." if horror else
         "Bright, friendly, for children and families, no horror, nothing scary; every character keeps the series' "
         "own face, hair, costume and colours; men look like men, women like women, children like children."),
        "One strong focal point, high contrast, readable on a small phone screen, nothing important at the edges.",
    ]
    neg = (" Strictly: " + TS.negative(d["bot"])) if TS else " No text, no letters, no words, no watermark, no logo."
    body = " ".join(p for p in parts if p)
    return (body[:1990 - len(neg)].rstrip() + neg)[:1990]


def owner_prompt(d, bits, title, tall=False):
    """what you paste into ChatGPT / Gemini: the same design + the TITLE written on the picture"""
    p = image_prompt(d, bits, tall).replace(" No text, no letters, no words, no watermark, no logo.", "")
    p = re.sub(r"NO text, NO letters, NO random writing, |NO text, NO letters, ", "", p)
    safe_ = ""
    try:                                              # (owner, 6 Dec 2026: "prompt ta sei vabei pathate hobe") his
        import thumb_story as TS                      # picture must pass the monetisation gate as it is
        kind_ = "cartoon" if str(d.get("bot", "")).startswith("cart") else "horror"
        p = TS.safe(p, kind_)
        safe_ = TS.OWNER_SAFE if kind_ == "horror" else (" CHILD-SAFE (YouTube's rules for children): bright and "
                                                          "friendly, nothing scary, violent or dangerous.")
    except Exception:
        pass
    return (p + safe_ + " " + title_clause(d, title, tall))[:2600]


def title_clause(d, title, tall=False):
    """the sentence that asks an image tool to write the story's title on the picture, in this design's look"""
    zone = TALL_WORDS[d.get("tall_layout", "top")][2] if tall else {"left": "on the left side", "right": "on the right side", "bottom": "along the bottom",
                                      "top": "along the top", "left_low": "at the lower left", "band": "on a band "
                                      "across the lower third", "split": "split between the top-left and bottom-right"}[d["layout"]]
    t = re.sub(r"\s*\|.*$", "", str(title)).strip()
    where = TALL_WORDS[d.get("tall_layout", "top")][1] if tall else LAYOUT_WORDS[d["layout"]][1]
    return (f"Colour palette: {d['palette_words']} - no red anywhere. Composition: {where}. "
            f"WRITE THIS TITLE ON THE PICTURE, exactly as given, in big clear Bengali letters: «{t}» - "
            f"{TEXTFX_WORDS[d['textfx']]}, in the palette's colours, {zone}, large and readable on a phone. Spell "
            f"every Bengali letter exactly; no other words, no watermark, no logo." + _place_clause(t))


def _place_clause(t):
    """(owner, 5 Dec 2026) the place in the title stands out: bigger, bright gold, glowing"""
    try:
        import thumb_story as TS
        pw = TS.place_word(t) if os.environ.get("THUMB_PLACE_BIG") != "0" else ""
    except Exception:
        pw = ""
    return (f" Make the place name «{pw}» the most eye-catching part of the title: about 1.4 times bigger than the "
            f"other words, bright golden yellow with a thick dark outline and a soft glow.") if pw else ""


# ------------------------------------------------------------------------------------------------ the picture
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]+")


def horror_grade(img, sx=0.5):
    """the horror look a viewer reads in one glance: deep blacks, a cold tint, a bit less colour, strong contrast and a
    heavy vignette that leaves the subject (the ghost's face) in the light"""
    import numpy as np
    a = np.asarray(img.convert("RGB")).astype(np.float32) / 255.0
    h, w = a.shape[:2]
    lum = a.mean(axis=2, keepdims=True)
    a = lum + (a - lum) * 0.82                                  # less colour
    a = np.clip((a - 0.5) * 1.28 + 0.47, 0, 1)                  # contrast, blacks pushed down
    a = a * np.array([0.93, 0.98, 1.06], np.float32)            # cold
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx / w - sx) / 0.62) ** 2 + ((yy / h - 0.42) / 0.75) ** 2)
    vig = np.clip(1.08 - 0.62 * r ** 1.6, 0.30, 1.08)[..., None]
    a = np.clip(a * vig, 0, 1)
    return Image.fromarray((a * 255).astype(np.uint8))


def genre_badge(img, title_box, tall=False, text="ভূতের গল্প", font_path=None):
    """a small 'ভূতের গল্প' badge in the free top corner: anyone scrolling knows at once it is a horror story
    (HORROR_BADGE=0 off; HORROR_BADGE_TEXT = other words)"""
    W, H = img.size
    sz = 76 if tall else 48
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(font_path, sz, layout_engine=ImageFont.Layout.RAQM) if font_path else None
    except Exception:
        f = None
    if f is None:
        return img
    d = ImageDraw.Draw(img)
    tw = d.textlength(text, font=f)
    bb = f.getbbox(text)
    pw, ph = int(tw + sz * 1.1), int((bb[3] - bb[1]) + sz * 0.75)
    m = int(sz * 0.6)
    bx, by, bw, bh = title_box
    hit = lambda x_, y_: not (x_ + pw < bx - 10 or x_ > bx + bw + 10 or y_ + ph < by - 10 or y_ > by + bh + 10)
    spots = [(m, m), (W - m - pw, m), (m, H - m - ph), (W - m - pw, H - m - ph)]
    free = [p_ for p_ in spots if not hit(*p_)]
    if not free:
        return img                                           # never on top of the title
    x, y = free[0]
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([x - 4, y - 4, x + pw + 4, y + ph + 4], radius=ph // 2 + 4, fill=(170, 235, 245, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(8))
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x, y, x + pw, y + ph], radius=ph // 2, fill=(6, 8, 12, 235), outline=(200, 240, 248, 255),
                        width=max(2, sz // 14))
    d.text((x + (pw - tw) / 2, y + (ph - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=(245, 245, 240))
    return img.convert("RGB")


def clean_hook(t):
    """the hook as it can be written on the picture: no emoji (the fonts cannot draw them), no quotes, one line"""
    t = EMOJI.sub("", str(t or ""))
    t = re.sub(r"[\"“”‘’'«»]", "", t)
    return re.sub(r"\s+", " ", t).strip(" -–—:|")


def _hue(rgb):
    import colorsys
    return colorsys.rgb_to_hsv(*[c / 255.0 for c in rgb])[0]


def de_red(img, target_rgb):
    """every reddish pixel turned to the design's own colour (hue), its light and depth kept"""
    import numpy as np
    a = np.asarray(img.convert("HSV")).astype(np.int16)
    h, s = a[..., 0], a[..., 1]
    red = ((h <= 12) | (h >= 240)) & (s > 70)                  # PIL HSV hue 0-255 (red ~ 0 / 255)
    if not red.any():
        return img
    th = int(_hue(target_rgb) * 255)
    a[..., 0] = np.where(red, th, h)
    a[..., 1] = np.where(red, (s * 0.85).astype(np.int16), s)
    return Image.fromarray(a.clip(0, 255).astype("uint8"), "HSV").convert("RGB")


def _cover(src, W, H, fx):
    s = max(W / src.width, H / src.height)
    big = src.resize((max(W, int(src.width * s + 0.5)), max(H, int(src.height * s + 0.5))), Image.LANCZOS)
    x = int(max(0, min(big.width - W, big.width * fx - W / 2)))
    y = int(max(0, (big.height - H) / 2))
    return big.crop((x, y, x + W, y + H))


def _frame(img, d):
    W, H = img.size
    fx = d["framefx"]
    main, dark, light = d["main"], d["dark"], d["light"]
    if fx in ("vignette", "spotlight"):
        m = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(m)
        cx = W * SUBJECT_X.get(d["subject"], 0.5) if fx == "spotlight" else W / 2
        for i in range(60):
            r = 1 - i / 60
            dr.ellipse([cx - W * 0.75 * r, H / 2 - H * 0.85 * r, cx + W * 0.75 * r, H / 2 + H * 0.85 * r],
                       fill=int(170 * (1 - r) ** 1.5) if fx == "vignette" else int(130 * (1 - r) ** 1.6))
        m = m.filter(ImageFilter.GaussianBlur(30))
        img = Image.composite(Image.new("RGB", (W, H), dark), img, m)
    elif fx == "border":
        dr = ImageDraw.Draw(img)
        t = max(6, W // 110)
        dr.rectangle([t, t, W - t - 1, H - t - 1], outline=main, width=t)
        dr.rectangle([3 * t, 3 * t, W - 3 * t - 1, H - 3 * t - 1], outline=light, width=max(2, t // 3))
    elif fx == "corner_brackets":
        dr = ImageDraw.Draw(img)
        L_, t = int(min(W, H) * 0.12), max(5, W // 140)
        for (x, y, sx, sy) in ((20, 20, 1, 1), (W - 21, 20, -1, 1), (20, H - 21, 1, -1), (W - 21, H - 21, -1, -1)):
            dr.line([(x, y), (x + sx * L_, y)], fill=main, width=t)
            dr.line([(x, y), (x, y + sy * L_)], fill=main, width=t)
    elif fx == "light_leak":
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).ellipse([-W * 0.3, -H * 0.5, W * 0.45, H * 0.6], fill=120)
        m = m.filter(ImageFilter.GaussianBlur(W // 10))
        img = Image.composite(Image.new("RGB", (W, H), light), img, m)
    elif fx == "grain":
        import numpy as np
        a = np.asarray(img).astype(np.int16)
        a = a + np.random.default_rng(d["n"]).normal(0, 9, a.shape[:2])[..., None].astype(np.int16)
        img = Image.fromarray(a.clip(0, 255).astype("uint8"))
    elif fx == "duotone":
        g = img.convert("L")
        lut = [tuple(int(dark[k] + (light[k] - dark[k]) * (v / 255) ** 0.9) for k in range(3)) for v in range(256)]
        duo = Image.merge("RGB", [g.point([c[k] for c in lut]) for k in range(3)])
        img = Image.blend(img, duo, 0.45)
    elif fx == "fog_band":
        m = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(m)
        for i in range(H // 3):
            dr.line([(0, H - i), (W, H - i)], fill=int(150 * (1 - i / (H / 3))))
        m = m.filter(ImageFilter.GaussianBlur(25))
        img = Image.composite(Image.new("RGB", (W, H), tuple(int(c * 0.6 + 60) for c in light)), img, m)
    elif fx == "scanlines":
        ov = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(ov)
        for y in range(0, H, 4):
            dr.line([(0, y), (W, y)], fill=50)
        img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, ov)
    return img


def _zone(d, W, H, tall):
    """the title's box (x, y, w, h) and how it is aligned"""
    if tall:
        return {"top": ((int(W * 0.06), int(H * 0.05), int(W * 0.88), int(H * 0.30)), "center"),
                "bottom": ((int(W * 0.06), int(H * 0.64), int(W * 0.88), int(H * 0.30)), "center"),
                "middle": ((int(W * 0.05), int(H * 0.40), int(W * 0.90), int(H * 0.22)), "center"),
                "top_left": ((int(W * 0.06), int(H * 0.05), int(W * 0.80), int(H * 0.34)), "left"),
                # (15 Dec 2026, platform_thumbs) a Reels cover: under the centred subject, inside the profile
                # grid's 3:4 centre crop
                "reels": ((int(W * 0.07), int(H * 0.60), int(W * 0.86), int(H * 0.21)), "center")}[
            d.get("tall_layout", "top")]
    lay = d["layout"]
    return {"left": ((int(W * 0.04), int(H * 0.08), int(W * 0.50), int(H * 0.80)), "left"),
            "right": ((int(W * 0.46), int(H * 0.08), int(W * 0.50), int(H * 0.80)), "right"),
            "bottom": ((int(W * 0.05), int(H * 0.62), int(W * 0.90), int(H * 0.34)), "center"),
            "top": ((int(W * 0.05), int(H * 0.04), int(W * 0.90), int(H * 0.34)), "center"),
            "left_low": ((int(W * 0.04), int(H * 0.42), int(W * 0.56), int(H * 0.54)), "left"),
            "band": ((int(W * 0.05), int(H * 0.64), int(W * 0.90), int(H * 0.30)), "center"),
            "split": ((int(W * 0.04), int(H * 0.05), int(W * 0.92), int(H * 0.90)), "split")}[lay]


def _shade(img, box, dark, strength=150):
    W, H = img.size
    m = Image.new("L", (W, H), 0)
    x, y, w, h = box
    ImageDraw.Draw(m).rounded_rectangle([x - 30, y - 30, x + w + 30, y + h + 30], radius=60, fill=strength)
    m = m.filter(ImageFilter.GaussianBlur(45))
    return Image.composite(Image.new("RGB", (W, H), dark), img, m)


def render(base_img, title, out, d, small="", tall=False, fallback_font=None, hook=""):
    """the picture + the TITLE in this design's own look (16:9 1280x720, or tall 1080x1920).
    hook = (owner, 10 Dec 2026) the hook line, written ABOVE the title (smaller, bright white), the title under it"""
    import extras as X
    from PIL import ImageEnhance
    W, H = (1080, 1920) if tall else (1280, 720)
    src = Image.open(base_img).convert("RGB")
    img = _cover(src, W, H, SUBJECT_X.get(d["subject"], 0.5) if tall else 0.5)
    img = de_red(img, d["main"])                               # no red, ever
    lum = ImageStat.Stat(img.convert("L")).mean[0]
    hgrade = d["bot"] == "horror" and os.environ.get("HORROR_GRADE") != "0"
    target = 72 if hgrade else 105                             # horror stays LOW-KEY (owner, 11 Dec 2026)
    if lum < target - 10:                                      # too dark fails on a phone: lift a little
        g = max(0.55, min(1.0, math.log(target / 255) / math.log(max(lum, 8) / 255)))
        img = img.point(lambda v: int(255 * ((v / 255) ** g)))
    if hgrade:
        img = horror_grade(img, SUBJECT_X.get(d["subject"], 0.5) if not tall else 0.5)
    else:
        img = ImageEnhance.Contrast(img).enhance(1.15)
        img = ImageEnhance.Color(img).enhance(1.15)
    img = ImageEnhance.Sharpness(img).enhance(1.35)
    img = _frame(img, d)
    horror = d["bot"] == "horror"
    style = "horror" if horror else "cartoon"
    hindi = bool(re.search(r"[ऀ-ॿ]", str(title))) and fallback_font

    def tf(sz):
        return (X._font(fallback_font, sz), fallback_font) if hindi else X._title_font(style, sz, fallback_font)
    _pf, fpath = tf(100)
    raw = re.sub(r"#\s*[0-9০-৯]*", " ", re.sub(r"\s*\|.*$", "", str(title))).strip()
    text = re.sub(r"\s{2,}", " ", X.fit_glyphs(raw, fpath)).strip()
    if len(re.sub(r"[\W_]", "", text)) < 0.7 * len(re.sub(r"[\W_]", "", X.no_tofu(raw))):
        raise RuntimeError("the title font cannot write this title")
    box, align = _zone(d, W, H, tall)
    hook_t = re.sub(r"\s{2,}", " ", X.fit_glyphs(clean_hook(hook), fpath)).strip() if hook else ""
    if hook_t and len(re.sub(r"[\W_]", "", hook_t)) < 2:
        hook_t = ""
    if hook_t and align == "split":                            # a hook needs the title right under it: no split
        box, align = _zone(dict(d, layout="top"), W, H, tall)
    bx, by, bw, bh = box
    shade_box = box
    split = align == "split"
    if split:
        bw, bh = int(W * 0.60), int(H * 0.40)
    hook_rows, hook_size, hook_h = [], 0, 0
    if hook_t:                                                 # the hook takes the top of the box, the title the rest
        probe0 = ImageDraw.Draw(img)
        room = int(bh * (0.30 if tall else 0.34))
        hsz = 0
        for n in (1, 2):
            rows_ = X._title_lines(hook_t, n) if n > 1 else [hook_t]
            sz = 130 if tall else 96
            while sz >= 26:
                fz, _q = tf(sz)
                hh_ = sum(fz.getbbox(l)[3] - fz.getbbox(l)[1] for l in rows_) + sz * 0.3 * len(rows_)
                if max(probe0.textlength(l, font=fz) for l in rows_) <= bw and hh_ <= room:
                    break
                sz -= 4
            if sz > hsz * 1.1:
                hook_rows, hsz = rows_, sz
        hook_size = hsz
        fz, _q = tf(hook_size)
        hook_h = int(sum(fz.getbbox(l)[3] - fz.getbbox(l)[1] for l in hook_rows) + hook_size * 0.3 * len(hook_rows))
        need = hook_h + int(hook_size * 0.25)
        if tall and by - need >= int(H * 0.03):                # a tall picture has room above: the title keeps its box
            shade_box = (bx, by - need, bw, bh + need)
        else:
            by, bh = by + need, bh - need
    probe = ImageDraw.Draw(img)
    best = None
    for n in ((2,) if split else (1, 2, 3)):
        lines = X._title_lines(text, n) if n > 1 else [text]
        size = 300 if tall else 220
        while size >= 36:
            f, _p = tf(size)
            hh = sum(f.getbbox(l)[3] - f.getbbox(l)[1] for l in lines) + size * 0.22 * len(lines) + (size * 0.5 if small else 0)
            if max(probe.textlength(l, font=f) for l in lines) <= bw and hh <= (bh if not split else bh * 2):
                break
            size -= 6
        if not best or size > best[1] * 1.08:
            best = (lines, size)
    lines, size = best
    hl, hl_size = "", 0
    if os.environ.get("THUMB_PLACE_BIG") != "0":
        try:                                          # (owner, 5 Dec 2026) the PLACE in the title, big and bright:
            import thumb_story as TS                  # 'কলকাতার উলুমেরিয়া' -> 'কলকাতার' on its own, larger line
            hl = TS.place_word(title)
            hl = X.fit_glyphs(hl, fpath).strip() if hl else ""
            if hl and hl in text and len(text.replace(hl, "").strip()) >= 2 and not split:
                i = text.index(hl)
                before, after = text[:i].strip(" ,:-"), text[i + len(hl):].strip(" ,:-")
                hl_best = None
                for n in (1, 2):
                    segs = []
                    if before:
                        segs += X._title_lines(before, n) if n > 1 else [before]
                    segs.append("\0" + hl)
                    if after:
                        segs += X._title_lines(after, n) if n > 1 else [after]
                    sz = 300 if tall else 220
                    while sz >= 36:
                        fa, _q = tf(sz)
                        fb, _q = tf(int(sz * 1.4))
                        ff = lambda l: fb if l.startswith("\0") else fa
                        txt = lambda l: l.lstrip("\0")
                        hh = sum(ff(l).getbbox(txt(l))[3] - ff(l).getbbox(txt(l))[1] for l in segs) + \
                            sz * 0.22 * len(segs) + (sz * 0.5 if small else 0)
                        if max(probe.textlength(txt(l), font=ff(l)) for l in segs) <= bw and hh <= bh:
                            break
                        sz -= 6
                    if not hl_best or sz > hl_best[1] * 1.08:
                        hl_best = (segs, sz)
                if hl_best and hl_best[1] >= 0.8 * size:       # the place on its own, bigger line
                    lines, size = hl_best
                    hl_size = int(size * 1.4)
                else:                                          # little height: the place bigger on the SAME line
                    row = [(x_, b_) for x_, b_ in ((before, False), (hl, True), (after, False)) if x_]
                    sz = 300 if tall else 220
                    while sz >= 36:
                        fa, _q = tf(sz)
                        fb, _q = tf(int(sz * 1.35))
                        wsum = sum(probe.textlength(x_, font=fb if b_ else fa) for x_, b_ in row) + sz * 0.25 * (len(row) - 1)
                        bbh = fb.getbbox(hl)
                        if wsum <= bw and (bbh[3] - bbh[1]) + sz * 0.22 + (sz * 0.5 if small else 0) <= bh:
                            break
                        sz -= 6
                    if sz >= 0.8 * size:
                        lines, size, hl_size = [row], sz, int(sz * 1.35)
                    # else: the same size, the place only in bright gold (below)
            elif not (hl and hl in text):
                hl = ""
        except Exception:
            hl, hl_size = "", 0
    f, _p = tf(size)
    fh = tf(hl_size)[0] if hl_size else f
    # every line = a list of (words, is_the_place) pieces; the place is drawn bigger and in bright gold
    rows = [l if isinstance(l, list) else ([(l[1:], True)] if l.startswith("\0") else [(l, False)]) for l in lines]
    if hl and not hl_size:                       # no room to make it bigger: the place in gold at the same size
        def _mark(r):
            out_ = []
            for t_, b_ in r:
                if b_ or hl not in t_:
                    out_.append((t_, b_))
                    continue
                i_ = t_.index(hl)
                for piece, bb_ in ((t_[:i_].strip(), False), (hl, True), (t_[i_ + len(hl):].strip(), False)):
                    if piece:
                        out_.append((piece, bb_))
            return out_
        rows = [_mark(r) for r in rows]
    fo = lambda big: fh if big else f
    gap = lambda: size * 0.25
    roww = lambda r: sum(probe.textlength(t_, font=fo(b_)) for t_, b_ in r) + gap() * (len(r) - 1)
    rowbb = lambda r: (min(fo(b_).getbbox(t_)[1] for t_, b_ in r), max(fo(b_).getbbox(t_)[3] for t_, b_ in r))
    main, dark, light = d["main"], d["dark"], d["light"]
    fx = d["textfx"]
    sw = max(3, size // 12)
    if fx in ("stamp_box",) or (d["layout"] == "band" and not tall) or (tall and d.get("tall_layout") == "middle"):
        pass
    else:
        img = _shade(img, shade_box if not split else (bx, by, W - 2 * bx, H - 2 * by), dark,
                     150 if horror else 70)
    hs = [rowbb(r)[1] - rowbb(r)[0] for r in rows]
    total = sum(hs) + int(size * 0.22) * (len(rows) - 1) + 2 * sw
    y = by + max(0, (bh - total - (int(size * 0.5) if small else 0)) // 2) if not split else by
    band = (d["layout"] == "band" and not tall) or (tall and d.get("tall_layout") == "middle")
    if hook_rows:                                              # the hook, right above the title
        fz, _q = tf(hook_size)
        hsw = max(3, hook_size // 9)
        yh = y - int(hook_size * 0.25) - hook_h
        for ln in hook_rows:
            bb = fz.getbbox(ln)
            tw_ = probe.textlength(ln, font=fz)
            xh = bx if align == "left" else (bx + bw - tw_ if align == "right" else (W - tw_) / 2)
            img = X._fx_line(img, (xh, yh - bb[1]), ln, fz, (255, 255, 255), light, (8, 8, 12), hsw,
                             max(2, hook_size // 18), tuple(c // 2 for c in dark), main, max(8, hook_size // 6))
            yh += (bb[3] - bb[1]) + int(hook_size * 0.3)
    if band or fx == "stamp_box":                                  # the solid block behind the words
        bw_ = max(roww(r) for r in rows) + 2 * sw + size * 0.5
        bx_ = bx if align == "left" else (bx + bw - bw_ if align == "right" else (W - bw_) / 2)
        dd = ImageDraw.Draw(img, "RGBA")
        col = main if fx == "stamp_box" else dark
        dd.rounded_rectangle([bx_, y - size * 0.18, bx_ + bw_, y + total + size * 0.12], radius=int(size * 0.18),
                             fill=col + (235 if fx == "stamp_box" else 190,))
    for k, r in enumerate(rows):
        top_, bot_ = rowbb(r)
        tw = roww(r)
        if split:
            x = bx if k == 0 else W - bx - tw
            y0 = (by if k == 0 else H - by - (bot_ - top_) - 2 * sw) + sw
        else:
            x = bx if align == "left" else (bx + bw - tw if align == "right" else (W - tw) / 2)
            y0 = y + sw
        mid = y0 + (bot_ - top_) / 2.0
        for ln, big_ in r:
            fl = fo(big_)
            bb = fl.getbbox(ln)
            ty = mid - (bb[1] + bb[3]) / 2.0
            if fx == "gradient_3d":
                args = (light, main, dark, sw, max(3, size // 16), tuple(c // 2 for c in dark), None, 0)
            elif fx == "neon_glow":
                args = ((255, 255, 255), light, main, max(2, sw // 2), 0, dark, main, max(10, size // 5))
            elif fx == "outline_hollow":
                args = (dark, dark, light, sw + 2, 0, dark, None, 0)
            elif fx == "stamp_box":
                args = (dark, dark, light, max(2, sw // 2), 0, dark, None, 0)
            elif fx == "split_color":
                c = (light, main) if k % 2 == 0 else (main, light)
                args = (c[0], c[1], dark, sw, max(3, size // 16), dark, None, 0)
            elif fx == "long_shadow":
                args = (light, light, dark, sw, max(8, size // 5), tuple(int(v * 0.5) for v in dark), None, 0)
            elif fx == "metal":
                args = ((250, 250, 250), main, dark, sw, max(3, size // 14), dark, light, max(6, size // 12))
            else:                                                  # grunge
                args = (light, main, dark, sw, max(2, size // 20), dark, None, 0)
            if big_:                                               # the place: bright gold, thick dark edge, a glow
                hs_ = fl.size
                args = ((255, 248, 190), (255, 196, 30), (20, 14, 6), max(5, hs_ // 9), max(3, hs_ // 14),
                        (40, 28, 8), (255, 200, 60), max(12, hs_ // 5))
            img = X._fx_line(img, (x, ty), ln, fl, *args)
            if fx == "grunge" and not big_:                        # scratches through the letters
                import numpy as np
                m = Image.new("L", img.size, 0)
                ImageDraw.Draw(m).text((x, ty), ln, font=fl, fill=255)
                noise = (np.random.default_rng(d["n"] + k).random((img.size[1], img.size[0])) > 0.86).astype("uint8") * 255
                mm = Image.fromarray(np.minimum(np.asarray(m), noise)).filter(ImageFilter.GaussianBlur(0.6))
                img = Image.composite(Image.new("RGB", img.size, dark), img, mm)
            x += probe.textlength(ln, font=fl) + gap()
        y = y0 + (bot_ - top_) + sw + int(size * 0.22)
    if small:                                                  # the little line (part / true story) on a pill
        sf, _p2 = tf(max(26, int(size * 0.33)))
        st = X.fit_glyphs(small, _p2)
        tw = probe.textlength(st, font=sf)
        x = bx if align == "left" and not tall else ((bx + bw - tw) if align == "right" and not tall else (W - tw) / 2)
        sb = sf.getbbox(st)
        pad = int(sf.size * 0.35)
        yy = min(H - (sb[3] - sb[1]) - 3 * pad, y + pad // 2)
        dd = ImageDraw.Draw(img)
        dd.rounded_rectangle([x - pad, yy, x + tw + pad, yy + (sb[3] - sb[1]) + 2 * pad], radius=pad, fill=main)
        dd.text((x, yy + pad - sb[1]), st, font=sf, fill=dark)
    if horror and os.environ.get("HORROR_BADGE") != "0":      # (owner, 11 Dec 2026) the genre in one glance
        try:
            img = genre_badge(img, shade_box, tall, os.environ.get("HORROR_BADGE_TEXT") or "ভূতের গল্প", fpath)
        except Exception:
            pass
    img.save(out, quality=95)
    return out
