"""depth25d (2 Dec 2026): the horror engine's depth, shadows, sound events and fear pulse - offline checks"""
import os
import wave

import numpy as np

os.environ.setdefault("DEPTH_DOWNLOAD", "0")
import depth25d as D  # noqa: E402


def test_fallback_depth_near_at_bottom():
    rgb = np.full((90, 160, 3), 120, np.uint8)
    d = D.depth_map(rgb)
    assert d.shape == (90, 160) and d[80].mean() > d[5].mean()


def test_parallax_moves_near_more_than_far():
    f = np.zeros((60, 100, 3), np.float32)
    f[:, 50] = 255.0
    dep = np.zeros((60, 100), np.float32)
    dep[30:] = 1.0                                   # the lower half is near
    out = D.parallax(f, dep, 10.0, 0.0, 0.0, 50, 30)
    far_x = int(np.argmax(out[5, :, 0]))
    near_x = int(np.argmax(out[50, :, 0]))
    assert near_x > 50 > far_x                       # near and far go opposite ways round the middle


def test_shadow_only_for_a_person_shape():
    fr = np.full((200, 300, 3), 200.0, np.float32)
    wide = np.zeros((200, 300), np.float32)
    wide[150:190, 40:260] = 1.0                      # a bed: wide and low -> no shadow
    assert np.allclose(D.shadows(fr.copy(), wide, 190, 1.0), fr)
    tall = np.zeros((200, 300), np.float32)
    tall[40:190, 130:170] = 1.0                      # a person: tall and narrow -> shadows
    assert D.shadows(fr.copy(), tall, 190, 1.0).mean() < fr.mean()


def test_impacts_finds_the_thump(tmp_path):
    sr = 16000
    a = np.random.default_rng(0).standard_normal(sr * 6) * 0.01
    t = np.arange(int(0.3 * sr)) / sr
    a[int(3.0 * sr): int(3.0 * sr) + len(t)] += 0.8 * np.sin(2 * np.pi * 50 * t) * np.exp(-t * 8)
    p = str(tmp_path / "a.wav")
    w = wave.open(p, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
    hits = D.impacts(p, 25)
    assert hits and abs(hits[0] - 3.0) < 0.3


def test_heartbeat_darkens_edges_not_centre():
    fr = np.full((90, 160, 3), 200.0, np.float32)
    out = D.heartbeat(fr, 1.0, 0.04)
    assert out[0, 0, 0] < out[45, 80, 0] and abs(out[45, 80, 0] - 200.0) < 1.0
