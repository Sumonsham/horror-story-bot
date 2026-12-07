"""Strict character-consistent walking pose generation + two-stage approval (owner's master prompt, 7 Dec 2026).

The goal is not 8 pretty pictures - it is 8 realistic, CONTINUOUS walking poses of the SAME woman.

  run(out_dir, painting, cf_fn, vision_fn, cutout, retries=0)
    0. master reference = the painted woman cut from her original picture; Gemini writes the identity spec
       (no Gemini -> REJECTED — GEMINI UNAVAILABLE, nothing generated)
    1. walkcycle.generate_strict: 8 consecutive poses, each checked by Gemini at once (barefoot only)
    2. Stage A: walkcycle.production_gate (Gemini again on every pose + local checks; >= 6 of 8; barefoot required)
    3. Stage B: walkcycle.best_continuous (every used pose passed Stage A; forward travel >= 0.35 body heights a cycle;
       planted foot max <= 20 / p95 <= 10 / mean <= 3 px), the pack rendered through the PRODUCTION renderer
       (cartoon25d.render_scene), measured on its own layers (slide, feet off the ground, frozen frames) and Gemini
       looks at frames of the rendered MP4 for identity drift
  Writes character_identity_spec.json, walking_pose_validation.json, walking_continuity_qa.json, walking_preview.mp4.
  Called only by the workflow mode walk_test with character=generate (the owner's approval; nothing is posted).
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

STATUSES = ("APPROVED FOR PRODUCTION", "REJECTED — IDENTITY FAILURE", "REJECTED — FOOTWEAR FAILURE",
            "REJECTED — WALKING CONTINUITY FAILURE", "REJECTED — FOOT CONTACT FAILURE", "REJECTED — GEMINI UNAVAILABLE")
TARGETS = {"mean": 3.0, "p95": 10.0, "max": 20.0, "off_ground": 3.0}


def _frames(video, n=4):
    import cv2
    cap = cv2.VideoCapture(video)
    tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    out = []
    for k in range(n):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(tot * (k + 1) / (n + 1)))
        ok, im = cap.read()
        if ok:
            p = video[:-4] + f"_frame{k + 1}.jpg"
            cv2.imwrite(p, im)
            out.append(p)
    return out


def run(out_dir, painting, cf_fn, vision_fn, cutout, retries=0, log=print):
    import cv2
    import cartoon25d as C
    import walkcycle as WC
    import walk_long_test as WLT
    os.makedirs(out_dir, exist_ok=True)
    poses_dir = os.path.join(out_dir, "poses")
    val = {"stage_a": None, "generation": None}
    cont = {}
    status = None

    def finish(st, extra=None):
        res = {"final_status": st, **(extra or {})}
        with open(os.path.join(out_dir, "walking_pose_validation.json"), "w") as f:
            json.dump(val, f, indent=1, ensure_ascii=False)
        with open(os.path.join(out_dir, "walking_continuity_qa.json"), "w") as f:
            json.dump(dict(cont, final_status=st), f, indent=1, ensure_ascii=False)
        with open(os.path.join(out_dir, "final_status.json"), "w") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
        log(f"walk generate: {st}")
        return res

    # 0. the master reference: the painted woman, cut out of her ORIGINAL picture (never changed)
    L = C.split_25d_layers(painting, 1280, 720, cutout_fn=cutout)
    bx0, by0, bx1, by1 = L["bbox"]
    ref = os.path.join(out_dir, "master_reference.jpg")
    cv2.imwrite(ref, np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8))

    # 1. generation, one pose at a time, Gemini checking each one
    paths, gen, spec = WC.generate_strict(ref, poses_dir, cf_fn, vision_fn, retries=retries, log=log)
    if spec:
        shutil.copyfile(os.path.join(poses_dir, "character_identity_spec.json"),
                        os.path.join(out_dir, "character_identity_spec.json"))
    val["generation"] = gen
    if paths is None:
        return finish(gen.get("status") or "REJECTED — GEMINI UNAVAILABLE",
                      {"cloudflare_images_requested": gen["cloudflare_images_requested"]})

    # 2. Stage A - every pose again, on its own, next to the master + the local checks; barefoot required
    common = WC.load_common(paths, int(by1 - by0), cutout)
    u8 = [dict(P, bgr=np.clip(P["bgr"], 0, 255).astype(np.uint8)) for P in common]
    sims, _ = WC.check_identity(np.clip(L["fg"][by0:by1, bx0:bx1], 0, 255).astype(np.uint8),
                                (L["fg_a"][by0:by1, bx0:bx1] * 255).astype(np.uint8), u8)
    keep, gate = WC.production_gate(ref, paths, common, vision_fn, sims, log=log, require_footwear="barefoot")
    val["stage_a"] = gate
    g = gate["identity_gate"]
    cf_used = gen["cloudflare_images_requested"]
    if g["verification_status"] == "unavailable":
        return finish("REJECTED — GEMINI UNAVAILABLE", {"cloudflare_images_requested": cf_used})
    if not keep:
        fw_fail = sum(1 for r in gate["poses"] if any("footwear" in x for x in r["reasons"]))
        other = sum(1 for r in gate["poses"] if r["reasons"] and not any("footwear" in x for x in r["reasons"]))
        st = "REJECTED — FOOTWEAR FAILURE" if fw_fail >= other else "REJECTED — IDENTITY FAILURE"
        return finish(st, {"cloudflare_images_requested": cf_used, "passed": g["passed"]})

    # 3. Stage B - continuity + foot contact on the poses that passed (only they may be used)
    ref_bgr, ref_a = L["fg"][by0:by1, bx0:bx1], L["fg_a"][by0:by1, bx0:bx1]
    lit = [WC.match_light(common[i], ref_bgr, ref_a) for i in keep]
    sel, bc = WC.best_continuous(lit, log=log)
    cont["continuity_gate"] = bc
    cont["poses_passed_stage_a"] = [k + 1 for k in keep]
    if sel is None:
        st = ("REJECTED — WALKING CONTINUITY FAILURE" if "forward" in bc.get("decision", "")
              else "REJECTED — FOOT CONTACT FAILURE")
        return finish(st, {"cloudflare_images_requested": cf_used})
    used = [keep[i] for i in sel]
    cont["used_pose_numbers"] = [k + 1 for k in used]
    c = WC.cfg()
    frames, rep = WC.build_cycle([lit[i] for i in sel], c, log=log)
    frames, facing = WC.orient(frames, rep, c["direction"])
    pack = os.path.join(out_dir, "pack.npz")
    WC.save_pack(pack, frames, {"facing": facing, "fpp": rep["frames_per_pose"], "feet_y": float(L["feet_y"]),
                                "cx": float(L["cx"]), "used_pose_numbers": cont["used_pose_numbers"]})
    WC._PACKS.pop(pack, None)
    P = WC.load_pack(pack)
    h = float(np.median([lit[i]["a"].shape[0] for i in sel]))
    cont["forward_displacement"] = {"px_per_cycle": round(abs(P["cycle_travel"]), 1), "body_height_px": round(h, 1),
                                    "fraction_of_height": round(abs(P["cycle_travel"]) / h, 3), "required": 0.35}

    # the PRODUCTION renderer: a 10 s walking line, then measured on the walker's own layers
    w = "সে ধীরে ধীরে হাঁটতে লাগল"
    lines = [(0.0, 10.0, w)]
    m = WLT.measure(P, lines, 10.0)
    cont["measured_walk_10s"] = m
    wav = os.path.join(out_dir, "_preview.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=10:c=pink:a=0.015",
                    "-ar", "44100", "-ac", "1", wav], check=True)
    C._LAYER_CACHE.clear()
    C._WALKERS.clear()
    prev = os.path.join(out_dir, "walking_preview.mp4")
    C.render_scene([(painting, 0.0)], wav, prev, 2, "creepy", talk=[(0.0, 10.0, True, "", w)],
                   meta={"place": "রাত", "ambience": ["night"], "actions": [w], "speakers": [""],
                         "walk_packs": {painting: pack}}, cutout_fn=cutout, log=lambda *a: None)
    os.remove(wav)
    shots = _frames(prev, 4)
    drift = None
    try:
        drift = vision_fn(WC.DRIFT_PROMPT, [ref] + shots) if vision_fn else None
    except Exception as e:
        log(f"    drift check: {str(e)[:100]}")
    cont["rendered_video_identity_check"] = drift if isinstance(drift, dict) else {"status": "no answer"}
    ok_contact = (m["planted_foot_slide_px_mean"] < TARGETS["mean"] and m["planted_foot_slide_px_p95"] < TARGETS["p95"]
                  and m["planted_foot_slide_px_max"] < TARGETS["max"]
                  and m["feet_off_ground_px_max"] < TARGETS["off_ground"])
    cont["targets"] = TARGETS
    if not isinstance(drift, dict):
        return finish("REJECTED — GEMINI UNAVAILABLE", {"cloudflare_images_requested": cf_used})
    if drift.get("barefoot_all_frames") is False:
        return finish("REJECTED — FOOTWEAR FAILURE", {"cloudflare_images_requested": cf_used})
    if drift.get("same_woman_all_frames") is False or drift.get("distortion") is True:
        return finish("REJECTED — IDENTITY FAILURE", {"cloudflare_images_requested": cf_used})
    if cont["forward_displacement"]["fraction_of_height"] < 0.35:
        return finish("REJECTED — WALKING CONTINUITY FAILURE", {"cloudflare_images_requested": cf_used})
    if not ok_contact or m["frozen_frames"] > 0:
        return finish("REJECTED — FOOT CONTACT FAILURE", {"cloudflare_images_requested": cf_used})
    return finish("APPROVED FOR PRODUCTION", {"cloudflare_images_requested": cf_used,
                                              "used_pose_numbers": cont["used_pose_numbers"]})
