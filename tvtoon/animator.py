"""automatic performance: every frame of a character is computed from a few high-level tracks (where to stand / walk,
sit, speak, emotion, gesture, look-at) plus automatic layers (blink, eye darts, breathing, weight shift, head motion,
hair and cloth springs, talk beats, listener reactions). No frame-by-frame animation is needed."""
import math
import os
import random
import zlib

from tvtoon import face as FACE
from tvtoon import geom as G
from tvtoon import lipsync as LS
from tvtoon import rig as R

D = math.radians

# arm gestures: (upper arm, forearm, hand) as OUTWARD angles in degrees (0 = straight down, + = raised out to the
# side, - = across the body), hand shape; or 'ik' with a target in torso units (x: + = outward, y: + = down)
GESTURES = {
    "rest": {"a": (11, 4, 4, "relax")},
    "explain": {"a": (24, 78, 100, "open")},
    "explain_both": {"a": (24, 78, 100, "open"), "b": (24, 78, 100, "open")},
    "point": {"a": (78, 84, 88, "point")},
    "point_up": {"a": (150, 168, 170, "point")},
    "wave": {"a": (120, 165, 170, "open"), "osc": ("a", "farm", 22, 2.2)},
    "raise_hand": {"a": (140, 168, 172, "open")},
    "shrug": {"a": (38, 112, 128, "open"), "b": (38, 112, 128, "open")},
    "namaste": {"a": ("ik", -0.02, 0.38, -178, "flat"), "b": ("ik", -0.02, 0.38, -178, "flat")},
    "clap": {"a": ("ik", -0.02, 0.45, -175, "flat"), "b": ("ik", -0.02, 0.45, -175, "flat"), "clap": 3.0},
    "hips": {"a": ("ik", 0.92, 0.95, 60, "fist"), "b": ("ik", 0.92, 0.95, 60, "fist")},
    # (14 Dec 2026: both open hands held out at the shoulders looked odd in a close shot) a frightened person
    # clutches the chest with one hand, the other half-raised and drawn in
    "scared": {"a": ("ik", 0.10, 0.30, -165, "fist"), "b": ("ik", 0.55, 0.42, -125, "open"), "over": True},
    "think": {"a": ("ik", 0.1, -0.14, -170, "fist"), "over": True},
    "belly_laugh": {"a": ("ik", 0.55, 0.92, -110, "open"), "b": ("ik", 0.55, 0.92, -110, "open")},
    # (24 Nov 2026, the owner's audit: more acting) holding a lantern / torch out, reaching for someone, a hand over
    # the mouth or nose, arms folded while listening
    "hold_lamp": {"a": (22, 96, 96, "fist")},
    "reach": {"a": (48, 74, 80, "open")},
    "cover_mouth": {"a": ("ik", 0.02, -0.24, -172, "open"), "over": True},
    "arms_crossed": {"a": ("ik", -0.42, 0.40, -150, "fist"), "b": ("ik", -0.42, 0.40, -150, "fist"), "over": True},
    # (2 Dec 2026, owner: "haat vaaj hoi, angul movement hoi") the conversation hands: the elbow really bends, the
    # fingers make the shape the words need
    "hand_chest": {"a": ("ik", -0.16, 0.34, -165, "flat")},                 # "I / me": the hand on one's own chest
    "offer": {"a": (20, 72, 66, "cup")},  # (19 Dec 2026: elbow bent, the hand near the body - never a stiff arm held out)                                    # an open palm to the listener
    "stop": {"a": (64, 150, 178, "open")},                                  # a raised palm: stop!
    "chop": {"a": (30, 96, 96, "flat"), "osc": ("a", "farm", 14, 2.1)},     # the hand chops the air on the words
    "count": {"a": (34, 128, 140, "count2")},                               # counting on the fingers
    "beckon": {"a": (40, 98, 122, "open"), "osc": ("a", "hand", 28, 1.7)},  # come here
    "head_scratch": {"a": ("ik", 0.78, -0.86, -150, "claw"), "over": True},  # puzzled: scratching the head (not the face)
    "thumbs_up": {"a": (40, 118, 128, "thumbs_up")},
    "pinch_explain": {"a": (26, 86, 104, "pinch")},
    # (19 Dec 2026, the 1 PM cartoon: 52/86 held both arms straight out like a T in the chest-up shot) "so big":
    # upper arms low and out, the elbows clearly bent, the forearms opening outward
    "spread_arms": {"a": (30, 100, 118, "spread"), "b": (30, 100, 118, "spread")},
}
TALK_CYCLE = ["explain", "pinch_explain", "rest", "explain_both", "chop", "offer", "rest", "explain"]
# (owner, 15 Dec 2026: "stage e perform korche") people in a film talk with quiet hands: mostly at rest, now and then
# a small open hand in front of the body - not the arms swung out to the side at an audience
GESTURES["small_explain"] = {"a": (12, 46, 56, "open")}
# (owner, 20 Dec 2026: "lattu ghorano, nouka thela ... sob thik kore din") new motions the stories ask for. Extra keys:
# lean = the body leans (deg, + forward), ik_osc = (dx, dy, hz) the hands' targets circle / swing, osc2 = a second
# oscillation; the objects the motion works on move with it (objectart.OBJ_MOTION)
MOTIONS = {
    "spin_top": {"a": ("ik", 0.55, 0.62, -120, "fist"), "lean": 12, "ik_osc": (0.10, 0.18, 0.9)},       # wind the string, throw down
    "push": {"a": ("ik", 0.95, 0.34, -95, "flat"), "b": ("ik", 0.95, 0.34, -95, "flat"), "lean": 14},
    "pull": {"a": ("ik", 0.85, 0.45, -100, "fist"), "b": ("ik", 0.85, 0.45, -100, "fist"), "lean": -12,
             "ik_osc": (-0.08, 0.0, 0.7)},
    "row": {"a": ("ik", 0.70, 0.50, -110, "fist"), "b": ("ik", 0.55, 0.30, -110, "fist"), "lean": 6,
            "ik_osc": (0.28, 0.12, 0.55)},
    "dig": {"a": ("ik", 0.60, 0.95, -100, "fist"), "b": ("ik", 0.45, 0.70, -100, "fist"), "lean": 22,
            "ik_osc": (0.05, 0.20, 0.8)},
    "stir": {"a": ("ik", 0.55, 0.62, -110, "fist"), "lean": 8, "ik_osc": (0.12, 0.06, 1.1)},
    "throw": {"a": (150, 170, 175, "fist"), "osc": ("a", "uarm", 55, 0.7), "lean": 6},
    "hammer": {"a": (60, 120, 120, "fist"), "osc": ("a", "farm", 40, 1.8), "lean": 10},
    "climb": {"a": ("ik", 0.25, -1.05, -170, "fist"), "b": ("ik", 0.25, -0.75, -170, "fist"), "ik_osc": (0.0, 0.22, 0.6)},
    "carry_head": {"a": ("ik", 0.15, -1.10, -170, "open"), "b": ("ik", 0.15, -1.10, -170, "open"), "over": True},
    "lift": {"a": ("ik", 0.35, 0.40, -150, "fist"), "b": ("ik", 0.35, 0.40, -150, "fist"), "lean": -6},
    "wipe": {"a": ("ik", 0.65, 0.45, -100, "flat"), "ik_osc": (0.18, 0.0, 1.2), "lean": 8},
    "wash": {"a": ("ik", 0.35, 0.62, -150, "flat"), "b": ("ik", 0.35, 0.62, -150, "flat"), "ik_osc": (0.08, 0.03, 2.0), "lean": 10},
    "tie": {"a": ("ik", 0.30, 0.50, -160, "pinch"), "b": ("ik", 0.30, 0.50, -160, "pinch"), "ik_osc": (0.05, 0.04, 1.6)},
    "pour": {"a": ("ik", 0.55, 0.30, -60, "fist"), "lean": 6},
    "fan": {"a": (40, 110, 120, "open"), "osc": ("a", "hand", 30, 2.4)},
    "comb": {"a": ("ik", 0.55, -0.95, -150, "claw"), "ik_osc": (0.0, 0.15, 1.2), "over": True},
    "search": {"a": ("ik", 0.55, 0.80, -110, "open"), "b": ("ik", 0.40, 0.75, -110, "open"), "lean": 20,
               "ik_osc": (0.12, 0.05, 1.0)},
    "blow_conch": {"a": ("ik", 0.18, -0.20, -170, "fist"), "b": ("ik", 0.30, -0.18, -170, "fist"), "over": True},
    "shade_eyes": {"a": ("ik", 0.20, -0.62, -175, "flat"), "over": True},
}
GESTURES.update(MOTIONS)
TALK_CYCLE_CINE = ["rest", "small_explain", "rest", "rest", "pinch_explain", "rest", "small_explain", "rest"]
# (owner, 15 Dec 2026 20:00, the Hindi-kahani reference: the speaker holds one open palm out toward the listener, the
# body otherwise quiet) TVTOON_REF_TALK=0 = the quiet hands above
if os.getenv("TVTOON_REF_TALK", "1") != "0":
    TALK_CYCLE_CINE = ["offer", "rest", "small_explain", "offer", "rest", "pinch_explain", "offer", "rest"]


CALM = os.getenv("TVTOON_CALM", "1") != "0" and os.getenv("TVTOON_REF_STYLE", "1") != "0"
CINE_TALK = os.getenv("TVTOON_CINE_TALK", "1") != "0"     # (owner, 15 Dec 2026) talk turned to each other, not the camera

def gesture_weight(since, until, t_in=0.42, t_out=0.3):
    """pose-to-pose with ANTICIPATION (the arm first dips the other way), an OVERSHOOT past the pose and a settle
    (follow-through); a softer ease out. Can be < 0 or > 1 on purpose."""
    if since < 0 or until < 0:
        return 0.0
    w_in = 1.0
    if since < t_in:
        u = since / t_in
        if u < 0.18:
            w_in = -0.12 * math.sin(math.pi * u / 0.18)
        else:
            v = (u - 0.18) / 0.82
            c1 = 1.70158 * 0.6
            w_in = 1 + (c1 + 1) * (v - 1) ** 3 + c1 * (v - 1) ** 2          # ease-out-back
    w_out = G.ease(until / t_out)
    if w_in < 0:
        return w_in * w_out
    return w_in if w_out >= 1.0 else min(w_in, w_out)


def arm_angles(g):
    """outward degrees -> local rotations to add to the rest pose, for side a and side b"""
    out = {}
    for side in ("a", "b"):
        spec = g.get(side)
        if spec is None or spec[0] == "ik":
            continue
        ua, fa, ha, shape = spec
        s = 1 if side == "a" else -1
        rest_u, rest_f = 11, -7
        out[side] = ({"uarm_" + side: s * D(ua - rest_u), "farm_" + side: s * D((fa - ua) - rest_f),
                      "hand_" + side: s * D(ha - fa)}, shape)
    return out


def _trapezoid(u, dur, gait="walk"):
    """(owner, 19 Dec 2026: "movement gulo robotic") a person speeds up over the first steps and slows down into the
    stop - a trapezoid speed profile (constant in the middle) instead of a constant speed from the first frame to
    the last. u 0..1 of the move; ramps ~0.45 s (walk) / 0.3 s (run), never more than a quarter of the move each."""
    if os.environ.get("TVTOON_EASE_WALK", "1") == "0":
        return u
    u = max(0.0, min(1.0, u))
    r = min(0.25, (0.30 if gait == "run" else 0.45) / max(0.05, dur))
    if r <= 1e-3:
        return u
    vmax = 1.0 / (1.0 - r)                                   # the area under the speed curve = 1
    if u < r:
        return 0.5 * vmax * u * u / r
    if u > 1 - r:
        v = 1 - u
        return 1.0 - 0.5 * vmax * v * v / r
    return 0.5 * vmax * r + vmax * (u - r)


class Perf:
    """one character's performance in a scene"""

    def __init__(self, cid, puppet, x, seed=0):
        self.cid, self.pp, self.x0 = cid, puppet, x
        self.moves = []      # (t0, t1, x0, x1, gait)
        self.sits = []       # (t0, t1, seat_y_world_units_above_ground)
        self.speech = []     # (t0, t1, events, loudness, hop, emotion, to)
        self.emotions = []   # (t0, t1, emotion)
        self.gestures = []   # (t0, t1, name, side, target_x)
        self.near_talk = []  # (15 Dec 2026) talk windows with the listener close by (no palm held out)
        self.looks = []      # (t0, t1, target_x or None)
        self.facing = []     # (t0, turn)
        self.lookbacks = []  # (t0, t1): looking back over the shoulder
        self.backs = []      # (t0, t1): standing with the back to us (29 Nov 2026: 'turns his back', 'মুখ ফিরিয়ে')
        self.turnarounds = []   # (t0, t1): turns the WHOLE body round to look behind, and back (14 Dec 2026)
        self.recedes = []       # (t0, t1): walks away from the camera into the distance (14 Dec 2026)
        self.arrives = []       # (t0, t1): comes walking from the distance toward the camera (15 Dec 2026)
        self.hidden = []        # (t0, t1): gone into the distance - not drawn
        self.acts = []       # (t0, t1, kind): jump / dance / nod / shake / bow / fall (actions.py, from the story)
        self.side_talk = False
        self.facing_side = None
        self.rng = random.Random(zlib.crc32(cid.encode()) % 1000 + seed)   # stable: every character blinks on its own clock
        self.blinks = self._blinks(600.0)
        self.darts = self._darts(600.0)
        self.hair = [0.0, 0.0, 0.0, 0.0]   # x, y, vx, vy
        self.cloth = [0.0, 0.0]
        self.prev_head = None
        self.prev_x = None
        self.last_t = None

    # ----------------------------------------------------------------- automatic schedules
    def _blinks(self, T):
        out, t = [], self.rng.uniform(0.5, 2.0)
        while t < T:
            out.append(t)
            if self.rng.random() < 0.18:
                out.append(t + 0.32)                  # a double blink now and then
            t += self.rng.uniform(2.2, 5.0)
        return out

    def _darts(self, T):
        out, t = [], 0.0
        while t < T:
            out.append((t, (self.rng.uniform(-0.45, 0.45), self.rng.uniform(-0.25, 0.25))))
            t += self.rng.uniform(0.8, 2.6)
        return out

    # ----------------------------------------------------------------- queries
    def x_at(self, t):
        sc = getattr(self, "scene", None)
        if sc is not None:                                     # on a vehicle: where its seat is
            for r_ in getattr(self, "rides", []):
                if r_[0] <= t < r_[1]:
                    return sc.vehicle_seat_x(r_[2], r_[3], t, self.cid)
        x = self.x0
        for t0, t1, xa, xb, gait in self.moves:
            if t >= t1:
                x = xb
            elif t >= t0:
                return xa + (xb - xa) * _trapezoid((t - t0) / max(1e-6, t1 - t0), t1 - t0, gait)
        return x

    def moving(self, t):
        for m in self.moves:
            if m[0] <= t < m[1]:
                return m
        return None

    def speaking(self, t):
        for s in self.speech:
            if s[0] <= t < s[1]:
                return s
        return None

    def emotion(self, t):
        e = "neutral"
        for t0, t1, em in self.emotions:
            if t0 <= t < t1:
                e = em
        return e

    def gesture(self, t):
        for g in self.gestures:
            if g[0] <= t < g[1]:
                return g
        return None

    def sit_amount(self, t):
        for s_ in self.sits:
            t0, t1, seat = s_[:3]
            if t0 - 0.9 <= t < t1 + 0.9:
                a = G.ease((t - (t0 - 0.9)) / 0.9) if t < t0 else 1.0 if t < t1 else 1 - G.ease((t - t1) / 0.9)
                return a, seat
        return 0.0, None

    def sit_side(self, t):
        for s_ in self.sits:
            if s_[0] - 0.9 <= t < s_[1] + 0.9 and len(s_) > 3:
                return s_[3]
        return None

    def lookback(self, t):
        for t0, t1 in self.lookbacks:
            if t0 <= t < t1:
                return min(G.ease((t - t0) / 0.3), G.ease((t1 - t) / 0.3))
        return 0.0

    def side_want(self, t, scene, x, tgt, mv, ride):
        """the facing (+1 / -1) when the TRUE SIDE VIEW is wanted (walking, riding, sitting sideways, talking face to
        face, looking back), else None"""
        tgt_talk = tgt
        if mv and mv[4] in ("fly", "shoved"):
            return None                                     # (a flight is drawn in the 3/4 view, laid forward)
        if mv:
            return 1.0 if mv[3] > mv[2] else -1.0
        if ride:
            v = scene.vehicles[ride[2]]
            return v.direction(t)
        if tgt is None:                                     # nobody speaks: toward the nearest other person
            others = [scene.x_of(c, t) for c in scene.order if c != self.cid] if hasattr(scene, "order") else []
            if others:
                tgt = min(others, key=lambda o: abs(o - x))
        towards = (1.0 if tgt > x else -1.0) if tgt is not None else None
        ss = self.sit_side(t)
        if ss is not None and self.sit_amount(t)[0] > 0:
            return ss if ss else (towards or 1.0)
        if self.side_talk and towards is not None:
            return towards
        if CINE_TALK and tgt_talk is not None and towards is not None:
            # (owner, 15 Dec 2026 08:39: "samne takiye dialogue bolbe seta ekdom cholbe na") in the wider shots of a
            # conversation the two stand FACE TO FACE (true side view); over the shoulder / medium / close shots keep
            # the three-quarter (the speaker toward the listener near the camera, the listener's back)
            sh_ = scene.shot_at(t) if hasattr(scene, "shot_at") else None
            if (sh_ or {}).get("type", "wide") in ("two", "wide", "establish", "full", "track"):
                return towards
        if self.lookback(t) > 0 or self.facing_side:
            return towards or self.facing_side or (1.0 if getattr(self, "turn_s", 0.0) >= 0 else -1.0)
        return None

    # ----------------------------------------------------------------- the frame
    def state(self, t, scene):
        """the puppet state for time t + the character's world x"""
        forms = getattr(self, "forms", None)
        tf = getattr(self, "transform", None)
        changing = 0.0
        if forms:                                              # a ghost in disguise: which form is seen now
            if tf and t >= tf[0] + 1.0:
                self.pp = forms[1]
            elif tf and t >= tf[0] + 0.45:                     # the two forms flash in turn (TV horror change)
                self.pp = forms[int((t - tf[0]) * 14) % 2]
            else:
                self.pp = forms[0]
            if tf and tf[0] <= t < tf[0] + 1.0:
                changing = (t - tf[0]) / 1.0
        P = self.pp.P
        jump_ = self.last_t is not None and abs(t - self.last_t) > 0.12
        dt = 1 / 24.0 if self.last_t is None else max(1e-3, t - self.last_t)
        self.last_t = t
        x = self.x_at(t)
        ride = scene.riding(self.cid, t) if hasattr(scene, "riding") else None
        if ride:
            x = scene.vehicle_seat_x(ride[2], ride[3], t, self.cid)
        st = {"rot": {}, "len": {}, "hands": {"a": "relax", "b": "relax"}, "face": {}, "turn": 0.0, "t": t}
        rot = st["rot"]
        # ---- facing: toward who I speak to / listen to, else the camera
        sp = self.speaking(t)
        turn = 0.0
        tgt = None
        if sp and sp[6] is not None:
            tgt = scene.x_of(sp[6], t)
        elif not getattr(self, "extra", False):
            other = scene.current_speaker(t)
            if other and other != self.cid:
                tgt = scene.x_of(other, t)
        for t0, t1, lx in self.looks:
            if t0 <= t < t1:
                tgt = lx
        linger = False
        if tgt is None and getattr(self, "last_tgt", None) and t - self.last_tgt[1] < 7.0:
            # between the lines people still stand turned to the one they were talking with (not to the camera)
            ox_ = scene.x_of(self.last_tgt[0], t) if self.last_tgt[0] else None
            if ox_ is not None and abs(ox_ - x) < 1100:
                tgt = ox_
                linger = True
        elif tgt is not None:
            who_ = sp[6] if sp and sp[6] is not None else scene.current_speaker(t)
            self.last_tgt = (who_, t)
        idle_turn = None
        if tgt is None and CINE_TALK and not getattr(self, "extra", False) and not ride:
            # (owner, 15 Dec 2026 08:39: "sudhu sobai samne dariye samne takiye ... cholbe na") under the narration
            # people do not stand to attention facing the camera: each keeps a natural turn toward the nearest
            # person in the scene (or, alone, toward the middle of the place)
            others_ = [scene.x_of(o, t) for o in getattr(scene, "order", []) if o != self.cid
                       and not (scene.riding(o, t) if hasattr(scene, "riding") else None)]
            others_ = [o for o in others_ if o is not None and abs(o - x) < 1600]
            if others_:
                ox_ = min(others_, key=lambda o: abs(o - x))
                if abs(ox_ - x) > 5:
                    idle_turn = (0.62 if abs(ox_ - x) < 900 else 0.45) * (1 if ox_ > x else -1)
            else:
                cx_ = float(getattr(scene, "_stage_mid", 1600.0))
                idle_turn = 0.24 * (1 if cx_ >= x else -1)
        if tgt is not None and abs(tgt - x) > 5:                # turned to each other, like people really talk:
            near = abs(tgt - x) < 900                         # a deep three-quarter (body and head) toward the partner
            turn = (0.5 if linger else 0.72 if near else 0.55) * (1 if tgt > x else -1)
            if os.getenv("TVTOON_REF_STYLE", "1") != "0" and not self.side_talk:
                # (owner's reference cartoon, 14 Dec 2026) people talk turned toward the CAMERA - a light three-quarter
                # toward the partner, never swung round to a profile
                turn = (0.26 if linger else 0.34) * (1 if tgt > x else -1)
                if CINE_TALK:
                    # (owner, 15 Dec 2026 00:07: "Sobai samne dik e takiye kotha bola ... ei rokom noi. Puro
                    # realistic hobe cinematic type") people who talk TO each other stand turned to each other
                    # (a clear three-quarter, never the camera), like actors in a film
                    k_ = float(os.getenv("TVTOON_CINE_TURN") or 1.0)
                    turn = min(0.8, (0.52 if linger else 0.66 if near else 0.58) * k_) * (1 if tgt > x else -1)
        if idle_turn is not None and tgt is None:
            turn = idle_turn
        mv = self.moving(t)
        if mv and mv[4] == "shoved":                          # (15 Dec 2026) thrown backwards: still facing the
            turn = -0.5 if mv[3] > mv[2] else 0.5             # one who pushed, no walking steps
        elif mv:
            turn = 0.6 if mv[3] > mv[2] else -0.6
        for t0, tv in self.facing:
            if t >= t0:
                turn = tv
        want = self.side_want(t, scene, x, tgt, mv, ride)
        if want is not None:
            turn = want                                         # turning to the side view (through the 3/4 view)
        # the turn is a SPRING (eyes go first, the head follows with a small overshoot and settles: follow-through)
        if not hasattr(self, "turn_s"):
            self.turn_s = turn
        if not hasattr(self, "turn_v"):
            self.turn_v = 0.0
        if jump_:                                               # a jump in time (a single still, a preview, a
            self.turn_s, self.turn_v = turn, 0.0                # seek): settled at once - the spring would blow up
        else:
            for _i in range(2):
                h_ = dt / 2
                k_ = 30.0 if os.getenv("TVTOON_TURN_LEAD", "1") != "0" else 55.0   # (the body follows the head)
                self.turn_v += (k_ * (turn - self.turn_s) - 9.5 * self.turn_v) * h_
                self.turn_s += self.turn_v * h_
        st["turn"] = max(-0.8, min(0.8, self.turn_s))
        side_d = (1.0 if self.turn_s > 0 else -1.0) if abs(self.turn_s) > 0.86 else None
        if side_d is not None and want is None and os.getenv("TVTOON_REF_STYLE", "1") != "0" and not self.side_talk:
            side_d = None                                       # (a spring's overshoot is no reason for a profile)
        if ride and want is not None:                          # on a seat from the first frame: no turning on the saddle
            self.turn_s, self.turn_v, side_d = want, 0.0, want
        st["head_turn"] = st["turn"]
        if os.getenv("TVTOON_TURN_LEAD", "1") != "0":
            # (15 Dec 2026, the Rive guide: "Turn - head leads; shoulders follow; torso/hips catch up") the head is a
            # faster spring than the body: on a turn the head gets there first, the body follows; a blink on a big turn
            if not hasattr(self, "hturn_s"):
                self.hturn_s, self.hturn_v = turn, 0.0
            if jump_:
                self.hturn_s, self.hturn_v = turn, 0.0
            else:
                for _i in range(2):
                    h_ = dt / 2
                    self.hturn_v += (150.0 * (turn - self.hturn_s) - 18.0 * self.hturn_v) * h_
                    self.hturn_s += self.hturn_v * h_
                if abs(turn - getattr(self, "_turn_tgt", turn)) > 0.4:
                    self.blinks.append(t + 0.02)               # people blink as they turn their head
                self._turn_tgt = turn
            st["head_turn"] = max(-0.8, min(0.8, self.hturn_s))
        if os.getenv("TVTOON_ELDER_STOOP", "1") != "0" and float(self.pp.spec.get("age") or 0) >= 65 \
                and not self.pp.spec.get("ghost"):
            # (15 Dec 2026, the production blueprint: "Elderly - stooped posture option, slower gait") an old body
            # leans a little forward from the upper back and lifts the chin to look ahead
            st["rot"]["spine"] = st["rot"].get("spine", 0.0) + D(6)
            st["rot"]["head"] = st["rot"].get("head", 0.0) - D(4)
        # ---- breathing, weight shift, idle head
        # (24 Nov 2026: the owner saw "the same standing pose" - the idle is now big enough to read on screen:
        # a visible breath in the chest and shoulders, the weight moving from foot to foot, the head never dead still)
        # (owner, 14 Dec 2026 23:39: "Manush gulo kapche keno? Tara kapbe na") in the reference style a person stands
        # still: only a quiet breath and a slow, small weight shift (TVTOON_CALM=0 = the bigger idle of 24 Nov)
        ck = 0.3 if CALM else 1.0
        br = math.sin(2 * math.pi * t / 3.6 + self.rng.random() * 0.0)
        rot["spine"] = D(1.5 * ck) * br + D(P.get("stoop", 0) * 40)
        sway = math.sin(2 * math.pi * t / (7.3 if not CALM else 9.5) + len(self.cid))
        if os.environ.get("TVTOON_REAL_WEIGHT", "1") != "0":
            # (owner, 19 Dec 2026: "nora chora jontrer moto") a real person stands on ONE leg for a while and then moves
            # the weight over - not an even pendulum: the sway dwells at each side (tanh shaping), each person keeps
            # his own period, the shoulders tilt against the hip and the head leans a little back toward the middle
            per = (9.5 if CALM else 7.3) * (0.82 + 0.36 * ((sum(map(ord, self.cid)) % 17) / 16.0))
            raw = math.sin(2 * math.pi * t / per + len(self.cid)) + 0.25 * math.sin(2 * math.pi * t / (per * 0.43) + 2.1)
            sway = math.tanh(2.6 * raw) / math.tanh(2.6 * 1.25)
            rot["spine"] += -D(1.6) * sway * ck
            ck_w = ck * 1.5
        else:
            ck_w = ck
        root_dx = sway * P["H"] * 0.009 * ck_w
        root_dy = -abs(br) * P["H"] * 0.0025 * ck
        rot["head"] = D(3.0 * (0.4 if CALM else 1.0)) * math.sin(2 * math.pi * t / 4.1 + 1.3) + D(-P.get("stoop", 0) * 30) \
            + (D(1.2) * sway * ck if os.environ.get("TVTOON_REAL_WEIGHT", "1") != "0" else 0.0)
        rot["neck"] = D(1.4 * ck) * math.sin(2 * math.pi * t / 5.7)
        for s in ("a", "b"):
            sgn = 1 if s == "a" else -1
            rot["uarm_" + s] = sgn * D(2.6 * ck) * br + sgn * D(1.5 * ck) * sway
            rot["farm_" + s] = sgn * D(3.0 * ck) * (0.5 + 0.5 * math.sin(2 * math.pi * t / 5.1 + sgn))
        # ---- emotion and face
        emo = self.emotion(t)
        speaking = sp is not None
        fc = FACE.expression(emo, speaking=speaking)
        fc["talking"] = speaking                     # (16 Dec 2026) Ma Tara's tongue goes in only while she speaks
        # ---- speech: visemes from the real audio + talk beats on the loud syllables
        if sp:
            t0 = sp[0]
            v = LS.viseme_at(sp[2], t - t0)
            fc["mouth"] = v
            loud, hop = sp[3], sp[4]
            i = int((t - t0) / hop)
            lv = float(loud[min(len(loud) - 1, max(0, i))]) if len(loud) else 0.0
            rot["head"] += (D(3.2) * (lv - 0.5) * math.sin(2 * math.pi * (t - t0) * 0.9) + D(2.0) * lv) * (0.55 if CALM else 1.0)
            fc["jaw"] = 0.25 * lv if v not in ("X", "MBP") else 0.0
            self._lv = lv
        # ---- reactions of a listener
        other = scene.current_speaker(t)
        if not speaking and other and other != self.cid:
            oe = scene.perf[other].emotion(t - 0.35)
            if oe in ("surprised", "scared", "happy", "laughing", "sad", "angry") and emo == "neutral":
                fc = FACE.expression({"laughing": "happy", "angry": "sad"}.get(oe, oe))
                fc["mouth"] = "X"
                fc.pop("happy_closed", None)
            rot["head"] += D(2.5) * math.sin(2 * math.pi * t / 2.3) * 0.5      # listening nods
            if tgt is not None:                                                # and the head tilts toward the speaker
                rot["head"] += D(4.5) * (1 if tgt > x else -1)
        # ---- blink + eye darts
        if not fc.get("happy_closed"):
            lid = fc.get("lid", 1.0)
            for b in self.blinks:
                if b <= t < b + 0.16:
                    u = (t - b) / 0.16
                    lid = min(lid, abs(1 - 2 * u) ** 0.8)
                    break
                if b > t:
                    break
            fc["lid"] = lid
            if "look" not in fc:
                look = (0.0, 0.0)
                for td, lk in self.darts:
                    if td > t:
                        break
                    look = lk
                if tgt is not None:
                    look = (0.75 if tgt > x else -0.75, look[1] * 0.3)
                fc["look"] = look
        if changing > 0:                                       # the change: eyes wide, mouth open, the head thrown back
            fc.update({"wide": 1.0, "brow": "angry", "lid": 1.0, "look": (0.0, -0.4)})
            if not sp:
                fc["mouth"] = "A" if changing < 0.6 else "WIDE"
            rot["head"] = rot.get("head", 0.0) - D(10) * math.sin(math.pi * changing)
            rot["spine"] = rot.get("spine", 0.0) - D(6) * math.sin(math.pi * changing)
        st["face"] = fc
        # ---- the body acts the emotion (with anticipation / squash-and-stretch on the strong ones)
        act = emo
        if act == "neutral" and not speaking and other and other != self.cid:
            act = {"laughing": "happy", "angry": "sad"}.get(scene.perf[other].emotion(t - 0.35), "neutral")
        onset = next((t0_ for t0_, t1_, e_ in self.emotions if t0_ <= t < t1_ and e_ == act), t - 9.0)
        root_dx, root_dy = self._emotion_body(st, act, t, t - onset, P, root_dx, root_dy)
        fc["tear_t"] = t
        # ---- gestures (explicit or automatic talk gestures)
        g = self.gesture(t)
        gname = g[2] if g else None
        if gname is None and sp:
            u = (t - sp[0])
            if os.environ.get("TVTOON_TALK_HANDS") == "0":
                gname = "explain" if (int(u / 2.4) % 2 == 0) else "rest"
            else:                                          # (2 Dec 2026) the talking hands vary like a person's do
                cyc_ = TALK_CYCLE_CINE if CINE_TALK else TALK_CYCLE
                gname = cyc_[(int(u / 2.4) + len(self.cid) + int(sp[0] * 3)) % len(cyc_)]
            if gname == "offer" and any(a_ <= t <= b_ for a_, b_ in getattr(self, "near_talk", [])):
                gname = "small_explain"                    # the listener stands too close for a palm held out
            if sp[5] in ("surprised", "scared"):
                # (21 Dec 2026, QA: a surprised speaker held one arm straight up for the whole line - stiff) a
                # surprised speaker's hand goes to the chest
                gname = "scared" if sp[5] == "scared" else (
                    "raise_hand" if os.environ.get("TVTOON_SURPRISE_UP") == "1" else "hand_chest")
            if sp[5] == "laughing":
                gname = "belly_laugh"
            if sp[5] == "angry":
                gname = "point"
        if gname is None and emo == "scared":
            gname = "scared"
        if gname is None and emo == "laughing":
            gname = "belly_laugh"
        if gname and gname != "rest":
            gd = GESTURES[gname]
            side = (g[3] if g and g[3] else None) or ("a" if st["turn"] < 0 else "b") if len([k for k in gd if k in ("a", "b")]) == 1 else None
            ga = dict(gd)
            if side == "b" and "a" in gd:                          # one-arm gestures use the arm on the chosen side
                ga = {k: v for k, v in gd.items() if k not in ("a", "b")}
                ga["b"] = gd["a"]
                if "osc" in gd:
                    ga["osc"] = ("b",) + gd["osc"][1:]
            # blend in / out over 0.25 s
            g0 = g[0] if g else sp[0] if sp else t
            g1 = g[1] if g else sp[1] if sp else t + 1
            w = gesture_weight(t - g0, g1 - t)
            self._apply_gesture(st, ga, w, t, P)
            st["_g"] = (gname, w)
            if gname in ("point", "point_up"):                     # the head and eyes follow the pointing hand
                arm_side = next(k for k in ga if k in ("a", "b"))
                dirx = -1.0 if arm_side == "a" else 1.0
                st["face"]["look"] = (0.9 * dirx, -0.4 if gname == "point_up" else 0.0)
                st["turn"] = st["head_turn"] = max(-0.8, min(0.8, st["turn"] * 0.4 + 0.45 * dirx * max(0.0, min(1.0, w))))
            st["front_arms"] = {k for k in ga if k in ("a", "b")}
        # ---- walking / running (flying: flight.py draws the flight pose, not steps)
        if mv and mv[4] == "fly":
            st["face_dir"] = 1.0 if mv[3] > mv[2] else -1.0
            root_dx = 0.0
        elif mv and mv[4] == "shoved":                        # stumbling back: a hop and a short skid on the heels
            u_ = (t - mv[0]) / max(1e-6, mv[1] - mv[0])
            r0_ = st.get("root", (0.0, 0.0))
            st["root"] = (r0_[0], r0_[1] - 0.03 * P["H"] * math.sin(math.pi * u_))
            root_dx = 0.0
        elif mv:
            self._walk(st, t, mv, P)
            root_dx = 0.0
        # ---- riding a vehicle: seated on its seat, facing the way it goes, hands on the handlebar
        if ride:
            v = scene.vehicles[ride[2]]
            d = v.direction(t)
            _dx, seat_px = v.seat(ride[3])
            seat_u = seat_px * scene.vscale(ride[2]) / max(1e-6, getattr(self, "scale", 1.0))
            st["turn"] = st["head_turn"] = 0.55 * d
            st["face_dir"] = d
            self._sit(st, 1.0, seat_u, P)
            st["root"] = (st["root"][0], st["root"][1] - (seat_u - (P["foot_h"] + P["shin"] + P["thigh"] * 0.34)))
            if v.kind in ("cycle", "bike") and ride[3] == 0:
                for s_, sg in (("a", 1), ("b", -1)):
                    st["rot"]["uarm_" + s_] = -d * D(38) + sg * D(4)
                    st["rot"]["farm_" + s_] = -d * D(30)
                    st["hands"][s_] = "fist"
                if v.kind == "cycle":                          # the legs pedal with the cranks
                    ph = getattr(v, "pedal", 0.0)
                    for s_, sg in (("a", 1), ("b", -1)):
                        st["rot"]["thigh_" + s_] = st["rot"].get("thigh_" + s_, 0) + D(14) * math.sin(ph + (0 if sg > 0 else math.pi))
            sa = 0.0
        else:
            sa, seat = self.sit_amount(t)
        if ride:
            pass
        elif sa > 0:
            self._sit(st, sa, seat, P)
        else:
            st.setdefault("root", (root_dx, root_dy))
        # ---- hair and cloth springs (follow the head's real motion)
        hx = x + math.sin(rot.get("head", 0)) * P["head_h"] * 0.5
        if self.prev_head is not None:
            acc = (hx - self.prev_head) / dt
            k, c = 60.0, 7.0
            wind = scene.wind * math.sin(2 * math.pi * t * 0.7 + len(self.cid)) * 0.6
            self.hair[2] += (-k * self.hair[0] - c * self.hair[2] - acc * 0.004 + wind) * dt
            self.hair[0] += self.hair[2] * dt
            self.hair[3] += (-k * self.hair[1] - c * self.hair[3]) * dt
            self.hair[1] += self.hair[3] * dt
            self.cloth[1] += (-40 * self.cloth[0] - 6 * self.cloth[1] - acc * 0.002 + wind * 0.5) * dt
            self.cloth[0] += self.cloth[1] * dt
        self.prev_head = hx
        st["hair"] = (max(-1.2, min(1.2, self.hair[0] * 6)), max(-1.0, min(1.0, self.hair[1] * 6)))
        if tf and tf[0] + 0.2 <= t < tf[0] + 2.5:              # a cold wind of the change throws the hair about
            st["hair"] = (st["hair"][0] + 0.9 * math.sin(t * 13.0), st["hair"][1] - 0.4)
        st["cloth"] = max(-1.0, min(1.0, self.cloth[0] * 5))
        st["t"], st["wind"] = t, float(getattr(scene, "hair_wind", 0.0) or 0.0)   # (19 Dec 2026) hair lifts in REAL wind only
        _gm = st.get("_g")
        if _gm and _gm[0] in MOTIONS and getattr(scene, "objects", None) and not mv:
            # (20 Dec 2026) a person working on a thing turns to it (pushes the boat, not the man beside him)
            try:
                ob_ = min(scene.objects, key=lambda o: abs(o["x"] - x))
                if abs(ob_["x"] - x) < 1100:
                    side_d = 1.0 if ob_["x"] >= x else -1.0
            except Exception:
                pass
        if side_d is not None:
            self._side(st, t, scene, x, side_d, mv, ride, emo, P)
        elif any(b0 <= t < b1 for b0, b1 in self.backs):
            st["back"] = True                                      # the back view (no face, the back of the costume)
        if CINE_TALK and side_d is None and not sp and not mv and not ride:
            # (owner, 15 Dec 2026: "stage e perform korche") over the shoulder: the LISTENER is seen from behind in
            # the foreground, the speaker faces him beyond - a real shot / reverse shot, not two people facing us
            sh_ = scene.shot_at(t) if hasattr(scene, "shot_at") else None
            if sh_ and sh_.get("type") == "ots" and sh_.get("to") == self.cid and sh_.get("who") != self.cid:
                st["back"] = True
        for r0, r1 in self.recedes:                                # (owner, 14 Dec 2026: "dure hete jachhe")
            if r0 <= t < r1:
                u_ = t - r0
                st["back"] = True
                st["recede"] = max(0.0, min(1.0, u_ / max(0.5, r1 - r0)))
                ph_ = 2 * math.pi * u_ / 0.95                      # the legs and arms of a walk seen from behind
                for s_, sg in (("a", 1.0), ("b", -1.0)):
                    rot["thigh_" + s_] = rot.get("thigh_" + s_, 0.0) + sg * D(7) * math.sin(ph_)
                    rot["shin_" + s_] = rot.get("shin_" + s_, 0.0) + D(14) * max(0.0, sg * math.sin(ph_))
                    rot["uarm_" + s_] = rot.get("uarm_" + s_, 0.0) - sg * D(9) * math.sin(ph_)
                st["float_y"] = st.get("float_y", 0.0) + abs(math.sin(ph_)) * P["H"] * 0.008
        for a0, a1 in self.arrives:                                # (owner, 15 Dec 2026: "dur theke asche")
            if a0 <= t < a1:
                u_ = t - a0
                st["arrive"] = max(0.0, min(1.0, u_ / max(0.5, a1 - a0)))
                st.pop("back", None)
                st.pop("side", None)
                st["turn"] = st["head_turn"] = 0.25 * (1 if len(self.cid) % 2 else -1)
                ph_ = 2 * math.pi * u_ / 0.95                      # walking toward the camera: legs and arms swing
                for s_, sg in (("a", 1.0), ("b", -1.0)):
                    rot["thigh_" + s_] = rot.get("thigh_" + s_, 0.0) + sg * D(7) * math.sin(ph_)
                    rot["shin_" + s_] = rot.get("shin_" + s_, 0.0) + D(14) * max(0.0, -sg * math.sin(ph_))
                    rot["uarm_" + s_] = rot.get("uarm_" + s_, 0.0) - sg * D(9) * math.sin(ph_)
                st["float_y"] = st.get("float_y", 0.0) + abs(math.sin(ph_)) * P["H"] * 0.008
        for q0, q1 in self.turnarounds:                            # (owner: "ghure takano") the whole body turns round
            if q0 <= t < q1:
                u_, T_ = t - q0, q1 - q0
                ed = min(0.45, T_ * 0.25)
                if u_ < ed or u_ > T_ - ed:
                    k_ = (u_ / ed) if u_ < ed else ((T_ - u_) / ed)
                    st["turn"] = st["head_turn"] = 0.9 * max(0.0, min(1.0, k_)) * (1 if (len(self.cid) % 2) else -1)
                    st.pop("side", None)
                    st.pop("back", None)
                else:
                    st["back"] = True
                    st.pop("side", None)
        self._acts(st, t, P)
        self._fingers(st, t, sp)
        try:                                                       # (2 Dec 2026) the air: hover, take-off, flight, landing
            from tvtoon import flight as FL
            FL.apply(self, st, t, P, scene)
        except Exception:
            pass
        try:                                                       # (14 Dec 2026) a bird up on its branch
            from tvtoon import perch as PC
            PC.apply(self, st, t, P)
            PC.look_up(self, st, t, scene, x)
        except Exception:
            pass
        try:                                                       # (15 Dec 2026) touching things and people
            from tvtoon import interact as IX
            IX.apply(self, st, t, scene, x)
        except Exception:
            pass
        try:                                                       # (15 Dec 2026) a thing in use (things.py)
            from tvtoon import things as TH
            TH.apply(self, st, t, scene, x)
        except Exception:
            pass
        try:                                                       # (15 Dec 2026) a glass of tea from the table
            from tvtoon import furniture as FU
            FU.apply(self, st, t, scene, x)
        except Exception:
            pass
        try:                                                       # (15 Dec 2026) a god's own object (attributes.py)
            from tvtoon import attributes as AT
            AT.apply(self, st, t, scene, x)
        except Exception:
            pass
        gh = self.pp.spec.get("ghost")
        if gh:                                                     # a ghost floats and drifts up and down
            sc_ = getattr(self, "scale", 1.0)
            rise = 1.0
            if tf and t < tf[0] + 1.6:                        # after the change the ghost rises off the ground
                rise = max(0.0, min(1.0, (t - tf[0] - 1.0) / 0.6))
            st["float_y"] = rise * (gh.get("float", 0.07) * P["H"] * sc_ + 0.02 * P["H"] * sc_ * math.sin(2 * math.pi * t / 2.7))
            st["hair"] = (st["hair"][0] + 0.25 * math.sin(t * 1.3), st["hair"][1])
        return st, x

    # ----------------------------------------------------------------- pieces
    def _acts(self, st, t, P):
        """the body actions the STORY asks for (actions.py): a jump (anticipation squash, flight, landing squash), a
        dance (hops, swaying hips, clapping arms), a nod / a head shake, a bow (pranam), a fall (and getting up)"""
        sc_ = getattr(self, "scale", 1.0)
        rot = st["rot"]
        for a0, a1, kind in self.acts:
            if not (a0 <= t < a1):
                continue
            u = t - a0
            if kind in ("jump", "dance"):
                per = 0.62 if kind == "jump" else 0.48
                ph = (u % per) / per
                hgt = (0.16 if kind == "jump" else 0.06) * P["H"] * sc_
                if ph < 0.2:                                   # anticipation: crouch
                    st["squash"] = st.get("squash", 0.0) - 0.08 * math.sin(math.pi * ph / 0.2)
                elif ph < 0.82:                                # in the air (stretched going up)
                    v = (ph - 0.2) / 0.62
                    st["float_y"] = st.get("float_y", 0.0) + hgt * 4 * v * (1 - v)
                    st["squash"] = st.get("squash", 0.0) + 0.06 * (1 - v)
                else:                                          # landing squash
                    st["squash"] = st.get("squash", 0.0) - 0.06 * math.sin(math.pi * (ph - 0.82) / 0.18)
                if kind == "dance":
                    rot["spine"] = rot.get("spine", 0.0) + D(9) * math.sin(2 * math.pi * u / (2 * per))
                    rot["head"] = rot.get("head", 0.0) - D(6) * math.sin(2 * math.pi * u / (2 * per))
                    if "walk" not in st:
                        st["turn"] = max(-0.8, min(0.8, 0.5 * math.sin(2 * math.pi * u / (4 * per))))
                st["face"]["mouth"] = st["face"].get("mouth") or "SMILE"
            elif kind == "nod":
                rot["head"] = rot.get("head", 0.0) + D(9) * max(0.0, math.sin(2 * math.pi * u / 0.45)) * min(1.0, (a1 - t) / 0.3)
            elif kind == "shake":
                st["head_turn"] = max(-0.8, min(0.8, st.get("head_turn", st["turn"]) + 0.45 * math.sin(2 * math.pi * u / 0.42)))
            elif kind == "bow":                                # bend forward from the waist and come back
                w = math.sin(math.pi * min(1.0, u / max(0.3, a1 - a0)))
                rot["spine"] = rot.get("spine", 0.0) + D(28) * w
                rot["head"] = rot.get("head", 0.0) + D(14) * w
            elif kind == "fall":                               # a tumble: down on the bottom, then up again
                w = math.sin(math.pi * min(1.0, u / max(0.4, a1 - a0)))
                st["squash"] = st.get("squash", 0.0) - 0.12 * w
                rot["spine"] = rot.get("spine", 0.0) - D(16) * w
                st["face"]["wide"] = 1.0

    def _fingers(self, st, t, sp):
        """(2 Dec 2026) the fingers are never frozen: a relaxed hand breathes a little (the fingers curl and open
        slowly), an open hand that talks closes towards a pinch on the loud syllables and opens again"""
        if os.environ.get("TVTOON_FINGERS") == "0":
            return
        for s_, ph in (("a", 0.0), ("b", 1.7)):
            shp = st["hands"].get(s_, "relax")
            if shp == "relax":
                st["hands"][s_] = ("mix", "relax", "open", 0.18 + 0.14 * math.sin(2 * math.pi * t / 3.3 + ph + len(self.cid)))
            elif shp == "open" and sp:
                lv = getattr(self, "_lv", 0.0)
                st["hands"][s_] = ("mix", "open", "pinch", max(0.0, min(0.75, lv * 0.9 - 0.1)))

    def _side(self, st, t, scene, x, d, mv, ride, emo, P):
        """the TRUE SIDE VIEW state (drawn by profile.py)"""
        sc = getattr(self, "scale", 1.0)
        sd = {"d": d, "t": t, "mode": "stand", "emotion": emo, "gesture": st.get("_g"),
              "head_back": self.lookback(t), "nod": st["rot"].get("head", 0.0) * 0.6 * d}
        if mv and "walk" in st:
            sd["mode"], sd["walk"] = "walk", st["walk"]
        elif ride:
            v = scene.vehicles[ride[2]]
            if v.kind in ("bus", "tram", "train", "car"):
                sd["mode"], sd["sit"] = "sit", (1.0, P["foot_h"] + P["shin"] + P["thigh"] * 0.34)
            else:
                gy = scene.gy(self.cid)
                rg = v.rig_world(ride[3], t, v.x_at(t), scene.vgy(ride[2]), scene.vscale(ride[2]))
                loc = lambda p: ((p[0] - x) / (sc * d), (p[1] - gy) / sc)
                sd["rig"] = {"hip": loc(rg["hip"]), "feet": [loc(p) for p in rg["feet"]],
                             "bars": loc(rg["bars"]) if rg.get("bars") else None}
                sd["mode"] = "pedal" if rg.get("pedal") else "ride"
                sd["crank"] = rg.get("crank", 0.0)
                sd["lean"] = rg.get("lean", 12)
        else:
            sa, seat = self.sit_amount(t)
            if sa > 0:
                sd["mode"], sd["sit"] = "sit", (sa, seat)
        st["side"] = sd
        if sd["mode"] == "ride":                               # how high the hips are (the camera frames a seated rider)
            self.hip_h = -sd["rig"]["hip"][1] * sc
        elif sd["mode"] == "sit":
            self.hip_h = sd["sit"][1] * sc * sd["sit"][0] + P["leg"] * sc * (1 - sd["sit"][0])
        else:
            self.hip_h = None

    def _emotion_body(self, st, emo, t, since, P, dx, dy):
        """body acting per emotion. since = seconds since the emotion started (for the onset reaction)"""
        rot = st["rot"]
        Hh = P["H"]
        if emo == "surprised":
            # anticipation (a squash down) -> a jump with stretch -> settle (squash and stretch, 0.6 s)
            if since < 0.6:
                u = since / 0.6
                st["squash"] = -0.07 * math.sin(math.pi * u / 0.25) if u < 0.25 else 0.06 * math.sin(math.pi * (u - 0.25) / 0.75) * (1 - u)
                dy -= (0.03 * Hh * math.sin(math.pi * (u - 0.25) / 0.5)) if 0.25 <= u < 0.75 else 0.0
            rot["spine"] = rot.get("spine", 0) - D(3)
            st["face"]["brow_asym"] = 0.25
        elif emo == "laughing":
            b = abs(math.sin(2 * math.pi * 3.6 * t)) * (0.5 if CALM else 1.0)
            dy += -0.006 * Hh * b                                   # the shoulders shake with laughter
            rot["spine"] = rot.get("spine", 0) - D(4) + D(2.5) * b
            rot["head"] = rot.get("head", 0) + D(3) * math.sin(2 * math.pi * 1.8 * t)
            st["squash"] = 0.015 * b
        elif emo in ("sad", "crying"):
            rot["spine"] = rot.get("spine", 0) + D(5)               # shoulders and head drop
            rot["head"] = rot.get("head", 0) + D(5) * (1 if math.sin(t * 0.7) > 0 else -1) * 0.4
            for s_, sg in (("a", 1), ("b", -1)):
                rot["uarm_" + s_] = rot.get("uarm_" + s_, 0) - sg * D(3)
            dy += 0.006 * Hh
            if emo == "crying":
                dy += 0.004 * Hh * math.sin(2 * math.pi * 2.6 * t) ** 2      # sobs
        elif emo == "scared":
            # trembling: (CALM) only a startle in the first moment, then the body is still - a frightened person
            # stays frozen, it does not vibrate through the whole line
            k_tr = max(0.0, 1.0 - since / 0.8) if CALM else 1.0
            dx += 0.0035 * Hh * math.sin(2 * math.pi * 9.0 * t) * k_tr
            rot["spine"] = rot.get("spine", 0) - D(6)                # leaning back
            if since < 0.4:
                st["squash"] = -0.05 * math.sin(math.pi * since / 0.4)
            st["face"]["brow_asym"] = -0.2
        elif emo == "angry":
            rot["spine"] = rot.get("spine", 0) + D(5)                # leaning in
            st["hands"]["a"] = st["hands"]["b"] = "fist"
            st["face"]["brow_asym"] = 0.15
        elif emo == "happy":
            dy -= 0.003 * Hh * abs(math.sin(2 * math.pi * 1.1 * t)) * (0.0 if CALM else 1.0)  # a little bounce
        return dx, dy

    def _apply_gesture(self, st, gd, w, t, P):
        rot = st["rot"]
        for side, (r_, shape) in arm_angles(gd).items():
            for b, v in r_.items():
                rot[b] = rot.get(b, 0.0) * (1 - w) + v * w
            if w > 0.5:
                st["hands"][side] = shape
        if "osc" in gd:
            side, part, amp, hz = gd["osc"]
            s = 1 if side == "a" else -1
            rot[part + "_" + side] = rot.get(part + "_" + side, 0) + s * D(amp) * math.sin(2 * math.pi * hz * t) * w
        if gd.get("lean"):                                   # (20 Dec 2026) the body leans into the work
            rot["spine"] = rot.get("spine", 0.0) + D(gd["lean"]) * max(0.0, min(1.0, w))
        iks = {s: v for s, v in gd.items() if s in ("a", "b") and v[0] == "ik"}
        if iks:
            st.setdefault("ik_arms", {})
            for side, (_k, tx, ty, ha, shape) in iks.items():
                if "clap" in gd:
                    ph = abs(math.sin(math.pi * gd["clap"] * t))
                    tx = tx + 0.25 * ph
                if gd.get("ik_osc"):                           # the hands circle / swing (rowing, stirring, digging)
                    ax_, ay_, hz_ = gd["ik_osc"]
                    ph_ = 2 * math.pi * hz_ * t + (math.pi if side == "b" and len(iks) == 2 and ax_ < 0.2 else 0.0)
                    tx = tx + ax_ * math.cos(ph_)
                    ty = ty + ay_ * math.sin(ph_)
                st["ik_arms"][side] = (tx, ty, ha, shape, max(0.0, min(1.0, w)))
                if w > 0.5:
                    st["hands"][side] = shape
            if gd.get("over") and w > 0.3:
                st["arms_over_head"] = set(iks)

    def _walk(self, st, t, mv, P):
        t0, t1, xa, xb, gait = mv
        run = gait == "run"
        d = 1.0 if xb > xa else -1.0
        dist = abs(self.x_at(t) - xa) / getattr(self, "scale", 1.0)
        S = P["leg"] * (1.25 if run else 0.85)                 # cycle length (two steps) in character units
        duty = 0.36 if run else 0.62
        phase = dist / S
        st["face_dir"] = d
        st["walk"] = {"phase": phase, "S": S, "duty": duty, "d": d, "run": run, "x_from": xa}
        bob = (math.cos(4 * math.pi * phase) * 0.012 if not run else -abs(math.sin(2 * math.pi * phase)) * 0.03) * P["H"]
        st["root"] = (0.0, bob)
        rot = st["rot"]
        # (19 Dec 2026, "robotic") the body follows the speed: a smaller swing and lean while setting off / stopping,
        # the head steadied against the lean, the elbow bending more as the arm swings back
        u_ = (t - t0) / max(1e-6, t1 - t0)
        spd = max(0.25, min(1.0, (_trapezoid(min(1.0, u_ + 0.02), t1 - t0, gait) - _trapezoid(max(0.0, u_ - 0.02), t1 - t0, gait))
                            / 0.04)) if os.environ.get("TVTOON_EASE_WALK", "1") != "0" else 1.0
        rot["spine"] = rot.get("spine", 0) + d * D(10 if run else 3) * spd
        rot["head"] = rot.get("head", 0) - d * D(6 if run else 2) * spd
        sw = D(32 if run else 20) * spd * math.sin(2 * math.pi * phase)
        for s, k in (("a", 1), ("b", -1)):
            sg = 1 if s == "a" else -1
            rot["uarm_" + s] = sg * (k * sw * d * sg) + rot.get("uarm_" + s, 0) * 0.3
            back_ = max(0.0, -k * d * math.sin(2 * math.pi * phase))
            rot["farm_" + s] = sg * D(-60 if run else -14) - (D(10) * max(0, k * math.sin(2 * math.pi * phase)) * sg) \
                - sg * D(12) * back_ * spd
            st["hands"][s] = "fist" if run else "relax"

    def _sit(self, st, a, seat, P):
        """front-view sitting on a seat the scene draws: the thighs point at the camera (foreshortened), the shins
        stay upright, the hips go down onto the seat, the knees part a little, the body leans forward while sitting
        down and straightens."""
        f = 1.0 - 0.66 * a
        st["sit"] = (a, seat)
        st["len"]["thigh_a"] = st["len"]["thigh_b"] = f
        drop = P["thigh"] * (1 - f)
        st["root"] = (0.0, drop)
        for s_, sg in (("a", 1), ("b", -1)):
            st["rot"]["thigh_" + s_] = sg * D(9) * a
            st["rot"]["shin_" + s_] = -sg * D(9) * a
            st["rot"]["foot_" + s_] = 0.0
        st["rot"]["spine"] = st["rot"].get("spine", 0) + D(7) * math.sin(math.pi * min(1.0, a))


def solve_legs(pp, st, W, x, ground_y, scale, t_world=None):
    """IK for the feet: walking (planted feet, swing arcs) or sitting (feet stay, knees forward). Modifies st['rot']
    and returns the new world matrices."""
    P = pp.P
    sk = pp.sk
    wk = st.get("walk")
    sit = None
    if not wk and not st.get("ik_arms") and not st.get("ik_world"):
        return W
    rot = st["rot"]
    if wk or sit:
        root_ang = R.world_angle(W["root"])
        for side in ("a", "b"):
            hip = W["thigh_" + side].transform_point(0, 0)
            hip_lx = sk.bones["thigh_" + side][1][0]
            ankle_y = ground_y - P["foot_h"] * scale
            if wk:
                off = 0.0 if side == "a" else 0.5
                q = (wk["phase"] + off) % 1.0
                S, duty, d = wk["S"], wk["duty"], wk["d"]
                if q < duty:
                    fx = -(q - duty / 2) * S
                    lift = 0.0
                else:
                    u = (q - duty) / (1 - duty)
                    fx = -duty / 2 * S + G.ease(u) * duty * S * (1 / duty) * duty
                    fx = -duty / 2 * S + (u * u * (3 - 2 * u)) * duty * S
                    lift = math.sin(math.pi * u) * P["H"] * (0.05 if not wk["run"] else 0.08)
                tx = x + (hip_lx * (1 - 0.45 * abs(st["turn"])) + d * fx) * scale
                ty = ankle_y - lift * scale
                knee = d
            else:
                a, seat = sit
                tx = x + hip_lx * 1.15 * scale
                ty = ankle_y
                knee = 1 if side == "b" else -1
                st["len"]["thigh_" + side] = 1.0 - 0.62 * a
            l1 = P["thigh"] * st["len"].get("thigh_" + side, 1.0) * scale
            l2 = P["shin"] * scale
            up, low = R.two_bone_ik(hip, (tx, ty), l1, l2, knee_x=knee if wk else knee * 0.0001)
            rest_t = sk.bones["thigh_" + side][3]
            rot["thigh_" + side] = up - root_ang - rest_t
            rot["shin_" + side] = low - up
            rot["foot_" + side] = -low + root_ang * 0
    W = sk.solve(st, x, ground_y - P["leg"] * scale, scale)
    if st.get("ik_world") and len(st["ik_world"]) == 1:  # (15 Dec 2026) the hand NEAREST the target takes it:
        (side0, (tx0, ty0, w0)), = st["ik_world"].items()   # a reach across the chest is done by the other arm
        sa_ = W["uarm_a"].transform_point(0, 0)
        sb_ = W["uarm_b"].transform_point(0, 0)
        near_ = "a" if abs(tx0 - sa_[0]) < abs(tx0 - sb_[0]) else "b"
        if near_ != side0 and abs(tx0 - x) > 0.04 * P["H"] * scale:
            st["ik_world"] = {near_: (tx0, ty0, w0)}
            st["ik_swapped"] = {side0: near_}
            hs_ = st.setdefault("hands", {})
            hs_[near_], hs_[side0] = hs_.get(side0, "fist"), "relax"
            for b_ in ("uarm_", "farm_", "hand_"):
                st["rot"].pop(b_ + side0, None)
    if st.get("ik_world"):                              # (RIG V2) a hand to a point in the world: it grips the thing
        sp_ang = R.world_angle(W["spine"])
        for side, (tx, ty, w) in st["ik_world"].items():
            sgn = -1 if side == "a" else 1
            sh = W["uarm_" + side].transform_point(0, 0)
            # (owner, 15 Dec 2026 21:16: "Haat er ei movement ta khub annoying" - the arms crossed in an X over the
            # chest) of the two ways the arm can bend, take the one whose ELBOW hangs down and stays on its own
            # side of the body, like a real arm (never across the chest)
            l1_, l2_ = P["uarm"] * scale, P["farm"] * scale
            out_ = 1.0 if sh[0] >= x else -1.0
            best_ = None
            for kx_ in (1.0, -1.0):
                u_, lo_ = R.two_bone_ik(sh, (tx, ty), l1_, l2_, knee_x=kx_)
                ex_, ey_ = sh[0] - math.sin(u_) * l1_, sh[1] + math.cos(u_) * l1_
                score_ = (ey_ - sh[1]) + 1.2 * out_ * (ex_ - sh[0]) - (4.0 * l1_ if out_ * (ex_ - x) < 0 else 0.0)
                if best_ is None or score_ > best_[0]:
                    best_ = (score_, u_, lo_)
            up, low = best_[1], best_[2]
            rest_u, rest_f = sk.bones["uarm_" + side][3], sk.bones["farm_" + side][3]
            cur_u, cur_f = rot.get("uarm_" + side, 0.0), rot.get("farm_" + side, 0.0)
            rot["uarm_" + side] = cur_u * (1 - w) + (up - sp_ang - rest_u) * w
            rot["farm_" + side] = cur_f * (1 - w) + (low - up - rest_f) * w
            st.setdefault("hands", {})[side] = "fist" if w > 0.5 else st.get("hands", {}).get(side, "relax")
            if w > 0.3 and abs(tx - x) < P["shoulder"] * scale * 1.3:   # (owner, 21:22: "haat er samner portion ta
                fa_ = set(st.get("front_arms") or set())                 # dhaka geche") a hand working in front of
                fa_.add(side)                                            # the body is drawn IN FRONT of it, never
                st["front_arms"] = fa_                                   # hidden behind the chest
        W = sk.solve(st, x, ground_y - P["leg"] * scale, scale)
    if st.get("ik_arms"):
        sp_ang = R.world_angle(W["spine"])
        T = P["torso"]
        for side, (tx, ty, ha, shape, w) in st["ik_arms"].items():
            sgn = -1 if side == "a" else 1
            sh = W["uarm_" + side].transform_point(0, 0)
            tgt = W["spine"].transform_point(sgn * tx * P["shoulder"], -T + ty * T)
            # (owner, 19 Dec 2026, a reel frame: the arm crossed the face to scratch the head) a hand that goes up to
            # the head keeps its elbow OUT to its own side - the forearm never lies across the face
            up, low = R.two_bone_ik(sh, tgt, P["uarm"] * scale, P["farm"] * scale,
                                    knee_x=(-sgn if ty < -0.3 else sgn))
            cur_u = rot.get("uarm_" + side, 0.0)
            cur_f = rot.get("farm_" + side, 0.0)
            rest_u = sk.bones["uarm_" + side][3]
            rest_f = sk.bones["farm_" + side][3]
            new_u = up - sp_ang - rest_u
            new_f = low - up - rest_f
            rot["uarm_" + side] = cur_u * (1 - w) + new_u * w
            rot["farm_" + side] = cur_f * (1 - w) + new_f * w
            hand_w = -sgn * D(ha)
            rot["hand_" + side] = (hand_w - low) * w
        W = sk.solve(st, x, ground_y - P["leg"] * scale, scale)
    return W
