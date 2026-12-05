"""GROWTH (owner, 5 Dec 2026: "amake followers, subscriber, long viewers ene dite hobe" - after Meta's Creator
assistant showed the numbers: a teaser losing 77 % of viewers in the first 3 seconds because its first second was
almost dark with only text; the long video watched 2 seconds on average).

striking_start(): a Reel / teaser never opens on a dark, empty frame - inside the first seconds of the chosen moment
it finds the most striking frame (light, contrast, colour, detail) and starts THERE, so the first frame a scrolling
viewer sees is the strongest picture. TEASER_STRIKING=0 = the old start."""
import os
import subprocess


def _score(img):
    import numpy as np
    a = np.asarray(img.convert("RGB")).astype("float32") / 255.0
    lum = a.mean(axis=2)
    sat = a.max(axis=2) - a.min(axis=2)
    gy, gx = np.gradient(lum)
    detail = float(np.mean(np.hypot(gx, gy))) * 20
    dark_pen = max(0.0, 0.18 - float(lum.mean())) * 6          # a near-black frame loses
    return float(lum.mean()) * 0.8 + float(lum.std()) * 1.6 + float(sat.mean()) * 0.8 + detail - dark_pen


def striking_start(video, start, end, look=8.0, step=0.5, keep=15.0):
    """the best moment to open on, between start and start+look (leaving at least `keep` seconds of the window)"""
    if os.environ.get("TEASER_STRIKING") == "0":
        return start
    import io
    from PIL import Image
    last = min(start + look, end - keep)
    if last <= start + step:
        return start
    best_t, best = start, None
    t = start
    while t <= last:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-vf",
                            "scale=256:-2", "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True, timeout=60)
        if r.returncode == 0 and r.stdout:
            s = _score(Image.open(io.BytesIO(r.stdout)))
            if best is None or s > best * 1.06:                 # (only a clearly better frame moves the start)
                best, best_t = s, t
        t += step
    return best_t
