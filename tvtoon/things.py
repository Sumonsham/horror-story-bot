"""THE THINGS OF OUR STORIES, EACH WITH ITS OWN ENGINE (owner, 15 Dec 2026 20:50: "reality logic wise prottek tar
engine banan joto rokom lage horror r cartoon story bot theke dekhe ager golpo wise sob kichur").

Made from what the two bots' own stories use most (assets/script_drafts of both repos, counted 15 Dec 2026: doors 241,
tea 205, eating 163, boxes / chests 126, books / diaries 94+, phones 93, lamps lit and put out 99, blankets and beds 87+,
fire 85, cooking pots 63, drums 59, bells 52, money 51, umbrellas 14, brooms ...). Each USE is a small engine with real
logic: the object at its real size for the person who uses it, where it belongs (in the hand, on the floor, on a table,
beside him), and a pose script with contact (IK hands on the thing), its own motion (a door swings, a flame appears
when the match touches the wick, a lid opens on its hinge, a bell swings, steam rises) and an ending (put back, closed,
blown out, woken up):
  phone   ফোন করল / ফোন ধরল / ফোনে বলল / phone        the phone at the ear, the free hand talking a little
  read    চিঠি পড়ল / বই পড়ছে / ডায়েরি পড়ল / read      the open book / letter held in both hands, head down, pages turn
  write   লিখছে / লিখল / wrote / लिख                  the diary on the hand (or a table), the pen hand writing in lines
  eat     ভাত খেল / খেতে বসল / ate / खाना खा          a plate of rice in front of the sitter, the hand to the plate and the mouth
  door    দরজা খুলল / বন্ধ করল / টোকা / কড়া নাড়ল     a door beside him: the hand on the handle, the leaf swings (dark inside);
                                                       a knock = the fist taps it three times, the door shakes
  light   প্রদীপ / মোমবাতি / হারিকেন জ্বালাল          a match in the hand to the wick: the flame catches, the glow grows;
          নিভিয়ে দিল / নিভে গেল                       blown out: the flame shrinks to smoke
  sleep   শুয়ে পড়ল / ঘুমিয়ে / শুয়ে আছে / slept         a cot (khat) with a pillow; he lies on it under a blanket, eyes shut,
          ঘুম ভাঙল / জেগে উঠল / উঠে বসল               breathing; waking = he sits up
  box     বাক্স / সিন্দুক খুলল / opened the chest     a chest on the floor, he bends to it, the lid opens on its hinge (gold
                                                       glows inside when the story speaks of gold / jewels)
  drum    ঢোল / ঢাক বাজাল / played the drum            the drum at his waist, both hands strike in turn
  bell    ঘণ্টা বাজাল / rang the bell                  a hanging bell: the hand pulls, the bell swings
  sweep   ঝাঁট দিচ্ছে / broom                          the broom in both hands, swept side to side, dust puffs
  cook    রান্না করছে / রাঁধছে / cooking               a clay oven with fire, a pot steaming, the ladle stirring
  fire    আগুন জ্বালাল / আগুন জ্বলছে / bonfire          a fire of sticks on the ground: flames, sparks, glow
  money   টাকা গুনছে / counted the money              a bundle of notes in the hands, flicked one by one
  umbrella ছাতা মাথায় / ছাতা খুলল / umbrella          the umbrella OPEN over the head (not hanging shut)
TVTOON_THINGS=0 turns it all off; TVTOON_THING_<USE>=0 one of them."""
import math
import os
import re

D = math.radians
LINE = (0.12, 0.09, 0.07)
WOOD, WOOD_D = (0.55, 0.36, 0.2), (0.38, 0.24, 0.12)

USES = {   # use: (words, duration s, where: hand / floor / beside / waist / hang)
    "phone": (r"ফোন কর|ফোন ধর|ফোনে বল|ফোনে কথা|ফোন তুল|মোবাইলে কথা|মোবাইল কানে|on the phone|phoned|called (?:him|her)|"
              r"फोन किया|फोन पर|फ़ोन पर", 6.0),
    "read": (r"চিঠি পড়|চিঠিটা পড়|চিঠি খুলে|বই পড়|বইটা পড়|ডায়েরি পড়|ডায়েরিটা পড়|খাতা খুলে|খবরের কাগজ|পুঁথি পড়|"
             r"read the letter|reading the|read the diary|read the book|newspaper|पढ़ने लगा|पढ़ रहा|चिट्ठी पढ़|किताब पढ़", 5.0),
    "write": (r"লিখছ|লিখল|লিখতে লাগ|লিখে রাখ|লিখছিল|wrote|writing|लिख रहा|लिखने लगा|लिखा", 5.0),
    "eat": (r"ভাত খে|খেতে বস|খাবার খে|খাচ্ছিল|খাওয়া শুরু|মুড়ি খে|রুটি খে|ate (?:his|her|the) (?:food|rice|meal)|eating (?:his|her)|"
            r"खाना खा|खाने बैठ|रोटी खा", 6.0),
    "door_open": (r"দরজা খুল|দরজাটা খুল|দরজা ঠেলে|দরজা খোলা হল|opened the door|opens the door|दरवाज़ा खोल|दरवाजा खोल", 3.0),
    "door_close": (r"দরজা বন্ধ কর|দরজাটা বন্ধ|দরজা আটকে|closed the door|shut the door|दरवाज़ा बंद|दरवाजा बंद", 3.0),
    "knock": (r"টোকা|কড়া নাড়|দরজায় ধাক্কা|দরজায় ঘা|knock|खटखट|दस्तक", 2.6),
    "light": (r"প্রদীপ জ্বাল|প্রদীপটা জ্বাল|মোমবাতি জ্বাল|হারিকেন জ্বাল|লণ্ঠন জ্বাল|আলো জ্বাল|দেশলাই জ্বাল|সন্ধ্যা দি|"
              r"lit the lamp|lit a lamp|lit the candle|lit a candle|दीया जला|दिया जला|मोमबत्ती जला", 4.0),
    "blow_out": (r"নিভিয়ে দি|ফুঁ দিয়ে নিভ|blew out|put out the lamp|बुझा दि|बुझा दी", 3.0),
    "sleep": (r"শুয়ে পড়|শুয়ে ছিল|শুয়ে আছ|ঘুমিয়ে পড়|ঘুমিয়ে ছিল|ঘুমোচ্ছ|ঘুমাচ্ছ|ঘুমিয়ে আছ|went to sleep|was asleep|lay down|"
              r"sleeping|सो गया|सो रहा|सो गई|लेट गया", 7.0),
    "wake": (r"ঘুম ভাঙ|জেগে উঠ|ঘুম থেকে উঠ|উঠে বসল|woke up|wakes up|नींद खुल|जाग गया|जाग उठ", 3.0),
    "box": (r"বাক্স খুল|বাক্সটা খুল|সিন্দুক খুল|সিন্দুকটা খুল|পেটি খুল|ঝাঁপি খুল|opened the box|opened the chest|"
            r"संदूक खोल|बक्सा खोल", 4.0),
    "drum": (r"ঢোল বাজ|ঢাক বাজ|ঢোলক বাজ|ঢাকে কাঠি|played the drum|beating the drum|ढोल बजा|नगाड़ा बजा", 5.0),
    "bell": (r"ঘণ্টা বাজ|ঘণ্টা নাড়|ঘণ্টাটা বাজ|rang the bell|ringing the bell|घंटी बजा|घंटा बजा", 3.5),
    "sweep": (r"ঝাঁট দি|ঝাঁটা দি|ঝাড়ু দি|ঝাঁটা হাতে|swept the|sweeping|broom|झाड़ू लगा|झाड़ू दे", 5.0),
    "cook": (r"রান্না কর|রাঁধছ|রাঁধতে|রান্না চাপ|খুন্তি নাড়|cooking|was cooking|cooked|खाना बना|पका रही|पका रहा", 6.0),
    "fire": (r"আগুন জ্বাল|আগুন জ্বলছ|ধুনি জ্বাল|কাঠ জ্বাল|আগুন পোহা|bonfire|lit a fire|a fire burned|आग जला|अलाव", 6.0),
    "money": (r"টাকা গুন|টাকাগুলো গুন|নোট গুন|পয়সা গুন|counted the money|counting money|पैसे गिन|रुपये गिन", 4.5),
    "umbrella": (r"ছাতা মাথায়|ছাতা খুল|ছাতা ধরে|ছাতা হাতে|umbrella|छाता", 6.0),
}
RX = {k: re.compile(v[0], re.I) for k, v in USES.items()}
GOLD_RX = re.compile(r"সোনা|গয়না|মোহর|রত্ন|হীরে|ধনরত্ন|gold|jewel|treasure|सोना|गहने|खज़ाना|खजाना", re.I)


def on(use=None):
    if os.environ.get("TVTOON_THINGS", "1") == "0":
        return False
    return use is None or os.environ.get("TVTOON_THING_" + use.upper(), "1") != "0"


def cues(text):
    """the uses a clause names (for actions.py)"""
    t = str(text or "")
    return [u for u, rx in RX.items() if on(u) and rx.search(t)]


def _H(scene, cid):
    return scene.perf[cid].pp.P["H"] * scene.cscale(cid)


def setup(scene):
    scene.uses = []
    if not on():
        return
    gold = bool(GOLD_RX.search(str(scene.spec.get("part_text", ""))))
    for b in getattr(scene, "_ix_beats", []) or []:
        if b.get("kind") == "use" and b.get("who") in scene.perf and on(b.get("use")):
            u = dict(b)
            pf = scene.perf[u["who"]]
            H = _H(scene, u["who"])
            others = [p.x_at(u["t"]) for c, p in scene.perf.items() if c != u["who"] and not getattr(p, "extra", False)]
            x = pf.x_at(u["t"])
            u["side"] = 1.0 if not others or min(others, key=lambda o: abs(o - x)) >= x else -1.0
            u["x"] = x
            u["H"] = H
            u["gold"] = gold
            u.setdefault("sec", USES.get(u["use"], ("", 4.0))[1])
            if u["use"] in ("door_open", "door_close", "knock"):
                u["obj_x"] = x - u["side"] * 0.42 * H          # the door stands on his far side (he turns to it)
            elif u["use"] in ("box", "fire", "cook", "bell"):
                u["obj_x"] = x + u["side"] * (0.42 if u["use"] != "bell" else 0.2) * H
            elif u["use"] in ("light", "blow_out"):
                u["obj_x"] = x + u["side"] * 0.26 * H
            else:
                u["obj_x"] = x
            scene.uses.append(u)
    # a sleeper stays asleep until he wakes (or the part ends); a lit lamp stays lit; an opened door stays open
    for u in scene.uses:
        if u["use"] == "sleep":
            wk = next((w for w in scene.uses if w["use"] == "wake" and w["who"] == u["who"] and w["t"] > u["t"]), None)
            u["until"] = wk["t"] + 2.0 if wk else 1e9
            if wk:
                wk["sleep"] = u
        if u["use"] in ("light",):
            bo = next((w for w in scene.uses if w["use"] == "blow_out" and w["t"] > u["t"]), None)
            u["until"] = bo["t"] + 1.2 if bo else 1e9
            if bo:
                bo["obj_x"], bo["lamp"] = u["obj_x"], u
        if u["use"] in ("door_open", "door_close", "knock", "box", "fire", "cook", "bell"):
            u["until"] = 1e9


def _active(scene, cid, t):
    for u in getattr(scene, "uses", []) or []:
        if u["who"] == cid and u["t"] - 0.5 <= t <= u["t"] + u["sec"] + 0.6:
            yield u
    return


def _ramp(v, a, b):
    if v <= a:
        return 0.0
    if v >= b:
        return 1.0
    w = (v - a) / (b - a)
    return w * w * (3 - 2 * w)


def _ik(st, side, tx, ty, w, hand="fist"):
    if w <= 0.01:
        return
    st.setdefault("ik_world", {})[side] = (tx, ty, max(0.0, min(1.0, w)))
    st.setdefault("hands", {})[side] = hand


def _sleep_amount(scene, cid, t):
    for u in getattr(scene, "uses", []) or []:
        if u["who"] == cid and u["use"] == "sleep":
            down = _ramp(t, u["t"], u["t"] + 1.2)
            up = _ramp(t, u["until"] - 2.0, u["until"] - 0.6) if u["until"] < 1e8 else 0.0
            a = down * (1.0 - up)
            if a > 0:
                return a, u
    return 0.0, None


def apply(pf, st, t, scene, x):
    """the pose of a person using a thing (called from Perf.state)"""
    if not on() or not getattr(scene, "uses", None):
        return
    cid = pf.cid
    H = pf.pp.P["H"] * scene.cscale(cid)
    gy = scene.gy(cid)
    rot = st.setdefault("rot", {})
    face = st.setdefault("face", {})
    a_sl, u_sl = _sleep_amount(scene, cid, t)
    if a_sl > 0:                                               # lying on the cot: the scene turns the body
        st["lie"] = a_sl
        st["lie_dir"] = -u_sl["side"]
        st["lie_bed_h"] = 0.24 * H
        face["lid"] = min(face.get("lid", 1.0), 1.0 - 0.95 * a_sl)
        st.pop("walk", None)
        if os.environ.get("TVTOON_SLEEP_UP") != "0":           # (15 Dec 2026) on his back, face up, arms along the body
            st["side"] = {"d": u_sl["side"], "t": t, "mode": "stand", "emotion": None, "gesture": None,
                          "head_back": 0.0, "nod": 0.0}
            for k_ in ("back", "ik_world", "ik_arms", "ik_swapped", "front_arms"):
                st.pop(k_, None)
            st["hands"] = {"a": "relax", "b": "relax"}
            st["turn"] = 0.0
        return
    for u in _active(scene, cid, t):
        k = u["use"]
        v = t - u["t"]
        s = u["side"]
        sd = "b" if s > 0 else "a"
        od = "a" if sd == "b" else "b"
        w = _ramp(v, 0.0, 0.5) * (1.0 - _ramp(v, u["sec"], u["sec"] + 0.6))
        if w <= 0:
            continue
        if st.get("side"):                                    # (a thing is used in the front / 3/4 view: hands on it)
            st["side"] = False
            st.pop("walk", None)
        if k in ("read", "write", "drum", "eat"):              # two-handed in front of the body: square to the camera
            tgt_turn = 0.0
        else:
            tgt_turn = (-s if k in ("door_open", "door_close", "knock") else s) * 0.35
        st["turn"] = st.get("turn", 0.0) * (1 - w) + tgt_turn * w
        free = {"door_open": sd, "door_close": sd, "knock": sd, "phone": od, "bell": od, "light": od, "cook": od,
                "umbrella": od, "box": od, "eat": od, "money": od, "fire": od}.get(k)
        if free:                                               # the free arm rests by the side (no talking gesture)
            for b_ in ("uarm_", "farm_", "hand_"):
                if b_ + free in rot:
                    rot[b_ + free] *= (1.0 - w)
            st.setdefault("hands", {})[free] = "relax"
        if k == "phone":                                       # the phone at the ear
            _ik(st, sd, x + s * 0.07 * H, gy - 0.88 * H, w)
            rot["head"] = rot.get("head", 0.0) + s * D(6) * w
        elif k == "money":                                     # the bundle in one hand at the chest, flicked
            _ik(st, sd, x + s * 0.05 * H, gy - 0.64 * H + 0.006 * H * math.sin(v * 8), w)
            rot["head"] = rot.get("head", 0.0) + D(12) * w
        elif k == "read":
            bob = 0.008 * H * math.sin(v * 2.2)
            for side_ in ("a", "b"):                           # each hand on its own side of the book (no crossing)
                _ik(st, side_, x + (-1 if side_ == "a" else 1) * 0.1 * H, gy - 0.68 * H + bob, w, "open")
            rot["head"] = rot.get("head", 0.0) + D(12) * w      # (looking down at it)
        elif k == "write":
            line = (v * 1.6) % 1.0
            _ik(st, od, x - s * 0.02 * H, gy - 0.6 * H, w, "open")          # the diary on the palm
            _ik(st, sd, x + s * (0.02 + 0.09 * line) * H, gy - 0.64 * H + 0.006 * H * math.sin(v * 25), w)
            rot["head"] = rot.get("head", 0.0) + D(14) * w
        elif k == "eat":
            cyc = (v % 2.2) / 2.2                              # to the plate, a mouthful, to the mouth
            up = _ramp(cyc, 0.35, 0.6) * (1.0 - _ramp(cyc, 0.8, 1.0))
            sit = pf.sit_amount(t)[0] if hasattr(pf, "sit_amount") else 0.0
            plate_y = gy - (0.28 if sit > 0.5 else 0.5) * H
            mouth_y = gy - (0.86 - 0.24 * sit) * H
            _ik(st, sd, x + s * (0.12 - 0.06 * up) * H, plate_y + (mouth_y - plate_y) * up, w)
            rot["head"] = rot.get("head", 0.0) + D(8) * (1 - up) * w
        elif k in ("door_open", "door_close"):
            dx = u["obj_x"]
            _ik(st, od, dx + s * 0.05 * H, gy - 0.5 * H, w * (1.0 - _ramp(v, 2.2, 2.8)))
            st["face_obj"] = dx
        elif k == "knock":
            tap = abs(math.sin(min(v, 1.8) * math.pi * 3.3)) if v < 1.8 else 0.0
            _ik(st, od, u["obj_x"] + s * (0.05 + 0.05 * tap) * H, gy - 0.68 * H, w)
            st["face_obj"] = u["obj_x"]
        elif k in ("light", "blow_out"):
            ox = u["obj_x"]
            sit = pf.sit_amount(t)[0] if hasattr(pf, "sit_amount") else 0.0
            if k == "light":
                reach = _ramp(v, 0.3, 1.2) * (1.0 - _ramp(v, 2.6, 3.4))
                _ik(st, sd, ox - s * 0.03 * H, gy - (0.36 if sit < 0.5 else 0.2) * H, max(w * 0.4, reach))
                rot["spine"] = rot.get("spine", 0.0) + s * D(18) * reach * (1 - sit)
            else:
                rot["spine"] = rot.get("spine", 0.0) + s * D(14) * w
                face["mouth_o"] = max(face.get("mouth_o", 0.0), _ramp(v, 0.6, 1.0) * (1 - _ramp(v, 1.6, 2.0)))
        elif k == "box":
            bend = _ramp(v, 0.0, 0.8) * (1.0 - _ramp(v, u["sec"] - 0.4, u["sec"] + 0.4))
            rot["spine"] = rot.get("spine", 0.0) + s * D(26) * bend
            st["squash"] = st.get("squash", 0.0) - 0.12 * bend
            lid = u["obj_x"] + s * 0.02 * H
            _ik(st, sd, lid, gy - 0.22 * H - 0.1 * H * _ramp(v, 1.0, 1.8), bend)
        elif k == "drum":
            for side_, ph in ((sd, 0.0), (od, 0.5)):
                hit = abs(math.sin((v * 2.6 + ph) * math.pi))
                _ik(st, side_, x + (s if side_ == sd else -s) * 0.16 * H, gy - (0.52 - 0.05 * hit) * H, w, "open")
        elif k == "bell":
            pull = abs(math.sin(v * math.pi * 1.4)) if v < u["sec"] - 0.5 else 0.0
            _ik(st, sd, u["obj_x"], gy - (1.04 - 0.05 * pull) * H, w)
            st["face_obj"] = u["obj_x"]
        elif k == "sweep":
            sw = math.sin(v * math.pi * 1.6)
            _ik(st, sd, x + s * (0.12 + 0.12 * sw) * H, gy - 0.42 * H, w)
            _ik(st, od, x + s * (0.02 + 0.08 * sw) * H, gy - 0.62 * H, w)
            rot["spine"] = rot.get("spine", 0.0) + s * D(14) * w
        elif k == "cook":
            st_ = math.sin(v * math.pi * 1.2)
            ox = u["obj_x"]
            _ik(st, sd, ox - s * (0.04 - 0.05 * st_) * H, gy - 0.5 * H, w)
            rot["spine"] = rot.get("spine", 0.0) + s * D(10) * w
        elif k == "fire":                                       # warming a hand over it (the near hand)
            _ik(st, sd, u["obj_x"] - s * 0.14 * H, gy - 0.52 * H, w * 0.8, "open")
        elif k == "umbrella":
            _ik(st, sd, x + s * 0.06 * H, gy - 0.78 * H, w)


# ------------------------------------------------------------------------------------------------ drawings
def _poly(ctx, pts, col, lw, line=LINE, alpha=1.0):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(*col, alpha) if len(col) == 3 else ctx.set_source_rgba(*col)
    ctx.fill_preserve()
    ctx.set_line_width(lw)
    ctx.set_source_rgb(*line)
    ctx.stroke()


def _rect(ctx, x, y, w, h, col, lw):
    _poly(ctx, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, lw)


def _ell(ctx, x, y, rx, ry, col, lw, alpha=1.0, stroke=True):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(max(rx, 1e-3), max(ry, 1e-3))
    ctx.new_path()
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(*col, alpha)
    if stroke:
        ctx.fill_preserve()
        ctx.set_line_width(lw)
        ctx.set_source_rgb(*LINE)
        ctx.stroke()
    else:
        ctx.fill()


def _glow(ctx, x, y, r, col, a):
    import cairo
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *col, a)
    g.add_color_stop_rgba(1, *col, 0.0)
    ctx.set_source(g)
    ctx.new_path()
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()


def _flame(ctx, x, y, s, t, k=1.0):
    if k <= 0.02:
        return
    fl = 1.0 + 0.12 * math.sin(t * 17) + 0.08 * math.sin(t * 29)
    h = s * k * fl
    ctx.new_path()
    ctx.move_to(x, y - h)
    ctx.curve_to(x + s * 0.35 * k, y - h * 0.45, x + s * 0.3 * k, y, x, y)
    ctx.curve_to(x - s * 0.3 * k, y, x - s * 0.35 * k, y - h * 0.45, x, y - h)
    ctx.set_source_rgb(1.0, 0.62, 0.15)
    ctx.fill()
    _ell(ctx, x, y - h * 0.3, s * 0.12 * k, s * 0.22 * k, (1.0, 0.92, 0.55), 0, stroke=False)


def draw_door(ctx, x, gy, H, open_k, shake, lw, night=0.0):
    """a wooden door in its frame; open_k 0..1 swings the leaf inward (it narrows), dark behind it"""
    w, h = 0.5 * H, 1.15 * H
    x0 = x - w / 2 + shake
    dark = 0.6 * (1 - 0.3 * night)
    _rect(ctx, x0 - 0.05 * H, gy - h - 0.05 * H, w + 0.1 * H, h + 0.05 * H, tuple(c * 0.85 for c in WOOD_D), lw)
    _rect(ctx, x0, gy - h, w, h, (0.08, 0.07, 0.07), lw)        # the dark inside
    if open_k < 0.98:
        lw_ = w * (1.0 - 0.82 * open_k)
        _poly(ctx, [(x0, gy - h), (x0 + lw_, gy - h + 0.04 * H * open_k), (x0 + lw_, gy - 0.04 * H * open_k), (x0, gy)],
              tuple(c * dark / 0.6 for c in WOOD), lw)
        for k in range(1, 3):                                   # two panels
            yy = gy - h + k * h / 3
            ctx.new_path()
            ctx.move_to(x0 + 0.08 * lw_, yy)
            ctx.line_to(x0 + 0.92 * lw_, yy + 0.02 * H * open_k)
            ctx.set_line_width(lw * 0.7)
            ctx.set_source_rgb(*WOOD_D)
            ctx.stroke()
        ctx.new_path()                                          # one cel shadow down the hinge side of the leaf
        ctx.move_to(x0, gy - h)
        ctx.line_to(x0 + 0.22 * lw_, gy - h + 0.01 * H * open_k)
        ctx.line_to(x0 + 0.22 * lw_, gy - 0.01 * H * open_k)
        ctx.line_to(x0, gy)
        ctx.close_path()
        ctx.set_source_rgba(0, 0, 0, 0.16 + 0.2 * open_k)
        ctx.fill()
        ctx.new_path()                                          # the wood grain
        for k in range(5):
            gx = x0 + lw_ * (0.3 + 0.13 * k)
            ctx.move_to(gx, gy - h + 0.05 * H)
            ctx.curve_to(gx + 0.01 * H, gy - h * 0.6, gx - 0.01 * H, gy - h * 0.3, gx, gy - 0.05 * H)
        ctx.set_line_width(lw * 0.3)
        ctx.set_source_rgba(0.3, 0.18, 0.08, 0.35)
        ctx.stroke()
        _ell(ctx, x0 + 0.85 * lw_, gy - 0.5 * H, 0.018 * H, 0.018 * H, (0.8, 0.65, 0.3), lw * 0.6)   # the iron ring
    else:
        _rect(ctx, x0, gy - h, w * 0.18, h, tuple(c * 0.7 for c in WOOD), lw)


def draw_cot(ctx, x, gy, H, lw, night=0.0):
    """a village cot (khat): a wooden frame on four legs, woven top, a pillow at the head end"""
    L, bh = 1.15 * H, 0.24 * H
    x0 = x - L / 2
    for px in (x0 + 0.03 * H, x0 + L - 0.06 * H):
        _rect(ctx, px, gy - bh, 0.035 * H, bh, WOOD_D, lw)
    _rect(ctx, x0, gy - bh - 0.03 * H, L, 0.05 * H, WOOD, lw)
    ctx.save()
    ctx.new_path()
    ctx.rectangle(x0, gy - bh - 0.03 * H, L, 0.05 * H)
    ctx.clip()
    for k in range(int(L / (0.04 * H))):
        xx = x0 + k * 0.04 * H
        ctx.new_path()
        ctx.move_to(xx, gy - bh - 0.03 * H)
        ctx.line_to(xx + 0.03 * H, gy - bh + 0.02 * H)
        ctx.set_line_width(lw * 0.4)
        ctx.set_source_rgb(0.75, 0.62, 0.42)
        ctx.stroke()
    ctx.restore()


def draw_pillow(ctx, x, y, H, lw):
    _ell(ctx, x, y, 0.13 * H, 0.05 * H, (0.95, 0.94, 0.9), lw)


def draw_blanket(ctx, x0, x1, y, H, lw, t):
    """over a lying body, from the chest to the feet (world, after the person)"""
    br = 0.004 * H * math.sin(t * 1.6)
    pts = [(x0, y - 0.05 * H - br), (x0 + (x1 - x0) * 0.4, y - 0.08 * H - br), (x1, y - 0.05 * H), (x1 + 0.02 * H, y + 0.04 * H),
           (x0 - 0.01 * H, y + 0.04 * H)]
    _poly(ctx, pts, (0.35, 0.45, 0.62), lw)
    for k in range(1, 4):
        xx = x0 + (x1 - x0) * k / 4
        ctx.new_path()
        ctx.move_to(xx, y - 0.06 * H)
        ctx.line_to(xx + 0.02 * H, y + 0.03 * H)
        ctx.set_line_width(lw * 0.6)
        ctx.set_source_rgb(0.25, 0.32, 0.46)
        ctx.stroke()


def draw_chest(ctx, x, gy, H, lid_k, gold, lw, t):
    w, h = 0.36 * H, 0.2 * H
    x0 = x - w / 2
    if lid_k > 0.05 and gold:
        _glow(ctx, x, gy - h, 0.35 * H * lid_k, (1.0, 0.85, 0.35), 0.55 * lid_k)
    _rect(ctx, x0, gy - h, w, h, (0.45, 0.26, 0.14), lw)
    ctx.new_path()                                              # its shadow side and the planks
    ctx.rectangle(x0 + w * 0.8, gy - h, w * 0.2, h)
    ctx.set_source_rgba(0, 0, 0, 0.2)
    ctx.fill()
    for k in range(1, 4):
        ctx.new_path()
        ctx.move_to(x0, gy - h + k * h / 4)
        ctx.line_to(x0 + w, gy - h + k * h / 4)
        ctx.set_line_width(lw * 0.4)
        ctx.set_source_rgba(0.2, 0.1, 0.05, 0.5)
        ctx.stroke()
    for k in (0.25, 0.75):
        _rect(ctx, x0 + w * k - 0.012 * H, gy - h, 0.024 * H, h, (0.75, 0.62, 0.3), lw * 0.6)
    if lid_k > 0.05 and gold:                                   # coins inside
        for k in range(6):
            _ell(ctx, x0 + w * (0.15 + 0.14 * k), gy - h - 0.01 * H, 0.025 * H, 0.012 * H, (0.95, 0.78, 0.25), lw * 0.4)
    hy = 0.09 * H                                               # the lid on its back hinge
    ang = -lid_k * D(105)
    ctx.save()
    ctx.translate(x0, gy - h)
    ctx.rotate(ang * 0.0)
    ctx.restore()
    lift = hy * math.sin(-ang)
    back = hy * math.cos(-ang)
    _poly(ctx, [(x0, gy - h), (x0 + w, gy - h), (x0 + w, gy - h - max(back * 0.35, 0.0) - lift),
                (x0, gy - h - max(back * 0.35, 0.0) - lift)], (0.52, 0.3, 0.16), lw)
    _ell(ctx, x, gy - h + 0.03 * H, 0.02 * H, 0.025 * H, (0.8, 0.66, 0.3), lw * 0.5)   # the lock plate


def draw_lamp(ctx, x, gy, H, lit, t, lw, kind="diya"):
    if kind == "diya":
        _poly(ctx, [(x - 0.05 * H, gy - 0.025 * H), (x + 0.05 * H, gy - 0.025 * H), (x + 0.03 * H, gy), (x - 0.03 * H, gy)],
              (0.72, 0.42, 0.24), lw)
        wick = (x + 0.035 * H, gy - 0.03 * H)
    else:                                                       # a candle
        _rect(ctx, x - 0.015 * H, gy - 0.1 * H, 0.03 * H, 0.1 * H, (0.96, 0.95, 0.9), lw)
        wick = (x, gy - 0.1 * H)
    if lit > 0.02:
        _glow(ctx, wick[0], wick[1] - 0.03 * H, 0.45 * H * lit, (1.0, 0.75, 0.35), 0.4 * lit)
    _flame(ctx, wick[0], wick[1], 0.045 * H, t, lit)


def draw_smoke(ctx, x, y, H, t, k):
    for i in range(4):
        u = (t * 0.6 + i / 4.0) % 1.0
        _ell(ctx, x + math.sin(t * 2 + i) * 0.02 * H, y - u * 0.18 * H, 0.012 * H + 0.03 * H * u, 0.012 * H + 0.03 * H * u,
             (0.7, 0.7, 0.72), 0, alpha=0.4 * (1 - u) * k, stroke=False)


def draw_fire(ctx, x, gy, H, t, lw, k=1.0):
    for a in (-0.4, 0.3, -0.1, 0.5):                            # the sticks
        ctx.new_path()
        ctx.move_to(x - math.cos(a) * 0.14 * H, gy - 0.005 * H)
        ctx.line_to(x + math.cos(a) * 0.14 * H, gy - 0.04 * H)
        ctx.set_line_width(0.025 * H)
        ctx.set_source_rgb(0.32, 0.2, 0.12)
        ctx.stroke()
    _glow(ctx, x, gy - 0.1 * H, 0.9 * H * k, (1.0, 0.6, 0.25), 0.35 * k)
    for i, dx in enumerate((-0.06, 0.0, 0.06)):
        _flame(ctx, x + dx * H, gy - 0.03 * H, (0.18 + 0.05 * math.sin(t * 5 + i)) * H, t + i, k)
    for i in range(5):                                          # sparks
        u = (t * 0.7 + i / 5.0) % 1.0
        _ell(ctx, x + math.sin(i * 7 + t) * 0.08 * H, gy - 0.2 * H - u * 0.3 * H, 0.005 * H, 0.005 * H, (1.0, 0.8, 0.3), 0,
             alpha=1 - u, stroke=False)


def draw_oven(ctx, x, gy, H, t, lw, ladle=None):
    _poly(ctx, [(x - 0.17 * H, gy), (x + 0.17 * H, gy), (x + 0.14 * H, gy - 0.22 * H), (x - 0.14 * H, gy - 0.22 * H)],
          (0.68, 0.4, 0.24), lw)
    ctx.new_path()                                              # the clay's shadow side and cracks
    ctx.move_to(x + 0.08 * H, gy)
    ctx.line_to(x + 0.17 * H, gy)
    ctx.line_to(x + 0.14 * H, gy - 0.22 * H)
    ctx.line_to(x + 0.07 * H, gy - 0.22 * H)
    ctx.close_path()
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.fill()
    for (a, b) in (((-0.1, -0.15), (-0.06, -0.1)), ((0.05, -0.18), (0.09, -0.13))):
        ctx.new_path()
        ctx.move_to(x + a[0] * H, gy + a[1] * H)
        ctx.line_to(x + b[0] * H, gy + b[1] * H)
        ctx.set_line_width(lw * 0.5)
        ctx.set_source_rgba(0.3, 0.15, 0.08, 0.6)
        ctx.stroke()
    _ell(ctx, x, gy - 0.07 * H, 0.06 * H, 0.04 * H, (0.15, 0.08, 0.05), lw)
    _flame(ctx, x, gy - 0.05 * H, 0.05 * H, t)
    _ell(ctx, x, gy - 0.3 * H, 0.15 * H, 0.1 * H, (0.25, 0.24, 0.24), lw)        # the pot
    _ell(ctx, x, gy - 0.39 * H, 0.13 * H, 0.025 * H, (0.55, 0.42, 0.2), lw)
    for i in range(3):
        u = (t * 0.5 + i / 3.0) % 1.0
        _ell(ctx, x + math.sin(t + i) * 0.04 * H, gy - 0.42 * H - u * 0.2 * H, 0.02 * H + 0.03 * H * u,
             0.02 * H + 0.03 * H * u, (1, 1, 1), 0, alpha=0.35 * (1 - u), stroke=False)
    if ladle:
        hx, hy = ladle
        ctx.new_path()
        ctx.move_to(hx, hy)
        ctx.line_to(x + (hx - x) * 0.3, gy - 0.37 * H)
        ctx.set_line_width(0.012 * H)
        ctx.set_source_rgb(0.55, 0.55, 0.58)
        ctx.stroke()


def draw_bell(ctx, x, top, H, swing, lw):
    ctx.save()
    ctx.translate(x, top)
    ctx.rotate(swing)
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.line_to(0, 0.08 * H)
    ctx.set_line_width(lw)
    ctx.set_source_rgb(*LINE)
    ctx.stroke()
    _poly(ctx, [(-0.03 * H, 0.08 * H), (0.03 * H, 0.08 * H), (0.06 * H, 0.18 * H), (-0.06 * H, 0.18 * H)], (0.85, 0.66, 0.25), lw)
    _ell(ctx, 0, 0.19 * H, 0.015 * H, 0.015 * H, (0.7, 0.55, 0.2), lw * 0.5)
    ctx.restore()
    ctx.new_path()                                             # the rope from the beam
    ctx.move_to(x, top)
    ctx.line_to(x, top - 0.3 * H)
    ctx.set_line_width(lw * 0.8)
    ctx.set_source_rgb(0.55, 0.4, 0.25)
    ctx.stroke()


def in_hand(ctx, use, H, t, v, lw, gold=False):
    """the object in the hand (hand coordinates: grip at 0,0, +y away from the wrist)"""
    if use == "phone":
        _rect(ctx, -0.022 * H, -0.06 * H, 0.044 * H, 0.09 * H, (0.15, 0.15, 0.18), lw)
        _rect(ctx, -0.016 * H, -0.05 * H, 0.032 * H, 0.065 * H, (0.45, 0.65, 0.85), lw * 0.4)
    elif use == "read":
        turn = (v % 3.0) / 3.0
        _poly(ctx, [(-0.1 * H, -0.02 * H), (0.0, 0.0), (0.0, 0.11 * H), (-0.1 * H, 0.09 * H)], (0.97, 0.95, 0.88), lw)
        _poly(ctx, [(0.0, 0.0), (0.1 * H, -0.02 * H), (0.1 * H, 0.09 * H), (0.0, 0.11 * H)], (0.97, 0.95, 0.88), lw)
        for k in range(4):
            for sx in (-1, 1):
                yy = 0.02 * H + k * 0.02 * H
                ctx.new_path()
                ctx.move_to(sx * 0.015 * H, yy)
                ctx.line_to(sx * 0.085 * H, yy - 0.004 * H)
                ctx.set_line_width(lw * 0.4)
                ctx.set_source_rgb(0.4, 0.4, 0.45)
                ctx.stroke()
        if turn > 0.85:                                         # a page turning over
            k = (turn - 0.85) / 0.15
            _poly(ctx, [(0, 0), (0.1 * H * (1 - 2 * k), -0.02 * H), (0.1 * H * (1 - 2 * k), 0.09 * H), (0, 0.11 * H)],
                  (1.0, 0.98, 0.92), lw * 0.6)
    elif use == "write":
        ctx.new_path()
        ctx.move_to(0, -0.02 * H)
        ctx.line_to(0.012 * H, 0.06 * H)
        ctx.set_line_width(0.008 * H)
        ctx.set_source_rgb(0.2, 0.25, 0.55)
        ctx.stroke()
    elif use == "money":
        for k in range(5):
            ctx.save()
            ctx.rotate(-0.25 + 0.12 * k + (0.3 * math.sin(v * 8) if k == 4 else 0))
            _rect(ctx, -0.05 * H, 0.0, 0.1 * H, 0.045 * H, (0.55, 0.75, 0.55), lw * 0.5)
            ctx.restore()
    elif use == "umbrella":
        ctx.new_path()
        ctx.move_to(0, 0.03 * H)
        ctx.line_to(0, -0.42 * H)
        ctx.set_line_width(0.012 * H)
        ctx.set_source_rgb(0.2, 0.18, 0.18)
        ctx.stroke()
        pts = [(-0.34 * H, -0.34 * H)]
        for k in range(1, 8):
            a = math.pi + k * math.pi / 8
            pts.append((0.34 * H * math.cos(a), -0.42 * H + 0.12 * H * math.sin(a)))
        pts.append((0.34 * H, -0.34 * H))
        for k in range(6, -1, -1):
            pts.append((-0.34 * H + k * 0.68 * H / 6 + 0.0, -0.34 * H + (0.02 * H if k % 2 else 0)))
        _poly(ctx, pts, (0.12, 0.12, 0.15), lw)
    elif use == "drum":
        pass


def draw_world(ctx, scene, t, lw_k=0.004, layer="back"):
    """the things that stand in the place (door, cot, chest, oven, fire, bell, lamp): 'back' before the people,
    'front' after them (the blanket over a sleeper, the plate)"""
    if not on() or not getattr(scene, "uses", None):
        return
    night = scene._night(t) if hasattr(scene, "_night") else 0.0
    for u in scene.uses:
        k = u["use"]
        H, cid = u["H"], u["who"]
        gy = scene.gy(cid)
        lw = H * lw_k
        v = t - u["t"]
        x = u["obj_x"]
        if layer == "back":
            if k in ("door_open", "door_close", "knock") and t > u["t"] - 3.0:
                if k == "door_open":
                    ok = _ramp(v, 0.7, 2.0)
                elif k == "door_close":
                    ok = 1.0 - _ramp(v, 0.7, 1.8)
                else:
                    ok = 0.0
                shake = 0.004 * H * math.sin(v * 60) if (k == "knock" and 0 < v < 1.8) else 0.0
                draw_door(ctx, x, gy, H, ok, shake, lw, night)
            elif k == "sleep" and t > u["t"] - 3.0:
                draw_cot(ctx, u["x"], gy, H, lw, night)
                draw_pillow(ctx, u["x"] + u["side"] * 0.42 * H * -1, gy - 0.29 * H, H, lw)
            elif k == "box":
                draw_chest(ctx, x, gy, H, _ramp(v, 1.0, 2.0), u.get("gold"), lw, t)
            elif k == "cook":
                draw_oven(ctx, x, gy, H, t, lw)
            elif k == "fire":
                draw_fire(ctx, x, gy, H, t, lw, _ramp(v, -0.5, 0.8) if v < 2 else 1.0)
            elif k == "bell":
                sw = 0.35 * math.sin(v * math.pi * 1.4) * (1 - _ramp(v, u["sec"] - 0.5, u["sec"] + 0.5)) if v > 0.4 else 0.0
                draw_bell(ctx, x, gy - 1.18 * H, H, sw, lw)
            elif k in ("light", "blow_out") and "lamp" not in u:
                lit = _ramp(v, 1.2, 1.8) if k == "light" else 1.0
                if k == "light" and u.get("until", 1e9) < 1e8:
                    lit *= 1.0 - _ramp(t, u["until"] - 1.2, u["until"] - 0.5)
                sit = scene.perf[cid].sit_amount(t)[0] if hasattr(scene.perf[cid], "sit_amount") else 0.0
                draw_lamp(ctx, x, gy - (0.44 * H if scene.spec.get("table") else 0.0) * 0 , H, lit, t, lw)
                if k == "light" and u.get("until", 1e9) < 1e8 and t > u["until"] - 1.2:
                    draw_smoke(ctx, x + 0.035 * H, gy - 0.05 * H, H, t, 1.0 - _ramp(t, u["until"], u["until"] + 2.5))
        else:
            if k == "sleep":
                a, uu = _sleep_amount(scene, cid, t)
                if a > 0.6:
                    x0, x1 = u["x"] - 0.1 * H * u["side"], u["x"] + 0.55 * H * u["side"]
                    draw_blanket(ctx, min(x0, x1), max(x0, x1), gy - 0.29 * H, H, lw, t)
            elif k == "eat" and u["t"] - 0.5 <= t <= u["t"] + u["sec"] + 0.6:
                sit = scene.perf[cid].sit_amount(t)[0] if hasattr(scene.perf[cid], "sit_amount") else 0.0
                py = gy - (0.27 if sit > 0.5 else 0.49) * H
                px = scene.perf[cid].x_at(t) + u["side"] * 0.14 * H
                _ell(ctx, px, py, 0.09 * H, 0.02 * H, (0.85, 0.86, 0.88), lw)          # the plate
                _ell(ctx, px, py - 0.012 * H, 0.05 * H, 0.018 * H, (0.98, 0.97, 0.93), lw * 0.5)   # rice
                _ell(ctx, px + 0.05 * H, py - 0.006 * H, 0.02 * H, 0.01 * H, (0.9, 0.7, 0.2), lw * 0.4)   # dal
            elif k == "drum" and u["t"] - 0.5 <= t <= u["t"] + u["sec"] + 0.6:
                px = scene.perf[cid].x_at(t)
                _poly(ctx, [(px - 0.14 * H, gy - 0.58 * H), (px + 0.14 * H, gy - 0.58 * H), (px + 0.14 * H, gy - 0.44 * H),
                            (px - 0.14 * H, gy - 0.44 * H)], (0.75, 0.3, 0.2), lw)
                for sx in (-1, 1):
                    _ell(ctx, px + sx * 0.14 * H, gy - 0.51 * H, 0.02 * H, 0.07 * H, (0.93, 0.88, 0.75), lw)
                ctx.new_path()
                ctx.move_to(px - 0.14 * H, gy - 0.58 * H)
                ctx.line_to(px - 0.04 * H, gy - 0.9 * H)
                ctx.line_to(px + 0.14 * H, gy - 0.58 * H)
                ctx.set_line_width(lw)
                ctx.set_source_rgb(0.5, 0.35, 0.2)
                ctx.stroke()
            elif k == "sweep" and u["t"] - 0.5 <= t <= u["t"] + u["sec"] + 0.6:
                sw = math.sin(v * math.pi * 1.6)
                px = scene.perf[cid].x_at(t) + u["side"] * (0.12 + 0.12 * sw) * H
                for i in range(7):                              # the broom's head on the ground
                    ctx.new_path()
                    ctx.move_to(px, gy - 0.12 * H)
                    ctx.line_to(px + u["side"] * (0.05 + 0.015 * i) * H, gy)
                    ctx.set_line_width(lw * 0.8)
                    ctx.set_source_rgb(0.72, 0.6, 0.35)
                    ctx.stroke()
                ctx.new_path()
                ctx.move_to(px, gy - 0.12 * H)
                ctx.line_to(scene.perf[cid].x_at(t) + u["side"] * 0.07 * H, gy - 0.6 * H)
                ctx.set_line_width(0.012 * H)
                ctx.set_source_rgb(0.5, 0.36, 0.2)
                ctx.stroke()
                if abs(sw) > 0.8:
                    _ell(ctx, px + u["side"] * 0.12 * H, gy - 0.03 * H, 0.05 * H, 0.025 * H, (0.75, 0.68, 0.55), 0,
                         alpha=0.4, stroke=False)


def foley_events(scene):
    """the things' own sounds, on the frames where they happen: [(t, kind, gain)]"""
    ev = []
    if not on():
        return ev
    for u in getattr(scene, "uses", []) or []:
        t0, k, sec = u["t"], u["use"], u["sec"]
        if k == "door_open" or k == "door_close":
            ev.append((t0 + 0.7, "door", 1.0))
            if k == "door_close":
                ev.append((t0 + 1.8, "thud", 0.7))
        elif k == "knock":
            for i in range(3):
                ev.append((t0 + 0.15 + i * 0.6 / 1.0 * 0.5, "knock", 1.0))
        elif k == "light":
            ev.append((t0 + 1.0, "match", 1.0))
            ev.append((t0 + 1.25, "whoosh", 0.6))
        elif k == "blow_out":
            ev.append((t0 + 0.7, "blow", 0.9))
        elif k == "box":
            ev.append((t0 + 1.0, "creak_short", 0.9))
            if u.get("gold"):
                for i in range(4):
                    ev.append((t0 + 1.6 + 0.12 * i, "clink", 0.6))
        elif k == "drum":
            tt = t0 + 0.3
            i = 0
            while tt < t0 + sec:
                ev.append((tt, "drum_hi" if i % 2 else "drum", 1.0))
                tt += 0.19
                i += 1
        elif k == "bell":
            tt = t0 + 0.5
            while tt < t0 + sec - 0.5:
                ev.append((tt, "bell", 1.0))
                tt += 0.72
        elif k == "sweep":
            tt = t0 + 0.4
            while tt < t0 + sec:
                ev.append((tt, "sweep", 0.8))
                tt += 0.625
        elif k == "fire":
            import random as _r
            rr = _r.Random(int(t0 * 100))
            tt = t0
            while tt < t0 + sec + 6:
                ev.append((tt, "crackle", 0.5 + 0.5 * rr.random()))
                tt += 0.12 + 0.4 * rr.random()
        elif k == "cook":
            tt = t0
            while tt < t0 + sec:
                ev.append((tt, "bubble", 0.5))
                tt += 0.33
        elif k == "money":
            tt = t0 + 0.4
            while tt < t0 + sec:
                ev.append((tt, "rustle", 0.6))
                tt += 0.4
        elif k == "read":
            ev.append((t0 + 0.4, "rustle", 0.8))
            tt = t0 + 2.6
            while tt < t0 + sec:
                ev.append((tt, "rustle", 0.6))
                tt += 3.0
        elif k == "write":
            tt = t0 + 0.6
            while tt < t0 + sec:
                ev.append((tt, "scratch", 0.5))
                tt += 0.3
        elif k == "eat":
            tt = t0 + 1.3
            while tt < t0 + sec:
                ev.append((tt, "clink_soft", 0.5))
                tt += 2.2
        elif k == "sleep":
            tt = t0 + 2.0
            end = min(u.get("until", t0 + 20), t0 + 30)
            while tt < end:
                ev.append((tt, "breath", 0.35))
                tt += 3.8
    for d in getattr(scene, "drinks", []) or []:                # (furniture.py) the sip of tea
        ev.append((d["t"] + 1.45, "sip", 0.7))
        ev.append((d["t"] + 3.3, "clink_soft", 0.6))
    return ev


def draw_held(ctx, scene, cid, Wd, m_cam, t, st=None):
    """what this person holds for a use (phone, book, pen, notes, open umbrella)"""
    if not on() or not isinstance(Wd, dict):
        return
    for u in _active(scene, cid, t):
        if u["use"] not in ("phone", "read", "write", "money", "umbrella"):
            continue
        v = t - u["t"]
        if v < 0.1 or v > u["sec"] + 0.4:
            continue
        sd = "b" if u["side"] > 0 else "a"
        hand = ((st or {}).get("ik_swapped") or {}).get(sd, sd)     # (the arm nearest the thing took it)
        m = Wd.get("hand_" + hand)
        if m is None:
            continue
        pp = scene.perf[cid].pp
        ctx.save()
        ctx.set_matrix(m.multiply(m_cam))
        ctx.translate(0, pp.P.get("hand", pp.P["head_h"] * 0.4) * 0.55)
        H = pp.P["H"]
        if u["use"] in ("umbrella", "phone"):                  # upright in the world, whichever hand holds it
            mh = Wd.get("hand_" + hand)
            ctx.set_matrix(m_cam)
            hx_, hy_ = mh.transform_point(0, pp.P.get("hand", 20) * 0.5)
            Hw = pp.P["H"] * scene.cscale(cid)
            ctx.translate(hx_, hy_)
            if u["use"] == "phone":
                ctx.rotate(-0.25 if hand == "b" else 0.25)
            in_hand(ctx, u["use"], Hw, t, v, Hw * 0.003)
            ctx.restore()
            continue
        if u["use"] == "read":                                 # the open book / letter held upright in BOTH hands
            ma = Wd.get("hand_a")
            mb = Wd.get("hand_b")
            if ma is not None and mb is not None:
                ctx.set_matrix(m_cam)
                pa = ma.transform_point(0, pp.P.get("hand", 20) * 0.5)
                pb = mb.transform_point(0, pp.P.get("hand", 20) * 0.5)
                cx_, cy_ = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
                Hw = pp.P["H"] * scene.cscale(cid)
                ctx.translate(cx_, cy_ - 0.05 * Hw)
                in_hand(ctx, "read", Hw, t, v, Hw * 0.003)
                ctx.restore()
                continue
        in_hand(ctx, u["use"], H, t, v, pp.P["lw"] * 0.8, u.get("gold"))
        if u["use"] == "write":                                # the diary on the other palm
            m2 = Wd.get("hand_" + ("a" if sd == "b" else "b"))
            if m2 is not None:
                ctx.set_matrix(m2.multiply(m_cam))
                ctx.translate(0, pp.P.get("hand", pp.P["head_h"] * 0.4) * 0.5)
                _rect(ctx, -0.07 * H, -0.02 * H, 0.14 * H, 0.1 * H, (0.97, 0.95, 0.88), pp.P["lw"] * 0.8)
        ctx.restore()
