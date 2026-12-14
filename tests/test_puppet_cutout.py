import unittest

import numpy as np

from puppet_builder import _retain_nearby_fragments


class CutoutFragmentTests(unittest.TestCase):
    def test_keeps_nearby_detached_finger_pixels(self):
        mask = np.zeros((100, 80), dtype=np.uint8)
        mask[15:80, 35:43] = 1
        mask[42:46, 46:49] = 1  # small palm/finger fragment, separated by a few pixels
        result = _retain_nearby_fragments(mask, max_gap=4, min_area=5)
        self.assertTrue(result[43, 47], "nearby hand pixels must not be chopped off")

    def test_discards_remote_prop_or_duplicate_person(self):
        mask = np.zeros((120, 100), dtype=np.uint8)
        mask[10:100, 45:53] = 1
        mask[20:40, 5:20] = 1  # unrelated remote object
        result = _retain_nearby_fragments(mask, max_gap=4, min_area=5)
        self.assertTrue(result[50, 48])
        self.assertFalse(result[30, 10], "remote objects must not enter the body cutout")

    def test_keeps_small_nearby_cuff_fragment(self):
        mask = np.zeros((100, 80), dtype=np.uint8)
        mask[20:75, 30:38] = 1
        mask[73:77, 39:43] = 1
        result = _retain_nearby_fragments(mask, max_gap=4, min_area=5)
        self.assertTrue(result[74, 41])


if __name__ == "__main__":
    unittest.main()
