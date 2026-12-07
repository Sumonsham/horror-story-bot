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


JUDGE_PROMPT = (
    "Picture 1 is the REFERENCE woman of a story. Pictures 2 and on are walking poses that must show EXACTLY the same "
    "person. For each pose picture judge strictly: same_person (the same face: shape, age, features), same_hair (the "
    "same hairstyle / bun / hair length), same_outfit (the same saree, blouse colour, border and jewellery), footwear "
    "(what is on HER feet: 'barefoot', 'sandals', 'heels', 'shoes' or 'unclear'), distorted (extra / missing / broken "
    "limbs, a melted face or feet). Answer ONLY JSON: {\"reference_footwear\": \"barefoot|sandals|heels|shoes|unclear\", "
    "\"poses\": [{\"pose\": 1, \"same_person\": true, \"same_hair\": true, \"same_outfit\": true, "
    "\"footwear\": \"barefoot\", \"distorted\": false}]}")


def identity_gate(poses, judged=None, sims=None, _force_strict=False):
    """STRICT IDENTITY GATE (owner, 7 Dec 2026): a pose is kept only when it is the same character as the others -
    face / hair (head band), clothing (body band), feet / footwear (feet band) against the pack's median
    (WALK_CONSIST_MIN 0.75), body proportions (shoulder width and figure height within 20% of the median), the
    costume against the painted person (sims >= 0.55), and - when the vision judge has looked (production: Gemini,
    free) - the same face, hair and outfit, no distortion, and ONE footwear: the reference's if it shows, else the
    poses' majority (a barefoot character never gets shoes, nor the other way round). Returns (kept indices, report)."""
    lim = float(os.environ.get("WALK_CONSIST_MIN") or 0.75)
    cons = consistency(poses, min_sim=lim)
    hs = [P["a"].shape[0] for P in poses]
    sh = []
    for P in poses:
        m = P["a"] > 0.5
        r = int(0.22 * m.shape[0])
        sh.append(float(m[max(0, r - 3):r + 3].sum(1).mean()))
    mh, ms = float(np.median(hs)), float(np.median(sh))
    jl = {}
    ref_fw = None
    if isinstance(judged, dict):
        ref_fw = str(judged.get("reference_footwear") or "").lower() or None
        for r in judged.get("poses") or []:
            try:
                jl[int(r.get("pose")) - 1] = r
            except (TypeError, ValueError):
                pass
    fws = [str(jl[i].get("footwear") or "unclear").lower() for i in jl]
    known = [f for f in fws if f and f != "unclear"]
    want_fw = ref_fw if ref_fw and ref_fw != "unclear" else (max(set(known), key=known.count) if known else None)
    out, keep = [], []
    for i, P in enumerate(poses):
        why = []
        if cons["head"][i] < lim:
            why.append(f"face / hair looks different ({cons['head'][i]:.2f})")
        if cons["body"][i] < lim:
            why.append(f"clothing differs ({cons['body'][i]:.2f})")
        if cons["feet"][i] < lim:
            why.append(f"feet / footwear differ ({cons['feet'][i]:.2f})")
        if abs(sh[i] - ms) > 0.2 * ms or abs(hs[i] - mh) > 0.2 * mh:
            why.append("body proportions differ")
        if sims is not None and i < len(sims) and sims[i] < 0.55:
            why.append(f"costume differs from the painted person ({sims[i]:.2f})")
        r = jl.get(i)
        if r is not None:
            if r.get("same_person") is False:
                why.append("judge: not the same face")
            if r.get("same_hair") is False:
                why.append("judge: different hair")
            if r.get("same_outfit") is False:
                why.append("judge: different outfit")
            if r.get("distorted") is True:
                why.append("judge: distorted")
            fw = str(r.get("footwear") or "unclear").lower()
            if want_fw and fw != "unclear" and fw != want_fw:
                why.append(f"judge: footwear {fw} (character: {want_fw})")
        out.append({"pose": i, "file": os.path.basename(str(P.get("path", ""))), "reasons": why})
        if not why:
            keep.append(i)
    return keep, {"kept": keep, "poses": out, "footwear": want_fw, "judge": bool(jl), "limit": lim}


def prepare_pack(painting, cf_fn, cutout, work_dir, log=print, vision_fn=None, engine_test=False):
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
    if (not engine_test and os.environ.get("HORROR_WALK_GENERATE", "0") != "1"
            and not os.path.isdir(os.path.join(d, "poses"))):
        # (owner, 7 Dec 2026: "do not spend Cloudflare image-generation credits without my explicit approval") -
        # new pose pictures are made only when the owner turns HORROR_WALK_GENERATE=1 on
        log("    walk: no approved pose pictures for this person and new ones need the owner's approval "
            "(HORROR_WALK_GENERATE=1) - the static scene, no credit spent")
        return None
    master = master_reference(ref, vision_fn, d, log=log) if not engine_test else None
    if master is None and not engine_test and not os.path.isdir(os.path.join(d, "poses")):
        log("    walk: NOT used - Gemini Vision is unavailable, so new poses could not be verified; no picture made")
        return None
    try:
        if engine_test or os.path.isdir(os.path.join(d, "poses")):
            paths = make_poses(ref, os.path.join(d, "poses"), cf_fn, desc=master_words(master), log=log)
        else:                                                 # NEW poses: the strict consecutive-frame generator
            paths, gen_rep, _spec = generate_strict(ref, os.path.join(d, "poses"), cf_fn, vision_fn,
                                                    retries=int(os.environ.get("HORROR_WALK_RETRIES") or 0), log=log)
            if paths is None:
                log(f"    walk: NOT used - {gen_rep.get('status')} (pictures requested: "
                    f"{gen_rep.get('cloudflare_images_requested')})")
                return None
    except Exception as e:
        log(f"    walk: the pose pictures could not be made ({str(e)[:120]})")
        return None
    poses = [cut_pose(p, int(by1 - by0), cutout) for p in paths]
    if any(P is None for P in poses):
        log("    walk: a pose could not be cut out - not used")
        return None
    sims, ok_ = check_identity(np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8),
                               (L["fg_a"][by0:by1, bx0:bx1] * 255).astype(np.uint8), poses)
    common = load_common(paths, int(by1 - by0), cutout)       # one common scale: proportions can be compared
    if any(P is None for P in common):
        log("    walk: a pose could not be cut out - not used")
        return None
    if engine_test:                                           # walk_long_test only: the ENGINE is tested, nothing
        keep = list(range(len(paths)))                        # is approved (the pack is marked and production's
        gate = {"identity_gate": {"verification_provider": None, "verification_status": "not_run_engine_test",
                                  "production_approved": False,
                                  "decision": "ENGINE TEST - identity gate not applied, NOT a production approval"}}
    else:
        mfw = (master or {}).get("footwear")
        keep, gate = production_gate(ref, paths, common, vision_fn, sims, log=log,
                                     require_footwear=mfw if mfw and mfw != "unclear" else None)
    legs = leg_check([poses[i] for i in keep]) if len(keep) >= 2 else {"mean": 0.0}
    qa = {"identity_vs_painting_colour": sims, "legs": legs, **gate}
    with open(os.path.join(d, "qa.json"), "w") as f:
        json.dump(qa, f, indent=1, ensure_ascii=False)
    if not keep or legs["mean"] <= 0.12:
        g = gate["identity_gate"]
        bad = "; ".join(f"pose {r['pose_number']}: {', '.join(r['reasons'])}" for r in gate.get("poses", [])
                        if r["reasons"])
        log(f"    walk: NOT used - {g.get('decision')}; {bad[:500]} - the static scene instead")
        return None
    c = cfg()
    ref_bgr, ref_a = L["fg"][by0:by1, bx0:bx1], L["fg_a"][by0:by1, bx0:bx1]
    full = [match_light(common[i], ref_bgr, ref_a) for i in keep]
    sel, cont = best_continuous(full, c, log=log)             # poses that make a CONTINUOUS walk, or none
    qa["continuity"] = cont
    if engine_test and sel is None:                           # engine test: all poses, the failure is REPORTED
        sel = list(range(len(full)))
        qa["continuity"]["engine_test_note"] = "continuity gate not applied in the engine test - see the measured slide"
    if sel is None:
        with open(os.path.join(d, "qa.json"), "w") as f:
            json.dump(qa, f, indent=1, ensure_ascii=False)
        log(f"    walk: NOT used - the poses do not make a continuous walk ({cont.get('decision')}) - static scene")
        return None
    frames, rep = build_cycle([full[i] for i in sel], c, log=log)
    frames, facing = orient(frames, rep, c["direction"])
    qa["engine_v2"] = {k: rep[k] for k in ("order", "ground", "inbetween", "cycle_frames", "facing")}
    qa["used_pose_numbers"] = [keep[i] + 1 for i in sel]
    with open(os.path.join(d, "qa.json"), "w") as f:
        json.dump(qa, f, indent=1, ensure_ascii=False)
    save_pack(pack, frames, {"facing": facing, "fpp": rep["frames_per_pose"], "feet_y": float(L["feet_y"]),
                             "cx": float(L["cx"]), "engine_test": bool(engine_test),
                             "used_pose_numbers": qa["used_pose_numbers"]})
    keep = [keep[i] for i in sel]
    log(f"    walk: pack ready for {os.path.basename(painting)} (poses {qa['used_pose_numbers']}, "
        f"{'ENGINE TEST' if engine_test else 'Gemini-verified'}, legs {legs['mean']})")
    return pack


def cycle_slides(frames, cyc):
    """planted-foot movement at every frame change of the cycle (incl. the loop seam), placed at their world x"""
    prev, out = None, []
    n = len(frames)
    for k in range(n + 1):
        f = frames[k % n]
        X = (k // n) * cyc + float(f["world"])
        g = [x + X - _frame_anchor(f) for x, _ in _ground_feet(f["a"], 0.0)]
        if prev and g:
            out.append(min(abs(x - y) for x in g for y in prev))
        prev = g
    return out


def best_continuous(poses, c=None, log=print):
    """FOOT-CONTACT GATE (owner: "if generated poses are incompatible with continuous walking, reject them rather than
    forcing interpolation"): the cycle of the given poses - or of the best subset with at least HORROR_WALK_MIN_POSES -
    must keep the planted foot within HORROR_WALK_MAX_SLIDE px (default 20) at EVERY frame change, p95 within 10 and
    mean within 3. Returns (indices or None, report)."""
    import itertools
    c = dict(c or cfg())
    need = int(os.environ.get("HORROR_WALK_MIN_POSES") or 6)
    mx = float(os.environ.get("HORROR_WALK_MAX_SLIDE") or 20)
    p95_lim, mean_lim = min(10.0, mx), min(3.0, mx)
    fast = dict(c, interp=False)
    h = float(np.median([P["a"].shape[0] for P in poses]))
    min_travel = float(os.environ.get("HORROR_WALK_MIN_STRIDE") or 0.35) * h   # one cycle must carry her this far
    tried, shuffles = [], []
    for size in range(len(poses), max(need, 2) - 1, -1):
        for sub in itertools.combinations(range(len(poses)), size):
            fr, rep = build_cycle([poses[i] for i in sub], fast, log=lambda *a: None)
            sl = cycle_slides(fr, rep["cycle_travel_px"])
            if not sl:
                continue
            if abs(rep["cycle_travel_px"]) < min_travel:       # feet that barely move her = marching, not walking
                shuffles.append((sub, round(abs(rep["cycle_travel_px"]), 1), round(max(sl), 1)))
                continue
            tried.append((max(sl), sub, sl))
            if len(tried) > 64:
                break
        if any(t[0] <= mx for t in tried):
            break
    if not tried:
        return None, {"decision": f"no pose set moves her forward at least {min_travel:.0f} px a cycle "
                                  f"(real forward movement)", "marching_sets": shuffles[:5]}
    tried.sort(key=lambda t: t[0])
    for _, sub, _ in tried[:6]:                              # the best candidates, now WITH the in-betweens
        fr, rep = build_cycle([poses[i] for i in sub], c, log=lambda *a: None)
        sl = np.array(cycle_slides(fr, rep["cycle_travel_px"]))
        m = {"pose_indices": list(sub), "max": round(float(sl.max()), 1), "p95": round(float(np.percentile(sl, 95)), 1),
             "mean": round(float(sl.mean()), 2), "cycle_travel_px": round(abs(rep["cycle_travel_px"]), 1),
             "min_travel_px": round(min_travel, 1)}
        if abs(rep["cycle_travel_px"]) >= min_travel and m["max"] <= mx and m["p95"] <= p95_lim and m["mean"] <= mean_lim:
            return list(sub), dict(m, decision="continuous", limits={"max": mx, "p95": p95_lim, "mean": mean_lim})
    best = tried[0]
    return None, {"decision": f"the best walking set still slides {best[0]:.0f} px (limit {mx:.0f})",
                  "best_subset": list(best[1]), "best_max_slide_keys_only": round(best[0], 1),
                  "limits": {"max": mx, "p95": p95_lim, "mean": mean_lim}}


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
             "feet_y": float(meta.get("feet_y", 0.0)), "cx": float(meta.get("cx", 0.0)), "fpp": int(meta.get("fpp", 3)),
             "contact": [int(c) for c in meta.get("contact") or [0]],
             "engine_test": bool(meta.get("engine_test"))}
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
                ys5 = np.nonzero((ca > 0.5).any(1))[0]        # the solid feet (not the faint warped edge) stand
                y1 = (ys5.max() if len(ys5) else ys.max()) + 1  # on the ground line (the warped feet can lift: the lowest
                fr = {"bgr": cbgr[y0:y1, x0:xs.max() + 1],    #  opaque pixel goes back onto the ground line)
                      "a": ca[y0:y1, x0:xs.max() + 1], "dx": 0.0, "key": None}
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
    pin = None
    if c["ground_lock"] and (os.environ.get("HORROR_WALK_PIN_FEET") or "1") != "0":
        pin = pin_feet(out, facing, float(np.mean(steps)) / fpp)
        if pin:
            for f, X in zip(out, pin["world"]):
                f["world"] = X
            for j, f in enumerate(out):
                f["dx"] = f["world"] - (out[j - 1]["world"] if j else out[-1]["world"] - pin["cycle"])
    if not c["ground_lock"]:
        avg = float(np.mean([abs(s) for s in steps])) * facing / fpp
        for f in out:
            f["dx"] = avg
            f["world"] = None
    rep = {"order": orep, "ground": srep, "inbetween": irep, "frames_per_pose": fpp,
           "cycle_frames": len(out), "facing": srep["facing"],
           "cycle_travel_px": round(float(pin["cycle"] if pin else sum(steps)), 1),
           "feet_pinned": bool(pin), "pin": (pin or {}).get("report")}
    return out, rep


def _ground_feet(a, anchor):
    """the feet that touch the ground in this picture: [(x relative to the anchor, gap to the ground px)]"""
    m = a > 0.5
    rows = np.nonzero(m.any(1))[0]
    if len(rows) == 0:
        return []
    h = rows.max() + 1
    low = m[int(0.92 * h):h]
    cols = np.nonzero(low.any(0))[0]
    if len(cols) == 0:
        return []
    groups, st = [], cols[0]
    for i in range(1, len(cols)):
        if cols[i] - cols[i - 1] > max(3, 0.015 * h):
            groups.append((st, cols[i - 1]))
            st = cols[i]
    groups.append((st, cols[-1]))
    out = []
    for g0, g1 in groups:
        r = np.nonzero(m[:h, g0:g1 + 1].any(1))[0]
        gap = float(h - 1 - r.max()) if len(r) else 99.0
        if gap < 0.035 * h:
            out.append((float((g0 + g1) / 2.0 - anchor), gap))
    return out


def pin_feet(frames, facing, mean_dx):
    """FOOT PINNING (owner, 7 Dec 2026: "improve the worst-case foot sliding"): every frame of the cycle is placed so
    the foot on the ground stays where it stood in the frame before; the body's travel is what the feet give. A frame
    whose feet do not fit (the pose pictures disagree) moves by the mean step and the planted foot is taken again.
    Returns {"world": [...], "cycle": travel of one loop, "report": {...}} or None when the feet cannot be read."""
    n = len(frames)
    F = [_ground_feet(f["a"], _frame_anchor(f)) for f in frames]
    if sum(1 for x in F if x) < 0.7 * n or abs(mean_dx) < 0.5:
        return None
    X = [0.0]
    lowest = min(F[0], key=lambda c: c[1]) if F[0] else (0.0, 0.0)
    plant_w = X[0] + lowest[0]
    pinned, repins = 0, 0
    for j in range(1, n + 1):
        cand = F[j % n]
        best = None
        for r, _ in cand:
            dx = (plant_w - r) - X[-1]
            lo_k = float(os.environ.get("HORROR_WALK_PIN_MIN") or -0.5)   # a tiny step back allowed
            if dx * facing >= lo_k * abs(mean_dx) and abs(dx - mean_dx) <= 1.5 * abs(mean_dx):
                if best is None or abs(dx - mean_dx) < abs(best - mean_dx):
                    best = dx
        if best is None:
            best = mean_dx
            repins += 1
        else:
            pinned += 1
        X.append(X[-1] + best)
        if cand:
            lo = min(cand, key=lambda c: c[1])
            plant_w = X[-1] + lo[0]                          # the lowest foot now carries her
    cyc = X[n] - X[0]
    if cyc * facing <= 0:
        return None
    return {"world": X[:n], "cycle": cyc,
            "report": {"pinned_frames": pinned, "re_pinned_frames": repins, "cycle_travel_px": round(cyc, 1)}}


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
    contact = [j for j, f in enumerate(frames) if f.get("key") is not None and not f.get("hold")
               and len(_ground_feet(f["a"], 0.0)) >= 2]
    if not contact:
        contact = [j for j, f in enumerate(frames) if f.get("key") is not None and not f.get("hold")] or [0]
    meta = dict(meta, cycle_travel=float(sum(f["dx"] for f in frames)), contact=contact)
    np.savez_compressed(path, v=2, n=len(frames), anchors=np.array(anchors, np.float32),
                        world=np.array(world, np.float32), meta=json.dumps(meta), **arrs)


def mirrored(P):
    """the same pack walking the other way (a side-view walk mirrored is still a correct walk)"""
    if "_mirror" in P:
        return P["_mirror"]
    M = dict(P)
    M["frames"] = [(b[:, ::-1].copy(), a[:, ::-1].copy()) for b, a in P["frames"]]
    M["anchors"] = np.array([P["frames"][j][1].shape[1] - float(P["anchors"][j]) for j in range(P["n"])], np.float32)
    M["world"] = -np.asarray(P["world"], np.float32)
    M["cycle_travel"] = -float(P["cycle_travel"])
    M["_mirror"] = P
    P["_mirror"] = M
    return M


def plan_line(P, dur, W, fps, x_start=None, j_start=None, run=False):
    """DISTANCE-AWARE WALK for one line (owner, 7 Dec 2026: "she reaches the end in 2 s and then stands still"):
      * the walking space is the middle 60% of the picture (she never leaves it);
      * the walking speed is fitted to the line: slower steps (down to HORROR_WALK_MIN_PACE 0.6 of the normal
        cadence) when the line is long, never faster than normal;
      * when even the slow walk would run out of space she goes on WALKING IN PLACE - legs, arms and body keep the
        cycle, she does not freeze while the line is still being spoken;
      * the start eases in from a contact pose (weight transfer) and the end eases out and stops ON a contact pose
        (both feet on the ground) - no jump.
    Returns a plan dict used by layer_at()."""
    n = P["n"]
    C = float(P["cycle_travel"])
    facing = 1.0 if C >= 0 else -1.0
    v0 = abs(C) / n                                            # px per cycle frame (ground-locked)
    rate = 1.5 if run else 1.0
    lo, hi = 0.2 * W, 0.8 * W
    contact = P.get("contact") or [0]
    j0 = int(j_start if j_start is not None else contact[0])
    ta = td = min(0.35, dur / 4.0)
    cruise = max(0.0, dur - (ta + td) / 2.0)                  # the accel / decel ramps count half
    if x_start is None:                                        # she sets off from her own painted spot
        x_start = float(np.clip(P["cx"], lo, hi))
    space = (hi - x_start) if facing > 0 else (x_start - lo)
    space = max(0.0, space)
    min_pace = float(os.environ.get("HORROR_WALK_MIN_PACE") or 0.6)
    full = v0 * fps * rate * cruise                            # travel at the normal pace
    pace = 1.0 if full <= space or full <= 0 else max(min_pace, space / full)
    phase_total = fps * rate * pace * cruise                   # cycle frames walked in the line
    # land on a contact pose: the nearest one to where the phase would end
    end = j0 + phase_total
    best = None
    for c in contact:
        for k in range(int(end // n) - 1, int(end // n) + 2):
            cand = k * n + c
            if cand > j0 and (best is None or abs(cand - end) < abs(best - end)):
                best = cand
    if best is not None and cruise > 0:
        pace *= (best - j0) / max(1e-6, phase_total)
        phase_total = best - j0
    return {"n": n, "C": C, "facing": facing, "j0": j0, "x0": float(x_start), "space": space, "pace": pace,
            "ta": ta, "td": td, "dur": dur, "fps": fps, "rate": rate, "phase_total": phase_total,
            "in_place_after": space / max(1e-6, v0)}           # cycle frames after which she walks in place


def _phase(pl, t):
    """cycle frames walked by time t (smooth ease-in, cruise, ease-out)"""
    ta, td, dur = pl["ta"], pl["td"], pl["dur"]
    k = pl["fps"] * pl["rate"] * pl["pace"]
    t = min(max(t, 0.0), dur)
    b = 0.35                                                   # she sets off / stops with a real first step
    ph = 0.0
    a = min(t, ta)                                             # ease in: the speed rises (smoothstep from 35%)
    if ta > 0:
        u = a / ta
        ph += k * ta * (b * u + (1 - b) * (u ** 3 - 0.5 * u ** 4))
    if t > ta:
        ph += k * (min(t, dur - td) - ta)
    if t > dur - td and td > 0:
        u = (t - (dur - td)) / td
        ph += k * td * (b * u + (1 - b) * (u - u ** 3 + 0.5 * u ** 4))
    full = k * ((dur - ta - td) + (b + (1 - b) / 2) * (ta + td))
    return ph * (pl["phase_total"] / full) if full > 0 else 0.0


def layer_at(P, pl, t, W, H):
    """the walking person at time t of the planned line: (src, alpha, X, frame index, walking-in-place?)"""
    n = pl["n"]
    ph = _phase(pl, t)
    jj = pl["j0"] + int(ph)
    j = jj % n
    cyc0, j0 = divmod(pl["j0"], n)
    cyc, _ = divmod(jj, n)
    travelled = (cyc - cyc0) * pl["C"] + float(P["world"][j]) - float(P["world"][j0])
    in_place = abs(travelled) > pl["space"]
    if in_place:                                               # out of space: the legs go on, she stays
        travelled = pl["facing"] * pl["space"]
    X = pl["x0"] + travelled
    bgr, a = P["frames"][j]
    return _place(bgr, a, X, float(P["anchors"][j]), P["feet_y"], W, H) + (float(X), j, in_place)


def _place(bgr, a, X, anchor, feet_y, W, H, sy=1.0, sx=0.0):
    import cv2
    if sy != 1.0 or sx:                                        # breathing / weight shift, sub-pixel, feet fixed
        h0, w0 = a.shape
        M = np.float32([[1.0, sx / max(1.0, h0) * 0.0, 0.0], [0.0, sy, (1.0 - sy) * (h0 - 1)]])
        # the upper body leans by sx px at the head, nothing at the feet (a shear, so the feet stay planted)
        M[0, 1] = -sx / max(1.0, h0)
        M[0, 2] = sx
        bgr = cv2.warpAffine(bgr, M, (w0, h0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        a = cv2.warpAffine(a, M, (w0, h0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    h, w = a.shape
    left = int(round(X - anchor))
    top = int(round(feet_y - h))
    src = np.zeros((H, W, 3), np.float32)
    al = np.zeros((H, W), np.float32)
    y0, y1, xa, xb = max(0, top), min(H, top + h), max(0, left), min(W, left + w)
    if y1 > y0 and xb > xa:
        src[y0:y1, xa:xb] = bgr[y0 - top:y1 - top, xa - left:xb - left]
        al[y0:y1, xa:xb] = a[y0 - top:y1 - top, xa - left:xb - left]
    return src, al


def settled_at(P, X, j, t_since, W, H):
    """after a stop: the contact pose she stopped on, the body settling (a small dip in the first 0.35 s) and then
    breathing - never a frozen sticker"""
    bgr, a = P["frames"][j]
    dip = 0.006 * np.sin(np.pi * min(1.0, t_since / 0.35)) if t_since < 0.35 else 0.0
    sy = 1.0 - dip + 0.0035 * np.sin(2 * np.pi * t_since / 3.6 + 0.6)      # breathing never starts at rest
    sx = 1.6 * np.sin(2 * np.pi * t_since / 5.3)              # a slow weight shift: the head moves, the feet stay
    return _place(bgr, a, X, float(P["anchors"][j]), P["feet_y"], W, H, sy=sy, sx=sx)


def frame_layer_v2(P, t_walk, dur, W, H, run=False, fps=None, x_start=None, j_start=None):
    """one walking line from its start (no earlier state): plan + the layer at t_walk"""
    fps = fps or cfg()["fps"]
    pl = plan_line(P, dur, W, fps, x_start=x_start, j_start=j_start, run=run)
    src, al, X, j, _ = layer_at(P, pl, t_walk, W, H)
    return src, al, X


class Walker:
    """the walking person of ONE painting through a clip: walk lines are planned one after the other (she goes on
    from where she stopped, on the pose she stopped on); between them she stands settled and breathing; when the
    space in front of her is used up she walks in place (no instant flip round - there are no turning poses)"""

    def __init__(self, P, W, H, fps=None):
        self.P0, self.W, self.H = P, W, H
        self.fps = fps or cfg()["fps"]
        self.P = P
        self.plan = None
        self.line = None
        self.pending = None
        self.stop = None                                       # (X, j, t_stop)
        self.last_t = -1.0

    def at(self, t, line=None, run=False):
        """t = clip seconds; line = (start, end) of the walking line now, or None (not walking)"""
        if line is not None:
            if self.line != line:
                self.line = line
                xs, js = (self.stop[0], self.stop[1]) if self.stop else (None, None)
                x_ = xs if xs is not None else float(np.clip(self.P["cx"], 0.2 * self.W, 0.8 * self.W))
                fwd = (self.W * 0.8 - x_) if self.P["cycle_travel"] >= 0 else (x_ - self.W * 0.2)
                back = 0.6 * self.W - fwd
                auto = cfg()["direction"] not in ("ltr", "rtl")
                # the FIRST walk may set off toward the larger space (nothing of the walker was on screen before).
                # Later, with no room ahead, she does NOT flip round (no turning poses = no natural turn): the safe
                # transition is to keep walking in place from where she stood.
                if xs is None and auto and back > fwd:
                    self.P = mirrored(self.P)
                    js = None
                self.plan = plan_line(self.P, max(0.5, line[1] - line[0]), self.W, self.fps, x_start=xs,
                                      j_start=js, run=run)
                _, _, Xf, jf, _ = layer_at(self.P, self.plan, self.plan["dur"], 4, 4)
                self.pending = (Xf, jf, line[1])               # where / how she will stand when the line ends
            src, al, X, j, inplace = layer_at(self.P, self.plan, t - line[0], self.W, self.H)
            self.stop = self.pending
            return src, al, X, ("in_place" if inplace else "walk")
        if self.stop is None:
            return None
        X, j, t_stop = self.stop
        src, al = settled_at(self.P, X, j, max(0.0, t - t_stop), self.W, self.H)
        return src, al, X, "settled"


def measure_slide(layers, fps, skip=None):
    """FOOT CONTACT check on the rendered layers: in every frame the feet that touch the ground are found; from one
    frame to the next the foot that stayed on the ground is the one that moved least - that movement is the slide.
    `skip` = frame indices left out (walk-in-place frames, measured separately). Also the gap between the lowest
    foot and the ground line."""
    slides, floats, prev = [], [], None
    skip = skip or set()
    for i, (al, ground) in enumerate(layers):
        m = al > 0.5
        rows = np.nonzero(m.any(1))[0]
        if len(rows) == 0:
            prev = None
            continue
        floats.append(float(abs(ground - 1 - rows.max())))
        cur = [x for x, _ in _ground_feet(al, 0.0)]
        if prev and cur and i not in skip:
            slides.append(min(abs(x - y) for x in cur for y in prev))
        prev = cur
    sl = np.array(slides) if slides else np.zeros(1)
    return {"planted_foot_slide_px_mean": round(float(sl.mean()), 2),
            "planted_foot_slide_px_p95": round(float(np.percentile(sl, 95)), 2),
            "planted_foot_slide_px_max": round(float(sl.max()), 2),
            "feet_off_ground_px_max": round(float(max(floats)) if floats else 0.0, 1),
            "frames_measured": len(slides)}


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


# ======================================================================================================================
# GEMINI VISION IDENTITY VERIFICATION (owner's final production fix prompt, 7 Dec 2026)
#   every pose is shown to Gemini ON ITS OWN next to the master reference (one request per pose); the answer is the
#   only thing recorded as "gemini_vision". No key / no answer = UNAVAILABLE = not approved. The local colour /
#   proportion heuristics are recorded separately ("local_heuristics") and never written as Gemini's result.
#   Numbering: pose_number = 1-based (the file order: 00_1_... = pose 1), index = 0-based.
# ======================================================================================================================
FOOTWEAR = ("barefoot", "sandals", "heels", "shoes", "unclear")
POSE_JUDGE_PROMPT = (
    "Picture 1 is the MASTER REFERENCE of a story character (a woman). Picture 2 is ONE walking pose that must show "
    "EXACTLY the same character. Judge strictly and independently, ONLY from what you see:\n"
    "face_same (same face shape, age, features), hair_same (same hairstyle and bun), saree_same (same saree colour "
    "and design/border), blouse_same (same blouse colour and design), proportions_same (same body proportions), "
    "legs_feet_ok (two legs, two feet, natural anatomy), footwear_reference and footwear_pose (each one of: "
    "barefoot, sandals, heels, shoes, unclear), footwear_same (the same footwear as the reference, or both clearly "
    "barefoot; false if one has footwear and the other not, or a different kind), style_same (same drawing style), "
    "distortion (true if any limb, hand, foot or the face is broken, melted, extra or missing).\n"
    "Answer ONLY JSON: {\"face_same\": true, \"hair_same\": true, \"saree_same\": true, \"blouse_same\": true, "
    "\"proportions_same\": true, \"legs_feet_ok\": true, \"footwear_reference\": \"barefoot\", "
    "\"footwear_pose\": \"barefoot\", \"footwear_same\": true, \"style_same\": true, \"distortion\": false, "
    "\"notes\": \"one short sentence\"}")
CRITERIA = (("face_same", "face differs"), ("hair_same", "hair / bun differs"), ("saree_same", "saree differs"),
            ("blouse_same", "blouse differs"), ("proportions_same", "body proportions differ"),
            ("legs_feet_ok", "legs / feet wrong"), ("style_same", "drawing style differs"))


def _fw(v):
    v = str(v or "unclear").strip().lower()
    return v if v in FOOTWEAR else "unclear"


def gemini_verify(ref_path, pose_paths, vision_fn, log=print, require_footwear=None):
    """one Gemini Vision request per pose (reference + that pose). vision_fn(prompt, [ref, pose]) returns the parsed
    JSON or None. Returns (per-pose list, status: completed / partial / unavailable)."""
    out = []
    got = 0
    for k, p in enumerate(pose_paths):
        js = None
        if vision_fn is not None:
            try:
                js = vision_fn(POSE_JUDGE_PROMPT, [ref_path, p])
            except Exception as e:
                log(f"    gemini pose {k + 1}: {str(e)[:100]}")
                js = None
        if not isinstance(js, dict) or not any(c in js for c, _ in CRITERIA):
            out.append({"pose_number": k + 1, "index": k, "file": os.path.basename(p), "status": "no_response",
                        "passed": False, "reasons": ["not verified by Gemini (no answer)"]})
            continue
        got += 1
        why = [msg for c, msg in CRITERIA if js.get(c) is False]
        if js.get("distortion") is True:
            why.append("distortion")
        fr, fp = _fw(js.get("footwear_reference")), _fw(js.get("footwear_pose"))
        if js.get("footwear_same") is False or (fr != "unclear" and fp != "unclear" and fr != fp):
            why.append(f"footwear {fp} vs reference {fr}")
        elif require_footwear and fp != require_footwear:
            why.append(f"footwear {fp} - must be {require_footwear}")
        out.append({"pose_number": k + 1, "index": k, "file": os.path.basename(p), "status": "completed",
                    "answer": {c: js.get(c) for c, _ in CRITERIA} | {"distortion": js.get("distortion"),
                                                                     "footwear_reference": fr, "footwear_pose": fp,
                                                                     "footwear_same": js.get("footwear_same"),
                                                                     "notes": str(js.get("notes") or "")[:200]},
                    "passed": not why, "reasons": why})
    status = "unavailable" if got == 0 else ("completed" if got == len(pose_paths) else "partial")
    # one footwear for the whole character: the reference's when Gemini could see it, else the passing poses' own
    refs = [r["answer"]["footwear_reference"] for r in out if r["status"] == "completed"
            and r["answer"]["footwear_reference"] != "unclear"]
    ref_fw = max(set(refs), key=refs.count) if refs else None
    poses_fw = [r["answer"]["footwear_pose"] for r in out if r["status"] == "completed" and r["passed"]
                and r["answer"]["footwear_pose"] != "unclear"]
    char_fw = ref_fw or (max(set(poses_fw), key=poses_fw.count) if poses_fw else None)
    for r in out:
        if r["status"] == "completed" and char_fw:
            fp = r["answer"]["footwear_pose"]
            if fp != "unclear" and fp != char_fw and not any(x.startswith("footwear") for x in r["reasons"]):
                r["reasons"].append(f"footwear {fp} vs the character's {char_fw}")
                r["passed"] = False
    return out, status, {"reference": ref_fw, "character": char_fw}


def local_heuristics(poses, sims=None):
    """the local colour / proportion checks (NOT Gemini): per pose passed + reasons"""
    lim = float(os.environ.get("WALK_CONSIST_MIN") or 0.75)
    keep, rep = identity_gate(poses, None, sims, _force_strict=True)
    return [{"index": r["pose"], "pose_number": r["pose"] + 1, "passed": not r["reasons"], "reasons": r["reasons"]}
            for r in rep["poses"]], lim


def production_gate(ref_path, pose_paths, poses, vision_fn, sims=None, log=print, require_footwear=None):
    """the production identity decision. A pose passes only when Gemini verified it AND the local checks pass.
    production_approved = verification not unavailable AND passed >= HORROR_WALK_MIN_POSES (6). Returns
    (kept indices, report). There is no switch that approves poses without Gemini."""
    need = int(os.environ.get("HORROR_WALK_MIN_POSES") or 6)
    gem, status, fw = gemini_verify(ref_path, pose_paths, vision_fn, log=log, require_footwear=require_footwear)
    loc, lim = local_heuristics(poses, sims)
    rows, keep = [], []
    for k in range(len(pose_paths)):
        g, l_ = gem[k], loc[k]
        reasons = [f"gemini: {x}" for x in g["reasons"]] + [f"local: {x}" for x in l_["reasons"]]
        ok = g["passed"] and l_["passed"]
        rows.append({"pose_number": k + 1, "index": k, "file": os.path.basename(pose_paths[k]),
                     "gemini_vision": g, "local_heuristics": l_, "final_passed": ok, "reasons": reasons})
        if ok:
            keep.append(k)
    approved = status != "unavailable" and len(keep) >= need
    if status == "unavailable":
        why = "Gemini Vision verification UNAVAILABLE - unverified poses are never approved"
    elif len(keep) < need:
        why = f"only {len(keep)} of {len(pose_paths)} poses passed (minimum {need})"
    else:
        why = f"{len(keep)} of {len(pose_paths)} poses passed"
    rep = {"identity_gate": {"verification_provider": "gemini_vision", "verification_status": status,
                             "total_poses": len(pose_paths), "passed": len(keep),
                             "failed": len(pose_paths) - len(keep), "minimum_required": need,
                             "production_approved": approved, "decision": why,
                             "passed_pose_numbers": [k + 1 for k in keep]},
           "numbering": "pose_number is 1-based (file order: 00_1_... = pose 1); index is 0-based",
           "footwear": {"source": "gemini_vision" if status != "unavailable" else None, **fw},
           "local_heuristics_provider": f"local colour bands + proportions (limit {lim}) - not Gemini",
           "poses": rows}
    return (keep if approved else []), rep


def gate_report(painting, pose_paths, cutout, vision_fn, log=print, out_dir=None):
    """the production decision for already-made poses, WITHOUT making any picture: master reference from the
    painting, Gemini per pose, local checks, then the foot-contact gate on the passing poses. Returns the report."""
    import cv2
    import cartoon25d as C
    L = C.split_25d_layers(painting, 1280, 720, cutout_fn=cutout)
    bx0, by0, bx1, by1 = L["bbox"]
    out_dir = out_dir or os.path.dirname(pose_paths[0])
    os.makedirs(out_dir, exist_ok=True)
    ref = os.path.join(out_dir, "master_reference.jpg")
    cv2.imwrite(ref, np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8))
    common = load_common(pose_paths, int(by1 - by0), cutout)
    u8 = [dict(P, bgr=np.clip(P["bgr"], 0, 255).astype(np.uint8)) for P in common]
    sims, _ = check_identity(np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8),
                             (L["fg_a"][by0:by1, bx0:bx1] * 255).astype(np.uint8), u8)
    keep, rep = production_gate(ref, pose_paths, common, vision_fn, sims, log=log)
    rep["identity_vs_painting_colour"] = [round(float(x), 3) for x in sims]
    if keep:
        ref_bgr, ref_a = L["fg"][by0:by1, bx0:bx1], L["fg_a"][by0:by1, bx0:bx1]
        sel, cont = best_continuous([match_light(common[i], ref_bgr, ref_a) for i in keep], log=log)
        rep["foot_contact_gate"] = cont
        if sel is None:
            rep["identity_gate"]["production_approved"] = False
            rep["identity_gate"]["decision"] += " - but the poses do not make a continuous walk: " + cont["decision"]
    else:
        rep["foot_contact_gate"] = {"decision": "not run (identity gate did not approve)"}
    rep["final_production_decision"] = ("WALK" if rep["identity_gate"]["production_approved"]
                                        else "STATIC SCENE (safe fallback)")
    return rep


# ======================================================================================================================
# MASTER REFERENCE (owner, 7 Dec 2026: "every new walking pose must use the same reference character")
#   one master per character: the reference picture + Gemini's written description of what must never change
#   (face, hair / bun, saree, blouse, jewellery, proportions, FOOTWEAR, style). The same master picture goes into every
#   pose request and into every Gemini check; its words go into every pose prompt. No master (Gemini unavailable) =
#   no pose picture is made at all (an unverifiable picture would only waste a Cloudflare credit).
# ======================================================================================================================
MASTER_PROMPT = (
    "This is the MASTER REFERENCE of a story character. Describe ONLY what must stay identical in every new picture "
    "of her, in short exact words. Answer ONLY JSON: {\"face\": \"\", \"age\": \"\", \"hair\": \"\", \"bun\": \"\", "
    "\"saree\": \"colour + border/design\", \"blouse\": \"colour + design\", \"jewellery\": \"\", "
    "\"footwear\": \"barefoot|sandals|heels|shoes|unclear\", \"body\": \"build / proportions\", \"style\": \"\"}")


def master_reference(ref_path, vision_fn, out_dir, log=print):
    """build (once) or read the character's master: master.json next to master_reference.jpg"""
    import shutil
    os.makedirs(out_dir, exist_ok=True)
    mj = os.path.join(out_dir, "master.json")
    if os.path.exists(mj):
        try:
            with open(mj) as f:
                m = json.load(f)
            if m.get("description"):
                return m
        except Exception:
            pass
    mref = os.path.join(out_dir, "master_reference.jpg")
    if os.path.abspath(ref_path) != os.path.abspath(mref):
        shutil.copyfile(ref_path, mref)
    js = None
    if vision_fn is not None:
        try:
            js = vision_fn(MASTER_PROMPT, [mref])
        except Exception as e:
            log(f"    master reference: {str(e)[:100]}")
    if not isinstance(js, dict) or not js:
        return None
    m = {"reference": os.path.basename(mref), "description": {k: str(v)[:120] for k, v in js.items()},
         "footwear": _fw(js.get("footwear"))}
    with open(mj, "w") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
    return m


def master_words(m):
    """the master's description as identity-lock words for a pose prompt"""
    if not m:
        return ""
    d = m.get("description") or {}
    parts = [f"{k}: {d[k]}" for k in ("face", "age", "hair", "bun", "saree", "blouse", "jewellery", "body", "style")
             if d.get(k)]
    fw = m.get("footwear")
    if fw and fw != "unclear":
        parts.append(f"footwear: {fw} in EVERY picture" + (" (no sandals, no shoes, no heels)" if fw == "barefoot"
                                                           else " - exactly the same pair"))
    return "MASTER CHARACTER (must not change): " + "; ".join(parts) + "."


TURN_PHASES = (("t1_side_to_threequarter", "turning: from a side view toward the camera, three-quarter view"),
               ("t2_front", "turning: facing the camera, weight on both feet"),
               ("t3_threequarter_other_side", "turning: three-quarter view toward the other side"))


def regeneration_plan(shot, master, reasons):
    """what new pictures would be needed (NOT made - the owner approves Cloudflare credits first)"""
    return {"shot": shot, "status": "WAITING FOR THE OWNER'S APPROVAL - nothing generated",
            "why": reasons,
            "images_required": {"walk_cycle": len(PHASES), "turning_optional": len(TURN_PHASES),
                                "total_minimum": len(PHASES), "total_with_turning": len(PHASES) + len(TURN_PHASES)},
            "model": "Cloudflare FLUX.2 klein (free daily allocation), the master reference as the reference image",
            "identity_lock": master_words(master) or "(master description needs Gemini - not available here)",
            "walk_poses": [{"pose_number": k + 1, "phase": n, "prompt_words": w} for k, (n, w) in enumerate(PHASES)],
            "turn_poses": [{"phase": n, "prompt_words": w} for n, w in TURN_PHASES],
            "acceptance": "each new pose: Gemini Vision PASS on all 9 points + local checks; >= 6 of 8; foot-contact "
                          "gate max <= 20 px, p95 <= 10 px, mean <= 3 px; forward travel >= 0.35 body heights a cycle"}


# ======================================================================================================================
# STRICT CHARACTER-CONSISTENT POSE GENERATION (owner's master prompt, 7 Dec 2026 16:06: "the goal is not 8 pretty
# pictures - it is 8 realistic, continuous walking poses of the SAME woman")
#   0. Gemini writes the Character Identity Specification from the master reference (no Gemini = nothing generated)
#   1. the 8 poses are made ONE BY ONE as consecutive frames: reference images = the master + the first accepted pose
#      (scale / camera / style anchor) + the previous accepted pose (continuity); every prompt carries the full spec,
#      the absolute BAREFOOT rule and the frame-to-frame continuity words
#   2. Stage A: each pose is checked by Gemini on its own right after it is made (a failed pose is remade only within
#      the retry budget the owner approved - default 0)
#   3. Stage B: the production gate (Gemini again + local checks), the foot-contact / forward-travel gate, a real
#      render through the production renderer, measured, and Gemini looks at the rendered frames for identity drift
# ======================================================================================================================
SPEC_PROMPT = (
    "This is the MASTER REFERENCE of a story character, a woman. Write her Character Identity Specification: exact, "
    "short, factual words for what must never change. Answer ONLY JSON with these keys: face_shape, eyes (shape, "
    "size, spacing), nose_mouth, skin_tone, hair_colour, hairstyle, bun (exact shape and position), saree_colour, "
    "saree_design, saree_border_folds, blouse (colour, sleeve length, neckline), jewellery, body_proportions, "
    "leg_proportions, footwear (one of barefoot, sandals, heels, shoes, unclear), age, illustration_style, "
    "outline_thickness.")
SPEC_KEYS = ("face_shape", "eyes", "nose_mouth", "skin_tone", "hair_colour", "hairstyle", "bun", "saree_colour",
             "saree_design", "saree_border_folds", "blouse", "jewellery", "body_proportions", "leg_proportions",
             "age", "illustration_style", "outline_thickness")
BAREFOOT_WORDS = ("ABSOLUTE RULE: she is completely BAREFOOT - bare left foot and bare right foot, natural toes "
                  "visible where the pose allows, natural foot anatomy. NO footwear of any kind: no sandals, no "
                  "slippers, no chappals, no shoes, no heels, no socks, no straps, no soles, no footwear-like shadows.")
DRIFT_PROMPT = (
    "Picture 1 is the MASTER REFERENCE of a woman. Pictures 2 and on are frames of a rendered walking video of her. "
    "Judge strictly: is it the same woman in every frame (face, hair/bun, saree, blouse, body), is she barefoot in "
    "every frame, is anything distorted? Answer ONLY JSON: {\"same_woman_all_frames\": true, \"barefoot_all_frames\": "
    "true, \"distortion\": false, \"notes\": \"one sentence\"}")


def identity_spec(ref_path, vision_fn, log=print):
    """the Character Identity Specification from Gemini, or None (Gemini unavailable)"""
    if vision_fn is None:
        return None
    try:
        js = vision_fn(SPEC_PROMPT, [ref_path])
    except Exception as e:
        log(f"    identity spec: {str(e)[:100]}")
        return None
    if not isinstance(js, dict) or not any(js.get(k) for k in SPEC_KEYS):
        return None
    spec = {k: str(js.get(k) or "")[:160] for k in SPEC_KEYS}
    spec["footwear_seen_by_gemini"] = _fw(js.get("footwear"))
    return spec


def strict_pose_prompt(spec, k, footwear="barefoot"):
    name, words = PHASES[k]
    ident = "; ".join(f"{k_.replace('_', ' ')}: {v}" for k_, v in spec.items() if k_ in SPEC_KEYS and v)
    refs = ("Image 0 is the MASTER REFERENCE: who she is. " +
            ("Image 1 is frame 1 of this same walk and image 2 is the frame just before this one: keep EXACTLY their "
             "scale, camera angle, distance, lighting, canvas framing, outline thickness and colours; only her legs, "
             "arms and weight move on to the next frame. " if k > 0 else ""))
    fw = BAREFOOT_WORDS if footwear == "barefoot" else f"Footwear: exactly the reference's {footwear}, same pair."
    return (refs + f"Draw frame {k + 1} of 8 of ONE continuous walking cycle of the SAME woman (not a new character, "
            f"not a variation): side view, walking to the right, {words}. Never redesign, beautify, modernise or age "
            f"her; same body and leg proportions; her whole body from the top of the head to the toes inside the "
            f"picture, feet on one flat ground line, plain even grey studio background, one person only, no text. "
            f"CHARACTER IDENTITY SPECIFICATION (unchanged): {ident}. {fw}")[:1990]


def generate_strict(ref_path, out_dir, cf_fn, vision_fn, retries=0, seed=5150, log=print):
    """the 8 consecutive poses, each checked by Gemini right after it is made. cf_fn(prompt, [refs], seed) -> bytes.
    Returns (paths in pose order or None, report). Pose files keep the project names (00_1_left_planted.png ...)."""
    from io import BytesIO
    from PIL import Image
    os.makedirs(out_dir, exist_ok=True)
    rep = {"cloudflare_images_requested": 0, "retries_allowed": retries, "retries_used": 0, "poses": []}
    spec = identity_spec(ref_path, vision_fn, log=log)
    if spec is None:
        rep["status"] = "REJECTED — GEMINI UNAVAILABLE"
        rep["note"] = "Gemini could not write the identity specification - no picture was generated"
        return None, rep, None
    with open(os.path.join(out_dir, "character_identity_spec.json"), "w") as f:
        json.dump({"master_reference": os.path.basename(ref_path), "footwear_rule": "barefoot (owner)", **spec}, f,
                  indent=1, ensure_ascii=False)
    paths, first, prev = [], None, None
    budget = int(retries)
    for k, (name, _) in enumerate(PHASES):
        p = os.path.join(out_dir, f"{k:02d}_{name}.png")
        tries = 0
        while True:
            refs = [ref_path] + ([first] if first else []) + ([prev] if prev and prev != first else [])
            try:
                data = cf_fn(strict_pose_prompt(spec, k), refs, seed + 37 * k + 1000 * tries)
                rep["cloudflare_images_requested"] += 1
            except Exception as e:
                rep["status"] = "STOPPED — Cloudflare refused"
                rep["error"] = str(e)[:200]
                log(f"    pose {k + 1}: Cloudflare refused ({str(e)[:120]}) - stopped")
                return None, rep, spec
            Image.open(BytesIO(data)).convert("RGB").save(p)
            g, status, _ = gemini_verify(ref_path, [p], vision_fn, log=log)
            r = g[0]
            fwp = (r.get("answer") or {}).get("footwear_pose")
            if r["status"] == "completed" and fwp != "barefoot":
                r["passed"] = False
                r["reasons"].append(f"not clearly barefoot ({fwp})")
            r.update({"pose_number": k + 1, "index": k, "file": os.path.basename(p), "attempt": tries + 1})
            rep["poses"].append(r)
            log(f"    pose {k + 1} try {tries + 1}: {'PASS' if r['passed'] else 'FAIL'} {'; '.join(r['reasons'])[:200]}")
            if r["status"] != "completed":
                rep["status"] = "REJECTED — GEMINI UNAVAILABLE"
                return None, rep, spec
            if r["passed"] or budget <= 0:
                break
            budget -= 1
            rep["retries_used"] += 1
            tries += 1
        if r["passed"]:
            if first is None:
                first = p
            prev = p
        paths.append(p)
    return paths, rep, spec
