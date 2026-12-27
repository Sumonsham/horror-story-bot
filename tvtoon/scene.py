"""scene engine: structured scene instructions -> timeline -> automatic performances -> camera shots -> video.

Scene (JSON / dict):
  {"location": "village_courtyard", "aspect": "16:9" | "9:16", "fps": 24 | 30, "subtitles": true,
   "cast": [{"id": "lumi_didi", "x": 1200}, {"id": "bappa", "x": 1700}],
   "beats": [
     {"who": "lumi_didi", "say": "বাপ্পা, তুমি কোথায় যাচ্ছ?", "audio": "line1.wav", "to": "bappa"},
     {"who": "bappa", "say": "...", "audio": "line2.wav", "emotion": "happy"},
     {"who": "bappa", "walk_to": 2400, "gait": "run"},
     {"who": "nibaran_dadu", "sit": true, "seat_h": 250}, {"who": "nibaran_dadu", "stand": true},
     {"who": "mili", "gesture": "wave", "sec": 2}, {"who": "mili", "emotion": "surprised", "sec": 1.5},
     {"pause": 1.0}, ...  ("with_prev": true starts a beat together with the one before)
   ]}
"""
import hashlib
import json
import math
import re
import os
import subprocess

import cairo

LINE_ = (0.16, 0.10, 0.08)
VH_SIZE_CYCLE = 1.85
import numpy as np

from tvtoon import animator as AN
from tvtoon import backgrounds as BG
from tvtoon import characters as CH
from tvtoon import lipsync as LS
from tvtoon import puppet as PP
from tvtoon import geom as G

CX0_DEFAULT = 1600.0
SCALE = 0.62                       # world px per character unit (an adult man is 620 px tall in the world)
AUDIO_SR = 24000

EMO_WORDS = {
    "scared": ["ভয়", "ভূত", "বাঁচাও", "সর্বনাশ", "অন্ধকার", "কে ওখানে"],
    "angry": ["রাগ", "চুপ", "বেরো", "কতবার বলেছি", "দুষ্টু"],
    "sad": ["দুঃখ", "কাঁদ", "হারিয়ে", "মন খারাপ", "আহা রে"],
    "laughing": ["হা হা", "হাহা", "হি হি"],
    "happy": ["বাহ", "দারুণ", "খুশি", "মজা", "ভালো", "চমৎকার", "সুন্দর"],
    "surprised": ["সত্যি", "কী!", "অবাক", "ওমা", "তাই নাকি"],
}


def classify(text):
    for emo, words in EMO_WORDS.items():
        if any(w in text for w in words):
            return emo
    if text.strip().endswith("!"):
        return "surprised"
    return "neutral"


def audio_len(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


REF_STYLE = os.getenv("TVTOON_REF_STYLE", "1") != "0"     # (owner's reference cartoon, 14 Dec 2026)

def _patch_spec(spec, patch):
    """a character's spec with this scene's changes (costume / accessories / colours / hair merged in)"""
    import copy
    out = copy.deepcopy(spec)
    for k, v in (patch or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        elif k == "accessories_add":
            out["accessories"] = list(out.get("accessories") or []) + list(v)
        else:
            out[k] = v
    return out


GRADES = [  # (warmth, saturation, hue shift in degrees) - a colour mood per story
    (0.00, 1.00, 0), (0.06, 1.12, -4), (-0.05, 1.08, 6), (0.04, 0.92, 10), (-0.03, 1.15, -8), (0.08, 1.05, 3),
    (-0.06, 0.95, -3), (0.02, 1.18, 8), (0.05, 0.98, -10), (-0.02, 1.10, 12)]


def _grade(bgr, variant):
    """a gentle per-story colour grade of the place (BGR uint8)"""
    import cv2
    warm, sat, hue = GRADES[int(variant) % len(GRADES)]
    if not (warm or hue or sat != 1.0):
        return bgr
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.int16)
    hsv[..., 0] = (hsv[..., 0] + int(hue / 2)) % 180
    hsv[..., 1] = np.clip(hsv[..., 1] * sat, 0, 255)
    out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    out[..., 2] *= 1 + warm
    out[..., 0] *= 1 - warm
    return np.clip(out, 0, 255).astype(np.uint8)


class Scene:
    def __init__(self, spec):
        try:                                               # (18 Dec 2026) the logic engine: rain = a roof / an
            from tvtoon import logic as _LG                # umbrella, no stool on a road (logic.py)
            spec = _LG.apply(spec)
        except Exception:
            pass
        from tvtoon import life as LF                      # the place's own people (life.py)
        try:
            lc, lb = LF.plan(spec)
        except Exception:
            lc, lb = [], []
        if lc:
            spec = dict(spec, cast=list(spec["cast"]) + lc, beats=list(spec["beats"]) + lb)
        try:                                               # (15 Dec 2026) a god's vahana stands beside the god
            vah = []
            ids_ = {c["id"] for c in spec["cast"]}
            if os.environ.get("TVTOON_VAHANA", "1") != "0" and spec.get("location") != "sky":
                for c in spec["cast"]:
                    v_ = (CH.SPECS.get(c["id"]) or {}).get("vahana")
                    if v_ and v_ in CH.SPECS and v_ not in ids_:
                        sp_v = (CH.SPECS[v_].get("animal") or {}).get("species")
                        big = sp_v in ("lion", "cow", "elephant")
                        gap_ = {"elephant": 660, "lion": 450, "cow": 470, "peacock": 290}.get(sp_v, 190)
                        vah.append({"id": v_, "x": float(c.get("x", 1600)) - gap_,
                                    "z": float(c.get("z", 0.0)) + (0.12 if big else 0.0), "vahana": True,
                                    "of": c["id"], "gap": gap_})
                        ids_.add(v_)
            if vah:
                spec = dict(spec, cast=list(spec["cast"]) + vah)
        except Exception:
            pass
        self.life = [c["id"] for c in lc]
        self.spec = spec
        self.fps = int(spec.get("fps", 24))
        self.aspect = spec.get("aspect", "16:9")
        self.W, self.H = (1920, 1080) if self.aspect == "16:9" else (1080, 1920)
        if spec.get("size"):
            self.W, self.H = spec["size"]
        _wdict = spec.get("world") if isinstance(spec.get("world"), dict) else {}
        self._base_wind = float(spec.get("wind") if "wind" in spec else _wdict.get("_wind", 0.4))
        if "wind" not in spec and "_wind" not in _wdict:   # (5 Dec 2026) the story's own words set the wind
            try:
                import json as _json
                from tvtoon import livebg as _LB
                _ww = _LB.wind_from_words(_json.dumps([spec.get("beats"), _wdict.get("place"), spec.get("weather"),
                                                       spec.get("place")], ensure_ascii=False, default=str))
                if _ww is not None:
                    self._base_wind = _ww
            except Exception:
                pass
        self.wind = self._base_wind
        self._talk_view = spec.get("talk_view") or _wdict.get("_talk_view")
        self._bg_image_path = spec.get("bg_image") or _wdict.get("_bg_image")
        self.bg_surface = None
        self.lean_out = set()
        self.perf, self.puppets, self.order = {}, {}, []
        self.depth = {}
        for c in spec["cast"]:
            if c.get("spec") and c["id"] not in CH.SPECS:          # a character made for this story (it travels with it)
                CH.SPECS[c["id"]] = c["spec"]
            disguised = bool(c.get("disguise")) and CH.get(c["id"]).get("ghost") is not None
            human_id = (c["id"][: -len("__ghost")] if c["id"].endswith("__ghost") else c["id"] + "__human")
            base_ = CH.get(human_id if disguised else c["id"])
            if c.get("patch"):                                 # (15 Dec 2026) this scene's own look of the character
                base_ = _patch_spec(base_, c["patch"])         # (a disguise, a new costume: the same face and body)
            pp = PP.make(base_)
            self.puppets[c["id"]] = pp
            pf = AN.Perf(c["id"], pp, float(c["x"]))
            if disguised:                                      # the ghost comes as an ordinary person first
                pf.forms = (pp, PP.make(CH.get(c["id"])))
            self.depth[c["id"]] = float(c.get("z", 0.0))       # 0 = front row, 1 = far back (smaller, higher)
            if c.get("name_bn"):
                self.names = getattr(self, "names", {})
                self.names[c["id"]] = c["name_bn"]              # the story's own name for this actor
            pf.scale = self.cscale(c["id"])
            pf.scene = self
            if c.get("lean_out"):
                self.lean_out.add(c["id"])
            pf.side_talk = c.get("view", self._talk_view) == "side"          # talk face to face in profile
            if c.get("facing") in ("left", "right"):                         # standing in profile from the start
                pf.facing_side = -1.0 if c["facing"] == "left" else 1.0
            self.perf[c["id"]] = pf
            if c.get("vahana"):
                pf.extra = True                                # (drawn with the cast, never speaks / takes the camera)
            if c.get("extra"):
                pf.extra = True                                # a passer-by: never speaks, never takes the camera
                continue
            self.order.append(c["id"])
        from tvtoon import locations as LC
        from tvtoon import vehicles as VH
        loc = spec.get("location", "village_courtyard")
        self.world = LC.make(loc, spec.get("world")) if loc in LC.LOCATIONS else None
        self.vehicles = {}
        for v in spec.get("vehicles", []):
            veh = VH.Vehicle(v["id"], v["kind"], v["x"], z=v.get("z", 0.0), colour=v.get("colour"), cars=v.get("cars", 1),
                             lane=v.get("lane"))
            veh.facing = float(v.get("facing", 1.0))
            self.vehicles[v["id"]] = veh
        try:                                                   # (15 Dec 2026) a real character drives the bus
            from tvtoon import cabdriver as _CD
            _CD.attach(self)
        except Exception:
            pass
        if self.world is not None and hasattr(self.world, "draw_trains"):
            self.world.train_hook = self._draw_track_vehicles
        if (
            self._bg_image_path
            and os.path.exists(str(self._bg_image_path))
            and not any(getattr(v_, "lane", None) == "tracks" for v_ in self.vehicles.values())
            and loc not in ("boat", "train_inside", "bus_inside", "tram_inside", "car_inside")
        ):
            try:
                from PIL import Image as _PILImage
                from tvtoon import paintbg as _PB
                _bw, _bh = int(BG.WORLD_W + 1400), int(BG.WORLD_H + 620)
                _src = _PILImage.open(str(self._bg_image_path)).convert("RGB")
                if not _wdict.get("_story_set"):       # (18 Dec 2026) set_studio's own sets are already drawn flat
                    _src = _PB.vivid(_src, self.spec.get("horror") or str(self.spec.get("look", "")) == "horror")
                    _src = _PB.sketchify(_src)         # (14 Dec 2026) drawn like the characters, ink lines
                self._bg_y0 = -400.0
                if os.getenv("TVTOON_BG_LOCK", "1") != "0":
                    # 30 Nov 2026 (owner: "they walk on the walls, on the side walls, over the doors"): the painting
                    # is pinned to the FLOOR - 80 % down the painting (inside its floor / ground, which the painting
                    # request puts in the lower third) is exactly where the feet stand, and it no longer slides up and
                    # down against the people as the camera moves; a room's perspective side walls are cut off (people
                    # walked across them), the back wall continues instead
                    _bh = 1800
                    # (2 Dec 2026) the feet line is READ from each painting (paintbg.floor_line), not assumed at 80 %
                    _feet = 0.80 if loc == "sky" else _PB.floor_line(_src, self._bg_image_path)
                    _bh = int(max(1800, (BG.GROUND + 480) / max(0.5, _feet)))    # (the top always covers the sky)
                    self._bg_y0 = float(BG.GROUND) - _feet * _bh
                    _zones = _PB.stand_zones(self._bg_image_path) if loc != "sky" else None
                    if loc in ("ghar",) or (spec.get("world") or {}).get("kind") in ("hall", "bedroom", "kitchen", "office",
                                                                                  "hospital", "studio", "flat", "shed"):
                        _w0 = _src.width
                        _src = _src.crop((int(_w0 * 0.14), 0, int(_w0 * 0.86), _src.height))
                        if _zones:
                            _zones = [((a - 0.14) / 0.72, (b - 0.14) / 0.72) for a, b in _zones if b > 0.14 and a < 0.86]
                            _zones = [(max(0.0, a), min(1.0, b)) for a, b in _zones]
                    # (owner, 15 Dec 2026: "character er paa gulo sothik jaigai thakche na" - a boy stood in a boat,
                    # on rubble, on a counter) the painting is slid sideways so that the people stand on the OPEN
                    # floor the art director found on the feet line (TVTOON_STAND_ZONES=0 off)
                    if _zones and os.getenv("TVTOON_STAND_ZONES", "1") != "0":
                        _nw = _src.width * _bh / float(_src.height)
                        _cx = [float(c_.get("x", CX0_DEFAULT)) for c_ in (spec.get("cast") or []) if "x" in c_]
                        self._bg_shift = _PB.stand_shift(_zones, _cx, _nw)
                # (26 Nov 2026) the painting keeps its shape: scaled to the height, the width continued (mirrored)
                # instead of squeezed to 2.7:1; the strip under it in the painting's own ground colour
                _im = _PB.strip(_src, _bw, _bh, getattr(self, "_bg_shift", 0.0)).convert("RGBA")
                self._bg_ground = _PB.ground_colour(_src)
                _arr = np.array(_im)
                self._depth = None
                try:                                   # (6 Dec 2026) the painting's own depth: real 2.5D parallax
                    from tvtoon import depthpar as _DP
                    if _DP.on():
                        _dd = None
                        _dpath = str(self._bg_image_path) + ".depth.png"
                        if _wdict.get("_story_set") and os.path.exists(_dpath) and os.environ.get("TVTOON_TRUE_DEPTH") != "0":
                            try:       # (27 Dec 2026) set_studio's own depth map: every element one flat depth (no bent pillars)
                                import cv2 as _cv
                                _dm = _PILImage.open(_dpath).convert("RGB")
                                _dm = np.array(_PB.strip(_dm, _bw, _bh, getattr(self, "_bg_shift", 0.0)))[:, :, 0]
                                _dd = _cv.GaussianBlur(_dm.astype(np.float32) / 255.0, (0, 0), 3.0)
                            except Exception:
                                _dd = None
                        self._depth = _DP.surface(_dd if _dd is not None else _DP.depth(_arr[:, :, :3]))
                except Exception:
                    self._depth = None
                self._open_sky = _open_sky(_arr[:, :, :3], loc, spec)   # (10 Dec 2026) birds only under a real sky
                self._live = None
                try:                                   # (5 Dec 2026) the painting's leaves sway, its water ripples
                    from tvtoon import livebg as _LB
                    if _LB.on():
                        _sway = None
                        _swp = str(self._bg_image_path) + ".sway.png"
                        if _wdict.get("_story_set") and os.path.exists(_swp):    # (19 Dec 2026) each element its own sway
                            try:
                                _swi = _PILImage.open(_swp).convert("RGB")
                                _sway = np.array(_PB.strip_nearest(_swi, _bw, _bh, getattr(self, "_bg_shift", 0.0)))[:, :, ::-1]
                            except Exception:
                                _sway = None
                        self._live = _LB.build(_arr[:, :, :3], (float(BG.GROUND) - self._bg_y0) / float(_bh), sway=_sway)
                        if self._live is not None and os.environ.get("TVTOON_MIST", "1") != "0":
                            # (owner's reference, 14 Dec 2026: the background moves too) a horror night or a
                            # misty / foggy place gets drifting ground mist
                            import json as _json2
                            _txt = _json2.dumps([spec.get("weather"), (spec.get("world") or {}).get("place"),
                                                spec.get("place")], ensure_ascii=False).lower()
                            self._live["mist"] = (self.look() == "horror" and not self._indoor()) or any(
                                k_ in _txt for k_ in ("fog", "mist", "কুয়াশা", "কুয়াশা", "धुंध", "कोहरा"))
                        if self._live and self._live.get("water") and not self._water_named():
                            # (14 Dec 2026, the owner's 2 PM horror frames: white rings floating in the air and
                            # wavy walls - the blue-grey night painting was read as water) the painting's water
                            # moves only when the story's place really has water and is outdoors
                            self._live["water"] = None
                except Exception:
                    self._live = None
                self._skyfx = None
                try:                                   # (owner, 14 Dec 2026) lightning, the moon, dust, flying straw
                    from tvtoon import skyfx as _SF
                    self._skyfx = _SF.build(self, _arr[:, :, :3], -700, getattr(self, "_bg_y0", -400.0))
                except Exception:
                    self._skyfx = None
                # Convert RGBA to Cairo ARGB32 (BGRA on little-endian)
                _bgra = np.empty((_bh, _bw, 4), dtype=np.uint8)
                _bgra[:, :, 0] = _arr[:, :, 2]
                _bgra[:, :, 1] = _arr[:, :, 1]
                _bgra[:, :, 2] = _arr[:, :, 0]
                _bgra[:, :, 3] = 255
                self._bg_buf = np.ascontiguousarray(_bgra)
                self._bg_h = float(_bh)
                self.bg_surface = cairo.ImageSurface.create_for_data(
                    self._bg_buf, cairo.FORMAT_ARGB32, _bw, _bh, _bw * 4
                )
            except Exception:
                self.bg_surface = None
        for pf in self.perf.values():
            pf.rides = []
        self.lines, self.props, self.shots = [], [], []
        self.transforms = []
        self.log = []
        self.duration = self._plan()
        self._est = None
        try:                                                # (16 Dec 2026) the building from a drone, then its inside
            ext_ = self.spec.get("establish_ext")
            if ext_ and os.getenv("TVTOON_ESTABLISH", "1") != "0" and self.duration > 7.0:
                from tvtoon import locations as _LOC
                _LOC._register_interiors()
                if ext_ in _LOC.LOCATIONS:
                    w_ = dict(self.spec.get("world") or {})
                    w_.pop("kind", None)
                    w_.pop("throne", None)
                    est_ = {"location": ext_, "world": w_, "fps": self.spec.get("fps", 24),
                            "size": [self.W, self.H], "aspect": self.spec.get("aspect", "16:9"),
                            "cast": [], "beats": [{"pause": 6.0, "at": 0}], "look": self.spec.get("look"),
                            "part_text": "", "subtitles": False}
                    if self.spec.get("establish_setpiece"):        # (19 Dec 2026) the tea stall outside, its seller,
                        from tvtoon import setpieces as _SPe       # and the people's car parked beside it
                        est_["setpiece_kind"] = self.spec["establish_setpiece"]
                        _SPe.plan(est_, "", "")
                        if self.spec.get("location") == "car_inside":
                            est_["vehicles"] = [{"id": "parked_car", "kind": "car", "x": 900, "z": 0.1,
                                                 "colour": (self.spec.get("world") or {}).get("colour")}]
                    self._est = Scene(est_)
                    self._est._cam_override = self._est_cam
                    self._est_dur = 4.0
        except Exception:
            self._est = None
        try:                                                # (15 Dec 2026) a vahana walks after its god
            if os.environ.get("TVTOON_VAHANA_FOLLOW") != "0":
                for c in self.spec.get("cast", []):
                    g_ = c.get("of")
                    if c.get("vahana") and g_ in self.perf and c["id"] in self.perf:
                        pv, pg = self.perf[c["id"]], self.perf[g_]
                        gap_ = float(c.get("gap", 300))
                        pv.moves = [(m[0] + 0.35, m[1] + 0.35, m[2] - gap_, m[3] - gap_) + tuple(m[4:]) for m in pg.moves]
        except Exception:
            pass
        try:                                                # (14 Dec 2026) a bird on the branch (perch.py)
            from tvtoon import perch as _PC
            _PC.setup(self)
        except Exception:
            self.trees = []
        try:                                                # (15 Dec 2026) the place's own things (setpieces.py)
            from tvtoon import setpieces as _SP
            _SP.setup(self)
        except Exception:
            self.stall = self.thing = None
        try:                                                # (20 Dec 2026) the things the story names (objectart.py)
            from tvtoon import objectart as _OAs
            if not getattr(self, "objects", None):
                _OAs.place(self)
        except Exception:
            self.objects = []
        try:                                                # (15 Dec 2026) hands touch things and people (interact.py)
            from tvtoon import interact as _IX
            _IX.setup(self)
        except Exception:
            self.ix = []
        try:                                                # (15 Dec 2026) chairs, a table, a glass of tea
            from tvtoon import furniture as _FU
            _FU.setup(self)
        except Exception:
            self.tables, self.drinks = [], []
        try:                                                # (15 Dec 2026) every thing of our stories in use
            from tvtoon import things as _TH
            _TH.setup(self)
        except Exception:
            self.uses = []

    def _night(self, t):
        if self.world is not None:
            try:
                from tvtoon import world as WD
                return max(0.0, min(1.0, (0.25 - WD.tod_palette(self.world.hour(t))[3]) / 0.5))
            except Exception:
                pass
        return 1.0 if self.look() == "horror" else 0.0

    HEADLIGHT_KINDS = {"car": 0.43, "bus": 0.27, "auto": 0.35, "toto": 0.35, "bike": 0.62, "tram": 0.3}

    def _headlights(self, ctx, t, m):
        """(owner, 15 Dec 2026: "garir light er chota gele perulo") at night a vehicle's headlights throw a warm
        cone along the road ahead of it and a pool on the ground; whatever / whoever is inside the cone is lit as the
        vehicle passes (drawn over the people, additive). TVTOON_HEADLIGHTS=0 off."""
        if os.getenv("TVTOON_HEADLIGHTS", "1") == "0" or not self.vehicles:
            return
        night = self._night(t)
        if night < 0.3:
            return
        for vid, v in self.vehicles.items():
            ky = self.HEADLIGHT_KINDS.get(v.kind)
            if ky is None or getattr(v, "lane", "") == "tracks":
                continue
            sc_ = self.vscale(vid) * v.k
            d_ = v.direction(t)
            L_ = v.sp["L"] * sc_
            lx = v.x_at(t) + d_ * L_ / 2
            gy_ = self.vgy(vid)
            ly = gy_ - v.sp["H"] * sc_ * ky
            reach = 1900.0 * self.vscale(vid) / SCALE
            ctx.save()
            ctx.set_matrix(m)
            ctx.set_operator(cairo.OPERATOR_ADD)
            g = cairo.LinearGradient(lx, ly, lx + d_ * reach, ly)
            g.add_color_stop_rgba(0.0, 1.0, 0.92, 0.7, 0.42 * night)
            g.add_color_stop_rgba(0.55, 1.0, 0.9, 0.65, 0.16 * night)
            g.add_color_stop_rgba(1.0, 1.0, 0.9, 0.6, 0.0)
            ctx.set_source(g)
            ctx.move_to(lx, ly - 10)
            ctx.line_to(lx + d_ * reach, ly - reach * 0.16)
            ctx.line_to(lx + d_ * reach, gy_ + 40)
            ctx.line_to(lx, gy_ - 4)
            ctx.close_path()
            ctx.fill()
            rg = cairo.RadialGradient(lx + d_ * reach * 0.42, gy_ - 6, 10, lx + d_ * reach * 0.42, gy_ - 6, reach * 0.42)
            rg.add_color_stop_rgba(0, 1.0, 0.9, 0.62, 0.30 * night)   # the pool of light on the road
            rg.add_color_stop_rgba(1, 1.0, 0.9, 0.62, 0.0)
            ctx.save()
            ctx.translate(lx + d_ * reach * 0.42, gy_ - 6)
            ctx.scale(1.0, 0.16)
            ctx.translate(-(lx + d_ * reach * 0.42), -(gy_ - 6))
            ctx.set_source(rg)
            ctx.arc(lx + d_ * reach * 0.42, gy_ - 6, reach * 0.42, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()
            ctx.restore()

    STYLE_MAP = {   # (16 Dec 2026) the production bible's shot style turns the director's shot choices
        "tense": {"wide": "medium", "full": "medium", "medium": "close", "two": "ots"},
        "intimate": {"wide": "medium", "full": "medium", "two": "ots"},
        "epic": {"close": "medium", "medium": "full", "ots": "two"},
        "reverent": {"close": "medium", "medium": "full", "two": "wide"},
        "comic": {"close": "medium", "ots": "two", "medium": "full"},
        "calm": {},
    }

    def _shot_style(self, auto):
        """every other shot of the scene takes its style's framing (tense = closer, epic / reverent = wider ...);
        moves: tense pushes in, epic / reverent glide"""
        st_ = self.spec.get("shot_style")
        if not st_ or st_ not in self.STYLE_MAP or os.getenv("TVTOON_SHOT_STYLE", "1") == "0":
            return auto
        mp = self.STYLE_MAP[st_]
        out = []
        for k, (t0, t1, sh) in enumerate(auto):
            sh = dict(sh)
            if k % 2 == 1 and sh.get("type") in mp and sh.get("type") != "establish":
                sh["type"] = mp[sh["type"]]
            if st_ == "tense" and sh.get("type") in ("close", "medium") and "move" not in sh and k % 3 == 0:
                sh["move"] = "push"
            out.append((t0, t1, sh))
        return out

    def _vary_shots(self, auto):
        """(owner, 19 Dec 2026: "ekই chheler ekই rokom close-up barbar") a camera that never repeats itself: no shot
        is held longer than ~6 s (a long one is cut into a sequence), the narration's cut-aways ROTATE through the
        whole cast and the place - wide, a slow pan over the place itself (`scenery`: the room's things, the
        building, the trees), full figure, medium, close, the others in the scene - and no two following shots have
        the same framing of the same person. A shot of someone SPEAKING keeps him in it (only its size changes).
        TVTOON_SHOT_VARIETY=0 = before."""
        if self.spec.get("objects") and not getattr(self, "objects", None):
            try:                                            # the named things stand in the place before the camera plans
                from tvtoon import objectart as _OAp
                _OAp.place(self)
            except Exception:
                self.objects = []
        if os.getenv("TVTOON_SHOT_VARIETY", "1") == "0" or not auto:
            return auto
        cast = [c for c in self.order if c in self.perf and not getattr(self.perf[c], "extra", False)]
        spoken = [(l["t0"], l["t1"], l["who"]) for l in self.lines if not l.get("narrator")]

        def speaker(t0, t1):
            best, ov = None, 0.0
            for a_, b_, w_ in spoken:
                o_ = min(t1, b_) - max(t0, a_)
                if o_ > ov:
                    best, ov = w_, o_
            return best if ov > 0.4 * (t1 - t0) else None
        keep = ("establish", "track", "reaction")
        MAXLEN = float(os.getenv("TVTOON_SHOT_MAX", "6.0"))
        pieces = []
        for t0, t1, sh in auto:
            if sh.get("type") in keep or sh.get("drone") or t1 - t0 <= MAXLEN:
                pieces.append((t0, t1, dict(sh), False))
                continue
            n = max(2, int(math.ceil((t1 - t0) / 4.6)))
            step = (t1 - t0) / n
            for k in range(n):
                pieces.append((t0 + k * step, t0 + (k + 1) * step, dict(sh) if k == 0 else {}, k > 0))
        rot = ["wide", "scenery", "medium", "full", "close", "two", "medium", "scenery", "full"]
        # (owner, 20 Dec 2026: "story teller ebong kono conversation e jeta bolbe scene e setai ghotbe") what the
        # narration NAMES is what the camera shows at that moment: a person of the scene -> that person; a thing of the
        # room (the fireplace, the table, the curtains, the clock ...) -> the camera on that thing
        narr = [(l["t0"], l["t1"], str(l.get("text", ""))) for l in self.lines if l.get("narrator")]
        names = {}
        for c_ in self.spec.get("cast", []):
            if c_.get("id") in cast:
                nm_ = [str(c_.get("name_bn") or ""), str(c_.get("name") or "")] + list(c_.get("names") or [])
                nm_ += [str(c_["id"]).split("_")[0]]
                names[c_["id"]] = [n_.lower() for n_ in nm_ if len(n_) >= 2]
        things = []
        try:
            if self.world is not None and hasattr(self.world, "prop_plan") and os.getenv("TVTOON_SHOW_NAMED", "1") != "0":
                from tvtoon import roomprops as _RPv
                plan_ = self.world.prop_plan()
                if plan_:
                    rx_ = dict(_RPv.WORDS)
                    things = [(th_, x_, rx_[th_]) for th_, x_ in plan_[0] if th_ in rx_]
        except Exception:
            things = []
        for ob_ in getattr(self, "objects", None) or []:        # the story's own named things (objectart.py)
            if ob_.get("rx"):
                things.insert(0, (ob_["id"], ob_["x"] - 150, ob_["rx"]))
        obj_by = {ob_["id"]: ob_ for ob_ in getattr(self, "objects", None) or []}

        def named(t0, t1):
            for a_, b_, txt in narr:
                if min(t1, b_) - max(t0, a_) > 0.5 * (t1 - t0) or (a_ <= (t0 + t1) / 2 <= b_):
                    low = txt.lower()
                    for th_, x_, rx_ in things:
                        if re.search(rx_, txt, re.I):
                            return ("thing", x_, th_)
                    for cid_, nms in names.items():
                        if any(n_ in low for n_ in nms):
                            return ("who", cid_, None)
            return None
        if not cast:
            return [(a_, b_, sh or {"type": "wide"}) for a_, b_, sh, _f in pieces]
        out, prev, r_i, w_i = [], None, 0, 0
        hits_ = {}
        moves = ["push", None, "pull", None]
        for k, (t0, t1, sh, free) in enumerate(pieces):
            sp_ = speaker(t0, t1)
            free = free or bool(sh.get("_narr"))         # the narration's own cut-aways rotate too
            nm_hit = named(t0, t1) if (free or not sh.get("type") or (not sp_ and sh.get("type") not in keep)) \
                and os.getenv("TVTOON_SHOW_NAMED", "1") != "0" else None
            if nm_hit and nm_hit[0] == "thing":
                sh = {"type": "scenery", "who": cast[0], "at_x": float(nm_hit[1]), "thing": nm_hit[2]}
                if nm_hit[2] in obj_by:                     # framed to its own size (a coin close, a boat wide)
                    ob_ = obj_by[nm_hit[2]]
                    sh["at_h"], sh["at_y"] = ob_["h"], ob_["y"]
                prev = ("scenery", None)
                out.append((t0, t1, sh))
                continue
            if nm_hit and nm_hit[0] == "who" and not sp_:
                hits_[nm_hit[1]] = hits_.get(nm_hit[1], -1) + 1
                typ_ = ("medium", "full", "close")[hits_[nm_hit[1]] % 3]
                sh = {"type": typ_, "who": nm_hit[1]}
                prev = (typ_, nm_hit[1])
                out.append((t0, t1, sh))
                continue
            if free or not sh.get("type"):
                typ = rot[r_i % len(rot)]
                r_i += 1
                if prev and typ == prev[0] and typ in ("wide", "scenery", "two"):
                    typ = rot[r_i % len(rot)]                # never two wide views one after the other
                    r_i += 1
                if typ == "two" and len(cast) < 2:
                    typ = "full"
                who = sp_ or cast[w_i % len(cast)]
                if typ in ("medium", "close", "full"):
                    w_i += 1
                sh = {"type": typ, "who": who}
                if typ == "two":
                    sh["to"] = next((c for c in cast if c != who), None)
                if typ == "scenery":
                    sh["side"] = 1 if (k // 2) % 2 == 0 else -1
                if typ in ("medium", "close") and moves[k % 4]:
                    sh["move"] = moves[k % 4]
            sig = (sh.get("type"), sh.get("who") if sh.get("type") not in ("wide", "scenery", "establish") else None)
            if prev and sig == prev and sh.get("type") not in keep:     # the same framing again: another one
                if sp_ or len(cast) < 2:
                    sh = dict(sh, type={"medium": "close", "close": "full", "full": "medium", "ots": "medium",
                                         "two": "ots" if sh.get("to") else "full", "wide": "full",
                                         "scenery": "wide"}.get(sh.get("type"), "full"))
                    if sh["type"] == "ots" and not sh.get("to"):
                        sh["type"] = "full"
                else:
                    sh = dict(sh, who=next((c for c in cast if c != sh.get("who")), sh.get("who")))
                sig = (sh.get("type"), sh.get("who") if sh.get("type") not in ("wide", "scenery", "establish") else None)
            prev = sig
            out.append((t0, t1, sh))
        return out

    def _drone_ok(self):
        """a drone opening only over a painted OUTDOOR place (never in a room, the sky or a vehicle)"""
        if os.getenv("TVTOON_DRONE", "1") == "0":
            return False
        if self.bg_surface is None or not getattr(self, "_bg_h", None):
            # (16 Dec 2026) our own drawn outdoor worlds get the drone opening too (the painted sets are off)
            if self.world is None or os.getenv("TVTOON_DRONE_DRAWN", "1") == "0":
                return False
        if getattr(self, "sky", False) or self.spec.get("location") in ("boat", "train_inside", "bus_inside", "tram_inside", "car_inside"):
            return False
        try:
            return not self._indoor()
        except Exception:
            return False

    def _logical_entries(self):
        """R12 (owner, 18 Dec 2026: "kono character er entry obasyob jeno na hoi. golpo onujayi entry hobe"): inside a
        room nobody walks in through the wall from the side of the picture - a person who comes in appears IN THE
        DOORWAY as the door swings open (1 s before) and walks from the door to his place; a ghost that 'enters'
        indoors fades in where it stands (ghost forms already float / fade). Outdoors the entries stay as the story
        sets them (from the distance up the road, along the path, from the side the path leads). LOGIC_ENTRY=0 off."""
        if os.environ.get("LOGIC_ENTRY", "1") == "0" or self.world is None:
            return
        if self.spec.get("location") == "car_inside":         # (19 Dec 2026) in a car everyone stays in his seat
            for pf in self.perf.values():
                pf.moves = []
            return
        def _entry(cid, pf):                                   # a walk IN: it ends nearer the others than it began
            if not pf.moves:
                return False
            t0, t1, xa, xb, gait = pf.moves[0]
            if abs(xa - xb) < 1500 or abs(xa - pf.x0) > 1:
                return False
            oth = [p.x0 for c, p in self.perf.items() if c != cid and not getattr(p, "extra", False)]
            mid = sum(oth) / len(oth) if oth else 1600.0
            return abs(xb - mid) < abs(xa - mid)
        for cid, pf in self.perf.items():                      # nobody waits visibly at the edge of the place before
            if getattr(pf, "extra", False) or not pf.moves:    # his entry: he is simply not there until he comes
                continue
            t0, t1, xa, xb, gait = pf.moves[0]
            if _entry(cid, pf) and t0 > 0.05:
                pf.hidden.append([0.0, t0])
        if not self._indoor():
            return
        door = getattr(self.world, "door", None)
        if not (isinstance(door, (tuple, list)) and len(door) >= 3) or not hasattr(self.world, "door_t"):
            return
        dcx = float(door[0]) + float(door[2]) / 2.0
        first_open = None
        for cid, pf in self.perf.items():
            if getattr(pf, "extra", False) or not pf.moves:
                continue
            t0, t1, xa, xb, gait = pf.moves[0]
            if not _entry(cid, pf):                            # not a walk in from outside the picture
                continue
            ghost = "__ghost" in str(cid) or bool((CH.get(cid) or {}).get("ghost") is not None and (CH.get(cid) or {}).get("float"))
            if ghost:
                pf.moves[0] = (t0, t0 + 0.01, xa, xb, gait)    # it is simply there (its own fade / float)
                continue
            dur = max(0.8, abs(xb - dcx) / max(1.0, abs(xb - xa)) * (t1 - t0))
            pf.moves[0] = (t0, t0 + 0.02, xa, dcx, gait)      # in the doorway as the door opens ...
            pf.moves.insert(1, (t0 + 0.02, t0 + 0.02 + dur, dcx, xb, gait))   # ... then to his place
            first_open = t0 - 1.0 if first_open is None else min(first_open, t0 - 1.0)
        # (19 Dec 2026) and nobody leaves a room through the wall: a walk out of the picture goes to the door,
        # and he is gone in the doorway
        for cid, pf in self.perf.items():
            if getattr(pf, "extra", False) or not pf.moves:
                continue
            for k_, (t0, t1, xa, xb, gait) in enumerate(list(pf.moves)):
                if k_ == 0 and _entry(cid, pf):
                    continue                                   # (an entry - done above)
                if abs(xb - xa) < 1500 or abs(xb - dcx) < 200:
                    continue
                dur = max(0.8, abs(dcx - xa) / max(1.0, abs(xb - xa)) * (t1 - t0) * 1.6)
                pf.moves[k_] = (t0, t0 + dur, xa, dcx, gait)
                pf.hidden.append([t0 + dur, 1e9])
                first_open = (t0 + dur - 1.0) if first_open is None else min(first_open, t0 + dur - 1.0)
        if first_open is not None and float(getattr(self.world, "door_t", 1e9)) > first_open:
            self.world.door_t = max(0.0, first_open)

    def _indoor(self):
        """(14 Dec 2026) the place is inside (a room, a hall, a corridor ...) by its kind / words / painting"""
        if "_indoor_v" not in self.__dict__:
            v = False
            try:
                from tvtoon import ambient as _AM
                w_ = self.spec.get("world") or {}
                kind = str(w_.get("kind") or "").lower()
                loc = self.spec.get("location")
                txt = " ".join(str(x) for x in (w_.get("text"), w_.get("place"), self.spec.get("place"), loc)).lower()
                outdoor = any(o in txt for o in ("courtyard", "উঠোন", "আঙিনা", "veranda", "বারান্দা", "garden", "field",
                                                  "মাঠ", "road", "রাস্তা", "street", "ghat", "ঘাট", "river", "নদী",
                                                  "forest", "জঙ্গল", "বন", "village path", "mela", "মেলা", "fair"))
                v = (loc in ("ghar", "zamindar_bari", "train_inside", "bus_inside", "tram_inside", "car_inside") or
                     kind in _AM.INDOOR_KINDS or any(k_ in kind for k_ in ("room", "hall", "inside")) or
                     (any(wd in txt for wd in _AM.INDOOR_WORDS + ("ঘরে", "ঘরের", "দালান", "বাড়ির ভেতর", "corridor",
                                                                  "বারান্দার ভেতর", "attic", "চিলেকোঠা", "সিঁড়ি",
                                                                  "staircase", "basement"))
                      and not outdoor))
                if not v and self.bg_surface is not None and "_open_sky" in self.__dict__:
                    v = not self._open_sky and not outdoor      # (the painting shows no sky at all)
            except Exception:
                v = False
            self._indoor_v = v
        return self._indoor_v

    def _water_named(self):
        """the story's place has a pond / river / lake ... and is outdoors"""
        import json as _j
        txt = _j.dumps([self.spec.get("place"), (self.spec.get("world") or {}).get("place"),
                        (self.spec.get("world") or {}).get("text"), self.spec.get("location")], ensure_ascii=False).lower()
        named = any(k in txt for k in ("pond", "river", "lake", "sea", "canal", "ghat", "water", "stream", "পুকুর",
                                       "নদী", "দীঘি", "দিঘি", "ঝিল", "খাল", "বিল", "সাগর", "সমুদ্র", "ঘাট", "জলা",
                                       "तालाब", "नदी", "झील", "घाट"))
        return named and not self._indoor()

    def _ambient(self):
        """(6 Dec 2026) birds, pond rings, butterflies - made once per scene (ambient.py)"""
        a = getattr(self, "_amb", None)
        if a is not None:
            return a or None
        self._amb = False
        try:
            from tvtoon import ambient as _AM
            if not _AM.on() or self.sky:
                return None
            if not hasattr(self, "_open_sky"):                 # (10 Dec 2026) a drawn place: indoors = no birds
                self._open_sky = _open_sky(None, self.spec.get("location"), self.spec)
            hr = self.world.hour(0.0) if self.world is not None else float(self.spec.get("hour", 12.0))
            wat = None
            lv = getattr(self, "_live", None) or {}
            if lv.get("water") and self._water_named():
                wat = (lv["water"][1], lv["water"][0].get_width(), lv["water"][0].get_height())
            seed = sum(ord(ch) for ch in str(self.spec.get("title", "")) + str(self.spec.get("location", ""))) + 7
            self._amb = _AM.Ambient(seed, hr, self.look() == "horror", wat, self._base_wind,
                                    float(getattr(self, "duration", 0) or 900.0) + 5.0)
        except Exception:
            self._amb = False
        return self._amb or None

    # -------------------------------------------------------------- planning
    STRONG = ("surprised", "scared", "angry", "laughing", "crying")
    REACT = {"surprised": "surprised", "scared": "scared", "angry": "scared", "laughing": "happy", "crying": "sad",
             "sad": "sad", "happy": "happy"}

    def _plan(self):
        """beats -> performances + AUTOMATIC shots (story-driven camera). A beat's "shot" overrides the choice:
        a type ("establish", "wide", "full", "medium", "close", "ecu", "ots", "two", "reaction", "track") or a dict."""
        t = float(self.spec.get("t_start", 0.5))
        prev = (t, t)
        self.sky = bool(self.spec.get("sky")) or self.spec.get("location") == "sky"
        for pf_ in self.perf.values():                         # (2 Dec 2026) in the sky everyone is in the air
            pf_.sky = self.sky and not pf_.pp.spec.get("animal")
        auto = []                      # (t0, t1, shot) chosen by the story rules
        self._ix_beats = []            # (15 Dec 2026) the story's touches, for interact.py
        n_line = 0
        to_end = []
        for bi, b in enumerate(self.spec["beats"]):
            t0 = float(b["at"]) if "at" in b else (prev[0] if b.get("with_prev") else t)   # 'at': an exact time
            who = b.get("who")
            pf = self.perf.get(who)
            shot = None
            if "pause" in b:
                t1 = t0 + float(b["pause"])
                if bi == 0:
                    shot = {"type": "establish"}               # open the scene on the place
                elif bi == len(self.spec["beats"]) - 1:
                    shot = {"type": "wide", "trans": "ease", "move": "pull", "ease": 2.0}
                else:
                    shot = {"type": "wide"}
            elif "say" in b:
                text = b["say"]
                emo = b.get("emotion") or classify(text)
                aud = b.get("audio")
                how = "given"
                if not (aud and os.path.exists(aud)):
                    from tvtoon import voices as VO
                    aud, how = VO.line(who, text, emo, log=lambda *a: None)
                if aud and os.path.exists(aud):
                    dur = audio_len(aud)
                    ev, info = LS.align(aud, text)
                    loud, hop = LS.loudness_track(aud)
                else:                                          # no audio: an honest silent beat (no mouth movement)
                    dur = max(1.5, 0.19 * len(LS.syllables(text)))
                    ev, info, loud, hop = [(0.0, "X")], {"method": "NO AUDIO - mouth stays closed"}, np.zeros(1), 0.01
                t1 = t0 + dur
                to = b.get("to")
                if not to and len(self.order) >= 2:
                    others = [c_ for c_ in self.order if c_ != who and not getattr(self.perf.get(c_), "extra", False)]
                    if others:
                        to = min(others, key=lambda c_: abs(self.perf[c_].x_at(t0) - pf.x_at(t0)))
                if b.get("lean_out") and who:
                    self.lean_out.add(who)
                pf.speech.append((t0, t1, ev, loud, hop, emo, to))
                if to and to in self.perf and abs(self.perf[to].x_at(t0) - pf.x_at(t0)) < 330:
                    pf.near_talk.append((t0, t1))              # (15 Dec 2026) too close for a palm held out
                if emo != "neutral":
                    pf.emotions.append((t0, t1 + 0.6, emo))
                if b.get("gesture"):
                    g_ = b["gesture"]
                    if g_ in self.FACE_GESTURES:           # (owner 30 Nov: a hand over the mouth hides the lip-sync)
                        pf.gestures.append((max(0.0, t0 - 1.3), t0 + 0.15, g_, b.get("side"), None))
                    else:
                        pf.gestures.append((t0, t1, g_, b.get("side"), None))
                self.lines.append({"t0": t0, "t1": t1, "who": who, "text": text, "audio": aud, "voice": how, "emotion": emo,
                                   "lipsync": info, "to": to})
                # camera: the first exchange in a two-shot (eased in from the establishing shot), then shot /
                # reverse shot over the listener's shoulder, a close-up on strong emotion
                many = len(self.order) >= 3
                if n_line == 0 and to:
                    shot = {"type": "two", "to": to, "trans": "ease"}
                elif emo in self.STRONG:
                    shot = {"type": "close", "move": "push"}
                elif os.getenv("TVTOON_CONV_WIDE", "1") != "0" and to and many and n_line % 4 == 2:
                    shot = {"type": "wide"}                    # (30 Nov 2026: now and then the whole group is seen)
                elif to and (n_line % 2 == 1 or (os.getenv("TVTOON_CINE_TALK", "1") != "0" and n_line % 4 != 0)):
                    # (owner, 15 Dec 2026 00:09: "audience er samne stage e perform korche") a talk is filmed
                    # shot / reverse shot over the listener's shoulder - the side-by-side two-shot only now and then
                    shot = {"type": "ots", "to": to}
                elif os.getenv("TVTOON_CONV_WIDE", "1") != "0" and to:
                    shot = {"type": "two", "to": to}           # (the one spoken to stays in the frame)
                else:
                    shot = {"type": "medium", "to": to}
                n_line += 1
                tail = 0.35
                if to in self.perf and emo in self.STRONG and not b.get("no_reaction"):
                    # a REACTION: the listener answers the emotion with his whole face and body, in close-up
                    self.perf[to].emotions.append((t1 - 0.2, t1 + 1.3, self.REACT.get(emo, "surprised")))
                    auto.append((t1, t1 + 1.1, {"type": "reaction", "who": to}))
                    tail = 1.1
                t1 += tail
            elif "narrate" in b:                               # a voice-over: no one on screen speaks
                from tvtoon import voices as VO
                text = b["narrate"]
                if b.get("audio") and os.path.exists(b["audio"]):     # the bot's own recorded line
                    aud, how = b["audio"], "given"
                else:
                    aud, how = VO.line("narrator", text, b.get("emotion", "neutral"), log=lambda *a: None)
                dur = audio_len(aud) if aud and os.path.exists(aud) else max(1.5, 0.19 * len(LS.syllables(text)))
                t1 = t0 + dur
                self.lines.append({"t0": t0, "t1": t1, "who": "narrator", "narrator": True, "text": text, "audio": aud,
                                   "voice": how, "emotion": "neutral", "lipsync": {"method": "voice-over"}, "to": None})
                t1 += 0.3
                shot = b.get("shot_type") and {"type": b["shot_type"]}
                if self.order and t1 - t0 > 7.0 and (shot or {}).get("type") in ("wide", "establish", None):
                    # (24 Nov 2026) a long narration is not one held wide shot: the place for ~4 s, then the camera
                    # goes in on the people (medium, then a two-shot) while the voice goes on
                    sub = [c for c in self.order if c in self.perf and not getattr(self.perf[c], "extra", False)]
                    main = who if who in sub else (sub[0] if sub else None)
                    if main:
                        k_ = t0 + 4.0
                        seq = [{"type": "medium", "who": main, "_narr": True},
                               {"type": "two", "who": main, "to": next((c for c in sub if c != main), None), "_narr": True}]
                        j = 0
                        while k_ < t1 - 1.5:
                            auto.append((k_, min(t1, k_ + 5.0), dict(seq[j % 2])))
                            k_ += 5.0
                            j += 1
                        auto.append((t0, t0 + 4.0, dict(shot or {"type": "wide"}, who=who)))
                        shot = None
            elif "drive_to" in b:                              # a vehicle drives (accelerate, cruise, brake)
                v = self.vehicles[b["vehicle"]]
                x0 = v.x_at(t0)
                t1 = t0 + (4.0 if b.get("sec") == "end" else float(b.get("sec", 4.0)))
                v.moves.append((t0, t1, x0, float(b["drive_to"])))
                shot = {"type": "track", "who": b["vehicle"]}
                who = b["vehicle"]
            elif "ride" in b:                                  # get on: the rider sits on the vehicle's seat
                if b.get("lean_out") and who:
                    self.lean_out.add(who)
                pf.rides.append([0.0 if t0 <= 0.5 else t0, 1e9, b["ride"], int(b.get("seat", 0))])   # on it from frame 1
                v = self.vehicles[b["ride"]]
                if v.kind == "cycle" and int(b.get("seat", 0)) == 0:   # a cycle that fits the rider (a child gets a small one)
                    P_ = pf.pp.P                               # so the feet really reach the pedals at the bottom
                    need = (0.95 * (P_["thigh"] + P_["shin"]) + P_["foot_h"]) * self.cscale(who)
                    v.kmul = max(0.6, min(1.15, need / (243.6 * VH_SIZE_CYCLE * self.vscale(b["ride"]))))
                t1 = t0 + float(b.get("sec", 0.3))
            elif b.get("get_off"):
                for r_ in pf.rides:
                    if r_[1] > 1e8:
                        r_[1] = t0
                        pf.x0 = self.vehicle_seat_x(r_[2], r_[3], t0, who)
                        pf.moves = [m for m in pf.moves if m[1] <= t0]
                t1 = t0 + float(b.get("sec", 0.3))
            elif "walk_to" in b:
                x0 = pf.x_at(t0)
                x1 = float(b["walk_to"])
                gait = b.get("gait", "walk")
                P = pf.pp.P
                speed = (P["leg"] * 0.85 / 1.05 if gait == "walk" else P["leg"] * 1.25 / 0.62) * self.cscale(who)
                t1 = t0 + abs(x1 - x0) / speed
                pf.moves.append((t0, t1, x0, x1, gait))
                shot = {"type": "track"}
                t1 += 0.2
            elif b.get("sit"):
                seat_h = pf.pp.P["foot_h"] + pf.pp.P["shin"] + pf.pp.P["thigh"] * 0.34
                x = pf.x_at(t0)
                sc_ = self.cscale(who)
                if not b.get("prop", True) and b.get("side", b.get("facing")):   # a real seat under a side sitter
                    self.props.append({"type": "side_seat", "behind": who, "h": seat_h})
                if b.get("prop", True) and not (self.spec.get("chairs") and os.environ.get("TVTOON_FURNITURE", "1") != "0"):
                    # a mora; inside a vehicle the bench is the seat (a part that names a chair: furniture.py's chair)
                    self.props.append({"type": "mora", "x": x, "h": seat_h * sc_, "w": pf.pp.P["hip"] * 2.6 * sc_, "t0": 0.0,
                                       "t1": 1e9, "behind": who})
                already = b.get("already")                     # sitting from the start (no sitting-down move)
                t1 = t0 + (0.0 if already else 1.0)
                side = b.get("side", b.get("facing"))                # sitting in profile (benches, seats facing each other)
                side = (-1.0 if side == "left" else 1.0 if side == "right" else 0.0) if side else None   # True: toward the partner
                pf.sits.append([t0 - 1.0 if already else t0 + 0.9, 1e9, seat_h, side])
                shot = {"type": "full"}
            elif b.get("transform") and getattr(pf, "forms", None):   # the disguise falls: the ghost shows itself
                t1 = t0 + float(b.get("sec", 1.8))
                pf.transform = (t0, t1)
                self.transforms.append((t0, t1, who))
                for o in self.order:                           # everyone else is struck with fear
                    if o != who:
                        self.perf[o].emotions.append((t0 + 1.1, t0 + 3.6, "scared"))
                if self.world is not None and hasattr(self.world, "flicker"):
                    self.world.flicker.append([t0 + 0.25, t0 + 1.05])          # the carriage lights fail
                if self.world is not None and hasattr(self.world, "lamp_off"):
                    self.world.lamp_off = min(self.world.lamp_off, t0 + 0.6)    # the lantern goes out
                shot = {"type": "close", "move": "push"}
                auto.append((t0 + 1.25, t0 + 2.6, {"type": "wide", "who": who}))   # then: the whole horror
            elif "act" in b:                                   # a body action from the story (jump, dance, nod, bow...)
                t1 = t0 + float(b.get("sec", {"jump": 0.65, "dance": 2.9, "nod": 0.9, "shake": 0.9, "bow": 1.4,
                                               "fall": 1.6, "takeoff": 1.8, "land": 1.6, "cruise": 3.5}.get(b["act"], 1.0)))
                pf.acts.append((t0, t1, b["act"]))
                shot = {"type": "full" if b["act"] in ("jump", "dance", "fall", "bow") else
                        "wide" if b["act"] in ("takeoff", "land", "cruise") else "medium"}
            elif "turn_away" in b:                             # turns his back on the others for a while
                t1 = t0 + float(b["turn_away"])
                pf.backs.append((t0, t1))
                shot = {"type": "medium"}
            elif "turn_around" in b:                           # (14 Dec 2026) the whole body turns round to look behind
                t1 = t0 + float(b["turn_around"])
                pf.turnarounds.append((t0, t1))
                shot = {"type": "medium"}
            elif "arrive" in b:                                # (15 Dec 2026) comes walking from the distance
                t1 = t0 + float(b["arrive"])
                pf.arrives.append((t0, t1))
                if t0 > 0.05:
                    pf.hidden.append([0.0, t0])
                shot = {"type": "wide", "who": b["who"]}
            elif "recede" in b:                                # (14 Dec 2026) walks away into the distance
                t1 = t0 + float(b["recede"])
                pf.recedes.append((t0, t1))
                pf.hidden.append([t1, 1e9])
                shot = {"type": "wide", "who": b["who"]}
            elif "look_back" in b:                             # turn and look back over the shoulder
                t1 = t0 + float(b["look_back"])
                pf.lookbacks.append((t0, t1))
                shot = {"type": "medium"}
            elif b.get("stand"):
                for s_ in pf.sits:
                    if s_[1] > 1e8:
                        s_[1] = t0
                t1 = t0 + 1.0
                shot = {"type": "full"}
            elif "ix" in b:                                    # (15 Dec 2026) a touch from the story (interact.py)
                t1 = t0 + float(b.get("sec", 2.0))
                self._ix_beats.append(dict(b["ix"], t=round(t0, 3)))
                shot = {"type": "full" if b["ix"].get("kind") in ("push", "hug", "give", "pickup", "kneel") else "medium"}
            elif "gesture" in b:
                t1 = t0 + float(b.get("sec", 2.0))
                pf.gestures.append((t0, t1, b["gesture"], b.get("side"), None))
                shot = {"type": "medium"}
            elif "emotion" in b:
                t1 = t0 + float(b.get("sec", 1.5))
                pf.emotions.append((t0, t1, b["emotion"]))
                shot = {"type": "close" if b["emotion"] in self.STRONG else "medium"}
            elif "face" in b:
                t1 = t0 + float(b.get("sec", 1.5))
                pf.facing.append((t0, float(b["face"])))
            else:
                t1 = t0
            if b.get("life"):                                  # the place's own people never take the camera
                shot = None
                b = dict(b, shot=None)
            if b.get("shot"):                                  # manual override
                shot = b["shot"] if isinstance(b["shot"], dict) else {"type": b["shot"]}
            if shot and not (b.get("with_prev") and not b.get("shot")):
                shot = dict(shot)
                shot.setdefault("who", who)
                auto.append((t0, t1, shot))
            prev = (t0, t1)
            if b.get("background"):                            # runs under the following beats (a drive during the talk)
                if b.get("sec") == "end" and "drive_to" in b:
                    to_end.append(b["vehicle"])
                continue
            t = max(t, t1)
        try:                                                   # (owner, 18 Dec 2026) every entry follows the story
            self._logical_entries()                            # and the place: through the room's door (logic R12)
        except Exception:
            pass
        for vid in to_end:                                     # the drive lasts the whole scene
            v = self.vehicles[vid]
            t0_, _t1, xa, xb = v.moves[-1]
            v.moves[-1] = (t0_, max(t, t0_ + 2.0) + 1.0, xa, xb)
        auto.sort(key=lambda r: r[0])
        auto = self._shot_style(auto)
        auto = self._vary_shots(auto)
        if self.spec.get("new_place") and auto and not any(sh.get("type") == "establish" for _a, _b, sh in auto[:1]) \
                and self._drone_ok() and self.W >= self.H and t > 9.0:
            # (owner, 15 Dec 2026 10:10) a new outdoor place opens with the drone shot (the first 4 s); the story's
            # own first shot follows from there
            first_ = [r for r in auto if r[0] < 4.0]
            rest_ = [r for r in auto if r[0] >= 4.0]
            if first_ and not any(r[0] == 4.0 for r in rest_):
                last_ = first_[-1]
                rest_.insert(0, (4.0, max(4.5, last_[1]), dict(last_[2])))
            auto = [(0.0, 4.0, {"type": "establish", "drone": True})] + rest_
        safe = bool(self.spec.get("safe"))                     # (30 Nov 2026) the inspector's second try
        body_ix = [(float(b_.get("t", 0)), float(b_.get("t", 0)) + 3.0) for b_ in self._ix_beats
                   if b_.get("kind") in ("push", "hug", "kneel", "pickup", "give", "put", "drink", "use")]
        for t0, t1, sh in auto:
            sh.update(t0=t0, t1=t1)
            if body_ix and sh.get("type") in ("close", "ecu", "medium", "reaction", "ots") and \
                    any(a_ - 0.3 < t1 and t0 < b_ for a_, b_ in body_ix):
                sh["type"] = "full"                            # (15 Dec 2026) a touch is seen with the whole body
                sh.pop("move", None)
            if safe and sh.get("type") in ("close", "ecu", "ots", "reaction"):
                # (19 Dec 2026, owner: "voice bolche but character kotha bolche na") the safe redraw keeps the speaker
                # big enough to SEE him talk: a medium on the speaker (it used to be a wide shot, mouths too small)
                sh["type"] = "medium"
                sh.pop("move", None)
            self.shots.append(sh)
        if safe:                                               # no hand near the face, only the story's own acts
            for pf in self.perf.values():
                pf.gestures[:] = [g for g in pf.gestures if g[2] not in self.FACE_GESTURES]
        if not safe and self.spec.get("idle_acting", os.environ.get("TVTOON_IDLE_ACT") != "0"):
            self._idle_acting(t + 0.6)
        return t + 0.6

    # -------------------------------------------------------------- the acting between the story's own beats
    IDLE_MOODS = {  # look -> the small acts a character does by itself while no one asks it to do anything
        "horror": ["look_back", "think", "glance", "arms_crossed", "nod", "glance", "look_back", "glance"]
        if REF_STYLE else ["look_back", "think", "glance", "arms_crossed", "nod", "step", "hold_breath", "look_back", "glance"],
        "film": ["think", "glance", "arms_crossed", "nod", "look_back", "hips"]
        if REF_STYLE else ["think", "glance", "arms_crossed", "nod", "step", "look_back", "hips"],
        "kids": ["nod", "glance", "hips", "think", "arms_crossed"]
        if REF_STYLE else ["nod", "glance", "hips", "think", "step", "arms_crossed", "bounce"],
        # ((owner, 14 Dec 2026: "jokhon hete jabe tokhoni hete jabe") nobody takes a step or bounces unless the story
        # says so; no frightened flinch out of nowhere)
    }
    # (owner 30 Nov 2026: "the characters keep putting a hand to the mouth - they must do STRICTLY what the story
    # says") by default the self-made acts are only the small natural ones of a living person - a glance, a nod,
    # a look round - never an arm gesture or a step the story did not ask for. TVTOON_IDLE_GESTURES=1 = the old menu.
    IDLE_QUIET = {"horror": ["glance", "nod", "look_back", "glance", "hold_breath"],
                  "film": ["glance", "nod", "glance", "look_back"],
                  "kids": ["nod", "glance", "glance", "nod"]}

    FACE_GESTURES = ("think", "cover_mouth")              # a hand at the chin / over the mouth

    def _idle_acting(self, end):
        """(owner's audit, 24 Nov 2026: "characters stand in nearly identical static poses"). Wherever a character has
        nothing to do for more than ~3 s - most often under the narration - it acts by itself: looks round over its
        shoulder, glances at the other one, folds its arms, puts a hand to its chin, nods, shifts a step and back,
        holds its breath (a frightened flinch) in a horror story. Each character on its own clock; nothing during its
        own lines, walks, sitting-down or a ghost's change, and never on the place's passers-by."""
        import random as _r
        look = (os.environ.get("TVTOON_LOOK") or self.spec.get("look") or "film").lower()
        moods_ = self.IDLE_MOODS if os.environ.get("TVTOON_IDLE_GESTURES") == "1" else self.IDLE_QUIET
        menu = moods_.get("horror" if look in ("horror", "cinematic") else look, moods_["film"])
        for cid in self.order:
            pf = self.perf[cid]
            if getattr(pf, "extra", False) or cid in self.life:
                continue
            spec_c = CH.get(cid)
            if spec_c.get("animal"):
                continue
            busy = [(a, b) for a, b, *_ in pf.speech] + [(a, b) for a, b, *_ in pf.moves] + \
                   [(a, b) for a, b, *_ in pf.gestures] + [(a, b) for a, b, *_ in pf.acts] + list(pf.lookbacks) + \
                   [(a - 1.0, a + 1.0) for a, _b, *_ in getattr(pf, "sits", [])] + \
                   [(a, b) for a, b, w in self.transforms if w == cid] + \
                   [(a, a + 1.2) for a, b, *_ in getattr(pf, "rides", [])]
            busy = sorted((max(0.0, a), min(end, b)) for a, b in busy if b > 0)
            rng = _r.Random(hash(cid) % 9973 + int(end))
            free, t0 = [], 0.6
            cine = os.environ.get("TVTOON_CINE_TALK", "1") != "0"   # (owner, 15 Dec 2026: "Nora chora ei rokom
            gap_ = 6.5 if cine else 3.0                             # noi") a person stands still; only a rare look
            for a, b in busy + [(end, end)]:
                if a - t0 > gap_:
                    free.append((t0, a))
                t0 = max(t0, b)
            ghost = spec_c.get("ghost") is not None and not any(c.get("id") == cid and c.get("disguise") for c in self.spec["cast"])
            sitting_at = lambda tt: pf.sit_amount(tt)[0] > 0.2 or any(r_[0] <= tt < r_[1] for r_ in getattr(pf, "rides", []))
            for a, b in free:
                t = a + (rng.uniform(2.5, 4.0) if cine else rng.uniform(0.8, 1.8))
                last = None
                while t + 1.6 < b - 0.4:
                    kind = rng.choice(menu)
                    if kind == last:
                        continue
                    last = kind
                    if ghost and kind in ("step", "nod", "hold_breath", "arms_crossed"):
                        kind = "glance"
                    if kind == "step" and sitting_at(t):
                        kind = "think"
                    sec = rng.uniform(1.8, 2.8)
                    if kind == "look_back":
                        pf.lookbacks.append((t, t + 1.6))
                        sec = 1.6
                    elif kind == "glance":          # turns the head to the other side and back (a wary look)
                        side = rng.choice((-1.0, 1.0))
                        pf.looks.append((t, t + 1.5, pf.x_at(t) + side * 900.0))
                        sec = 1.5
                    elif kind == "nod":
                        pf.acts.append((t, t + 0.9, "nod"))
                        sec = 0.9
                    elif kind == "step" and not ghost:   # shifts its weight: a small step aside, and back later
                        x = pf.x_at(t)
                        d = rng.choice((-1.0, 1.0)) * rng.uniform(60, 110)
                        sp_ = pf.pp.P["leg"] * 0.85 / 1.05 * self.cscale(cid)
                        dt_ = abs(d) / sp_
                        if t + 2 * dt_ + 2.0 < b - 0.4:
                            pf.moves.append((t, t + dt_, x, x + d, "walk"))
                            pf.moves.append((t + dt_ + 1.6, t + 2 * dt_ + 1.6, x + d, x, "walk"))
                            pf.moves.sort(key=lambda m: m[0])
                            sec = 2 * dt_ + 1.6
                        else:
                            continue
                    elif kind == "hold_breath":       # a frightened flinch: the scared face for a moment
                        if any(l_["t0"] - 0.3 < t + 1.6 and t < l_["t1"] + 0.3 for l_ in self.lines
                               if not l_.get("narrator")):
                            continue                     # (not while someone speaks: an open mouth reads as talking)
                        pf.emotions.append((t, t + 1.6, "scared"))
                        sec = 1.6
                    elif kind == "bounce":
                        pf.emotions.append((t, t + 1.8, "happy"))
                    else:                                # think (hand to chin), arms_crossed, hips
                        pf.gestures.append((t, t + sec, kind, None, None))
                    self.log.append(f"idle {cid} {kind} {t:.1f}")
                    t += sec + (rng.uniform(6.0, 10.0) if cine else
                                rng.uniform(1.0, 2.4) if moods_ is self.IDLE_MOODS else rng.uniform(2.5, 4.5))

    # -------------------------------------------------------------- queries used by the performances
    def x_of(self, cid, t):
        return self.perf[cid].x_at(t) if cid in self.perf else None

    def current_speaker(self, t):
        for ln in self.lines:
            if ln["t0"] <= t < ln["t1"] and not ln.get("narrator"):
                return ln["who"]
        return None

    def dialogue_partner(self, cid, t):
        """Return the character id that `cid` is speaking to or listening to at time `t`, or None."""
        for ln in self.lines:
            if ln["t0"] - 0.15 <= t < ln["t1"] + 0.35 and not ln.get("narrator"):
                if ln["who"] == cid and ln.get("to") in self.perf:
                    return ln["to"]
                if ln.get("to") == cid and ln["who"] in self.perf:
                    return ln["who"]
                if ln["who"] in self.perf and ln["who"] != cid:
                    return ln["who"]
        return None

    # -------------------------------------------------------------- vehicles and riders
    def vehicle_seat_x(self, vid, k, t, cid=None):
        v = self.vehicles[vid]
        dx, _h = v.seat(k)
        return v.x_at(t) + dx * v.direction(t) * self.vscale(vid)

    def vscale(self, vid):
        return SCALE * (1.0 - 0.22 * self.vehicles[vid].z)

    def vgy(self, vid):
        return BG.GROUND - 95.0 * self.vehicles[vid].z

    def riding(self, cid, t):
        for r_ in self.perf[cid].rides:
            if r_[0] <= t < r_[1]:
                return r_
        return None

    def _draw_vehicle(self, ctx, vid, t, matrix=None, gy=None, scale=None, part="all"):
        v = self.vehicles[vid]
        night = 0.0
        if self.world is not None:
            from tvtoon import world as WD
            night = max(0.0, min(1.0, (0.25 - WD.tod_palette(self.world.hour(t))[3]) / 0.5))
        elif self.look() == "horror":
            night = self._night(t)
        ctx.save()
        if matrix is not None:
            ctx.set_matrix(matrix)
        v.driven = any(r_[2] == vid and int(r_[3]) == 0 and r_[0] <= t < r_[1]
                       for c_ in self.perf for r_ in (getattr(self.perf[c_], "rides", None) or []))
        dim = 0.5 * night if os.getenv("TVTOON_VEHICLE_NIGHT", "1") != "0" else 0.0
        if dim > 0.02:                                 # (15 Dec 2026) at night a vehicle's paint is in the dark too
            ctx.push_group()
        v.draw(ctx, v.x_at(t), self.vgy(vid) if gy is None else gy, self.vscale(vid) if scale is None else scale, t, night,
               part=part)
        if dim > 0.02:
            pat_ = ctx.pop_group()
            ctx.set_source(pat_)
            ctx.paint()
            ctx.set_source_rgba(0.04, 0.06, 0.13, dim)
            ctx.mask(pat_)
        ctx.restore()

    def _draw_track_vehicles(self, ctx, W, H, cam, t, m, y):
        for vid, v in self.vehicles.items():
            if v.lane == "tracks":                        # the train fits under the platform shed (~420 px tall)
                self._draw_vehicle(ctx, vid, t, matrix=m, gy=y, scale=410.0 / v.height())

    # -------------------------------------------------------------- depth
    def cscale(self, cid):
        return SCALE * (1.0 - 0.22 * self.depth.get(cid, 0.0))

    def gy(self, cid):
        return BG.GROUND - 95.0 * self.depth.get(cid, 0.0)

    def gy_eff(self, cid, t=None):
        """the ground line the camera frames by: for a seated rider / sitter the body sits higher or lower than a
        standing one, so the 'ground' is moved so that the head is framed where it really is"""
        up = self.perch_lift(cid, t)                       # (14 Dec 2026) a bird up on its branch is framed there
        try:                                               # (18 Dec 2026) a floating ghost is framed where its head
            g_ = (self.puppets[cid].spec.get("ghost") or {})   # really is (the close-up cut off its burning eyes)
            if g_.get("float"):
                up += float(g_["float"]) * 1.4 * self.puppets[cid].P["H"] * self.cscale(cid)
        except Exception:
            pass
        if t is not None and os.getenv("TVTOON_WINDOW_FRAME", "1") != "0":
            wl = self._window_lift(cid, t)             # (20 Dec 2026) a passenger seen in a bus / tram / car window:
            if wl is not None:                         # framed where he is drawn (the camera showed the bus's side)
                return self.gy(cid) - wl - up
        hh = getattr(self.perf[cid], "hip_h", None)
        if hh is None:
            return self.gy(cid) - getattr(self.perf[cid], "air_base", 0.0) - up   # (hovering in the sky: frame him there)
        return self.gy(cid) - (hh - self.puppets[cid].P["leg"] * self.cscale(cid)) - up

    def _window_lift(self, cid, t):
        """how far up a passenger in a closed vehicle's window is drawn (the same lift as the window drawing)"""
        try:
            rd = self.riding(cid, t)
            if not rd or rd[2] not in self.vehicles or cid in getattr(self, "lean_out", ()):
                return None
            v = self.vehicles[rd[2]]
            if v.kind not in ("bus", "tram", "car"):
                return None
            rects = v.window_rects(v.x_at(t), self.vgy(rd[2]), self.vscale(rd[2]), t)
            wy, wh = min(r_[1] for r_ in rects), rects[0][3]
            P_ = self.puppets[cid].P
            sit_h = (P_["foot_h"] + P_["shin"] + P_["thigh"] * 0.34 + P_["pelvis_up"] + P_["torso"] + P_["neck"]
                     + P_["head_h"] * 1.05) * self.cscale(cid)
            lift = self.gy(cid) - (wy + 0.12 * wh) - sit_h
            return lift + (sit_h - P_["H"] * self.cscale(cid))   # the 'ground' that puts his head where it is drawn
        except Exception:
            return None

    def perch_lift(self, cid, t):
        if t is None or not getattr(self.perf[cid], "perch_ev", None):
            return 0.0
        from tvtoon import perch as _PC
        return _PC.lift(self.perf[cid], t)

    def reach(self, cid, t=None):
        """how high above the ground the character reaches now (a bird on its branch reaches higher)"""
        return self.height(cid) + self.perch_lift(cid, t)

    def height(self, cid):
        return self.puppets[cid].P["H"] * self.cscale(cid)

    # -------------------------------------------------------------- camera (v2)
    def _smooth_x(self, cid, t, lag=0.35):
        """a tracking camera trails the subject a little and never jerks (average of the recent path)"""
        n = 7
        return sum(self.perf[cid].x_at(t - lag * k / (n - 1)) for k in range(n)) / n

    def framing(self, shot, t):
        """(cx, cy, zoom) for a shot type at time t. Composition: the subject's eyes on the upper third, looking
        room in front of the face, feet on the ground line for full shots."""
        portrait = self.H > self.W
        typ = shot.get("type", "wide")
        if shot.get("who") in self.vehicles:                   # following a vehicle
            vid = shot["who"]
            v = self.vehicles[vid]
            vx = sum(v.x_at(t - 0.35 * k / 6) for k in range(7)) / 7
            vx += 0.18 * self.W / max(0.3, self.H / 1080.0) * max(-1.0, min(1.0, v.speed(t) / 600.0)) * 0.5
            hv = max(v.height() * self.vscale(vid), max(self.height(c) for c in self.order) if self.order else 0)
            z = self.H / (hv * 1.7) if not portrait else self.W / 900.0
            if v.lane == "tracks" and self.world is not None:
                z = self.H / 1080.0 * 1.05
            return vx, self.vgy(vid) - (0.30 if portrait else 0.40) * self.H / z, z
        if not self.order:
            return CX0_DEFAULT, BG.GROUND - 0.4 * self.H, self.H / 1080.0
        who = shot.get("who") if shot.get("who") in self.perf else (self.current_speaker(t) or self.order[0])
        to = shot.get("to") if shot.get("to") in self.perf else None
        sx = self.perf[who].x_at(t)
        if self.perch_lift(who, t) > 0:                       # (a bird up on its branch)
            sx = getattr(self.perf[who], "perch_x", sx)
        h, gy = self.height(who), self.gy_eff(who, t)
        look = 0.0
        if to:
            look = 1.0 if self.perf[to].x_at(t) > sx else -1.0
        u = (t - shot.get("t0", 0.0)) / max(0.5, shot.get("t1", t + 1) - shot.get("t0", 0.0))
        u = max(0.0, min(1.0, u))
        if typ in ("establish", "wide"):
            # (14 Dec 2026) someone driving away in a car is not kept in the picture by zooming out without end
            here = [c for c in self.order if not ((self.riding(c, t) or [0, 0, None])[2] in self.vehicles
                                                  and abs(self.vehicles[self.riding(c, t)[2]].speed(t)) > 30)] or self.order
            xs = [self.perf[c].x_at(t) for c in here]
            lo, hi = min(xs) - 330, max(xs) + 330
            tall = max(self.reach(c, t) for c in here)
            z = min(self.H * 0.62 / tall, self.W / max(1.0, hi - lo))
            z = max(z, 0.55 * self.H / 1080.0)
            cx = (lo + hi) / 2
            if typ == "establish":                           # the village first: a slow pan onto the people
                z *= 0.82
                cx = cx - 520 * (1 - G.ease(u))
            if portrait:
                z = self.W / 1000.0 if len(xs) > 2 else self.W / 800.0
                cy = BG.GROUND - 0.30 * self.H / z
            else:
                cy = BG.GROUND - 0.40 * self.H / z
            if shot.get("move") == "pull":
                z *= 1.06 - 0.06 * G.ease(u)
            if typ == "establish" and not portrait and self._drone_ok():
                # (owner, 15 Dec 2026 10:10: "drone shot ei gulo keno nei?") a new outdoor place opens like a drone
                # shot: high and wide over the whole painted place, then gliding down and forward onto the people
                dk = G.ease(min(1.0, max(0.0, (t - shot.get("t0", 0.0)) / 5.0)))
                if self.bg_surface is None:                # our drawn world: from high over the whole place
                    z0 = max(self.W / 4600.0, self.H / 1150.0, z * 0.5)
                    cy0 = 540.0
                    z = math.exp(math.log(z0) + (math.log(z) - math.log(z0)) * dk)
                    return cx - 420 * (1 - dk), cy0 + (cy - cy0) * dk, z
                pw_ = BG.WORLD_W + 1400.0
                z_lo = max(self.W / pw_ * 1.01, self.H / max(1.0, self._bg_h) * 1.01)
                z0 = max(z_lo, z * 0.62)
                cy0 = self._bg_y0 + 0.5 * self.H / z0
                z = math.exp(math.log(z0) + (math.log(z) - math.log(z0)) * dk)
                cy = cy0 + (cy - cy0) * dk
                cx = cx - 380 * (1 - dk)
            return cx, cy, z
        if typ == "scenery" and self.order:
            # (19 Dec 2026) the place itself: a wide view beside the people, gliding slowly across the room's things /
            # the building / the trees (the narration describes the place - show it)
            xs = [self.perf[c].x_at(t) for c in self.order]
            tall = max(self.reach(c, t) for c in self.order)
            z = max(0.55 * self.H / 1080.0, min(self.H * 0.66 / tall, self.W / 1500.0)) * 1.3
            side = float(shot.get("side", 1))
            cx = (min(xs) + max(xs)) / 2 + side * (0.62 * self.W / z) - side * 220 * G.ease(u)
            if shot.get("at_x") is not None:               # a thing the narration names: the camera on it, whole
                if shot.get("at_h"):
                    h_ = float(shot["at_h"])
                    z = self.H / max(260.0, h_ * 2.6) * (1.0 + 0.06 * G.ease(u))
                    cx = float(shot["at_x"]) + 150 + 30 * (G.ease(u) - 0.5)
                    return cx, float(shot["at_y"]) - h_ * 0.55, z
                z = self.H / 1050.0 * (1.0 + 0.06 * G.ease(u))
                cx = float(shot["at_x"]) + 150 + 60 * (G.ease(u) - 0.5)
                return cx, 520.0, z
            if self.world is not None:
                cx = max(-700 + 0.5 * self.W / z, min(4100 - 0.5 * self.W / z, cx))
            cy = BG.GROUND - (0.30 if portrait else 0.42) * self.H / z
            return cx, cy, z
        if typ == "track":
            cx = self._smooth_x(who, t)
            # room to walk into, from the walker's recent speed (continuous: no jump when he stops)
            v_ = (self.perf[who].x_at(t) - self.perf[who].x_at(t - 0.6)) / 130.0
            cx += 160 * max(-1.0, min(1.0, v_)) * self.cscale(who) / SCALE
            # frame for a taller character near him too - with a soft fall-off, so the zoom never jumps
            hh_ = h
            for c in self.order:
                d_ = abs(self.perf[c].x_at(t) - sx)
                w_ = max(0.0, min(1.0, (900.0 - d_) / 400.0))
                hh_ = max(hh_, h + (self.height(c) - h) * w_)
            z = self.H / (hh_ * 1.6) if not portrait else self.W / 760.0
            return cx, gy - (0.30 if portrait else 0.40) * self.H / z, z
        if portrait and typ in ("two", "ots", "medium") and os.getenv("TVTOON_PORTRAIT_TALK", "1") != "0" \
                and not self.puppets[who].spec.get("animal"):
            # (owner, 16 Dec 2026 08:50 on a 9:16 Reel: "jokhon je conversation korche ... takey toh dekhate hobe.
            # Camera shoot tao position onujayi") a tall picture cannot hold two people standing apart at a readable
            # size: the one who speaks is filmed from the chest up, big, and the one he speaks to is seen over the
            # shoulder at the frame's edge when they stand near, or in the reverse shot of his own line
            if typ == "two" and to:
                ox = self.perf[to].x_at(t)
                tall = max(self.reach(who, t), self.reach(to, t))
                z2 = self.H / (tall * 1.05)                    # both from the knees up, when they fit
                if abs(sx - ox) + 0.42 * tall < self.W / z2:
                    return (sx + ox) / 2, min(gy, self.gy_eff(to, t)) - tall * 0.52, z2
            z = self.H / (h * 0.78)
            vw = self.W / z
            cx = sx
            if to:
                ox = self.perf[to].x_at(t)
                if abs(ox - sx) < 0.85 * vw:                    # near: the listener's shoulder at the edge
                    cx = sx + max(-0.30 * vw, min(0.30 * vw, (ox - sx) * 0.5))
                else:                                           # far: the speaker, a little room toward him
                    cx = sx + (0.10 if ox > sx else -0.10) * vw
            return cx, gy - h * 0.66, z
        if typ == "ots" and to and os.getenv("TVTOON_FRAME_FIX", "1") != "0":
            # (14 Dec 2026, owner: "pic ketey jachhe") over the shoulder of someone much taller / shorter (a child,
            # an animal, a bird on its branch) showed a body with its head cut off by the top of the picture
            r_ = self.reach(who, t) / max(1.0, self.reach(to, t))
            if not 0.85 <= r_ <= 1.18 or self.puppets[who].spec.get("animal") or self.puppets[to].spec.get("animal"):
                return self.framing(dict(shot, type="two"), t)
        if typ in ("two", "ots") and to:
            ox = self.perf[to].x_at(t)
            tall = max(self.reach(who, t), self.reach(to, t))
            if typ == "two":
                cx = (sx + ox) / 2
                span = abs(sx - ox) + 520
                if os.getenv("TVTOON_CONV_WIDE", "1") != "0" and not portrait:
                    # (30 Nov 2026) the others of the same conversation standing near stay in the frame too
                    talk_ = {l_.get("who") for l_ in self.lines} | {l_.get("to") for l_ in self.lines}
                    xs_ = [sx, ox] + [self.perf[c].x_at(t) for c in self.order if c in talk_ and c not in (who, to)
                                      and min(abs(self.perf[c].x_at(t) - sx), abs(self.perf[c].x_at(t) - ox)) < 760]
                    cx = (min(xs_) + max(xs_)) / 2
                    span = max(xs_) - min(xs_) + 520
                    tall = max([tall] + [self.reach(c, t) for c in self.order if c in talk_])
                z = min(self.W / span, self.H / (tall * 1.55)) if not portrait else self.W / (span * 0.75)
                return cx, min(self.gy_eff(who, t), self.gy_eff(to, t)) - (0.30 if portrait else 0.40) * self.H / z, z
            # over the shoulder: the listener's shoulder fills one edge (foreground), the speaker sits on the
            # opposite third, framed from the waist up
            z = self.H / (tall * 0.95) if not portrait else self.W / 650.0
            vw = self.W / z
            cx = sx - look * vw * 0.12 + (ox - sx) * 0.15
            cy = gy - h * 0.66
            if os.getenv("TVTOON_CLEAR_EDGES") != "0" and not portrait:
                # owner 29 Nov: a thin slice of the listener at the edge looked careless (our people stand at one
                # depth, so it never read as a shoulder): the listener now stands clearly at the edge third, mostly
                # in the frame, and the speaker on the other side; if they stand too far apart -> a medium shot
                sgn = 1.0 if ox >= sx else -1.0
                cx = ox - sgn * vw * 0.27
                if abs(sx - cx) > vw * 0.42:
                    return self.framing(dict(shot, type="medium"), t)
                cy = min(gy, self.gy_eff(to, t)) - tall * 0.60
            return cx, cy, z
        if typ == "full" and not self.puppets[who].spec.get("animal"):
            z = self.H * 0.66 / h if not portrait else self.W / 760.0
            return sx + look * 60, gy - (0.30 if portrait else 0.42) * self.H / z, z
        if typ in ("ecu", "close", "reaction", "medium", "full", "two", "ots") and self.puppets[who].spec.get("animal"):
            # ((14 Dec 2026) a 'full' / a two-shot with nobody to pair it with framed a bird as big as a person)
            # an animal: its head is not on top of a body like a person's - frame the whole animal, close
            z = self.H / (h * (1.45 if typ == "medium" else 1.2)) if not portrait else self.W / max(300.0, h * 1.3)
            if shot.get("move") == "push":
                z *= 1.0 + 0.06 * G.ease(u)
            z = min(z, self.H / max(520.0, h * 2.2))
            cy = gy - h * 0.52
            if os.getenv("TVTOON_FRAME_FIX", "1") != "0" and not portrait:
                # (14 Dec 2026) nobody beside the animal is shown as a headless body at the edge
                vw = self.W / z
                cx = sx + look * 40
                cx += self._edge_shift(shot, look * 40, vw, who, t, top=cy - self.H / z / 2)
                bl_ = self._edge_blocker_of(shot, vw, who)
                if bl_ and not shot.get("_from_edge"):
                    return self.framing(dict(shot, type="two", to=bl_, _from_edge=True), t)
                return cx, cy, z
            return sx + look * 40, cy, z
        if typ == "ecu":                                      # extreme close-up: the eyes
            hh = self.puppets[who].P["head_h"] * self.cscale(who)
            z = self.H / (hh * 1.2)
            return sx, gy - h + hh * 0.42, z
        if typ in ("close", "reaction"):                      # head and shoulders, looking room in front
            hh = self.puppets[who].P["head_h"] * self.cscale(who)
            z = self.H / (hh * 2.75) if not portrait else self.W / (hh * 2.4)
            vw = self.W / z
            cy = gy - h + hh * 0.85                            # (room above a turban / crown)
            ff_ = os.getenv("TVTOON_FRAME_FIX", "1") != "0" and not portrait
            cx = sx + look * vw * 0.10 + self._edge_shift(shot, look * vw * 0.10, vw, who, t,
                                                           top=(cy - self.H / z / 2) if ff_ else None)
            bl_ = self._edge_blocker_of(shot, vw, who) if ff_ else None
            if bl_ and not shot.get("_from_edge"):        # (14 Dec 2026) a headless body beside him: a two-shot
                return self.framing(dict(shot, type="two", to=bl_, _from_edge=True), t)
            if shot.get("move") == "push":
                z *= 1.0 + 0.07 * G.ease(u)
            return cx, cy, z
        # medium: from the knees / waist up - with room above the head (a turban / crown was cut by the frame top)
        ref_ = REF_STYLE and not portrait
        # (owner, 14 Dec 2026, his reference cartoon "ভূত বন্ধু": every talk is shown from the hips up, the person
        # big in the picture - head near the top, the frame's bottom at the hips; TVTOON_REF_STYLE=0 = knees up)
        z = (self.H / (h * 0.62) if ref_ else self.H / (h * 0.90)) if not portrait else self.W / 620.0
        mcy = gy - h * (0.75 if ref_ else 0.65)
        if ref_ and os.getenv("TVTOON_FLAT_TV", "1") != "0" and not self.puppets[who].spec.get("animal"):
            # (the SSOFTOONS-style reference: the talking person CHEST-UP - the head about a third of the picture)
            z, mcy = self.H / (h * 0.50), gy - h * 0.80
        vw = self.W / z
        ff_ = os.getenv("TVTOON_FRAME_FIX", "1") != "0" and not portrait
        cx_ = sx + look * vw * (0.08 if ref_ else 0.12) + self._edge_shift(shot, look * vw * (0.08 if ref_ else 0.12), vw, who, t,
                                                        top=(mcy - self.H / z / 2) if ff_ else None)
        bl_ = self._edge_blocker_of(shot, vw, who)
        if bl_ and not shot.get("_from_edge"):            # someone stands half in the frame: take both in a two-shot
            return self.framing(dict(shot, type="two", to=bl_, _from_edge=True), t)
        return cx_, mcy, z

    def _edge_shift(self, shot, off, vw, who, t, top=None):
        """the edge correction of a shot, measured ONCE at its first frame (so the camera never jumps inside it)"""
        t0 = shot.get("t0", t)
        key = (id(shot), round(vw, 1), who)
        up_ = [c for c in self.order if getattr(self.perf[c], "perch_ev", None)]
        if up_:                                        # (a bird going up / coming down changes what the frame holds)
            ph_ = tuple(int(self.perch_lift(c, t) > 0.5 * getattr(self.perf[c], "perch_h", 1.0)) for c in up_)
            key = key + ph_
            if ph_ != tuple(int(self.perch_lift(c, t0) > 0.5 * getattr(self.perf[c], "perch_h", 1.0)) for c in up_):
                t0 = t
        cache = self.__dict__.setdefault("_edge_cache", {})
        if key not in cache:
            x0 = self.perf[who].x_at(t0) + off
            self.__dict__["_edge_blocker"] = None
            cache[key] = self._clear_edges(x0, vw, who, t0, top=top) - x0
            cache[("blocker",) + key] = self.__dict__.get("_edge_blocker")
        self.__dict__.setdefault("_edge_last", {})[(id(shot), round(vw, 1), who)] = ("blocker",) + key
        return cache[key]

    def _edge_blocker_of(self, shot, vw, who):
        return self.__dict__.get("_edge_cache", {}).get(self.__dict__.get("_edge_last", {}).get((id(shot), round(vw, 1), who)) or
                                                        ("blocker", id(shot), round(vw, 1), who))

    def _clear_edges(self, cx, vw, who, t, top=None):
        """no one is sliced in half by the edge of a single shot (owner 29 Nov: it looked careless): a person
        standing ACROSS the frame edge is either taken fully out of the frame or fully into it - whichever needs the
        smaller camera move - while the subject stays inside the middle 70 %"""
        if os.getenv("TVTOON_CLEAR_EDGES") == "0":
            return cx
        sx = self.perf[who].x_at(t)
        if self.perch_lift(who, t) > 0:
            sx = getattr(self.perf[who], "perch_x", sx)
        for _ in range(2):
            moved = False
            for c in self.order:
                if c == who:
                    continue
                ox = self.perf[c].x_at(t)
                half = 0.30 * self.height(c)                   # (half a person's width, arms and turban included)
                if os.getenv("TVTOON_EDGE_ARMS", "1") != "0" and any(
                        g_[0] <= t < g_[1] and g_[2] not in ("rest", "hand_chest", "namaste", "clap", "think",
                                                              "cover_mouth", "arms_crossed", "scared")
                        for g_ in getattr(self.perf[c], "gestures", [])):
                    # (19 Dec 2026, the 1 PM cartoon: a hand held out reached into the shot from a person just
                    # outside the right edge - an arm with no body) an arm out to the side reaches ~0.5 of the height
                    half = 0.52 * self.height(c)
                up_ = self.perch_lift(c, t)
                if up_ > 0:
                    ox = getattr(self.perf[c], "perch_x", ox)
                    half = max(half, 0.9 * self.height(c))
                bot_ = top + vw * self.H / self.W if top is not None else None
                low_cut = (bot_ is not None and self.puppets[c].spec.get("animal") and
                           self.gy(c) - up_ > bot_ + 0.01 * vw and self.gy(c) - self.reach(c, t) < bot_ - 0.01 * vw)
                if top is not None and (low_cut or (self.gy(c) - self.reach(c, t) < top - 0.02 * vw and
                                                    self.gy(c) - up_ > top + 0.02 * vw)) and abs(ox - cx) < vw / 2 + half:
                    # (an animal / a bird with only its head over the bottom edge of a medium shot: out too)
                    # (14 Dec 2026, owner: "pic ketey jachhe") a taller person beside the subject showed as a body
                    # with no head (his head above the top of a close / medium shot): out of the frame, or a two-shot
                    sgn_ = 1.0 if ox >= cx else -1.0
                    d = -sgn_ * (vw / 2 + half + 8 - abs(ox - cx))
                    if abs((cx + d) - sx) <= vw * 0.38:
                        cx += d
                        moved = True
                    else:
                        self.__dict__["_edge_blocker"] = c
                    continue
                for edge, sgn in ((cx - vw / 2, -1), (cx + vw / 2, 1)):
                    inside = (edge - ox) * sgn                 # >0: how far the person's centre is inside the frame
                    if -half < inside < half * 1.6:            # cut by this edge
                        out_ = inside + half + 8               # move the frame away so he is fully out
                        in_ = half * 1.6 - inside + 8          # or toward him so he is fully in
                        talker = c in {l_.get("who") for l_ in self.lines} or c in {l_.get("to") for l_ in self.lines}
                        opts = (in_ * sgn,) if talker else (out_ * -sgn, in_ * sgn)   # (a talker is never pushed out)
                        for d in sorted(opts, key=abs):
                            if abs((cx + d) - sx) <= vw * 0.35:
                                cx += d
                                moved = True
                                break
                        else:
                            self.__dict__["_edge_blocker"] = c     # cannot be cleared: frame the two together
            if not moved:
                break
        return cx

    def shot_at(self, t):
        cur = None
        for s_ in self.shots:
            if s_["t0"] <= t:
                cur = s_
        return cur

    def camera(self, t):
        """(centre x, centre y, zoom) in world px. Hard cuts between shots, or an eased camera move when the shot
        asks for it ('trans': 'ease'); never a dissolve."""
        if getattr(self, "_cam_override", None) is not None:
            return self._cam_override(t)
        idx = None
        for i, s_ in enumerate(self.shots):
            if s_["t0"] <= t:
                idx = i
        if idx is None:
            cx, cy, z = self.framing({"type": "wide"}, t)
        else:
            shot = self.shots[idx]
            cx, cy, z = self.framing(shot, t)
            ed = shot.get("ease", 0.9)
            if shot.get("trans") == "ease" and idx > 0 and t - shot["t0"] < ed:
                p0 = self.framing(self.shots[idx - 1], shot["t0"])
                k = G.ease((t - shot["t0"]) / ed)
                cx, cy = p0[0] + (cx - p0[0]) * k, p0[1] + (cy - p0[1]) * k
                z = math.exp(math.log(p0[2]) + (math.log(z) - math.log(p0[2])) * k)
        look = self.look()
        if look != "flat" and idx is not None and not REF_STYLE:   # CINEMATIC: a camera operator's hand - a slow drift
            # ((owner's reference, 14 Dec 2026) a TV cartoon's camera is steady - the drift read as shaking)
            amp = (0.006 if look == "horror" else 0.0035) * self.W / z
            typ = self.shots[idx].get("type")
            if typ not in ("track",):
                k_ = 0.45 if typ in ("establish", "wide") else 1.0
                cx += k_ * amp * (math.sin(t * 0.61 + 1.3) + 0.45 * math.sin(t * 1.37))
                cy += k_ * amp * 0.6 * (math.sin(t * 0.47) + 0.4 * math.sin(t * 1.91 + 0.7))
        if self.world is not None and hasattr(self.world, "shake"):   # the camera rides with the carriage
            sx_, sy_ = self.world.shake(t)
            cx, cy = cx + sx_ / max(0.3, z) * 0.6, cy + sy_ / max(0.3, z) * 0.6
        vw, vh = self.W / z, self.H / z
        cx = min(max(cx, vw / 2 - 700), BG.WORLD_W + 700 - vw / 2)
        # a tall (portrait) view is higher than the world picture: the sky and the ground are extended with flat
        # colour, so the camera keeps the people in the lower-middle of the frame instead of at the very bottom
        cy = min(max(cy, vh / 2 - 400), BG.WORLD_H + 150 - vh / 2) if vh < BG.WORLD_H else min(cy, BG.WORLD_H + vh * 0.12 - vh / 2)
        if self.bg_surface is not None and getattr(self, "_bg_h", None) and os.getenv("TVTOON_FRAME_FIX", "1") != "0" \
                and self.W >= self.H:
            # (14 Dec 2026) a close shot low on the ground looked past the bottom of the painting: a dark band at the
            # bottom of the picture. The view stays inside the painting (top and bottom)
            b_ = self._bg_y0 + self._bg_h
            if vh < self._bg_h:
                cy = max(min(cy, b_ - vh / 2), self._bg_y0 + vh / 2)
        return cx, cy, z

    # -------------------------------------------------------------- render
    def _wcam(self, cam):
        """(16 Dec 2026) each story sees ANOTHER stretch of the drawn place: the world slides under the camera by its
        variant (the ground is level, so feet stay on it)"""
        v = int(getattr(self.world, "variant", 0) or 0) if self.world is not None else 0
        ang = int((self.spec.get("world") or {}).get("angle") or 0)
        if ang and self.spec.get("location") == "ghar" and os.getenv("TVTOON_ANGLES", "1") != "0":
            return (cam[0] + ((ang * 389) % 900) - 450, cam[1], cam[2])     # another stretch of the same room's walls
        if not v or os.getenv("TVTOON_VARIANTS") == "0" or self.spec.get("location") in ("ghar", "boat", "sky") or \
                str(self.spec.get("location", "")).endswith("_inside"):
            return cam
        return (cam[0] + ((v * 373) % 1500) - 750, cam[1], cam[2])

    def _est_cam(self, t):
        """the drone over the outside of the building: high and wide, gliding down toward its door"""
        k = G.ease(min(1.0, max(0.0, t / 4.2)))
        z0 = max(self.W / 4400.0, self.H / 1120.0)            # never past the top / bottom of the drawn world
        z1 = max(self.W / 2300.0, self.H / 900.0)
        z = math.exp(math.log(z0) + (math.log(z1) - math.log(z0)) * k)
        return 1250.0 + 350.0 * k, 540.0 + 120.0 * k, z

    def render_frame(self, t, bg=None, subtitles=None):
        est_ = getattr(self, "_est", None)
        if est_ is not None and t < self._est_dur:
            img_e = est_.render_frame(t)
            fade_ = (t - (self._est_dur - 0.5)) / 0.5
            if fade_ <= 0:
                return img_e
            img_i = self._render_frame(t, bg, subtitles)
            try:
                return (img_e.astype(np.float32) * (1 - fade_) + img_i.astype(np.float32) * fade_).astype(np.uint8)
            except Exception:
                return img_i
        return self._render_frame(t, bg, subtitles)

    def _render_frame(self, t, bg=None, subtitles=None):
        # Dynamic wind for natural spring-driven hair & cloth motion (boosted when riding or leaning out window)
        active_ride = any(self.riding(c, t) is not None for c in self.order)
        breeze = 0.25 * math.sin(t * 1.7) + 0.15 * math.cos(t * 2.9)
        self.wind = (1.65 if (active_ride or self.lean_out) else max(0.75, self._base_wind)) + breeze
        # (owner, 19 Dec 2026: "chul keno all time urbe? jokhon haoa debe tokhon urbe") the hair's single locks lift
        # ONLY in real wind: a ride / leaning out, or an outdoor scene whose story / weather names a breeze or more
        # (wind >= 0.55); a calm place or any room = hair at rest (it still follows the head's own swing)
        if os.environ.get("TVTOON_HAIR_WIND_ALWAYS") == "1":
            self.hair_wind = self.wind
        elif active_ride or self.lean_out:
            self.hair_wind = 1.4 + breeze
        elif self._base_wind >= 0.55 and not self._indoor():
            self.hair_wind = self._base_wind + breeze * min(1.0, self._base_wind)
        else:
            self.hair_wind = 0.0
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, self.W, self.H)
        ctx = cairo.Context(surf)
        try:                                                # the characters take the light of the scene's hour
            PP.SCENE_LIGHT = PP.light_for(self.world.hour(t) if self.world is not None else 12.0,
                                          self.look(), self.spec.get("location"))
        except Exception:
            PP.SCENE_LIGHT = None
        cam = self.camera(t)
        cx, cy, z = cam
        sky_fx = None
        if getattr(self, "sky", False):                        # (2 Dec 2026) the clouds stream past a flight
            from tvtoon import flight as FL
            if getattr(self, "_flightfx", None) is None:   # (16 Dec 2026: its own name - skyfx.py's lightning used
                self._flightfx = FL.SkyFX(horror=self.look() == "horror")   # self._skyfx too and broke flights)
            sky_fx = (FL, FL.stream_offset(list(self.perf.values()), t), FL.cruising(list(self.perf.values()), t))
            if self.world is not None and hasattr(self.world, "sky_off"):
                self.world.sky_off = sky_fx[1]
        m = cairo.Matrix()
        m.translate(self.W / 2, self.H / 2)
        m.scale(z, z)
        m.translate(-cx, -cy)
        if self.bg_surface is not None:
            # 2.5D illustrated story background with 0.72x parallax depth relative to foreground characters
            pm = cairo.Matrix()
            pm.translate(self.W / 2, self.H / 2)
            if os.getenv("TVTOON_BG_LOCK", "1") != "0":      # (sideways depth only; up / down it moves with the floor)
                pm.scale(z * 1.04, z)
                pm.translate(-(CX0_DEFAULT + (cx - CX0_DEFAULT) * 0.72), -cy)
            else:
                pm.scale(z * 1.04, z * 1.04)
                pm.translate(-(CX0_DEFAULT + (cx - CX0_DEFAULT) * 0.72), -(cy * 0.88))
            ctx.set_matrix(pm)
            ctx.set_source_surface(self.bg_surface, -700, getattr(self, "_bg_y0", -400.0))
            ctx.paint()
            if getattr(self, "_live", None):          # (5 Dec 2026) the painting lives: leaves sway, water ripples
                try:
                    from tvtoon import livebg as _LB
                    _LB.apply(surf, self.W, self.H, pm, -700, getattr(self, "_bg_y0", -400.0), self._live, t,
                              self._base_wind + 0.5 * breeze, z)
                except Exception:
                    self._live = None
            if getattr(self, "_skyfx", None):         # the moon / a lightning bolt in the painting's own sky
                try:
                    from tvtoon import skyfx as _SF
                    _SF.apply_bg(surf, self.W, self.H, pm, self._skyfx, t)
                except Exception:
                    self._skyfx = None
            _amb = self._ambient()                     # (6 Dec 2026) the place's own life: pond rings, birds
            if _amb is not None:
                try:
                    ctx.save()
                    ctx.set_matrix(pm)
                    ctx.translate(-700, getattr(self, "_bg_y0", -400.0))
                    _amb.draw_water(ctx, t, 1.0 / max(0.3, z))
                    ctx.restore()
                except Exception:
                    self._amb = False
            if getattr(self, "_depth", None):         # (6 Dec 2026) near things slide past far things
                try:
                    from tvtoon import depthpar as _DP
                    _DP.apply(surf, self.W, self.H, pm, -700, getattr(self, "_bg_y0", -400.0), self._depth,
                              cx - CX0_DEFAULT, z)
                except Exception:
                    self._depth = None
            sh = self.shot_at(t)
            if _amb and (sh or {}).get("type") not in ("close", "ecu", "reaction", "ots") and \
                    getattr(self, "_open_sky", True) and (z * 1080.0 / self.H <= 1.3 or os.getenv("TVTOON_FRAME_FIX") == "0") \
                    and not (REF_STYLE and (self.look() == "horror" or self._indoor() or
                                            not str((sh or {}).get("type", "")).startswith(("establish", "wide")))):
                # ((owner, 14 Dec 2026 23:39: "pakhi dokaner vitor diye ure jachhe") flocks only in an open, wide
                # day shot - never in a horror night, never past a roof / a stall / a room, never in a close view)
                # ((14 Dec 2026) not in a tight shot that shows only the ground: birds flew over the earth)
                try:
                    ctx.save()
                    ctx.identity_matrix()
                    _amb.draw_sky(ctx, self.W, self.H, t, cx - CX0_DEFAULT)
                    _amb.draw_flies(ctx, self.W, self.H, t)
                    ctx.restore()
                except Exception:
                    self._amb = False
            blur = {"close": 3.0, "reaction": 3.0, "ecu": 4.5, "ots": 2.0, "medium": 1.2}.get(sh.get("type") if sh else "", 0)
            if blur:
                import cv2
                surf.flush()
                arr = np.ndarray((self.H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
                k = blur * self.H / 1080.0
                arr[:, : self.W] = cv2.GaussianBlur(arr[:, : self.W], (0, 0), k)
                surf.mark_dirty()
            ctx.set_matrix(m)
            ctx.set_source_rgb(*getattr(self, "_bg_ground", G.rgb("#121218")))
            ctx.rectangle(-5000, BG.WORLD_H + 190, 15000, 5000)
            ctx.fill()
        elif self.world is not None:
            self.world.draw_back(ctx, self.W, self.H, self._wcam(cam), t)
            sh = self.shot_at(t)
            blur = {"close": 3.0, "reaction": 3.0, "ecu": 4.5, "ots": 2.0, "medium": 1.2}.get(sh.get("type") if sh else "", 0)
            if blur:                                           # depth of field: the background softens in close shots
                import cv2
                surf.flush()
                arr = np.ndarray((self.H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
                k = blur * self.H / 1080.0
                arr[:, : self.W] = cv2.GaussianBlur(arr[:, : self.W], (0, 0), k)
                surf.mark_dirty()
            ctx.set_matrix(m)
            _hr = self.world.hour(t) if self.world is not None else 12.0
            _gcol = "#121218" if (_hr >= 19.0 or _hr < 5.5 or self.look() == "horror" or self.spec.get("location") in ("ghar", "boat", "train_inside", "bus_inside", "tram_inside", "car_inside")) else "#c9a172"
            ctx.set_source_rgb(*G.rgb(_gcol))               # ground below the world picture (portrait)
            ctx.rectangle(-5000, BG.WORLD_H + 190, 15000, 5000)
            ctx.fill()
        else:
            ctx.set_matrix(m)
            ctx.set_source_rgb(0.56, 0.79, 0.94)
            ctx.rectangle(-5000, -5000, 15000, 5000 + 10)
            ctx.fill()
            ctx.set_source_surface(bg, 0, 0)
            ctx.paint()
        if sky_fx:
            ctx.save()
            try:                                       # (16 Dec 2026: a sky-effect error made whole scenes fall back)
                self._flightfx.draw_back(ctx, self.W, self.H, cam, t, sky_fx[1], self.world.hour(t) if self.world else 12.0)
            except Exception:
                pass
            ctx.restore()
            ctx.set_matrix(m)
        sun = self.world.sun_dx(t) if self.world is not None else 0.0
        for tr_ in getattr(self, "trees", None) or []:         # (14 Dec 2026) the tree a bird sits in (perch.py)
            try:
                from tvtoon import perch as _PC
                _PC.draw_tree(ctx, tr_, self.gy(tr_["who"]), t, self.wind, self.look() == "horror")
            except Exception:
                pass
        if getattr(self, "objects", None):                     # (20 Dec 2026) the things the story names
            try:
                from tvtoon import objectart as _OAd
                _OAd.draw(ctx, self, t)
            except Exception:
                pass
        if getattr(self, "ix_owner", None):                    # (15 Dec 2026) things lying on the ground
            try:
                from tvtoon import interact as _IX
                _IX.draw_ground(ctx, self, t)
            except Exception:
                pass
        if getattr(self, "uses", None):                        # (15 Dec 2026) a door, a cot, a chest, a fire ...
            try:
                from tvtoon import things as _TH
                _TH.draw_world(ctx, self, t, layer="back")
            except Exception:
                pass
        if getattr(self, "thing", None):                       # (15 Dec 2026) a well, a shrine, a hand pump ...
            try:
                from tvtoon import setpieces as _SP
                _SP.draw_thing(ctx, self, t, self._night(t))
            except Exception:
                pass
        try:                                           # (16 Dec 2026) every story's place its own colour mood
            v_ = int(getattr(self.world, "variant", 0) or 0) if self.world is not None else 0
            if v_ and os.getenv("TVTOON_VARIANTS") != "0":
                surf.flush()
                arr_ = np.ndarray((self.H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
                arr_[:, : self.W, :3] = _grade(np.ascontiguousarray(arr_[:, : self.W, :3]), v_)
                surf.mark_dirty()
        except Exception:
            pass
        self._pencil_done = False
        try:                                           # (owner, 16 Dec 2026) the pencil finish on the PLACE only - the
            from tvtoon import pencil as _PN           # people are drawn after it, crisp and in full colour
            if _PN.on(self.spec) and _PN.bg_only():
                surf.flush()
                arr_ = np.ndarray((self.H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
                night_ = (self.world.hour(t) >= 18.5 or self.world.hour(t) < 5.5) if self.world is not None else False
                arr_[:, : self.W, :3] = _PN.apply(np.ascontiguousarray(arr_[:, : self.W, :3]),
                                                  keep=0.82 if night_ else 0.72, hatch=0.45 if night_ else 0.7)
                surf.mark_dirty()
                self._pencil_done = True
        except Exception:
            pass
        items = [(self.depth[c], 1, i, c) for i, c in enumerate(self.order)]
        sh_ = self.shot_at(t)
        if self.life and (sh_ or {}).get("type") not in ("close", "ecu", "reaction", "ots"):
            # passers-by inside the picture (not in the close shots: the face is the picture there)
            vw_ = self.W / cam[2]
            for i, c in enumerate(self.life):
                if abs(self.perf[c].x_at(t) - cam[0]) < vw_ / 2 + 400:
                    items.append((self.depth[c], 1, 100 + i, c))
        items += [(v.z, 0, i, vid) for i, (vid, v) in enumerate(self.vehicles.items()) if v.lane != "tracks"]
        items.sort(key=lambda r: (-r[0], r[1], r[2]))            # far first; at one depth the vehicle, then people
        props = {pr["behind"]: pr for pr in self.props}
        for _z, kind, _i, cid in items:
            if kind == 0:
                v = self.vehicles[cid]
                inside = [c for c in self.order if (self.riding(c, t) or [0, 0, None])[2] == cid]
                if v.kind in ("auto", "toto", "rickshaw") and inside:   # people sit IN it: back, passengers, front
                    self._draw_vehicle(ctx, cid, t)
                    for c in inside:
                        self._draw_person(ctx, c, t, sun)
                    self._draw_vehicle(ctx, cid, t, part="front")
                elif v.kind in ("bus", "tram", "car") and inside:   # faces in the windows (and leaning out if requested)
                    self._draw_vehicle(ctx, cid, t)
                    sc_v = self.vscale(cid)
                    rects = v.window_rects(v.x_at(t), self.vgy(cid), sc_v, t)
                    wy = min(r_[1] for r_ in rects)
                    wh = rects[0][3]
                    in_glass = [c for c in inside if c not in self.lean_out]
                    leaning = [c for c in inside if c in self.lean_out]
                    if in_glass:
                        ctx.save()
                        ctx.new_path()
                        for (rx, ry, rw, rh) in rects:
                            ctx.rectangle(rx, ry, rw, rh)
                        ctx.clip()
                        for c in in_glass:                     # seated so the head and shoulders fill the window
                            P_ = self.puppets[c].P
                            sit_h = (P_["foot_h"] + P_["shin"] + P_["thigh"] * 0.34 + P_["pelvis_up"] + P_["torso"] + P_["neck"]
                                     + P_["head_h"] * 1.05) * self.cscale(c)
                            lift = self.gy(c) - (wy + 0.12 * wh) - sit_h
                            self._draw_person(ctx, c, t, sun, lift=lift, shadow=False)
                        ctx.restore()
                    ctx.save()                                 # the glass over normal passengers
                    for (rx, ry, rw, rh) in rects:
                        ctx.rectangle(rx, ry, rw, rh)
                    ctx.set_source_rgba(0.75, 0.85, 0.95, 0.18)
                    ctx.fill()
                    ctx.restore()
                    for c in leaning:                          # passenger leaning face out of the bus window
                        P_ = self.puppets[c].P
                        sit_h = (P_["foot_h"] + P_["shin"] + P_["thigh"] * 0.34 + P_["pelvis_up"] + P_["torso"] + P_["neck"]
                                 + P_["head_h"] * 1.05) * self.cscale(c)
                        lift = self.gy(c) - (wy + 0.08 * wh) - sit_h
                        pf_c = self.perf[c]
                        st_c, x_c = pf_c.state(t, self)
                        d_bus = v.direction(t)
                        st_c["head_tilt"] = float(st_c.get("head_tilt", 0.0)) + 0.22 * d_bus
                        st_c["head_yaw"] = 0.55 * d_bus
                        self._draw_person(ctx, c, t, sun, st=st_c, x=x_c + 16.0 * d_bus, lift=lift, shadow=False)
                else:
                    self._draw_vehicle(ctx, cid, t)
                continue
            pf = self.perf[cid]
            st, x = pf.state(t, self)
            sc_, gy = self.cscale(cid), self.gy(cid)
            rd = self.riding(cid, t)
            if rd:
                v = self.vehicles[rd[2]]
                if not v.open_ride() or v.kind in ("auto", "toto"):
                    continue                                   # drawn with the vehicle (in it / in its windows)
            stall_ = getattr(self, "stall", None)
            if stall_ and cid == stall_.get("seller"):         # (15 Dec 2026) the seller behind his counter
                from tvtoon import setpieces as _TS
                n_ = self._night(t)
                _TS.draw_back(ctx, self, t, n_)
                _TS.seller_ik(self, t, st)
                self._draw_person(ctx, cid, t, sun, st=st, x=x, shadow=False)
                _TS.draw_front(ctx, self, t, n_)
                continue
            self._draw_person(ctx, cid, t, sun, st=st, x=x)
        if getattr(self, "uses", None):                        # the blanket over a sleeper, a plate, a drum ...
            try:
                from tvtoon import things as _TH
                _TH.draw_world(ctx, self, t, layer="front")
            except Exception:
                pass
        if sky_fx:
            ctx.save()
            try:
                self._flightfx.draw_front(ctx, self.W, self.H, cam, t, sky_fx[1], sky_fx[2],
                                          self.world.hour(t) if self.world else 12.0)
            except Exception:
                pass
            ctx.restore()
            ctx.set_matrix(m)
        if self.world is not None and self.bg_surface is not None and hasattr(self.world, "draw_weather") \
                and os.getenv("TVTOON_PAINTED_FORE") != "1":
            # (14 Dec 2026) on a painted set our drawn place's own foreground (bamboo poles, bushes, grass) stood in
            # front of the people across the painting: only the weather and the light are kept
            try:
                from tvtoon import world as _WD
                self.world.draw_weather(ctx, self.W, self.H, self._wcam(cam), t, _WD.tod_palette(self.world.hour(t))[2])
            except Exception:
                pass
        elif self.world is not None:
            self.world.draw_front(ctx, self.W, self.H, self._wcam(cam), t)
        for t0_, t1_, who_ in self.transforms:                 # the screen at the moment of the change
            k = t - t0_
            if 0.0 <= k <= 1.6:
                ctx.save()
                ctx.identity_matrix()
                if 0.25 <= k < 1.0:                            # the light pulses darker
                    ctx.set_source_rgba(0.0, 0.0, 0.05, 0.35 * abs(math.sin(k * 22)))
                    ctx.paint()
                if 0.95 <= k < 1.2:                            # a cold flash as the ghost appears
                    ctx.set_source_rgba(0.85, 0.92, 1.0, 0.6 * (1 - abs(k - 1.05) / 0.15))
                    ctx.paint()
                if 1.0 <= k <= 1.6:                            # a red vignette
                    g = cairo.RadialGradient(self.W / 2, self.H / 2, self.H * 0.3, self.W / 2, self.H / 2, self.H * 0.9)
                    g.add_color_stop_rgba(0, 0.5, 0, 0, 0)
                    g.add_color_stop_rgba(1, 0.5, 0, 0, 0.45 * (1 - (k - 1.0) / 0.6))
                    ctx.set_source(g)
                    ctx.paint()
                ctx.restore()
        try:                                               # (owner, 15 Dec 2026) a passing car's headlights light
            self._headlights(ctx, t, m)                    # the road and the people they sweep over
        except Exception:
            pass
        surf.flush()
        buf = np.ndarray((self.H, self.W, 4), np.uint8, surf.get_data()).copy()
        img = buf[:, :, :3]
        if self._raining():
            img = self._rain(np.ascontiguousarray(img), t)
        if getattr(self, "_skyfx", None):             # the lightning's light, dust, straw / thatch in the wind
            try:
                from tvtoon import skyfx as _SF
                img = _SF.apply_front(np.ascontiguousarray(img), self._skyfx, t, float(getattr(self, "_base_wind", 0.6)))
            except Exception:
                self._skyfx = None
        try:                                           # (owner, 15 Dec 2026) the pencil-sketch finish
            from tvtoon import pencil as _PN
            if _PN.on(self.spec) and not getattr(self, "_pencil_done", False):
                img = _PN.apply(np.ascontiguousarray(img))
        except Exception:
            pass
        if self.look() != "flat":
            img = self._grade(np.ascontiguousarray(img), t)
        if subtitles:
            img = subtitles(img, t)
        return img

    # -------------------------------------------------------------- rain (owner, 14 Dec 2026: a rainy-night village
    # horror cartoon as the model) - falling streaks in two depths, splashes on the ground, a soft wet haze
    def _raining(self):
        if os.environ.get("TVTOON_RAIN", "1") == "0":
            return False
        if "_rain_on" not in self.__dict__ and "_raining" in self.spec:   # (18 Dec 2026) the logic engine decided
            self._rain_on = bool(self.spec["_raining"]) and not self._indoor()
        if "_rain_on" not in self.__dict__:
            import json as _j
            w = self.spec.get("weather") or ""
            txt = (str(w) + " " + _j.dumps([self.spec.get("world", {}).get("weather") if isinstance(self.spec.get("world"),
                                                                                                    dict) else "",
                                            self.spec.get("place", "")], ensure_ascii=False)).lower()
            self._rain_on = any(k in txt for k in ("rain", "storm", "বৃষ্টি", "বর্ষা", "ঝড়", "बारिश", "drizzle"))
            if self._rain_on and os.environ.get("TVTOON_RAIN_INDOOR") != "1" and self._indoor():
                self._rain_on = False                  # (14 Dec 2026) no rain falling inside a room / a hall
        return self._rain_on

    def _rain(self, img, t):
        import cv2
        H, W = img.shape[:2]
        if "_rain_drops" not in self.__dict__:
            rng = np.random.RandomState(7)
            n = int(W * H / 3600)
            self._rain_drops = (rng.rand(n) * W, rng.rand(n) * H, 0.5 + rng.rand(n), rng.rand(n))
        xs, ys, sp, depth = self._rain_drops
        lay = np.zeros((H, W), np.float32)
        fall = H * 1.9
        L_ = H * 0.035
        for k in range(len(xs)):
            y = (ys[k] + t * fall * sp[k]) % (H + L_) - L_
            x = (xs[k] - t * fall * sp[k] * 0.12) % W
            a = 0.35 + 0.45 * depth[k]
            cv2.line(lay, (int(x), int(y)), (int(x - L_ * 0.12 * sp[k]), int(y + L_ * sp[k])), a,
                     1 if depth[k] < 0.6 else 2, cv2.LINE_AA)
        lay = cv2.GaussianBlur(lay, (0, 0), 0.6)
        out = img.astype(np.float32)
        out = out * 0.94 + np.array([10, 9, 8], np.float32)                       # a wet haze over everything
        out = out + lay[..., None] * np.array([150, 150, 160], np.float32) * 0.55
        return np.clip(out, 0, 255).astype(np.uint8)

    # -------------------------------------------------------------- the cinematic look (owner, 23 Nov 2026)
    def look(self):
        """horror = film look (cool shadows, warm light, deep vignette, grain); kids = bright, warm, soft; flat = the
        plain TV cartoon. TVTOON_LOOK overrides the scene's own choice."""
        lk = (os.environ.get("TVTOON_LOOK") or self.spec.get("look") or "cinematic").strip().lower()
        return {"cinematic": "horror" if self.spec.get("horror") else "film"}.get(lk, lk)

    def _grade_setup(self, look):
        import cv2
        W, H = self.W, self.H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        strength = {"horror": 0.3, "film": 0.18, "kids": 0.07}.get(look, 0.18)      # (owner 24 Nov: brighter videos)
        vig = 1.0 - strength * np.clip((r - 0.35) / 0.65, 0, 1) ** 1.7
        self._vig = cv2.merge([(vig * 255).astype(np.uint8)] * 3)
        rng = np.random.default_rng(7)
        self._grain = [(rng.normal(128, 40, (H // 2, W // 2)).clip(0, 255).astype(np.uint8)) for _ in range(6)]
        self._grain = [cv2.merge([cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)] * 3) for g in self._grain]
        self._luts = {}

    def _lut(self, look, hour):
        """a film curve per channel for the time of day: a soft S-curve, warm light, cool shadows (teal / amber)"""
        key = (look, round(hour * 2) / 2)
        if key in self._luts:
            return self._luts[key]
        x = np.arange(256, dtype=np.float32) / 255.0
        night = hour >= 19.5 or hour < 5.0
        dusk = 16.5 <= hour < 19.5 or 5.0 <= hour < 7.0
        # (owner, 14 Dec 2026: "background ta eto sada keno ... ektu colorful korun") the children's day picture
        # gets real contrast; it is no longer lifted toward white
        vivid = os.environ.get("TVTOON_VIVID", "1") != "0"
        s_amt = {"horror": 0.14, "film": 0.1, "kids": 0.14 if vivid else 0.05}.get(look, 0.1)
        # brighter (owner, 24 Nov 2026): the picture is exposed up (more at night, so the faces are always seen);
        # TVTOON_BRIGHT scales it (1.0 = this, 1.2 = still brighter, 0.8 = darker)
        try:
            bk = float(os.environ.get("TVTOON_BRIGHT") or 1.0)
        except ValueError:
            bk = 1.0
        # (28 Nov 2026: a children's night scene - the sweet shop at midnight - was nearly black: the kids' look
        # lifts the night much more; night stays blue, but the faces and the room are always clearly seen)
        gain = 1.0 + bk * ({"horror": 0.16, "film": 0.12, "kids": 0.0 if (vivid and not night) else 0.12}.get(look, 0.1)
                           + ((0.75 if look == "kids" else 0.22) if night else (0.25 if look == "kids" and dusk else 0.0)))
        xe = 1.0 - (1.0 - x) ** gain                                         # lifts darks and mids, keeps whites
        curve = xe + s_amt * (xe - 0.5) * (1 - np.abs(2 * xe - 1)) * 1.6      # contrast around the middle
        sh = np.clip(1 - x * 2.2, 0, 1)                                    # how much a value is a shadow
        hi = np.clip(x * 2.0 - 1.0, 0, 1)                                  # ... a highlight
        if look == "horror":
            warm = (0.05, 0.015, -0.04) if not night else (0.02, 0.0, -0.02)
            cool = (-0.05, 0.0, 0.06) if night else (-0.03, 0.005, 0.035)
            lift = 0.0
        elif look == "kids":
            warm, cool, lift = (0.035, 0.02, -0.01), (0.0, 0.01, 0.025), 0.02
        else:
            warm, cool, lift = ((0.06, 0.02, -0.035) if dusk else (0.03, 0.012, -0.015)), (-0.02, 0.0, 0.03), 0.01
        chans = []
        for c in range(3):                                 # the frame is B, G, R (cairo): the tuples above are R, G, B
            v = curve + warm[2 - c] * hi + cool[2 - c] * sh * (0.6 if look == "horror" else 1.0) + lift * (1 - x)
            chans.append((np.clip(v, 0, 1) * 255).astype(np.uint8))
        lut = np.dstack(chans).reshape(1, 256, 3)
        self._luts[key] = lut
        return lut

    def _grade(self, img, t):
        import cv2
        look = self.look()
        if not hasattr(self, "_vig"):
            self._grade_setup(look)
        hour = self.world.hour(t) if self.world is not None else 12.0
        out = cv2.LUT(img, self._lut(look, hour))
        # bloom: light spills from the lamps, the windows, the sun - the brightest parts, blurred, added back
        small = cv2.resize(out, (self.W // 4, self.H // 4), interpolation=cv2.INTER_AREA)
        thr = 200 if look != "horror" else 185
        bright = cv2.subtract(small, (thr, thr, thr, 0))
        bright = cv2.GaussianBlur(bright, (0, 0), 6)
        bright = cv2.resize(bright, (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        out = cv2.addWeighted(out, 1.0, bright, {"horror": 0.9, "film": 0.7, "kids": 0.5}.get(look, 0.6), 0)
        out = cv2.multiply(out, self._vig, scale=1 / 255.0)                # the lens vignette
        if look in ("horror", "film"):                                     # a fine film grain, alive every frame
            g = self._grain[int(t * 24) % len(self._grain)]
            a = 0.035 if look == "horror" else 0.02
            out = cv2.addWeighted(out, 1.0, g, a, -a * 128)
        # (owner, 14 Dec 2026: "ektu light bariye") a gentle lift of the darks and mids - faces read in a night scene
        lift = float(os.environ.get("TVTOON_LIFT", "1.12") or 1.0)
        night_ = hour >= 19.5 or hour < 5.0
        if look == "kids" and not night_:
            lift = 1.0                                  # (a children's day picture is not lifted - it went pale)
        if look == "kids" and os.environ.get("TVTOON_VIVID", "1") != "0":
            # vivid colours: more saturation (the painted sets came out pale and milky)
            hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV).astype(np.float32)
            hsv[..., 1] = np.clip(hsv[..., 1] * 1.32 + 6, 0, 255)
            out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
        if abs(lift - 1.0) > 0.01:
            if "_lift_lut" not in self.__dict__:
                x_ = np.arange(256, dtype=np.float32) / 255.0
                self._lift_lut = np.clip((x_ ** (1.0 / lift)) * 255.0, 0, 255).astype(np.uint8)
            out = cv2.LUT(out, self._lift_lut)
        return out

    def _draw_shaded(self, ctx, pf, st, x, gy, sc_, h_full, sun, ghost):
        """(6 Dec 2026, owner: "character gulo realistic korun") the puppet drawn on its own canvas, every area
        rounded and lit by the scene's light (shade3d.py), then put into the picture"""
        from tvtoon import shade3d as _S3
        if ghost or not _S3.on():
            return pf.pp.draw(ctx, st, x, gy, sc_, solver=AN.solve_legs)
        try:
            tgt = ctx.get_target()
            TW, TH = tgt.get_width(), tgt.get_height()
            pts = [ctx.user_to_device(px_, py_) for px_ in (x - h_full * 0.9, x + h_full * 0.9)
                   for py_ in (gy - h_full * 1.25 - st.get("float_y", 0.0), gy + h_full * 0.12)]
            bx0 = max(0, int(min(p_[0] for p_ in pts)) - 4)
            by0 = max(0, int(min(p_[1] for p_ in pts)) - 4)
            bx1 = min(TW, int(max(p_[0] for p_ in pts)) + 4)
            by1 = min(TH, int(max(p_[1] for p_ in pts)) + 4)
            if bx1 - bx0 < 8 or by1 - by0 < 8:
                return pf.pp.draw(ctx, st, x, gy, sc_, solver=AN.solve_legs)
            tmp = cairo.ImageSurface(cairo.FORMAT_ARGB32, bx1 - bx0, by1 - by0)
            tc = cairo.Context(tmp)
            tc.set_matrix(ctx.get_matrix().multiply(cairo.Matrix(x0=-bx0, y0=-by0)))
            Wd = pf.pp.draw(tc, st, x, gy, sc_, solver=AN.solve_legs)
            tmp.flush()
            arr = np.ndarray((tmp.get_height(), tmp.get_stride() // 4, 4), np.uint8, tmp.get_data())
            dev_h = abs(ctx.user_to_device_distance(0, h_full)[1])
            bgv = None
            try:
                if tgt.get_format() in (cairo.FORMAT_RGB24, cairo.FORMAT_ARGB32):
                    tgt.flush()
                    tv = np.ndarray((TH, tgt.get_stride() // 4, 4), np.uint8, tgt.get_data())
                    bgv = tv[by0:by1, bx0:bx1, :3].copy()
            except Exception:
                bgv = None
            _S3.apply(arr[:, : tmp.get_width()], dev_h, -1.0 if sun >= 0 else 1.0, PP.SCENE_LIGHT, bg=bgv)
            tmp.mark_dirty()
            ctx.save()
            ctx.identity_matrix()
            ctx.set_source_surface(tmp, bx0, by0)
            ctx.paint()
            ctx.restore()
            return Wd
        except Exception:
            return pf.pp.draw(ctx, st, x, gy, sc_, solver=AN.solve_legs)

    def _draw_person(self, ctx, cid, t, sun, st=None, x=None, lift=0.0, shadow=True):
        if True:
            pf = self.perf[cid]
            if any(h0 <= t < h1 for h0, h1 in getattr(pf, "hidden", ())):
                return                                         # (gone into the distance)
            if st is None:
                st, x = pf.state(t, self)
            ar_ = st.get("arrive")
            if ar_ is not None:                                # (15 Dec 2026) coming from the distance: small and far
                k_ = 1.0 - ar_ * ar_ * (3 - 2 * ar_)            # up the road, growing as he walks toward us
                gy0_ = self.gy(cid)
                hh_ = pf.pp.P["H"] * self.cscale(cid)
                others_ = [self.perf[o].x_at(t) for o in self.order if o != cid]
                dir_ = 1.0 if (not others_ or x >= sum(others_) / len(others_)) else -1.0
                ctx.save()
                # (owner, 19 Dec 2026: "hotat upor theke kono character asbe na") he comes in along the ground from
                # the side of the picture, a little smaller (farther) at first - never a figure fading in high up
                ctx.translate(x + dir_ * 1.7 * hh_ * k_, gy0_ - 0.10 * hh_ * k_)
                ctx.scale(1.0 - 0.32 * k_, 1.0 - 0.32 * k_)
                ctx.translate(-x, -gy0_)
                ctx.push_group()
                st2 = dict(st)
                st2.pop("arrive", None)
                self._draw_person(ctx, cid, t, sun, st=st2, x=x, lift=lift, shadow=shadow)
                pat_ = ctx.pop_group()
                ctx.set_source(pat_)
                ctx.paint()
                ctx.restore()
                return
            rc_ = st.get("recede")
            if rc_ is not None:                                # (14 Dec 2026) walking away: smaller and higher up the
                k_ = rc_ * rc_ * (3 - 2 * rc_)                  # picture (toward the horizon), fading at the end
                s_ = 1.0 - 0.6 * k_
                gy0_ = self.gy(cid)
                hh_ = pf.pp.P["H"] * self.cscale(cid)
                others_ = [self.perf[o].x_at(t) for o in self.order if o != cid]
                dir_ = 1.0 if (not others_ or x >= sum(others_) / len(others_)) else -1.0
                ctx.save()                                     # (away and to the side, down the path - not into a wall)
                ctx.translate(x + dir_ * 1.7 * hh_ * k_, gy0_ - 0.10 * hh_ * k_)
                ctx.scale(1.0 - 0.32 * k_, 1.0 - 0.32 * k_)
                ctx.translate(-x, -gy0_)
                ctx.push_group()
                st2 = dict(st)
                st2.pop("recede", None)
                self._draw_person(ctx, cid, t, sun, st=st2, x=x, lift=lift, shadow=shadow)
                pat_ = ctx.pop_group()
                ctx.set_source(pat_)
                ctx.paint_with_alpha(max(0.0, min(1.0, (1.0 - rc_) / 0.45)))
                ctx.restore()
                return
            if st.get("back") and not st.get("_ots_done") and os.getenv("TVTOON_CINE_TALK", "1") != "0":
                sh_ = self.shot_at(t)
                if sh_ and sh_.get("type") == "ots" and sh_.get("to") == cid and sh_.get("who") in self.perf:
                    # (owner, 15 Dec 2026) over the shoulder: the listener is NEAR the camera - bigger, pushed toward
                    # the frame's edge, his back to us, a little soft (the speaker beyond is the sharp one)
                    sx_ = self.perf[sh_["who"]].x_at(t)
                    dir_ = -1.0 if sx_ > x else 1.0
                    gy0_ = self.gy(cid)
                    hh_ = pf.pp.P["H"] * self.cscale(cid)
                    ctx.save()
                    ctx.translate(x + dir_ * 0.22 * hh_, gy0_ + 0.18 * hh_)
                    ctx.scale(1.32, 1.32)
                    ctx.translate(-x, -gy0_)
                    st2 = dict(st, _ots_done=True)
                    self._draw_person(ctx, cid, t, sun, st=st2, x=x, lift=lift, shadow=False)
                    ctx.restore()
                    return
            if pf.side_talk and not self.riding(cid, t) and not pf.moves:
                partner = self.dialogue_partner(cid, t)
                if partner and partner in self.perf:
                    want_d = 1.0 if self.perf[partner].x_at(t) >= x else -1.0
                    pf.facing_side = want_d
                    if isinstance(st.get("side"), dict):
                        st["side"]["d"] = want_d
                    else:
                        st["head_yaw"] = want_d * 0.72
            sc_, gy = self.cscale(cid), self.gy(cid) - lift
            props = {pr["behind"]: pr for pr in self.props}
            ghost = pf.pp.spec.get("ghost")
            if ghost:
                ctx.push_group()
            if cid in props and props[cid]["type"] == "mora":
                pr = props[cid]
                if getattr(self, "stall", None):             # (15 Dec 2026) at a shop: a long wooden bench
                    from tvtoon import setpieces as _TS
                    _TS.draw_bench(ctx, pr["x"], gy, pr["h"], pr["w"], self._night(t))
                else:
                    BG.mora(ctx, pr["x"], gy, pr["h"], pr["w"])
            try:                                               # (15 Dec 2026) a real chair under the sitter
                from tvtoon import furniture as _FU
                _FU.draw_back(ctx, self, cid, t, gy, pf.pp.P["H"] * sc_ * 0.004)
            except Exception:
                pass
            if cid in props and props[cid]["type"] == "side_seat" and st.get("side", {}).get("mode") == "sit":
                self._side_seat(ctx, cid, x, gy, sc_, st["side"]["d"])
            if self.spec.get("location") == "car_inside" and self.depth.get(cid, 0.0) < 0.5 and pf.sits:
                self._car_seat(ctx, cid, x, gy, sc_)            # (19 Dec 2026) the front seat's back behind him
            fy_ = st.get("float_y", 0.0)
            h_full = pf.pp.P["H"] * sc_
            in_sky = getattr(self, "sky", False)
            if not ghost and shadow and not in_sky:            # (2 Dec 2026) the shadow shrinks away under a flyer
                k_sh = max(0.0, 1.0 - fy_ / (0.9 * h_full)) if fy_ > 0.02 * h_full else 1.0
                if k_sh > 0.02:
                    self._shadow(ctx, x, h_full * (0.55 + 0.45 * k_sh), gy, sun, alpha=0.16 * k_sh)
            if in_sky and st.get("air_mode") == "hover" and not ghost:
                from tvtoon import flight as FL
                FL.cloud_seat(ctx, x, gy - fy_, h_full * 0.5, t, self.world.hour(t) if self.world else 12.0,
                              self.look() == "horror")
            if fy_ and getattr(pf, "perch_ev", None) and getattr(pf, "perch_x", None) is not None:
                x = pf.perch_x                                 # (a bird up on its branch stays at the branch)
            ctx.save()
            if st.get("float_y"):                              # a ghost floating, a child jumping, a flight
                ctx.translate(0, -st.get("float_y", 0.0))
            if st.get("perch_rot"):                            # (14 Dec 2026) hanging from the branch by its feet
                ctx.translate(x, gy)
                ctx.rotate(st["perch_rot"])
                ctx.translate(-x, -gy)
            if st.get("lie"):                                  # (15 Dec 2026) lying on the cot (things.py)
                a_ = st["lie"]
                hip_ = pf.pp.P["leg"] * sc_
                bed_ = st.get("lie_bed_h", 0.24 * h_full) + 0.06 * h_full
                ctx.translate(x, gy - hip_ + (hip_ - bed_ - pf.pp.P["torso"] * sc_ * 0.0) * a_)
                ctx.rotate(st.get("lie_dir", 1.0) * math.pi / 2 * a_)
                ctx.translate(-x, -(gy - hip_))
            if st.get("fly_tilt"):                             # the body laid forward into the flight
                ctx.translate(x, gy - h_full * 0.5)
                ctx.rotate(st["fly_tilt"])
                ctx.translate(-x, -(gy - h_full * 0.5))
            q = st.get("squash", 0.0)
            if q:                                              # squash and stretch from the feet, volume kept
                ctx.translate(x, gy)
                ctx.scale(1.0 / math.sqrt(1.0 + q), 1.0 + q)
                ctx.translate(-x, -gy)
            m_cam = ctx.get_matrix()
            Wd = self._draw_shaded(ctx, pf, st, x, gy, sc_, h_full, sun, ghost)
            held = (self.spec.get("props_held") or {}).get(cid)
            if held and isinstance(Wd, dict) and isinstance(Wd.get("hand_a"), cairo.Matrix):
                try:                                           # (30 Nov 2026) the prop master: the object in the hand
                    from tvtoon import props as PRP
                    ctx.save()
                    ctx.set_matrix(Wd["hand_a"].multiply(m_cam))
                    ctx.translate(0, pf.pp.P.get("hand", pf.pp.P["head_h"] * 0.4) * 0.75)
                    PRP.draw(ctx, held, pf.pp.P["head_h"] * 1.3, t, night=self.spec.get("look") in ("horror", "cinematic"))
                    ctx.restore()
                except Exception:
                    pass
            if getattr(self, "tables", None) or getattr(self, "drinks", None):
                try:                                           # (15 Dec 2026) the table and its glass of tea
                    from tvtoon import furniture as _FU
                    _FU.draw_front(ctx, self, cid, Wd, m_cam, t, gy, pf.pp.P["H"] * sc_ * 0.004, self._night(t), st)
                except Exception:
                    pass
            if pf.pp.spec.get("carry"):                        # (15 Dec 2026) a god's own object (attributes.py)
                try:
                    from tvtoon import attributes as _AT
                    _AT.draw(ctx, self, cid, Wd, m_cam, t, st)
                except Exception:
                    pass
            if getattr(self, "uses", None):                    # (15 Dec 2026) a phone, a book, a pen, an umbrella
                try:
                    from tvtoon import things as _TH
                    _TH.draw_held(ctx, self, cid, Wd, m_cam, t, st)
                except Exception:
                    pass
            if getattr(self, "ix_owner", None):                # (15 Dec 2026) what this hand holds now (interact.py)
                try:
                    from tvtoon import interact as _IX
                    _IX.draw_held(ctx, self, cid, Wd, m_cam, t)
                except Exception:
                    pass
            ctx.restore()
            if ghost:                                          # a ghost: see-through, glowing, its feet fade away
                pat = ctx.pop_group()
                h_ = pf.pp.P["H"] * sc_
                lift = st.get("float_y", 0.0)
                ctx.save()
                tint = G.rgb(ghost.get("tint", "#dfefff"))
                rg = cairo.RadialGradient(x, gy - h_ * 0.55 - lift, 10, x, gy - h_ * 0.55 - lift, h_ * 0.75)
                rg.add_color_stop_rgba(0, *tint, 0.28)
                rg.add_color_stop_rgba(1, *tint, 0.0)
                ctx.set_source(rg)
                ctx.arc(x, gy - h_ * 0.55 - lift, h_ * 0.75, 0, 2 * math.pi)
                ctx.fill()
                ctx.set_source(pat)
                mg = cairo.LinearGradient(0, gy - lift - h_ * 0.35, 0, gy - lift + h_ * 0.02)
                a_ = float(ghost.get("alpha", 0.88)) * (0.9 + 0.1 * math.sin(t * 2.3))
                mg.add_color_stop_rgba(0, 0, 0, 0, a_)
                mg.add_color_stop_rgba(1, 0, 0, 0, 0.0)
                m0_ = ctx.get_matrix()
                ctx.mask(mg)
                if os.environ.get("GHOST_VFX") != "0":     # (30 Nov 2026) the VFX artist: cold fog round its feet
                    fg = cairo.RadialGradient(x, gy - lift * 0.3, 4, x, gy - lift * 0.3, h_ * 0.6)
                    fa = 0.30 * (0.85 + 0.15 * math.sin(t * 1.7))
                    fg.add_color_stop_rgba(0, *tint, fa)
                    fg.add_color_stop_rgba(1, *tint, 0.0)
                    ctx.save()
                    ctx.translate(x, gy - lift * 0.3)
                    ctx.scale(1.0, 0.28)
                    ctx.translate(-x, -(gy - lift * 0.3))
                    ctx.set_source(fg)
                    ctx.arc(x, gy - lift * 0.3, h_ * 0.6, 0, 2 * math.pi)
                    ctx.fill()
                    ctx.restore()
                ctx.restore()

    def _car_seat(self, ctx, cid, x, gy, sc_):
        """a car's front seat seen from the front: the backrest and its headrest behind the sitter (the back-row
        passengers sit behind it)"""
        P = self.puppets[cid].P
        seat_y = gy - (P["foot_h"] + P["shin"] + P["thigh"] * 0.34) * sc_
        top = seat_y - (P["pelvis_up"] + P["torso"] * 1.0) * sc_
        w = P["hip"] * 2.9 * sc_
        col = (0.16, 0.16, 0.19)
        ctx.save()
        ctx.new_path()
        r_ = w * 0.18
        ctx.move_to(x - w / 2, seat_y)
        ctx.line_to(x - w / 2, top + r_)
        ctx.arc(x - w / 2 + r_, top + r_, r_, math.pi, 1.5 * math.pi)
        ctx.line_to(x + w / 2 - r_, top)
        ctx.arc(x + w / 2 - r_, top + r_, r_, 1.5 * math.pi, 2 * math.pi)
        ctx.line_to(x + w / 2, seat_y)
        ctx.close_path()
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_source_rgb(*LINE_)
        ctx.set_line_width(3)
        ctx.stroke()
        hw, hh = w * 0.42, P["torso"] * 0.32 * sc_               # the headrest on its two posts
        for px in (x - hw * 0.3, x + hw * 0.3):
            ctx.new_path()
            ctx.rectangle(px - 3, top - hh * 0.5, 6, hh * 0.5)
            ctx.set_source_rgb(0.5, 0.5, 0.52)
            ctx.fill()
        ctx.new_path()
        ctx.rectangle(x - hw / 2, top - hh * 1.3, hw, hh * 0.85)
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_source_rgb(*LINE_)
        ctx.stroke()
        ctx.restore()

    def _side_seat(self, ctx, cid, x, gy, sc_, d):
        """a seat seen from the side under a passenger: cushion and seat box to the floor, the backrest behind the
        back (the passenger really sits on something)"""
        P = self.puppets[cid].P
        col = G.rgb(getattr(self.world, "SEAT", "#7a5a3a")) if self.world is not None else G.rgb("#7a5a3a")
        frame = G.rgb("#3a3a3a" if getattr(self.world, "KIND", "") != "tram" else "#5a3a1e")
        seat_y = gy - (P["foot_h"] + P["shin"] + P["thigh"] * 0.34) * sc_
        back = x - d * (0.06 * P["leg"] + P["hip"] * 0.75) * sc_      # just behind the passenger's back
        front = x + d * P["thigh"] * 0.78 * sc_
        th = P["thigh"] * 0.16 * sc_
        top_back = seat_y - (P["pelvis_up"] + P["torso"] * 1.08) * sc_   # a high, padded backrest (train / bus seat)
        ctx.save()
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        lo, hi = min(back, front), max(back, front)
        ctx.new_path()                                         # the seat box (darker) and its legs
        ctx.rectangle(lo + 0.08 * (hi - lo), seat_y + th, (hi - lo) * 0.84, gy - seat_y - th - 0.02 * P["H"] * sc_)
        ctx.set_source_rgb(*G.shade(col, 0.55))
        ctx.fill_preserve()
        ctx.set_source_rgb(*LINE_)
        ctx.set_line_width(3)
        ctx.stroke()
        for xx in (lo + 0.12 * (hi - lo), hi - 0.12 * (hi - lo)):
            ctx.new_path()
            ctx.rectangle(xx - 6, gy - 0.03 * P["H"] * sc_, 12, 0.03 * P["H"] * sc_)
            ctx.set_source_rgb(*frame)
            ctx.fill()
        bw = P["hip"] * 0.5 * sc_                              # the backrest, its padding toward the passenger
        bx0 = back - bw if d > 0 else back
        ctx.new_path()
        r_ = bw * 0.45
        ctx.move_to(bx0, seat_y + th)
        ctx.line_to(bx0, top_back + r_)
        ctx.arc(bx0 + r_, top_back + r_, r_, math.pi, 1.5 * math.pi)
        ctx.line_to(bx0 + bw - r_, top_back)
        ctx.arc(bx0 + bw - r_, top_back + r_, r_, 1.5 * math.pi, 2 * math.pi)
        ctx.line_to(bx0 + bw, seat_y + th)
        ctx.close_path()
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_source_rgb(*LINE_)
        ctx.stroke()
        ctx.new_path()                                         # the cushion
        ctx.rectangle(lo, seat_y - th * 0.15, hi - lo, th * 1.15)
        ctx.set_source_rgb(*G.shade(col, 1.15))
        ctx.fill_preserve()
        ctx.set_source_rgb(*LINE_)
        ctx.stroke()
        ctx.new_path()                                         # the frame bar under the cushion
        ctx.rectangle(lo, seat_y + th, hi - lo, th * 0.35)
        ctx.set_source_rgb(*frame)
        ctx.fill()
        ctx.restore()

    def _shadow(self, ctx, x, h, gy=None, sun=0.0, alpha=0.16):
        gy = BG.GROUND if gy is None else gy
        ctx.save()
        ctx.translate(x + sun * h * 0.25, gy)                  # the shadow leans away from the low sun
        ctx.scale(1 + sun * 0.8, 0.16)
        ctx.arc(0, 0, h * 0.2, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgba(0, 0, 0, alpha)
        ctx.fill()

    # -------------------------------------------------------------- foley (owner, 24 Nov 2026: sound = picture)
    def foley_events(self):
        """[(time, kind, gain)] - every footstep of every walk / run (the step rhythm of the walk cycle: about 0.52 s
        a step walking, 0.31 s running), the door that opens, a jump's landing, a fall, a sit-down"""
        ev = []
        indoor = self.spec.get("location") in ("ghar", "train_inside", "bus_inside", "tram_inside", "car_inside", "zamindar_bari")
        for cid, pf in self.perf.items():
            far = self.depth.get(cid, 0.0)
            g = (0.3 if cid in self.life else 1.0) * (1.0 - 0.6 * far)
            if pf.pp.spec.get("ghost") or (pf.pp.spec.get("animal") or {}).get("species") in ("crow", "parrot", "sparrow",
                                                                                              "owl", "peacock", "bhutu"):
                continue                                       # (a ghost floats; a bird flies or hops lightly)
            for t0, t1, xa, xb, gait in pf.moves:
                if gait == "fly":                              # (no footsteps in the air)
                    continue
                step = 0.31 if gait == "run" else 0.52
                t = t0 + step * 0.5
                k = 0
                while t < t1 - 0.05:
                    ev.append((t, ("run" if gait == "run" else "step") + ("_in" if indoor else ""), g * (0.9 + 0.2 * (k % 2))))
                    t += step
                    k += 1
            for a0, a1, kind in getattr(pf, "acts", []):
                if kind == "jump":
                    ev.append((a0 + 0.62 * 0.82, "thud", g))
                elif kind == "fall":
                    ev.append((a0 + 0.45, "fall", g))
                elif kind == "dance":
                    t = a0 + 0.4
                    while t < a1:
                        ev.append((t, "step_in" if indoor else "step", g * 0.8))
                        t += 0.48
            for s0, s1, *_r in getattr(pf, "sits", []):
                if 0.2 < s0 < 1e8 and cid not in self.life:
                    ev.append((s0 - 0.6, "sit", g))
            for g0, g1, gname, *_r in getattr(pf, "gestures", []):
                if gname == "clap":
                    t = g0 + 0.45
                    while t < min(g1, g0 + 2.2):
                        ev.append((t, "clap", g * 0.8))
                        t += 0.33
        door = getattr(self.world, "door_t", None) if self.world is not None else None
        if door is not None and door < 1e8:
            ev.append((door, "door", 1.0))
        try:                                                   # (15 Dec 2026) the things' own sounds (things.py)
            from tvtoon import things as _TH
            ev += _TH.foley_events(self)
        except Exception:
            pass
        dur = float(getattr(self, "duration", 0) or 0)
        return sorted(e for e in ev if e[0] >= 0 and (dur <= 0 or e[0] < dur))

    def foley(self, n, sr):
        rng = np.random.default_rng(int(self.duration * 100) % 9973)
        out = np.zeros(n, np.float32)

        def burst(ms, decay, low, gain):
            m = int(sr * ms / 1000)
            x = rng.standard_normal(m).astype(np.float32)
            k = max(1, int(low))
            x = np.convolve(x, np.ones(k) / k, mode="same")
            x *= np.exp(-np.arange(m) / (sr * decay)).astype(np.float32)
            return x / (np.abs(x).max() + 1e-6) * gain
        for t, kind, g in self.foley_events():
            i = int(t * sr)
            if i < 0 or i >= n:
                continue
            if kind.startswith(("step", "run")):
                snd = burst(90, 0.018, 14 if kind.endswith("_in") else 6, 0.16 * g * (1.25 if kind.startswith("run") else 1.0))
            elif kind == "thud":
                snd = burst(160, 0.05, 30, 0.3 * g)
            elif kind == "fall":
                snd = burst(320, 0.09, 26, 0.42 * g)
            elif kind == "sit":
                snd = burst(260, 0.08, 40, 0.1 * g)
            elif kind == "clap":
                snd = burst(60, 0.01, 2, 0.22 * g)
            elif kind == "knock":                              # knuckles on wood
                snd = burst(70, 0.02, 22, 0.45 * g)
            elif kind == "match":                              # a match struck: a scrape and a flare
                snd = burst(180, 0.06, 1, 0.18 * g)
            elif kind == "whoosh":
                snd = burst(380, 0.15, 60, 0.12 * g)
            elif kind == "blow":
                snd = burst(420, 0.2, 8, 0.12 * g)
            elif kind in ("bell", "clink", "clink_soft"):      # a ringing metal tone, harmonics, a long decay
                f0, dec, amp = {"bell": (880.0, 1.4, 0.22), "clink": (2400.0, 0.25, 0.12), "clink_soft": (1700.0, 0.15, 0.07)}[kind]
                m = int(sr * dec * 2.5)
                tt = np.arange(m) / sr
                snd = (amp * g * (np.sin(2 * np.pi * f0 * tt) + 0.5 * np.sin(2 * np.pi * f0 * 2.76 * tt) +
                                  0.25 * np.sin(2 * np.pi * f0 * 5.4 * tt)) * np.exp(-tt / dec)).astype(np.float32)
            elif kind in ("drum", "drum_hi"):                  # a dhol stroke: a pitched thump
                f0 = 95.0 if kind == "drum" else 170.0
                m = int(sr * 0.35)
                tt = np.arange(m) / sr
                snd = (0.4 * g * np.sin(2 * np.pi * f0 * tt * (1 - 0.3 * tt)) * np.exp(-tt / 0.09)).astype(np.float32)
                snd[:int(sr * 0.012)] += burst(12, 0.004, 2, 0.12 * g)[:int(sr * 0.012)]
            elif kind == "sweep":                              # the broom's scratch
                snd = burst(300, 0.12, 1, 0.07 * g)
            elif kind == "crackle":
                snd = burst(25, 0.006, 1, 0.12 * g)
            elif kind == "bubble":
                m = int(sr * 0.08)
                tt = np.arange(m) / sr
                snd = (0.05 * g * np.sin(2 * np.pi * (300 + 900 * tt / 0.08) * tt) * np.exp(-tt / 0.03)).astype(np.float32)
            elif kind == "rustle":                             # paper
                snd = burst(240, 0.08, 1, 0.06 * g)
            elif kind == "scratch":                            # a pen on paper
                snd = burst(160, 0.05, 1, 0.03 * g)
            elif kind == "creak_short":
                m = int(sr * 0.7)
                tt = np.arange(m) / sr
                f = 240 + 90 * tt
                ph = 2 * np.pi * np.cumsum(f) / sr
                snd = (0.08 * g * (2 * ((ph / (2 * np.pi)) % 1.0) - 1) * np.exp(-tt * 2.5)).astype(np.float32)
            elif kind == "sip":
                snd = burst(260, 0.1, 4, 0.06 * g)
            elif kind == "breath":                             # a sleeper's slow breath
                snd = burst(1400, 0.6, 80, 0.035 * g)
            elif kind == "door":                               # a slow wooden creak
                m = int(sr * 1.6)
                tt = np.arange(m) / sr
                f = 180 + 70 * np.sin(2 * np.pi * 0.7 * tt) + 40 * tt
                ph = 2 * np.pi * np.cumsum(f) / sr
                saw = (2 * ((ph / (2 * np.pi)) % 1.0) - 1) * (0.6 + 0.4 * (np.sin(2 * np.pi * 23 * tt) > 0))
                snd = (0.12 * saw * np.minimum(1, tt / 0.15) * np.exp(-tt * 0.8)).astype(np.float32)
            else:
                continue
            j = min(n, i + len(snd))
            out[i:j] += snd[: j - i]
        return out

    def foley_wav(self, path, sr=44100):
        n = int((self.duration + 0.5) * sr)
        f = np.clip(self.foley(n, sr), -1, 1)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", path],
                       input=f.astype(np.float32).tobytes(), check=True)
        return path

    def audio_track(self, path):
        n = int((self.duration + 0.5) * AUDIO_SR)
        mix = np.zeros(n, np.float32)
        if self.spec.get("foley", True):
            try:
                mix += self.foley(n, AUDIO_SR)
            except Exception:
                pass
        for ln in self.lines:
            if not ln["audio"]:
                continue
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", ln["audio"], "-ac", "1", "-ar", str(AUDIO_SR), "-f", "f32le", "-"],
                                 capture_output=True, check=True).stdout
            a = np.frombuffer(raw, np.float32)
            i = int(ln["t0"] * AUDIO_SR)
            mix[i:i + len(a)] += a[: max(0, n - i)]
        mix = np.clip(mix, -1, 1)
        pcm = (mix * 32767).astype(np.int16).tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(AUDIO_SR), "-ac", "1", "-i", "-", path], input=pcm,
                       check=True)
        return path


def subtitle_maker(scene, font_path, size_frac=0.045):
    from PIL import Image, ImageDraw, ImageFont
    cache = {}
    try:
        from fontTools.ttLib import TTFont
        cmap = set(TTFont(font_path).getBestCmap().keys())
    except Exception:
        cmap = None
    font = ImageFont.truetype(font_path, int(scene.H * size_frac) if scene.W > scene.H else int(scene.W * 0.06),
                              layout_engine=ImageFont.Layout.RAQM)

    def pages_for(ln):
        """a long line is shown in pages of two rows, each page for its share of the spoken time"""
        name = "কথক" if ln.get("narrator") else (getattr(scene, "names", {}).get(ln["who"]) or CH.get(ln["who"])["name_bn"])
        txt = ln["text"]
        if cmap is not None:                               # characters the Bengali font cannot draw become spaces
            txt = "".join(c if (ord(c) in cmap or c == " ") else " " for c in txt)
            txt = " ".join(txt.split())
        probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        words, rows, cur = txt.split(" "), [], ""
        for w in words:
            test = (cur + " " + w).strip()
            if probe.textlength(test, font=font) > scene.W * 0.86 and cur:
                rows.append(cur)
                cur = w
            else:
                cur = test
        rows.append(cur)
        groups = [rows[i:i + 2] for i in range(0, len(rows), 2)] or [[""]]
        nf = font.font_variant(size=int(font.size * 0.78))
        if cmap is not None and any(ord(ch) not in cmap and not ch.isspace() for ch in name):   # a name in English letters
            latin = next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                                      "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf") if os.path.exists(f)), None)
            nf = ImageFont.truetype(latin, nf.size) if latin else ImageFont.load_default(size=nf.size)
        out = []
        for g in groups:
            im = Image.new("RGBA", (scene.W, int(scene.H * 0.24)), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            y = 4
            nw = d.textlength(name, font=nf)                 # the speaker's name, in yellow, above
            d.text(((scene.W - nw) / 2, y), name, font=nf, fill=(255, 214, 80, 255), stroke_width=3, stroke_fill=(20, 12, 8, 255))
            y += int(nf.size * 1.3)
            for l_ in g:
                tw = d.textlength(l_, font=font)
                d.text(((scene.W - tw) / 2, y), l_, font=font, fill=(255, 255, 255, 255), stroke_width=4,
                       stroke_fill=(20, 12, 8, 255))
                y += int(font.size * 1.35)
            out.append((sum(len(x) for x in g) + 1, np.array(im)))
        return out

    def apply(img, t):
        ln = next((l for l in scene.lines if l["t0"] <= t < l["t1"] + 0.2), None)
        if not ln:
            return img
        key = (ln["t0"], ln["text"])
        if key not in cache:
            cache[key] = pages_for(ln)
        pages = cache[key]
        total = sum(n for n, _ in pages)
        u = max(0.0, min(0.999, (t - ln["t0"]) / max(0.1, ln["t1"] - ln["t0"]))) * total
        ov = pages[-1][1]
        for n, im_ in pages:
            if u < n:
                ov = im_
                break
            u -= n
        h = ov.shape[0]
        y0 = img.shape[0] - h - int(scene.H * 0.03)
        a = ov[:, :, 3:4] / 255.0
        region = img[y0:y0 + h]
        region[:] = (region * (1 - a) + ov[:, :, 2::-1] * a).astype(np.uint8)
        return img
    return apply


def render(spec, out_path, work_dir=None, log=print, chunk_sec=10.0):
    """render a scene to MP4 (H.264 + AAC). Rendering goes in chunks saved to work_dir, so an interrupted job resumes
    where it stopped (finished chunks with the same scene hash are reused)."""
    sc = Scene(spec)
    work_dir = work_dir or os.path.splitext(out_path)[0] + "_work"
    os.makedirs(work_dir, exist_ok=True)
    h = hashlib.sha1(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    bg = None if sc.world is not None else BG.LOCATIONS[spec.get("location", "village_courtyard")]()
    font = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "NotoSansBengali-Bold.ttf")
    subs = subtitle_maker(sc, font) if spec.get("subtitles", True) and os.path.exists(font) else None
    n = int(round(sc.duration * sc.fps))
    per = int(chunk_sec * sc.fps)
    files = []
    status = {"scene_hash": h, "frames": n, "chunks": [], "duration": sc.duration}
    for k in range(0, n, per):
        cf = os.path.join(work_dir, f"chunk_{h}_{k // per:04d}.mp4")
        files.append(cf)
        if os.path.exists(cf) and os.path.getsize(cf) > 1000:
            status["chunks"].append({"file": cf, "reused": True})
            # the performances are stateful (springs): run the skipped frames quickly without drawing
            for f in range(k, min(n, k + per)):
                for cid in sc.order:
                    sc.perf[cid].state(f / sc.fps, sc)
            continue
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{sc.W}x{sc.H}",
                              "-r", str(sc.fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                              "-pix_fmt", "yuv420p", cf + ".part.mp4"], stdin=subprocess.PIPE)
        for f in range(k, min(n, k + per)):
            p.stdin.write(sc.render_frame(f / sc.fps, bg, subs).tobytes())
        p.stdin.close()
        p.wait()
        os.replace(cf + ".part.mp4", cf)
        status["chunks"].append({"file": cf, "reused": False})
        log(f"  chunk {k // per + 1}/{(n + per - 1) // per} done")
    lst = os.path.join(work_dir, f"list_{h}.txt")
    with open(lst, "w") as f:
        for cf in files:
            f.write(f"file '{os.path.abspath(cf)}'\n")
    aud = sc.audio_track(os.path.join(work_dir, f"audio_{h}.wav"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", aud, "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "128k", "-shortest", "-movflags", "+faststart", out_path], check=True)
    status["out"] = out_path
    status["lines"] = [{k_: v for k_, v in ln.items() if k_ != "audio"} for ln in sc.lines]
    with open(os.path.splitext(out_path)[0] + "_status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1, default=float)
    return status, sc



def _open_sky(rgb, loc, spec):
    from tvtoon import ambient as _AM
    return _AM.open_sky(rgb, loc, spec)
