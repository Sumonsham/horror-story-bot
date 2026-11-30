"""THE COMPOSER (owner, 30 Nov 2026: "the crew must do the whole job"). Our OWN music, made note by note from Indian
raga scales - no recording of anyone else, so no copyright question at all.

  motif(name, sr, mood)  a recurring character's own short tune (6-8 notes, 2-4 s): the same notes every time for the
                         same name, the raga by the mood (horror: Marwa / Todi, sad: Bhairavi, warm: Yaman / Bhupali);
                         the instrument by the bot (horror: a dark bowed drone + bansuri, cartoon: santoor-like pluck)
  tune(name, sr, sec)    a soft 8-10 s tune under the cartoon's Friday rhyme (the lyricist's words over our music)
Sounds are synthesised (additive harmonics, breath noise, plucked decay) and returned as float arrays (peak ~0.35).
The bots' sound departments use them through the sound names 'motif:<name>' and 'tune:<name>'. COMPOSER=0 = off."""
import hashlib
import math

import numpy as np

SA = 196.0                                  # Sa = G3 (a comfortable storyteller's pitch)
RAGAS = {   # semitones above Sa (one octave), the notes a melody may use
    "marwa": [0, 1, 4, 6, 9, 11],           # dusk, unease - Komal Re, Tivra Ma
    "todi": [0, 1, 3, 6, 7, 8, 11],         # dread, longing
    "bhairavi": [0, 1, 3, 5, 7, 8, 10],     # sorrow, tenderness
    "yaman": [0, 2, 4, 6, 7, 9, 11],        # calm, warm evening
    "bhupali": [0, 2, 4, 7, 9],             # bright, happy (pentatonic)
}
MOOD_RAGA = {"horror": "marwa", "creepy": "marwa", "scary": "todi", "tense": "todi", "sad": "bhairavi",
             "happy": "bhupali", "funny": "bhupali", "warm": "yaman", "calm": "yaman"}


def _seed(name):
    return int(hashlib.md5(str(name).lower().encode("utf-8")).hexdigest()[:8], 16)


def _note(freq, dur, sr, inst, rnd):
    n = int(sr * dur)
    t = np.arange(n) / sr
    if inst == "pluck":                       # santoor-like: bright partials, fast decay, a little shimmer
        env = np.exp(-t * 5.5)
        w = sum((0.6 / k) * np.sin(2 * math.pi * freq * k * t + rnd.uniform(0, 6)) for k in (1, 2, 3, 4, 6))
        w += 0.15 * np.sin(2 * math.pi * freq * 1.003 * t)
    elif inst == "flute":                     # bansuri: soft fundamental, breath noise, slow vibrato
        vib = 1 + 0.006 * np.sin(2 * math.pi * 5.2 * t)
        env = np.minimum(1, t / 0.08) * np.minimum(1, (dur - t) / 0.15).clip(0, 1)
        ph = 2 * math.pi * np.cumsum(freq * vib) / sr
        w = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * rnd.standard_normal(n)
    else:                                     # a dark bowed drone (sarangi / cello-like)
        vib = 1 + 0.004 * np.sin(2 * math.pi * 4.4 * t)
        env = np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.3).clip(0, 1)
        ph = 2 * math.pi * np.cumsum(freq * vib) / sr
        w = sum((0.7 / k) * np.sin(k * ph) for k in range(1, 7))
    return (w * env).astype("float64")


def _melody(name, mood, n_notes, sr, inst, base_dur):
    rnd = np.random.default_rng(_seed(name))
    raga = RAGAS[MOOD_RAGA.get(str(mood or "").lower(), "marwa")]
    deg = int(rnd.integers(0, len(raga)))
    out = []
    for k in range(n_notes):
        step = int(rnd.choice([-2, -1, -1, 1, 1, 2, 0]))
        deg = max(0, min(len(raga) * 2 - 1, deg + step))
        semi = raga[deg % len(raga)] + 12 * (deg // len(raga))
        dur = base_dur * (2.0 if k == n_notes - 1 else float(rnd.choice([1.0, 1.0, 1.5, 0.5])))
        out.append(_note(SA * 2 ** (semi / 12.0), dur, sr, inst, rnd))
    a = np.concatenate(out)
    tail = int(sr * 0.6)                       # a little room after the last note
    a = np.concatenate([a, np.zeros(tail)])
    rev = np.zeros_like(a)                     # a simple hall: a few soft echoes
    for d, g in ((0.11, 0.35), (0.23, 0.22), (0.37, 0.12)):
        s = int(sr * d)
        rev[s:] += a[:-s] * g
    a = a + rev
    return a / (np.abs(a).max() + 1e-9) * 0.35


def motif(name, sr, mood="horror", kind="horror"):
    """the character's own tune (always the same for the same name and kind)"""
    inst = "pluck" if kind == "cartoon" else ("flute" if _seed(name) % 2 else "bowed")
    return _melody(name, mood, 6 + _seed(name) % 3, sr, inst, 0.32 if kind == "cartoon" else 0.42)


def tune(name, sr, sec=9.0, mood="happy"):
    """a soft tune under a spoken rhyme (cartoon)"""
    a = _melody(str(name) + ":rhyme", mood, 16, sr, "pluck", 0.42)
    n = int(sr * sec)
    if len(a) < n:
        a = np.tile(a, int(math.ceil(n / len(a))))
    a = a[:n]
    f = int(sr * 0.8)
    a[-f:] *= np.linspace(1, 0, f)
    return a * 0.6


def from_name(sound_name, sr, kind="horror"):
    """'motif:<name>[|mood]' / 'tune:<name>' -> array, or None for any other sound name"""
    import os
    s = str(sound_name or "")
    if os.environ.get("COMPOSER") == "0" or not (s.startswith("motif:") or s.startswith("tune:")):
        return None
    what, rest = s.split(":", 1)
    name, _sep, mood = rest.partition("|")
    if what == "motif":
        return motif(name, sr, mood or ("happy" if kind == "cartoon" else "horror"), kind)
    return tune(name, sr, mood=mood or "happy")
