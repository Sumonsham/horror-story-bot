import unittest

import numpy as np

from puppet_builder import _arm, _runs


class ArmCutoutDirectionTests(unittest.TestCase):
    def _synthetic_a_pose(self):
        mask = np.zeros((120, 120), dtype=bool)
        mask[10:105, 50:71] = True       # torso
        mask[45:66, 30:46] = True        # left / far arm, separated by a narrow gap
        mask[45:66, 75:91] = True        # right / near arm, separated by a narrow gap
        rows = [_runs(mask[y]) for y in range(mask.shape[0])]
        gray = np.full(mask.shape, 150, dtype=np.uint8)
        return mask, gray, rows

    def test_left_arm_pivot_is_outside_left_torso_edge(self):
        mask, gray, rows = self._synthetic_a_pose()
        arm, error = _arm(mask, gray, rows, "far", 60, 30, 10, 104, 95)
        self.assertIsNone(error)
        self.assertIsNotNone(arm)
        self.assertLess(arm["J"][0], 50, "left shoulder pivot must sit on the left arm side, not inside the torso")

    def test_right_arm_pivot_is_outside_right_torso_edge(self):
        mask, gray, rows = self._synthetic_a_pose()
        arm, error = _arm(mask, gray, rows, "near", 60, 30, 10, 104, 95)
        self.assertIsNone(error)
        self.assertIsNotNone(arm)
        self.assertGreater(arm["J"][0], 70, "right shoulder pivot must sit on the right arm side, not inside the torso")


if __name__ == "__main__":
    unittest.main()
