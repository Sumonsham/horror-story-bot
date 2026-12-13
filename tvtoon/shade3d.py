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
    hh, ww = inside.shape
    f = 1 if hh * ww < 160_000 else (2 if hh * ww < 700_000 else 3)     # the soft fields on a smaller grid (speed)
    lw_, lh_ = max(2, ww // f), max(2, hh // f)

    def small(x, interp=cv2.INTER_AREA):
        return x if f == 1 else cv2.resize(x, (lw_, lh_), interpolation=interp)

    def big(x):
        return x if f == 1 else cv2.resize(x, (ww, hh), interpolation=cv2.INTER_LINEAR)

    ins_s = (small(inside.astype(np.float32)) > 0.5).astype(np.uint8)
    dist = cv2.distanceTransform(ins_s, cv2.DIST_L2, 3)
    td = os.environ.get("TVTOON_3D", "1") != "0"     # (owner, 14 Dec 2026: "3d type kore din") rounder volumes
    R = max(4.0, (0.085 if td else 0.045) * float(h_px)) / f
    q = np.minimum(dist, R) / R
    hgt = np.sqrt(np.clip(1.0 - (1.0 - q) ** 2, 0, 1)) * R                         # a round pillow per area
    hgt = cv2.GaussianBlur(hgt, (0, 0), max(1.0, R * 0.12))
    gx = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    gy = cv2.Sobel(hgt, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    nz = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    L = np.array([0.52 * float(sun), -0.62, 0.58], np.float32)
    L /= np.linalg.norm(L)
    diff = (-gx * L[0] - gy * L[1] + L[2]) * nz                                     # Lambert on the relief
    # (owner, 14 Dec 2026: "victor character ... aro morden r aro realistic") STYLE V4: a deeper relief, the key
    # light falling from above (lighter shoulders, a darker hem), a thin rim of light on the sun side
    v4 = os.environ.get("TVTOON_STYLE_V4", "1") != "0"
    st_ = float(strength) * (1.7 if v4 else 1.0)
    shade = 1.0 + st_ * 0.6 * (diff - L[2])                                         # flat middle = unchanged
    occ = 1.0 - st_ * 0.10 * (1.0 - q) ** 2                                          # soft shadow along the lines
    kk_ = shade * occ
    if v4:
        yy_ = np.linspace(0.0, 1.0, kk_.shape[0], dtype=np.float32)[:, None]
        kk_ = kk_ * (1.07 - 0.16 * yy_)                                              # light from above
        # rim light: the outer edge on the sun's side (towards x = sun) lights up in a thin band
        dO = cv2.distanceTransform((small(aa.astype(np.float32)) > 0.5).astype(np.uint8), cv2.DIST_L2, 3)
        band = np.clip(1.0 - dO / max(1.5, 0.012 * float(h_px) / f), 0, 1)
        side = np.clip(-gx * float(sun) * 6.0, 0, 1) if False else None
        cx_ = np.linspace(-1.0, 1.0, kk_.shape[1], dtype=np.float32)[None, :]
        towards = np.clip(cx_ * float(sun), 0, 1) ** 0.7
        kk_ = kk_ + 0.30 * band * towards
    m = inside.astype(bool) & ~ink
    lc = np.array(light[:3] if light else (1.0, 0.97, 0.9), np.float32)[::-1]          # (BGR)
    if td:
        # 3D LOOK: every part a lit volume - wrapped diffuse light, colour-tinted core shadow (cool, never grey),
        # a soft specular sheen where the surface faces the light, ambient occlusion along the parts' edges
        lam = np.clip((diff + 0.25) / 1.25, 0, 1)                                     # wrapped Lambert 0..1
        yy_ = np.linspace(0.0, 1.0, lam.shape[0], dtype=np.float32)[:, None]
        # (owner, 14 Dec 2026: "ektu light bariye") brighter and MATTE like a painted TV cartoon: a softer core
        # shadow, the sheen kept faint
        light_k = (0.70 + 0.52 * lam) * (1.08 - 0.10 * yy_)
        occ3 = 1.0 - 0.18 * (1.0 - q) ** 3
        Hv = L + np.array([0, 0, 1.0], np.float32)
        Hv /= np.linalg.norm(Hv)
        ndh = np.clip((-gx * Hv[0] - gy * Hv[1] + Hv[2]) * nz, 0, 1)
        spec = (ndh ** 30) * 0.12
        dO = cv2.distanceTransform((small(aa.astype(np.float32)) > 0.5).astype(np.uint8), cv2.DIST_L2, 3)
        band = np.clip(1.0 - dO / max(1.5, 0.014 * float(h_px) / f), 0, 1)
        cx_ = np.linspace(-1.0, 1.0, lam.shape[1], dtype=np.float32)[None, :]
        rim = 0.38 * band * np.clip(-cx_ * float(sun), 0, 1) ** 0.6                  # back light on the far side
        K = big((light_k * occ3).astype(np.float32))[m][:, None]
        S_ = big(spec.astype(np.float32))[m][:, None]
        RIM = big(rim.astype(np.float32))[m][:, None]
        rm = rgb[m]
        cool = np.array([120.0, 70.0, 60.0], np.float32)                               # (BGR) a violet-blue shade
        dark = np.clip(1.0 - K, 0, 1)
        lit = rm * np.minimum(K, 1.0) * (1 - 0.25 * dark) + cool * 0.25 * dark * np.minimum(K, 1.0)
        lit += np.clip(K - 1.0, 0, None) * 0.9 * rm
        lit += (S_ + RIM) * 255.0 * lc
        rgb[m] = np.clip(lit, 0, 255)
    else:
        k = big(np.clip(kk_, 0.66, 1.32).astype(np.float32))
        km = k[m][:, None]
        rm = rgb[m]
        rgb[m] = np.clip(rm * np.minimum(km, 1.0) + np.clip(km - 1.0, 0, None) * (0.55 * 255.0) * lc *
                         (0.5 + 0.5 * rm / 255.0), 0, 255)
    if os.environ.get("TVTOON_SOFT_LINE", "1") != "0":       # the outlines take a deep shade of their own colour
        mf = small(m.astype(np.float32))                      # (painted-film line, not a black sticker edge)
        sg = max(1.0, kk * 1.6 / f)
        den = big(cv2.GaussianBlur(mf, (0, 0), sg))
        num = big(cv2.GaussianBlur(small(rgb * m[..., None]), (0, 0), sg))
        near = (den > 0.04) & edge
        tone = num[near] / den[near][:, None]
        rgb[near] = 0.3 * rgb[near] + 0.7 * (tone * (0.46 if td else 0.34))   # (3D: a softer line)
    if bg is not None and os.environ.get("TVTOON_LIGHT_WRAP", "1") != "0":
        try:                                                  # the place's light wraps round the edge
            de = cv2.distanceTransform((aa > 0.5).astype(np.uint8), cv2.DIST_L2, 3)
            band = de < max(2.0, 0.007 * float(h_px))
            band &= aa > 0.02
            if band.any():
                bb = big(cv2.GaussianBlur(small(bg[y0:y1, x0:x1].astype(np.float32)), (0, 0),
                                          max(1.0, 0.01 * float(h_px) / f)))
                w = (np.clip(1.0 - de[band] / max(2.0, 0.007 * float(h_px)), 0, 1) ** 1.5 * 0.22)[:, None]
                rgb[band] = rgb[band] * (1 - w) + bb[band] * w
        except Exception:
            pass
    sub[..., :3] = np.clip(rgb * aa[..., None], 0, 255).astype(np.uint8)
