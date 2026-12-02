"""tvtoon/flight.py (2 Dec 2026): the sky as a place, take-off / landing / flying words"""
from tvtoon import flight as FL
from tvtoon import story as STY
from tvtoon import paintbg as PB


def test_sky_is_a_place_but_a_courtyard_under_it_is_not():
    assert STY.place_of("Open sky high above the earth with fluffy white clouds") == "sky"
    assert STY.place_of("Ashram courtyard with swirling wind and darkened skies") != "sky"


def test_flight_words():
    assert FL.flight_cue("শূন্যে এক অসম্ভব লাফ দিয়ে হনুমান আকাশ ভেদ করে উঠলেন।") == "takeoff"
    assert FL.flight_cue("হনুমান আকাশ থেকে নিচে নেমে এসে গাছের ডালে পড়লেন।") == "land"
    assert FL.flight_cue("হনুমান বিদ্যুৎবেগে এগিয়ে চলেছেন।", sky=True) == "cruise"
    assert FL.flight_cue("গোপাল সিঁড়ি দিয়ে নেমে এল।") is None


def test_floor_guess_follows_the_painting():
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1344, 576), (120, 160, 210))
    d = ImageDraw.Draw(im)
    d.rectangle([0, int(576 * 0.82), 1344, 576], fill=(90, 140, 70))
    feet, top = PB.floor_guess(im)
    assert top and abs(top - 0.82) < 0.03 and feet > 0.82
