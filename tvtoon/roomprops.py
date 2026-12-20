"""The things IN a room that the story names (owner, 19 Dec 2026: "golper sathe ekhono all scene ase ni horror e").

The 19 Dec 8 PM horror happened in an old bungalow: the narration spoke of the table's dust, the curtains' corners,
the fireplace, a big iron gate - and the video showed a plain grey wall behind the boy for minutes. A room is a 4400
px wide wall; a medium / close shot sees ~1000 px of it, so a few pieces of furniture far apart leave most shots blank.

`plan(text, kind, old, abandoned, holes)` reads the scene's own words (place + its lines) and returns the things to
draw along the wall: first EVERYTHING the words name (fireplace, table, chair, curtains, almirah, clock, portrait,
mirror, bookshelf, candle, chandelier, bed, trunk, cobwebs, broken window ...), then quiet fillers of that kind of
room (old pictures, a wall shelf, a wall lamp, damp patches) so that every stretch of wall has something on it.
`draw(ctx, items, wall)` paints them in the room's static layer (world coordinates: the floor line is y = 860).
TVTOON_ROOM_WORDS=0 = the rooms as before.
"""
import math
import os
import random
import re

import cairo

from tvtoon import geom as G
from tvtoon.world import _fill, _stroke

FLOOR = 860

# (thing, words) - Bengali, English, Hindi
WORDS = [
    ("fireplace", r"ফায়ারপ্লেস|ফায়ার প্লেস|চুল্লি|fireplace|hearth|अंगीठी"),
    ("table", r"টেবিল|table|मेज़|मेज"),
    ("chair", r"চেয়ার|কেদারা|আরামকেদারা|chair|कुर्सी"),
    ("curtain", r"পর্দা|curtain|drape|पर्दा"),
    ("almirah", r"আলমারি|almirah|wardrobe|cupboard|अलमारी"),
    ("clock", r"ঘড়ি|দেওয়াল ঘড়ি|clock|घड़ी"),
    ("portrait", r"ছবি|প্রতিকৃতি|পোর্ট্রেট|portrait|painting|photo|तस्वीर"),
    ("mirror", r"আয়না|আরশি|mirror|आईना|शीशा"),
    ("bookshelf", r"বই|বইয়ের তাক|খাতা|ফাইল|book|ledger|file|register|किताब"),
    ("candle", r"মোমবাতি|মোম|candle|मोमबत्ती"),
    ("lantern", r"হ্যারিকেন|লণ্ঠন|লন্ঠন|lantern|lamp|প্রদীপ|लालटेन"),
    ("chandelier", r"ঝাড়বাতি|chandelier|झूमर"),
    ("bed", r"খাট|বিছানা|bed|पलंग|बिस्तर"),
    ("trunk", r"ট্রাঙ্ক|বাক্স|সিন্দুক|trunk|chest|box|संदूक"),
    ("cobweb", r"মাকড়সা|ঝুল|জাল|cobweb|spider|मकड़ी|जाला"),
    ("piano", r"পিয়ানো|piano"),
    ("telephone", r"টেলিফোন|ফোন|telephone|landline"),
    ("rack", r"হ্যাঙ্গার|আলনা|coat|hanger|rack"),
    ("stair", r"সিঁড়ি|staircase|stairs|सीढ़ी"),
]
OLD_RX = re.compile(r"পুরনো|পুরোনো|পরিত্যক্ত|ভাঙা|জীর্ণ|ধুলো|ধুলোয়|বাংলো|জমিদার|রাজবাড়ি|ব্রিটিশ|১৯\d\d|old|abandoned|"
                    r"ruin|dust|dusty|derelict|colonial|bungalow|mansion|19\d\d|पुराना|खंडहर", re.I)
ABANDON_RX = re.compile(r"পরিত্যক্ত|ভাঙা|জীর্ণ|ধুলো|ফাঁকা|abandoned|derelict|ruin|dust|empty|deserted|खंडहर|वीरान", re.I)

# fillers per room kind (never the things above twice)
FILL = {"hall": ["portrait", "wall_lamp", "portrait", "shelf", "clock", "chair"],
        "bedroom": ["calendar", "shelf", "picture", "rack", "wall_lamp"],
        "kitchen": ["shelf", "calendar"], "office": ["bookshelf", "calendar", "clock", "picture"],
        "hospital": ["picture", "clock"], "corridor": ["wall_lamp", "picture", "wall_lamp"],
        "flat": ["picture", "shelf", "clock"], "classroom": ["picture", "clock"], "shed": ["shelf", "rack"]}


def on():
    return os.environ.get("TVTOON_ROOM_WORDS", "1") != "0"


def plan(text, kind="bedroom", holes=(), seed=0, throne=False):
    """-> [(thing, x)] along the wall from x -900 to 4300, clear of the window / door holes"""
    t = str(text or "")
    rng = random.Random(seed)
    named = [k for k, rx in WORDS if re.search(rx, t, re.I)]
    old = bool(OLD_RX.search(t))
    aband = bool(ABANDON_RX.search(t))
    if kind == "hall" and not throne and "chandelier" not in named and old:
        named.append("chandelier")
    if aband and "cobweb" not in named:
        named.append("cobweb")
    if kind == "bedroom":
        named = [n for n in named if n != "bed"]            # the bedroom already has its bed
    fill = [f for f in FILL.get(kind, FILL["bedroom"]) if f not in named]
    # free stretches of wall (holes = window / door rectangles)
    busy = [(h[0] - 60, h[0] + h[2] + 60) for h in holes]

    def free(x, w):
        return all(x + w < a or x > b for a, b in busy)
    floor_things = {"fireplace": 420, "table": 380, "chair": 170, "almirah": 300, "bookshelf": 300, "bed": 620,
                    "trunk": 260, "piano": 420, "rack": 160, "stair": 520}
    wall_things = {"clock": 120, "portrait": 220, "mirror": 180, "calendar": 120, "picture": 200, "shelf": 300,
                   "wall_lamp": 90, "lantern": 90, "telephone": 120}
    floor_things["candle"] = 90
    out = []
    # the named things go nearest the middle of the room (where the people are filmed), fillers fill the rest
    slots = sorted(range(-800, 4200, 200), key=lambda x: abs(x - 1600) + rng.random() * 160)
    used_floor, used_wall = [], []
    if kind == "hall":                                      # the hall's own pillars and two portraits
        for px in (-520, 820, 2420, 3700):
            used_floor.append((px - 30, px + 180))
            used_wall.append((px - 30, px + 180))
        if not throne:
            used_wall += [(1250, 1480), (1850, 2080)]
    TALL = ("fireplace", "almirah", "bookshelf", "piano", "stair", "rack", "candle")

    def put(thing):
        w = floor_things.get(thing) or wall_things.get(thing) or 200
        lst = used_floor if thing in floor_things else used_wall
        for x in slots:
            if free(x, w) and all(x + w + 40 < a or x > b + 40 for a, b in lst) and \
                    (thing not in TALL or all(x + w + 40 < a or x > b + 40 for a, b in used_wall)):
                lst.append((x, x + w))
                if thing in TALL:                           # a tall piece covers the wall above it too
                    used_wall.append((x, x + w))
                out.append((thing, x))
                return True
        return False
    for thing in named:
        if thing in ("curtain", "chandelier", "cobweb"):     # placed by the window / ceiling / corners (x = where
            out.append((thing, holes[0][0] if (thing == "curtain" and holes) else 1450 if thing == "chandelier" else -800))
            continue                                        # the camera looks for it)
        put(thing)
        if thing == "table" and "chair" not in named:
            put("chair")
    for thing in fill * 2:                                  # a thing every ~600 px of wall
        if len(used_wall) + len(used_floor) >= 9:
            break
        put(thing)
    return out, old, aband


def _wood(old):
    return "#5a3a22" if not old else "#4a3424"


def draw(ctx, items, wall, holes=(), old=False, abandoned=False, night=True):
    for thing, x in items:
        try:
            globals()["_d_" + thing](ctx, x, wall, holes, old, abandoned)
        except Exception:
            pass


# ----------------------------------------------------------------------------- the drawings (world coordinates)
def _d_fireplace(ctx, x, wall, holes, old, ab):
    w, h = 420, 400
    _box(ctx, x - 20, FLOOR - h - 40, w + 40, 40, "#6a5a4a" if not ab else "#5a4c40")      # the mantel
    _box(ctx, x, FLOOR - h, w, h, "#8a6a52" if not ab else "#6e5a4a")                       # the brick front
    for yy in range(FLOOR - h + 20, FLOOR, 40):                                              # brick courses
        G.line(ctx, [(x, yy), (x + w, yy)], 1.5, G.shade(G.rgb("#8a6a52"), 0.7), smooth_it=False)
    ctx.new_path()                                                                            # the dark arch
    ctx.move_to(x + 80, FLOOR)
    ctx.line_to(x + 80, FLOOR - 200)
    ctx.arc(x + w / 2, FLOOR - 200, w / 2 - 80, math.pi, 2 * math.pi)
    ctx.line_to(x + w - 80, FLOOR)
    ctx.close_path()
    _fill(ctx, "#140c08")
    _stroke(ctx, 3)
    for i in range(3):                                                                        # cold ashes / logs
        ctx.new_path()
        G.ellipse(ctx, x + 150 + i * 60, FLOOR - 18, 46, 14)
        _fill(ctx, "#3a2a22" if ab else "#5a3a22")
    if not ab:                                                                                # a low glow of embers
        g = cairo.RadialGradient(x + w / 2, FLOOR - 30, 5, x + w / 2, FLOOR - 30, 150)
        g.add_color_stop_rgba(0, 1.0, 0.55, 0.2, 0.55)
        g.add_color_stop_rgba(1, 1.0, 0.4, 0.1, 0.0)
        ctx.new_path()
        ctx.rectangle(x + 80, FLOOR - 200, w - 160, 200)
        ctx.set_source(g)
        ctx.fill()
    for i, c in enumerate(("#c8b070", "#8a8a9a")):                                            # things on the mantel
        _box(ctx, x + 40 + i * 300, FLOOR - h - 110, 40, 70, c)


def _d_table(ctx, x, wall, holes, old, ab):
    w = 380
    top = FLOOR - 190
    _box(ctx, x, top, w, 26, _wood(old))
    for lx in (x + 20, x + w - 46):
        _box(ctx, lx, top + 26, 26, FLOOR - top - 26, G.shade(G.rgb(_wood(old)), 0.85) if True else _wood(old))
    if ab:                                                                                    # a sheet of dust on it
        ctx.new_path()
        ctx.rectangle(x + 6, top - 4, w - 12, 6)
        ctx.set_source_rgba(0.75, 0.72, 0.66, 0.55)
        ctx.fill()
    _box(ctx, x + 60, top - 36, 70, 36, "#d8d0b8")                                            # papers / a book
    ctx.new_path()                                                                            # a glass lamp / bottle
    G.smooth(ctx, [(x + 260, top), (x + 250, top - 60), (x + 270, top - 110), (x + 300, top - 110), (x + 320, top - 60), (x + 310, top)])
    _fill(ctx, "#6a8a7a")
    _stroke(ctx, 2)


def _d_chair(ctx, x, wall, holes, old, ab):
    seat = FLOOR - 150
    _box(ctx, x + 10, FLOOR - 360, 22, 360, _wood(old))                                       # the back post
    _box(ctx, x + 10, FLOOR - 360, 150, 26, _wood(old))
    for k in range(3):
        _box(ctx, x + 40 + k * 38, FLOOR - 334, 12, 184, G.shade(G.rgb(_wood(old)), 1.15) if False else _wood(old))
    _box(ctx, x, seat, 170, 24, _wood(old))
    _box(ctx, x + 140, seat + 24, 20, FLOOR - seat - 24, _wood(old))


def _d_curtain(ctx, x, wall, holes, old, ab):
    col = G.rgb("#7a2a2a" if not ab else "#6a5a4a")
    for hx, hy, hw, hh in holes[:1]:                                                          # the window's curtains
        for side in (-1, 1):
            x0 = hx - 40 if side < 0 else hx + hw - 70
            ctx.new_path()
            ctx.move_to(x0, hy - 50)
            ctx.line_to(x0 + 110, hy - 50)
            for k in range(6):
                yy = hy - 50 + (hh + 120) * (k + 1) / 6
                ctx.line_to(x0 + 110 + (10 if k % 2 else -6) - (25 if ab and k == 5 else 0), yy)
            ctx.line_to(x0, hy + hh + 70)
            ctx.close_path()
            ctx.set_source_rgb(*col)
            ctx.fill_preserve()
            _stroke(ctx, 2.5)
            for f in range(1, 4):                                                             # folds
                G.line(ctx, [(x0 + f * 27, hy - 40), (x0 + f * 27 + 6, hy + hh + 60)], 2, G.shade(col, 0.7), smooth_it=False)
            if ab:                                                                            # torn, faded corner
                ctx.new_path()
                ctx.move_to(x0 + 60, hy + hh + 70)
                ctx.line_to(x0 + 110, hy + hh + 10)
                ctx.line_to(x0 + 110, hy + hh + 70)
                ctx.close_path()
                ctx.set_source_rgb(*G.rgb(wall))
                ctx.fill()
        _box(ctx, hx - 60, hy - 64, hw + 120, 16, "#3a2a1a")                                  # the rod


def _d_almirah(ctx, x, wall, holes, old, ab):
    _box(ctx, x, FLOOR - 560, 300, 560, _wood(old))
    G.line(ctx, [(x + 150, FLOOR - 540), (x + 150, FLOOR - 20)], 3, (0.15, 0.1, 0.06), smooth_it=False)
    for hx in (x + 132, x + 160):
        _box(ctx, hx, FLOOR - 320, 8, 40, "#c8a850")
    if not old:
        _box(ctx, x + 170, FLOOR - 500, 110, 220, "#a8b8c0")                                  # a mirror panel
    _box(ctx, x - 10, FLOOR - 580, 320, 26, G.shade(G.rgb(_wood(old)), 0.8) if False else "#3a2618")


def _d_clock(ctx, x, wall, holes, old, ab):
    _box(ctx, x, 200, 120, 300, _wood(old))
    ctx.new_path()
    ctx.arc(x + 60, 270, 46, 0, 2 * math.pi)
    _fill(ctx, "#efe6cc")
    _stroke(ctx, 2.5)
    G.line(ctx, [(x + 60, 270), (x + 60, 240)], 3, (0.1, 0.1, 0.1), smooth_it=False)
    G.line(ctx, [(x + 60, 270), (x + 82, 280)], 3, (0.1, 0.1, 0.1), smooth_it=False)
    G.line(ctx, [(x + 60, 330), (x + 60 + (0 if ab else 14), 440)], 3, G.rgb("#c8a850"), smooth_it=False)   # pendulum
    ctx.new_path()
    ctx.arc(x + 60 + (0 if ab else 14), 450, 16, 0, 2 * math.pi)
    _fill(ctx, "#c8a850")


def _frame(ctx, x, y, w, h, inner, gold=True):
    _box(ctx, x, y, w, h, "#8a6a2a" if gold else "#3a2a1a", 4)
    _box(ctx, x + 16, y + 16, w - 32, h - 32, inner, 2)


def _d_portrait(ctx, x, wall, holes, old, ab):
    _frame(ctx, x, 240, 220, 290, "#3a3028")
    ctx.new_path()
    G.ellipse(ctx, x + 110, 340, 44, 56)
    _fill(ctx, "#8a6a50", keep=False)
    ctx.new_path()
    G.ellipse(ctx, x + 110, 480, 80, 56)
    _fill(ctx, "#2a2222", keep=False)
    if ab:                                                                                    # hanging crooked
        G.line(ctx, [(x + 30, 240), (x + 110, 180), (x + 190, 240)], 2, (0.15, 0.12, 0.1), smooth_it=False)


def _d_picture(ctx, x, wall, holes, old, ab):
    _frame(ctx, x, 280, 200, 150, "#6a8aa8", gold=False)
    ctx.new_path()                                                                            # a little landscape
    ctx.move_to(x + 16, 400)
    ctx.line_to(x + 80, 330)
    ctx.line_to(x + 130, 380)
    ctx.line_to(x + 184, 340)
    ctx.line_to(x + 184, 414)
    ctx.line_to(x + 16, 414)
    ctx.close_path()
    _fill(ctx, "#5a7a4a", keep=False)


def _d_mirror(ctx, x, wall, holes, old, ab):
    ctx.new_path()
    G.ellipse(ctx, x + 90, 380, 90, 130)
    _fill(ctx, "#7a5a2a")
    _stroke(ctx, 3)
    ctx.new_path()
    G.ellipse(ctx, x + 90, 380, 72, 110)
    g = cairo.LinearGradient(x + 20, 270, x + 160, 490)
    g.add_color_stop_rgb(0, 0.72, 0.8, 0.84)
    g.add_color_stop_rgb(1, 0.42, 0.5, 0.56)
    ctx.set_source(g)
    ctx.fill()
    if ab:
        G.line(ctx, [(x + 50, 300), (x + 100, 380), (x + 80, 460)], 2, (0.9, 0.95, 1.0), smooth_it=False)


def _d_bookshelf(ctx, x, wall, holes, old, ab):
    _box(ctx, x, FLOOR - 520, 300, 520, _wood(old))
    rng = random.Random(int(x))
    for s in range(4):
        y = FLOOR - 500 + s * 125
        _box(ctx, x + 14, y + 104, 272, 12, "#2a1a10")
        bx = x + 18
        while bx < x + 270:
            bw = rng.randint(14, 28)
            bh = rng.randint(70, 100)
            if not (ab and rng.random() < 0.3):
                _box(ctx, bx, y + 104 - bh, bw, bh, rng.choice(["#7a2a2a", "#2a4a6a", "#5a5a2a", "#4a2a4a", "#8a6a3a"]), 1.5)
            bx += bw + 2


def _d_shelf(ctx, x, wall, holes, old, ab):
    _box(ctx, x, 420, 300, 16, _wood(old))
    for i, c in enumerate(("#b0703a", "#8a8a8a", "#d8c8a0", "#6a8a7a")):
        _box(ctx, x + 20 + i * 70, 420 - (40 + (i % 2) * 20), 46, 40 + (i % 2) * 20, c, 2)


def _d_calendar(ctx, x, wall, holes, old, ab):
    _box(ctx, x, 300, 120, 170, "#f0e8d8", 2)
    _box(ctx, x, 300, 120, 60, "#c84a3a", 2)
    for r in range(3):
        for c in range(4):
            _box(ctx, x + 12 + c * 26, 372 + r * 28, 18, 18, "#b8b0a0", 1)


def _d_wall_lamp(ctx, x, wall, holes, old, ab):
    _box(ctx, x + 35, 360, 20, 60, "#3a3a3a")
    ctx.new_path()
    G.smooth(ctx, [(x + 10, 360), (x + 25, 300), (x + 65, 300), (x + 80, 360)], tension=0.3)
    _fill(ctx, "#e8d8a0" if not ab else "#8a8a7a")
    _stroke(ctx, 2)
    if not ab:
        g = cairo.RadialGradient(x + 45, 330, 4, x + 45, 330, 160)
        g.add_color_stop_rgba(0, 1.0, 0.85, 0.5, 0.35)
        g.add_color_stop_rgba(1, 1.0, 0.8, 0.4, 0.0)
        ctx.new_path()
        ctx.arc(x + 45, 330, 160, 0, 2 * math.pi)
        ctx.set_source(g)
        ctx.fill()


def _d_candle(ctx, x, wall, holes, old, ab):
    _box(ctx, x + 20, FLOOR - 260, 50, 260, "#5a4a3a")                                       # a stand
    _box(ctx, x + 30, FLOOR - 320, 30, 60, "#efe6cc")
    ctx.new_path()
    G.ellipse(ctx, x + 45, FLOOR - 336, 7, 16)
    _fill(ctx, "#ffcc55", keep=False)
    g = cairo.RadialGradient(x + 45, FLOOR - 336, 2, x + 45, FLOOR - 336, 130)
    g.add_color_stop_rgba(0, 1.0, 0.8, 0.4, 0.4)
    g.add_color_stop_rgba(1, 1.0, 0.7, 0.3, 0.0)
    ctx.new_path()
    ctx.arc(x + 45, FLOOR - 336, 130, 0, 2 * math.pi)
    ctx.set_source(g)
    ctx.fill()


def _d_lantern(ctx, x, wall, holes, old, ab):
    _box(ctx, x + 10, 380, 70, 14, "#3a3a3a")                                                 # a nail-hung hurricane lamp
    ctx.new_path()
    G.ellipse(ctx, x + 45, 440, 30, 42)
    _fill(ctx, "#e8d090")
    _stroke(ctx, 2)
    _box(ctx, x + 15, 480, 60, 18, "#7a2a1a")


def _d_chandelier(ctx, x, wall, holes, old, ab):
    cx = 1600
    G.line(ctx, [(cx, -400), (cx, -120)], 4, (0.2, 0.18, 0.15), smooth_it=False)
    ctx.new_path()
    G.ellipse(ctx, cx, -100, 160, 34)
    _fill(ctx, "#a8883a" if not ab else "#6a5a3a")
    _stroke(ctx, 2.5)
    for k in range(-3, 4):
        G.line(ctx, [(cx + k * 45, -80), (cx + k * 45, -20 - abs(k) * 6)], 3, G.rgb("#c8d8e8"), smooth_it=False)
    if ab:                                                                                    # cobwebs hanging from it
        for k in (-1, 1):
            G.line(ctx, [(cx + k * 150, -100), (cx + k * 120, 20)], 1.2, (0.85, 0.85, 0.85), smooth_it=False)


def _d_bed(ctx, x, wall, holes, old, ab):
    _box(ctx, x, FLOOR - 420, 30, 420, _wood(old))
    _box(ctx, x + 590, FLOOR - 300, 30, 300, _wood(old))
    _box(ctx, x, FLOOR - 200, 620, 70, "#e8e0d0" if not ab else "#b8b0a0")
    _box(ctx, x + 40, FLOOR - 240, 140, 44, "#f4f0e8")
    _box(ctx, x, FLOOR - 130, 620, 30, _wood(old))


def _d_trunk(ctx, x, wall, holes, old, ab):
    _box(ctx, x, FLOOR - 170, 260, 170, "#4a5a6a")
    ctx.new_path()
    ctx.move_to(x, FLOOR - 170)
    ctx.curve_to(x + 40, FLOOR - 220, x + 220, FLOOR - 220, x + 260, FLOOR - 170)
    ctx.close_path()
    _fill(ctx, "#3a4a5a")
    _stroke(ctx, 2.5)
    for bx in (x + 40, x + 200):
        _box(ctx, bx, FLOOR - 200, 18, 200, "#8a7a4a", 1.5)
    _box(ctx, x + 115, FLOOR - 150, 30, 36, "#c8a850", 1.5)


def _d_cobweb(ctx, x, wall, holes, old, ab):
    for cx, cy, sx in ((-900, -380, 1), (4300, -380, -1), (holes[0][0] if holes else 1000, holes[0][1] if holes else 200, 1)):
        for k in range(5):
            a = math.pi / 2 * k / 4
            G.line(ctx, [(cx, cy), (cx + sx * math.cos(a) * 220, cy + math.sin(a) * 220)], 1.4, (0.82, 0.82, 0.8), smooth_it=False)
        for r in (70, 130, 190):
            ctx.new_path()
            for k in range(5):
                a = math.pi / 2 * k / 4
                p = (cx + sx * math.cos(a) * r, cy + math.sin(a) * r)
                ctx.line_to(*p) if k else ctx.move_to(*p)
            ctx.set_source_rgba(0.82, 0.82, 0.8, 0.8)
            ctx.set_line_width(1.2)
            ctx.stroke()


def _d_piano(ctx, x, wall, holes, old, ab):
    _box(ctx, x, FLOOR - 330, 420, 330, "#1a1416")
    _box(ctx, x + 20, FLOOR - 200, 380, 40, "#f0ece0")
    for k in range(14):
        _box(ctx, x + 30 + k * 27, FLOOR - 200, 12, 24, "#111111", 1)


def _d_telephone(ctx, x, wall, holes, old, ab):
    _box(ctx, x, 470, 110, 14, _wood(old))
    _box(ctx, x + 20, 420, 70, 50, "#1a1a1a")
    ctx.new_path()
    G.ellipse(ctx, x + 55, 412, 44, 12)
    _fill(ctx, "#1a1a1a")


def _d_rack(ctx, x, wall, holes, old, ab):
    _box(ctx, x + 70, FLOOR - 520, 16, 520, _wood(old))
    _box(ctx, x + 20, FLOOR - 520, 116, 14, _wood(old))
    ctx.new_path()                                                                            # a coat / shawl on it
    G.smooth(ctx, [(x + 30, FLOOR - 506), (x + 10, FLOOR - 300), (x + 60, FLOOR - 260), (x + 120, FLOOR - 320), (x + 100, FLOOR - 506)])
    _fill(ctx, "#4a4a5a")
    _stroke(ctx, 2)


def _d_stair(ctx, x, wall, holes, old, ab):
    for k in range(8):
        _box(ctx, x + k * 60, FLOOR - (k + 1) * 60, 520 - k * 60, 60, G.shade(G.rgb(_wood(old)), 1.0) if False else _wood(old), 2)
    G.line(ctx, [(x, FLOOR - 140), (x + 480, FLOOR - 580)], 6, (0.2, 0.13, 0.08), smooth_it=False)


def _box(ctx, x, y, w, h, col, lw=2.5):
    ctx.new_path()
    ctx.rectangle(x, y, w, h)
    _fill(ctx, col)
    _stroke(ctx, lw)
