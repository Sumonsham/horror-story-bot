"""FLIGHT AND THE SKY (owner, 2 Dec 2026: "golpe bolche Hanuman akash e jachhe surjo ke khete - takey haoate ura
dekhabe, megh periye haoa te ure akash e jachhe ... Gopal bhar paa matite thakche na, haoa te vasche").

What the story says about the air is now acted:

  * the SKY as a place - "open sky high above the earth", "among the clouds", "আকাশে", "মেঘের ওপরে" - is its own
    world (SkyWorld): no road, no ground, a sea of clouds below, clouds streaming past. Everyone in it is in the AIR:
    they hover (a gentle bob, the legs hanging, a small cloud under the feet) and nobody stands on an invisible floor.
  * TAKE-OFF - "এক লাফে আকাশে উঠল", "উড়ে গেল", "leapt into the sky", "flew off": a crouch, the leap, the body
    stretched, arms up, and up out of the top of the picture; the shadow shrinks away below.
  * FLIGHT - in the sky, "উড়ে চলল", "ছুটে চলল", "এগিয়ে চলল", "flew": the classic flying pose (the body laid
    forward into the flight, the leading fist out, legs together, the hair and the clothes streaming back) while the
    clouds rush past the other way and speed lines trail behind.
  * LANDING - "আকাশ থেকে নেমে এল", "landed": down from above the picture, a landing squash, the shadow growing
    under the feet as they come down.

Switch: TVTOON_FLIGHT=0 turns all of it off (the old behaviour)."""
import math
import os
import random
import re

import cairo

from tvtoon import geom as G

ON = os.environ.get("TVTOON_FLIGHT", "1") != "0"

# ----------------------------------------------------------------------------------------------- the words
SKY_WORDS = ("sky", "skies", "clouds", "cloud", "mid-air", "midair", "in the air", "above the earth", "celestial",
             "heavens", "heavenly", "devaloka", "devlok", "swarga", "svarga", "heaven", "outer space", "space",
             "আকাশ", "মেঘ", "শূন্যে", "মহাশূন্য", "স্বর্গ", "দেবলোক", "অন্তরীক্ষ", "আসমান", "आसमान", "आकाश", "बादल",
             "अंतरिक्ष", "स्वर्ग", "देवलोक")
# a place on the ground that only HAS a sky above it ("a courtyard under the open sky") is not the sky
GROUND_WORDS = ("courtyard", "yard", "village", "road", "street", "field", "garden", "house", "hut", "room", "hall",
                "court", "throne", "temple", "ashram", "forest", "jungle", "river", "pond", "ghat", "tree", "market",
                "palace hall", "kitchen", "bedroom", "door", "roof", "terrace", "balcony", "mountain top", "hill",
                "kailash", "kailasa", "battlefield", "shore", "beach", "city", "school", "station", "under the",
                "beneath", "উঠোন", "উঠান", "গ্রাম", "রাস্তা", "মাঠ", "বাগান", "বাড়ি", "ঘর", "দরবার", "মন্দির", "আশ্রম",
                "জঙ্গল", "নদী", "পুকুর", "গাছ", "বাজার", "ছাদ", "পাহাড়", "কৈলাস", "आंगन", "गाँव", "गांव", "सड़क",
                "बगीचा", "घर", "दरबार", "मंदिर", "आश्रम", "जंगल", "नदी", "पेड़", "छत", "पहाड़", "कैलाश")


def is_sky(text):
    """a place text that IS the sky (not a place on the ground under it)"""
    t = " " + str(text or "").lower() + " "
    if not ON:
        return False
    if not any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) if w.isascii() else w in t for w in SKY_WORDS):
        return False
    if any((re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) if w.isascii() else w in t) for w in GROUND_WORDS):
        return False
    return True


_SKYW = r"(আকাশ|শূন্য|মেঘ|অন্তরীক্ষ|উপরে|ওপরে|উঁচুতে|sky|air|cloud|heaven|above|upward|upwards|आसमान|आकाश|बादल|ऊपर|हवा में)"
_UP = r"(লাফ|লাফিয়ে|উঠল|উঠলেন|উঠে|উঠলো|উড়|ভেদ|চিরে|চিড়ে|ছুট|jump|leap|leapt|rose|rise|soar|shot up|launch|ascend|कूद|छलांग|उड़|उठ)"
TAKEOFF_RX = re.compile(
    r"(উড়ে (গেল|গেলেন|চলল|চললেন|উঠল|উঠলেন|পালাল)|উড়াল দি|উড়ান দি|আকাশে উড়|আকাশ ভেদ|মেঘ ভেদ|মেঘের বুক|শূন্যে লাফ|শূন্যে উঠ|"
    r"flew (up|off|away|into)|took off|takes off|soared|soars|leapt into the (sky|air)|leaped into the (sky|air)|"
    r"jumped into the (sky|air)|shot (up )?into the sky|launched (himself |herself )?into the (sky|air)|rose into the (sky|air)|"
    r"उड़ (गया|गई|गए|चला|चली)|आसमान में उड़|आकाश में उड़|हवा में उड़)", re.I)
LAND_RX = re.compile(
    r"((আকাশ|শূন্য|মেঘ|ওপর|উপর)[^।.!?]{0,40}(নেমে|নামল|নামলেন|পড়ল|পড়লেন|পড়লো)|উড়ে এসে|অবতরণ|"
    r"landed|lands on|came down from the (sky|air|clouds)|descended from|swooped down|floated down|flew down|"
    r"(आसमान|आकाश|बादल)[^।.!?]{0,30}(उतर|नीचे)|उतर आ)", re.I)
CRUISE_RX = re.compile(
    r"(উড়|ছুটে চল|এগিয়ে চল|এগিয়ে চলেছে|পেরিয়ে|অগ্রযাত্রা|বিদ্যুৎবেগ|গতিতে|ওড়ার|বাতাস চিরে|"
    r"fly|flies|flying|flew|soar|zoom|speeding|races|raced|rushes|rushed|across the sky|through the clouds|"
    r"उड़|उड़ान|तेज़ी से|बढ़ता)", re.I)


def flight_cue(text, sky=False):
    """'takeoff' / 'land' / 'cruise' / None for one narrated sentence (or the writer's action note)"""
    if not ON:
        return None
    t = str(text or "")
    if LAND_RX.search(t):
        return "land"
    if TAKEOFF_RX.search(t):
        return "cruise" if sky else "takeoff"
    if re.search(_UP, t, re.I) and re.search(_SKYW, t, re.I):
        return "cruise" if sky else "takeoff"
    if sky and CRUISE_RX.search(t):
        return "cruise"
    return None


# ----------------------------------------------------------------------------------------------- the performance
D = math.radians


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def hover_lift(P, sc):
    return 0.11 * P["H"] * sc


def _dir(pf, t):
    d = getattr(pf, "fly_dir", None)
    if d is None:
        d = -1.0 if pf.x_at(t) > 1600 else 1.0
        pf.fly_dir = d
    return d


def apply(pf, st, t, P, scene):
    """lay the flight over the frame's state (after the walk, the gestures and the story's acts)"""
    if not ON:
        return
    sc = getattr(pf, "scale", 1.0)
    H = P["H"] * sc
    rot = st["rot"]
    sky = bool(getattr(pf, "sky", False))
    acts = [a for a in pf.acts if a[2] in ("takeoff", "land", "cruise")]
    lift, tilt, mode = 0.0, 0.0, None
    if sky:
        lift = hover_lift(P, sc) + 0.022 * H * math.sin(2 * math.pi * t / 2.6 + len(pf.cid))
        mode = "hover"
    mv = pf.moving(t)
    if mv and mv[4] == "fly":                                  # flying from one place to another (in the sky)
        mode = "glide"
        d = 1.0 if mv[3] > mv[2] else -1.0
        pf.fly_dir = d
        k = min(_ease((t - mv[0]) / 0.45), _ease((mv[1] - t) / 0.45))
        tilt = d * D(58) * k
        lift = max(lift, hover_lift(P, sc) * 1.4)
    # what happens before the first landing / after a take-off with no landing: the character is up out of sight
    first_land = min((a[0] for a in acts if a[2] == "land"), default=None)
    first_spk = min((s[0] for s in pf.speech), default=1e9)
    if first_land is not None and t < first_land and first_spk >= first_land and not any(a[2] == "takeoff" and a[0] < first_land for a in acts):
        lift = max(lift, 4.0 * H)
        mode = "away"
    for a0, a1, kind in acts:
        if kind == "takeoff":
            back = _back_down(pf, a1)
            if t >= a1 and (back is None or t < back[0]):
                lift = max(lift, 4.0 * H)
                mode = "away"
            elif back and back[0] <= t < back[1]:
                u = (t - back[0]) / (back[1] - back[0])
                lift = max(lift, 4.0 * H * (1 - _ease(u / 0.8)) ** 2 + (hover_lift(P, sc) if sky else 0.0))
                mode = "land"
            elif a0 <= t < a1:
                u = (t - a0) / (a1 - a0)
                mode = "takeoff"
                d = _dir(pf, t)
                if u < 0.28:                                   # anticipation: the crouch
                    w = math.sin(math.pi * 0.5 * u / 0.28)
                    st["squash"] = st.get("squash", 0.0) - 0.13 * w
                    for s_, sg in (("a", 1), ("b", -1)):
                        rot["uarm_" + s_] = -sg * D(20) * w
                        rot["farm_" + s_] = sg * D(-25) * w
                    rot["spine"] = rot.get("spine", 0.0) + d * D(10) * w
                else:                                          # the leap: stretched, both arms up, faster and faster
                    v = (u - 0.28) / 0.72
                    lift = max(lift, 4.2 * H * v ** 1.8)
                    st["squash"] = st.get("squash", 0.0) + 0.12 * (1 - v * 0.5)
                    for s_, sg in (("a", 1), ("b", -1)):
                        rot["uarm_" + s_] = sg * D(160 - 11)
                        rot["farm_" + s_] = sg * D(8)
                        st["hands"][s_] = "fist"
                    tilt = d * D(14) * min(1.0, v * 3)
                    st["face"]["mouth"] = st["face"].get("mouth") if st["face"].get("mouth") not in (None, "X") else "O"
                    st["face"]["look"] = (0.0, -0.6)
        elif kind == "land" and a0 <= t < a1:
            u = (t - a0) / (a1 - a0)
            mode = "land"
            base = hover_lift(P, sc) if sky else 0.0
            if u < 0.72:
                e = u / 0.72
                lift = base + 4.0 * H * (1 - e) ** 2.2
                for s_, sg in (("a", 1), ("b", -1)):                   # arms out, balancing on the way down
                    rot["uarm_" + s_] = sg * D(95 - 11)
                    rot["farm_" + s_] = sg * D(20)
                    st["hands"][s_] = "open"
                st["face"]["wide"] = 1.0
            else:
                lift = base
                st["squash"] = st.get("squash", 0.0) - 0.14 * math.sin(math.pi * (u - 0.72) / 0.28)
        elif kind == "cruise" and a0 <= t < a1:
            mode = "cruise"
            d = _dir(pf, t)
            k = min(_ease((t - a0) / 0.6), _ease((a1 - t) / 0.6))
            tilt = d * D(62) * k
            lift = max(lift, hover_lift(P, sc) * 1.6) + 0.03 * H * math.sin(2 * math.pi * t / 1.3)
    if mode in ("glide", "cruise"):                            # the flying pose
        d = getattr(pf, "fly_dir", 1.0) or 1.0
        lead, back = ("b", "a") if d > 0 else ("a", "b")
        sg_l = 1 if lead == "a" else -1
        sg_b = 1 if back == "a" else -1
        rot["uarm_" + lead] = sg_l * D(162 - 11)                 # the leading fist out in front
        rot["farm_" + lead] = sg_l * D(6)
        st["hands"][lead] = "fist"
        rot["uarm_" + back] = sg_b * D(-17) + sg_b * D(3) * math.sin(t * 3.0)       # the other arm along the body
        rot["farm_" + back] = sg_b * D(6)
        st["hands"][back] = "relax"
        for s_, sg in (("a", 1), ("b", -1)):                     # the legs together, a little flutter
            rot["thigh_" + s_] = -sg * D(3) + D(3) * math.sin(t * 7.0 + (0 if sg > 0 else 2))
            rot["shin_" + s_] = sg * D(6)
        st["turn"] = st["head_turn"] = max(-0.8, min(0.8, 0.5 * d))
        st["face"]["look"] = (0.8 * d, -0.1)
        st["hair"] = (-d * 1.1, -0.35)
        st["cloth"] = -d * 0.9
        st.pop("walk", None)
        st["root"] = (0.0, 0.0)
    elif mode == "hover":                                      # standing in the air: legs hang, toes down
        for s_, sg in (("a", 1), ("b", -1)):
            rot["thigh_" + s_] = rot.get("thigh_" + s_, 0.0) + sg * D(4) * math.sin(2 * math.pi * t / 2.6)
            rot["foot_" + s_] = rot.get("foot_" + s_, 0.0) + sg * D(18)
        st["hair"] = (st["hair"][0] + 0.35 * math.sin(t * 1.1), st["hair"][1] - 0.15)
    if lift:
        st["float_y"] = st.get("float_y", 0.0) + lift
    if tilt:
        st["fly_tilt"] = tilt
    st["air_mode"] = mode
    pf.air_base = hover_lift(P, sc) if sky else 0.0


def _back_down(pf, t_after):
    """after a take-off the character comes back down (from above) shortly before it speaks again in this part"""
    nxt = min((s[0] for s in pf.speech if s[0] > t_after + 0.3), default=None)
    if nxt is None:
        return None
    a = max(t_after + 0.2, nxt - 1.6)
    return (a, max(a + 0.8, nxt))


def cruising(perfs, t):
    """the flyers going along now: [(direction, weight)] for the streaming clouds"""
    out = []
    for pf in perfs:
        for a0, a1, kind in pf.acts:
            if kind == "cruise" and a0 <= t < a1:
                out.append(getattr(pf, "fly_dir", 1.0) or 1.0)
        mv = pf.moving(t)
        if mv and mv[4] == "fly":
            out.append(0.5 if mv[3] > mv[2] else -0.5)
    return out


def stream_offset(perfs, t, v=1500.0):
    """how far the clouds have streamed by time t (screen px at 1080p), from every flight so far (deterministic)"""
    off = 0.0
    for pf in perfs:
        for a0, a1, kind in pf.acts:
            if kind == "cruise" and t > a0:
                d = getattr(pf, "fly_dir", None)
                if d is None:
                    d = -1.0 if pf.x0 > 1600 else 1.0
                off += d * v * (min(t, a1) - a0)
    return off


# ----------------------------------------------------------------------------------------------- drawing
def puff(ctx, x, y, r, top=(1.0, 1.0, 1.0), under=(0.80, 0.82, 0.95), a=1.0, seed=0):
    """one soft cartoon cloud: round bumps on top, a flat, shaded underside"""
    rnd = random.Random(seed)
    bumps = [(-0.9, 0.1, 0.55), (-0.45, -0.25, 0.72), (0.1, -0.42, 0.85), (0.6, -0.2, 0.7), (1.0, 0.12, 0.5)]
    bumps = [(bx + rnd.uniform(-0.08, 0.08), by + rnd.uniform(-0.06, 0.06), br * rnd.uniform(0.9, 1.1)) for bx, by, br in bumps]
    ctx.save()
    ctx.new_path()
    for bx, by, br in bumps:
        ctx.new_sub_path()
        ctx.arc(x + bx * r, y + by * r, br * r, 0, 2 * math.pi)
    ctx.new_sub_path()
    G.ellipse(ctx, x + 0.05 * r, y + 0.18 * r, 1.3 * r, 0.42 * r)
    g = cairo.LinearGradient(0, y - r, 0, y + 0.6 * r)
    g.add_color_stop_rgba(0, *top, a)
    g.add_color_stop_rgba(0.62, *top, a)
    g.add_color_stop_rgba(1, *under, a)
    ctx.set_source(g)
    ctx.fill()
    ctx.restore()


def palette(hour, horror=False):
    """the cloud colours for the hour"""
    h = float(hour) % 24
    if horror or h >= 19.5 or h < 5.0:
        return (0.62, 0.66, 0.82), (0.36, 0.38, 0.55)
    if h >= 17.0 or h < 7.0:
        return (1.0, 0.88, 0.80), (0.86, 0.62, 0.66)
    return (1.0, 1.0, 1.0), (0.80, 0.83, 0.95)


class SkyFX:
    """clouds that stream past the camera (behind and in front of the people) and the speed lines of a flight;
    drawn over any background (our own SkyWorld or the painted set)"""

    def __init__(self, seed=5, horror=False, sea=False):
        r = random.Random(seed)
        self.horror = horror
        self.sea = sea
        self.layers = []
        for p, n, ys, rs, a in ((0.35, 9, (0.10, 0.50), (40, 80), 0.9), (0.7, 7, (0.20, 0.75), (70, 130), 1.0)):
            self.layers.append((p, [(r.uniform(0, 1), r.uniform(*ys), r.uniform(*rs), r.randint(0, 999)) for _ in range(n)], a))
        # the near wisps pass only along the top and the bottom edge (never over a face or a body)
        self.front = [(r.uniform(0, 1), r.choice((r.uniform(-0.06, 0.04), r.uniform(0.95, 1.06))), r.uniform(150, 240),
                       r.randint(0, 999)) for _ in range(5)]

    def _xy(self, W, H, cam, p, u, v, off, span):
        cx, cy, z = cam
        s = H / 1080.0
        x = (u * span - (cx * p * z * s + off * p * s)) % span - span * 0.18
        y = v * H + (480.0 - cy) * p * z * s * 0.35
        return x, y

    def draw_back(self, ctx, W, H, cam, t, off, hour=12.0):
        top, under = palette(hour, self.horror)
        span = W * 1.6
        ctx.save()
        ctx.identity_matrix()
        s = H / 1080.0
        for p, clouds, a in self.layers:
            for u, v, r, sd in clouds:
                x, y = self._xy(W, H, cam, p, u + 0.004 * t * p, v, off, span)
                puff(ctx, x, y, r * s * (0.8 + 0.4 * p) * cam[2] ** (0.5 * p), top, under, a, sd)
        ctx.restore()

    def draw_front(self, ctx, W, H, cam, t, off, flying, hour=12.0):
        top, under = palette(hour, self.horror)
        span = W * 2.4
        s = H / 1080.0
        ctx.save()
        ctx.identity_matrix()
        near_a = 0.55 * max(0.0, min(1.0, (1.45 - cam[2] / s) / 0.45))   # (only in the wide shots, never over a face)
        for u, v, r, sd in self.front if near_a > 0.02 else []:          # big soft wisps passing close to the lens
            x, y = self._xy(W, H, cam, 1.6, u, v, off, span)
            puff(ctx, x, y, r * s * cam[2] ** 0.35, top, under, near_a, sd)
        if flying:                                             # speed lines streak the other way
            d = 1.0 if sum(flying) >= 0 else -1.0
            rnd = random.Random(int(t * 12))
            for k in range(14):
                y = rnd.uniform(0.08, 0.92) * H
                x = rnd.uniform(0, W)
                ln = rnd.uniform(0.08, 0.22) * W
                ctx.new_path()
                ctx.move_to(x, y)
                ctx.line_to(x - d * ln, y)
                ctx.set_source_rgba(1, 1, 1, rnd.uniform(0.25, 0.55))
                ctx.set_line_width(rnd.uniform(1.5, 3.5) * s)
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.stroke()
        ctx.restore()


def cloud_seat(ctx, x, gy, w, t, hour=12.0, horror=False):
    """the small cloud under a person standing in the sky (in world units, at the feet)"""
    top, under = palette(hour, horror)
    puff(ctx, x, gy + w * 0.06 + 3 * math.sin(t * 1.7), w * 0.42, top, under, 0.95, int(x) % 97)


# ----------------------------------------------------------------------------------------------- the sky world
def _sky_world_class():
    from tvtoon import world as WD

    class SkyWorld(WD.World):
        """the sky as a place: the time of day's sky, the sun, and a sea of clouds far below the people"""

        def __init__(self, spec=None):
            super().__init__(spec)
            r = random.Random(17)
            self.sea_rows = [(p, y, [(r.uniform(-1200, 4600), r.uniform(80, 150), r.randint(0, 999)) for _ in range(26)])
                             for p, y in ((0.45, 820), (0.7, 900), (1.0, 1010))]
            self.sky_off = 0.0

        def static_layer(self, name, ctx):
            return True                                        # no hills, no huts, no fence, no ground

        def draw_mid(self, ctx, W, H, cam, t, top, bot, sun_h):
            hour = self.hour(t)
            ctop, cund = palette(hour)
            for p, y, puffs in self.sea_rows:
                ctx.save()
                ctx.set_matrix(self.layer_matrix(W, H, cam, p))
                span = 6000.0
                for x, r, sd in puffs:
                    xx = (x - self.sky_off * p * 0.8 + 6 * t * p) % span - 1500
                    puff(ctx, xx, y, r * (0.8 + 0.6 * p), ctop, cund, 1.0, sd)
                ctx.new_path()                                 # the cloud sea fills everything below
                ctx.rectangle(-3000, y + 40, 12000, 3000)
                ctx.set_source_rgb(*[c * 0.55 + u * 0.45 for c, u in zip(ctop, cund)])
                ctx.fill()
                ctx.restore()

        def draw_fore(self, ctx, W, H, cam, t):
            return

    return SkyWorld


def register(locations, names_bn):
    locations["sky"] = _sky_world_class()
    names_bn["sky"] = "আকাশ"
