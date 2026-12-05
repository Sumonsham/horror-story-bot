"""REAL 2.5D DEPTH FOR THE PAINTED SETS (owner, 6 Dec 2026: "2.5D cartoon animation din ... camera nolle gaach
nore na" - the painting slid as one flat picture behind the people).

Once per painting a depth map is made (MiDaS small, MIT, on the CPU - the horror bot's model; without it a simple
ground-near / sky-far depth from the picture itself). Every frame, as the camera tracks or pans, every part of the
painting moves by ITS OWN distance: the near trees and bushes slide past quickly, the huts in the middle less, the
far hills and the sky hardly at all - the parallax of a real 2.5D cartoon. Drawn with the painting's own camera
matrix, so it fits the characters exactly. TVTOON_DEPTH=0 turns it off (the old flat 0.72 slide).
"""
import os

import numpy as np

MIDAS_URL = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"
_S = {}
NEAR, MID, FAR = 0.92, 0.72, 0.55        # how much of the camera's sideways move each depth follows


def on():
    return os.environ.get("TVTOON_DEPTH", "1") != "0"


def _session():
    if "s" in _S:
        return _S["s"]
    s = None
    try:
        import onnxruntime as ort
        p = os.environ.get("DEPTH_MODEL") or os.path.join(os.path.expanduser("~"), ".cache", "sks_depth", "midas_small.onnx")
        if not (os.path.exists(p) and os.path.getsize(p) > 10_000_000) and os.environ.get("MOCK") != "1":
            import urllib.request
            os.makedirs(os.path.dirname(p), exist_ok=True)
            urllib.request.urlretrieve(MIDAS_URL, p + ".tmp")
            os.replace(p + ".tmp", p)
        if os.path.exists(p) and os.path.getsize(p) > 10_000_000:
            s = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
    except Exception:
        s = None
    _S["s"] = s
    return s


def depth(rgb):
    """near = 1, far = 0 (float32, the size of rgb; rgb HxWx3 uint8 RGB)"""
    import cv2
    h, w = rgb.shape[:2]
    d = None
    s = _session()
    if s is not None:
        try:
            x = cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
            out = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0].reshape(256, 256)
            lo, hi = np.percentile(out, 2), np.percentile(out, 98)
            d = cv2.resize(np.clip((out - lo) / (hi - lo + 1e-6), 0, 1).astype(np.float32), (w, h),
                           interpolation=cv2.INTER_CUBIC)
        except Exception:
            d = None
    if d is None:                                           # the picture itself: low = near, high + plain = far
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        d = np.repeat(0.1 + 0.8 * yy ** 1.5, w, axis=1)
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
        tex = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), 9)
        d = np.clip(d + 0.15 * (tex / (tex.max() + 1e-6) - 0.3), 0, 1)
    return cv2.GaussianBlur(d.astype(np.float32), (0, 0), 6.0)    # soft: things stretch a little, never tear


def surface(d):
    """the depth as a cairo A8 surface (drawn with the painting's own matrix every frame)"""
    import cairo
    h, w = d.shape
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
    buf = np.zeros((h, stride), np.uint8)
    buf[:, :w] = (np.clip(d, 0, 1) * 255).astype(np.uint8)
    return cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride), buf


def apply(surf, W, H, matrix, ox, oy, dsurf, cam_dx, zoom):
    """the painting already on `surf` -> every pixel moved by its own depth for a camera that has moved `cam_dx`
    world units sideways from the painting's centre (the painting itself was drawn at the MID rate)"""
    import cv2
    from tvtoon import livebg as LB
    if not on() or dsurf is None or abs(cam_dx) < 1.0:
        return
    sm = LB._screen_mask(dsurf[0], matrix, ox, oy, W, H)    # the depth, where the painting is on the screen
    dx = max(-700.0, min(700.0, float(cam_dx)))
    rate = np.where(sm >= 0.5, MID + (sm - 0.5) * 2 * (NEAR - MID), FAR + sm * 2 * (MID - FAR))
    shift = (rate - MID) * dx * zoom * 1.04                 # screen px: near things go further than the mid
    m = float(np.abs(shift).max()) + 8.0                    # (no streaks at the frame's sides: the move fades out
    xs = np.arange(W, dtype=np.float32)                     #  where it would reach past the edge)
    shift = shift * np.clip(np.minimum(xs, W - 1 - xs) / m, 0.0, 1.0)[None, :]
    surf.flush()
    arr = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    view = arr[:, :W]
    xx, yy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    moved = cv2.remap(np.ascontiguousarray(view), xx + shift.astype(np.float32), yy, interpolation=cv2.INTER_LINEAR,
                      borderMode=cv2.BORDER_REPLICATE)
    view[:] = moved
    surf.mark_dirty()
