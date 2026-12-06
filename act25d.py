"""THE PAINTED PERSON ACTS - faces and bodies (owner's master prompts, 7 Dec 2026: "genuine Bengali cartoon character
acting ... preserve the original illustrated facial appearance ... no crude cut-outs").

Everything is found ONCE per painting (no per-frame detection = no jitter, no face switching) and every frame only
moves the painting's own pixels with smooth warp fields in the painting's coordinates (the camera transform comes
after, so the features follow the camera exactly). Nothing is ever drawn ON TOP of a face except the mouth's dark
inside and the eyelid's lash line. Debug pictures (landmark dots) exist only in `debug_sheet` for QA files - never
in a video frame.

Found once per painting:
  * faces    - YuNet (OpenCV Zoo, MIT) + 5 points; 68 landmarks (OpenCV LBF, when cv2.face exists) only for a
               front / three-quarter face and only when they agree with YuNet's eyes; else the 5-point geometry.
               Each face: front / three_quarter / side; a side face gets no eye or mouth acting (its eye shape
               cannot be trusted), only the body.
  * bodies   - MediaPipe Pose (OpenCV Zoo ONNX via onnxruntime, Apache-2): shoulders, elbows, wrists, hips, knees.
  * people   - the cut-out split between the people (nearest face / body), so one person's breath never drags
               the other.
Every frame, per person (own random timing, smoothed towards the targets - slow in / slow out):
  * blink     - the painted upper lid slides down over the eye (its own skin, stretched) + a lash line;
                every 2.5-5 s (frightened 1.2-2.5 s), ~0.18 s
  * gaze      - the iris moves inside the eye (edges fixed); the listener looks at the speaker, fear darts
  * brows     - raise / inner-up / frown from the line's emotion (fear, shock, sad, angry, suspicious, confused)
  * mouth     - only the SPEAKING face, only while its voice sounds: open / wide / round from the lip-sync cues
                (lipsync_bn.py), the jaw and lower lip move down, a dark inside and (open) a hint of teeth
  * body      - shoulders and chest rise with breath (visible), arms follow, a speaker's hand lifts on stresses
                and settles, fear lifts and pulls the shoulders in with a small tremble; hips / knees / feet fixed
C25D_ACT=1 turns it on (OFF until the owner approves the acting_test videos); C25D_ACT_BODY=0 / C25D_ACT_FACE=0.
"""
import math
import os
import random

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "sks_act")
_ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/"
MODELS = {
    "yunet": (_ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx", 200_000),
    "persondet": (_ZOO + "person_detection_mediapipe/person_detection_mediapipe_2023mar.onnx", 10_000_000),
    "pose": (_ZOO + "pose_estimation_mediapipe/pose_estimation_mediapipe_2023mar.onnx", 5_000_000),
    "lbf": ("https://raw.githubusercontent.com/kurnianggoro/GSOC2017/master/data/lbfmodel.yaml", 50_000_000),
}
FEAR = ("scared", "fear", "afraid", "terrified", "panic", "shout", "scream", "tense", "whisper")
_DET = {}


def on():
    """C25D_ACT=1 (or the owner's name for it, HORROR_FACIAL_ANIMATION=1); OFF by default - tested PARTIAL"""
    return (os.environ.get("C25D_ACT") or os.environ.get("HORROR_FACIAL_ANIMATION") or "0") == "1"


def model(name):
    """the model file, fetched once into ~/.cache/sks_act (GitHub-hosted, free); None when it cannot be had"""
    url, min_size = MODELS[name]
    path = os.path.join(CACHE, os.path.basename(url))
    if os.path.exists(path) and os.path.getsize(path) >= min_size:
        return path
    if os.environ.get("MOCK") == "1":
        return None
    try:
        import requests
        os.makedirs(CACHE, exist_ok=True)
        r = requests.get(url, timeout=180)
        if r.ok and len(r.content) >= min_size:
            with open(path + ".part", "wb") as f:
                f.write(r.content)
            os.replace(path + ".part", path)
            return path
    except Exception:
        pass
    return None


def _smooth(e0, e1, x):
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ===================================================================== analysis (once per painting)
def _yunet(bgr):
    import cv2
    p = model("yunet")
    if not p or not hasattr(cv2, "FaceDetectorYN"):
        return []
    det = _DET.get("yunet")
    if det is None:
        det = _DET["yunet"] = cv2.FaceDetectorYN.create(p, "", (64, 64), 0.6, 0.3, 50)
    H, W = bgr.shape[:2]
    det.setInputSize((W, H))
    _, f = det.detect(np.ascontiguousarray(bgr.astype(np.uint8)))
    return [] if f is None else [r for r in f if r[14] >= 0.6 and r[2] >= 34]


def _lbf(bgr, boxes):
    import cv2
    if not boxes or not hasattr(cv2, "face") or os.environ.get("C25D_ACT_LBF", "1") == "0":
        return None
    p = model("lbf")
    if not p:
        return None
    fm = _DET.get("lbf")
    if fm is None:
        fm = cv2.face.createFacemarkLBF()
        fm.loadModel(p)
        _DET["lbf"] = fm
    ok, lm = fm.fit(np.ascontiguousarray(bgr.astype(np.uint8)), np.array(boxes, np.int32))
    return [np.asarray(x).reshape(-1, 2).astype(np.float32) for x in lm] if ok else None


def _poses(bgr):
    if os.environ.get("C25D_ACT_POSE", "1") == "0":
        return []
    pd, pp = model("persondet"), model("pose")
    if not (pd and pp):
        return []
    import sys
    vz = os.path.join(HERE, "vendor", "opencv_zoo")
    if vz not in sys.path:
        sys.path.insert(0, vz)
    from mp_persondet import MPPersonDet
    from mp_pose import MPPose
    if "pose" not in _DET:
        _DET["persondet"] = MPPersonDet(pd, nmsThreshold=0.3, scoreThreshold=0.45, topK=50)
        _DET["pose"] = MPPose(pp, confThreshold=0.45)
    img = np.ascontiguousarray(bgr.astype(np.uint8))
    out = []
    for p in _DET["persondet"].infer(img)[:4]:
        r = _DET["pose"].infer(img, p)
        if r is not None:
            out.append(np.asarray(r[1][:33], np.float32))           # 33 x (x, y, z, visibility, presence)
    return out


def _skin(bgr, x, y, r):
    H, W = bgr.shape[:2]
    x0, x1, y0, y1 = int(max(0, x - r)), int(min(W, x + r)), int(max(0, y - r)), int(min(H, y + r))
    if x1 <= x0 or y1 <= y0:
        return np.array([110, 120, 140], np.float32)
    return np.median(bgr[y0:y1, x0:x1].reshape(-1, 3), axis=0).astype(np.float32)


def _face(row, lm, bgr, alpha):
    """one face's geometry from YuNet's row (+ 68 landmarks when they agree)"""
    x, y, w, h = [float(v) for v in row[:4]]
    e1, e2 = np.array(row[4:6], np.float32), np.array(row[6:8], np.float32)
    nose, m1, m2 = np.array(row[8:10], np.float32), np.array(row[10:12], np.float32), np.array(row[12:14], np.float32)
    if e1[0] > e2[0]:
        e1, e2 = e2, e1
    if m1[0] > m2[0]:
        m1, m2 = m2, m1
    iod = float(np.linalg.norm(e2 - e1))
    mid = (e1 + e2) / 2
    yaw = float((nose[0] - mid[0]) / max(1.0, iod))
    roll = math.degrees(math.atan2(e2[1] - e1[1], e2[0] - e1[0]))
    kind = "front" if abs(yaw) < 0.22 and iod > 0.30 * w else ("three_quarter" if abs(yaw) < 0.62 and iod > 0.20 * w
                                                                else "side")
    H, W = alpha.shape[:2]
    cy, cx = int(min(H - 1, max(0, y + h * 0.5))), int(min(W - 1, max(0, x + w * 0.5)))
    on_person = float(alpha[cy, cx]) > 0.5
    F = {"box": (x, y, w, h), "iod": iod, "yaw": yaw, "roll": roll, "kind": kind, "on_person": on_person,
         "nose": nose, "landmarks": "5-point", "score": float(row[14])}
    use = None
    if lm is not None and kind != "side":
        le, re_ = lm[36:42].mean(0), lm[42:48].mean(0)
        if np.linalg.norm(le - e1) < 0.22 * iod and np.linalg.norm(re_ - e2) < 0.22 * iod:
            use = lm
    eyes = []
    for k, c in enumerate((e1, e2)):
        if use is not None:
            pts = use[36:42] if k == 0 else use[42:48]
            cxy = pts.mean(0)
            hw = max(0.5 * float(pts[:, 0].max() - pts[:, 0].min()), 0.16 * iod)
            hh = 0.5 * float(pts[:, 1].max() - pts[:, 1].min())
        else:
            cxy, hw, hh = c, 0.21 * iod, 0.09 * iod
        hh = float(np.clip(hh, 0.30 * hw, 0.62 * hw))
        eyes.append({"c": (float(cxy[0]), float(cxy[1])), "hw": float(hw), "hh": hh})
    if use is not None:
        brows = [use[17:22].copy(), use[22:27].copy()]
        ul = use[[61, 62, 63]].mean(0)
        ll = use[[65, 66, 67]].mean(0)
        mc = (use[48] + use[54]) / 2
        mouth = {"c": (float(mc[0]), float((ul[1] + ll[1]) / 2)), "hw": float(np.linalg.norm(use[54] - use[48]) / 2),
                 "chin": float(use[8][1])}
        # the painting already shows the mouth open (lips apart, teeth) - from the inner lip points
        mouth["open_at_rest"] = bool(float(ll[1] - ul[1]) > 0.10 * 2 * mouth["hw"])
        F["landmarks"] = "68-point (LBF)"
    else:
        brows = []
        for k, ev in enumerate(eyes):
            ex, ey = ev["c"]
            bx = np.array([ex - 1.1 * ev["hw"], ex, ex + 1.1 * ev["hw"]], np.float32)
            by = np.array([ey - 0.36 * iod, ey - 0.42 * iod, ey - 0.38 * iod], np.float32)
            brows.append(np.stack([bx, by], 1) if k == 1 else np.stack([bx, by], 1))
        mc = (m1 + m2) / 2
        hwm = float(np.linalg.norm(m2 - m1) / 2)
        mx_, my_ = _seam(bgr, float(mc[0]), float(mc[1]), max(hwm, 0.25 * iod))     # the real lip line
        mouth = {"c": (mx_, my_), "hw": max(hwm, 0.25 * iod), "chin": float(my_ + 0.75 * iod)}
    mouth.setdefault("open_at_rest", False)        # (5 points cannot tell; the seam test marked closed mouths open)
    F["eyes"], F["brows"], F["mouth"] = eyes, brows, mouth
    F["skin"] = _skin(bgr, mid[0], mid[1] + 0.45 * iod, max(2, int(0.08 * iod)))
    F["lip"] = _skin(bgr, mouth["c"][0], mouth["c"][1], max(2, int(0.15 * mouth["hw"])))
    # (7 Dec 2026, owner's bug report) orientation first, then the method: pitch for front faces, the profile's own
    # silhouette for side faces, and a skull is not a human face
    em = float(mid[1])
    mm = float((m1[1] + m2[1]) / 2)
    r_ = (mm - float(nose[1])) / max(1.0, mm - em)
    F["pitch_ratio"] = round(float(r_), 2)
    # (owner, 7 Dec 2026) small faces: confidence by size - full acting >= 72 px, conservative 48-72 px, none below
    F["confidence"] = "high" if w >= 72 else ("low" if w >= 48 else "none")
    F["eyes_visible"] = _eyes_visible(bgr, F)      # (YuNet's 5 points barely change with pitch - not used to decide)
    F["species"] = _species(bgr, F)
    if kind == "side":
        F["profile"] = _profile(bgr, alpha, F, nose, (m1 + m2) / 2)
    return F


def _gray(bgr):
    import cv2
    return cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)


def _seam(bgr, mx, my, mw):
    """the lip seam = the darkest short horizontal line near the guessed mouth (5-point guesses can be a lip off)"""
    try:
        g = _gray(bgr)
        H, W = g.shape
        best, by = 1e9, my
        for yy in range(int(my - 0.45 * mw), int(my + 0.45 * mw) + 1):
            if 0 <= yy < H:
                seg = g[yy, int(max(0, mx - 0.5 * mw)):int(min(W, mx + 0.5 * mw))]
                if seg.size:
                    v = float(seg.mean()) + 0.6 * abs(yy - my)          # prefer the guess when it is a tie
                    if v < best:
                        best, by = v, float(yy)
        row = g[int(by), int(max(0, mx - 0.8 * mw)):int(min(W, mx + 0.8 * mw))]
        if row.size > 4:
            wts = np.clip(row.max() - row, 0, None) ** 2
            if wts.sum() > 0:
                mx = float(max(0, mx - 0.8 * mw) + (wts * np.arange(len(row))).sum() / wts.sum())
        return mx, by
    except Exception:
        return mx, my


def _open_at_rest(bgr, mouth):
    """the painting already shows an open mouth (dark inside / teeth) - then nothing is painted, only the jaw opens"""
    try:
        g = _gray(bgr)
        mx, my, mw = int(mouth["c"][0]), int(mouth["c"][1]), max(3, int(mouth["hw"]))
        reg = g[max(0, my - mw // 4):my + mw // 4 + 1, max(0, mx - mw // 2):mx + mw // 2 + 1]
        ring = g[max(0, my - mw):my + mw + 1, max(0, mx - mw):mx + mw + 1]
        med = float(np.median(ring)) if ring.size else 0.0
        return bool(reg.size and ring.size and ((reg < 0.45 * med) | (reg > 1.35 * med + 20)).mean() > 0.30)
    except Exception:
        return False


def _eyes_visible(bgr, F):
    """can a viewer SEE the eyes (a light eye white / iris catch-light against the lids)? Eyes painted in deep shadow
    or as dark sockets cannot show a blink - then the blink is 'not applicable', not faked"""
    try:
        g = _gray(bgr)
        x, y, w, h = F["box"]
        ok = 0
        pts = F["eyes"] if F["kind"] != "side" else [{"c": _visible_eye(F), "hw": 0.09 * w}]
        for ev in pts:
            ex, ey, r = int(ev["c"][0]), int(ev["c"][1]), max(2, int(ev["hw"] * 1.1))
            reg = g[max(0, ey - r // 2):ey + r // 2 + 1, max(0, ex - r):ex + r + 1]
            if reg.size and float(np.percentile(reg, 95)) - float(np.percentile(reg, 20)) > 38:
                ok += 1
        return ok >= 1
    except Exception:
        return True


def _species(bgr, F):
    """'skull' when the eyes are dark empty sockets AND rows of teeth show at rest; else 'human'"""
    try:
        import cv2
        x, y, w, h = [int(v) for v in F["box"]]
        gray = cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
        skin = float(np.dot(F["skin"], [0.114, 0.587, 0.299]))
        dark = []
        for ev in F["eyes"]:
            ex, ey, hw = int(ev["c"][0]), int(ev["c"][1]), max(2, int(ev["hw"] * 1.1))
            reg = gray[max(0, ey - hw):ey + hw, max(0, ex - hw):ex + hw]
            if reg.size:
                dark.append(float(np.percentile(reg, 50)) < 0.55 * skin and float(np.percentile(reg, 90)) < 0.9 * skin
                            or float(np.percentile(reg, 50)) < 0.4 * skin)
        mx, my, mw = int(F["mouth"]["c"][0]), int(F["mouth"]["c"][1]), max(3, int(F["mouth"]["hw"]))
        band = gray[max(0, my - mw // 3):my + mw // 3, max(0, mx - mw):mx + mw]
        teeth = 0.0
        if band.size > 10:
            gx = np.abs(np.diff(band, axis=1))
            teeth = float((gx > 28).mean())
        return "skull" if teeth > 0.30 else "human"           # bare rows of teeth at rest (no lips)
    except Exception:
        return "human"


def _profile(bgr, alpha, F, nose, mouth_pt):
    """a side face: which way it looks, its front silhouette (nose - lips - chin) from the cut-out's edge, the lip
    line, the chin and the jaw's hinge under the ear"""
    x, y, w, h = F["box"]
    s = 1.0 if F["yaw"] > 0 else -1.0                     # +1 = looks to the right of the picture
    H, W = alpha.shape[:2]
    ys = np.arange(int(max(0, nose[1] - 0.15 * h)), int(min(H, y + 1.15 * h)))
    xs = []
    for yy in ys:
        row = alpha[yy, int(max(0, x - 0.35 * w)):int(min(W, x + 1.35 * w))] > 0.5
        idx = np.nonzero(row)[0]
        if not len(idx):
            xs.append(np.nan)
            continue
        xs.append(float((idx.max() if s > 0 else idx.min()) + max(0, x - 0.35 * w)))
    xs = np.array(xs, np.float32)
    ok = ~np.isnan(xs)
    if ok.sum() > 5:
        xs[~ok] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], xs[ok])
        k = max(1, int(0.03 * h))
        xs = np.convolve(np.pad(xs, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
    else:
        xs = np.full(len(ys), float(nose[0]), np.float32)
    ym = float(mouth_pt[1])
    try:                                                    # the lip seam: the darkest row just inside the silhouette
        g = _gray(bgr)
        best = 1e9
        for yy in range(int(nose[1] + 0.12 * h), int(min(H - 1, nose[1] + 0.48 * h))):
            fx = float(np.interp(yy, ys, xs))
            xa, xb = sorted((int(fx - s * 0.03 * w), int(fx - s * 0.16 * w)))
            seg = g[yy, max(0, xa):min(W, xb)]
            if seg.size:
                v = float(seg.mean()) + 0.4 * abs(yy - mouth_pt[1])
                if v < best:
                    best, ym = v, float(yy)
    except Exception:
        pass
    xf = float(np.interp(ym, ys, xs))
    # the edge must be the face, not a hand or the hair: it has to be near the nose's own x
    if abs(xf - float(nose[0])) > 0.45 * w:
        xf = float(nose[0]) + s * 0.04 * w
        xs = np.full(len(ys), xf, np.float32)
    return {"s": s, "ys": ys.astype(np.float32), "xs": xs, "ym": ym, "xf": xf,
            "chin": float(min(y + 1.08 * h, ym + 0.42 * h)), "depth": 0.13 * w,
            "pivot": (float(xf - s * 0.62 * w), float(ym - 0.30 * h))}


def analyse(L, seed=0):
    """faces, bodies and the split between the people - once per painting (cached in L)"""
    if "act" in L:
        return L["act"]
    A = {"faces": [], "people": [], "ok": False, "notes": []}
    L["act"] = A
    if not L.get("has_fg"):
        A["notes"].append("no person cut out of this picture")
        return A
    import cv2
    bgr = L["fg"]
    alpha = L["fg_a"]
    H, W = alpha.shape[:2]
    try:
        rows = _yunet(bgr)
    except Exception as e:
        rows = []
        A["notes"].append("face finder failed: " + str(e)[:80])
    rows = sorted(rows, key=lambda r: r[0])
    lms = None
    try:
        lms = _lbf(bgr, [[int(v) for v in r[:4]] for r in rows])
    except Exception as e:
        A["notes"].append("landmarks failed: " + str(e)[:80])
    for i, r in enumerate(rows):
        F = _face(r, lms[i] if lms is not None and i < len(lms) else None, bgr, alpha)
        if F["on_person"]:
            A["faces"].append(F)
    try:
        poses = _poses(bgr)
    except Exception as e:
        poses = []
        A["notes"].append("pose finder failed: " + str(e)[:80])
    # one person per face (and per body without a found face)
    people = []
    for F in A["faces"]:
        x, y, w, h = F["box"]
        people.append({"face": F, "pose": None, "c": (x + w / 2, y + h / 2), "head_h": h})
    for P in poses:
        vis = P[:, 3] > 0.5
        if vis.sum() < 6:
            continue
        nose = P[0, :2]
        best, bd = None, 1e9
        for q in people:
            d = math.hypot(q["c"][0] - nose[0], q["c"][1] - nose[1])
            if d < bd:
                best, bd = q, d
        if best is not None and bd < 1.2 * best["head_h"] and best["pose"] is None:
            best["pose"] = P
        else:
            xs, ys = P[vis, 0], P[vis, 1]
            people.append({"face": None, "pose": P, "c": (float(nose[0]), float(nose[1])),
                           "head_h": max(20.0, 0.13 * float(ys.max() - ys.min()))})
    if not people:
        A["notes"].append("no face or body found - only the old breathing")
        return A
    # the cut-out split between the people: nearest person's head (column-weighted)
    small = 4
    gy, gx = np.mgrid[0:H:small, 0:W:small].astype(np.float32)
    dist = np.stack([np.abs(gx - p["c"][0]) * 1.0 + np.maximum(0, p["c"][1] - gy) * 0.4 for p in people], 0)
    lab = np.argmin(dist, 0)
    am = cv2.resize(alpha, (gx.shape[1], gx.shape[0]), interpolation=cv2.INTER_AREA) > 0.1
    rng = random.Random(seed)
    for k, p in enumerate(people):
        m = ((lab == k) & am).astype(np.float32)
        if m.sum() < 30:
            p["mask"] = None
            continue
        ys, xs = np.nonzero(m)
        p["bbox"] = (int(xs.min() * small), int(ys.min() * small), int(xs.max() * small + small),
                     int(ys.max() * small + small))
        p["mask"] = cv2.GaussianBlur(cv2.dilate(m, np.ones((5, 5), np.uint8)), (0, 0), 2.0)
        p["height"] = float(p["bbox"][3] - p["bbox"][1])
        p["blinks"] = _blink_times(rng)
        p["ph"] = rng.uniform(0, 6.28)
        p["st"] = {"brow": 0.0, "inner": 0.0, "frown": 0.0, "gx": 0.0, "gy": 0.0, "open": 0.0, "wide": 0.5,
                   "round": 0.0, "corner": 0.0, "fear": 0.0, "lift": 0.0, "t": None}
        p["_shoulders"] = _shoulders(p)
    A["people"] = [p for p in people if p.get("mask") is not None]
    A["ok"] = bool(A["people"])
    A["small"] = small
    return A


def _look(bgr, box):
    """a person's look for telling the cast apart: hair colour + clothes below the face (painted art keeps these)"""
    import cv2
    x, y, w, h = [int(v) for v in box]
    H, W = bgr.shape[:2]
    lab = cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB)

    def hist(x0, y0, x1, y1):
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return np.full(216, 1 / 216.0, np.float32)
        hh = cv2.calcHist([lab[y0:y1, x0:x1]], [0, 1, 2], None, [6, 6, 6], [0, 256, 0, 256, 0, 256]).flatten()
        return (hh / max(1.0, hh.sum())).astype(np.float32)
    return hist(x, y - int(0.25 * h), x + w, y + int(0.15 * h)), hist(x - w // 2, y + int(1.2 * h), x + int(1.5 * w),
                                                                       y + int(2.6 * h))


def identify(L, sheet, names):
    """who is who in this painting: each face against the cast sheet (names left -> right). A name is given only
    with a clear margin - unsure = unknown (then nobody's mouth is moved for a line in a many-face shot)"""
    import cv2
    A = analyse(L)
    if A.get("_identified") or not sheet or not names or not os.path.exists(sheet):
        return A
    A["_identified"] = True
    try:
        img = cv2.imread(sheet)
        if img is None or model("yunet") is None:
            return A
        if img.shape[1] < 900:
            img = cv2.resize(img, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
        rows = sorted(_yunet(img.astype(np.float32)), key=lambda r: r[0])
        if len(rows) != len(names):
            A["notes"].append(f"cast sheet: {len(rows)} faces for {len(names)} names - nobody named")
            return A
        refs = [_look(img, r[:4]) for r in rows]
        for p in A["people"]:
            F = p.get("face")
            if not F:
                continue
            mine = _look(L["fg"], F["box"])
            sc = [0.5 * cv2.compareHist(mine[0], r[0], cv2.HISTCMP_INTERSECT)
                  + cv2.compareHist(mine[1], r[1], cv2.HISTCMP_INTERSECT) for r in refs]
            order = np.argsort(sc)[::-1]
            if sc[order[0]] >= 0.55 and (len(sc) < 2 or sc[order[0]] - sc[order[1]] >= 0.08):
                p["who"] = names[int(order[0])]
                p["who_score"] = round(float(sc[order[0]]), 2)
    except Exception as e:
        A["notes"].append("cast match failed: " + str(e)[:60])
    return A


def speaker_index(people, name, speaking):
    """which person speaks this line: the one named, else the only front face when nobody is named; None when the
    speaker is not (surely) in the picture - a wrong mouth is worse than none"""
    if not speaking:
        return None
    cand = [(k, p) for k, p in enumerate(people) if p.get("face") and p["face"]["kind"] != "side"]
    nm = str(name or "").strip().lower()
    if nm:
        for k, p in enumerate(people):
            if str(p.get("who", "")).lower() == nm:
                return k if p.get("face") and p["face"]["kind"] != "side" else None
        if any(p.get("who") for p in people):
            return None                                       # the people here are known, and it is not them
    if len(cand) == 1 and sum(1 for p in people if p.get("face")) == 1:
        return cand[0][0]
    return None


def _blink_times(rng, length=900.0):
    out, t = [], rng.uniform(0.6, 2.6)
    while t < length:
        out.append(t)
        t += rng.uniform(2.5, 5.0)
    return out


def _shoulders(p):
    """the handles of one body: [(x, y, kind)] - from the pose, else guessed under the face"""
    P = p.get("pose")
    hs = []
    if P is not None:
        for i, kind in ((11, "shoulder"), (12, "shoulder"), (13, "elbow"), (14, "elbow"), (15, "wrist"), (16, "wrist"),
                        (23, "fixed"), (24, "fixed"), (25, "fixed"), (26, "fixed"), (27, "fixed"), (28, "fixed"),
                        (0, "head")):
            if P[i, 3] > 0.5:
                hs.append((float(P[i, 0]), float(P[i, 1]), kind, i))
    if not any(k == "shoulder" for _, _, k, _ in hs) and p.get("face"):
        x, y, w, h = p["face"]["box"]
        hs += [(x - 0.25 * w, y + 1.45 * h, "shoulder", 11), (x + 1.25 * w, y + 1.45 * h, "shoulder", 12),
               (x + w / 2, y + h / 2, "head", 0)]
    if "bbox" in p:
        bx0, by0, bx1, by1 = p["bbox"]
        hs += [(bx0, by1, "fixed", -1), (bx1, by1, "fixed", -2), ((bx0 + bx1) / 2, by1, "fixed", -3)]
    return hs


# ===================================================================== per-frame acting
EMO_FACE = {   # brow raise, inner-up, frown, mouth corner (+ up / - down), parted lips, eye widen, squint, lip press
    "scared": (0.9, 0.7, 0.0, -0.35, 0.16, 0.9, 0.0, 0.0), "fear": (0.9, 0.7, 0.0, -0.35, 0.16, 0.9, 0.0, 0.0),
    "terrified": (1.0, 0.8, 0.0, -0.45, 0.24, 1.0, 0.0, 0.0), "shock": (1.0, 0.3, 0.0, 0.0, 0.34, 1.0, 0.0, 0.0),
    "surprised": (0.9, 0.2, 0.0, 0.0, 0.22, 0.8, 0.0, 0.0), "shout": (0.5, 0.0, 0.5, 0.0, 0.0, 0.3, 0.0, 0.0),
    "sad": (0.1, 0.9, 0.0, -0.55, 0.0, 0.0, 0.25, 0.0), "crying": (0.2, 1.0, 0.0, -0.75, 0.06, 0.0, 0.45, 0.0),
    "angry": (0.0, 0.0, 1.0, -0.35, 0.0, 0.0, 0.55, 1.0), "suspicious": (0.0, 0.0, 0.5, -0.1, 0.0, 0.0, 0.45, 0.4),
    "confused": (0.5, 0.1, 0.25, -0.1, 0.0, 0.2, 0.1, 0.0), "happy": (0.3, 0.0, 0.0, 0.65, 0.0, 0.0, 0.2, 0.0),
    "laugh": (0.4, 0.0, 0.0, 0.85, 0.28, 0.0, 0.35, 0.0), "evil": (0.0, 0.0, 0.6, 0.55, 0.0, 0.0, 0.4, 0.3),
    "whisper": (0.3, 0.4, 0.0, -0.1, 0.0, 0.3, 0.0, 0.0), "calm": (0.0, 0.0, 0.0, 0.05, 0.0, 0.0, 0.0, 0.0),
    "": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
}


def _emo_key(emo):
    e = str(emo or "").lower()
    for k in EMO_FACE:
        if k and k in e:
            return k
    return ""


def _approach(st, key, target, dt, tau):
    st[key] = st.get(key, 0.0) + (target - st.get(key, 0.0)) * (1.0 - math.exp(-dt / max(1e-3, tau)))


def _remap_region(src, alpha, x0, y0, x1, y1, DX, DY):
    import cv2
    gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    mx, my = (gx - DX).astype(np.float32), (gy - DY).astype(np.float32)
    src[y0:y1, x0:x1] = cv2.remap(src, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if alpha is not None:
        alpha[y0:y1, x0:x1] = cv2.remap(alpha, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def _visible_eye(F):
    """a side face: the eye a viewer sees is the one BEHIND the nose (YuNet's other 'eye' lands on the nose bridge)"""
    es = sorted(F["eyes"], key=lambda e: e["c"][0])
    s = 1.0 if F["yaw"] > 0 else -1.0
    e = es[0] if s > 0 else es[-1]
    return float(e["c"][0]), float(e["c"][1])


def _eye_fields(ev, st, blink, gx, gy, DX, DY, paint, side=False):
    travel = 2.7 if side else 2.15                              # (a side eye's lid has further to go)
    """one eye: gaze (the iris moves inside, the outline stays), widen / squint, and the blink - the painted upper lid
    slides down over the eye (its own skin, stretched), fully closed at the middle of the blink"""
    ex, ey = ev["c"]
    hw, hh = ev["hw"], ev["hh"]
    u = (gx - ex) / hw
    v = (gy - ey) / hh
    r2 = u * u + v * v
    if not side:
        g = np.clip(1.0 - r2 / 0.81, 0, 1) ** 1.5
        DX += g * st["gx"] * 0.30 * hw
        DY += g * st["gy"] * 0.20 * hh
    # widen (fear): the eye opening stretches a little up and down from its middle; squint (anger): it narrows
    wd = 0.16 * st.get("widen", 0.0) - 0.0 * st.get("squint", 0.0)
    if abs(wd) > 0.005:
        ge = np.clip(1.0 - r2 / 2.2, 0, 1)
        DY += ge * (gy - ey) * wd
    lid = float(np.clip(blink + 0.42 * st.get("squint", 0.0), 0.0, 1.0))
    if lid > 0.01:
        prof = np.sqrt(np.clip(1.0 - u * u, 0, 1))             # the lid is deepest in the middle
        top = ey - hh * prof
        edge = top + lid * travel * hh * prof                  # where the lid's edge is now
        A = top - 1.0 * hh                                      # the lid skin is anchored above (less stretch)
        inside = (gy >= A) & (gy <= edge) & (np.abs(u) < 1.08)
        ys_ = A + (gy - A) * (top - A) / np.maximum(1e-3, edge - A)
        wx_ = np.clip((1.08 - np.abs(u)) / 0.3, 0, 1)
        DY += np.where(inside, (gy - ys_) * wx_, 0.0)
        paint.append(("lash", ex, ey, hw, hh, lid * travel / 2.15))
        if st.get("squint", 0.0) > 0.05:                         # the lower lid rises a little too
            bot = ey + hh * prof
            up = 0.25 * st["squint"] * hh * prof
            below = (gy > ey) & (gy <= bot + 0.6 * hh) & (np.abs(u) < 1.05)
            DY -= np.where(below, up * np.clip(1.0 - (gy - bot) / (0.6 * hh), 0, 1) * wx_, 0.0)


def _face_fields(F, st, blink, H, W):
    """the face's own warp field over its box, by orientation: front / three-quarter (eyes, brows, mouth from the
    landmarks), side (the visible eye's blink, the brow, the profile's own jaw + lips), skull (jaw only)"""
    x, y, w, h = F["box"]
    iod = max(F["iod"], 0.25 * w)
    x0, y0 = int(max(0, x - 0.35 * w)), int(max(0, y - 0.35 * h))
    x1, y1 = int(min(W, x + 1.35 * w)), int(min(H, y + 1.6 * h))
    gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    DX = np.zeros_like(gx)
    DY = np.zeros_like(gy)
    paint = []
    skull = F.get("species") == "skull"
    side = F["kind"] == "side"
    conf = F.get("confidence", "high")
    if conf == "none":
        return x0, y0, x1, y1, DX, DY, paint
    k_amp = 1.0 if conf == "high" else 0.6                   # small faces: conservative
    # --- eyes
    if not skull and F.get("eyes_visible", True):
        if side:
            ve = _visible_eye(F)
            ev = {"c": ve, "hw": max(3.0, 0.085 * w), "hh": max(1.5, 0.045 * w)}
            if ev["hw"] >= 3.0:
                _eye_fields(ev, st, blink, gx, gy, DX, DY, paint, side=True)
        elif F["eyes"][0]["hw"] >= 3.5:
            for ev in F["eyes"]:
                _eye_fields(ev, st, blink, gx, gy, DX, DY, paint)
    # --- brows
    if not skull:
        brows = F["brows"] if not side else [np.array([[_visible_eye(F)[0] + d * 0.08 * w,
                                                        _visible_eye(F)[1] - 0.13 * h]
                                                       for d in (-1, 0, 1)], np.float32)]
        for k, pts in enumerate(brows):
            n = len(pts)
            for j, (bx, by) in enumerate(pts):
                inner = (j / max(1, n - 1)) if k == 0 else (1.0 - j / max(1, n - 1))     # 1 at the nose side
                if side:
                    inner = 0.8
                sa = (1.7 if side else 1.0) * k_amp
                dy = -(st["brow"] * 0.13 + st["inner"] * 0.14 * inner ** 2 - st["frown"] * 0.13 * inner) * iod * sa
                dx = (st["frown"] * 0.08 * inner) * iod * (1 if k == 0 else -1) * (0 if side else 1)
                gk = np.exp(-((gx - bx) ** 2 + (gy - by) ** 2) / (2 * (0.16 * iod) ** 2))
                DX += gk * dx / max(1, n * 0.55)
                DY += gk * dy / max(1, n * 0.55)
    # --- mouth
    o = float(st["open"])
    if side and F.get("profile"):
        _profile_mouth(F, st, gx, gy, DX, DY, paint, paint_ok=(conf == "high"))
    elif skull:
        mo = F["mouth"]
        mx, my, mw = mo["c"][0], mo["c"][1], mo["hw"]
        J = o * 0.55 * mw
        if J > 0.3:
            chin = max(mo["chin"], my + 0.9 * mw)
            wxm = np.clip(1.0 - np.abs(gx - mx) / (1.5 * mw), 0, 1) ** 0.5
            below = _smooth(my - 0.02 * mw, my + 0.08 * mw, gy) * (1.0 - _smooth(chin + 0.2 * mw, chin + 0.9 * mw, gy))
            DY += J * below * wxm                              # the lower jaw comes down rigidly (teeth part)
            paint.append(("gap", mx, my, mw * 0.85, J))
        if st.get("fear", 0.0) > 0.1 or st.get("frown", 0.0) > 0.3:  # a supernatural glow in the sockets
            for ev in F["eyes"]:
                paint.append(("glow", ev["c"][0], ev["c"][1], max(3.0, 1.3 * ev["hw"]),
                              max(st.get("fear", 0.0), st.get("frown", 0.0))))
    else:
        mo = F["mouth"]
        if (o > 0.02 or abs(st["corner"]) > 0.05 or st.get("press", 0) > 0.05) and mo["hw"] >= 4.0:
            mx, my, mw = mo["c"][0], mo["c"][1], mo["hw"]
            rnd = float(st["round"])
            J = o * 0.42 * mw * (0.6 if mo.get("open_at_rest") else 1.0)   # a painted open mouth: less stretch
            chin = max(mo["chin"], my + 0.9 * mw)
            wxm = np.exp(-((gx - mx) / (1.25 * mw)) ** 2)
            below = _smooth(my - 0.06 * mw, my + 0.20 * mw, gy) * (1.0 - _smooth(chin, chin + 0.7 * mw, gy))
            DY += J * below * wxm
            above = (1.0 - _smooth(my - 0.35 * mw, my, gy)) * _smooth(my - 0.7 * mw, my - 0.35 * mw, gy)
            DY -= (0.18 + 0.12 * rnd) * J * above * wxm
            near = np.exp(-((gx - mx) ** 2 / (2 * (1.1 * mw) ** 2) + (gy - my) ** 2 / (2 * (0.6 * mw) ** 2)))
            # A / E / I pull the corners out, O / U draw them in towards the middle (a round, narrow mouth)
            wide = ((st["wide"] - 0.5) * 0.34 - rnd * 0.20) * k_amp
            DX += (gx - mx) * wide * near
            DY -= st["corner"] * 0.12 * mw * near * np.clip(np.abs(gx - mx) / mw, 0, 1)
            pr = st.get("press", 0.0)                           # anger: the lips pressed together
            if pr > 0.02:
                DY -= (gy - my) * 0.14 * pr * near * np.clip(1.0 - np.abs(gy - my) / (0.35 * mw), 0, 1)
            if rnd > 0.05 and o > 0.02:                        # O / U: the lips pucker - pushed up and down
                pk = np.exp(-(((gx - mx) / (0.45 * mw)) ** 2 + ((gy - my) / (0.35 * mw)) ** 2))
                DY += np.sign(gy - my) * 0.04 * mw * rnd * min(1.0, 2 * o) * pk * k_amp
            if o > 0.04 and not mo.get("open_at_rest") and conf == "high":
                paint.append(("mouth", mx, my, mw, J, st["wide"], rnd))
    return x0, y0, x1, y1, DX, DY, paint


def _profile_mouth(F, st, gx, gy, DX, DY, paint, paint_ok=True):
    """a side face speaks: the lower jaw turns down round its hinge under the ear (A: wide, O: little), the lips
    push forward for O / U, and the dark opening shows only at the lips' front - the nose, the upper lip and the
    chin's own drawing are kept"""
    P = F["profile"]
    s, ym, xf, chin = P["s"], P["ym"], P["xf"], P["chin"]
    px, py = P["pivot"]
    o, rnd = float(st["open"]), float(st["round"])
    w = F["box"][2]
    pr = float(st.get("press", 0.0))
    if pr > 0.02:                                                # anger: the lips pressed, the jaw set (side)
        lipz = np.exp(-(((gx - (xf - s * 0.08 * w)) / (0.12 * w)) ** 2 + ((gy - ym) / (0.08 * w)) ** 2))
        DY -= (gy - ym) * 0.35 * pr * lipz
        DX -= s * 0.02 * w * pr * lipz
    th = math.radians(15.0) * o * (1.0 - 0.55 * rnd)             # the jaw's turn
    rx, ry = gx - px, gy - py
    front = np.clip(s * (gx - px) / (0.35 * w), 0, 1)             # in front of the hinge only
    below = _smooth(ym - 0.01 * w, ym + 0.05 * w, gy) * (1.0 - _smooth(chin + 0.10 * w, chin + 0.45 * w, gy))
    wgt = front * below
    a = s * th * wgt
    DX += (rx * np.cos(a) - ry * np.sin(a)) - rx
    DY += (rx * np.sin(a) + ry * np.cos(a)) - ry
    if rnd > 0.05 and o > 0.02:                                  # O / U: the lips come forward a little
        lip = np.exp(-(((gx - (xf - s * 0.06 * w)) / (0.10 * w)) ** 2 + ((gy - ym) / (0.07 * w)) ** 2))
        DX += s * 0.045 * w * rnd * min(1.0, o * 2.0) * lip
    if o > 0.04 and paint_ok:
        # where the lower lip's front went: the hinge turn applied to the lip point
        lx, ly = xf - px, ym - py
        aa = s * th
        nlx, nly = lx * math.cos(aa) - ly * math.sin(aa), lx * math.sin(aa) + ly * math.cos(aa)
        paint.append(("profile_gap", xf, ym, px + nlx, py + nly, s, P["depth"] * (0.55 if rnd > 0.5 else 1.0),
                      0.6 if rnd > 0.5 else 1.0))


def _paint(src, F, items, alpha=None):
    import cv2
    H_, W_ = src.shape[:2]
    for it in items:
        if it[0] == "glow":
            _, ex, ey, r, k = it
            x0, x1, y0, y1 = int(ex - 2 * r), int(ex + 2 * r) + 1, int(ey - 2 * r), int(ey + 2 * r) + 1
            if x0 < 0 or y0 < 0 or y1 > H_ or x1 > W_:
                continue
            gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            m = np.exp(-((gx - ex) ** 2 + (gy - ey) ** 2) / (2 * r * r)) * min(1.0, k) * 0.55
            reg = src[y0:y1, x0:x1]
            bright = np.clip(reg.mean(-1, keepdims=True) / 255.0, 0, 1)
            src[y0:y1, x0:x1] = reg + m[..., None] * bright * np.array([40, 140, 255], np.float32)
            continue
        if it[0] == "lash":
            _, ex, ey, hw, hh, b = it
            x0, x1 = int(ex - 1.2 * hw), int(ex + 1.2 * hw) + 1
            prof_y = ey - hh + b * 2.15 * hh
            y0, y1 = int(prof_y - 0.5 * hh - 2), int(prof_y + 0.5 * hh + 3)
            if x1 <= x0 or y1 <= y0 or x0 < 0 or y0 < 0 or y1 > H_ or x1 > W_:
                continue
            gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            u = (gx - ex) / hw
            prof = np.sqrt(np.clip(1.0 - u * u, 0, 1))
            edge = ey - hh * prof + b * 2.15 * hh * prof
            th = max(0.7, 0.11 * hh)                                  # a thin lash line (no dark smear)
            m = np.exp(-((gy - edge) / th) ** 2) * (prof > 0.15) * min(1.0, b * 1.4)
            src[y0:y1, x0:x1] *= (1.0 - 0.38 * m)[..., None]
        elif it[0] == "mouth":
            _, mx, my, mw, J, wide, rnd = it
            ax = mw * (0.62 + 0.28 * (wide - 0.5)) * (1.0 - 0.55 * rnd)       # O: a narrow, round opening
            ay = max(1.0, 0.48 * J) * (1.0 + 0.6 * rnd)
            if rnd > 0.5:
                ax = min(ax, 1.05 * ay)                                       # O / U: a round hole
            cy = my + 0.42 * J
            x0, x1 = int(mx - ax - 3), int(mx + ax + 4)
            y0, y1 = int(cy - ay - 3), int(cy + ay + 4)
            if x0 < 0 or y0 < 0 or y1 > H_ or x1 > W_ or ay < 1.2:
                continue
            gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            d = ((gx - mx) / ax) ** 2 + ((gy - cy) / ay) ** 2
            m = np.clip((1.0 - d) / 0.45, 0, 1) ** 1.3
            reg = src[y0:y1, x0:x1]
            # the inside is the painting's own pixels made dark and warm (keeps the light and the texture)
            tint = np.clip(F["lip"] / max(1.0, float(F["lip"].max())), 0.3, 1.0) * np.array([0.75, 0.8, 1.0], np.float32)
            inside = reg * 0.22 * tint + 6.0
            core = np.clip(1.0 - d, 0, 1) ** 0.8                     # darker in the middle, like a real mouth
            inside = inside * (1.0 - 0.45 * core[..., None])
            if J > 4.0 and rnd < 0.5:                               # a soft hint of the upper teeth
                tm = np.clip(1.0 - (gy - (cy - ay)) / max(1.0, 0.35 * ay), 0, 1) * np.clip(1 - np.abs(gx - mx) / (0.7 * ax), 0, 1)
                tooth = np.clip(F["skin"] * 0.5 + 60, 0, 215)
                inside = inside * (1 - 0.6 * tm[..., None]) + tooth * (0.6 * tm[..., None])
            src[y0:y1, x0:x1] = reg * (1 - m[..., None]) + inside * m[..., None]
        elif it[0] == "gap":                                        # skull: the dark between the teeth rows
            _, mx, my, mw, J = it
            x0, x1, y0, y1 = int(mx - mw), int(mx + mw) + 1, int(my - 1), int(my + J + 2)
            if x0 < 0 or y0 < 0 or y1 > H_ or x1 > W_ or J < 1.0:
                continue
            gy, gx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            m = (np.clip(1.0 - np.abs(gx - mx) / mw, 0, 1) ** 0.6) * np.clip(np.minimum(gy - my, my + J - gy) / 1.5, 0, 1)
            src[y0:y1, x0:x1] *= (1.0 - 0.85 * m)[..., None]
        elif it[0] == "profile_gap":                                # side view: a dark wedge at the lips' front
            _, xf, ym, lx, ly, s, depth, scale = it
            xin = xf - s * depth
            pts = np.array([[xin, ym + 0.15 * (ly - ym)], [xf - s * 1.5, ym], [lx - s * 2.0, ly]], np.float32)
            x0, y0 = int(pts[:, 0].min() - 4), int(pts[:, 1].min() - 4)
            x1, y1 = int(pts[:, 0].max() + 5), int(pts[:, 1].max() + 5)
            if x0 < 0 or y0 < 0 or y1 > H_ or x1 > W_ or abs(ly - ym) < 1.2:
                continue
            m = np.zeros((y1 - y0, x1 - x0), np.float32)
            cv2.fillConvexPoly(m, np.round((pts - [x0, y0]) * 4).astype(np.int32), 1.0, lineType=cv2.LINE_AA, shift=2)
            m = cv2.GaussianBlur(m, (0, 0), 0.9) * scale
            if alpha is not None:                                 # only on the face itself, never outside it
                m *= np.clip((alpha[y0:y1, x0:x1] - 0.6) / 0.3, 0, 1)
            reg = src[y0:y1, x0:x1]
            src[y0:y1, x0:x1] = reg * (1 - 0.6 * m[..., None])


def _body_field(p, st, sec, speaking, stress, motion, H, W):
    """RBF warp field from the body's handles (shoulders, elbows, wrists move; hips, knees, feet stay)"""
    hs = p["_shoulders"]
    if not hs or "bbox" not in p:
        return None
    ht = max(60.0, p["height"])
    br = math.sin(2 * math.pi * (0.48 if st["fear"] > 0.5 else 0.25) * sec + p["ph"])
    amp = 0.007 * ht * (1.0 + 0.8 * st["fear"])               # (7 Dec 2026: calmer - no 'floating' body)
    ctr = float(np.mean([h_[0] for h_ in hs if h_[2] == "shoulder"] or [p["c"][0]]))
    trem = st["fear"] * 0.0035 * ht * math.sin(2 * math.pi * 8.5 * sec + p["ph"])
    lift = st["lift"]                                       # a speaker's hand on the stresses (0..1, eased)
    pts, ds = [], []
    wr = [h_ for h_ in hs if h_[2] == "wrist"]
    gest = max(wr, key=lambda h_: -h_[1])[3] if wr else None     # the higher wrist gestures
    for (x, y, kind, idx) in hs:
        if kind == "fixed":
            d = (0.0, 0.0)
        elif kind == "shoulder":
            inward = (ctr - x) * 0.04 * st["fear"]
            d = (inward + trem, -amp * (0.5 + 0.5 * br) - 0.022 * ht * st["fear"])
        elif kind == "head":
            d = (0.0, -0.7 * amp * (0.5 + 0.5 * br) - 0.012 * ht * st["fear"])
        elif kind == "elbow":
            d = (trem * 0.6, -0.6 * amp * (0.5 + 0.5 * br) - 0.012 * ht * st["fear"])
        else:   # wrist
            g = lift if idx == gest else 0.0
            side = 1.0 if x > ctr else -1.0
            d = (trem * 1.4 + side * 0.008 * ht * g, -0.35 * amp * (0.5 + 0.5 * br) - 0.022 * ht * g)
        if motion in ("walk", "run") and kind in ("fixed",) and idx in (25, 26, 27, 28):
            ph = 1.0 if idx in (25, 27) else -1.0
            s_ = math.sin(sec * math.pi * (1.8 if motion == "walk" else 3.0)) * ph
            d = (0.035 * ht * s_ * (1.0 if idx in (27, 28) else 0.5), -0.015 * ht * max(0.0, s_))
        pts.append((x, y))
        ds.append(d)
    pts = np.array(pts, np.float32)
    ds = np.array(ds, np.float32)
    if np.abs(ds).max() < 0.05:
        return None
    sig = 0.17 * ht
    Kd = np.exp(-((pts[:, None, :] - pts[None, :, :]) ** 2).sum(-1) / (2 * sig * sig)) + 1e-3 * np.eye(len(pts))
    try:
        wts = np.linalg.solve(Kd, ds)
    except np.linalg.LinAlgError:
        return None
    bx0, by0, bx1, by1 = p["bbox"]
    m = int(0.06 * ht)
    x0, y0, x1, y1 = max(0, bx0 - m), max(0, by0 - m), min(W, bx1 + m), min(H, by1 + 2)
    s = 4
    gy, gx = np.mgrid[y0:y1:s, x0:x1:s].astype(np.float32)
    K = np.exp(-((gx[..., None] - pts[:, 0]) ** 2 + (gy[..., None] - pts[:, 1]) ** 2) / (2 * sig * sig))
    D = K @ wts
    lim = 0.06 * ht
    D = np.clip(D, -lim, lim)
    sm = p["small"] if "small" in p else 4
    import cv2
    mk = p["mask"]
    my0, mx0 = y0 // sm, x0 // sm
    mm = mk[my0:my0 + D.shape[0], mx0:mx0 + D.shape[1]]
    if mm.shape != D.shape[:2]:
        mm = cv2.resize(mk, (W // sm, H // sm))[my0:my0 + D.shape[0], mx0:mx0 + D.shape[1]]
        mm = np.pad(mm, ((0, D.shape[0] - mm.shape[0]), (0, D.shape[1] - mm.shape[1])))
    D *= np.clip(mm, 0, 1)[..., None]
    DX = cv2.resize(D[..., 0], (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
    DY = cv2.resize(D[..., 1], (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
    return x0, y0, x1, y1, DX, DY


def frame(L, src, alpha, sec, ctx=None):
    """one frame of acting on the painting (src BGR float32 full frame, alpha full frame). ctx:
    speaking (bool), speaker (index of the speaking person or None = the main face), mouth (open, wide, round),
    emo (str), motion (verb), stress (0..1 voice stress now), dt (s since the last frame)"""
    A = L.get("act")
    if not A or not A.get("ok"):
        return src, alpha
    ctx = ctx or {}
    H, W = alpha.shape[:2]
    src = src.copy()
    alpha = alpha.copy()
    dt = float(ctx.get("dt", 0.04))
    emo = _emo_key(ctx.get("emo"))
    people = A["people"]
    spk = ctx.get("speaker")
    if spk is None and ctx.get("speaker_pick") and ctx.get("speaking"):     # (tests) 'side' / 'largest'
        cand = [k for k, p in enumerate(people) if p.get("face")]
        if ctx["speaker_pick"] == "side":
            cand = [k for k in cand if people[k]["face"]["kind"] == "side"] or cand
        if cand:
            spk = max(cand, key=lambda k: people[k]["face"]["box"][2])
    if spk is None:
        spk = speaker_index(people, ctx.get("speaker_name"), ctx.get("speaking"))
    if ctx.get("blinks") is not None:
        for p in people:
            p["blinks"] = list(ctx["blinks"])
    A["last_speaker"] = spk
    for k, p in enumerate(people):
        st = p["st"]
        is_spk = bool(ctx.get("speaking")) and k == spk
        e = emo if (is_spk or len(people) == 1 or k == ctx.get("emo_person")
                    or emo in ("scared", "fear", "terrified", "shock")) else ""
        tb, ti, tf, tc, tparted, twid, tsq, tpr = EMO_FACE.get(e, EMO_FACE[""])
        _approach(st, "widen", twid, dt, 0.25)
        _approach(st, "squint", tsq, dt, 0.3)
        _approach(st, "press", tpr, dt, 0.3)
        tb += 0.08 * math.sin(sec * 0.37 + p["ph"])                    # small living brow
        _approach(st, "brow", tb, dt, 0.25)
        _approach(st, "inner", ti, dt, 0.3)
        _approach(st, "frown", tf, dt, 0.3)
        _approach(st, "corner", tc, dt, 0.4)
        _approach(st, "fear", 1.0 if e in ("scared", "fear", "terrified") else 0.0, dt, 0.5)
        mo = ctx.get("mouth") if is_spk else None
        if mo:
            st["open"], st["wide"], st["round"] = float(mo[0]), float(mo[1]), float(mo[2])
        else:
            _approach(st, "open", tparted, dt, 0.08)
            _approach(st, "wide", 0.5, dt, 0.1)
            _approach(st, "round", 0.0, dt, 0.1)
        _approach(st, "lift", float(ctx.get("stress", 0.0)) if is_spk else 0.0, dt, 0.35)
        # gaze: a listener looks at the speaker, fear darts, else slow looks
        if st["fear"] > 0.5:
            gtx = 0.7 * math.sin(sec * 2.3 + p["ph"]) * (1 if math.sin(sec * 0.9 + p["ph"]) > 0 else -1)
        elif spk is not None and k != spk and spk < len(people):
            gtx = float(np.clip((people[spk]["c"][0] - p["c"][0]) / 120.0, -0.8, 0.8))
        else:
            gtx = 0.35 * math.sin(sec * 0.31 + p["ph"]) + 0.25 * (1 if math.sin(sec * 0.17 + p["ph"]) > 0.6 else 0)
        _approach(st, "gx", gtx, dt, 0.12)
        _approach(st, "gy", 0.25 if e in ("sad", "crying") else 0.0, dt, 0.3)
        # blink
        blink = 0.0
        if p["blinks"]:
            per = 0.55 if st["fear"] > 0.5 else 1.0
            for b0 in p["blinks"]:
                tt = (sec - b0 * per) / 0.18
                if 0.0 <= tt < 1.0:
                    blink = math.sin(math.pi * tt) ** 0.7
                    break
        F = p.get("face")
        if F is not None and os.environ.get("C25D_ACT_FACE", "1") != "0":
            x0, y0, x1, y1, DX, DY, paint = _face_fields(F, st, blink, H, W)
            if np.abs(DX).max() > 0.02 or np.abs(DY).max() > 0.02:
                _remap_region(src, alpha, x0, y0, x1, y1, DX, DY)
            _paint(src, F, paint, alpha)
        if os.environ.get("C25D_ACT_BODY", "1") != "0":
            bf = _body_field(p, st, sec, is_spk, st["lift"], ctx.get("motion", "idle"), H, W)
            if bf is not None:
                _remap_region(src, alpha, *bf)
    return src, alpha


# ===================================================================== QA helpers (never used in a video)
def debug_sheet(L, path):
    """a QA picture: the found faces, their kind and landmarks, the bodies' handles - for the report only"""
    import cv2
    A = analyse(L)
    img = np.clip(L["fg"], 0, 255).astype(np.uint8).copy()
    for p in A.get("people", []):
        F = p.get("face")
        if F:
            x, y, w, h = [int(v) for v in F["box"]]
            cv2.rectangle(img, (x, y), (x + w, y + h), (0, 200, 255), 2)
            cv2.putText(img, f"{F['kind']} {F['landmarks'][:6]}", (x, max(12, y - 6)), 0, 0.45, (0, 200, 255), 1)
            for ev in F["eyes"]:
                cv2.ellipse(img, (int(ev["c"][0]), int(ev["c"][1])), (int(ev["hw"]), int(ev["hh"])), 0, 0, 360,
                            (0, 255, 0), 1)
            for b in F["brows"]:
                for bx, by in b:
                    cv2.circle(img, (int(bx), int(by)), 2, (255, 255, 0), -1)
            mo = F["mouth"]
            cv2.ellipse(img, (int(mo["c"][0]), int(mo["c"][1])), (int(mo["hw"]), 3), 0, 0, 360, (255, 0, 255), 1)
        for (x, y, kind, _i) in p.get("_shoulders", []):
            col = {"fixed": (80, 80, 255), "shoulder": (0, 255, 0), "elbow": (0, 255, 255), "wrist": (255, 0, 255),
                   "head": (255, 255, 255)}[kind]
            cv2.circle(img, (int(x), int(y)), 5, col, -1)
    cv2.imwrite(path, img)
    return {"faces": [{"kind": p["face"]["kind"], "landmarks": p["face"]["landmarks"], "box": [int(v) for v in p["face"]["box"]],
                       "eye_half_width_px": round(p["face"]["eyes"][0]["hw"], 1)} for p in A.get("people", []) if p.get("face")],
            "bodies_with_pose": sum(1 for p in A.get("people", []) if p.get("pose") is not None),
            "people": len(A.get("people", [])), "notes": A.get("notes", [])}
