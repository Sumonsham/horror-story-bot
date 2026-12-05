"""ROUNDED, LIT CHARACTERS (owner, 6 Dec 2026: "character gulo realistic korun").

The flat vector character is drawn on its own small canvas first. There every coloured area that the drawing's
own ink lines close in (a face, an arm, a sleeve, a leg, the saree's pallu) gets a soft rounded relief - high in its
middle, falling off towards its lines - and that relief is lit by the scene's light from the sun's side: the side
towards the light gets a gentle sheen, the far edges turn into soft form shadow, small folds of shadow gather where
two parts meet. The colours and the drawing stay the same; the shapes get a body, like painted feature animation.
TVTOON_SHADE3D=0 turns it off.
"""
import os

import numpy as np


def on():
    return os.environ.get("TVTOON_SHADE3D", "1") != "0"


def apply(arr, h_px, sun=-1.0, light=None, strength=1.0, bg=None):
    """arr: H x W x 4 uint8 cairo ARGB32 (premultiplied BGRA) of ONE character, changed in place.
    h_px: the character's height on the screen (sets how round), sun: -1 = light from the left, +1 from the right
    bg: the picture behind (H x W x 3 BGR uint8, same place) - its light wraps softly round the character's edge"""
    import cv2
    a = arr[..., 3].astype(np.float32) / 255.0
    if a.max() < 0.5:
        return
    ys, xs = np.nonzero(a > 0.02)
    y0, y1, x0, x1 = max(0, ys.min() - 2), ys.max() + 3, max(0, xs.min() - 2), xs.max() + 3
    sub = arr[y0:y1, x0:x1]
    aa = a[y0:y1, x0:x1]
    rgb = sub[..., :3].astype(np.float32) / np.maximum(aa, 1e-3)[..., None]          # un-premultiplied
    lum = rgb @ np.array([0.114, 0.587, 0.299], np.float32)
    ink = (lum < 46) & (aa > 0.5) & ((rgb.max(-1) - rgb.min(-1)) < 34)            # (a red mouth is not ink)
    kk = max(2, int(round(0.0065 * float(h_px))))                                   # only the parts' own outlines
    edge = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_OPEN, np.ones((kk, kk), np.uint8)).astype(bool)
    inside = ((aa > 0.5) & ~edge).astype(np.uint8)                                  # (not eyes, mouth, folds)
    dist = cv2.distanceTransform(inside, cv2.DIST_L2, 3)
    R = max(4.0, 0.045 * float(h_px))
    q = np.minimum(dist, R) / R
    hgt = np.sqrt(np.clip(1.0 - (1.0 - q) ** 2, 0, 1)) * R                         # a round pillow per area
    hgt = cv2.GaussianBlur(hgt, (0, 0), max(1.0, R * 0.12))
    gx = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    gy = cv2.Sobel(hgt, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    nz = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    L = np.array([0.52 * float(sun), -0.62, 0.58], np.float32)
    L /= np.linalg.norm(L)
    diff = (-gx * L[0] - gy * L[1] + L[2]) * nz                                     # Lambert on the relief
    s = float(strength)
    shade = 1.0 + s * 0.6 * (diff - L[2])                                           # flat middle = unchanged
    occ = 1.0 - s * 0.10 * (1.0 - q) ** 2                                            # soft shadow along the lines
    k = np.clip(shade * occ, 0.72, 1.25)
    lit = np.clip(k - 1.0, 0, None)[..., None]
    lc = np.array(light[:3] if light else (1.0, 0.97, 0.9), np.float32)[::-1]          # (BGR)
    out = rgb * np.minimum(k, 1.0)[..., None] + lit * (0.55 * 255.0) * lc * (0.5 + 0.5 * rgb / 255.0)
    m = inside.astype(bool) & ~ink
    rgb[m] = np.clip(out[m], 0, 255)
    if os.environ.get("TVTOON_SOFT_LINE", "1") != "0":       # the outlines take a deep shade of their own colour
        mf = m.astype(np.float32)                             # (painted-film line, not a black sticker edge)
        sg = max(1.5, kk * 1.6)
        den = cv2.GaussianBlur(mf, (0, 0), sg)
        num = cv2.GaussianBlur(rgb * mf[..., None], (0, 0), sg)
        near = (den > 0.04) & edge
        tone = num[near] / den[near][:, None]
        rgb[near] = 0.3 * rgb[near] + 0.7 * (tone * 0.34)
    if bg is not None and os.environ.get("TVTOON_LIGHT_WRAP", "1") != "0":
        try:                                                  # the place's light wraps round the edge
            b = bg[y0:y1, x0:x1].astype(np.float32)
            bb = cv2.GaussianBlur(b, (0, 0), max(2.0, 0.01 * float(h_px)))
            de = cv2.distanceTransform((aa > 0.5).astype(np.uint8), cv2.DIST_L2, 3)
            w = (np.clip(1.0 - de / max(2.0, 0.007 * float(h_px)), 0, 1) ** 1.5 * 0.22)[..., None]
            rgb[:] = rgb * (1 - w) + bb * w
        except Exception:
            pass
    sub[..., :3] = np.clip(rgb * aa[..., None], 0, 255).astype(np.uint8)
