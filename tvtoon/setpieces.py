"""SET PIECES - the real things of a Bengal place, drawn by us (owner, 15 Dec 2026 14:26 + 14:29: "Cha er dokan e cha
thakbe, ketli thakbe, ekta lok cha bikri korche thakbe" ... "Ei rokom python script baniye rakhun sob rokom element er
jonno joto rokomer hoi").

When the story's place names one of these things, it stands in the scene as OUR vector set piece (on a drawn world
or on top of a painted set), with what belongs to it:

  SHOPS - a stall with a tin roof, bamboo posts, a woven back wall, its own goods on the shelf, on the counter and
  hanging from the front beam, and its SELLER behind the counter (the counter hides him from the waist down; a cast
  member whose role is the seller, else a silent extra) who now and then reaches over to his work:
    tea        kettle on a clay oven (steam, poured into glasses now and then), clay cups, glasses, rusk jar, bananas
    sweets     a glass case of rosogolla / sandesh / jilipi trays, a big karai on the oven, earthen pots of doi
    grocery    open sacks of rice / dal / potatoes, a hand balance, rows of jars and packets, hanging chips
    paan       a heap of betel leaves, little tins, a lime pot, a small mirror, hanging packets
    vegetables baskets of greens, potatoes, tomatoes, brinjals, a hand balance
    fish       fish laid on a wet slab, a bonti (the curved floor blade), baskets, an ice box
    tailor     a sewing machine (its wheel turns), folded cloth, a measuring tape
    shop       any other little shop: shelves of jars and packets
  THINGS - stand on their own in the place (no seller):
    tubewell   the hand pump (the handle goes up and down now and then, water falls into the bucket)
    well       a round brick well with a pulley and a bucket on a rope
    shrine     a small village shrine (whitewashed, a flag on a pole, a lamp flickering, marigolds)
    busstop    a bus-stop shed with a bench and a sign
    lamppost   an old street lamp (it flickers at night, moths)
    haystack   a haystack on a pole
    cart       a bullock cart (no bullocks) standing with its shafts down
    postbox    a round village post box
    bench      a wooden bench by the road

The people who sit at a shop sit on its long wooden BENCH (never a cane stool on the tarmac). A painted set is asked
to leave the middle as open ground and not paint the thing (we draw it). TVTOON_SETPIECES=0 turns it all off
(TVTOON_TEA_STALL=0 only the shops)."""
import math
import os
import re

import cairo

from tvtoon import geom as G

LINE = (0.12, 0.09, 0.07)

SHOPS = {   # kind: (place words, seller words)
    "tea": (r"চায়ের দোকান|চা-দোকান|চা দোকান|চায়ের ঠেক|চায়ের গুমটি|চা-এর দোকান|চাওয়ালা|চা-ওয়ালা|চা বিক্রি|"
            r"tea stall|tea shop|tea-stall|tea-shop|tea shack|tea hut|tea kiosk|chai stall|tea seller|চায়ের ঝুপড়ি|"
            r"ঝুপড়ি চায়ের|চায়ের স্টল|চায়ের কেবিন|चाय की दुकान|चाय की टपरी|चायवाला",
            r"চাওয়ালা|চা-ওয়ালা|tea seller|चायवाला"),
    "sweets": (r"মিষ্টির দোকান|মিষ্টান্ন ভাণ্ডার|ময়রা|ময়রার|মিষ্টির দোকানে|sweet shop|sweetshop|sweet stall|halwai|"
               r"मिठाई की दुकान|हलवाई", r"ময়রা|halwai|हलवाई|sweet seller"),
    "grocery": (r"মুদির দোকান|মুদিখানা|মুদি দোকান|মুদির|grocery|grocer|kirana|general store|किराने|परचून",
                r"মুদি|grocer|kirana"),
    "paan": (r"পানের দোকান|পান-বিড়ির দোকান|পান বিড়ি|পানের গুমটি|paan shop|pan shop|betel shop|पान की दुकान",
             r"পানওয়ালা|paanwala|पानवाला"),
    "vegetables": (r"সবজির দোকান|সবজি বাজার|সবজিওয়ালা|সব্জির|vegetable stall|vegetable shop|vegetable seller|सब्जी",
                   r"সবজিওয়ালা|vegetable seller|सब्जीवाला"),
    "fish": (r"মাছের দোকান|মাছের বাজার|মাছওয়ালা|মেছোবাজার|জেলেনি|fish stall|fish market|fish seller|fishmonger|मछली",
             r"মাছওয়ালা|fishmonger|fish seller|मछलीवाला"),
    "tailor": (r"দর্জির দোকান|দর্জির|(?<![a-z])tailor|दर्जी", r"দর্জি|tailor|दर्जी"),
    # (owner, 15 Dec 2026 20:00, the reference video's paratha cart) a street-food cart on wheels with a striped
    # canopy, a stove with a tawa / karai, steam, the food stacked on it and the vendor behind it
    "foodcart": (r"ঠেলাগাড়ি|ঠেলায়|ঠেলার|ঠেলা(?![ঀ-৿])|ফুচকা|ঝালমুড়ি|তেলেভাজা|ঘুগনি|পরোটার দোকান|রোলের দোকান|চাটের দোকান|ভেলপুরি|"
                 r"food cart|food stall|street food|thela|paratha stall|ठेला|ठेले|गोलगप्पे|पानीपूरी|पानी पूरी|चाट|"
                 r"पराठे की दुकान|पराठे का ठेला",
                 r"ফুচকাওয়ালা|ঝালমুড়িওয়ালা|ঠেলাওয়ালা|vendor|ठेलेवाला|ठेलावाला|चाटवाला"),
    "shop": (r"দোকানে|দোকানের সামনে|দোকানটা|দোকানঘর|গুমটি|(?<![a-z])(?:shop|stall|kiosk)(?![a-z])|दुकान",
             r"দোকানি|দোকানদার|shopkeeper|stall owner|दुकानदार"),
}
THINGS = {
    "tubewell": r"টিউবওয়েল|টিউবকল|নলকূপ|চাপাকল|tube ?well|hand ?pump|हैंडपंप|नलकूप",
    "well": r"কুয়ো|কুয়া|কূপ|ইঁদারা|(?<![a-z])well(?![a-z])|कुआँ|कुंआ",
    "shrine": r"(?<![ঀ-৿])থানে?(?![ঀ-৿])|মন্দিরতলা|শিবতলা|কালীতলা|মনসাতলা|দেবস্থান|ছোট মন্দির|মন্দিরের সামনে|shrine|wayside temple|village temple|मंदिर",
    "busstop": r"বাস স্ট্যান্ড|বাসস্ট্যান্ড|বাস স্টপ|বাসস্টপ|বাস-স্টপ|bus ?stop|bus ?stand|bus shelter|बस स्टॉप|बस अड्डा",
    "lamppost": r"ল্যাম্পপোস্ট|ল্যাম্প পোস্ট|রাস্তার আলো|স্ট্রিট লাইট|lamp ?post|street ?light|street lamp|खंभा",
    "haystack": r"খড়ের গাদা|খড়ের পালা|পালুই|haystack|hay stack|straw stack|भूसे",
    "cart": r"গরুর গাড়ি|গোরুর গাড়ি|bullock cart|(?<![a-z])ox ?cart|बैलगाड़ी",
    "postbox": r"ডাকবাক্স|পোস্টবক্স|লেটারবক্স|post ?box|letter ?box|डाकपेटी",
    "bench": r"বেঞ্চ|বেঞ্চে|বেঞ্চির|(?<![a-z])bench(?![a-z])|बेंच",
}
SHOP_RX = {k: re.compile(v[0], re.I) for k, v in SHOPS.items()}
SELLER_RX = {k: re.compile(v[1], re.I) for k, v in SHOPS.items()}
THING_RX = {k: re.compile(v, re.I) for k, v in THINGS.items()}
CITY = re.compile(r"(শহর|কলকাতা|মোড়|বাজার|city|town|kolkata|market|street)", re.I)
SELLERS = ("ramu_chowkidar", "haripada", "bhattacharya", "abhishek", "ojha")
INDOOR_LOCS = ("ghar", "sky", "boat", "train_inside", "bus_inside", "tram_inside", "car_inside")
NAMES_EN = {"tea": "tea stall", "sweets": "sweet shop", "grocery": "grocery shop", "paan": "paan shop",
            "vegetables": "vegetable stall", "fish": "fish stall", "tailor": "tailor's shop", "shop": "small shop",
            "foodcart": "street-food cart",
            "tubewell": "hand pump", "well": "well", "shrine": "small shrine", "busstop": "bus-stop shed",
            "lamppost": "street lamp", "haystack": "haystack", "cart": "bullock cart", "postbox": "post box",
            "bench": "bench"}


def on():
    return os.environ.get("TVTOON_SETPIECES", "1") != "0"


def shops_on():
    return on() and os.environ.get("TVTOON_TEA_STALL", "1") != "0"


def find(text):
    """('shop', kind) / ('thing', kind) / None - the set piece the words name (shops first, the plain 'shop' last)"""
    t = str(text or "")
    if not t or not on():
        return None
    if shops_on():
        for k, rx in SHOP_RX.items():
            if k != "shop" and rx.search(t):
                return ("shop", k)
    for k, rx in THING_RX.items():
        if rx.search(t):
            return ("thing", k)
    if shops_on() and SHOP_RX["shop"].search(t):
        return ("shop", "shop")
    return None


def is_stall(text):
    f = find(text)
    return bool(f and f[0] == "shop")


def _end(spec):
    return max([float(b.get("at", 0)) + float(b.get("pause", 0) or 0) for b in spec.get("beats") or []] + [12.0])


def plan(spec, place_text, part_text, cast_roles=None):
    """mark a set-piece scene; a shop gets its seller (a cast member whose role is the seller, else a silent extra)"""
    if not on() or spec.get("location") in INDOOR_LOCS:
        return None
    forced = str(spec.get("setpiece_kind") or "")           # (16 Dec 2026) the production bible's set piece
    f = (("shop", forced) if forced in SHOPS else ("thing", forced) if forced in THINGS else None) if forced else None
    f = f or find(place_text) or (find(part_text) if not place_text else None)
    if not f:
        return None
    kind_, what = f
    cast = spec.setdefault("cast", [])
    xs = [float(c.get("x", 1600)) for c in cast] or [1600.0]
    if kind_ == "thing":
        if what in ("busstop", "shrine"):               # the people stand in front of it
            x = (min(xs) + max(xs)) / 2 + 60
        elif what in ("bench", "lamppost", "postbox"):
            x = min(xs) - 240
        else:                                           # beside the group, in view
            x = max(xs) + (420 if what in ("cart", "well", "haystack") else 280)
        spec["setpiece"] = {"kind": "thing", "what": what, "x": x, "z": 0.32}
        w_ = spec.setdefault("world", {})
        w_["setpiece"] = what
        w_["tea_stall"] = True                          # (the drawn village road: people on the earthen yard)
        try:
            bus_plan(spec)
        except Exception:
            pass
        return spec["setpiece"]
    ids = {c["id"] for c in cast}
    seller = None
    for cid, role in (cast_roles or {}).items():
        if cid in ids and role and (SELLER_RX[what].search(str(role)) or SELLER_RX["shop"].search(str(role))):
            seller = cid
            break
    sx = max(xs) + 330                                  # the stall stands beside the group: its counter, goods and
    if seller is None:                                  # seller stay in view, the customers in front of its left end
        seller = next((s for s in SELLERS if s not in ids), None)
        if seller is None:
            return None
        cast.append({"id": seller, "x": sx, "z": 0.42, "name_bn": "দোকানি"})
    else:
        for c in cast:
            if c["id"] == seller:
                c["x"], c["z"] = sx, 0.42
    spec["setpiece"] = {"kind": "shop", "what": what, "seller": seller, "x": sx}
    spec["tea_stall"] = spec["setpiece"]                # (the older name, kept)
    t0, end = 0.0, (_end(spec) if not _rig_v2() else -99.0)   # (RIG V2: his hand is driven by IK instead)
    while t0 < end + 9:                                 # he reaches over to his work every 9 s
        st_ = t0 - (t0 + 2.0) % 9.0
        if st_ >= 0:
            spec.setdefault("beats", []).append({"who": seller, "gesture": "reach", "at": round(st_ + 0.2, 2),
                                                 "sec": 2.6, "background": True})
        t0 += 9.0
    w_ = spec.setdefault("world", {})
    w_["setpiece"] = what
    w_["tea_stall"] = True                              # (the drawn village road: people on the earthen yard)
    return spec["setpiece"]


def setup(scene):
    sp = scene.spec.get("setpiece") or scene.spec.get("tea_stall")
    scene.stall = None
    scene.thing = None
    if not on() or not sp:
        return
    if sp.get("kind", "shop") == "thing":
        scene.thing = dict(sp)
        return
    if sp.get("seller") not in scene.perf:
        return
    scene.stall = dict(sp, what=sp.get("what", "tea"))
    pf = scene.perf[sp["seller"]]
    pf.moves = []                                       # he stays at his stall


def paint_clause(text, place=""):
    """the set prompt's sentence when we draw the thing ourselves ('' = none)"""
    f = find(place or text)
    if not f:
        return ""
    name = NAMES_EN[f[1]]
    return (f" This is the open ground of the place where a {name} stands: paint only the surroundings (trees, the "
            f"road at the very bottom edge, houses or fields behind) and leave the middle of the picture as open bare "
            f"ground - do NOT paint any {name}, stall, shop, counter, bench or person (they are drawn on top later).")


# ----------------------------------------------------------------------------------------------- drawing helpers
def _f(ctx, col, a=1.0):
    ctx.set_source_rgba(col[0], col[1], col[2], a)


def _poly(ctx, pts):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()


def _fs(ctx, col, lw=3.0, line=LINE):
    _f(ctx, col)
    ctx.fill_preserve()
    ctx.set_line_width(lw)
    _f(ctx, line)
    ctx.stroke()


def _rect(ctx, x, y, w, h, col, lw=2.0):
    ctx.new_path()
    ctx.rectangle(x, y, w, h)
    _fs(ctx, col, lw)


def _ell(ctx, x, y, rx, ry, col, lw=1.5, ang=0.0):
    ctx.new_path()
    G.ellipse(ctx, x, y, rx, ry, ang)
    _fs(ctx, col, lw)


def _dim(col, night):
    k = 1.0 - 0.5 * night
    return (col[0] * k, col[1] * k, col[2] * (k + 0.12 * night))


def _glow(ctx, x, y, r, col, a):
    rg = cairo.RadialGradient(x, y, 0, x, y, r)
    rg.add_color_stop_rgba(0, col[0], col[1], col[2], a)
    rg.add_color_stop_rgba(1, col[0], col[1], col[2], 0.0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.new_path()
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.set_source(rg)
    ctx.fill()
    ctx.restore()


def _jar(ctx, x, y, w, h, col, night):
    ctx.new_path()
    ctx.rectangle(x, y - h, w, h)
    _f(ctx, _dim(col, night), 0.88)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.85, 0.92, 1.0, 0.32)
    ctx.fill_preserve()
    ctx.set_line_width(2)
    _f(ctx, LINE)
    ctx.stroke()
    _rect(ctx, x - 0.06 * w, y - h - 0.16 * w, w * 1.12, 0.2 * w, _dim((0.3, 0.45, 0.6), night), 1.5)


def _kettle(ctx, x, y, r, ang, night):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    body = _dim((0.78, 0.8, 0.82), night)
    ctx.new_path()
    ctx.move_to(-r, 0)
    ctx.curve_to(-r * 1.15, -r * 0.9, -r * 0.6, -r * 1.3, 0, -r * 1.3)
    ctx.curve_to(r * 0.6, -r * 1.3, r * 1.15, -r * 0.9, r, 0)
    ctx.close_path()
    _fs(ctx, body, 2.5)
    _poly(ctx, [(-r * 0.85, -r * 0.55), (-r * 1.75, -r * 1.25), (-r * 1.8, -r * 1.12), (-r * 0.9, -r * 0.3)])
    _fs(ctx, body, 2)
    ctx.new_path()
    ctx.arc(0, -r * 1.35, r * 0.75, math.pi * 1.05, math.pi * 1.95)
    ctx.set_line_width(r * 0.16)
    _f(ctx, _dim((0.3, 0.28, 0.26), night))
    ctx.stroke()
    ctx.new_path()
    G.ellipse(ctx, -r * 0.35, -r * 0.85, r * 0.18, r * 0.35)
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.fill()
    ctx.restore()


def _oven(ctx, ox, cy, u, t, night):
    _poly(ctx, [(ox - 0.11 * u, cy - 0.03 * u), (ox - 0.08 * u, cy - 0.16 * u), (ox + 0.08 * u, cy - 0.16 * u),
                (ox + 0.11 * u, cy - 0.03 * u)])
    _fs(ctx, _dim((0.6, 0.38, 0.24), night), 2.5)
    glow = 0.65 + 0.35 * math.sin(t * 5.1) * math.sin(t * 2.3)
    ctx.new_path()
    G.ellipse(ctx, ox, cy - 0.09 * u, 0.045 * u, 0.025 * u)
    ctx.set_source_rgba(1.0, 0.55 + 0.2 * glow, 0.15, 0.9)
    ctx.fill()


def _steam(ctx, x, y, u, t, n=6):
    for k in range(n):
        ph = (t * 0.45 + k / float(n)) % 1.0
        ctx.new_path()
        G.ellipse(ctx, x + 0.03 * u * math.sin(ph * 6 + t), y - ph * 0.35 * u, (0.02 + 0.05 * ph) * u, (0.015 + 0.035 * ph) * u)
        ctx.set_source_rgba(1, 1, 1, 0.4 * (1 - ph))
        ctx.fill()


def _balance(ctx, x, y, u, t, night):
    """a hand balance hanging from the beam"""
    tilt = 0.08 * math.sin(t * 0.8)
    G.line(ctx, [(x, y), (x, y + 0.08 * u)], 2, LINE)
    ctx.save()
    ctx.translate(x, y + 0.08 * u)
    ctx.rotate(tilt)
    G.line(ctx, [(-0.1 * u, 0), (0.1 * u, 0)], 3, _dim((0.4, 0.3, 0.2), night), smooth_it=False)
    for s in (-1, 1):
        G.line(ctx, [(s * 0.1 * u, 0), (s * 0.08 * u, 0.12 * u)], 1.2, LINE, smooth_it=False)
        G.line(ctx, [(s * 0.1 * u, 0), (s * 0.12 * u, 0.12 * u)], 1.2, LINE, smooth_it=False)
        _ell(ctx, s * 0.1 * u, 0.125 * u, 0.04 * u, 0.012 * u, _dim((0.7, 0.6, 0.4), night))
    ctx.restore()


PACK = [(0.95, 0.75, 0.25), (0.25, 0.55, 0.85), (0.4, 0.7, 0.35), (0.95, 0.85, 0.6), (0.55, 0.4, 0.8), (0.95, 0.6, 0.2)]


# ------------------------------------------------------------------------------------------------------ the shop
def geometry(x, gy, u):
    """the stall's frame around the seller's spot x on his ground gy; u = a man's height at that depth"""
    w = 1.55 * u
    return {"x0": x - w / 2, "x1": x + w / 2, "w": w, "top": gy - 1.42 * u, "beam": gy - 1.22 * u,
            "counter": gy - 0.56 * u, "gy": gy, "u": u}


def _shop_g(scene, dy):
    st = scene.stall
    cid = st["seller"]
    u = scene.perf[cid].pp.P["H"] * scene.cscale(cid)
    return geometry(st["x"], scene.gy(cid) + dy * u, u)


def draw_back(ctx, scene, t, night):
    """roof posts, the woven back wall and the shelf with the shop's own goods - drawn before the seller"""
    what = scene.stall.get("what", "tea")
    g = _shop_g(scene, -0.04)
    x0, x1, w, u = g["x0"], g["x1"], g["w"], g["u"]
    back_gy = g["gy"] - 0.07 * u
    if what == "foodcart":                              # an open cart: only the canopy's back poles
        for px in (x0 + 0.08 * w, x1 - 0.08 * w):
            G.line(ctx, [(px, back_gy - 0.25 * u), (px, g["top"] + 0.1 * u)], 0.02 * u, _dim((0.55, 0.42, 0.22), night),
                   smooth_it=False)
        return
    ctx.save()
    wall = [(x0 + 0.04 * w, back_gy), (x0 + 0.04 * w, g["beam"] + 0.02 * u), (x1 - 0.04 * w, g["beam"] + 0.02 * u),
            (x1 - 0.04 * w, back_gy)]
    _poly(ctx, wall)                                    # the woven bamboo back wall (darma)
    _fs(ctx, _dim((0.78, 0.64, 0.4), night))
    ctx.save()
    _poly(ctx, wall)
    ctx.clip()
    step = 0.035 * u
    yy, k = g["beam"], 0
    while yy < back_gy:
        xx = x0 - (k % 2) * step
        while xx < x1:
            ctx.new_path()
            ctx.rectangle(xx, yy, step, step)
            _f(ctx, _dim((0.66, 0.52, 0.3) if (int((xx - x0) / step) + k) % 2 else (0.82, 0.69, 0.45), night), 0.55)
            ctx.fill()
            xx += 2 * step
        yy += step
        k += 1
    ctx.restore()
    sh_y = g["beam"] + 0.28 * u
    if what != "vegetables" and what != "fish":
        _rect(ctx, x0 + 0.1 * w, sh_y, 0.8 * w, 0.025 * u, _dim((0.45, 0.3, 0.17), night))
        _rect(ctx, x0 + 0.1 * w, sh_y + 0.2 * u, 0.8 * w, 0.025 * u, _dim((0.45, 0.3, 0.17), night))
    if what == "tailor":                                # folded cloth on the shelves, a shirt on a hanger
        cols = [(0.85, 0.3, 0.3), (0.3, 0.5, 0.8), (0.95, 0.85, 0.5), (0.4, 0.7, 0.45), (0.9, 0.9, 0.9), (0.6, 0.4, 0.7)]
        for i in range(8):
            for j in range(3):
                _rect(ctx, x0 + 0.12 * w + i * 0.095 * w, sh_y - (j + 1) * 0.035 * u, 0.085 * w, 0.033 * u,
                      _dim(cols[(i + j) % 6], night), 1.2)
        hx = x0 + 0.78 * w
        G.line(ctx, [(hx, g["beam"] + 0.03 * u), (hx, g["beam"] + 0.06 * u)], 2, LINE)
        _poly(ctx, [(hx - 0.1 * u, g["beam"] + 0.1 * u), (hx, g["beam"] + 0.06 * u), (hx + 0.1 * u, g["beam"] + 0.1 * u),
                    (hx + 0.08 * u, g["beam"] + 0.25 * u), (hx - 0.08 * u, g["beam"] + 0.25 * u)])
        _fs(ctx, _dim((0.9, 0.85, 0.7), night), 1.5)
    elif what in ("vegetables", "fish"):                # a tarpaulin wall and hanging baskets
        _rect(ctx, x0 + 0.06 * w, g["beam"] + 0.05 * u, 0.88 * w, 0.4 * u, _dim((0.2, 0.42, 0.62), night), 1.5)
    else:                                               # jars and packets on two shelves
        for row, yy in enumerate((sh_y, sh_y + 0.2 * u)):
            for i in range(7):
                jx = x0 + 0.13 * w + i * 0.105 * w
                if (i + row) % 3 == 1:
                    for j in range(3):
                        _rect(ctx, jx, yy - (j + 1) * 0.04 * u, 0.07 * w, 0.038 * u, _dim(PACK[(i + j + row) % 6], night), 1.5)
                elif what == "sweets" and row == 1:     # earthen pots of doi
                    _ell(ctx, jx + 0.035 * w, yy - 0.05 * u, 0.04 * w, 0.05 * u, _dim((0.72, 0.42, 0.26), night))
                    _ell(ctx, jx + 0.035 * w, yy - 0.095 * u, 0.035 * w, 0.01 * u, _dim((0.95, 0.92, 0.85), night))
                else:
                    _jar(ctx, jx, yy, 0.075 * w, 0.12 * u if row == 0 else 0.1 * u, PACK[(i * 2 + row) % 6], night)
    for px in (x0 + 0.04 * w, x1 - 0.04 * w):           # back posts
        _rect(ctx, px - 0.018 * u, g["top"] + 0.08 * u, 0.036 * u, back_gy - g["top"] - 0.08 * u, _dim((0.62, 0.5, 0.28), night))
    ctx.restore()


def seller_ik(scene, t, st):
    """(RIG V2) the tea seller's hand grips the kettle's handle while he pours"""
    if not _rig_v2() or scene.stall.get("what", "tea") != "tea":
        return
    g = _shop_g(scene, 0.06)
    kx, ky, ang, hx, hy, grip = kettle_pose(g, t)
    if grip > 0.01:                                     # (the fist closes round the handle: aim the wrist at it)
        u = g["u"]
        st["ik_world"] = {"b": (hx + float(os.environ.get("RIG_DX", "0")) * u, hy + float(os.environ.get("RIG_DY", "0.06")) * u, grip)}


def draw_front(ctx, scene, t, night):
    """the counter with the shop's own goods, the front posts, the roof, the hanging things and the lantern - drawn
    after the seller, so the counter hides him from the waist down"""
    what = scene.stall.get("what", "tea")
    g = _shop_g(scene, 0.06)
    x0, x1, w, u, cy = g["x0"], g["x1"], g["w"], g["u"], g["counter"]
    wood, wood_d = _dim((0.62, 0.42, 0.22), night), _dim((0.45, 0.29, 0.14), night)
    if what == "foodcart":
        _foodcart_front(ctx, g, t, night)
        return
    ctx.save()
    _rect(ctx, x0 + 0.02 * w, cy, w * 0.96, g["gy"] - cy, wood, 3)
    for i in range(1, 9):
        xx = x0 + 0.02 * w + i * w * 0.96 / 9
        G.line(ctx, [(xx, cy + 0.03 * u), (xx, g["gy"])], 2.5, wood_d, smooth_it=False)
    _sign(ctx, what, x0 + 0.36 * w, cy + 0.12 * u, 0.28 * w, 0.2 * u, u, t, night)
    _rect(ctx, x0 - 0.01 * w, cy - 0.03 * u, w * 1.02, 0.045 * u, _dim((0.7, 0.5, 0.28), night), 2.5)
    GOODS.get(what, _goods_shop)(ctx, g, t, night)
    for px in (x0, x1):                                 # front posts
        _rect(ctx, px - 0.022 * u, g["top"] + 0.05 * u, 0.044 * u, g["gy"] - g["top"] - 0.05 * u, _dim((0.7, 0.58, 0.32), night), 2.5)
        for k in range(1, 5):
            yk = g["top"] + k * (g["gy"] - g["top"]) / 5
            G.line(ctx, [(px - 0.022 * u, yk), (px + 0.022 * u, yk)], 2, _dim((0.5, 0.38, 0.2), night), smooth_it=False)
    _poly(ctx, [(x0 - 0.1 * w, g["beam"]), (x1 + 0.1 * w, g["beam"]), (x1 + 0.04 * w, g["top"]), (x0 - 0.04 * w, g["top"])])
    _fs(ctx, _dim((0.55, 0.6, 0.62), night), 3)        # a tin roof, its corrugations
    for i in range(1, 18):
        xx = x0 - 0.1 * w + i * w * 1.2 / 18
        G.line(ctx, [(xx, g["beam"]), (xx + (0.5 - i / 18) * 0.12 * w, g["top"])], 2, _dim((0.42, 0.47, 0.5), night),
               smooth_it=False)
    HANG.get(what, _hang_packets)(ctx, g, t, night)
    if scene.stall.get("awning"):                      # (18 Dec 2026, logic.py) a tin awning over the people sheltering
        _awning(ctx, scene, g, t, night)
    lx, ly = x0 + 0.5 * w + 0.01 * u * math.sin(t * 0.9), g["beam"] + 0.02 * u   # the hurricane lantern
    G.line(ctx, [(x0 + 0.5 * w, g["beam"]), (lx, ly + 0.05 * u)], 2, LINE)
    if night > 0.2:
        _glow(ctx, lx, ly + 0.1 * u, 0.9 * u, (1.0, 0.78, 0.4), 0.42 * night * (0.9 + 0.1 * math.sin(t * 7.3)))
    _rect(ctx, lx - 0.025 * u, ly + 0.05 * u, 0.05 * u, 0.09 * u, (1.0, 0.85, 0.45), 2.5)
    _rect(ctx, lx - 0.03 * u, ly + 0.04 * u, 0.06 * u, 0.015 * u, (0.25, 0.22, 0.2), 1.5)
    ctx.restore()


def _awning(ctx, scene, g, t, night):
    """a tin sheet on bamboo poles from the stall's roof over the customers, drips falling from its edge in the rain"""
    x0, u = g["x0"], g["u"]
    xs = [scene.perf[c].x_at(t) for c in (scene.stall.get("shelter") or []) if c in scene.perf]
    lx = min(xs + [x0 - 0.8 * u]) - 0.45 * u
    top_r, top_l = g["top"] + 0.02 * u, g["top"] + 0.16 * u
    _poly(ctx, [(lx, top_l), (x0, top_r), (x0, top_r + 0.07 * u), (lx, top_l + 0.07 * u)])
    _fs(ctx, _dim((0.5, 0.55, 0.58), night), 3)
    n = max(4, int((x0 - lx) / (0.08 * u)))
    for i in range(1, n):
        xx = lx + i * (x0 - lx) / n
        yy = top_l + (top_r - top_l) * i / n
        G.line(ctx, [(xx, yy), (xx, yy + 0.07 * u)], 2, _dim((0.38, 0.42, 0.45), night), smooth_it=False)
    for px in (lx + 0.06 * u, (lx + x0) / 2):        # bamboo poles
        _rect(ctx, px - 0.018 * u, top_l + 0.05 * u, 0.036 * u, g["gy"] - top_l - 0.05 * u, _dim((0.7, 0.58, 0.32), night), 2.5)
    try:
        rain = scene._raining()
    except Exception:
        rain = False
    if rain:                                            # drips from the front edge
        ctx.save()
        ctx.set_source_rgba(0.82, 0.88, 0.95, 0.7)
        ctx.set_line_width(max(1.5, 0.006 * u))
        for i in range(n * 2):
            xx = lx + (i + 0.5) * (x0 - lx) / (n * 2)
            y0 = top_l + (top_r - top_l) * (xx - lx) / max(1.0, x0 - lx) + 0.07 * u
            ph = (t * 1.6 + i * 0.37) % 1.0
            ctx.move_to(xx, y0 + ph * 0.9 * u)
            ctx.line_to(xx, y0 + ph * 0.9 * u + 0.05 * u)
            ctx.stroke()
        ctx.restore()


def _sign(ctx, what, x, y, w, h, u, t, night):
    """a tin sign with a picture of what is sold (no words: they would need the shop's real name)"""
    _rect(ctx, x, y, w, h, _dim((0.95, 0.88, 0.62), night), 2.5)
    cx, cy = x + w / 2, y + h / 2
    if what == "tea":
        _poly(ctx, [(cx - 0.07 * u, cy - 0.04 * u), (cx + 0.07 * u, cy - 0.04 * u), (cx + 0.05 * u, cy + 0.05 * u),
                    (cx - 0.05 * u, cy + 0.05 * u)])
        _fs(ctx, _dim((0.55, 0.32, 0.18), night), 2)
        for k in range(3):
            G.line(ctx, [(cx - 0.03 * u + k * 0.03 * u, cy - 0.06 * u),
                         (cx - 0.03 * u + k * 0.03 * u + 0.012 * u * math.sin(t * 1.3 + k), cy - 0.1 * u)], 2,
                   _dim((0.45, 0.4, 0.38), night))
    elif what == "sweets":
        for k in range(3):
            _ell(ctx, cx + (k - 1) * 0.06 * u, cy + 0.01 * u, 0.026 * u, 0.026 * u, _dim((0.97, 0.95, 0.88), night))
    elif what == "fish":
        _ell(ctx, cx, cy, 0.09 * u, 0.03 * u, _dim((0.6, 0.66, 0.72), night))
        _poly(ctx, [(cx + 0.08 * u, cy), (cx + 0.12 * u, cy - 0.03 * u), (cx + 0.12 * u, cy + 0.03 * u)])
        _fs(ctx, _dim((0.6, 0.66, 0.72), night), 1.5)
    elif what == "vegetables":
        _ell(ctx, cx - 0.04 * u, cy, 0.03 * u, 0.03 * u, _dim((0.85, 0.25, 0.2), night))
        _ell(ctx, cx + 0.04 * u, cy, 0.045 * u, 0.025 * u, _dim((0.45, 0.25, 0.55), night), 1.5, 0.4)
    elif what == "paan":
        _poly(ctx, [(cx, cy - 0.06 * u), (cx + 0.05 * u, cy), (cx, cy + 0.06 * u), (cx - 0.05 * u, cy)])
        _fs(ctx, _dim((0.35, 0.65, 0.3), night), 2)
    elif what == "tailor":
        G.line(ctx, [(cx - 0.06 * u, cy - 0.05 * u), (cx + 0.06 * u, cy + 0.05 * u)], 3, LINE)
        G.line(ctx, [(cx + 0.06 * u, cy - 0.05 * u), (cx - 0.06 * u, cy + 0.05 * u)], 3, LINE)
    else:
        for k in range(3):
            _rect(ctx, cx - 0.08 * u + k * 0.055 * u, cy - 0.04 * u, 0.045 * u, 0.08 * u, _dim(PACK[k], night), 1.5)


def _wheel(ctx, x, y, r, t, night, spin=0.0):
    _ell(ctx, x, y, r, r, _dim((0.3, 0.24, 0.18), night), 3)
    _ell(ctx, x, y, r * 0.8, r * 0.8, _dim((0.55, 0.4, 0.22), night), 1.5)
    for k in range(8):
        a = spin + k * math.pi / 4
        G.line(ctx, [(x, y), (x + r * 0.78 * math.cos(a), y + r * 0.78 * math.sin(a))], max(1.5, r * 0.07),
               _dim((0.42, 0.3, 0.16), night), smooth_it=False)
    _ell(ctx, x, y, r * 0.14, r * 0.14, _dim((0.25, 0.2, 0.15), night), 1.5)


def _foodcart_front(ctx, g, t, night):
    """the street-food cart (thela): a wooden box on two big spoked wheels, a striped canopy on thin poles, a stove
    with a tawa (parathas / a karai of ghugni), steam, steel pots, a stack of food, a painted panel"""
    x0, x1, w, u, gy = g["x0"], g["x1"], g["w"], g["u"], g["gy"]
    cy = gy - 0.62 * u                                   # the cart's top
    bx0, bx1 = x0 + 0.04 * w, x1 - 0.04 * w
    ctx.save()
    G.line(ctx, [(bx0 - 0.05 * u, cy + 0.08 * u), (bx0 - 0.35 * u, cy + 0.2 * u)], 0.025 * u, _dim((0.5, 0.35, 0.18), night))
    _rect(ctx, bx0, cy, bx1 - bx0, 0.34 * u, _dim((0.66, 0.36, 0.16), night), 3)      # the box
    _rect(ctx, bx0 + 0.04 * w, cy + 0.06 * u, (bx1 - bx0) - 0.08 * w, 0.22 * u, _dim((0.85, 0.62, 0.22), night), 2)
    for k in range(4):                                   # the painted panel: plates of food (no words)
        px = bx0 + 0.14 * w + k * 0.2 * w
        _ell(ctx, px, cy + 0.17 * u, 0.06 * u, 0.05 * u, _dim((0.96, 0.92, 0.82), night), 1.5)
        _ell(ctx, px, cy + 0.17 * u, 0.04 * u, 0.032 * u, _dim((0.85, 0.6, 0.25), night), 1)
    _wheel(ctx, bx0 + 0.2 * w, gy - 0.16 * u, 0.16 * u, t, night)
    _wheel(ctx, bx1 - 0.2 * w, gy - 0.16 * u, 0.16 * u, t, night)
    _rect(ctx, bx0 - 0.01 * w, cy - 0.025 * u, (bx1 - bx0) + 0.02 * w, 0.035 * u, _dim((0.8, 0.8, 0.82), night), 2)
    sx = bx0 + 0.28 * w                                  # the stove and its tawa
    _rect(ctx, sx - 0.13 * u, cy - 0.09 * u, 0.26 * u, 0.07 * u, _dim((0.55, 0.57, 0.6), night), 2)
    for k in range(5):
        fx = sx - 0.08 * u + k * 0.04 * u
        _ell(ctx, fx, cy - 0.1 * u, 0.012 * u, 0.02 * u + 0.006 * u * math.sin(t * 9 + k), (0.35, 0.55, 1.0), 0.5)
    _ell(ctx, sx, cy - 0.13 * u, 0.16 * u, 0.035 * u, _dim((0.22, 0.2, 0.2), night), 2)
    _ell(ctx, sx, cy - 0.14 * u, 0.1 * u, 0.02 * u, _dim((0.9, 0.72, 0.38), night), 1.5)   # a paratha on it
    G.line(ctx, [(sx + 0.16 * u, cy - 0.13 * u), (sx + 0.3 * u, cy - 0.1 * u)], 0.015 * u, _dim((0.25, 0.22, 0.2), night))
    _steam(ctx, sx, cy - 0.16 * u, u, t)
    for i in range(4):                                   # steel pots of fillings
        px = bx0 + 0.52 * w + i * 0.07 * w
        _rect(ctx, px, cy - 0.11 * u, 0.055 * w, 0.09 * u, _dim((0.78, 0.8, 0.84), night), 1.5)
        _ell(ctx, px + 0.0275 * w, cy - 0.11 * u, 0.0275 * w, 0.012 * u, _dim(PACK[i], night), 1)
    for k in range(6):                                   # a stack of parathas / puris
        _ell(ctx, bx1 - 0.12 * w, cy - 0.03 * u - k * 0.018 * u, 0.07 * u, 0.02 * u, _dim((0.88, 0.66, 0.32), night), 1)
    for px in (bx0 + 0.02 * w, bx1 - 0.02 * w):          # the canopy's front poles
        G.line(ctx, [(px, cy), (px, g["top"] + 0.12 * u)], 0.022 * u, _dim((0.55, 0.42, 0.22), night), smooth_it=False)
    top, lo = g["top"] + 0.02 * u, g["top"] + 0.16 * u   # the striped canopy with a scalloped edge
    cx0, cx1 = x0 - 0.06 * w, x1 + 0.06 * w
    n = 12
    for k in range(n):
        a_, b_ = cx0 + (cx1 - cx0) * k / n, cx0 + (cx1 - cx0) * (k + 1) / n
        _poly(ctx, [(a_ + 0.03 * w, top), (b_ + 0.03 * w, top), (b_, lo), (a_, lo)])
        _f(ctx, _dim((0.16, 0.38, 0.72) if k % 2 else (0.92, 0.94, 0.96), night))
        ctx.fill()
        ctx.new_path()
        ctx.arc((a_ + b_) / 2, lo, (b_ - a_) / 2, 0, math.pi)
        _f(ctx, _dim((0.16, 0.38, 0.72) if k % 2 else (0.92, 0.94, 0.96), night))
        ctx.fill()
    _poly(ctx, [(cx0 + 0.03 * w, top), (cx1 + 0.03 * w, top), (cx1, lo), (cx0, lo)])
    ctx.set_source_rgb(*LINE)
    ctx.set_line_width(2.5)
    ctx.stroke()
    if night > 0.2:                                      # a bulb under the canopy at night
        _glow(ctx, (x0 + x1) / 2, lo + 0.05 * u, 0.9 * u, (1.0, 0.85, 0.5), 0.4 * night)
        _ell(ctx, (x0 + x1) / 2, lo + 0.04 * u, 0.025 * u, 0.03 * u, (1.0, 0.95, 0.7), 1)
    ctx.restore()


def bus_plan(spec):
    """(owner, 15 Dec 2026 20:00) at a bus stop a bus comes in, stops at the stop, waits and goes on (its driver in
    the cab) - unless the part already has its own vehicles. TVTOON_BUS_STOP=0 turns it off."""
    sp = spec.get("setpiece") or {}
    if os.environ.get("TVTOON_BUS_STOP", "1") == "0" or sp.get("what") != "busstop" or spec.get("vehicles"):
        return
    end = _end(spec)
    if end < 8:
        return
    try:
        from tvtoon import vehicles as VH
        L = VH.Vehicle("p", "bus", 0.0, 0.5).length() * 0.62 * (1.0 - 0.22 * 0.5)
    except Exception:
        L = 2600.0
    stop = float(sp.get("x", 1600)) + 200
    t_in = min(2.5, end * 0.2)
    spec["vehicles"] = [{"id": "stopbus", "kind": "bus", "x": round(stop - 4200 - L / 2), "z": 0.5}]
    spec.setdefault("beats", []).extend([
        {"vehicle": "stopbus", "drive_to": round(stop), "at": round(t_in, 2), "sec": 3.2, "background": True},
        {"vehicle": "stopbus", "drive_to": round(stop + 5200 + L), "at": round(t_in + 3.2 + min(5.0, end * 0.3), 2),
         "sec": 5.0, "background": True}])


# what lies on each shop's counter
def _rig_v2():
    return os.environ.get("TVTOON_RIG_V2", "1") != "0"


def kettle_pose(g, t):
    """(kx, ky, ang, handle_x, handle_y, grip): the kettle's base, its tilt, the top of its handle and how firmly the
    seller holds it (RIG V2: he lifts it off the oven, pours into the glass, puts it back)"""
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    ox = x0 + (0.72 if _rig_v2() else 0.8) * w
    pour = _pour_phase(t)
    kx, ky, ang, grip = ox, cy - 0.16 * u, 0.0, 0.0
    if pour > 0:
        e = math.sin(math.pi * min(1.0, pour))
        if _rig_v2():
            e = G.ease(min(1.0, pour / 0.25)) if pour < 0.25 else (G.ease(min(1.0, (1.0 - pour) / 0.25)) if pour > 0.75 else 1.0)
            kx -= 0.12 * u * e
            ky -= 0.08 * u * e
            ang = -0.62 * (G.ease(min(1.0, max(0.0, (pour - 0.25) / 0.15))) if pour < 0.75 else e)
            grip = min(1.0, pour / 0.08, (1.0 - pour) / 0.08)
        else:
            ky -= 0.07 * u * e
            kx -= 0.03 * u * e
            ang = -0.6 * e
    r = 0.07 * u
    hx_l, hy_l = 0.0, -2.08 * r                          # the top of the handle in the kettle's own frame
    hx = kx + hx_l * math.cos(ang) - hy_l * math.sin(ang)
    hy = ky + hx_l * math.sin(ang) + hy_l * math.cos(ang)
    return kx, ky, ang, hx, hy, grip


def _goods_tea(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    ox = x0 + (0.72 if _rig_v2() else 0.8) * w
    _oven(ctx, ox, cy, u, t, night)
    pour = _pour_phase(t)
    kx, ky, ang, _hx, _hy, _g = kettle_pose(g, t)
    _kettle(ctx, kx, ky, (0.07 if _rig_v2() else 0.085) * u, ang, night)
    if 0.3 < pour < 0.75:                               # the stream of tea into the first glass
        sx_ = kx - 0.15 * u * math.cos(ang)
        sy_ = ky - 0.1 * u + 0.14 * u * math.sin(-ang)
        G.line(ctx, [(sx_, sy_), (sx_ - 0.004 * u, cy - 0.1 * u)], 0.011 * u, _dim((0.62, 0.38, 0.16), night), smooth_it=False)
    for i in range(3):                                  # tea glasses, the first under the spout
        gx = ox - 0.2 * u - i * 0.055 * w
        _poly(ctx, [(gx - 0.022 * u, cy - 0.11 * u), (gx + 0.022 * u, cy - 0.11 * u), (gx + 0.017 * u, cy - 0.03 * u),
                    (gx - 0.017 * u, cy - 0.03 * u)])
        _f(ctx, (0.88, 0.94, 1.0), 0.5)
        ctx.fill_preserve()
        ctx.set_line_width(1.5)
        _f(ctx, LINE)
        ctx.stroke()
        lvl = 0.6 if i else (0.2 + 0.6 * min(1.0, max(0.0, (pour - 0.3) / 0.45)) if pour > 0 else 0.6)
        _poly(ctx, [(gx - 0.019 * u, cy - 0.03 * u - 0.075 * u * lvl), (gx + 0.019 * u, cy - 0.03 * u - 0.075 * u * lvl),
                    (gx + 0.017 * u, cy - 0.035 * u), (gx - 0.017 * u, cy - 0.035 * u)])
        _f(ctx, _dim((0.72, 0.45, 0.2), night), 0.9)
        ctx.fill()
    for i in range(5):                                  # a stack of clay cups (bhar)
        bx = x0 + 0.14 * w + (i % 3) * 0.045 * w + (0.022 * w if i >= 3 else 0)
        by = cy - 0.03 * u - (0.06 * u if i >= 3 else 0)
        _poly(ctx, [(bx - 0.02 * u, by - 0.06 * u), (bx + 0.02 * u, by - 0.06 * u), (bx + 0.013 * u, by), (bx - 0.013 * u, by)])
        _fs(ctx, _dim((0.72, 0.42, 0.26), night), 1.5)
    _jar(ctx, x0 + 0.3 * w, cy - 0.03 * u, 0.08 * u, 0.12 * u, (0.9, 0.7, 0.35), night)
    if pour <= 0:
        _steam(ctx, ox - 0.1 * u, ky - 0.05 * u, u, t)


def _goods_sweets(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    case = (x0 + 0.06 * w, cy - 0.2 * u, 0.6 * w, 0.17 * u)  # a glass case with trays
    _rect(ctx, *case, _dim((0.55, 0.38, 0.2), night), 2.5)
    for row in range(2):
        for i in range(5):
            tx = case[0] + 0.02 * w + i * 0.115 * w
            ty = case[1] + 0.07 * u + row * 0.075 * u
            _rect(ctx, tx, ty, 0.1 * w, 0.012 * u, _dim((0.8, 0.8, 0.82), night), 1)
            kind = (i + row) % 3
            for j in range(3):
                sx = tx + 0.018 * w + j * 0.03 * w
                if kind == 0:                           # rosogolla
                    _ell(ctx, sx, ty - 0.012 * u, 0.014 * u, 0.013 * u, _dim((0.98, 0.96, 0.9), night), 1)
                elif kind == 1:                         # sandesh
                    _ell(ctx, sx, ty - 0.01 * u, 0.016 * u, 0.008 * u, _dim((0.95, 0.85, 0.6), night), 1)
                else:                                   # jilipi
                    ctx.new_path()
                    ctx.arc(sx, ty - 0.013 * u, 0.011 * u, 0, 2 * math.pi)
                    ctx.set_line_width(0.006 * u)
                    _f(ctx, _dim((0.98, 0.62, 0.15), night))
                    ctx.stroke()
    ctx.new_path()
    ctx.rectangle(*case)
    ctx.set_source_rgba(0.85, 0.93, 1.0, 0.22)
    ctx.fill()
    ox = x0 + 0.82 * w
    _oven(ctx, ox, cy, u, t, night)
    ctx.new_path()                                      # the big karai with syrup
    ctx.arc(ox, cy - 0.17 * u, 0.12 * u, 0, math.pi)
    ctx.close_path()
    _fs(ctx, _dim((0.3, 0.3, 0.32), night), 2.5)
    _ell(ctx, ox, cy - 0.17 * u, 0.12 * u, 0.02 * u, _dim((0.85, 0.6, 0.25), night), 1.5)
    _steam(ctx, ox, cy - 0.2 * u, u, t, 4)


def _goods_grocery(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    for i, col in enumerate(((0.95, 0.95, 0.9), (0.95, 0.8, 0.3), (0.85, 0.55, 0.3), (0.6, 0.45, 0.3))):
        sx = x0 + 0.08 * w + i * 0.16 * w             # open sacks on the counter: rice, dal, masoor, potatoes
        _poly(ctx, [(sx, cy - 0.03 * u), (sx - 0.01 * w, cy - 0.14 * u), (sx + 0.13 * w, cy - 0.14 * u), (sx + 0.12 * w, cy - 0.03 * u)])
        _fs(ctx, _dim((0.78, 0.68, 0.48), night), 2)
        _ell(ctx, sx + 0.06 * w, cy - 0.14 * u, 0.07 * w, 0.025 * u, _dim(col, night), 1.5)
        if i == 3:
            for k in range(4):
                _ell(ctx, sx + 0.025 * w + k * 0.025 * w, cy - 0.155 * u, 0.013 * w, 0.011 * u, _dim(col, night), 1)
    _balance(ctx, x0 + 0.78 * w, cy - 0.38 * u, u, t, night)
    _jar(ctx, x0 + 0.86 * w, cy - 0.03 * u, 0.07 * u, 0.13 * u, (0.95, 0.75, 0.3), night)


def _goods_paan(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    for k in range(9):                                  # the heap of betel leaves on a wet cloth
        _poly(ctx, [(x0 + 0.2 * w + (k % 3) * 0.04 * w, cy - 0.04 * u - (k // 3) * 0.02 * u),
                    (x0 + 0.24 * w + (k % 3) * 0.04 * w, cy - 0.07 * u - (k // 3) * 0.02 * u),
                    (x0 + 0.28 * w + (k % 3) * 0.04 * w, cy - 0.04 * u - (k // 3) * 0.02 * u)])
        _fs(ctx, _dim((0.3, 0.62 + 0.03 * (k % 3), 0.28), night), 1.2)
    for i in range(6):                                  # little tins
        _ell(ctx, x0 + 0.48 * w + i * 0.045 * w, cy - 0.05 * u, 0.018 * w, 0.025 * u,
             _dim((0.75, 0.72, 0.65) if i % 2 else (0.85, 0.75, 0.35), night), 1.2)
    _ell(ctx, x0 + 0.8 * w, cy - 0.06 * u, 0.04 * w, 0.035 * u, _dim((0.95, 0.95, 0.95), night))   # the lime pot
    _rect(ctx, x0 + 0.85 * w, cy - 0.3 * u, 0.08 * w, 0.12 * u, _dim((0.6, 0.75, 0.85), night), 2)   # a small mirror


def _goods_vegetables(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    heaps = [((0.3, 0.6, 0.25), "leaf"), ((0.72, 0.55, 0.3), "round"), ((0.85, 0.22, 0.18), "round"),
             ((0.42, 0.22, 0.5), "long"), ((0.35, 0.65, 0.3), "long"), ((0.95, 0.6, 0.15), "round")]
    for i, (col, sh) in enumerate(heaps):
        bx = x0 + 0.1 * w + i * 0.14 * w             # a basket each
        _poly(ctx, [(bx, cy - 0.03 * u), (bx - 0.01 * w, cy - 0.1 * u), (bx + 0.12 * w, cy - 0.1 * u), (bx + 0.11 * w, cy - 0.03 * u)])
        _fs(ctx, _dim((0.7, 0.55, 0.3), night), 1.8)
        for k in range(5):
            vx, vy = bx + 0.015 * w + (k % 3) * 0.035 * w, cy - 0.11 * u - (k // 3) * 0.025 * u
            if sh == "leaf":
                _ell(ctx, vx, vy, 0.025 * w, 0.03 * u, _dim(col, night), 1, 0.5)
            elif sh == "long":
                _ell(ctx, vx, vy, 0.03 * w, 0.014 * u, _dim(col, night), 1, 0.3)
            else:
                _ell(ctx, vx, vy, 0.016 * w, 0.016 * u, _dim(col, night), 1)
    _balance(ctx, x0 + 0.88 * w, cy - 0.4 * u, u, t, night)


def _goods_fish(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    _rect(ctx, x0 + 0.06 * w, cy - 0.05 * u, 0.62 * w, 0.03 * u, _dim((0.5, 0.55, 0.58), night), 1.5)   # the wet slab
    for i in range(6):
        fx, fy = x0 + 0.12 * w + i * 0.09 * w, cy - 0.065 * u
        _ell(ctx, fx, fy, 0.04 * w, 0.014 * u, _dim((0.62, 0.68, 0.72) if i % 2 else (0.75, 0.62, 0.45), night), 1.2)
        _poly(ctx, [(fx + 0.035 * w, fy), (fx + 0.055 * w, fy - 0.012 * u), (fx + 0.055 * w, fy + 0.012 * u)])
        _fs(ctx, _dim((0.55, 0.6, 0.65), night), 1)
        ctx.new_path()
        ctx.arc(fx - 0.028 * w, fy - 0.003 * u, 0.003 * u, 0, 2 * math.pi)
        _f(ctx, LINE)
        ctx.fill()
    bx = x0 + 0.78 * w                                  # the bonti (curved blade on its wooden foot)
    _rect(ctx, bx - 0.04 * w, cy - 0.04 * u, 0.12 * w, 0.015 * u, _dim((0.5, 0.35, 0.2), night), 1.5)
    ctx.new_path()
    ctx.move_to(bx, cy - 0.04 * u)
    ctx.curve_to(bx - 0.01 * w, cy - 0.12 * u, bx + 0.03 * w, cy - 0.16 * u, bx + 0.045 * w, cy - 0.17 * u)
    ctx.curve_to(bx + 0.03 * w, cy - 0.12 * u, bx + 0.02 * w, cy - 0.08 * u, bx + 0.02 * w, cy - 0.04 * u)
    ctx.close_path()
    _fs(ctx, _dim((0.72, 0.76, 0.8), night), 1.5)
    _rect(ctx, x0 + 0.85 * w, cy - 0.12 * u, 0.1 * w, 0.09 * u, _dim((0.85, 0.85, 0.9), night), 2)   # the ice box


def _goods_tailor(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    mx = x0 + 0.62 * w                                  # the sewing machine, its wheel turning
    ctx.new_path()
    ctx.move_to(mx - 0.12 * u, cy - 0.03 * u)
    ctx.line_to(mx - 0.12 * u, cy - 0.15 * u)
    ctx.curve_to(mx - 0.1 * u, cy - 0.2 * u, mx + 0.1 * u, cy - 0.2 * u, mx + 0.12 * u, cy - 0.15 * u)
    ctx.line_to(mx + 0.12 * u, cy - 0.11 * u)
    ctx.line_to(mx - 0.06 * u, cy - 0.11 * u)
    ctx.line_to(mx - 0.06 * u, cy - 0.03 * u)
    ctx.close_path()
    _fs(ctx, _dim((0.15, 0.15, 0.17), night), 2)
    wx, wy = mx + 0.13 * u, cy - 0.14 * u
    _ell(ctx, wx, wy, 0.035 * u, 0.035 * u, _dim((0.6, 0.6, 0.62), night), 1.5)
    a = t * 6.0
    G.line(ctx, [(wx, wy), (wx + 0.03 * u * math.cos(a), wy + 0.03 * u * math.sin(a))], 2, LINE, smooth_it=False)
    for i in range(4):                                  # folded cloth and a tape
        _rect(ctx, x0 + 0.08 * w + i * 0.03 * w, cy - 0.04 * u - i * 0.02 * u, 0.2 * w, 0.02 * u,
              _dim(((0.85, 0.3, 0.3), (0.3, 0.5, 0.8), (0.95, 0.85, 0.5), (0.4, 0.7, 0.45))[i], night), 1.2)
    G.line(ctx, [(x0 + 0.85 * w, cy - 0.04 * u), (x0 + 0.9 * w, cy - 0.02 * u), (x0 + 0.96 * w, cy - 0.05 * u)], 3,
           _dim((0.95, 0.85, 0.3), night))


def _goods_shop(ctx, g, t, night):
    x0, w, u, cy = g["x0"], g["w"], g["u"], g["counter"]
    for i in range(4):
        _jar(ctx, x0 + 0.12 * w + i * 0.12 * w, cy - 0.03 * u, 0.09 * w, 0.12 * u, PACK[(i + 2) % 6], night)
    for j in range(3):
        _rect(ctx, x0 + 0.72 * w, cy - 0.03 * u - (j + 1) * 0.045 * u, 0.15 * w, 0.043 * u, _dim(PACK[j], night), 1.5)


GOODS = {"tea": _goods_tea, "sweets": _goods_sweets, "grocery": _goods_grocery, "paan": _goods_paan,
         "vegetables": _goods_vegetables, "fish": _goods_fish, "tailor": _goods_tailor, "shop": _goods_shop}


def _hang_packets(ctx, g, t, night, bananas=True):
    x0, x1, w, u = g["x0"], g["x1"], g["w"], g["u"]
    for i, xx in enumerate((x0 + 0.12 * w, x0 + 0.2 * w, x0 + 0.28 * w)):
        sw = 0.01 * u * math.sin(t * 1.4 + i)
        for j in range(3):
            _rect(ctx, xx + sw * (j + 1) - 0.025 * u, g["beam"] + 0.02 * u + j * 0.07 * u, 0.05 * u, 0.06 * u,
                  _dim(PACK[(i + j) % 3 + (0 if i % 2 else 1)], night), 1.5)
    if bananas:
        bxx, byy = x1 - 0.16 * w, g["beam"] + 0.02 * u
        sw = 0.012 * u * math.sin(t * 1.1)
        G.line(ctx, [(bxx, byy), (bxx + sw, byy + 0.06 * u)], 2.5, _dim((0.35, 0.28, 0.15), night))
        for k in range(6):
            _ell(ctx, bxx + sw + (k % 3 - 1) * 0.022 * u, byy + 0.09 * u + (k // 3) * 0.04 * u, 0.014 * u, 0.035 * u,
                 _dim((0.92, 0.82, 0.25), night), 1.2, 0.3)


def _hang_baskets(ctx, g, t, night):
    x0, w, u = g["x0"], g["w"], g["u"]
    for i, xx in enumerate((x0 + 0.15 * w, x0 + 0.85 * w)):
        sw = 0.01 * u * math.sin(t * 1.2 + i)
        G.line(ctx, [(xx, g["beam"]), (xx + sw, g["beam"] + 0.1 * u)], 2, LINE)
        ctx.new_path()
        ctx.arc(xx + sw, g["beam"] + 0.1 * u, 0.06 * u, 0, math.pi)
        ctx.close_path()
        _fs(ctx, _dim((0.72, 0.56, 0.3), night), 2)


HANG = {"vegetables": _hang_baskets, "fish": _hang_baskets, "tailor": lambda c, g, t, n: None,
        "sweets": lambda c, g, t, n: _hang_packets(c, g, t, n, bananas=False)}


def _pour_phase(t, period=9.0, dur=3.2):
    """0 = the work rests; 0..1 = the seller reaches over (the kettle lifts and pours)"""
    p = (t + 2.0) % period
    return p / dur if p < dur else 0.0


def draw_bench(ctx, x, gy, seat_h, w, night=0.0):
    """a long wooden bench (benchi) under a sitter"""
    top = gy - seat_h
    L = max(w * 2.2, seat_h * 2.4)
    wood, dark = _dim((0.6, 0.42, 0.24), night), _dim((0.42, 0.28, 0.15), night)
    for lx in (x - L * 0.4, x + L * 0.4):
        _poly(ctx, [(lx - seat_h * 0.06, top), (lx + seat_h * 0.06, top), (lx + seat_h * 0.07, gy), (lx - seat_h * 0.07, gy)])
        _fs(ctx, dark, 2.5)
    _rect(ctx, x - L * 0.45, top + seat_h * 0.55, L * 0.9, seat_h * 0.05, dark)
    _rect(ctx, x - L / 2, top - seat_h * 0.08, L, seat_h * 0.12, wood, 3)
    G.line(ctx, [(x - L * 0.48, top - seat_h * 0.03), (x + L * 0.48, top - seat_h * 0.03)], 1.5,
           _dim((0.72, 0.55, 0.33), night), smooth_it=False)
    ctx.new_path()
    G.ellipse(ctx, x, gy, L * 0.52, seat_h * 0.05)
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.fill()


# ---------------------------------------------------------------------------------------- things standing alone
def draw_thing(ctx, scene, t, night):
    """a thing of the place, behind the people at its own depth (drawn before them)"""
    th = scene.thing
    from tvtoon import scene as SC
    from tvtoon import backgrounds as BG
    z = float(th.get("z", 0.32))
    u = 1000.0 * SC.SCALE * (1.0 - 0.22 * z)
    gy = BG.GROUND - 95.0 * z
    fn = THING_DRAW.get(th["what"])
    if fn:
        ctx.save()
        fn(ctx, float(th["x"]), gy, u, t, night)
        ctx.restore()


def _shadow(ctx, x, gy, rx, u):
    ctx.new_path()
    G.ellipse(ctx, x, gy, rx, 0.03 * u)
    ctx.set_source_rgba(0, 0, 0, 0.2)
    ctx.fill()


def _tubewell(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.35 * u, u)
    _rect(ctx, x - 0.3 * u, gy - 0.05 * u, 0.6 * u, 0.05 * u, _dim((0.65, 0.63, 0.6), night), 2)   # the cement platform
    _rect(ctx, x - 0.035 * u, gy - 0.55 * u, 0.07 * u, 0.5 * u, _dim((0.3, 0.42, 0.38), night), 2.5)   # the pipe
    _rect(ctx, x - 0.06 * u, gy - 0.66 * u, 0.12 * u, 0.13 * u, _dim((0.3, 0.42, 0.38), night), 2.5)   # the head
    _poly(ctx, [(x + 0.06 * u, gy - 0.6 * u), (x + 0.2 * u, gy - 0.56 * u), (x + 0.2 * u, gy - 0.53 * u), (x + 0.06 * u, gy - 0.55 * u)])
    _fs(ctx, _dim((0.3, 0.42, 0.38), night), 2)        # the spout
    ph = (t % 7.0)
    pump = math.sin(ph * 3.4) if ph < 3.0 else 0.0
    a = -0.35 + 0.35 * pump                            # the handle goes up and down now and then
    hx, hy = x - 0.05 * u, gy - 0.64 * u
    G.line(ctx, [(hx, hy), (hx - 0.42 * u * math.cos(a), hy + 0.42 * u * math.sin(a))], 0.03 * u, _dim((0.3, 0.42, 0.38), night),
           smooth_it=False)
    bx = x + 0.19 * u                                   # the bucket
    _poly(ctx, [(bx - 0.08 * u, gy - 0.2 * u), (bx + 0.08 * u, gy - 0.2 * u), (bx + 0.06 * u, gy - 0.05 * u), (bx - 0.06 * u, gy - 0.05 * u)])
    _fs(ctx, _dim((0.75, 0.77, 0.8), night), 2)
    if ph < 3.4:
        G.line(ctx, [(x + 0.2 * u, gy - 0.535 * u), (x + 0.198 * u, gy - 0.2 * u)], 0.018 * u, (0.75, 0.88, 1.0), smooth_it=False)


def _well(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.5 * u, u)
    _rect(ctx, x - 0.42 * u, gy - 0.42 * u, 0.84 * u, 0.42 * u, _dim((0.72, 0.42, 0.32), night), 2.5)
    for r in range(4):                                  # brick courses
        G.line(ctx, [(x - 0.42 * u, gy - r * 0.1 * u - 0.1 * u), (x + 0.42 * u, gy - r * 0.1 * u - 0.1 * u)], 1.5,
               _dim((0.55, 0.3, 0.22), night), smooth_it=False)
        for k in range(5):
            bx = x - 0.42 * u + (k + 0.5 * (r % 2)) * 0.18 * u
            G.line(ctx, [(bx, gy - r * 0.1 * u), (bx, gy - r * 0.1 * u - 0.1 * u)], 1.2, _dim((0.55, 0.3, 0.22), night), smooth_it=False)
    _ell(ctx, x, gy - 0.42 * u, 0.42 * u, 0.06 * u, _dim((0.6, 0.35, 0.27), night), 2.5)
    _ell(ctx, x, gy - 0.42 * u, 0.34 * u, 0.04 * u, (0.05, 0.05, 0.07), 1.5)
    for px in (x - 0.36 * u, x + 0.36 * u):             # the posts and the pulley
        _rect(ctx, px - 0.025 * u, gy - 1.05 * u, 0.05 * u, 0.63 * u, _dim((0.5, 0.36, 0.2), night), 2)
    _rect(ctx, x - 0.4 * u, gy - 1.08 * u, 0.8 * u, 0.04 * u, _dim((0.5, 0.36, 0.2), night), 2)
    _ell(ctx, x, gy - 1.0 * u, 0.05 * u, 0.05 * u, _dim((0.4, 0.4, 0.42), night))
    sw = 0.01 * u * math.sin(t * 0.9)
    G.line(ctx, [(x + 0.05 * u, gy - 1.0 * u), (x + 0.05 * u + sw, gy - 0.6 * u)], 1.5, LINE)
    _poly(ctx, [(x + 0.0 * u + sw, gy - 0.6 * u), (x + 0.1 * u + sw, gy - 0.6 * u), (x + 0.085 * u + sw, gy - 0.5 * u),
                (x + 0.015 * u + sw, gy - 0.5 * u)])
    _fs(ctx, _dim((0.7, 0.72, 0.75), night), 1.5)


def _shrine(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.5 * u, u)
    _rect(ctx, x - 0.45 * u, gy - 0.1 * u, 0.9 * u, 0.1 * u, _dim((0.8, 0.78, 0.72), night), 2)      # the plinth
    _rect(ctx, x - 0.32 * u, gy - 0.75 * u, 0.64 * u, 0.65 * u, _dim((0.95, 0.93, 0.88), night), 2.5)
    _poly(ctx, [(x - 0.36 * u, gy - 0.75 * u), (x, gy - 1.25 * u), (x + 0.36 * u, gy - 0.75 * u)])
    _fs(ctx, _dim((0.92, 0.9, 0.84), night), 2.5)      # the curved spire
    _ell(ctx, x, gy - 1.27 * u, 0.03 * u, 0.03 * u, _dim((0.9, 0.75, 0.25), night))
    ctx.new_path()                                      # the dark doorway, an arch
    ctx.move_to(x - 0.13 * u, gy - 0.1 * u)
    ctx.line_to(x - 0.13 * u, gy - 0.45 * u)
    ctx.arc(x, gy - 0.45 * u, 0.13 * u, math.pi, 2 * math.pi)
    ctx.line_to(x + 0.13 * u, gy - 0.1 * u)
    ctx.close_path()
    _fs(ctx, (0.12, 0.08, 0.08), 2)
    fl = 0.75 + 0.25 * math.sin(t * 9.0) * math.sin(t * 3.7)   # the lamp inside, flickering
    _ell(ctx, x, gy - 0.15 * u, 0.025 * u, 0.012 * u, _dim((0.72, 0.42, 0.26), night), 1)
    _ell(ctx, x, gy - 0.18 * u, 0.008 * u, 0.02 * u * fl, (1.0, 0.8, 0.3), 0)
    _glow(ctx, x, gy - 0.2 * u, 0.25 * u, (1.0, 0.7, 0.3), 0.35 * fl * (0.4 + night))
    for k in range(7):                                  # marigolds on the step
        _ell(ctx, x - 0.18 * u + k * 0.06 * u, gy - 0.11 * u, 0.02 * u, 0.018 * u, _dim((0.98, 0.6, 0.1), night), 1)
    px = x + 0.42 * u                                   # the flag on its bamboo pole
    G.line(ctx, [(px, gy), (px, gy - 1.5 * u)], 0.02 * u, _dim((0.7, 0.58, 0.32), night), smooth_it=False)
    wv = math.sin(t * 3.0)
    _poly(ctx, [(px, gy - 1.5 * u), (px + 0.25 * u, gy - 1.45 * u + 0.02 * u * wv), (px, gy - 1.38 * u)])
    _fs(ctx, _dim((0.98, 0.55, 0.1), night), 1.5)


def _busstop(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.8 * u, u)
    for px in (x - 0.7 * u, x + 0.7 * u):
        _rect(ctx, px - 0.025 * u, gy - 1.3 * u, 0.05 * u, 1.3 * u, _dim((0.45, 0.48, 0.5), night), 2)
    _rect(ctx, x - 0.72 * u, gy - 1.3 * u, 1.44 * u, 0.1 * u, _dim((0.6, 0.64, 0.66), night), 2)
    _poly(ctx, [(x - 0.85 * u, gy - 1.3 * u), (x + 0.85 * u, gy - 1.3 * u), (x + 0.78 * u, gy - 1.42 * u), (x - 0.78 * u, gy - 1.42 * u)])
    _fs(ctx, _dim((0.3, 0.5, 0.62), night), 2.5)
    _rect(ctx, x - 0.66 * u, gy - 1.2 * u, 1.32 * u, 0.7 * u, _dim((0.8, 0.82, 0.8), night), 1.5)   # the back panel
    draw_bench(ctx, x, gy, 0.26 * u, 0.4 * u, night)
    sx = x + 0.95 * u                                   # the sign on its pole: a bus
    G.line(ctx, [(sx, gy), (sx, gy - 1.25 * u)], 0.025 * u, _dim((0.45, 0.48, 0.5), night), smooth_it=False)
    _rect(ctx, sx - 0.12 * u, gy - 1.38 * u, 0.24 * u, 0.16 * u, _dim((0.2, 0.45, 0.75), night), 2)
    _rect(ctx, sx - 0.08 * u, gy - 1.34 * u, 0.16 * u, 0.07 * u, (0.95, 0.95, 0.95), 1)
    for k in (-0.05, 0.05):
        _ell(ctx, sx + k * u, gy - 1.265 * u, 0.012 * u, 0.012 * u, (0.95, 0.95, 0.95), 1)


def _lamppost(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.15 * u, u)
    G.line(ctx, [(x, gy), (x, gy - 1.9 * u)], 0.04 * u, _dim((0.3, 0.32, 0.34), night), smooth_it=False)
    G.line(ctx, [(x, gy - 1.85 * u), (x + 0.25 * u, gy - 1.92 * u)], 0.025 * u, _dim((0.3, 0.32, 0.34), night))
    _poly(ctx, [(x + 0.18 * u, gy - 1.92 * u), (x + 0.34 * u, gy - 1.92 * u), (x + 0.3 * u, gy - 1.86 * u), (x + 0.22 * u, gy - 1.86 * u)])
    _fs(ctx, _dim((0.3, 0.32, 0.34), night), 2)
    if night > 0.2:                                     # it flickers, moths round it
        fl = 1.0 if (int(t * 7) % 23) not in (3, 4) else 0.35
        _glow(ctx, x + 0.26 * u, gy - 1.84 * u, 0.9 * u, (1.0, 0.85, 0.55), 0.5 * night * fl)
        _ell(ctx, x + 0.26 * u, gy - 1.855 * u, 0.04 * u, 0.012 * u, (1.0, 0.95, 0.75), 0)
        for k in range(4):
            a = t * (3 + k) + k * 2
            mx, my = x + 0.26 * u + 0.12 * u * math.cos(a), gy - 1.78 * u + 0.08 * u * math.sin(a * 1.3)
            ctx.new_path()
            ctx.arc(mx, my, 0.006 * u, 0, 2 * math.pi)
            ctx.set_source_rgba(0.95, 0.92, 0.8, 0.8)
            ctx.fill()


def _haystack(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.55 * u, u)
    G.line(ctx, [(x, gy - 1.25 * u), (x, gy - 1.6 * u)], 0.03 * u, _dim((0.5, 0.38, 0.22), night), smooth_it=False)
    ctx.new_path()
    ctx.move_to(x - 0.5 * u, gy)
    ctx.curve_to(x - 0.58 * u, gy - 0.7 * u, x - 0.25 * u, gy - 1.25 * u, x, gy - 1.3 * u)
    ctx.curve_to(x + 0.25 * u, gy - 1.25 * u, x + 0.58 * u, gy - 0.7 * u, x + 0.5 * u, gy)
    ctx.close_path()
    _fs(ctx, _dim((0.85, 0.7, 0.35), night), 2.5)
    for k in range(14):                                 # straw strands, a few lifted by the wind
        a = -1.2 + k * 0.17
        sx, sy = x + 0.45 * u * math.sin(a), gy - 0.6 * u - 0.6 * u * math.cos(a) * 0.9
        G.line(ctx, [(sx, sy), (sx + 0.05 * u * math.sin(a) + 0.01 * u * math.sin(t * 2 + k), sy + 0.08 * u)], 1.5,
               _dim((0.7, 0.55, 0.25), night))


def _cart(ctx, x, gy, u, t, night):
    r = 0.36 * u
    _shadow(ctx, x, gy, 0.8 * u, u)
    _poly(ctx, [(x - 0.7 * u, gy - r - 0.05 * u), (x + 0.4 * u, gy - r - 0.05 * u), (x + 1.2 * u, gy - 0.05 * u),
                (x + 1.15 * u, gy - 0.02 * u), (x + 0.35 * u, gy - r + 0.02 * u), (x - 0.7 * u, gy - r + 0.02 * u)])
    _fs(ctx, _dim((0.6, 0.45, 0.25), night), 2.5)      # the bed and the shafts resting on the ground
    ctx.new_path()                                      # the arched mat roof
    ctx.move_to(x - 0.65 * u, gy - r - 0.05 * u)
    ctx.curve_to(x - 0.6 * u, gy - r - 0.55 * u, x + 0.3 * u, gy - r - 0.55 * u, x + 0.35 * u, gy - r - 0.05 * u)
    ctx.close_path()
    _fs(ctx, _dim((0.78, 0.66, 0.42), night), 2.5)
    _ell(ctx, x - 0.15 * u, gy - r, r, r, _dim((0.55, 0.38, 0.2), night), 3)   # the big wooden wheel
    _ell(ctx, x - 0.15 * u, gy - r, r * 0.82, r * 0.82, _dim((0.55, 0.38, 0.2), night), 2)
    for k in range(10):
        a = k * math.pi / 5
        G.line(ctx, [(x - 0.15 * u, gy - r), (x - 0.15 * u + r * 0.82 * math.cos(a), gy - r + r * 0.82 * math.sin(a))], 2.5,
               _dim((0.45, 0.3, 0.15), night), smooth_it=False)
    _ell(ctx, x - 0.15 * u, gy - r, 0.06 * u, 0.06 * u, _dim((0.4, 0.28, 0.15), night), 2)


def _postbox(ctx, x, gy, u, t, night):
    _shadow(ctx, x, gy, 0.15 * u, u)
    ctx.new_path()
    ctx.move_to(x - 0.12 * u, gy)
    ctx.line_to(x - 0.12 * u, gy - 0.75 * u)
    ctx.arc(x, gy - 0.75 * u, 0.12 * u, math.pi, 2 * math.pi)
    ctx.line_to(x + 0.12 * u, gy)
    ctx.close_path()
    _fs(ctx, _dim((0.85, 0.2, 0.15), night), 2.5)      # (a real post box is red: an object, not a thumbnail)
    _rect(ctx, x - 0.08 * u, gy - 0.72 * u, 0.16 * u, 0.02 * u, (0.1, 0.08, 0.08), 1)
    _rect(ctx, x - 0.07 * u, gy - 0.55 * u, 0.14 * u, 0.08 * u, _dim((0.95, 0.9, 0.75), night), 1.2)


def _bench(ctx, x, gy, u, t, night):
    draw_bench(ctx, x, gy, 0.26 * u, 0.45 * u, night)


THING_DRAW = {"tubewell": _tubewell, "well": _well, "shrine": _shrine, "busstop": _busstop, "lamppost": _lamppost,
              "haystack": _haystack, "cart": _cart, "postbox": _postbox, "bench": _bench}
