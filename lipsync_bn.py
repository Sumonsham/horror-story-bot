"""BENGALI LIP-SYNC for the painted faces (7 Dec 2026, owner: "do not claim phoneme-level lip-sync if only jaw
opening is implemented").

Two methods, the better one that is available is used, and the report says which:
  1. "rhubarb+bengali" - Rhubarb Lip Sync (MIT, its language-independent PHONETIC recogniser) listens to the
     recording and gives mouth-shape cues A-H / X with their times; the Bengali text of the line then decides the
     vowel colour inside each open cue (আ open, ই/এ wide, উ/ও round) and the closures (প ফ ব ভ ম = lips shut).
  2. "bengali-text+energy" - (no Rhubarb) the line's Bengali syllables are spread over the parts of the line where
     the voice actually sounds (the voice envelope), each syllable gets its shape from its vowel, the opening follows
     the loudness, and the mouth closes in every pause.
Neither is a Bengali phoneme RECOGNISER (none exists free for CPU): method 1 is audio-timed phonetic shapes with
Bengali vowel colour, method 2 is text-timed. Silence (envelope < 0.06) always closes the mouth.

Shape -> (open 0..1, wide 0..1 (0.5 = rest), round 0..1).
"""
import json
import os
import shutil
import subprocess
import zipfile

import numpy as np

CACHE = os.path.join(os.path.expanduser("~"), ".cache", "sks_act", "rhubarb")
RHUBARB_URL = "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-Linux.zip"

SHAPES = {   # Rhubarb's own shapes
    "X": (0.0, 0.5, 0.0), "A": (0.0, 0.45, 0.0), "B": (0.22, 0.6, 0.0), "C": (0.5, 0.62, 0.0), "D": (0.9, 0.55, 0.0),
    "E": (0.45, 0.4, 0.5), "F": (0.25, 0.25, 1.0), "G": (0.12, 0.55, 0.0), "H": (0.38, 0.5, 0.0),
}
# Bengali vowels (signs and letters) -> shape
BN_VOWEL = {}
for ch in "আা":
    BN_VOWEL[ch] = (0.9, 0.55, 0.0)
for ch in "ইিঈী":
    BN_VOWEL[ch] = (0.35, 0.85, 0.0)
for ch in "উুঊূ":
    BN_VOWEL[ch] = (0.3, 0.2, 1.0)
for ch in "এে":
    BN_VOWEL[ch] = (0.5, 0.75, 0.0)
for ch in "ঐৈ":
    BN_VOWEL[ch] = (0.6, 0.7, 0.1)
for ch in "ওো":
    BN_VOWEL[ch] = (0.5, 0.3, 0.8)
for ch in "ঔৌ":
    BN_VOWEL[ch] = (0.6, 0.3, 0.7)
for ch in "ঋৃ":
    BN_VOWEL[ch] = (0.35, 0.6, 0.0)
BN_INHERENT = (0.55, 0.5, 0.3)          # the inherent 'অ' (Bengali ô, a little round)
BN_CLOSED = set("পফবভম")
BN_TEETH = set("চছজঝশষসযয়")
VIRAMA = "্"


def rhubarb_bin(fetch=True):
    for c in (os.environ.get("RHUBARB_BIN"), shutil.which("rhubarb"), os.path.join(CACHE, "rhubarb")):
        if c and os.path.exists(c):
            return c
    if not fetch or os.environ.get("MOCK") == "1" or os.environ.get("LIPSYNC_RHUBARB", "1") == "0":
        return None
    try:
        import requests
        os.makedirs(CACHE, exist_ok=True)
        r = requests.get(RHUBARB_URL, timeout=300)
        if not r.ok or len(r.content) < 10_000_000:
            return None
        zp = os.path.join(CACHE, "r.zip")
        with open(zp, "wb") as f:
            f.write(r.content)
        with zipfile.ZipFile(zp) as z:
            z.extractall(CACHE)
        os.remove(zp)
        for root, _d, files in os.walk(CACHE):
            if "rhubarb" in files:
                src = os.path.join(root, "rhubarb")
                os.chmod(src, 0o755)
                if root != CACHE:                       # keep its res/ folder beside the binary
                    for name in os.listdir(root):
                        dst = os.path.join(CACHE, name)
                        if not os.path.exists(dst):
                            shutil.move(os.path.join(root, name), dst)
                return os.path.join(CACHE, "rhubarb")
    except Exception:
        return None
    return None


def rhubarb_cues(wav):
    """[(t0, t1, shape)] for the whole recording, or None"""
    rb = rhubarb_bin()
    if not rb:
        return None
    out = wav + ".rhubarb.json"
    try:
        r = subprocess.run([rb, "-r", "phonetic", "-f", "json", "-q", wav, "-o", out], capture_output=True,
                           text=True, timeout=900)
        if r.returncode == 0 and os.path.exists(out):
            return [(float(c["start"]), float(c["end"]), c["value"]) for c in json.load(open(out))["mouthCues"]]
    except Exception:
        pass
    return None


def syllables(text):
    """Bengali text -> [shape params] per syllable (consonant clusters merged, closures kept)"""
    out = []
    t = str(text or "")
    i = 0
    while i < len(t):
        ch = t[i]
        if "ক" <= ch <= "হ" or ch in "ড়ঢ়য়":                 # a consonant
            j = i + 1
            while j + 1 < len(t) and t[j] == VIRAMA and ("ক" <= t[j + 1] <= "হ"):
                j += 2                                                    # a conjunct
            closed = ch in BN_CLOSED
            v = t[j] if j < len(t) else ""
            if closed:
                out.append((0.0, 0.45, 0.0))
            if v in BN_VOWEL:
                out.append(BN_VOWEL[v])
                j += 1
            elif v == VIRAMA:
                j += 1
            else:
                out.append(BN_INHERENT if not closed else (0.4, 0.5, 0.2))
            i = j
        elif ch in BN_VOWEL:
            out.append(BN_VOWEL[ch])
            i += 1
        elif ch in "অ":
            out.append(BN_INHERENT)
            i += 1
        else:
            i += 1
    return out


def _aligned(text, voiced):
    """(7 Dec 2026, long lines drifted) each WORD is placed in the voice's own sounding stretches (the pauses between
    stretches are where the words break), syllables spread inside their word's stretch -> per-frame syllable shapes"""
    import re
    words = [w for w in re.split(r"[\s,।!?;:\-—…\.]+", str(text or "")) if w]
    wsyl = [syllables(w) for w in words]
    wsyl = [x for x in wsyl if x]
    n = len(voiced)
    out = [None] * n
    if not wsyl or not voiced.any():
        return out
    runs, k = [], 0                                    # the sounding stretches (a gap of >= 4 frames splits)
    while k < n:
        if voiced[k]:
            a = k
            gap = 0
            while k < n and gap < 4:
                gap = 0 if voiced[k] else gap + 1
                k += 1
            runs.append((a, k - gap))
        else:
            k += 1
    tot_f = sum(b - a for a, b in runs)
    tot_s = sum(len(x) for x in wsyl)
    # words to stretches by share of syllables vs share of time
    wi = 0
    acc_s = 0
    acc_f = 0
    for (a, b) in runs:
        acc_f += b - a
        mine = []
        while wi < len(wsyl) and (acc_s + len(wsyl[wi])) / tot_s <= acc_f / tot_f + 0.5 * len(wsyl[wi]) / tot_s:
            mine += wsyl[wi]
            acc_s += len(wsyl[wi])
            wi += 1
        if not mine and wi < len(wsyl):
            mine = wsyl[wi]
            acc_s += len(wsyl[wi])
            wi += 1
        if (a, b) == runs[-1]:
            while wi < len(wsyl):
                mine += wsyl[wi]
                wi += 1
        for f in range(a, b):
            if mine:
                out[f] = mine[min(len(mine) - 1, int((f - a) * len(mine) / max(1, b - a)))]
    return out


def line_track(text, t0, t1, env, fps, cues=None):
    """per frame (open, wide, round) for one spoken line [t0, t1) - frames outside the voice are closed"""
    f0, f1 = int(t0 * fps), max(int(t0 * fps) + 1, int(t1 * fps))
    n = f1 - f0
    e = np.array([float(env[k]) if 0 <= k < len(env) else 0.0 for k in range(f0, f1)], np.float32)
    out = np.zeros((n, 3), np.float32)
    out[:, 1] = 0.5
    voiced = e >= 0.06
    syl = syllables(text)
    peak = max(0.25, float(np.percentile(e[voiced], 90))) if voiced.any() else 1.0
    al = _aligned(text, voiced)
    if cues:
        for k in range(n):
            t = (f0 + k) / fps
            sh = next((s for a, b, s in cues if a <= t < b), "X")
            o, w, r = SHAPES.get(sh, SHAPES["X"])
            if sh in ("C", "D", "E", "F", "H", "B") and syl and voiced[k] and al[k] is not None:
                # the Bengali vowel colour at this point of the line (words placed in the voice's own stretches)
                vo, vw, vr = al[k]
                if vo > 0.05:
                    w, r = 0.5 * w + 0.5 * vw, 0.5 * r + 0.5 * vr
            # (7 Dec 2026) the opening also follows the loudness of the voice at that moment (a louder syllable
            # opens wider), and every shape is a little bigger than Rhubarb's cartoon table - painted faces need it
            loud = float(np.clip(e[k] / peak, 0.0, 1.0))
            oo = min(1.0, 1.3 * (0.55 * o + 0.45 * o * loud + (0.12 * loud if sh not in ("A", "X") else 0.0)))
            out[k] = (oo if voiced[k] else 0.0, w, r)
        # smooth one frame each side (no jumps), closures and silence kept
        sm = out.copy()
        for k in range(1, n - 1):
            if out[k, 0] > 0 and out[k - 1, 0] > 0 and out[k + 1, 0] > 0:
                sm[k, 0] = 0.25 * out[k - 1, 0] + 0.5 * out[k, 0] + 0.25 * out[k + 1, 0]
        return sm, "rhubarb+bengali"
    if not syl or not voiced.any():
        return out, "bengali-text+energy"
    idx = np.cumsum(voiced) - 1
    pos = np.clip((idx * len(syl)) // max(1, int(voiced.sum())), 0, len(syl) - 1)
    for k in range(n):
        if not voiced[k]:
            continue
        o, w, r = al[k] if al[k] is not None else syl[int(pos[k])]
        loud = float(np.clip(e[k] / peak, 0.25, 1.0))
        out[k] = (o * loud, w, r)
    # smooth (mouths do not jump frame to frame) but keep closures
    sm = out.copy()
    for k in range(1, n - 1):
        if out[k, 0] > 0:
            sm[k] = 0.25 * out[k - 1] + 0.5 * out[k] + 0.25 * out[k + 1]
    return sm, "bengali-text+energy"


def scene_track(wav, talk, env, fps):
    """{frame: (open, wide, round)} for the DIALOGUE lines of a scene (narration never moves a mouth) + method"""
    dlg = [tl for tl in (talk or []) if len(tl) > 4 and not tl[2]]
    if not dlg:
        return {}, "none (no dialogue)"
    cues = rhubarb_cues(wav) if os.environ.get("LIPSYNC_RHUBARB", "1") != "0" else None
    track, method = {}, "bengali-text+energy"
    for tl in dlg:
        arr, method = line_track(tl[4], tl[0], tl[1], env, fps, cues)
        f0 = int(tl[0] * fps)
        for k, v in enumerate(arr):
            track[f0 + k] = tuple(float(x) for x in v)
    return track, method
