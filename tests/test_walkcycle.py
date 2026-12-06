import numpy as np

import walkcycle as WC


def _pose(leg_x):
    a = np.zeros((200, 80), np.float32)
    a[:130, 30:50] = 1.0                       # body
    a[130:, leg_x:leg_x + 8] = 1.0             # one leg
    a[130:, 36:44] = 1.0                       # the other
    return {"a": a, "bgr": np.zeros((200, 80, 3), np.float32), "stride": 20.0}


def test_frozen_legs_are_not_a_walk():
    r = WC.leg_check([_pose(20)] * 8)
    assert r["mean"] == 0.0 and "NOT a walk" in r["verdict"]


def test_moving_legs_are_seen():
    r = WC.leg_check([_pose(x) for x in (10, 20, 30, 40, 55, 40, 30, 20)])
    assert r["mean"] > 0.12 and r["verdict"] == "legs move"


def test_eight_phases_alternate_feet():
    names = [n for n, _ in WC.PHASES]
    assert len(names) == 8 and names[0].startswith("right") and names[4].startswith("left")
    assert "RIGHT foot forward" in WC.PHASES[0][1] and "LEFT foot forward" in WC.PHASES[4][1]
