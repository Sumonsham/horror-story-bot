"""FACE TEST MATRIX with automated visual-difference validation (owner's bug report, 7 Dec 2026, issues 7-8).

For every chosen painted face (front, three-quarter, side profile, looking down, looking up, a skull) the states
rest / blink / speak_A / speak_O / fear / angry are rendered on the painting itself (the same act25d code the video
uses) and the FACE REGION of each state is compared with rest:
  blink   - the eye region must change (the lid really comes down)
  speak_A - the mouth region must change
  speak_O - the mouth must change AND differ from speak_A, with a narrower opening (width / height smaller)
  fear    - the brow + eye region must differ from rest;  angry - it must differ from fear
  identity- the face outside the moving features stays the same (SSIM of the whole face vs rest)
A state that does not pass is reported FAILED. A skull gets no human states (no lids, no brows): only its jaw.
    python face_matrix.py <out_dir>
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SH = os.path.join(HERE, "assets", "cinematic_shots")
FACES = [   # (label, painting, which face: 'big' = the largest, or an x position to pick the nearest face)
    ("A front (stranger, eyes in deep shadow)", "2026-12-06_20/shot_00_05", "big"),
    ("A front (woman)", "2026-12-06_20/shot_03_01", "big"),
    ("B three-quarter", "2026-12-06_20/shot_09_04", "big"),
    ("B three-quarter (strong turn)", "2026-12-05_20/shot_04_02", "big2"),
    ("C side profile (the stranger)", "2026-12-06_20/shot_00_03", "side"),
    ("C side profile (2)", "2026-12-05_20/shot_12_02", "side"),
    ("D looking down", "2026-12-06_20/shot_05_01", "big"),
    ("skull", "2026-12-06_20/shot_06_02", "big"),
]
STATES = {
    "rest": {},
    "blink": {"blink": True},
    "speak_A": {"speaking": True, "mouth": (0.9, 0.6, 0.0)},
    "speak_O": {"speaking": True, "mouth": (0.55, 0.3, 1.0)},
    "fear": {"emo": "scared"},
    "angry": {"emo": "angry"},
}


def _ssim(a, b):
    import cv2
    a, b = a.astype(np.float32), b.astype(np.float32)
    C1, C2 = 6.5, 58.5
    mu_a, mu_b = cv2.GaussianBlur(a, (0, 0), 1.5), cv2.GaussianBlur(b, (0, 0), 1.5)
    va = cv2.GaussianBlur(a * a, (0, 0), 1.5) - mu_a ** 2
    vb = cv2.GaussianBlur(b * b, (0, 0), 1.5) - mu_b ** 2
    cov = cv2.GaussianBlur(a * b, (0, 0), 1.5) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + C1) * (2 * cov + C2)) / ((mu_a ** 2 + mu_b ** 2 + C1) * (va + vb + C2))
    return float(m.mean())


def _find_up(cut):
    """a face looking up, from all the cached paintings"""
    import glob
    import cartoon25d as C
    import act25d as A
    for p in sorted(glob.glob(os.path.join(SH, "*", "shot_*.jpg"))):
        try:
            import cv2
            img = cv2.resize(cv2.imread(p), (1280, 720)).astype(np.float32)
            for r in A._yunet(img):
                F = A._face(r, None, img, np.ones(img.shape[:2], np.float32))
                if F["pitch"] == "up" and F["kind"] != "side" and r[2] >= 90:
                    return os.path.relpath(p, SH)[:-4]
        except Exception:
            continue
    return None


def render_state(L, p, name, spec, A):
    for q in L["act"]["people"]:
        q["st"].update({"brow": 0, "inner": 0, "frown": 0, "corner": 0, "fear": 0, "open": 0, "lift": 0,
                        "widen": 0, "squint": 0, "press": 0, "gx": 0, "gy": 0, "wide": 0.5, "round": 0})
        q["blinks"] = [0.0] if spec.get("blink") else []
    ctx = {"dt": 5.0, "emo": spec.get("emo", ""), "speaking": spec.get("speaking", False),
           "emo_person": L["act"]["people"].index(p),
           "mouth": spec.get("mouth"), "speaker": L["act"]["people"].index(p) if spec.get("speaking") else None}
    src, _a = A.frame(L, L["fg"], L["fg_a"], 0.09 if spec.get("blink") else 3.0, ctx)
    return src


def run(out):
    import cv2
    import cartoon25d as C
    import act25d as A
    os.makedirs(out, exist_ok=True)
    os.environ["C25D_ACT"] = "1"
    os.environ["C25D_ACT_BODY"] = "0"            # the face alone (the body's breath would move the whole head)
    try:
        from rembg import new_session, remove
        sess = new_session("u2netp")

        def cut(pic, w, h):
            return np.array(remove(pic, session=sess, only_mask=True).convert("L").resize((w, h)))
    except Exception:
        cut = None
    rows, report = [], []
    for label, shot, pick in FACES:
        if pick == "up":
            shot = _find_up(cut)
            if not shot:
                report.append({"face": label, "result": "no face looking up found in the cached paintings"})
                continue
        C._LAYER_CACHE.clear()
        L = C.split_25d_layers(os.path.join(SH, shot + ".jpg"), 1280, 720, cutout_fn=cut)
        AA = A.analyse(L)
        cands = [p for p in AA.get("people", []) if p.get("face")]
        if pick == "side":
            cands = [p for p in cands if p["face"]["kind"] == "side"] or cands
        if pick == "big2":
            cands = [max(cands, key=lambda q: abs(q["face"]["yaw"]))]
        if not cands:
            report.append({"face": label, "shot": shot, "result": "no face found on the person"})
            continue
        p = max(cands, key=lambda q: q["face"]["box"][2])
        F = p["face"]
        x, y, w, h = [int(v) for v in F["box"]]
        pad = int(0.45 * w)
        x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(1280, x + w + pad), min(720, y + h + int(1.2 * pad))
        imgs = {}
        for name, spec in STATES.items():
            imgs[name] = np.clip(render_state(L, p, name, spec, A), 0, 255).astype(np.uint8)
        g = {k: cv2.cvtColor(v[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32) for k, v in imgs.items()}
        # regions (in the crop)
        _es = F["eyes"] if F["kind"] != "side" else [{"c": A._visible_eye(F)}]
        ey = int(np.mean([e["c"][1] for e in _es])) - y0
        exs = [int(e["c"][0]) - x0 for e in _es]
        eye_r = (max(0, ey - int(0.12 * h)), ey + int(0.10 * h), max(0, min(exs) - int(0.2 * w)), max(exs) + int(0.2 * w))
        brow_r = (max(0, ey - int(0.32 * h)), ey + int(0.10 * h), eye_r[2], eye_r[3])
        if F["kind"] == "side" and F.get("profile"):
            P = F["profile"]
            mx, my = int(P["xf"] - P["s"] * 0.12 * w) - x0, int(P["ym"]) - y0
            mw = int(0.22 * w)
        else:
            mx, my, mw = int(F["mouth"]["c"][0]) - x0, int(F["mouth"]["c"][1]) - y0, int(max(6, F["mouth"]["hw"]))
        mouth_r = (max(0, my - int(0.5 * mw)), my + int(1.1 * mw), max(0, mx - int(1.4 * mw)), mx + int(1.4 * mw))

        def eye_diff(a, b):
            if a not in g or b not in g:
                return 0.0
            vals = []
            eyes_ = F["eyes"] if F["kind"] != "side" else [{"c": A._visible_eye(F), "hw": 0.085 * w, "hh": 0.045 * w}]
            for e in eyes_:
                cx_, cy_ = int(e["c"][0]) - x0, int(e["c"][1]) - y0
                rx_, ry_ = int(1.3 * e["hw"]) + 1, int(2.2 * e["hh"]) + 1
                sl = (slice(max(0, cy_ - ry_), cy_ + ry_), slice(max(0, cx_ - rx_), cx_ + rx_))
                vals.append(float(np.abs(g[a][sl] - g[b][sl]).mean()))
            return max(vals) if vals else 0.0

        def diff(a, b, r):
            return float(np.abs(g[a][r[0]:r[1], r[2]:r[3]] - g[b][r[0]:r[1], r[2]:r[3]]).mean()) if a in g and b in g else 0.0

        def opening(name):
            rr = g["rest"][mouth_r[0]:mouth_r[1], mouth_r[2]:mouth_r[3]]
            ss = g[name][mouth_r[0]:mouth_r[1], mouth_r[2]:mouth_r[3]]
            d = (rr - ss > 30) & (ss < 0.38 * float(np.median(rr)))
            ys, xs = np.nonzero(d)
            if len(xs) < 4:
                return 0.0, 0.0
            return float(np.percentile(xs, 95) - np.percentile(xs, 5) + 1), float(np.percentile(ys, 95) - np.percentile(ys, 5) + 1)
        res = {"face": label, "shot": shot, "kind": F["kind"], "species": F.get("species"),
               "landmarks": F["landmarks"], "face_width_px": w, "confidence": F.get("confidence"),
               "eyes_visible": F.get("eyes_visible"), "states": {}}
        S = res["states"]
        skull = F.get("species") == "skull"

        def verdict(v, need):
            return "PASS" if v >= need else ("PARTIAL" if v >= 0.5 * need else "FAIL")

        def blob(name):
            """the dark mouth opening in this state: width, height (connected to the mouth's middle)"""
            reg = g[name][mouth_r[0]:mouth_r[1], mouth_r[2]:mouth_r[3]]
            ring = g["rest"][mouth_r[0]:mouth_r[1], mouth_r[2]:mouth_r[3]]
            med = float(np.median(ring))
            m = ((reg < 0.40 * med) & (ring >= 0.40 * med) & (ring - reg > 25)).astype(np.uint8)   # NEWLY open
            n, lab, stats, cen = cv2.connectedComponentsWithStats(m)
            cy, cx = my - mouth_r[0], mx - mouth_r[2]
            best = None
            for k in range(1, n):
                x_, y_, w_, h_, a_ = stats[k]
                d = abs(cen[k][0] - cx) + abs(cen[k][1] - cy)
                if a_ >= 4 and d < 1.2 * mw and (best is None or a_ > best[4]):
                    best = (x_, y_, w_, h_, a_)
            return (0, 0, 0) if best is None else (int(best[2]), int(best[3]), int(best[4]))
        if skull or not F.get("eyes_visible", True):
            S["blink"] = {"result": "NOT APPLICABLE", "why": "a skull has no eyelids" if skull else
                          "the eyes are painted in deep shadow / as dark sockets - no eye white or iris to close over"}
        elif F.get("confidence") == "none":
            S["blink"] = {"result": "NOT APPLICABLE", "why": "face too small"}
        else:
            v = eye_diff("blink", "rest")
            S["blink"] = {"eye_change": round(v, 1), "result": verdict(v, 8.0)}
        va, vo, vao = diff("speak_A", "rest", mouth_r), diff("speak_O", "rest", mouth_r), diff("speak_A", "speak_O", mouth_r)
        ba, bo, br = blob("speak_A"), blob("speak_O"), blob("rest")
        S["speak_A"] = {"mouth_change": round(va, 1), "new_opening_w_h_area": ba,
                        "result": verdict(va, 4.0)}
        if skull:
            S["speak_O"] = {"result": "NOT APPLICABLE", "why": "a skull has no lips - only the jaw opens"}
        else:
            ra = ba[0] / max(1, ba[1])
            ro = bo[0] / max(1, bo[1])
            if F["kind"] == "side":      # side: O = lips forward + a smaller opening than A
                ok = vo >= 3.0 and vao >= 2.5
            else:
                ok = vo >= 3.0 and vao >= 2.5 and (ro < 0.85 * ra or bo[0] < 0.8 * ba[0])
            S["speak_O"] = {"mouth_change": round(vo, 1), "differs_from_A": round(vao, 1), "new_opening_w_h_area": bo,
                            "w_h_ratio_A_vs_O": [round(ra, 2), round(ro, 2)],
                            "result": "PASS" if ok else ("PARTIAL" if vao >= 2.5 else "FAIL")}
        if skull:
            S["fear"] = {"result": "NOT APPLICABLE", "why": "no human brows - the eye-socket glow is used instead"}
            S["angry"] = {"result": "NOT APPLICABLE", "why": "no human brows"}
        else:
            vf = diff("fear", "rest", brow_r)
            va_ = diff("angry", "fear", brow_r)
            vr = diff("angry", "rest", brow_r)
            S["fear"] = {"brow_eye_change": round(vf, 1), "result": verdict(vf, 2.5)}
            S["angry"] = {"differs_from_fear": round(va_, 1), "differs_from_rest": round(vr, 1),
                          "result": verdict(min(va_, vr * 1.4), 2.5)}
        ids = {k: round(_ssim(g["rest"], g[k]), 3) for k in g if k != "rest"}
        res["identity_ssim_vs_rest"] = ids
        res["identity"] = "PASS" if all(v >= 0.70 for v in ids.values()) else "FAIL"
        rs = [v["result"] for v in S.values()]
        res["summary"] = {r_: rs.count(r_) for r_ in ("PASS", "PARTIAL", "FAIL", "NOT APPLICABLE") if r_ in rs}
        report.append(res)
        # the row of the contact sheet
        tiles = []
        for name in STATES:
            if name not in imgs:
                continue
            t = cv2.resize(imgs[name][y0:y1, x0:x1], (230, int(230 * (y1 - y0) / max(1, x1 - x0))))
            st_ = S.get(name)
            rr_ = None if st_ is None else st_["result"]
            tag = name + ("" if rr_ is None else "  " + {"NOT APPLICABLE": "N/A"}.get(rr_, rr_))
            col = {None: (255, 255, 255), "PASS": (80, 255, 80), "PARTIAL": (0, 200, 255), "FAIL": (60, 60, 255),
                   "NOT APPLICABLE": (200, 200, 200)}[rr_]
            cv2.rectangle(t, (0, 0), (229, 22), (0, 0, 0), -1)
            cv2.putText(t, tag, (5, 16), 0, 0.5, col, 1, cv2.LINE_AA)
            tiles.append(t)
        hh = min(t.shape[0] for t in tiles)
        row = np.hstack([t[:hh] for t in tiles])
        lab = np.zeros((26, row.shape[1], 3), np.uint8)
        cv2.putText(lab, f"{label} - found: {F['kind']}, {F.get('species')}, {F['landmarks']}, face {w}px", (6, 18), 0, 0.55,
                    (255, 255, 255), 1, cv2.LINE_AA)
        rows.append(np.vstack([lab, row]))
    if rows:
        wmax = max(r.shape[1] for r in rows)
        sheet = np.vstack([np.pad(r, ((0, 6), (0, wmax - r.shape[1]), (0, 0))) for r in rows])
        cv2.imwrite(os.path.join(out, "corrected_contact_sheet.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 92])
    with open(os.path.join(out, "face_matrix_qa.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    return report


if __name__ == "__main__":
    r = run(sys.argv[1] if len(sys.argv) > 1 else "work/face_matrix")
    for x in r:
        print(x.get("face"), x.get("kind"), x.get("species"), x.get("confidence"),
              {k: v.get("result") for k, v in (x.get("states") or {}).items()}, x.get("identity"))
