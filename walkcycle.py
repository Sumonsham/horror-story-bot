"""REAL WALKING from complete pose pictures (owner, 7 Dec 2026: "the woman appears almost frozen ... create visible
alternating left / right leg movement ... the character must visibly travel through the scene").

One painted picture has one pose - legs cannot be invented by warping it (that looks like rubber). So the walk is
made the way a 2D animator does it: COMPLETE pictures of the same character in the 8 phases of a walk cycle
(right contact, down, passing, up, left contact, down, passing, up), each drawn whole (pose-first, the engine-2
rule), from the character's own picture as the identity reference (Cloudflare FLUX.2 klein, input image), side view
walking to the right. Then:
  * every pose is cut out (rembg), scaled to the same height, its feet put on one ground line;
  * identity check per pose (the costume's colours vs the reference) - a pose that is not the same person is
    rejected and the walk is not made from it;
  * the person TRAVELS across the inpainted painting (the person removed from it) at the speed of her own stride
    (stride measured from the contact pose) so the planted foot does not slide; a soft contact shadow under the feet;
    the camera does not move;
  * outputs: the full-body walk, a close-up that follows the feet, the 8 poses on one sheet, and a QA report.
Cost: 8 Cloudflare pictures, made once and cached in assets/walk_poses/<id>/ (never made again).
Production does NOT use it (HORROR_FULL_BODY_ANIMATION stays off) until the owner has seen the test.
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PHASES = [   # (owner's 8-frame specification, 7 Dec 2026 03:50) side view, walking to the right
    ("1_left_planted", "her LEFT foot planted flat on the ground under her body, her RIGHT foot behind her, lifting at the heel, right arm forward, left arm back"),
    ("2_right_swing", "her RIGHT leg swinging forward past the left, right knee bent and the right foot lifted off the ground, the LEFT foot still flat on the ground, arms passing the body"),
    ("3_right_heel", "her RIGHT leg reaching forward and the right HEEL touching the ground in front, the left foot behind on its toes, long stride, left arm forward, right arm back"),
    ("4_weight_right", "her weight moving onto the RIGHT foot, right knee softly bent, body slightly lower, the left heel lifting behind"),
    ("5_right_planted", "her RIGHT foot planted flat under her body, her LEFT foot behind lifting at the heel, left arm forward, right arm back"),
    ("6_left_swing", "her LEFT leg swinging forward past the right, left knee bent and the left foot lifted off the ground, the RIGHT foot still flat on the ground, arms passing the body"),
    ("7_left_heel", "her LEFT leg reaching forward and the left HEEL touching the ground in front, the right foot behind on its toes, long stride, right arm forward, left arm back"),
    ("8_weight_left", "her weight moving onto the LEFT foot, left knee softly bent, body slightly lower, the right heel lifting behind, ready to return to the first pose"),
]


def pose_prompt(desc, phase_words):
    return ("Use image 0 ONLY for who she is: the SAME woman - exactly the same face, hairstyle, jewellery, saree, blouse, "
            "colours and body proportions (identity lock: no face change, no costume change, no extra limbs, one person "
            "only). The loose end of the saree and its pleats move with her step. Draw a NEW complete full-body picture "
            "of her in the same painted "
            f"illustration style: side view, walking to the right, {phase_words}. Her whole body from head to feet is "
            f"visible, feet on the ground, plain even grey studio background, no other people, no text. {desc}")


def make_poses(ref_path, out_dir, cf_fn, desc="", seed=4242, log=print):
    """the 8 complete pose pictures (cached: a pose already made is never made again)"""
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for k, (name, words) in enumerate(PHASES):
        p = os.path.join(out_dir, f"{k:02d}_{name}.png")
        if not os.path.exists(p):
            log(f"  walk pose {k + 1}/8: {name}")
            data = cf_fn(pose_prompt(desc, words), ref_path, seed + k)   # same seed family = closer identity
            with open(p, "wb") as f:
                f.write(data)
        made.append(p)
    return made


def _hist(bgr, mask):
    import cv2
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1], (mask > 127).astype(np.uint8), [18, 8], [0, 180, 0, 256]).flatten()
    return h / max(1.0, h.sum())


def cut_pose(path, height, cutout):
    """a pose -> (BGRA cut-out scaled to `height` px tall, feet at the bottom row, mask)"""
    import cv2
    from PIL import Image
    im = Image.open(path).convert("RGB")
    rgb = np.array(im)
    m = cutout(im, rgb.shape[1], rgb.shape[0])
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero(m > 127)
    if len(ys) < 500:
        return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)[y0:y1, x0:x1]
    a = m[y0:y1, x0:x1]
    s = height / float(y1 - y0)
    bgr = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    a = cv2.resize(a, (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR)
    # the two feet: the leftmost and rightmost mask points in the lowest 6% rows -> the stride
    low = a[int(0.94 * a.shape[0]):] > 127
    cols = np.nonzero(low.any(0))[0]
    stride = float(cols.max() - cols.min()) if len(cols) else 0.0
    return {"bgr": bgr, "a": a.astype(np.float32) / 255.0, "stride": stride, "path": path}


def check_identity(ref_bgr, ref_mask, poses, min_sim=0.55):
    """each pose's costume colours against the reference person's (histogram intersection); a pose below min_sim is
    rejected (not the same person / not the same saree)"""
    import cv2
    rh = _hist(ref_bgr, ref_mask)
    out = []
    for P in poses:
        sim = float(cv2.compareHist(rh.astype(np.float32), _hist(P["bgr"], (P["a"] * 255).astype(np.uint8)).astype(np.float32),
                                    cv2.HISTCMP_INTERSECT))
        out.append(round(sim, 3))
    return out, [s >= min_sim for s in out]


def render_walk(bg_bgr, feet_y, poses, out, seconds=12.0, fps=25, frames_per_pose=3, x_start=None, log=print):
    """the person walks across the still painting at her own stride's speed (no sliding), camera fixed;
    returns the per-frame positions for the QA"""
    import cv2
    import subprocess
    H, W = bg_bgr.shape[:2]
    n = int(seconds * fps)
    cycle = len(poses) * frames_per_pose                     # frames per full cycle (two steps)
    stride = float(np.median([p["stride"] for p in poses if p["stride"] > 0] or [poses[0]["bgr"].shape[1] * 0.4]))
    speed = 2.0 * stride * 0.62 / cycle                     # px per frame: two steps per cycle (planted foot ~still)
    x = float(x_start if x_start is not None else 40)
    track = []
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                           "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for f in range(n):
        P = poses[(f // frames_per_pose) % len(poses)]
        bgr, a = P["bgr"], P["a"]
        h, w = a.shape
        top = int(round(feet_y - h))
        left = int(round(x))
        frame = bg_bgr.astype(np.float32).copy()
        # a soft contact shadow under the feet
        sh = np.zeros((H, W), np.float32)
        cv2.ellipse(sh, (left + w // 2, int(feet_y) - 2), (int(0.32 * w), max(3, int(0.025 * h))), 0, 0, 360, 1.0, -1)
        sh = cv2.GaussianBlur(sh, (0, 0), max(2.0, 0.012 * h))
        frame *= (1.0 - 0.45 * sh)[..., None]
        y0, y1, x0, x1 = max(0, top), min(H, top + h), max(0, left), min(W, left + w)
        if y1 > y0 and x1 > x0:
            aa = a[y0 - top:y1 - top, x0 - left:x1 - left][..., None]
            frame[y0:y1, x0:x1] = frame[y0:y1, x0:x1] * (1 - aa) + bgr[y0 - top:y1 - top, x0 - left:x1 - left] * aa
        ff.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())
        track.append({"f": f, "x": x, "pose": (f // frames_per_pose) % len(poses), "w": w, "h": h})
        x += speed
        if x > W - 0.4 * w:                                  # walked off: start again from the left
            x = 40.0
    ff.stdin.close()
    ff.wait()
    return track, {"stride_px": round(stride, 1), "speed_px_per_frame": round(speed, 2), "cycle_frames": cycle}


def closeup(full, track, out, feet_y, H=720, W=1280):
    """a 3x close-up that follows the feet (ffmpeg crop per frame via sendcmd would be heavy: re-read + crop here)"""
    import cv2
    import subprocess
    cap = cv2.VideoCapture(full)
    cw, ch = 426, 240
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1280x720",
                           "-r", "25", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                           "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok or i >= len(track):
            break
        t = track[i]
        cx = int(t["x"] + t["w"] / 2)
        x0 = int(min(max(0, cx - cw // 2), W - cw))
        y0 = int(min(max(0, feet_y - ch * 0.75), H - ch))
        crop = cv2.resize(fr[y0:y0 + ch, x0:x0 + cw], (1280, 720), interpolation=cv2.INTER_CUBIC)
        ff.stdin.write(crop.tobytes())
        i += 1
    ff.stdin.close()
    ff.wait()


def leg_check(poses):
    """do the LEGS really change? the lowest 35% of each pose's silhouette against the next pose's (1 - IoU): a frozen
    pose gives 0; a real walk cycle gives clearly more, and the contact poses swap the front foot"""
    import cv2
    out = []
    for i in range(len(poses)):
        A, B = poses[i], poses[(i + 1) % len(poses)]
        h = min(A["a"].shape[0], B["a"].shape[0])
        w = max(A["a"].shape[1], B["a"].shape[1])

        def low(P):
            m = np.zeros((h, w), np.float32)
            a = P["a"][:h]
            x0 = (w - a.shape[1]) // 2
            m[:, x0:x0 + a.shape[1]] = a
            return m[int(0.65 * h):] > 0.5
        la, lb = low(A), low(B)
        inter, uni = float((la & lb).sum()), float((la | lb).sum())
        out.append(round(1.0 - inter / max(1.0, uni), 3))
    return {"leg_change_between_phases": out, "mean": round(float(np.mean(out)), 3),
            "verdict": "legs move" if np.mean(out) > 0.12 else "legs (almost) do not move - NOT a walk"}


BANDS = {"head": (0.0, 0.16), "body": (0.16, 0.88), "feet": (0.90, 1.0)}


def consistency(poses, min_sim=None):
    """the 8 poses against EACH OTHER (owner's walk test, 7 Dec 2026: the face, the bun, the shoes and the saree
    changed from pose to pose - a heel, a slipper, bare feet - and the walk flickered). Each pose's head / body / feet
    band against the pack's median; any band below min_sim (WALK_CONSIST_MIN, default 0.75) = the pack is not used.
    Measured on that pack: head 0.62, body 0.63, feet 0.58 -> rejected."""
    import cv2
    min_sim = float(os.environ.get("WALK_CONSIST_MIN") or 0.75) if min_sim is None else min_sim
    rep, ok = {}, True
    for nm, (a, b) in BANDS.items():
        H = []
        for P in poses:
            h = P["bgr"].shape[0]
            y0, y1 = int(a * h), max(int(a * h) + 2, int(b * h))
            H.append(_hist(P["bgr"][y0:y1], (P["a"][y0:y1] * 255).astype(np.uint8)).astype(np.float32))
        med = np.median(np.stack(H), 0).astype(np.float32)
        med /= max(1e-6, float(med.sum()))
        v = [round(float(cv2.compareHist(med, x, cv2.HISTCMP_INTERSECT)), 3) for x in H]
        rep[nm] = v
        ok = ok and min(v) >= min_sim
    rep["ok"] = ok
    return rep


def run(out_dir, ref_painting, cf_fn, cutout, desc="", log=print, cache_dir=None):
    """the whole test: poses (cached), cut-outs, identity check, the walk, the close-up, the QA report"""
    import cv2
    import cartoon25d as C
    os.makedirs(out_dir, exist_ok=True)
    cache_dir = cache_dir or os.path.join(HERE, "assets", "walk_poses", os.path.splitext(os.path.basename(ref_painting))[0])
    L = C.split_25d_layers(ref_painting, 1280, 720, cutout_fn=cutout)
    if not L.get("has_fg"):
        raise RuntimeError("no person found in the reference painting")
    bx0, by0, bx1, by1 = L["bbox"]
    ref = os.path.join(out_dir, "reference_person.jpg")
    cv2.imwrite(ref, np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8))
    paths = make_poses(ref, cache_dir, cf_fn, desc, log=log)
    height = int(0.80 * (by1 - by0)) if (by1 - by0) > 300 else int(by1 - by0)
    poses = [cut_pose(p, height, cutout) for p in paths]
    rep = {"poses": [os.path.basename(p) for p in paths], "cut_ok": [P is not None for P in poses]}
    good = [P for P in poses if P is not None]
    sims, ok = check_identity(np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8),
                              (L["fg_a"][by0:by1, bx0:bx1] * 255).astype(np.uint8), good)
    rep["identity_similarity"] = sims
    rep["identity_ok"] = ok
    sheet = []
    for P in good:
        t = np.full((height, P["bgr"].shape[1], 3), 90, np.float32)
        t = t * (1 - P["a"][..., None]) + P["bgr"] * P["a"][..., None]
        sheet.append(cv2.resize(t.astype(np.uint8), (int(300 * t.shape[1] / t.shape[0]), 300)))
    if sheet:
        cv2.imwrite(os.path.join(out_dir, "walk_poses_sheet.jpg"), np.hstack(sheet))
    if len(good) < 8 or not all(ok):
        rep["result"] = "NOT MADE: not all 8 poses are usable / the same person - the walk is not built from wrong poses"
        json.dump(rep, open(os.path.join(out_dir, "locomotion_qa.json"), "w"), indent=1)
        return rep
    bg = L["bg"]
    full = os.path.join(out_dir, "walking_test_full.mp4")
    track, motion = render_walk(bg, float(L["feet_y"]), good, full, log=log)
    rep.update(motion)
    rep["legs"] = leg_check(good)
    closeup(full, track, os.path.join(out_dir, "walking_test_closeup.mp4"), float(L["feet_y"]))
    rep["result"] = ("MADE - the legs change between phases; judge by eye (feet, saree, identity); production stays "
                     "off until approved" if rep["legs"]["mean"] > 0.12 else
                     "FAIL - the made poses do not move the legs (the picture model kept one pose)")
    json.dump(rep, open(os.path.join(out_dir, "locomotion_qa.json"), "w"), indent=1)
    return rep


# ===================================================================== production: a walk pack for one painting
def on():
    """HORROR_FULL_BODY_ANIMATION (owner's order 7 Dec 2026: on); =0 off"""
    return os.environ.get("HORROR_FULL_BODY_ANIMATION", "1") != "0"


def suitable(L, H=720):
    """only a whole standing person: one person, the feet inside the picture, tall enough (not a close-up)"""
    if not L.get("has_fg") or "bbox" not in L:
        return False, "no person"
    bx0, by0, bx1, by1 = L["bbox"]
    if by1 > H - 6:
        return False, "the feet are outside the picture (not a full figure)"
    if (by1 - by0) < 0.33 * H:
        return False, "the person is too small"
    if (by1 - by0) > 0.95 * H:
        return False, "a close-up"
    faces = [f for f in (L.get("faces") or [])]
    if len(faces) > 1:
        return False, "more than one person"
    return True, "ok"


def prepare_pack(painting, cf_fn, cutout, work_dir, log=print):
    """the 8 poses of the person in this painting (made once, cached by the painting's name), checked; returns the
    path of a ready pack (npz) or None with the reason logged - then the scene is made the usual way"""
    import cv2
    import hashlib
    import cartoon25d as C
    key = hashlib.sha1(os.path.abspath(painting).encode()).hexdigest()[:12]
    d = os.path.join(work_dir, "walk", key)
    pack = os.path.join(d, "pack.npz")
    if os.path.exists(pack):
        return pack
    L = C.split_25d_layers(painting, 1280, 720, cutout_fn=cutout)
    ok, why = suitable(L)
    if not ok:
        log(f"    walk: not for this picture ({why})")
        return None
    os.makedirs(d, exist_ok=True)
    bx0, by0, bx1, by1 = L["bbox"]
    ref = os.path.join(d, "reference.jpg")
    cv2.imwrite(ref, np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8))
    try:
        paths = make_poses(ref, os.path.join(d, "poses"), cf_fn, log=log)
    except Exception as e:
        log(f"    walk: the pose pictures could not be made ({str(e)[:120]})")
        return None
    poses = [cut_pose(p, int(by1 - by0), cutout) for p in paths]
    if any(P is None for P in poses):
        log("    walk: a pose could not be cut out - not used")
        return None
    sims, ok_ = check_identity(np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8),
                               (L["fg_a"][by0:by1, bx0:bx1] * 255).astype(np.uint8), poses)
    legs = leg_check(poses)
    cons = consistency(poses)
    qa = {"identity": sims, "legs": legs, "consistency": cons}
    with open(os.path.join(d, "qa.json"), "w") as f:
        json.dump(qa, f, indent=1)
    if not all(ok_) or legs["mean"] <= 0.12 or not cons["ok"]:
        log(f"    walk: rejected (identity {sims}, legs {legs['mean']}, same look pose to pose "
            f"{ {k: min(v) for k, v in cons.items() if k != 'ok'} }) - the usual scene instead")
        return None
    np.savez_compressed(pack, n=len(poses), stride=float(np.median([P["stride"] for P in poses])),
                        feet_y=float(L["feet_y"]), cx=float(L["cx"]), w0=float(bx1 - bx0),
                        **{f"bgr{k}": P["bgr"].astype(np.uint8) for k, P in enumerate(poses)},
                        **{f"a{k}": (P["a"] * 255).astype(np.uint8) for k, P in enumerate(poses)})
    log(f"    walk: pack ready for {os.path.basename(painting)} (identity {min(sims):.2f}, legs {legs['mean']})")
    return pack


_PACKS = {}


def load_pack(path):
    if path in _PACKS:
        return _PACKS[path]
    z = np.load(path)
    n = int(z["n"])
    P = {"poses": [(z[f"bgr{k}"].astype(np.float32), z[f"a{k}"].astype(np.float32) / 255.0) for k in range(n)],
         "stride": float(z["stride"]), "feet_y": float(z["feet_y"]), "cx": float(z["cx"]), "w0": float(z["w0"])}
    _PACKS[path] = P
    return P


def frame_layer(P, t_walk, dur, W, H, run=False):
    """the walking person for this moment, as full-frame (bgr, alpha) in the painting's coordinates, and her feet x.
    She walks to the right through her painting's place at her stride's speed (no sliding): centred on her own spot
    over the walking time."""
    fps = 25.0
    fpp = 2 if run else 3                                      # frames per pose (running = quicker steps)
    n = len(P["poses"])
    cycle = n * fpp / fps                                      # seconds per two steps
    speed = 2.0 * P["stride"] * 0.62 / cycle * (1.35 if run else 1.0)      # px per second
    travel = min(speed * dur, 0.55 * W)
    x_mid = P["cx"]
    x = x_mid - travel / 2 + speed * min(t_walk, dur) if travel < 0.55 * W else x_mid - travel / 2 + travel * min(1.0, t_walk / dur)
    k = int(t_walk * fps / fpp) % n
    bgr, a = P["poses"][k]
    h, w = a.shape
    left = int(round(x - w / 2))
    top = int(round(P["feet_y"] - h))
    src = np.zeros((H, W, 3), np.float32)
    al = np.zeros((H, W), np.float32)
    y0, y1, x0, x1 = max(0, top), min(H, top + h), max(0, left), min(W, left + w)
    if y1 > y0 and x1 > x0:
        src[y0:y1, x0:x1] = bgr[y0 - top:y1 - top, x0 - left:x1 - left]
        al[y0:y1, x0:x1] = a[y0 - top:y1 - top, x0 - left:x1 - left]
    return src, al, float(x)
