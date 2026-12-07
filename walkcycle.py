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
    if bgr.dtype != np.uint8:
        bgr = np.clip(bgr, 0, 255).astype(np.uint8)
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
    """HORROR_WALK_ENABLED / HORROR_FULL_BODY_ANIMATION (owner's order 7 Dec 2026: on); =0 off"""
    return cfg()["enabled"]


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
    c = cfg()
    full = [P for P in load_common(paths, int(by1 - by0), cutout) if P is not None]
    ref_bgr, ref_a = L["fg"][by0:by1, bx0:bx1], L["fg_a"][by0:by1, bx0:bx1]
    full = [match_light(P, ref_bgr, ref_a) for P in full]
    frames, rep = build_cycle(full, c, log=log)              # v2: ordered, in-betweens, ground-locked travel
    frames, facing = orient(frames, rep, c["direction"])
    qa["engine_v2"] = {k: rep[k] for k in ("order", "ground", "inbetween", "cycle_frames", "facing")}
    with open(os.path.join(d, "qa.json"), "w") as f:
        json.dump(qa, f, indent=1)
    save_pack(pack, frames, {"facing": facing, "fpp": rep["frames_per_pose"], "feet_y": float(L["feet_y"]),
                             "cx": float(L["cx"])})
    log(f"    walk: pack ready for {os.path.basename(painting)} (identity {min(sims):.2f}, legs {legs['mean']})")
    return pack


_PACKS = {}


def load_pack(path):
    if path in _PACKS:
        return _PACKS[path]
    z = np.load(path)
    n = int(z["n"])
    if "v" in z.files and int(z["v"]) == 2:
        meta = json.loads(str(z["meta"]))
        P = {"v": 2, "n": n, "frames": [(z[f"bgr{k}"].astype(np.float32), z[f"a{k}"].astype(np.float32) / 255.0)
                                        for k in range(n)],
             "anchors": z["anchors"], "world": z["world"], "cycle_travel": float(meta.get("cycle_travel") or 0.0),
             "feet_y": float(meta.get("feet_y", 0.0)), "cx": float(meta.get("cx", 0.0)), "fpp": int(meta.get("fpp", 3))}
        _PACKS[path] = P
        return P
    P = {"poses": [(z[f"bgr{k}"].astype(np.float32), z[f"a{k}"].astype(np.float32) / 255.0) for k in range(n)],
         "stride": float(z["stride"]), "feet_y": float(z["feet_y"]), "cx": float(z["cx"]), "w0": float(z["w0"])}
    _PACKS[path] = P
    return P


def frame_layer(P, t_walk, dur, W, H, run=False):
    """the walking person for this moment, as full-frame (bgr, alpha) in the painting's coordinates, and her feet x.
    She walks to the right through her painting's place at her stride's speed (no sliding): centred on her own spot
    over the walking time."""
    if P.get("v") == 2:
        return frame_layer_v2(P, t_walk, dur, W, H, run=run)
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


# ======================================================================================================================
# WALK ENGINE v2 (owner's final master prompt, 7 Dec 2026: "8-pose full body walking animation engine")
#   pose sheet -> single poses; one common scale; the cycle order found from the pictures themselves; per-pose
#   identity flags; in-betweens by optical flow (only where the warp is good - otherwise a clean cut); the PLANTED foot
#   is locked to the ground (the body's travel comes from the feet, so the foot cannot slide); light matched to the
#   painting. Settings (repo variables / env): HORROR_WALK_ENABLED, HORROR_WALK_POSE_COUNT, HORROR_WALK_FPS,
#   HORROR_WALK_SPEED (slow / normal / fast), HORROR_WALK_INTERPOLATION, HORROR_WALK_GROUND_LOCK,
#   HORROR_WALK_DIRECTION (auto / ltr / rtl). Toward / away from the camera are NOT supported (no such poses).
# ======================================================================================================================
SPEED_FPP = {"slow": 4, "normal": 3, "fast": 2}          # frames per pose at HORROR_WALK_FPS (1 key + in-betweens)


def cfg():
    e = os.environ.get
    return {"enabled": (e("HORROR_WALK_ENABLED") or e("HORROR_FULL_BODY_ANIMATION") or "1") != "0",
            "pose_count": int(e("HORROR_WALK_POSE_COUNT") or 0) or None,
            "fps": int(e("HORROR_WALK_FPS") or 24),
            "speed": (e("HORROR_WALK_SPEED") or "normal").lower(),
            "interp": (e("HORROR_WALK_INTERPOLATION") or "1") != "0",
            "ground_lock": (e("HORROR_WALK_GROUND_LOCK") or "1") != "0",
            "direction": (e("HORROR_WALK_DIRECTION") or "auto").lower()}


def _bg_mask(rgb):
    """foreground of a plain-background picture: distance from the border colour (no model needed)"""
    import cv2
    b = np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3), rgb[:, :6].reshape(-1, 3), rgb[:, -6:].reshape(-1, 3)])
    ref = np.median(b, 0).astype(np.float32)
    d = np.linalg.norm(rgb.astype(np.float32) - ref, axis=2)
    m = (d > 28).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    if n > 1:
        big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        for i in range(1, n):                                 # the figure + pieces of real size (a lifted foot, a pallu)
            if st[i, cv2.CC_STAT_AREA] >= 0.02 * st[big, cv2.CC_STAT_AREA]:
                keep[lab == i] = 255
    return keep


def split_sheet(sheet_path, out_dir, n=None, log=print):
    """a pose SHEET (several full-body poses side by side) -> one RGBA file per pose at the sheet's own resolution.
    The poses are found from the empty columns between them (any count; `n` only checks it). A crop that touches the
    top / bottom (head or feet cut) is incomplete; a pose almost identical to another is a duplicate; a pose whose
    height or width is far from the others is distorted - all three are flagged and left out."""
    import cv2
    from PIL import Image
    rgb = np.array(Image.open(sheet_path).convert("RGB"))
    m = _bg_mask(rgb)
    col = (m > 0).sum(0)
    on = col > max(2, 0.01 * m.shape[0])
    runs, x = [], 0
    while x < len(on):
        if on[x]:
            s = x
            while x < len(on) and on[x]:
                x += 1
            runs.append([s, x])
        x += 1
    merged = []                                               # gaps narrower than 1% of the width = the same figure
    for r in runs:
        if merged and r[0] - merged[-1][1] < 0.01 * m.shape[1]:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    merged = [r for r in merged if r[1] - r[0] > 0.02 * m.shape[1]]
    if n and len(merged) != n:
        log(f"    sheet: found {len(merged)} poses, expected {n} - splitting into {n} equal columns instead")
        w = m.shape[1] / float(n)
        merged = [[int(i * w), int((i + 1) * w)] for i in range(n)]
    os.makedirs(out_dir, exist_ok=True)
    rep, items = [], []
    for i, (x0, x1) in enumerate(merged):
        mm = m[:, x0:x1]
        ys, xs = np.nonzero(mm)
        if len(ys) < 500:
            rep.append({"pose": i, "status": "empty"})
            continue
        y0, y1 = ys.min(), ys.max() + 1
        flag = []
        if y0 <= 1 or y1 >= m.shape[0] - 1:
            flag.append("incomplete (touches the top or bottom edge)")
        crop = np.dstack([rgb[y0:y1, x0:x1], mm[y0:y1]])
        items.append({"i": i, "crop": crop, "h": y1 - y0, "w": int(xs.max() - xs.min() + 1), "flag": flag})
    if items:
        mh, mw = np.median([t["h"] for t in items]), np.median([t["w"] for t in items])
        for t in items:
            if abs(t["h"] - mh) > 0.2 * mh:
                t["flag"].append(f"distorted (height {t['h']} vs {mh:.0f})")
        for a in range(len(items)):                         # duplicates
            for b in range(a):
                A, B = items[a]["crop"][..., 3] > 0, items[b]["crop"][..., 3] > 0
                h, w = min(A.shape[0], B.shape[0]), min(A.shape[1], B.shape[1])
                A, B = A[:h, :w], B[:h, :w]
                iou = (A & B).sum() / max(1, (A | B).sum())
                if iou > 0.97:
                    items[a]["flag"].append(f"duplicate of pose {items[b]['i']}")
    paths = []
    for t in items:
        p = os.path.join(out_dir, f"pose_{t['i']:02d}.png")
        cv2.imwrite(p, cv2.cvtColor(t["crop"], cv2.COLOR_RGBA2BGRA))
        rep.append({"pose": t["i"], "file": os.path.basename(p), "status": "flagged" if t["flag"] else "ok",
                    "flags": t["flag"]})
        if not t["flag"]:
            paths.append(p)
    with open(os.path.join(out_dir, "sheet_report.json"), "w") as f:
        json.dump(rep, f, indent=1)
    return paths, rep


def load_common(paths, target_h, cutout=None):
    """the poses cut out at ONE common scale (the median figure height -> target_h; a taller passing pose stays
    taller than a lower contact pose - the body's own rise and fall is kept), feet on the bottom row"""
    import cv2
    from PIL import Image
    raw = []
    for p in paths:
        im = Image.open(p)
        if im.mode == "RGBA" and np.array(im)[..., 3].min() < 250:
            arr = np.array(im)
            rgb, m = arr[..., :3], arr[..., 3]
        else:
            rgb = np.array(im.convert("RGB"))
            m = cutout(im.convert("RGB"), rgb.shape[1], rgb.shape[0]) if cutout else _bg_mask(rgb)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        ys, xs = np.nonzero(m > 127)
        if len(ys) < 500:
            raw.append(None)
            continue
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        raw.append((cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)[y0:y1, x0:x1], m[y0:y1, x0:x1], p))
    hs = [r[0].shape[0] for r in raw if r is not None]
    if not hs:
        return []
    s = target_h / float(np.median(hs))
    out = []
    for r in raw:
        if r is None:
            out.append(None)
            continue
        bgr = cv2.resize(r[0], None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        a = cv2.resize(r[1], (bgr.shape[1], bgr.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
        out.append({"bgr": bgr.astype(np.float32), "a": a, "path": r[2]})
    return out


def _anchor_x(P):
    """the body's own anchor: the centre of the hips / waist band (35-55% from the top), stable between poses"""
    a = P["a"]
    h = a.shape[0]
    band = a[int(0.35 * h):int(0.55 * h)] > 0.5
    xs = np.nonzero(band.any(0))[0]
    if len(xs) == 0:
        return a.shape[1] / 2.0
    w = band.sum(0).astype(np.float32)
    return float((w * np.arange(len(w))).sum() / max(1.0, w.sum()))


def feet(P):
    """the feet in the lowest 7% of the figure: clusters of columns -> [(x_centre - anchor, bottom_gap_px)], left to
    right. bottom_gap = how far that foot's lowest pixel is above the figure's lowest pixel (0 = on the ground)"""
    a = P["a"] > 0.5
    h, w = a.shape
    y0 = int(0.93 * h)
    low = a[y0:]
    cols = np.nonzero(low.any(0))[0]
    if len(cols) == 0:
        return []
    groups, s = [], cols[0]
    for i in range(1, len(cols)):
        if cols[i] - cols[i - 1] > max(3, 0.015 * h):
            groups.append((s, cols[i - 1]))
            s = cols[i]
    groups.append((s, cols[-1]))
    ax = _anchor_x(P)
    out = []
    for g0, g1 in groups:
        rows = np.nonzero(a[:, g0:g1 + 1].any(1))[0]
        bottom = rows.max() if len(rows) else h - 1
        out.append((float((g0 + g1) / 2.0 - ax), float(h - 1 - bottom), int(g1 - g0 + 1)))
    return out


def _sil_dist(A, B):
    """silhouette distance of two poses aligned on the anchor and the ground line (1 - IoU)"""
    h = max(A["a"].shape[0], B["a"].shape[0])
    w = max(A["a"].shape[1], B["a"].shape[1]) + 40

    def place(P):
        m = np.zeros((h, w), bool)
        a = P["a"] > 0.5
        dx = int(round(w / 2 - _anchor_x(P)))
        y0 = h - a.shape[0]
        x0, x1 = max(0, dx), min(w, dx + a.shape[1])
        m[y0:, x0:x1] = a[:, x0 - dx:x1 - dx]
        return m
    a, b = place(A), place(B)
    return 1.0 - (a & b).sum() / max(1.0, float((a | b).sum()))


def order_cycle(poses, log=print):
    """the cycle order from the pictures (never blindly the file order): the closed loop with the smallest total
    silhouette change (every order of the poses tried when <= 9). The file order is kept when it is within 8% of the
    best. Returns (order, report)."""
    import itertools
    n = len(poses)
    D = np.array([[_sil_dist(poses[i], poses[j]) if i != j else 0.0 for j in range(n)] for i in range(n)])

    def cost(o):
        return float(sum(D[o[k], o[(k + 1) % n]] for k in range(n)))
    given = list(range(n))
    best, bc = given, cost(given)
    if n <= 9:
        for perm in itertools.permutations(range(1, n)):
            o = [0] + list(perm)
            c = cost(o)
            if c < bc - 1e-9:
                best, bc = o, c
    gc = cost(given)
    keep = gc <= bc * 1.08
    order = given if keep else best
    rep = {"file_order_cost": round(gc, 3), "best_cost": round(bc, 3), "best_order": best,
           "used": "file order (matches the pictures)" if keep else "re-ordered from the pictures",
           "order": order, "neighbour_change": [round(D[order[k], order[(k + 1) % n]], 3) for k in range(n)]}
    log(f"    walk order: {rep['used']} {order}")
    return order, rep


def support_steps(seq, facing=None):
    """GROUND LOCK: for each pose -> next pose, how far the body must travel so the PLANTED foot (the one on the ground)
    stays where it is. The planted foot is the lowest one; in the next pose it is the foot nearest to where it must
    be (a planted foot only moves BACKWARD against the body). `facing` (+1 right / -1 left) = the way the poses were
    drawn (HORROR_WALK_FACING, default right - our pose prompt draws her walking to the right); a side-view saree
    hides which leg is which, so the facing is never guessed from the legs. Returns (signed steps px, facing, report)."""
    if facing is None:
        facing = -1 if (os.environ.get("HORROR_WALK_FACING") or "right").lower().startswith("l") else 1
    F = [feet(P) for P in seq]
    raw = []
    for k in range(len(seq)):
        A, B = F[k], F[(k + 1) % len(seq)]
        if not A or not B:
            raw.append(None)
            continue
        h = seq[k]["a"].shape[0]
        plant = min(A, key=lambda f: f[1])                      # lowest foot = on the ground
        cand = [f for f in B if f[1] < 0.04 * h and (plant[0] - f[0]) * facing >= -0.01 * h] or B
        nxt = min(cand, key=lambda f: abs(f[0] - plant[0]))
        raw.append(plant[0] - nxt[0])                           # the foot moved back by d -> the body moves on by d
    vals = [r for r in raw if r is not None and r * facing > 0]
    typical = float(np.median([abs(v) for v in vals])) if vals else 0.06 * seq[0]["a"].shape[0]
    measured = []
    for r in raw:                                               # backwards / missing -> the typical step; a step far
        if r is None or r * facing <= 0:                        # from the typical one is a mismatched foot -> clamped
            measured.append(facing * typical)
        else:
            measured.append(facing * float(np.clip(abs(r), 0.5 * typical, 1.5 * typical)))
    # the body of a walker moves at an almost even speed (+-10%): every pose gets the same step = the mean of the
    # measured planted-foot steps; what the pictures disagree with that is reported (it is the pose pictures' own
    # inconsistency, never hidden by sliding the person)
    mean = float(np.mean(measured))
    steps = [mean] * len(measured)
    return steps, facing, {"feet": [[(round(x, 1), round(g, 1)) for x, g, _ in f] for f in F],
                           "raw_steps": [None if r is None else round(r, 1) for r in raw],
                           "steps": [round(s, 1) for s in steps], "facing": "right" if facing > 0 else "left",
                           "typical_step_px": round(typical, 1), "even_step_px": round(mean, 1),
                           "foot_mismatch_px": [None if r is None else round(abs(abs(r) - abs(mean)), 1) for r in raw]}


def _warp(bgr, a, flow, t):
    import cv2
    h, w = a.shape
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    mx, my = gx - t * flow[..., 0], gy - t * flow[..., 1]
    return (cv2.remap(bgr, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT),
            cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT))


def _canvas(P, W, H, x_anchor):
    """the pose on a W x H canvas with its anchor at x_anchor and its feet on the bottom row"""
    bgr = np.zeros((H, W, 3), np.float32)
    a = np.zeros((H, W), np.float32)
    h, w = P["a"].shape
    left = int(round(x_anchor - _anchor_x(P)))
    top = H - h
    x0, x1 = max(0, left), min(W, left + w)
    if x1 > x0:
        bgr[top:, x0:x1] = P["bgr"][:, x0 - left:x1 - left]
        a[top:, x0:x1] = P["a"][:, x0 - left:x1 - left]
    return bgr, a


def inbetween(A, B, step, n_mid, max_err=None):
    """n_mid in-between pictures from pose A to pose B (B already `step` px further on). Dense optical flow (OpenCV
    DIS) both ways; each side is warped toward the time t and the two are joined with a SHORT blend window
    (0.35-0.65) so no double outline lasts; the head band is never blended across - it takes the nearer pose's head,
    only moved by the flow, so the face is not morphed. Quality: A warped all the way must match B (mean colour error
    on the figure); above max_err (HORROR_WALK_MAX_WARP_ERR, default 34) -> no in-betweens (a clean cut instead).
    Returns (list of (bgr, a, x_anchor_offset), quality report)."""
    import cv2
    max_err = float(os.environ.get("HORROR_WALK_MAX_WARP_ERR") or 34) if max_err is None else max_err
    H = max(A["a"].shape[0], B["a"].shape[0]) + 8
    W = int(max(A["a"].shape[1], B["a"].shape[1]) + abs(step) + 80)
    xa = W / 2.0 - step / 2.0
    xb = xa + step
    Ab, Aa = _canvas(A, W, H, xa)
    Bb, Ba = _canvas(B, W, H, xb)

    def gray(b, a):
        g = cv2.cvtColor(np.clip(b, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
        return np.clip(g * a + 0 * (1 - a), 0, 255).astype(np.uint8)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    gA, gB = gray(Ab, Aa), gray(Bb, Ba)
    fAB = dis.calc(gA, gB, None)                                # A pixel -> where it is in B
    fBA = dis.calc(gB, gA, None)
    # quality: B pulled back onto A with the B->A flow must look like A
    wb, wa = _warp(Bb, Ba, -fAB, 1.0)
    both = (Aa > 0.5) & (wa > 0.5)
    err = float(np.abs(wb - Ab)[both].mean()) if both.any() else 999.0
    cover = float(both.sum() / max(1.0, ((Aa > 0.5) | (wa > 0.5)).sum()))
    ok = err <= max_err and cover >= 0.7
    rep = {"warp_error": round(err, 1), "overlap": round(cover, 3), "used": bool(ok)}
    if not ok or n_mid <= 0:
        return [], rep
    out = []
    head = np.zeros((H, 1), np.float32)
    top = H - min(A["a"].shape[0], B["a"].shape[0])
    head[: int(top + 0.17 * (H - top))] = 1.0
    for i in range(1, n_mid + 1):
        t = i / float(n_mid + 1)
        a1b, a1a = _warp(Ab, Aa, -fBA, t)        # A moved forward by t (pull with the B->A flow)
        b1b, b1a = _warp(Bb, Ba, -fAB, 1.0 - t)  # B moved back by 1-t
        wB = float(np.clip((t - 0.35) / 0.30, 0.0, 1.0))
        wB = wB * wB * (3 - 2 * wB)
        wH = 1.0 if t >= 0.5 else 0.0
        wmap = head * wH + (1 - head) * wB                    # per row: the head never cross-fades
        a_ = a1a * (1 - wmap) + b1a * wmap
        c_ = (a1b * (a1a * (1 - wmap))[..., None] + b1b * (b1a * wmap)[..., None]) / np.maximum(a_, 1e-4)[..., None]
        out.append((c_, np.clip(a_, 0, 1), t))
    rep["frames"] = n_mid
    return [(c, a, xa + t * step - W / 2.0, W) for c, a, t in out], rep


def ghost_ratio(a):
    """share of the figure that is half-transparent (a blend of two outlines shows up as alpha 0.15-0.85)"""
    fig = (a > 0.15).sum()
    half = ((a > 0.15) & (a < 0.85)).sum()
    return float(half / max(1.0, fig))


def match_light(P, ref_bgr, ref_a):
    """the studio-lit pose takes the painting's light: Lab mean / spread of the figure matched to the painted person
    it replaces (only 70% of the way - the costume's own colours stay)"""
    import cv2
    if ref_bgr is None or ref_a is None or (ref_a > 0.5).sum() < 200:
        return P
    def stats(bgr, a):
        lab = cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
        m = a > 0.5
        return lab, lab[m].mean(0), lab[m].std(0) + 1e-3
    lab, mu, sd = stats(P["bgr"], P["a"])
    _, mr, sr = stats(ref_bgr, ref_a)
    k = 0.7
    tgt_mu, tgt_sd = mu + k * (mr - mu), sd + k * (sr - sd)
    lab2 = (lab - mu) / sd * tgt_sd + tgt_mu
    bgr = cv2.cvtColor(np.clip(lab2, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR).astype(np.float32)
    return dict(P, bgr=bgr)


def build_cycle(poses, c=None, log=print):
    """ordered poses -> the cycle's frames: list of {bgr, a, dx} where dx is the ground-locked travel from the previous
    frame (px, signed). Key poses + checked in-betweens. Returns (frames, report)."""
    c = c or cfg()
    order, orep = order_cycle(poses, log=log)
    seq = [poses[i] for i in order]
    steps, facing, srep = support_steps(seq)
    fpp = SPEED_FPP.get(c["speed"], 3)
    frames, irep = [], []
    for k, P in enumerate(seq):
        frames.append({"bgr": P["bgr"], "a": P["a"], "dx": 0.0, "key": k})
        Q = seq[(k + 1) % len(seq)]
        mids, r = (inbetween(P, Q, steps[k], fpp - 1) if c["interp"] else ([], {"used": False, "why": "off"}))
        r["pair"] = [order[k], order[(k + 1) % len(seq)]]
        irep.append(r)
        prev_off = 0.0
        if mids:
            ghosts = [ghost_ratio(a) for _, a, _, _ in mids]
            r["ghost_ratio_max"] = round(max(ghosts), 3)
            if max(ghosts) > float(os.environ.get("HORROR_WALK_MAX_GHOST") or 0.12):
                r["used"] = False
                r["why"] = "double outline - cut instead"
                mids = []
        if mids:
            for cbgr, ca, off, Wc in mids:
                ys, xs = np.nonzero(ca > 0.05)
                y0, x0 = ys.min(), xs.min()
                fr = {"bgr": cbgr[y0:, x0:xs.max() + 1], "a": ca[y0:, x0:xs.max() + 1], "dx": 0.0, "key": None}
                fr["_anchor_abs"] = off                     # anchor offset from the key pose's anchor (canvas based)
                fr["_t"] = (len([1 for q in frames if q.get("key") is None and q.get("_pair") == k]) + 1) / float(fpp)
                fr["_pair"] = k
                fr["_canvas_x0"] = x0 - (Wc / 2.0)
                frames.append(fr)
        else:
            for _ in range(fpp - 1):                          # held (no warp) - the same key picture
                frames.append({"bgr": P["bgr"], "a": P["a"], "dx": 0.0, "key": k, "hold": True})
    # where each frame's anchor stands in the world (ground lock): key k at S_k (the sum of the planted-foot steps
    # before it), an in-between at S_k + t * step_k, a held picture at S_k (it never slides while held)
    S, acc = [], 0.0
    for k in range(len(seq)):
        S.append(acc)
        acc += steps[k]
    # in-betweens: their offset from the key is t * step (stored as canvas offset: off = xa + t*step - W/2, and the
    # key's anchor on that canvas is xa - W/2) -> world = S_k + (off - (xa - W/2)) = S_k + t*step
    out = []
    for j, f in enumerate(frames):
        f = dict(f)
        if f["key"] is None:
            kk = max(i for i in range(j) if frames[i]["key"] is not None and not frames[i].get("hold"))
            k = frames[kk]["key"]
            f["world"] = S[k] + f["_t"] * steps[k]
        else:
            f["world"] = S[f["key"]]
        out.append(f)
    for j, f in enumerate(out):
        f["dx"] = f["world"] - (out[j - 1]["world"] if j else out[-1]["world"] - acc)
    if not c["ground_lock"]:
        avg = float(np.mean([abs(s) for s in steps])) * facing / fpp
        for f in out:
            f["dx"] = avg
            f["world"] = None
    rep = {"order": orep, "ground": srep, "inbetween": irep, "frames_per_pose": fpp,
           "cycle_frames": len(out), "facing": srep["facing"],
           "cycle_travel_px": round(float(sum(steps)), 1)}
    return out, rep


def _frame_anchor(f):
    """the anchor x inside this frame's own picture"""
    if f.get("_canvas_x0") is not None:
        return f["_anchor_abs"] - f["_canvas_x0"]
    return _anchor_x(f)


def orient(frames, rep, direction):
    """HORROR_WALK_DIRECTION: auto = as drawn; ltr / rtl = the pictures are mirrored when they face the other way
    (a side-view walk mirrored is still a correct walk; the travel is mirrored with it)"""
    facing = 1 if rep["facing"] == "right" else -1
    want = {"ltr": 1, "rtl": -1}.get(direction, facing)
    if want == facing:
        return frames, facing
    out = []
    for f in frames:
        g = dict(f)
        g["bgr"] = f["bgr"][:, ::-1].copy()
        g["a"] = f["a"][:, ::-1].copy()
        anc = _frame_anchor(f)
        g["_anchor_pic"] = f["a"].shape[1] - anc
        g["dx"] = -f["dx"]
        if f.get("world") is not None:
            g["world"] = -f["world"]
        out.append(g)
    return out, want


def save_pack(path, frames, meta):
    arrs = {}
    for j, f in enumerate(frames):
        arrs[f"bgr{j}"] = np.clip(f["bgr"], 0, 255).astype(np.uint8)
        arrs[f"a{j}"] = (np.clip(f["a"], 0, 1) * 255).astype(np.uint8)
    anchors = [float(f.get("_anchor_pic", _frame_anchor(f))) for f in frames]
    world = [float(f["world"]) if f.get("world") is not None else float(np.sum([g["dx"] for g in frames[:j + 1]]))
             for j, f in enumerate(frames)]
    meta = dict(meta, cycle_travel=float(sum(f["dx"] for f in frames)))
    np.savez_compressed(path, v=2, n=len(frames), anchors=np.array(anchors, np.float32),
                        world=np.array(world, np.float32), meta=json.dumps(meta), **arrs)


def frame_layer_v2(P, t_walk, dur, W, H, run=False, fps=None):
    """v2 pack: the frame of the cycle for this moment, placed so its anchor stands at the ground-locked world x.
    Her travel is real (it comes from her feet), so on a long line she would leave the picture: she walks at most
    HORROR_WALK_MAX_TRAVEL (0.6) of the picture's width, centred on her painted spot, and then STOPS on a key pose
    (both feet on the ground) - she is never slid, slowed or scrolled to fit."""
    fps = fps or cfg()["fps"]
    n = P["n"]
    fpp = max(1, int(P.get("fpp") or 3))
    cyc = float(P["cycle_travel"])                            # one cycle's ground-locked travel (signed)
    rate = 1.5 if run else 1.0
    per_frame = abs(cyc) / n * rate
    max_trav = float(os.environ.get("HORROR_WALK_MAX_TRAVEL") or 0.6) * W
    want = dur * fps * rate
    walk_frames = want if per_frame * want <= max_trav else max_trav / max(1e-6, per_frame)
    walk_frames = max(fpp, int(walk_frames // fpp) * fpp)     # stop on a key pose
    fi = min(t_walk * fps * rate, walk_frames)
    j = int(fi) % n
    cycles = int(fi) // n
    total = cyc * (walk_frames / float(n))
    lo, hi = 0.2 * W, 0.8 * W                                  # her anchor stays inside the middle 60%
    if abs(total) > hi - lo:
        walk_frames = max(fpp, int(((hi - lo) / max(1e-6, per_frame)) // fpp) * fpp)
        fi = min(t_walk * fps * rate, walk_frames)
        j, cycles = int(fi) % n, int(fi) // n
        total = cyc * (walk_frames / float(n))
    x0 = float(np.clip(P["cx"] - total / 2.0, lo - min(0.0, total), hi - max(0.0, total)))
    X = x0 + cycles * cyc + float(P["world"][j])
    bgr, a = P["frames"][j]
    h, w = a.shape
    left = int(round(X - float(P["anchors"][j])))
    top = int(round(P["feet_y"] - h))
    src = np.zeros((H, W, 3), np.float32)
    al = np.zeros((H, W), np.float32)
    y0, y1, xa, xb = max(0, top), min(H, top + h), max(0, left), min(W, left + w)
    if y1 > y0 and xb > xa:
        src[y0:y1, xa:xb] = bgr[y0 - top:y1 - top, xa - left:xb - left]
        al[y0:y1, xa:xb] = a[y0 - top:y1 - top, xa - left:xb - left]
    return src, al, float(X)


def measure_slide(layers, fps):
    """FOOT CONTACT check on the rendered layers: the lowest foot (on the ground) is followed frame to frame; while
    the same foot stays planted its world x must not move. Returns px per frame (mean / max) and float (px between
    the lowest foot and the ground line)."""
    slides, floats, prev = [], [], None
    for al, ground in layers:
        m = al > 0.5
        rows = np.nonzero(m.any(1))[0]
        if len(rows) == 0:
            prev = None
            continue
        bottom = rows.max()
        floats.append(float(abs(ground - 1 - bottom)))
        band = m[max(0, bottom - 3):bottom + 1]
        cols = np.nonzero(band.any(0))[0]
        x = float(np.median(cols)) if len(cols) else None
        if prev is not None and x is not None and abs(x - prev) < 25:   # same foot still planted
            slides.append(abs(x - prev))
        prev = x
    return {"planted_foot_slide_px_mean": round(float(np.mean(slides)) if slides else 0.0, 2),
            "planted_foot_slide_px_p95": round(float(np.percentile(slides, 95)) if slides else 0.0, 2),
            "feet_off_ground_px_max": round(float(max(floats)) if floats else 0.0, 1)}


def _shadowed(bg, al, feet_y, W, H):
    """a soft contact shadow under the figure's feet (from the figure's own width at the feet)"""
    import cv2
    m = al > 0.5
    rows = np.nonzero(m.any(1))[0]
    if len(rows) == 0:
        return bg
    bottom = rows.max()
    cols = np.nonzero(m[max(0, bottom - 12):bottom + 1].any(0))[0]
    if len(cols) == 0:
        return bg
    sh = np.zeros((H, W), np.float32)
    cx, half = int((cols.min() + cols.max()) / 2), int((cols.max() - cols.min()) / 2 + 12)
    cv2.ellipse(sh, (cx, int(feet_y) - 2), (max(8, half), max(4, int(0.018 * H))), 0, 0, 360, 1.0, -1)
    sh = cv2.GaussianBlur(sh, (0, 0), 6)
    return bg * (1.0 - 0.5 * sh)[..., None]


def render_v2(out_dir, painting, pose_paths, cutout, seconds=12.0, direction=None, speed=None, log=print):
    """the real walking test of engine v2 on the painting (the person removed from it): full view, feet close-up,
    a before / after, the pose sheet in cycle order and a QA report with MEASURED numbers"""
    import cv2
    import subprocess
    import cartoon25d as C
    os.makedirs(out_dir, exist_ok=True)
    c = cfg()
    if direction:
        c["direction"] = direction
    if speed:
        c["speed"] = speed
    W, H = 1280, 720
    L = C.split_25d_layers(painting, W, H, cutout_fn=cutout)
    bx0, by0, bx1, by1 = L["bbox"]
    ref_bgr = L["fg"][by0:by1, bx0:bx1]
    ref_a = L["fg_a"][by0:by1, bx0:bx1]
    poses = [p for p in load_common(pose_paths, int(by1 - by0), cutout) if p is not None]
    u8 = [dict(P, bgr=np.clip(P["bgr"], 0, 255).astype(np.uint8)) for P in poses]
    sims, _ = check_identity(np.clip(ref_bgr, 0, 255).astype(np.uint8), (ref_a * 255).astype(np.uint8), u8)
    cons = consistency(poses)
    flags = []
    for i in range(len(poses)):
        bad = [nm for nm in ("head", "body", "feet") if cons[nm][i] < float(os.environ.get("WALK_CONSIST_MIN") or 0.75)]
        if bad:
            flags.append({"pose": os.path.basename(poses[i]["path"]), "differs_in": bad,
                          "values": {nm: cons[nm][i] for nm in ("head", "body", "feet")}})
    poses = [match_light(P, ref_bgr, ref_a) for P in poses]
    frames, rep = build_cycle(poses, c, log=log)
    frames, facing = orient(frames, rep, c["direction"])
    pack = os.path.join(out_dir, "walk_pack_v2.npz")
    save_pack(pack, frames, {"facing": facing, "fpp": rep["frames_per_pose"]})
    P = load_pack(pack)
    P.update({"feet_y": float(L["feet_y"]), "cx": float(L["cx"])})
    fps = c["fps"]
    n = int(seconds * fps)
    full = os.path.join(out_dir, "walking_v2_full.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                           "-pix_fmt", "yuv420p", full], stdin=subprocess.PIPE)
    layers, xs, ghosts = [], [], []
    bg = L["bg"].astype(np.float32)
    dur = min(seconds, 6.0)                                   # one walking line ~6 s, repeated
    for f in range(n):
        t = (f / float(fps)) % dur
        src, al, X = frame_layer_v2(P, t, dur, W, H, fps=fps)
        fr = _shadowed(bg.copy(), al, L["feet_y"], W, H)
        fr = fr * (1 - al[..., None]) + src * al[..., None]
        ff.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
        layers.append((al, L["feet_y"]))
        xs.append(X)
        ghosts.append(ghost_ratio(al))
    ff.stdin.close()
    ff.wait()
    # feet close-up: follow the figure's feet (no camera shake)
    close = os.path.join(out_dir, "walking_v2_feet_closeup.mp4")
    cap = cv2.VideoCapture(full)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1280x720",
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                           "-pix_fmt", "yuv420p", close], stdin=subprocess.PIPE)
    cw, ch = 480, 270
    for i in range(n):
        ok, im = cap.read()
        if not ok:
            break
        cxx = int(np.clip(xs[i] - cw / 2, 0, W - cw))
        cy = int(np.clip(L["feet_y"] - ch * 0.7, 0, H - ch))
        ff.stdin.write(cv2.resize(im[cy:cy + ch, cxx:cxx + cw], (1280, 720), interpolation=cv2.INTER_CUBIC).tobytes())
    ff.stdin.close()
    ff.wait()
    # the cycle in order (key poses), for the eye
    keys = [f for f in frames if f.get("key") is not None and not f.get("hold")]
    th = 300
    tiles = []
    for f in keys:
        t_ = np.full(f["a"].shape + (3,), 70, np.float32)
        t_ = t_ * (1 - f["a"][..., None]) + f["bgr"] * f["a"][..., None]
        tiles.append(cv2.resize(np.clip(t_, 0, 255).astype(np.uint8), (int(th * t_.shape[1] / t_.shape[0]), th)))
    cv2.imwrite(os.path.join(out_dir, "walk_cycle_order.jpg"), np.hstack(tiles))
    m = measure_slide(layers, fps)
    qa = {"engine": "walk v2 (8 complete poses, ordered from the pictures, optical-flow in-betweens, planted-foot "
                    "ground lock, light matched)",
          "settings": c, "poses": len(poses), "identity_vs_painting": sims, "pose_flags": flags,
          "order": rep["order"], "ground": rep["ground"], "inbetween": rep["inbetween"],
          "cycle_frames": rep["cycle_frames"], "facing_rendered": "right" if facing > 0 else "left",
          "travel_px_per_s": round(abs(P["cycle_travel"]) / (len(frames) / float(fps)), 1),
          "ghost_ratio_max_any_frame": round(max(ghosts), 3), "measured": m,
          "supported_directions": ["ltr", "rtl"], "not_supported": ["toward camera", "away from camera"]}
    with open(os.path.join(out_dir, "walk_v2_qa.json"), "w") as f:
        json.dump(qa, f, indent=1)
    return qa
