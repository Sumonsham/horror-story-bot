"""PAINTED STORY BACKGROUNDS for the tvtoon cartoon (owner, 26 Nov 2026: "the 2.5D video animation I made for the
horror bot - use it for the cartoon story bot's video animation, logically").

The owner's 2.5D package (cartoon25d.py / HYBRID_25D_BG) puts an illustrated, story-matched background behind the
LIVE tvtoon characters: the characters stay our own rigged, acting, lip-synced puppets (never a still picture moved
by the camera), and only the set behind them is a painting of the story's own place. This module is the shared,
bot-independent part of that:

  * prompt(...)      - one picture request for an EMPTY set of this scene: the story's place, the time of day, the
                       weather, its objects; eye-level, wide, the ground across the lower part (where the feet
                       stand), and NOBODY in it (the people are the animated characters). Two looks: "kids" (a
                       bright, friendly picture-book cartoon - the cartoon bot) and "horror" (the owner's dark 2.5D
                       horror style - the horror bot);
  * strip(img)       - the painting as the wide world strip the scene camera moves over WITHOUT stretching it (the
                       old way squeezed a 16:9 picture to 2.7:1): scaled to the height, the missing width added as a
                       soft mirrored continuation at both ends;
  * ground_colour()  - the colour of the painting's ground, for the strip below it (a dark band looked wrong in a
                       bright children's picture);
  * usable(img)      - a quick technical check of a painting (not empty / black / washed out / one flat colour);
  * key(...)         - the same place in one story gets the SAME painting (continuity), a new place a new one.

Nothing here calls a picture service: the bot's own main.py does that with its own account (one key per bot)."""
import hashlib
import re

import numpy as np

# (owner, 14 Dec 2026: "parle background hatey aka banan") a HAND-PAINTED look: visible brush strokes and paper,
# like a traditional animated film's painted background (TVTOON_HANDPAINT=0 = the earlier picture-book style)
_FLAT_TV = __import__("os").environ.get("TVTOON_FLAT_TV", "1") != "0"
FLAT_KIDS = ("2D vector cartoon background for an Indian Bengali TV animation series, clean flat colour shapes with "
             "soft simple gradients, simple shading, crisp clean edges, uncluttered, clear readable shapes, colourful "
             "but natural, open flat ground in the middle, family friendly, no text, no letters, no watermark")
FLAT_HORROR = ("2D vector cartoon background for a Bengali horror TV animation series, clean flat colour shapes with "
               "soft gradients, deep moonlit blue night palette, dark silhouetted trees, one warm lamp light where the "
               "place has a lamp, simple shading, crisp edges, uncluttered, eerie but readable, open flat ground in the "
               "middle, no text, no letters, no watermark")
KIDS_STYLE = (("hand-painted animation background art, traditional gouache and watercolour on paper with visible soft "
               "brush strokes and paper grain, painted by a background artist for a modern 2D animated feature film, "
               "Indian Bengali setting, VIVID SATURATED colours (deep greens, bright blue sky, warm earth, colourful "
               "flowers), crisp clear details, rich natural light and soft shadows, layered depth, NO haze, NO mist, "
               "not pale, flat ground, family friendly, no text, no letters, no watermark")
              if __import__("os").environ.get("TVTOON_HANDPAINT", "1") != "0" else
              ("bright cheerful children's picture-book cartoon background painting, Indian Bengali setting, soft "
               "clean outlines, warm friendly colours, gentle sunlight, simple readable shapes, flat ground, "
               "family friendly, no text, no letters, no watermark"))
HORROR_STYLE = (("hand-painted Bengali horror cartoon background art, gouache on paper with visible brush strokes, "
                 "detailed rural Bengal setting, painted depth, cold blue night shadows with warm lamp light, readable "
                 "(not pitch dark), eerie but not gory, no text, no letters, no watermark")
                if __import__("os").environ.get("TVTOON_HANDPAINT", "1") != "0" else
                ("2.5D dark Bengali horror cartoon background illustration, crisp ink outlines, painted depth, cold "
                 "blue shadows with warm lamp light, eerie but not gory, no text, no letters, no watermark"))
if _FLAT_TV:                       # (owner's SSOFTOONS-style reference: flat vector TV backgrounds, not gouache)
    KIDS_STYLE, HORROR_STYLE = FLAT_KIDS, FLAT_HORROR
# (owner, 14 Dec 2026 23:50: "background hatey aka sketch2d hobe. Mone jeno hoi na pichune image background
# bosiyeche") a HAND-DRAWN 2D background: the artist's ink outlines and flat colour washes, drawn like the characters
# (the painting is also given the characters' own ink line by `sketchify`). TVTOON_SKETCH=0 = the flat TV prompt.
SKETCH = __import__("os").environ.get("TVTOON_SKETCH", "1") != "0"
SKETCH_KIDS = ("hand-drawn 2D animation background layout for a Bengali TV cartoon, drawn by a background artist: "
               "clear dark ink outlines drawn by hand on every shape, flat colour washes inside the lines with simple "
               "hand-coloured shading, a little visible pencil texture, cheerful natural colours, uncluttered, open "
               "flat ground in the middle, family friendly, no text, no letters, no watermark")
SKETCH_HORROR = ("hand-drawn 2D animation background layout for a Bengali horror TV cartoon, drawn by a background "
                 "artist: clear dark ink outlines drawn by hand on every shape, flat colour washes inside the lines, "
                 "moonlit blue night palette, dark trees, one warm lamp light where the place has a lamp, a little "
                 "visible pencil texture, eerie but readable, uncluttered, open flat ground in the middle, no text, no "
                 "letters, no watermark")
if SKETCH:
    KIDS_STYLE, HORROR_STYLE = SKETCH_KIDS, SKETCH_HORROR

_DAY = [(8, "early morning, soft golden light"), (12, "bright morning sunlight"), (15, "sunny midday"),
        (17.5, "warm late afternoon light"), (19, "orange sunset sky"), (20.5, "blue evening dusk with lit lamps"),
        (24, "night, moonlight, lamps glowing")]   # (the period up to that hour)
_WEATHER = [(("rain", "বৃষ্টি", "বর্ষা", "बारिश", "storm", "ঝড়"), "rainy weather, wet ground, grey clouds"),
            (("fog", "mist", "কুয়াশা", "धुंध"), "light morning mist"),
            (("winter", "শীত", "सर्दी"), "winter, soft haze"),
            (("festival", "puja", "পুজো", "মেলা", "उत्सव", "मेला"), "festival decorations, paper lanterns, flags")]
INDOOR = ("ghar", "train_inside", "bus_inside", "tram_inside", "car_inside")


def time_words(hour):
    try:
        h = float(hour)
    except (TypeError, ValueError):
        return "daylight"
    h = h % 24
    if h < 5:
        return "night, moonlight, lamps glowing"
    for until, words in _DAY:
        if h < until:
            return words
    return "night"


def weather_words(text):
    t = str(text or "").lower()
    return ", ".join(w for keys, w in _WEATHER if any(k in t for k in keys))


PEOPLE = re.compile(r"\b(?:king|queen|prince|princess|minister|ministers|courtier|courtiers|people|person|persons|"
                    r"man|men|woman|women|boy|boys|girl|girls|child|children|kids|crowd|villagers?|guards?|soldiers?|"
                    r"family|friends?|he|she|they|sitting|standing|walking|playing|talking|"
                    r"dancing|working|selling|buying|shopkeepers?|vendors?|farmers?|students?|teachers?|"
                    r"animals?|dog|cat|cow|goat|bird|birds|monkey|elephant|tiger|lion)\b", re.I)


def scrub_people(text):
    """'royal court with king on throne and ministers sitting around' -> 'royal court'; the people of a scene are
    our animated characters, a painted person would stand still in the picture"""
    text = re.sub(r"(?:\b[\w]+\s+and\s+)?\b[\w]+['’]s\b", "", str(text or ""))     # "Tatai and Pupu's bedroom"
    pieces = re.split(r",|;|\bwith\b|\bwhere\b|\bwhile\b|\band\b|\bas\b", text, flags=re.I)
    keep = [p.strip() for p in pieces if p.strip() and not PEOPLE.search(p)]
    out = ", ".join(keep) if keep else re.sub(PEOPLE, "", str(text or ""))
    return re.sub(r"\s{2,}", " ", out).strip(" ,.")


def prompt(place, setting="", props=(), hour=12.0, look="kids", location="", room="", extra=""):
    """the request for an EMPTY painted set (no people) of one scene"""
    style = KIDS_STYLE if look == "kids" else HORROR_STYLE
    inside = location in INDOOR
    where = scrub_people(str(place or "").strip().rstrip("."))
    setting = scrub_people(setting)
    if room and inside:
        where = f"{where} (inside: a {room})" if where else f"inside a {room}"
    objs = ", ".join(str(p) for p in (props or []) if str(p).strip())[:220]
    sky = location == "sky"
    frame = ("a vast open sky high above the earth, seen among the clouds at eye level, a soft sea of fluffy clouds "
             "across the whole bottom third, NO ground, no road, no grass, no buildings standing on the ground" if sky else
             "interior seen straight on at eye level, the back wall facing us (no side walls in perspective), a flat "
             "floor that begins at two thirds of the height and fills the whole bottom third, the middle of the floor "
             "empty and clear, furniture and the door only along the back wall"
             if inside else "wide panoramic landscape at eye level, flat open ground or path filling the whole bottom "
                            "third, the middle of the ground empty and clear")
    parts = [f"EMPTY SET, no people, no persons, no children, no animals, no faces, no figures: {where}",
             str(setting or "").strip()[:200], f"objects: {objs}" if objs else "", time_words(hour),
             weather_words(f"{place} {setting} {extra}"), frame, f"Style: {style}"]
    return ". ".join(p for p in parts if p)[:1400]


_STOP = {"the", "a", "an", "of", "in", "on", "at", "under", "near", "to", "by", "from", "edge", "grand", "big", "small",
         "old", "new", "dark", "bright", "sunny", "night", "evening", "morning", "dusk", "dawn", "busy", "clean",
         "spotless", "modest", "filled", "light", "lit", "lighting", "up", "fading", "clear", "shady", "lined", "room"}


def words(place):
    return {w for w in re.findall(r"[a-z]{3,}|[ঀ-৿]{2,}|[ऀ-ॿ]{2,}", scrub_people(place).lower()) if w not in _STOP}


def same_place(a, b):
    """two place texts of one story that name the same set ('royal court' / 'grand royal court room')"""
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return False
    small, big = sorted((wa, wb), key=len)
    return small <= big or len(wa & wb) / len(wa | wb) >= 0.5


def key(place, location="", room="", hour=12.0, story=""):
    """one painting per distinct place (and time of day) of one story"""
    p = re.sub(r"[^\wঀ-৿ऀ-ॿ]+|[।॥]", " ", str(place or "").lower()).strip()
    tod = "night" if (float(hour or 12) % 24) >= 19.5 or (float(hour or 12) % 24) < 5 else \
        "dusk" if (float(hour or 12) % 24) >= 17.5 else "day"
    return hashlib.sha1(f"{story}|{location}|{room}|{p[:80]}|{tod}".encode()).hexdigest()[:12]


def usable(img):
    """a painting worth using (a PIL image): not tiny, not black / white / one flat colour"""
    try:
        a = np.asarray(img.convert("RGB").resize((96, 54)), dtype=np.float32)
    except Exception:
        return False, "not a picture"
    if img.size[0] < 256 or img.size[1] < 144:
        return False, "too small"
    m, s = float(a.mean()), float(a.std())
    if m < 18:
        return False, "almost black"
    if m > 245:
        return False, "almost white"
    if s < 12:
        return False, "one flat colour"
    return True, "ok"


def vivid(img, horror=False):
    """(owner, 14 Dec 2026: "background ta eto sada keno? kichu dekha jai na ... ektu colorful korun") a pale, milky
    painting is cleared: the haze taken off (each channel's own dark level pulled down), local contrast (CLAHE on the
    lightness) and stronger colour. Horror sets only get the local contrast. TVTOON_VIVID=0 = the painting as made."""
    import os as _os
    if _os.environ.get("TVTOON_VIVID", "1") == "0":
        return img
    try:
        import cv2
        a = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2BGR).astype(np.float32)
        if not horror:
            lo = np.percentile(a.reshape(-1, 3), 1.5, axis=0)              # the haze: every colour lifted by it
            a = np.clip((a - lo * 0.85) / (255.0 - lo * 0.85) * 255.0, 0, 255)
        lab = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_BGR2LAB)
        lab[..., 0] = cv2.createCLAHE(clipLimit=1.8 if not horror else 1.4, tileGridSize=(8, 8)).apply(lab[..., 0])
        b = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        if not horror:
            hsv = cv2.cvtColor(b, cv2.COLOR_BGR2HSV).astype(np.float32)
            hsv[..., 1] = np.clip(hsv[..., 1] * 1.35 + 8, 0, 255)
            b = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        from PIL import Image
        return Image.fromarray(cv2.cvtColor(b, cv2.COLOR_BGR2RGB))
    except Exception:
        return img


CRISP_DAY = __import__("os").environ.get("TVTOON_CRISP_DAY", "1") != "0"

# (owner, 15 Dec 2026 10:10: "bagan, jomir majh khan theke gari peruchhe ... gari jaoar jonno rasta thakbe, gram hole
# gramer rasta, sohor hole sohorer rasta, manusher rastai hete chole jachhe") a scene with a vehicle or people walking
# along / coming from far gets a ROAD painted across the picture where they move
_VEH_W = (r"গাড়ি|গাড়ী|গাড়ি|ট্যাক্সি|ট্যাক্সি|বাস|রিকশা|রিক্সা|টোটো|অটো|সাইকেল|বাইক|মোটর|জিপ|ভ্যান|লরি|ট্রাক|"
          r"\bcar\b|taxi|bus\b|rickshaw|toto|auto\b|bicycle|cycle\b|bike|motor|jeep|van\b|lorry|truck|"
          r"गाड़ी|कार|बस|रिक्शा|ऑटो|साइकिल")
_ROAD_W = r"রাস্তা|রাস্তায়|পথ|পথে|সড়ক|সড়ক|মেঠো|গলি|road|street|path|lane|highway|सड़क|रास्ता|गली"
_FAR_W = r"দূর থেকে|দূরে|দূরের|এগিয়ে আস|হেঁটে আস|হেঁটে চল|হেঁটে যাচ্ছ|from afar|from a distance|in the distance|walking along|came walking|दूर से|चलते हुए"
_CITY_W = r"শহর|কলকাতা|বাজার|মোড়|স্টেশন|city|town|market|kolkata|station|शहर|बाज़ार|बाजार"


def road_clause(text, place=""):
    """the sentence a set prompt gets when the scene's people drive / ride / walk along or come from far ('' = none)"""
    import re as _re
    if __import__("os").environ.get("TVTOON_ROAD", "1") == "0":
        return ""
    t = f"{text} {place}".lower()
    try:                                                # (15 Dec 2026) our own vector set piece stands there
        from tvtoon import setpieces as _SP
        c_ = _SP.paint_clause(text, place)
        if c_:
            return c_
    except Exception:
        pass
    if not (_re.search(_VEH_W, t) or _re.search(_ROAD_W, t) or _re.search(_FAR_W, t) or
            _re.search(r"হাঁট|হেঁটে|হাঁটছ|walk|चल", t)):
        return ""
    if _re.search(r"ঘর|ঘরে|ঘরের|room|inside|indoor|হল ঘর|মন্দিরের ভেতর|ভিতরে|ভেতরে|कमरे", t) and not _re.search(_VEH_W, t):
        return ""
    # (owner, 15 Dec 2026: "pukurer paas diye hete haoa sob alada alada hobe") the path that fits the words
    if _re.search(r"পুকুর|দিঘি|দীঘি|ঘাট|নদীর ধার|খালের ধার|pond|lake|river bank|riverside|ghat|तालाब|नदी", t) and \
            not _re.search(_VEH_W, t):
        return (" A narrow earthen FOOTPATH runs along the bank of the pond / water right across the lower part of the "
                "picture (grass and a few banana plants on the bank, the water beside it), so people walk ON the path "
                "beside the water.")
    if _re.search(r"আল |আলের|আল ধরে|খেতের|ক্ষেতের|ধানখেত|ধানক্ষেত|মাঠের মাঝ|field ridge|paddy|rice field|fields|मेड़|खेत", t) \
            and not _re.search(_VEH_W, t):
        return (" A raised earthen RIDGE PATH (aal) between the paddy fields runs across the lower part of the picture "
                "into the distance, the green paddy on both sides, so people walk ON the ridge between the fields.")
    if _re.search(_CITY_W, t):
        return (" A clear CITY ROAD runs right across the lower part of the picture from the left edge to the right "
                "edge (asphalt, a footpath, kerb, shops and lamp posts along it) and leads away into the distance, "
                "so vehicles and people move ON the road.")
    return (" A clear VILLAGE ROAD (a dry mud / brick path wide enough for a car or rickshaw) runs right across the "
            "lower part of the picture from the left edge to the right edge and winds away into the distance between "
            "the fields, trees and ponds, so vehicles and people move ON the road - never through a field or a garden.")


def sketchify(img):
    """(owner, 14 Dec 2026: the background must look hand-drawn like the characters, not a picture pasted behind them)
    the painting's colours are flattened into washes and it gets an ink line of its own: the outlines of its shapes
    in a deep shade of their own colour, about as thick as the characters' lines (TVTOON_SKETCH=0 = as painted)"""
    if not SKETCH:
        return img
    try:
        import cv2
        from PIL import Image
        a = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2BGR)
        H, W = a.shape[:2]
        day = float(cv2.cvtColor(a, cv2.COLOR_BGR2HSV)[..., 2].mean()) >= 105
        if day and CRISP_DAY:
            # (owner, 15 Dec 2026 10:10: "diner belai jhapsa keno ... aro prominent, high quality") by day the
            # painting stays SHARP: no colour flattening (it blurred the details), an unsharp mask for crisp edges and
            # local contrast, then only a light ink line
            soft = cv2.GaussianBlur(a, (0, 0), 1.4)
            flat = cv2.addWeighted(a, 1.9, soft, -0.9, 0)
            lab_ = cv2.cvtColor(flat, cv2.COLOR_BGR2LAB)
            lab_[..., 0] = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8)).apply(lab_[..., 0])
            flat = cv2.cvtColor(lab_, cv2.COLOR_LAB2BGR)
        else:
            flat = cv2.bilateralFilter(a, 7, 30, 7)          # night: one gentle wash (edges kept)
            q = 24                                           # a few soft colour steps, like hand colouring
            flat = (np.round(flat.astype(np.float32) / q) * q * 0.25 + flat.astype(np.float32) * 0.75).clip(0, 255).astype(np.uint8)
        g = cv2.cvtColor(cv2.GaussianBlur(a, (0, 0), 1.2), cv2.COLOR_BGR2GRAY)
        ed = cv2.Canny(g, 45, 110)
        n, lab, st, _c = cv2.connectedComponentsWithStats(ed, connectivity=8)
        keep = np.zeros(n, bool)
        keep[1:] = st[1:, cv2.CC_STAT_AREA] >= max(18, int(H * W / 90000))   # no speckle, only real outlines
        ed = (keep[lab] * 255).astype(np.uint8)
        k = max(1, int(round(H / 700.0)))
        ed = cv2.dilate(ed, np.ones((k, k), np.uint8))
        line = cv2.GaussianBlur(ed.astype(np.float32) / 255.0, (0, 0), 0.6)[..., None] * (0.45 if day and CRISP_DAY else 0.7)
        ink = (flat.astype(np.float32) * 0.32)                # a deep shade of the place's own colour, not black
        out = flat.astype(np.float32) * (1 - line) + ink * line
        rng = np.random.RandomState(3)                       # a faint paper / pencil grain
        grain = cv2.GaussianBlur(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (0, 0), 0.8)
        out += cv2.resize(grain, (W, H))[..., None] * (1.2 if day and CRISP_DAY else 2.5)
        return Image.fromarray(cv2.cvtColor(out.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB))
    except Exception:
        return img


def silhouettes(img):
    """dark person-shaped figures painted into a BRIGHT set (a backlit 'subject' - the 14 Dec 7 AM cartoon had a big
    black figure standing in its temple painting; YuNet cannot see a face that is not drawn). 0 for a night picture."""
    try:
        import cv2
        im_ = img.convert("RGB")
        a = np.asarray(im_.resize((448, max(64, int(448 * im_.height / im_.width)))))
        v = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)[..., 2]
        if float(v.mean()) < 95:
            return 0
        dark = (v < min(72.0, 0.42 * float(v.mean()))).astype(np.uint8)
        dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(dark, 8)
        H, W = dark.shape
        found = 0
        for i in range(1, n):
            x, y, w, h, area = st[i]
            if area < 0.012 * H * W or h < 0.3 * H or not (1.3 <= h / max(1, w) <= 6.0):
                continue
            fill_ = area / float(w * h)
            if fill_ < 0.45 or fill_ > 0.86:               # a door / window / shadowed doorway is a full rectangle
                continue
            blob = lab[y:y + h, x:x + w] == i
            top_w = blob[:max(1, h // 5)].sum(1).mean()
            mid_w = blob[int(h * 0.45):int(h * 0.65)].sum(1).mean()
            if top_w > 0.95 * mid_w:                        # a figure: the head is narrower than the body
                continue
            if (x <= 1 or x + w >= W - 1) and area < 0.05 * H * W:          # a thin frame-edge trunk is not a figure
                continue
            found += 1
        return found
    except Exception:
        return 0


def people(img):
    """how many PAINTED faces a set painting has (owner, 14 Dec 2026: "background er modhye boro cartoon er chaya" -
    a painted figure stood behind our animated characters). YuNet faces (act25d's cached model); the body detector
    was not used - it 'found' a person in an empty court hall. 0 when the detector is not available."""
    try:
        import act25d as A
        bgr = np.ascontiguousarray(np.asarray(img.convert("RGB"))[..., ::-1])
        return len([f for f in A._yunet(bgr) if f[14] >= 0.75 and f[2] >= 0.025 * bgr.shape[1]]) + silhouettes(img)
    except Exception:
        return silhouettes(img)


def set_cinema(note):
    """a cinema-school note made fit for an EMPTY set: sentences about a subject / person / silhouette / face are
    dropped (a 'backlit subject' note painted a big dark figure into the place)"""
    import re as _re
    keep = [x for x in _re.split(r"(?<=[.;])\s+", note or "")
            if not _re.search(r"subject|person|people|figure|silhouette|character|actor|face|profile|portrait|"
                              r"protagonist|hero|eyes|skin", x, _re.I)]
    return " ".join(keep).strip()


NO_PEOPLE = ("ABSOLUTELY EMPTY PLACE: there is NOBODY in this picture - no person, no figure, no silhouette, no "
             "face, no statue of a person, no shadow of a person, no animal. ")


def strip_nearest(img, out_w, out_h, shift=0):
    """strip() for a data map (the sway map): the same placement, nearest-neighbour, no softening"""
    from PIL import Image
    img = img.convert("RGB")
    w, h = img.size
    sc = out_h / float(h)
    nw = max(1, int(round(w * sc)))
    base = img.resize((nw, out_h), Image.NEAREST)
    shift = int(round(shift))
    if nw >= out_w and 0 <= (nw - out_w) // 2 - shift <= nw - out_w:
        x0 = (nw - out_w) // 2 - shift
        return base.crop((x0, 0, x0 + out_w, out_h))
    canvas = Image.new("RGB", (out_w, out_h))
    x0 = (out_w - nw) // 2 + shift
    canvas.paste(base, (x0, 0))
    mir = base.transpose(Image.FLIP_LEFT_RIGHT)
    x = x0
    while x > 0:
        x -= nw
        canvas.paste(mir if ((x0 - x) // nw) % 2 else base, (x, 0))
    x = x0 + nw
    k = 1
    while x < out_w:
        canvas.paste(mir if k % 2 else base, (x, 0))
        x += nw
        k += 1
    return canvas


def strip(img, out_w, out_h, shift=0):
    """the painting as a world strip of out_w x out_h WITHOUT distortion (a PIL RGB image); shift = slide the
    painting this many px to the right (its mirrored continuation fills what opens up)"""
    from PIL import Image, ImageFilter
    img = img.convert("RGB")
    w, h = img.size
    sc = out_h / float(h)
    nw = max(1, int(round(w * sc)))
    base = img.resize((nw, out_h), Image.LANCZOS)
    shift = int(round(shift))
    if nw >= out_w and 0 <= (nw - out_w) // 2 - shift <= nw - out_w:   # wide enough: the middle of it
        x0 = (nw - out_w) // 2 - shift
        return base.crop((x0, 0, x0 + out_w, out_h))
    canvas = Image.new("RGB", (out_w, out_h))
    x0 = (out_w - nw) // 2 + shift
    canvas.paste(base, (x0, 0))
    mir = base.transpose(Image.FLIP_LEFT_RIGHT)
    soft = mir.filter(ImageFilter.GaussianBlur(3))      # the continuation a little softer: it reads as 'further away'
    x = x0
    while x > 0:                                         # mirrored copies outwards: the edges always meet seamlessly
        x -= nw
        canvas.paste(soft if ((x0 - x) // nw) % 2 else base, (x, 0))
    x = x0 + nw
    k = 1
    while x < out_w:
        canvas.paste(soft if k % 2 else base, (x, 0))
        x += nw
        k += 1
    return canvas


def ground_colour(img):
    """the mean colour of the painting's lowest band (0..1 floats)"""
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    band = a[int(a.shape[0] * 0.92):, :, :]
    c = band.reshape(-1, 3).mean(axis=0) / 255.0 if band.size else np.array([0.07, 0.07, 0.09])
    return float(c[0]), float(c[1]), float(c[2])


# ------------------------------------------------------------------------------------- where the feet stand
FLOOR_ASK = ("This is an empty background painting for a 2D cartoon. People will be drawn standing on its floor / "
             "ground. Give, as fractions of the image HEIGHT (0 = top edge, 1 = bottom edge): floor_top = where the "
             "walkable floor or ground begins (where it meets the back wall, the buildings or the horizon), and feet = "
             "the line in the FRONT part of that floor where standing people's feet should touch so that they look "
             "firmly grounded (not on a wall, not on furniture, not in the sky). has_floor = false when there is no "
             "floor or ground at all (sky, clouds). stand = the stretches ACROSS the picture (fractions of the image WIDTH, "
             "0 = left edge, 1 = right edge) where, exactly on that feet line, the floor / ground is OPEN so a person "
             "can stand there: not on a boat, in water, on a table, desk, counter, bed, wall, rubble, steps' edge or "
             "any object. Answer ONLY JSON: {\"floor_top\": x, \"feet\": y, \"has_floor\": true, "
             "\"stand\": [[from, to], ...]}")


def floor_guess(img):
    """(2 Dec 2026, owner: "Gopal paa matite thakche na, haoa te vasche") the floor line of a painting, measured:
    the lowest band of the picture is its floor; going up from it, the first clear, lasting change of colour is
    where the floor ends (the foot of the wall / the horizon). The feet stand a little into the floor from there.
    Returns (feet fraction, floor_top fraction or None)."""
    try:
        import cv2
        a = np.asarray(img.convert("RGB").resize((192, 108)), dtype=np.uint8)
        lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB).astype(np.float32)
    except Exception:
        return 0.80, None
    rows = lab.mean(axis=1)                                    # one mean colour per row
    n = rows.shape[0]
    ref = rows[int(n * 0.90):].mean(axis=0)
    dist = np.linalg.norm(rows - ref, axis=1)
    base = float(np.std(dist[int(n * 0.90):])) if n else 0.0
    thr = max(16.0, 3.0 * base)
    top = None
    for y in range(int(n * 0.90), int(n * 0.40), -1):        # upward from the bottom band
        if all(dist[y - k] > thr for k in range(3)):
            top = (y + 1) / float(n)
            break
    if top is None:
        return 0.80, None
    return float(min(0.92, max(0.72, top + 0.45 * (1.0 - top)))), top


def _clean_zones(z):
    out = []
    for it in (z or []):
        try:
            a, b = sorted((float(it[0]), float(it[1])))
        except Exception:
            continue
        a, b = max(0.0, a), min(1.0, b)
        if b - a >= 0.04:
            out.append((a, b))
    return sorted(out)


def stand_zones(path):
    """(owner, 15 Dec 2026: "character er paa gulo sothik jaigai thakche na") the open-floor stretches of a painting
    on its feet line (fractions of its width) as the art director read them, or None"""
    import json
    import os
    try:
        c = str(path) + ".floor.json"
        if os.path.exists(c):
            return _clean_zones(json.load(open(c)).get("stand")) or None
    except Exception:
        pass
    return None


def stand_shift(zones, cast_x, nw, k=0.72, cx0=1600.0, max_k=0.35):
    """how far (painting px, + = right) to slide the painting so the people stand on open floor. cast_x: the people's
    world x; a painting point under world x sits at fraction 0.5 + (k * (x - cx0) - shift) / nw."""
    if not zones or not cast_x or nw <= 0:
        return 0.0
    lo, hi = min(cast_x), max(cast_x)
    f_lo, f_hi = 0.5 + k * (lo - cx0) / nw, 0.5 + k * (hi - cx0) / nw
    m = 0.03
    for a, b in zones:                                  # already on open floor: leave it
        if a + m <= f_lo and f_hi <= b - m:
            return 0.0
    need = f_hi - f_lo + 2 * m
    fc = (f_lo + f_hi) / 2
    best = None
    for a, b in zones:
        if b - a < need * 0.8:
            continue
        tgt = min(max(fc, a + need / 2), b - need / 2) if b - a >= need else (a + b) / 2
        d = fc - tgt
        if best is None or abs(d) < abs(best):
            best = d
    if best is None:
        a, b = max(zones, key=lambda z: z[1] - z[0])
        best = fc - (a + b) / 2
    best = max(-max_k, min(max_k, best))
    return best * nw


def floor_line(img, path=None, log=print):
    """the feet line of a painting (fraction of its height): the Gemini art director's reading of the painting when
    a key is there (cached next to the picture), else / if it disagrees wildly, the measured guess. TVTOON_FLOOR=0
    keeps the old fixed 80 %."""
    import json
    import os
    if os.environ.get("TVTOON_FLOOR") == "0":
        return 0.80
    cache = (str(path) + ".floor.json") if path else None
    if cache and os.path.exists(cache):
        try:
            return float(json.load(open(cache))["feet"])
        except Exception:
            pass
    guess, top = floor_guess(img)
    feet = guess
    stand = None
    key = os.environ.get("GEMINI_API_KEY")
    if key and os.environ.get("MOCK") != "1" and os.environ.get("TVTOON_FLOOR_AI") != "0":
        try:
            import base64
            import io
            import requests
            buf = io.BytesIO()
            img.convert("RGB").resize((768, int(768 * img.size[1] / max(1, img.size[0])))).save(buf, "JPEG", quality=85)
            body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg",
                                                             "data": base64.b64encode(buf.getvalue()).decode()}},
                                            {"text": FLOOR_ASK}]}],
                    "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}
            from tvtoon import gkeys as _GK
            for key, m in [(k_, m_) for k_ in (_GK.keys() or [key]) for m_ in ("gemini-flash-lite-latest", "gemini-flash-latest")]:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  headers={"x-goog-api-key": key}, json=body, timeout=60)
                if r.status_code != 200:
                    continue
                js = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                f = float(js.get("feet"))
                if js.get("has_floor", True) and 0.6 <= f <= 0.97:
                    feet = f
                    log(f"    floor line (AI): {f:.2f} (measured {guess:.2f})")
                    stand = _clean_zones(js.get("stand"))
                    if stand:
                        log("    open floor (AI): " + ", ".join(f"{a:.2f}-{b:.2f}" for a, b in stand))
                break
        except Exception:
            pass
    if cache:
        try:
            json.dump({"feet": feet, "measured": guess, "floor_top": top, "stand": stand}, open(cache, "w"))
        except Exception:
            pass
    return feet
