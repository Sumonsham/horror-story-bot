import unittest

import cv2
import numpy as np

from puppet_builder import _watershed_arm_partition


class WatershedArmRigTests(unittest.TestCase):
    def _scene(self, side):
        h, w = 160, 160
        rgba = np.zeros((h, w, 4), dtype=np.uint8)
        rgba[..., :3] = (45, 45, 45)
        # torso: continuous central body
        rgba[35:135, 68:92, :3] = (80, 130, 90)
        rgba[35:135, 68:92, 3] = 255
        # sleeve/arm has a contrasting outline and remains attached at the shoulder
        if side == "far":
            pts = np.array([[68, 47], [54, 47], [42, 65], [28, 90], [20, 100],
                            [30, 110], [43, 95], [57, 73], [68, 65]], np.int32)
            seed_box = (slice(82, 112), slice(18, 42))
        else:
            pts = np.array([[92, 47], [106, 47], [118, 65], [132, 90], [140, 100],
                            [130, 110], [117, 95], [103, 73], [92, 65]], np.int32)
            seed_box = (slice(82, 112), slice(118, 142))
        alpha = rgba[..., 3].copy()
        cv2.fillPoly(alpha, [pts], 255)
        rgba[..., 3] = alpha
        rgb = rgba[..., :3].copy()
        cv2.fillPoly(rgb, [pts], (150, 185, 220))
        # ink boundary between arm and torso
        cv2.line(rgb, tuple(pts[0]), tuple(pts[-1]), (15, 15, 15), 2)
        rgba[..., :3] = rgb
        mask = rgba[..., 3] > 127
        free = np.zeros((h, w), bool)
        free[seed_box] = mask[seed_box]
        # Mimic the real lower-arm seed: include the full free arm/hand below the torso gap.
        yy, xx = np.indices((h, w))
        side_region = (xx < 68) if side == "far" else (xx > 92)
        free |= mask & side_region & (yy >= 75)
        return rgba, mask, free

    def test_left_arm_stays_outside_torso_and_reaches_shoulder(self):
        rgba, mask, seed = self._scene("far")
        out, err = _watershed_arm_partition(rgba, mask, seed, "far", 80, 45, 75, 100)
        self.assertIsNone(err)
        self.assertGreater((out & seed).sum() / max(1, seed.sum()), 0.95, "left forearm/hand seed must be retained")
        self.assertFalse(out[90, 80], "torso core must not be swallowed by the left arm")
        self.assertTrue(out[52, 61], "left upper arm must connect to the shoulder")

    def test_right_arm_stays_outside_torso_and_reaches_shoulder(self):
        rgba, mask, seed = self._scene("near")
        out, err = _watershed_arm_partition(rgba, mask, seed, "near", 80, 45, 75, 100)
        self.assertIsNone(err)
        self.assertGreater((out & seed).sum() / max(1, seed.sum()), 0.95, "right forearm/hand seed must be retained")
        self.assertFalse(out[90, 80], "torso core must not be swallowed by the right arm")
        self.assertTrue(out[52, 99], "right upper arm must connect to the shoulder")


if __name__ == "__main__":
    unittest.main()
