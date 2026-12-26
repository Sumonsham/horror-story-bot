"""GETTING INTO A CAR (owner, 14 Dec 2026: "keu rastai jachhe toh se gari te uthche, gari jachhe").

When a line of the part says someone gets into a car / taxi ("গাড়িতে উঠল", "ট্যাক্সিতে চেপে বসল", "got into the car",
"गाड़ी में बैठ"), the scene gets a car (vehicles.py 'car', an Ambassador shape) that drives in and stops beside that
person a moment before the line, the person gets in (seen through the back window) and, a little later, the car
drives away out of the picture with the camera following it. "গাড়ি চলে গেল / ছেড়ে দিল / drove off" alone makes a
car that was standing there drive off. Only outdoors (a road, a street, a village path ...), never in the sky or a
room, and never when the part's people already ride a vehicle. TVTOON_CAR_RIDE=0 turns it off."""
import os
import re

# (owner, 15 Dec 2026) the same for a cycle-rickshaw, a toto or an auto: the kind is read from the words; an open
# vehicle comes with its own silent driver (a rickshaw-puller pedals it) and the passenger sits on its seat in view
KINDS = [("bullock_cart", r"গরুর গাড়ি|গরুর গাড়ী|গোরুর গাড়ি|গরুর গাড়ি|গরুরগাড়ি|bullock ?cart|ox ?cart|बैलगाड़ी|बैल गाड़ी"),
         ("rickshaw", r"রিকশা|রিক্সা|রিকশ|rickshaw|रिक्शा"), ("toto", r"টোটো|e-rickshaw|toto"),
         ("auto", r"অটো|auto-rickshaw|\bauto\b|ऑटो"), ("car", r"গাড়ি|গাড়ী|গাড়ি|ট্যাক্সি|ট্যাক্সি|অ্যাম্বাসেডর|জিপ|জীপ|কার|car|taxi|jeep|गाड़ी|कार|टैक्सी")]
VEH = r"(গাড়ি|গাড়ী|গাড়ি|ট্যাক্সি|ট্যাক্সি|অ্যাম্বাসেডর|জিপ|জীপ|কার|রিকশা|রিক্সা|টোটো|অটো)"
BOARD2 = re.compile(VEH + r"(তে|য়|র মধ্যে|র ভেতরে|র ভিতরে|য় চেপে)?\s*(উঠ|চেপে|চড়|বস|ঢুক)|"
                    r"got (in|into|on|onto) (the|a|his|her) (car|taxi|jeep|rickshaw|toto|auto)|"
                    r"(गाड़ी|कार|टैक्सी|रिक्शा|ऑटो) (में|पर) (बैठ|चढ़)", re.I)
DRIVE2 = re.compile(VEH + r"[^।.!?]{0,25}(চলে গেল|চলতে শুরু|ছেড়ে দিল|ছুটে চলল|ছুটল|স্টার্ট|মিলিয়ে গেল|এগিয়ে চলল)|"
                    r"(drove|rode|pedalled|pedaled) (off|away)|(car|rickshaw|toto|auto) (left|pulled away|sped off)", re.I)
DRIVERS = ("ramu_chowkidar", "haripada", "bhattacharya", "abhishek")


def kind_of(text):
    for k, rx in KINDS:
        if re.search(rx, text, re.I):
            return k
    return "car"


BOARD = re.compile(r"((গাড়ি|গাড়ী|গাড়ি|ট্যাক্সি|ট্যাক্সি|অ্যাম্বাসেডর|জিপ|জীপ|কার)(তে|র মধ্যে|র ভেতরে|র ভিতরে|য়)\s*"
                   r"(উঠ|চেপে|চড়|বস|ঢুক)|got (in|into) (the|a|his|her) (car|taxi|jeep)|climbed into (the|a) (car|taxi)|"
                   r"(गाड़ी|कार|टैक्सी) में (बैठ|चढ़))", re.I)
DRIVE_OFF = re.compile(r"((গাড়ি|গাড়ী|গাড়ি|ট্যাক্সি|ট্যাক্সি|জিপ|কার)[^।.!?]{0,25}(চলে গেল|চলতে শুরু|ছেড়ে দিল|ছুটে চলল|ছুটল|"
                       r"স্টার্ট|মিলিয়ে গেল)|drove (off|away)|car (left|pulled away|sped off)|(गाड़ी|कार) (चल पड़ी|चली गई))", re.I)
INDOOR = ("ghar", "zamindar_bari", "train_inside", "bus_inside", "tram_inside", "boat", "sky", "car_inside")
SCALE = 0.62          # scene.SCALE (world px per character unit)


def on():
    return os.environ.get("TVTOON_CAR_RIDE", "1") != "0"


def plan(spec, lines, subs, names, ids, who_in):
    """-> (vehicle dict or None, beats list) for one part"""
    if not on() or any(v.get("id") in ("ride", "car") for v in spec.get("vehicles") or []) \
            or spec.get("location") in INDOOR or spec.get("sky"):
        return None, []
    w_ = spec.get("world") or {}
    kind = str(w_.get("kind") or "").lower()
    if any(k in kind for k in ("room", "hall", "inside", "palki", "hold")):
        return None, []
    cast_x = {c["id"]: float(c.get("x", 1600)) for c in spec.get("cast", [])}
    board, off, vkind = None, None, "car"
    for k, ln in enumerate(lines):
        if k >= len(subs):
            break
        st, du = float(subs[k][0]), float(subs[k][1])
        text = " ".join(str(ln.get(x, "")) for x in ("text", "en", "action"))
        if board is None and (BOARD.search(text) or BOARD2.search(text)):
            vkind = kind_of(text)
            named = [a for a in who_in(text) if a in ids]
            sp = names.get(str(ln.get("speaker", "")).lower())
            a = named[0] if named else (sp if sp in ids else next(iter(cast_x), None))
            if a is not None:
                board = (a, st, du)
        if (DRIVE_OFF.search(text) or DRIVE2.search(text)) and off is None:
            off = (st, du)
            if board is None:
                vkind = kind_of(text)
    if board is None and off is None:
        return None, []
    beats = []
    from tvtoon import vehicles as VH
    probe = VH.Vehicle("car", vkind, 0.0, 0.12)
    vsc = SCALE * (1.0 - 0.22 * 0.12)
    seat_dx = probe.seat(1)[0] * vsc                         # the passenger's seat, from the vehicle's centre
    L = probe.length() * vsc
    if board:
        a, st, du = board
        ax = cast_x.get(a, 1600.0)
        stop = ax - seat_dx                                  # its passenger seat right where the person stands
        if st >= 3.2:                                        # it drives in and stops beside the person
            veh = {"id": "car", "kind": vkind, "x": round(stop - 2900 - L / 2), "z": 0.12}
            beats.append({"vehicle": "car", "drive_to": round(stop), "at": round(st - 3.0, 2), "sec": 2.6,
                          "background": True, "shot": {"type": "wide"}})
        else:                                                # already standing there
            veh = {"id": "car", "kind": vkind, "x": round(stop), "z": 0.12}
        _driver(spec, beats, vkind, set(cast_x))
        t_in = st + min(1.2, max(0.4, du * 0.3))
        beats.append({"who": a, "ride": "car", "seat": 1, "at": round(t_in, 2), "background": True, "car_board": True})
        t_go = max(t_in + 1.4, (off[0] + 0.3) if off and off[0] >= st else st + du * 0.6)
        beats.append({"vehicle": "car", "drive_to": round(stop + 5200 + L), "at": round(t_go, 2),
                      "sec": 4.5 if vkind in ("car", "auto", "toto") else 6.5,
                      "background": True, "shot": {"type": "wide", "who": next((c for c in cast_x if c != a), a)}})
        # (the camera stays on the place and watches it go out of the picture - it does not chase it off the
        # painting's edge)
        return veh, beats
    st, du = off                                             # only "the car drove off": it stands, then goes
    xs = sorted(cast_x.values()) or [1600.0]
    x0 = xs[-1] + 300 + L / 2
    _driver(spec, beats, vkind, set(cast_x))
    beats.append({"vehicle": "car", "drive_to": round(x0 + 5200 + L), "at": round(st + 0.4, 2), "sec": 4.5,
                  "background": True})
    return {"id": "car", "kind": vkind, "x": round(x0), "z": 0.3}, beats


def _driver(spec, beats, vkind, taken):
    """an open vehicle (rickshaw / toto / auto) gets a silent driver on its own seat from the first frame (a car's
    driver is drawn in its front window)"""
    if vkind == "car":
        return
    drv = next((d for d in DRIVERS if d not in taken), None)
    if drv is None:
        return
    spec["cast"] = list(spec.get("cast") or []) + [{"id": drv, "x": -4000, "z": 0.12, "name_bn": "চালক"}]
    beats.append({"who": drv, "ride": "car", "seat": 0, "at": 0.0, "background": True})


def tidy(beats, who, t_board):
    """the person who gets into the car does not also walk off into the distance (the 'leave' act) after boarding"""
    return [b for b in beats if not (b.get("who") == who and b.get("at", 0) >= t_board - 0.5 and
                                     (b.get("recede") or b.get("walk_to") is not None and b.get("from_story")))]
