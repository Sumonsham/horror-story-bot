"""DEPTH AND ATMOSPHERE for the painted 2.5D horror engine (cartoon25d.py) - owner, 2 Dec 2026: "horror bot er
animation video ta advance tools use kore aro jibonto, aro voyonkor r sundor".

  * a REAL DEPTH MAP per painting (MiDaS small, MIT licence, ONNX on the CPU - free; downloaded once from the
    MiDaS GitHub release and cached). Without the model a measured fallback is used (the lower the nearer, the
    cut-out character nearest). The camera's pan / push then moves every pixel by its own depth: the near
    floor and the door frame slide past the far wall - true parallax inside one painting, not three flat cards.
  * depth fog and aerial haze: the mist is thick far away and thin near the lens; far parts lose colour.
  * light rays from the lamp / the moon: the brightest part of the painting throws soft shafts (radial blur at a
    quarter size), trembling with the flame.
  * the character's own shadows: a contact shadow under the feet and, indoors / by a lamp, a big swaying shadow on
    the wall behind (the oldest trick of horror cinema).
  * sound-synchronised events: sudden low thumps in the scene's own sound (a door, a bang, thunder) give a small
    camera jolt and a flicker of the light at that very frame.
  * fear: while a frightened / shouting line is spoken, the edges of the picture pulse darker like a heartbeat.

Every piece has a switch (=0 off): C25D_DEPTH, C25D_FOG3D, C25D_RAYS, C25D_SHADOW, C25D_SOUNDFX, C25D_FEAR."""
import math
import os
import subprocess

import cv2
import numpy as np

MIDAS_URL = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"
_SESS = {}
_DEPTH = {}


def on(name):
    return os.environ.get(name, "1") != "0"


def _model_path():
    p = os.environ.get("DEPTH_MODEL") or os.path.join(os.path.expanduser("~"), ".cache", "sks_depth", "midas_small.onnx")
    if os.path.exists(p) and os.path.getsize(p) > 10_000_000:
        return p
    if os.environ.get("MOCK") == "1" or os.environ.get("DEPTH_DOWNLOAD") == "0":
        return None
    try:
        import requests
        os.makedirs(os.path.dirname(p), exist_ok=True)
        r = requests.get(MIDAS_URL, timeout=120)
        if r.status_code == 200 and len(r.content) > 10_000_000:
            with open(p + ".tmp", "wb") as f:
                f.write(r.content)
            os.replace(p + ".tmp", p)
            return p
    except Exception:
        pass
    return None


def _session():
    if "s" in _SESS:
        return _SESS["s"]
    s = None
    try:
        import onnxruntime as ort
        p = _model_path()
        if p:
            so = ort.SessionOptions()
            so.intra_op_num_threads = max(1, min(4, os.cpu_count() or 2))
            s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
    except Exception:
        s = None
    _SESS["s"] = s
    return s


def _fallback(rgb, alpha=None):
    H, W = rgb.shape[:2]
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    d = np.repeat(0.12 + 0.78 * yy ** 1.4, W, axis=1)
    # bright, plain areas high up (the sky, a far wall in light) read as far
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    tex = cv2.GaussianBlur(np.abs(cv2.Laplacian(gray, cv2.CV_32F)), (0, 0), 9)
    tex = tex / (tex.max() + 1e-6)
    d = np.clip(d + 0.15 * (tex - 0.3), 0.0, 1.0)
    return d


def depth_map(rgb, key=None, alpha=None):
    """near = 1, far = 0 (float32, the size of rgb). rgb: HxWx3 uint8 RGB"""
    if key is not None and key in _DEPTH:
        return _DEPTH[key]
    H, W = rgb.shape[:2]
    d = None
    s = _session() if on("C25D_DEPTH") else None
    if s is not None:
        try:
            x = cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
            x = x.transpose(2, 0, 1)[None]
            out = s.run(None, {s.get_inputs()[0].name: x})[0].reshape(256, 256).astype(np.float32)
            out = (out - np.percentile(out, 2)) / (np.percentile(out, 98) - np.percentile(out, 2) + 1e-6)
            d = cv2.resize(np.clip(out, 0, 1), (W, H), interpolation=cv2.INTER_CUBIC)
        except Exception:
            d = None
    if d is None:
        d = _fallback(rgb)
    if alpha is not None:                                       # the cut-out character is the nearest thing
        d = np.maximum(d, (alpha.astype(np.float32) / (255.0 if alpha.dtype == np.uint8 else 1.0)) * 0.95)
    d = cv2.GaussianBlur(d, (0, 0), 3.0)                        # soft: no tearing at the edges
    if key is not None:
        if len(_DEPTH) > 24:
            _DEPTH.pop(next(iter(_DEPTH)))
        _DEPTH[key] = d
    return d


_GRID = {}


def _grid(W, H):
    if (W, H) not in _GRID:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _GRID[(W, H)] = (xx, yy)
    return _GRID[(W, H)]


def parallax(frame, depth, dx, dy, zoom, fx, fy):
    """move every pixel by its own depth: dx, dy = the camera's sideways move in px for the NEAREST things
    (the far ones move the other way a little), zoom = the extra push-in of the near things around (fx, fy)"""
    H, W = frame.shape[:2]
    xx, yy = _grid(W, H)
    c = depth - 0.5
    cz = np.maximum(c, 0.0)                                     # (only the near things push in: never past the edge)
    mx = xx - dx * c - (xx - fx) * zoom * cz
    my = yy - dy * c - (yy - fy) * zoom * cz
    return cv2.remap(frame, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def depth_fog(frame, depth, fog_tex_slice, amount, tint=(34.0, 32.0, 28.0)):
    """mist thick in the distance, thin near the lens; the far parts lose colour (aerial haze)"""
    far = np.clip(1.0 - depth, 0.0, 1.0) ** 0.8
    f = (0.35 + 0.65 * fog_tex_slice) * far * amount
    gray = frame.mean(axis=2, keepdims=True)
    frame = frame * (1.0 - 0.25 * far[..., None] * amount) + gray * 0.25 * far[..., None] * amount
    return frame + f[..., None] * np.array(tint, np.float32) * 1.6


def light_source(bgr):
    """where the painting's own light is (the brightest warm / pale spot): (x, y, strength)"""
    small = cv2.resize(bgr, (96, 54), interpolation=cv2.INTER_AREA).astype(np.float32)
    lum = small.mean(axis=2)
    lum = cv2.GaussianBlur(lum, (0, 0), 2.0)
    y, x = np.unravel_index(int(np.argmax(lum)), lum.shape)
    v = float(lum[y, x])
    H, W = bgr.shape[:2]
    return x * W / 96.0, y * H / 54.0, max(0.0, min(1.0, (v - 140.0) / 90.0))


def rays(frame, lx, ly, strength, sec, flick=1.0):
    """soft shafts of light from (lx, ly): the bright parts blurred outwards from the light (at a quarter size)"""
    if strength <= 0.05:
        return frame
    H, W = frame.shape[:2]
    q = cv2.resize(frame, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bright = np.clip(q - 150.0, 0.0, 255.0)
    acc = np.zeros_like(bright)
    cx, cy = lx / 4.0, ly / 4.0
    n = 10
    for k in range(n):
        s = 1.0 + 0.045 * k
        M = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
        acc += cv2.warpAffine(bright, M, (W // 4, H // 4), borderMode=cv2.BORDER_CONSTANT) * (1.0 - k / n)
    acc = cv2.resize(acc / n, (W, H), interpolation=cv2.INTER_LINEAR)
    a = 0.9 * strength * flick * (0.85 + 0.15 * math.sin(sec * 0.7))
    return frame + acc * a


def shadows(frame, aw, feet_y, sec, direction=1, wall=True, flick=0.0):
    """the character's contact shadow on the floor + (indoors / by a lamp) its big swaying shadow on the wall"""
    H, W = frame.shape[:2]
    a = aw[..., 0] if aw.ndim == 3 else aw
    if a.max() < 0.05:
        return frame
    ys_, xs_ = np.nonzero(a > 0.4)
    if not len(ys_):
        return frame
    bh, bw = ys_.max() - ys_.min(), xs_.max() - xs_.min()
    if bh < 0.30 * H or bh < 1.15 * bw:                         # only a PERSON-shaped cut-out casts these shadows
        return frame
    dark = np.zeros((H, W), np.float32)
    ys = np.nonzero(a.max(axis=1) > 0.3)[0]
    if len(ys):
        fy = float(ys.max())
        M = np.float32([[1.05, 0.0, 0.0], [0.0, 0.10, fy * 0.9]])   # flattened onto the floor under the feet
        c = cv2.warpAffine(a, M, (W, H))
        dark = np.maximum(dark, cv2.GaussianBlur(c, (0, 0), 9) * 0.55)
    if wall:
        off = direction * (W * 0.045 + 14.0 * math.sin(sec * 1.3) + 8.0 * flick)
        s = 1.12 + 0.02 * math.sin(sec * 0.9)
        cx = W * 0.5
        M = np.float32([[s, 0.0, cx * (1 - s) + off], [0.0, s, (feet_y if feet_y else H) * (1 - s) - H * 0.03]])
        w = cv2.warpAffine(a, M, (W, H))
        dark = np.maximum(dark, cv2.GaussianBlur(w, (0, 0), 9) * 0.30)
    dark = dark * (1.0 - a)                                     # (not over the character itself)
    return frame * (1.0 - dark[..., None])


def heartbeat(frame, vig_strength, sec, k=1.0):
    """the edges pulse darker like a heartbeat while a frightened line is spoken"""
    H, W = frame.shape[:2]
    key = ("hb", W, H)
    if key not in _GRID:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        _GRID[key] = np.clip((r - 0.35) / 0.65, 0, 1)[..., None] ** 1.5
    ph = (sec * 1.25) % 1.0                                     # lub-dub, 75 a minute
    beat = math.exp(-((ph - 0.05) / 0.06) ** 2) + 0.7 * math.exp(-((ph - 0.27) / 0.06) ** 2)
    return frame * (1.0 - _GRID[key] * (0.18 + 0.30 * beat) * k * vig_strength)


def impacts(wav_path, fps, max_n=6):
    """the moments of sudden low thumps in the scene's sound (door, bang, thunder): [seconds]"""
    if not on("C25D_SOUNDFX") or not wav_path or not os.path.exists(wav_path):
        return []
    try:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wav_path, "-ac", "1", "-ar", "8000", "-af",
                              "lowpass=f=180", "-f", "f32le", "-"], capture_output=True, check=True, timeout=120).stdout
        a = np.frombuffer(raw, dtype=np.float32)
    except Exception:
        return []
    hop = max(1, int(8000 / fps))
    n = len(a) // hop
    if n < 10:
        return []
    e = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1))
    base = np.convolve(e, np.ones(12) / 12, mode="same")
    flux = np.clip(e - np.roll(base, 3), 0, None)
    thr = max(float(np.percentile(flux, 99.0)) * 0.8, float(np.median(e)) * 2.5, 0.02)
    out, last = [], -9.0
    for i in np.argsort(-flux):
        if flux[i] < thr or len(out) >= max_n:
            break
        t = i / float(fps)
        if all(abs(t - o) > 1.5 for o in out):
            out.append(t)
    return sorted(out)
