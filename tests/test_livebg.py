"""The living painting (owner, 5 Dec 2026): leaves sway, water ripples, the story's words set the wind."""
import cairo
import cv2
import numpy as np

from tvtoon import livebg as LB


def _painting():
    img = np.zeros((576, 1344, 3), np.uint8)
    img[:] = (160, 205, 235)                                       # sky (RGB)
    cv2.rectangle(img, (0, 330), (1344, 576), (200, 150, 90), -1)  # ground
    cv2.rectangle(img, (300, 200), (324, 340), (110, 70, 40), -1)  # trunk
    cv2.circle(img, (312, 180), 85, (60, 150, 60), -1)             # leaves
    cv2.ellipse(img, (800, 470), (230, 55), 0, 0, 360, (60, 140, 200), -1)   # pond
    return img


def _frame(img, masks, t):
    h, w = img.shape[:2]
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    arr = np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    arr[:, :w, 0], arr[:, :w, 1], arr[:, :w, 2] = img[..., 2], img[..., 1], img[..., 0]
    surf.mark_dirty()
    LB.apply(surf, w, h, cairo.Matrix(), 0, 0, masks, t, 1.0, 1.0)
    surf.flush()
    return np.ndarray((h, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :w, :3].copy()


def test_leaves_and_water_move_the_rest_stays():
    img = _painting()
    m = LB.build(img, 0.8)
    assert m["leaf"] and m["water"] and m["cover"]["water"] < 0.08       # the sky is not water
    a, b = _frame(img, m, 0.0), _frame(img, m, 0.5)
    d = cv2.absdiff(a, b).sum(axis=2) > 20
    assert d[100:265, 230:400].sum() > 200                             # the tree's crown moves
    assert d[420:520, 600:1000].sum() > 200                            # the pond moves
    assert d[0:60, 600:900].sum() == 0 and d[540:576, 0:200].sum() == 0  # the sky and the plain ground do not
    assert d[300:340, 304:320].sum() < 20                               # the trunk stays


def test_wind_from_the_story_words():
    assert LB.wind_from_words("হঠাৎ ঝড় উঠল") > 1.2
    assert LB.wind_from_words("ঠান্ডা হাওয়া দিচ্ছে") < 1.2
    assert LB.wind_from_words("নিস্তব্ধ রাত") < 0.3
    assert LB.wind_from_words("রান্নাঘর") is None
