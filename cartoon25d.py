"""TRUE 2.5D ILLUSTRATED CARTOON ENGINE (zero-cost, story-matched Bengali horror animation).

Turns every story-matched illustrated cartoon scene (made with the free Cloudflare cast reference + per-scene
prompts) into a genuine multi-layer 2.5D animated cartoon clip:

  * 3-plane 2.5D parallax depth:
      1. Far Background (cleanly inpainted behind the character, moves slowest at 0.62x)
      2. Midground Depth & Volumetric Fog/Light (moves at 0.90x, separating behind the character)
      3. Foreground Illustrated Character(s) (soft-feathered cut-out, moves fastest at 1.38x)
     For pure scenery / empty corridor shots, applies a smooth 2.5D perspective depth-field warp.
  * Story-driven character motion & acting (pivoted from the feet so feet stay planted):
      breathing, subtle weight sway, audio-driven dialogue emphasis, story action verbs
      (walk, run, recoil, tremble, loom, ghost float), plus natural blinking & audio lip-sync
      whenever a clear face is detected.
  * Story-matched animated weather & lighting:
      dual-depth falling rain streaks, counter-drifting foreground/background fog, flickering warm
      oil-lamp / lantern glow, glowing fireflies or cremation embers, lightning flashes & jump-scare
      camera punch + ghost-face flash.
  * Dynamic 2.5D camera choreography:
      establishing dolly-in, lateral 2.5D parallax pan, dramatic close-up push on dialogue/scares,
      low-angle vertical reveal, handheld tension drift, and clean cross-fades between shots.

Zero paid APIs: uses only numpy, OpenCV, PIL, optional rembg/animate, and ffmpeg.
"""
import math
import os
import re
import subprocess
import wave

import cv2
import numpy as np
from PIL import Image

CARTOON25D_STYLE = (
    "realistic cinematic 2D painted Bengali horror drama illustration, prestige graphic novel and animated film still, "
    "natural realistic Indian Bengali facial proportions and authentic human expressions, rich painterly brushwork with refined dark ink contours, "
    "dramatic chiaroscuro cinematic lighting, deep midnight blue shadows with warm glowing brass lantern and rim light, "
    "authentic rural and vintage West Bengal architecture, clothing and props naturally integrated in the scene, "
    "cinematic depth of field, atmospheric realism, NOT goofy cartoon, NOT chibi, NOT flat vector, "
    "eerie suspenseful horror mood, not gory, no blood, no gore, no text, no letters, no watermark"
)

CARTOON25D_THUMB_STYLE = (
    "realistic cinematic 2D painted Bengali horror drama poster illustration, prestige graphic novel film art, "
    "natural realistic expressive Indian Bengali face, dramatic warm lantern light and cold midnight blue moonlight, "
    "rich painterly shadows, NOT goofy cartoon, no text, no letters, no watermark"
)

_LAYER_CACHE = {}
_CACHE_MAX = 18
_FX_CACHE = {}


def active(env_fn):
    """Realistic Cinematic Painted 2.5D Engine: active by default unless CARTOON_25D=0 or ANIM_MODE is cutout/cartoon/tvtoon."""
    if (env_fn("CARTOON_25D") or "").strip() == "0":
        return False
    am = (env_fn("ANIM_MODE") or "").strip().lower()
    return am in ("", "cartoon25d", "cinematic", "character")


# ------------------------------------------------------------------ story environment & motion analysis
def detect_weather(place="", ambience=None, mood="creepy", texts=None):
    """Parse place, ambience, mood, and spoken lines (Bengali/Hindi/English) for matching 2.5D weather/light."""
    hay = " ".join(
        [str(place or ""), str(mood or "")]
        + [str(x) for x in (ambience or [])]
        + [str(x) for x in (texts or [])[:6]]
    ).lower()
    storm = any(w in hay for w in ("storm", "thunder", "lightning", "ঝড়", "বাজ", "तूफान", "बिजली"))
    rain = storm or any(w in hay for w in ("rain", "monsoon", "drizzle", "বৃষ্টি", "বর্ষা", "बारिश"))
    indoor = any(w in hay for w in (
        "room", "inside", "interior", "house", "flat", "hostel", "hospital", "morgue", "hall", "kitchen",
        "office", "corridor", "cabin", "compartment", "library", "studio", "bedroom", "ward",
        "ঘর", "ভেতর", "ভিতর", "বাড়ি", "ফ্ল্যাট", "হাসপাতাল", "মর্গ", "কামরা", "দরজা", "कमरा", "घर", "अस्पताल",
    ))
    embers = any(w in hay for w in (
        "cremation", "burning ghat", "shmashan", "shoshan", "pyre", "fire", "ash", "furnace", "kiln",
        "শ্মশান", "চিতা", "আগুন", "ভাটা", "ছাই", "श्मशान", "चिता", "आग",
    ))
    fireflies = (not indoor) and (not rain) and any(w in hay for w in (
        "village", "pond", "ghat", "river", "bamboo", "forest", "jungle", "tree", "field", "banyan", "garden",
        "গ্রাম", "পুকুর", "ঘাট", "নদী", "বাঁশ", "জঙ্গল", "বন", "গাছ", "মাঠ", "गाँव", "जंगल", "नदी", "तालाब",
    ))
    lantern = any(w in hay for w in (
        "lantern", "lamp", "candle", "diya", "torch", "flame", "hurricane", "hariken", "prodip",
        "হারিকেন", "লণ্ঠন", "প্রদীপ", "মোমবাতি", "আলো", "লালটে", "दीया", "लालटेन", "मोमबत्ती",
    )) or indoor
    fog_words = any(w in hay for w in (
        "fog", "mist", "smoke", "haze", "river", "ghat", "hill", "winter", "kartik", "poush", "night",
        "কুয়াশা", "ধোঁয়া", "নদী", "পাহাড়", "শীত", "কার্তিক", "পৌষ", "কোহরা", "धुंध",
    ))
    fog = 0.0 if (indoor and not fog_words) else (0.75 if fog_words else (0.55 if mood in ("creepy", "tense", "scare") else 0.30))
    if indoor and fog > 0.35:
        fog = 0.32
    day = any(w in hay for w in ("morning", "noon", "sunlight", "sunny", "daylight", "সকাল", "দুপুর", "সুबह", "दोपहर"))
    night = (not day) or any(w in hay for w in ("night", "midnight", "dark", "dusk", "evening", "রাত", "অন্ধকার", "সন্ধ্যা", "रात", "अँधेरा"))
    if os.environ.get("C25D_KIDS") == "1":                      # (13 Dec 2026) the children's cartoon: a bright
        haze = any(w in hay for w in ("fog", "mist", "smoke", "কুয়াশা", "ধোঁয়া", "कोहरा", "धुंध"))   # day unless the
        fog = 0.28 if haze else 0.0                               # story says night; mist only when it is named
        night = any(w in hay for w in ("night", "midnight", "rat ", "রাত", "रात", "অন্ধকার", "अँधेरा"))
        embers = embers and not night
    return {
        "rain": rain and not indoor,
        "storm": storm,
        "fog": fog,
        "lantern": lantern,
        "fireflies": fireflies and night,
        "embers": embers,
        "night": night,
        "indoor": indoor,
    }


def detect_motion(text="", action="", emotion="", speaker="", ghost_names=(), revealed=True):
    """Map story action/text/emotion into a restrained, realistic 2.5D foreground motion verb.
    Unrevealed characters NEVER float or turn semi-transparent."""
    hay = f"{action or ''} {text or ''}".lower()
    emo = str(emotion or "").lower()
    spk = str(speaker or "").lower()
    is_ghost = bool(revealed) and (
        any(g and g.lower() in spk for g in (ghost_names or ()))
        or any(w in hay for w in ("float", "hover", "spirit", "shadowy figure", "ভাস", "শূন্যে", "আত্মা", "ছায়ামূর্তি"))
    )
    if is_ghost and any(w in hay for w in ("float", "hover", "drift", "glide", "ভাস", "শূন্যে")):
        return "ghost_float"
    if any(w in hay for w in ("run", "flee", "rush", "sprint", "chase", "দৌড়", "ছুট", "পালা", "भाग", "दौड़")):
        return "run"
    if any(w in hay for w in ("walk", "step", "approach", "enter", "come closer", "move toward", "হাঁট", "এগিয়ে", "ঢুক", "পা বাড়", "चल", "कदम")):
        return "walk"
    if any(w in hay for w in ("step back", "recoil", "flinch", "freeze", "stumble", "পিছিয়ে", "চমকে", "সরে", "पीछे हट")):
        return "recoil"
    if emo in ("scared", "shout", "crying") or any(w in hay for w in ("trembl", "shiver", "shak", "কাঁপ", "থরথর", "काँप")):
        return "tremble"
    if is_ghost or emo in ("eerie", "angry"):
        return "loom"
    return "idle"


# ------------------------------------------------------------------ audio envelope (pure WAV + ffmpeg fallback)
def _scene_fade():
    v = os.environ.get("C25D_SCENE_FADE")
    if v is not None:
        return v != "0"
    return os.environ.get("C25D_KIDS", "0") != "1"


def _nearest_fill(bgr, hole):
    """fill the hole with the colour of the nearest painted pixel beside it, then soften only inside the hole -
    a painted wall / sky / path stays its own clean colour behind the person (no blurred glow)"""
    import cv2
    src = ~hole
    if not src.any():
        return bgr
    _, lab = cv2.distanceTransformWithLabels(hole.astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(src)
    table = np.zeros((int(lab.max()) + 1, 3), np.uint8)
    table[lab[ys, xs]] = bgr[ys, xs]
    out = bgr.copy()
    out[hole] = table[lab[hole]]
    sm = cv2.GaussianBlur(out, (0, 0), 3.0)
    out[hole] = sm[hole]
    return out


def voice_envelope(wav_path, fps):
    """Per-frame normalized speech loudness (0..1) from the scene's audio file."""
    if not wav_path or not os.path.exists(wav_path):
        return np.zeros(1, dtype=np.float32)
    a = None
    sr = 44100
    try:
        with wave.open(wav_path, "rb") as w:
            sr = w.getframerate()
            ch = w.getnchannels()
            sw = w.getsampwidth()
            raw = w.readframes(w.getnframes())
            if sw == 2:
                arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                if ch > 1:
                    arr = arr.reshape(-1, ch).mean(axis=1)
                a = arr
    except Exception:
        a = None
    if a is None:
        try:
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", wav_path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                capture_output=True, check=True,
            ).stdout
            sr = 16000
            a = np.frombuffer(raw, dtype=np.float32)
        except Exception:
            return np.zeros(1, dtype=np.float32)
    if len(a) < 10:
        return np.zeros(1, dtype=np.float32)
    hop = max(1, int(round(sr / float(fps))))
    n = max(1, len(a) // hop)
    rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1))
    ref = float(np.percentile(rms, 95)) if n > 4 else float(rms.max())
    if ref < 1e-4:
        return np.zeros(n, dtype=np.float32)
    env = np.clip((rms / ref - 0.08) / 0.92, 0.0, 1.0)
    # smooth slightly across 3 frames for organic mouth/body motion
    if len(env) >= 3:
        env = np.convolve(env, np.array([0.25, 0.5, 0.25], dtype=np.float32), mode="same")
    return env.astype(np.float32)


def audio_duration(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        pass
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True,
    ).stdout.strip()
    return float(out or 0.0)


# ------------------------------------------------------------------ 3-plane 2.5D layer splitter
def _textures(W, H):
    key = (W, H)
    if key in _FX_CACHE:
        return _FX_CACHE[key]
    rnd = np.random.default_rng(2501)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2.0) / (W / 2.0)) ** 2 + ((yy - H / 2.0) / (H / 2.0)) ** 2)
    vig = np.clip(1.12 - 0.44 * (r ** 1.65), 0.34, 1.0)[..., None].astype(np.float32)
    grain = [
        cv2.GaussianBlur((rnd.standard_normal((H, W)) * 3.8).astype(np.float32), (0, 0), 0.7)[..., None]
        for _ in range(6)
    ]
    fog1 = cv2.resize(rnd.uniform(0, 1, (10, 22)).astype(np.float32), (W * 2, H), interpolation=cv2.INTER_CUBIC)
    fog1 = cv2.GaussianBlur(fog1, (0, 0), 27)
    fog1 = np.clip((fog1 - fog1.min()) / (fog1.max() - fog1.min() + 1e-6), 0.0, 1.0)
    fog2 = cv2.resize(rnd.uniform(0, 1, (8, 18)).astype(np.float32), (W * 2, H), interpolation=cv2.INTER_CUBIC)
    fog2 = cv2.GaussianBlur(fog2, (0, 0), 33)
    fog2 = np.clip((fog2 - fog2.min()) / (fog2.max() - fog2.min() + 1e-6), 0.0, 1.0)
    # lower-screen fade for ground mist in front of character legs
    low_band = np.clip((yy - H * 0.48) / (H * 0.52), 0.0, 1.0) ** 1.35
    # warm radial lantern mask
    lx, ly = W * 0.52, H * 0.58
    lr = np.sqrt(((xx - lx) / (W * 0.45)) ** 2 + ((yy - ly) / (H * 0.55)) ** 2)
    lantern = np.clip(1.0 - lr, 0.0, 1.0) ** 2.2
    # fireflies / embers seed positions
    n_p = 28
    px = rnd.uniform(0.05 * W, 0.95 * W, n_p).astype(np.float32)
    py = rnd.uniform(0.18 * H, 0.92 * H, n_p).astype(np.float32)
    ps = rnd.uniform(0.6, 1.8, n_p).astype(np.float32)
    pp = rnd.uniform(0, 2 * math.pi, n_p).astype(np.float32)
    # depth ramp for midground band (bottom 45% soft feathered)
    mid_mask = np.clip((yy - H * 0.52) / (H * 0.16), 0.0, 1.0).astype(np.float32)
    _FX_CACHE[key] = {
        "vig": vig, "grain": grain, "fog1": fog1, "fog2": fog2, "low_band": low_band,
        "lantern": lantern[..., None].astype(np.float32), "mid_mask": mid_mask,
        "particles": (px, py, ps, pp),
    }
    return _FX_CACHE[key]


def _clean_alpha(alpha_u8):
    """Drop tiny stray speckles and soften the cutout edge for clean 2.5D compositing."""
    bw = (alpha_u8 > 120).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    if n > 2:
        total = int(bw.sum())
        keep = np.zeros_like(bw)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] >= max(250, int(0.015 * total)):
                keep[labels == i] = 1
        alpha_u8 = np.where(keep > 0, alpha_u8, 0).astype(np.uint8)
    return cv2.GaussianBlur(alpha_u8, (0, 0), 1.3)


def _fallback_cutout(rgb):
    """Fast OpenCV center-foreground GrabCut fallback if rembg is unavailable (returns mask or None)."""
    h, w = rgb.shape[:2]
    try:
        small = cv2.resize(rgb, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        sh, sw = small.shape[:2]
        mask = np.zeros((sh, sw), np.uint8)
        rect = (int(sw * 0.14), int(sh * 0.06), int(sw * 0.72), int(sh * 0.90))
        bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), mask, rect, bgd, fgd, 2, cv2.GC_INIT_WITH_RECT)
        fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
        part = (fg > 128).mean()
        if 0.05 <= part <= 0.56:
            return cv2.resize(fg, (w, h), interpolation=cv2.INTER_LINEAR)
    except Exception:
        pass
    return None


def split_25d_layers(img_path, W, H, cutout_fn=None):
    """Load an illustrated scene and split it into 3 depth planes (far BG, midground, foreground character)."""
    key = (img_path, W, H)
    if key in _LAYER_CACHE:
        return _LAYER_CACHE[key]
    if len(_LAYER_CACHE) >= _CACHE_MAX:
        _LAYER_CACHE.pop(next(iter(_LAYER_CACHE)))

    pic = Image.open(img_path).convert("RGB").resize((W, H), Image.LANCZOS)
    rgb = np.array(pic)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    alpha = None
    if cutout_fn is not None:
        try:
            alpha = cutout_fn(pic, W, H)
        except Exception:
            alpha = None
    if alpha is None:
        try:
            from rembg import remove, new_session
            if "_rembg_sess" not in _FX_CACHE:
                try:
                    _FX_CACHE["_rembg_sess"] = new_session("isnet-general-use")
                except Exception:
                    _FX_CACHE["_rembg_sess"] = new_session("u2netp")
            m = remove(pic, session=_FX_CACHE["_rembg_sess"], only_mask=True).convert("L").resize((W, H))
            alpha = np.array(m)
        except Exception:
            alpha = _fallback_cutout(rgb)

    d = {"bg": bgr, "has_fg": False, "cx": W * 0.5, "head_y": H * 0.36, "feet_y": H * 0.92, "faces": []}
    if alpha is not None:
        alpha = _clean_alpha(alpha)
        cov = float((alpha > 128).mean())
        if 0.025 <= cov <= 0.68:
            if os.environ.get("C25D_CLEAN_HOLE", "1") != "0":
                # (14 Dec 2026, owner: "majhe majhe background er modhye boro cartoon er chaya") the old hole was 13 px
                # wider than the person and filled with a blurred half-size smear - a pale person-shaped glow showed
                # round him. Now: a tight hole, filled at full size with the nearest painted colours (crisp, no glow).
                hole = cv2.dilate((alpha > 36).astype(np.uint8) * 255, np.ones((9, 9), np.uint8))
                bg_clean = _nearest_fill(bgr, hole > 0)
                soft_hole = cv2.GaussianBlur(hole.astype(np.float32) / 255.0, (0, 0), 1.5)[..., None]
                bg_clean = np.clip(bgr * (1.0 - soft_hole) + bg_clean * soft_hole, 0, 255).astype(np.uint8)
            else:
                hole = cv2.dilate((alpha > 36).astype(np.uint8) * 255, np.ones((27, 27), np.uint8))
                sm_bgr = cv2.resize(bgr, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
                sm_hole = cv2.resize(hole, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)
                inp = cv2.inpaint(sm_bgr, sm_hole, 9, cv2.INPAINT_TELEA)
                bg_clean = cv2.resize(inp, (W, H), interpolation=cv2.INTER_CUBIC)
                soft_hole = cv2.GaussianBlur(hole.astype(np.float32) / 255.0, (0, 0), 4.0)[..., None]
                bg_clean = np.clip(bgr * (1.0 - soft_hole) + cv2.GaussianBlur(bg_clean, (0, 0), 2.5) * soft_hole, 0, 255).astype(np.uint8)

            ys, xs = np.nonzero(alpha > 128)
            y0, y1 = int(ys.min()), int(ys.max())
            d.update(
                bg=bg_clean,
                has_fg=True,
                fg=bgr.astype(np.float32),
                fg_rgb=rgb.astype(np.float32),
                fg_a=(alpha.astype(np.float32) / 255.0),
                cx=float(xs.mean()),
                head_y=float(y0 + 0.25 * (y1 - y0)),
                feet_y=float(y1),
                bbox=(int(xs.min()), y0, int(xs.max()), y1),
            )
            # Detect faces via animate.py if present in the repo
            try:
                import animate
                faces = animate.find_faces(np.ascontiguousarray(rgb))
                d["faces"] = sorted(faces, key=lambda f_: -f_.get("mouth", [0, 0, 0])[2])
            except Exception:
                d["faces"] = []
    try:                                                        # (2 Dec 2026) the painting's real depth + its light
        import depth25d as DZ
        d["depth"] = DZ.depth_map(cv2.cvtColor(d["bg"], cv2.COLOR_BGR2RGB), key=key)
        d["light"] = DZ.light_source(d["bg"])
    except Exception:
        d["depth"], d["light"] = None, None
    _LAYER_CACHE[key] = d
    return d


# ------------------------------------------------------------------ 2.5D shot planner
def plan_25d_shots(segments, total, talk=None, mood="creepy"):
    """Split scene segments into varied 2.5D camera shots: [(img, st, en, kind)]."""
    segs = []
    for k, (img, st) in enumerate(segments):
        en = segments[k + 1][1] if k + 1 < len(segments) else total
        if segs and segs[-1][0] == img:
            segs[-1] = (img, segs[-1][1], en)
        else:
            segs.append((img, st, en))
    talk = talk or []
    out = []
    cycle = ("establish_dolly", "parallax_lr", "dramatic_closeup", "parallax_rl", "low_rise")
    for si, (img, st, en) in enumerate(segs):
        d = max(0.2, en - st)
        parts = 1 if d < 5.5 else (2 if d < 11.5 else 3)
        for p in range(parts):
            a = st + d * p / parts
            b = st + d * (p + 1) / parts
            mid_t = 0.5 * (a + b)
            active_talk = next((tl for tl in talk if tl[0] <= mid_t < tl[1]), None)
            emo = str(active_talk[3] if active_talk and len(active_talk) > 3 else "").lower()
            is_dialogue = bool(active_talk and not active_talk[2])
            if emo in ("scared", "shout", "crying", "angry") or (mood == "scare" and p == parts - 1):
                kind = "dramatic_closeup"
            elif si == 0 and p == 0:
                kind = "establish_dolly"
            elif is_dialogue and p % 2 == 1:
                kind = "dramatic_closeup"
            else:
                kind = cycle[(si + p) % len(cycle)]
            out.append((img, a, b, kind))
    return out


# ------------------------------------------------------------------ 2.5D weather & lighting layers
def _draw_rain(frame, W, H, f, storm=False):
    """Dual-depth diagonal cartoon rain streaks (fast foreground drops + subtle far drops)."""
    rng = np.random.default_rng(7000 + f)
    overlay = np.zeros((H, W, 3), dtype=np.uint8)
    n_far = 65 if storm else 40
    n_near = 35 if storm else 22
    for n_, length, thick, col in ((n_far, 22, 1, (170, 185, 200)), (n_near, 46, 2, (215, 228, 240))):
        xs = rng.integers(0, W, n_)
        ys = rng.integers(0, H, n_)
        dx = -int(length * (0.28 if storm else 0.18))
        for x, y in zip(xs, ys):
            cv2.line(overlay, (int(x), int(y)), (int(x) + dx, int(y) + length), col, thick, cv2.LINE_AA)
    return frame + overlay.astype(np.float32) * (0.38 if storm else 0.28)


def _draw_particles(frame, W, H, sec, tex, embers=False):
    """Glowing fireflies (village/jungle night) or rising red-amber embers (cremation/fire)."""
    px, py, ps, pp = tex["particles"]
    overlay = np.zeros((H, W, 3), dtype=np.float32)
    col = (35.0, 125.0, 255.0) if embers else (95.0, 235.0, 215.0)
    for x0, y0, spd, ph in zip(px, py, ps, pp):
        if embers:
            x = int((x0 + 26.0 * math.sin(sec * 1.4 * spd + ph)) % W)
            y = int((y0 - sec * 55.0 * spd) % H)
            glow = 0.55 + 0.45 * math.sin(sec * 6.0 * spd + ph)
            rad = 2 if spd < 1.2 else 3
        else:
            x = int((x0 + 38.0 * math.sin(sec * 0.7 * spd + ph)) % W)
            y = int((y0 + 24.0 * math.cos(sec * 0.9 * spd + ph)) % H)
            glow = max(0.0, math.sin(sec * 2.2 * spd + ph)) ** 2
            rad = 3 if spd < 1.3 else 4
        if glow > 0.15:
            cv2.circle(overlay, (x, y), rad + 3, tuple(c * 0.35 * glow for c in col), -1, cv2.LINE_AA)
            cv2.circle(overlay, (x, y), rad, tuple(c * glow for c in col), -1, cv2.LINE_AA)
    return frame + overlay


def _fog_slice(fog_tex, W, off):
    off = int(off) % W
    sl = fog_tex[:, off : off + W]
    if sl.shape[1] < W:
        sl = np.concatenate([sl, fog_tex[:, : W - sl.shape[1]]], axis=1)
    return sl


# ------------------------------------------------------------------ single 2.5D frame renderer
_WALKERS = {}


def _walk_layer(packs, img, verb, sec, talk, W, H):
    """(7 Dec 2026) the walking person for this frame: during a walk / run line of a painting with a checked pose
    pack she walks (distance-aware, walk-in-place when the space is used up, eased start and stop on a contact pose);
    after a walk line in the same clip she stands where she stopped, settled and breathing (no jump back to the
    painted spot). Otherwise None (the usual scene)."""
    if not packs or img not in packs:
        return None
    try:
        import walkcycle as WC
        if not WC.on():
            return None
        import threading
        key = (packs[img], threading.get_ident())             # parallel clips never share a walker
        wk = _WALKERS.get(key)
        if wk is None or sec < wk.last_t - 1e-6:               # a new clip starts its own walker
            P = WC.load_pack(packs[img])
            if P.get("engine_test") and os.environ.get("WALK_ENGINE_TEST") != "1":
                return None                                    # an engine-test pack is never used in production
            if P.get("v") != 2:
                if verb not in ("walk", "run"):
                    return None
                line = next((tl for tl in talk if tl[0] <= sec < tl[1]), None)
                if line is None:
                    return None
                return WC.frame_layer(P, sec - line[0], max(0.5, line[1] - line[0]), W, H, run=(verb == "run"))
            wk = WC.Walker(P, W, H)
            _WALKERS[key] = wk
        wk.last_t = sec
        line = None
        if verb in ("walk", "run"):
            tl = next((tl for tl in talk if tl[0] <= sec < tl[1]), None)
            if tl is not None:
                line = (float(tl[0]), float(tl[1]))
        r = wk.at(sec, line, run=(verb == "run"))
        if r is None:
            return None
        return r[0], r[1], r[2]
    except Exception:
        return None


TRACE = None                    # (tests) a list -> every frame's camera + person transform is recorded


def _lock_on():
    """(7 Dec 2026) registration lock - the cut-out person moves with the painted ground under its feet (no float /
    drift / extra zoom; no whole-picture bob while speaking). C25D_LOCK=1 on, =0 off; unset = on together with the
    acting test (C25D_ACT=1), otherwise the old look (production unchanged until the owner says so)."""
    v = os.environ.get("C25D_LOCK") or os.environ.get("HORROR_GROUND_LOCK")     # (the owner's flag name too)
    if v is not None and v != "":
        return v == "1"
    return (os.environ.get("C25D_ACT") or os.environ.get("HORROR_FACIAL_ANIMATION")) == "1"


def render_frame_25d(
    L, W, H, f, sec, t_norm, shot_kind, mood, wx, tex,
    flicker_val=0.0, mouth=0.0, blink=0.0, shape="a", gaze=(0.0, 0.0),
    speaking=False, emo="", motion_verb="idle", jump_dt=None, flash_on=False,
    ghost_face=None, direction=1, animate_mod=None, impact_dt=None, act_ctx=None, walk_layer=None,
):
    """Render one full 2.5D multi-plane animated cartoon frame (float32 BGR -> uint8 BGR)."""
    ease = 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, t_norm)))
    cx, head_y, feet_y = L["cx"], L["head_y"], L["feet_y"]

    # Camera shake (handheld horror tension + jump scare jolt)
    shx = shy = 0.0
    if mood in ("tense", "scare"):
        shx += 2.0 * math.sin(sec * 5.8) + 1.1 * math.sin(sec * 10.7 + 1.2)
        shy += 1.4 * math.cos(sec * 4.9)
    if jump_dt is not None and 0.0 <= jump_dt < 0.7:
        amp = 13.0 * (1.0 - jump_dt / 0.7)
        shx += amp * math.sin(jump_dt * 75.0)
        shy += amp * 0.7 * math.cos(jump_dt * 62.0)
    if impact_dt is not None and 0.0 <= impact_dt < 0.4:         # (2 Dec 2026) a thump in the sound jolts the camera
        amp = 6.0 * (1.0 - impact_dt / 0.4)
        shx += amp * math.sin(impact_dt * 80.0)
        shy += amp * 0.8 * math.cos(impact_dt * 70.0)
    try:
        import depth25d as DZ
    except Exception:
        DZ = None
    dep = L.get("depth") if (DZ is not None and DZ.on("C25D_DEPTH")) else None
    try:                                                        # (6 Dec 2026) the painting and the person live
        import alive25d as AL
    except Exception:
        AL = None
    bgsrc = L["bg"]
    if AL is not None and AL.on():
        try:
            AL.prepare(L, seed=int(L.get("cx", 0)) + int(L.get("feet_y", 0)) + 7, night=bool(wx.get("night")),
                       wind=1.2 if wx.get("storm") else 0.75 if wx.get("rain") else 0.45)
            bgsrc = AL.background(L, sec)
        except Exception:
            bgsrc = L["bg"]

    # 2.5D Camera Choreography (pan + dolly zoom)
    if shot_kind == "static":                                   # (tests) a camera that does not move at all
        fx, fy = W * 0.5, H * 0.5
        bz = 1.06
        pan_x = pan_y = 0.0
        focus_pull = 0.0
    elif shot_kind == "dramatic_closeup":
        fx, fy = cx, head_y
        bz = 1.26 + 0.12 * ease
        pan_x = direction * (ease - 0.5) * 18.0
        pan_y = -6.0 * ease
        focus_pull = 1.0
    elif shot_kind == "parallax_lr":
        fx, fy = W * 0.5, H * 0.5
        bz = 1.08 + 0.05 * ease
        pan_x = (ease - 0.5) * 58.0
        pan_y = 0.0
        focus_pull = 0.0
    elif shot_kind == "parallax_rl":
        fx, fy = W * 0.5, H * 0.5
        bz = 1.08 + 0.05 * ease
        pan_x = -(ease - 0.5) * 58.0
        pan_y = 0.0
        focus_pull = 0.0
    elif shot_kind == "low_rise":
        fx, fy = cx, H * 0.56
        bz = 1.10 + 0.08 * ease
        pan_x = direction * (ease - 0.5) * 16.0
        pan_y = (0.5 - ease) * 34.0
        focus_pull = 0.45
    else:  # establish_dolly
        fx, fy = W * 0.5, H * 0.5
        bz = 1.04 + 0.09 * ease
        pan_x = direction * (ease - 0.5) * 28.0
        pan_y = -4.0 * ease
        focus_pull = 0.0

    if motion_verb in ("walk", "run") and os.environ.get("C25D_TRACK", "1") != "0" and walk_layer is None:
        pan_x -= direction * (ease - 0.5) * (36.0 if motion_verb == "walk" else 54.0)   # the camera tracks the walker
    if jump_dt is not None and 0.0 <= jump_dt < 0.45:
        bz += 0.14 * (1.0 - jump_dt / 0.45)

    # --- LAYER 1: Far Background (0.62x parallax) ---
    bg_z = bz
    Mb = cv2.getRotationMatrix2D((fx, fy), 0.0, bg_z)
    Mb[0, 2] += (W * 0.5 - fx) * (bg_z - 1.0) / bg_z * focus_pull + pan_x * 0.62 + shx * 0.85
    Mb[1, 2] += (H * 0.5 - fy) * (bg_z - 1.0) / bg_z * focus_pull + pan_y * 0.62 + shy * 0.85
    frame = cv2.warpAffine(bgsrc, Mb, (W, H), borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    dw = None
    if dep is not None:
        # (2 Dec 2026) TRUE depth parallax: every pixel moves by its own depth (near things past far things)
        dw = cv2.warpAffine(dep, Mb, (W, H), borderMode=cv2.BORDER_REFLECT)
        frame = DZ.parallax(frame, dw, (pan_x + shx) * 1.0, (pan_y + shy) * 0.8, (bz - 1.0) * 0.40, fx, fy)

    # --- LAYER 2: Midground Depth Band (0.90x parallax) + Background Volumetric Fog ---
    if dw is not None:
        pass                                                    # (the depth map already moves the near ground)
    elif not L["has_fg"]:
        # Pure scenery / empty room: synthesize lower-foreground perspective shift for real 2.5D depth
        Mm = cv2.getRotationMatrix2D((fx, fy), 0.0, bz * 1.035)
        Mm[0, 2] += (W * 0.5 - fx) * (bz - 1.0) / bz * focus_pull + pan_x * 1.15 + shx
        Mm[1, 2] += (H * 0.5 - fy) * (bz - 1.0) / bz * focus_pull + pan_y * 1.15 + shy
        mid_img = cv2.warpAffine(bgsrc, Mm, (W, H), borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        mm = tex["mid_mask"][..., None]
        frame = frame * (1.0 - mm) + mid_img * mm
    else:
        # Subtle midground ground shift behind the character
        Mm = cv2.getRotationMatrix2D((fx, fy), 0.0, bz * 1.018)
        Mm[0, 2] += (W * 0.5 - fx) * (bz - 1.0) / bz * focus_pull + pan_x * 0.90 + shx * 0.92
        Mm[1, 2] += (H * 0.5 - fy) * (bz - 1.0) / bz * focus_pull + pan_y * 0.90 + shy * 0.92
        mid_img = cv2.warpAffine(bgsrc, Mm, (W, H), borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        mm = (tex["mid_mask"] * 0.65)[..., None]
        frame = frame * (1.0 - mm) + mid_img * mm

    # Background fog behind the foreground character (depth separation!)
    if wx["fog"] > 0.05:
        fg1 = _fog_slice(tex["fog1"], W, sec * 19.0)
        if dw is not None and DZ.on("C25D_FOG3D"):             # thick far away, thin near the lens
            frame = DZ.depth_fog(frame, dw, fg1, wx["fog"] * 0.85)
        else:
            frame = frame + fg1[..., None] * np.array([34.0, 32.0, 28.0], np.float32) * (wx["fog"] * 0.85)

    if AL is not None:                                          # birds by day, bats at night (behind the person)
        try:
            frame = AL.sky(frame, L, sec, close=(shot_kind == "dramatic_closeup"))
        except Exception:
            pass

    # --- LAYER 3: Foreground Illustrated Character (1.38x parallax + story acting + face anim) ---
    if L["has_fg"]:
        src = L["fg"]
        ACT = None
        if act_ctx is not None:                                 # (7 Dec 2026) the face + body acting (act25d)
            try:
                import act25d as ACT
                if not ACT.on() or not ACT.analyse(L).get("ok"):
                    ACT = None
                else:
                    ACT.identify(L, act_ctx.get("cast_sheet"), act_ctx.get("cast_names"))
            except Exception:
                ACT = None
        if animate_mod is not None and L.get("faces") and ACT is None:
            try:
                clear_faces = [fc for fc in L["faces"] if fc.get("box", (0, 0, 0, 0))[2] >= 72]
                if clear_faces:
                    pic = animate_mod.draw_face(L["fg_rgb"], clear_faces, blink * 0.85, 0.0, "a", (gaze[0] * 0.5, gaze[1] * 0.5))
                    if os.environ.get("FACE_ANIM", "").strip() == "1" and mouth > 0.08:
                        pic = animate_mod.draw_face(pic, clear_faces[:1], 0.0, min(0.62, mouth * 0.65), shape)
                    src = cv2.cvtColor(np.clip(pic, 0, 255).astype(np.float32), cv2.COLOR_RGB2BGR)
            except Exception:
                src = L["fg"]


        # Restrained cinematic breathing & grounded posture (realistic drama feel, zero bouncy sticker)
        char_dx = 0.0
        char_dy = 0.0
        lock_ = _lock_on()                                     # (7 Dec 2026) the person stays ON the painted ground
        char_rot = 0.0 if lock_ else 0.18 * math.sin(sec * 0.90)
        char_scale = 1.0 if lock_ else 1.0 + 0.004 * math.sin(sec * 1.55)
        char_alpha = 1.0

        track_ = os.environ.get("C25D_TRACK", "1") != "0"     # (6 Dec 2026) the camera follows a walker -
        if walk_layer is not None:                             # (7 Dec 2026) REAL walking from the pose pack:
            src, cx = walk_layer[0], walk_layer[2]             # her own legs move, she travels; no fake bob
        elif motion_verb == "walk":                            # the person does not slide across the picture
            char_dx += direction * (ease - 0.5) * (4.0 if track_ else 14.0)
            char_dy -= abs(math.sin(sec * math.pi * 1.8)) * 3.0
            char_rot += 0.45 * math.sin(sec * math.pi * 1.8)
        elif motion_verb == "run":
            char_dx += direction * (ease - 0.5) * (6.0 if track_ else 20.0)
            char_dy -= abs(math.sin(sec * math.pi * 3.0)) * 5.0
            char_rot += 0.9 * math.sin(sec * math.pi * 3.0)
        elif motion_verb == "recoil":
            char_dx -= direction * 10.0 * ease
            char_scale -= 0.015 * ease
            char_rot -= direction * 0.6 * ease
        elif motion_verb == "ghost_float":
            char_dy -= 6.0 + 5.0 * math.sin(sec * 1.6)
            char_rot = 0.4 * math.sin(sec * 1.1)
            char_alpha = 0.88 + 0.08 * math.sin(sec * 2.2)
        elif motion_verb == "tremble":
            char_dx += 1.3 * math.sin(sec * 42.0)
            char_dy += 0.7 * math.cos(sec * 36.0)
        elif motion_verb == "loom":
            char_scale += 0.028 * ease
            char_dy -= 2.0 * ease

        if speaking and not lock_:                             # (the old whole-picture bob while speaking:
            char_dy -= 1.2 * mouth                             #  the cause of the 'floating' - off when locked)
            char_scale += 0.0035 * mouth
            char_rot += 0.18 * math.sin(sec * 4.8) * mouth

        pivot_x, pivot_y = cx, feet_y
        cam_px = Mb[0, 0] * pivot_x + Mb[0, 1] * pivot_y + Mb[0, 2]
        cam_py = Mb[1, 0] * pivot_x + Mb[1, 1] * pivot_y + Mb[1, 2]
        if True:
            # REGISTRATION LOCK: the person gets the camera of the ground under its own feet - the same zoom as the
            # painting, the same pan, the same shake, plus exactly the depth-parallax / mid-ground move that the
            # ground at the feet gets. Nothing slides, floats or zooms on its own; story motion (walk, recoil,
            # ghost float, tremble, loom) is still added on purpose.
            gx_, gy_ = cam_px, cam_py
            gz_ = 1.0
            if dw is not None:
                yy_ = int(min(H - 1, max(0, cam_py - 2)))
                xx_ = int(min(W - 1, max(0, cam_px)))
                c_ = float(dw[yy_, xx_]) - 0.5
                cz_ = max(c_, 0.0)
                zz_ = (bz - 1.0) * 0.40
                gx_ += (pan_x + shx) * 1.0 * c_ + (cam_px - fx) * zz_ * cz_
                gy_ += (pan_y + shy) * 0.8 * c_ + (cam_py - fy) * zz_ * cz_
                gz_ = 1.0 + zz_ * cz_
            elif L["has_fg"]:
                yy_ = int(min(H - 1, max(0, cam_py - 2)))
                m_ = float(tex["mid_mask"][yy_, int(min(W - 1, max(0, cam_px)))]) * 0.65
                gx_ += m_ * (pan_x * 0.28 + shx * 0.07 + (cam_px - fx) * 0.018)
                gy_ += m_ * (pan_y * 0.28 + shy * 0.07 + (cam_py - fy) * 0.018)
                gz_ = 1.0 + 0.018 * m_
        if lock_:
            fz = bz * gz_ * char_scale
            Mf = cv2.getRotationMatrix2D((pivot_x, pivot_y), char_rot, fz)
            Mf[0, 2] += (gx_ - pivot_x) + char_dx
            Mf[1, 2] += (gy_ - pivot_y) + char_dy
        else:
            # Pivot character transform near feet with refined 2.5D parallax (the old way)
            fz = bz * (1.020 + 0.020 * ease) * char_scale
            Mf = cv2.getRotationMatrix2D((pivot_x, pivot_y), char_rot, fz)
            Mf[0, 2] += (cam_px - pivot_x) + pan_x * 0.28 + char_dx + shx * 0.18
            Mf[1, 2] += (cam_py - pivot_y) + pan_y * 0.20 + char_dy + shy * 0.18

        if TRACE is not None:                                  # (tests) the exact transforms of every frame
            TRACE.append({"sec": float(sec), "Mb": Mb.tolist(), "Mf": Mf.tolist(), "feet": [float(pivot_x), float(pivot_y)],
                          "ground": [float(gx_), float(gy_)], "ground_zoom": float(bz * gz_), "head_y": float(head_y),
                          "story_move": [float(char_dx), float(char_dy)], "kind": shot_kind, "t_norm": float(t_norm),
                          "shake": [float(shx), float(shy)], "lock": bool(lock_)})
        fga = L["fg_a"] if walk_layer is None else walk_layer[1]
        if walk_layer is not None:
            ACT = None
        if ACT is not None:
            try:
                src, fga = ACT.frame(L, src, fga, sec, act_ctx)
            except Exception:
                src, fga = L["fg"], L["fg_a"]
        if AL is not None and AL.on() and walk_layer is None:   # the person breathes and sways (not a stiff sticker)
            try:
                src, fga = AL.body(L, src, fga, sec, speaking, mouth, emo, motion_verb, jaw=ACT is None)
            except Exception:
                fga = L["fg_a"]
        fgw = cv2.warpAffine(src, Mf, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        aw = cv2.warpAffine(fga, Mf, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        aw = np.clip(aw * char_alpha, 0.0, 1.0)[..., None]

        # Subtle warm rim glow on character edge when lantern/indoor is active
        if wx["lantern"]:
            warm = 0.06 * (0.75 + 0.25 * math.sin(sec * 7.3) + 0.15 * math.sin(sec * 15.1))
            fgw = fgw * np.array([1.0 - warm * 0.3, 1.0 + warm * 0.25, 1.0 + warm * 0.85], np.float32)

        if DZ is not None and DZ.on("C25D_SHADOW"):             # its own shadows: under the feet, on the wall
            frame = DZ.shadows(frame, aw, feet_y, sec, direction, wall=bool(wx.get("indoor") or wx["lantern"]),
                               flick=flicker_val)
        frame = frame * (1.0 - aw) + fgw * aw

    # --- LAYER 4: Foreground Atmosphere, Weather, Lantern Glow & Cartoon Film Grade ---
    if wx["fog"] > 0.1:
        fg2 = _fog_slice(tex["fog2"], W, -sec * 34.0) * tex["low_band"]
        frame = frame + fg2[..., None] * np.array([42.0, 40.0, 36.0], np.float32) * (wx["fog"] * 0.7)

    if wx["rain"]:
        frame = _draw_rain(frame, W, H, f, storm=wx["storm"])

    if wx["embers"]:
        frame = _draw_particles(frame, W, H, sec, tex, embers=True)
    elif wx["fireflies"]:
        frame = _draw_particles(frame, W, H, sec, tex, embers=False)

    if wx["lantern"]:
        pulse = 0.85 + 0.15 * math.sin(sec * 6.4) + 0.10 * math.sin(sec * 14.7)
        frame = frame + tex["lantern"] * np.array([6.0, 18.0, 34.0], np.float32) * pulse
    if DZ is not None and DZ.on("C25D_RAYS") and L.get("light") and (wx["lantern"] or wx["night"]):
        lx_, ly_, ls_ = L["light"]                              # shafts of light from the painting's own lamp / moon
        lx2, ly2 = Mb[0, 0] * lx_ + Mb[0, 1] * ly_ + Mb[0, 2], Mb[1, 0] * lx_ + Mb[1, 1] * ly_ + Mb[1, 2]
        frame = DZ.rays(frame, lx2, ly2, ls_, sec, flick=1.0 - 0.35 * flicker_val)

    # Crisp dark Bengali horror cartoon grade (preserves rich cartoon ink & color contrast)
    gray = frame.mean(axis=2, keepdims=True)
    frame = frame * 0.90 + gray * 0.10
    if wx["night"]:
        frame *= np.array([1.05, 0.99, 0.93], np.float32)  # cool midnight shadows, clear faces
    frame = (frame - 128.0) * 1.06 + 128.0                  # gentle cartoon contrast pop
    frame *= tex["vig"]
    if mood in ("creepy", "tense", "scare") and flicker_val > 0.0:
        frame *= (1.0 - 0.09 * flicker_val)
    if impact_dt is not None and 0.0 <= impact_dt < 0.25:       # the light trembles with the thump
        frame *= (1.0 - 0.16 * math.sin(math.pi * impact_dt / 0.25))
    if DZ is not None and DZ.on("C25D_FEAR") and emo in ("scared", "shout", "crying", "terrified", "panic"):
        frame = DZ.heartbeat(frame, 1.0, sec)
    frame += tex["grain"][f % 6]

    # Jump-scare ghost-face flash + crimson vignette
    if jump_dt is not None and -0.04 <= jump_dt < 0.36:
        if ghost_face is not None:
            a_ = 0.88 if jump_dt < 0.20 else 0.88 * (0.36 - jump_dt) / 0.16
            gf = ghost_face if ghost_face.shape[:2] == (H, W) else cv2.resize(ghost_face, (W, H))
            frame = frame * (1.0 - a_) + gf.astype(np.float32) * a_
        frame[..., 2] += 36.0 * max(0.0, 1.0 - abs(jump_dt) / 0.36)

    # Lightning flash synced to thunder
    if flash_on:
        frame = frame * 0.38 + np.array([255.0, 246.0, 236.0], np.float32) * 0.62

    return np.clip(frame, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ full scene clip renderer
def render_scene(
    segments, audio, out, idx, mood="creepy", talk=None, meta=None,
    W=1280, H=720, FPS=25, SR=44100, scene_fx=None, ghost_face=None,
    vhs=False, vhs_fn=None, cutout_fn=None, log=print,
):
    """Render one complete True 2.5D Illustrated Cartoon clip (MP4 H.264 + AAC) matched to the scene audio."""
    dur = audio_duration(audio)
    if dur <= 0.05:
        raise RuntimeError("scene audio has zero length")
    meta = meta or {}
    talk = talk or []
    env_track = voice_envelope(audio, FPS)
    try:
        import animate as animate_mod
    except Exception:
        animate_mod = None

    wx = detect_weather(
        place=meta.get("place", ""),
        ambience=meta.get("ambience") or [],
        mood=mood,
        texts=[t[4] for t in talk if len(t) > 4] + list(meta.get("actions") or []),
    )
    tex = _textures(W, H)
    shots = plan_25d_shots(segments, dur, talk, mood)
    if meta.get("force_shot"):                                  # (tests) one camera move for the whole clip
        shots = [(s_[0], s_[1], s_[2], meta["force_shot"]) for s_ in shots]
    n_frames = max(1, int(math.ceil((dur + 0.06) * FPS)))

    rnd = np.random.default_rng(idx + 250)
    flicker = (rnd.uniform(0, 1, 400) > 0.93).astype(np.float32) * rnd.uniform(0.35, 1.0, 400)
    blinks, bt = [], float(rnd.uniform(0.8, 2.4))
    while bt < dur:
        blinks.append(bt)
        bt += float(rnd.uniform(2.4, 4.8))
    blinks += [tl[0] + 0.05 for tl in talk]

    looks, lt = [], 0.0
    while lt < dur:
        looks.append((lt, float(rnd.uniform(-0.32, 0.32)), float(rnd.uniform(-0.18, 0.18))))
        lt += float(rnd.uniform(1.1, 2.5))
    gaze_now = [0.0, 0.0]

    try:
        import depth25d as DZ
        hits = DZ.impacts(audio, FPS)                           # thumps in the scene's own sound
    except Exception:
        hits = []
    actions_list = meta.get("actions") or []
    ghost_names = meta.get("ghost_names") or []
    walk_packs = meta.get("walk_packs") or {}
    walk_t0 = {}
    lip_track, act_on = {}, False
    try:
        import act25d as _ACT
        act_on = _ACT.on()
    except Exception:
        act_on = False
    if act_on:
        try:                                                    # (7 Dec 2026) Bengali lip-sync for the dialogue
            import lipsync_bn as LB
            lip_track, lip_method = LB.scene_track(audio, talk, env_track, FPS)
            log(f"    acting: lip-sync {lip_method}, {len(lip_track)} speaking frames")
            meta["lip_method"] = lip_method
        except Exception as e:
            log(f"    acting: lip-sync skipped ({str(e)[:80]})")
    fxi = scene_fx or {}

    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", audio, "-t", f"{dur + 0.06:.3f}",
            # (5 Dec 2026, Meta's numbers: viewers leave in the 1st second) the video's FIRST part never starts black
            # (14 Dec 2026, owner on the cartoon: a black flash between two places) the cartoon CUTS between places
            # (C25D_SCENE_FADE=1 = the old dip to black; the horror keeps its dip)
            "-vf", (("" if idx == 0 and os.environ.get("FIRST_FRAME_BRIGHT") != "0" else "fade=t=in:st=0:d=0.4,")
                    + f"fade=t=out:st={max(0.0, dur - 0.4):.2f}:d=0.4,format=yuv420p") if _scene_fade() else
            "format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-maxrate", "3800k", "-bufsize", "7600k",
            "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2", out,
        ],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE,
    )

    XF = 6
    prev_last, cur_k, frame_in_shot = None, -1, 0
    try:
        for f in range(n_frames):
            sec = f / float(FPS)
            k = next((i for i, s in enumerate(shots) if s[1] <= sec < s[2]), len(shots) - 1)
            img, st, en, shot_kind = shots[k]
            if k != cur_k:
                cur_k, frame_in_shot = k, 0
            L = split_25d_layers(img, W, H, cutout_fn=cutout_fn)
            L["place"] = " ".join([str(meta.get("place", ""))] + [str(a_) for a_ in (meta.get("actions") or [])])[:600]
            t_norm = min(1.0, max(0.0, (sec - st) / max(en - st, 0.1)))

            mouth, emo, shape, speaking, verb, spk_now = 0.0, "", "a", False, "idle", ""
            for ti, tl in enumerate(talk):
                ta, tb, nar, em, tx = tl[0], tl[1], tl[2], tl[3], tl[4]
                if ta <= sec < tb:
                    emo = str(em or "").lower()
                    act_txt = actions_list[ti] if ti < len(actions_list) else ""
                    spk_txt = meta.get("speakers", [""] * len(talk))[ti] if ti < len(meta.get("speakers", [])) else ""
                    spk_now = "" if nar else spk_txt
                    rev_list = meta.get("revealed") or []
                    is_rev = bool(rev_list[ti]) if ti < len(rev_list) else False
                    verb = detect_motion(tx, act_txt, emo, spk_txt, ghost_names, revealed=is_rev)
                    if not nar and f < len(env_track):
                        mouth = float(env_track[f])
                        speaking = mouth > 0.08
                        if animate_mod is not None:
                            try:
                                shape = animate_mod.viseme_at(tx, sec - ta, tb - ta)
                                if shape == "m":
                                    mouth = 0.0
                            except Exception:
                                shape = "a"
                    break

            blink = 0.0
            for b0 in blinks:
                if 0.0 <= sec - b0 < 0.19:
                    blink = math.sin(math.pi * (sec - b0) / 0.19)
                    break

            lx, ly = 0.0, 0.0
            for t0_, gx_, gy_ in looks:
                if t0_ <= sec:
                    lx, ly = gx_, gy_
            if emo in ("scared", "whisper", "shout") or mood in ("tense", "scare"):
                lx = 0.55 * math.sin(sec * 6.5) + 0.18 * math.sin(sec * 15.0)
            elif emo in ("sad", "crying"):
                ly = 0.5
            gaze_now[0] += (lx - gaze_now[0]) * 0.35
            gaze_now[1] += (ly - gaze_now[1]) * 0.35

            jump_dt = None
            for jt in fxi.get("jump", []):
                if -0.05 <= sec - jt < 0.72:
                    jump_dt = sec - jt
                    break
            flash_on = any((0.0 <= sec - fl < 0.10) or (0.22 <= sec - fl < 0.30) for fl in fxi.get("flash", []))

            u8 = render_frame_25d(
                L, W, H, f, sec, t_norm, shot_kind, mood, wx, tex,
                flicker_val=float(flicker[f % len(flicker)]),
                mouth=mouth, blink=blink, shape=shape, gaze=tuple(gaze_now),
                speaking=speaking, emo=emo, motion_verb=verb,
                jump_dt=jump_dt, flash_on=flash_on, ghost_face=ghost_face,
                direction=1 if (idx + k) % 2 == 0 else -1,
                animate_mod=animate_mod,
                impact_dt=next((sec - h for h in hits if 0.0 <= sec - h < 0.4), None),
                walk_layer=_walk_layer(walk_packs, img, verb, sec, talk, W, H),
                act_ctx=({"speaking": f in lip_track, "mouth": lip_track.get(f), "speaker_name": spk_now,
                          "cast_sheet": meta.get("cast_sheet"), "cast_names": meta.get("cast_names"),
                          "speaker_pick": meta.get("act_speaker_pick"), "blinks": meta.get("act_blinks"),
                          "emo": emo, "motion": verb, "dt": 1.0 / FPS,
                          "stress": float(np.clip((env_track[f] - 0.45) / 0.4, 0, 1)) if f < len(env_track) and f in lip_track else 0.0}
                         if act_on else None),
            )

            dip = (os.environ.get("C25D_DIP", "1") != "0" and shot_kind == "dramatic_closeup"
                   and mood in ("tense", "scare"))
            if prev_last is not None and k > 0 and dip and frame_in_shot < 2 * XF:
                # (2 Dec 2026) into a frightening close-up the picture dips into the dark and comes back
                if frame_in_shot < XF:
                    u8 = (prev_last.astype(np.float32) * (1.0 - (frame_in_shot + 1) / float(XF + 1))).astype(np.uint8)
                else:
                    u8 = (u8.astype(np.float32) * ((frame_in_shot - XF + 1) / float(XF + 1))).astype(np.uint8)
            elif prev_last is not None and k > 0 and frame_in_shot < XF and not (
                    _lock_on() and shots[k - 1][0] == img):
                # (7 Dec 2026) a crossfade between two framings of the SAME painting showed the person twice
                # (a double image for 0.24 s) - with the lock that change is a clean cut-in; a NEW painting still
                # crossfades as before
                a_ = (frame_in_shot + 1) / float(XF + 1)
                u8 = cv2.addWeighted(prev_last, 1.0 - a_, u8, a_, 0.0)
            frame_in_shot += 1
            if f + 1 < n_frames:
                nk = next((i for i, s in enumerate(shots) if s[1] <= (f + 1) / float(FPS) < s[2]), len(shots) - 1)
                if nk != k:
                    prev_last = u8.copy()
            if vhs and vhs_fn is not None:
                u8 = vhs_fn(u8, f, sec)
            if idx == 0 and sec < 1.5 and os.environ.get("FIRST_FRAME_BRIGHT") != "0":
                k_ = 1.0 - sec / 1.5                      # the very first moment a little brighter: it must catch the eye
                u8 = cv2.convertScaleAbs(u8, alpha=1.0 + 0.22 * k_, beta=12.0 * k_)
            ff.stdin.write(u8.tobytes())
        ff.stdin.close()
    except Exception:
        ff.kill()
        raise
    if ff.wait() != 0:
        raise RuntimeError(ff.stderr.read().decode()[-600:])
    return dur
