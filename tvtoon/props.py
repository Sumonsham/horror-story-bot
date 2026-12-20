"""THE PROP MASTER (owner, 30 Nov 2026). The story's important objects, drawn as our own vectors and put where they
belong: in the hand of the person the line is about, or on the ground in the middle of the place when nobody holds
it. Each draw function draws the object with its handle / grip at (0, 0), hanging DOWN (+y), `s` = the size (about
one head). find(text) -> the prop ids a line names (Bengali or English words)."""
import math
import re

import cairo

WORDS = [   # (prop id, words in the story)
    ("lantern", ["হারিকেন", "লণ্ঠন", "লন্ঠন", "lantern", "hurricane lamp"]),
    ("diya", ["প্রদীপ", "দীপ", "diya", "oil lamp", "lamp"]),
    ("candle", ["মোমবাতি", "candle"]),
    ("torch", ["টর্চ", "torch", "flashlight"]),
    ("letter", ["চিঠি", "letter", "খাম", "envelope"]),
    ("key", ["চাবি", "key"]),
    ("book", ["বই", "খাতা", "ডায়েরি", "পুঁথি", "book", "diary", "notebook"]),
    ("umbrella", ["ছাতা", "umbrella"]),
    ("stick", ["লাঠি", "stick", "walking stick", "cane"]),
    ("bell", ["ঘণ্টা", "bell"]),
    ("box", ["বাক্স", "সিন্দুক", "পেটি", "box", "chest", "trunk"]),
    ("bag", ["ব্যাগ", "ঝোলা", "থলি", "bag", "sack"]),
    ("phone", ["মোবাইল", "ফোন", "mobile", "phone"]),
    ("mirror", ["আয়না", "mirror"]),
    ("pot", ["কলসি", "ঘড়া", "হাঁড়ি", "pot", "pitcher"]),
    ("basket", ["ঝুড়ি", "basket"]),
    ("flute", ["বাঁশি", "flute"]),
    ("conch", ["শাঁখ", "conch"]),
    ("garland", ["মালা", "garland"]),
    ("doll", ["পুতুল", "doll"]),
]
HELD = {"lantern", "diya", "candle", "torch", "letter", "key", "book", "umbrella", "stick", "bell", "bag", "phone",
        "mirror", "flute", "conch", "garland", "doll", "basket"}


def find(text):
    t = str(text or "").lower()
    out = []
    for pid, ws in WORDS:
        for w in ws:
            if (re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t) if w.isascii() else w in t):
                out.append(pid)
                break
    return out


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _fill(ctx, col, line="#2a1d14", lw=0.035):
    ctx.set_source_rgb(*_rgb(col))
    ctx.fill_preserve()
    ctx.set_source_rgb(*_rgb(line))
    ctx.set_line_width(lw)
    ctx.stroke()


def _glow(ctx, x, y, r, col, a=0.55):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    c = _rgb(col)
    g.add_color_stop_rgba(0, *c, a)
    g.add_color_stop_rgba(1, *c, 0.0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()


def draw(ctx, pid, s, t=0.0, night=True):
    """draw prop `pid` at the origin (grip at 0,0, hanging down); s = size in drawing units"""
    try:                                                   # (20 Dec 2026) a thing the story named: its own drawing
        from tvtoon import objectart as _OA
        if pid in _OA.SURF:
            return _OA.draw_held(ctx, pid, s)
    except Exception:
        pass
    ctx.save()
    ctx.scale(s, s)
    flick = 0.85 + 0.15 * math.sin(t * 17.0) * math.sin(t * 5.3)
    if pid == "lantern":
        ctx.arc(0, 0.12, 0.12, math.pi, 0); _fill(ctx, "#6b6b6b")                          # the handle ring
        ctx.rectangle(-0.22, 0.22, 0.44, 0.08); _fill(ctx, "#8a6a2a")
        ctx.save(); ctx.scale(1, 1.25); ctx.arc(0, 0.42, 0.2, 0, 2 * math.pi); ctx.restore()
        _fill(ctx, "#fff1b0" if night else "#e8e1c0")
        if night:
            _glow(ctx, 0, 0.52, 0.9 * flick, "#ffcf6a", 0.45)
        ctx.rectangle(-0.25, 0.74, 0.5, 0.1); _fill(ctx, "#8a6a2a")
    elif pid in ("diya", "candle"):
        if pid == "diya":
            ctx.move_to(-0.3, 0.08); ctx.curve_to(-0.2, 0.32, 0.2, 0.32, 0.3, 0.08); ctx.close_path(); _fill(ctx, "#b0582a")
            fx, fy = 0.18, 0.02
        else:
            ctx.rectangle(-0.07, 0.0, 0.14, 0.5); _fill(ctx, "#f3ead8")
            fx, fy = 0.0, -0.02
        ctx.move_to(fx, fy - 0.2); ctx.curve_to(fx + 0.08, fy - 0.05, fx + 0.05, fy, fx, fy)
        ctx.curve_to(fx - 0.05, fy, fx - 0.08, fy - 0.05, fx, fy - 0.2); _fill(ctx, "#ffb836", "#e07b10", 0.02)
        _glow(ctx, fx, fy - 0.08, 0.6 * flick, "#ffcf6a", 0.4 if night else 0.15)
    elif pid == "torch":
        ctx.rectangle(-0.06, 0.0, 0.12, 0.42); _fill(ctx, "#3a3a44")
        ctx.rectangle(-0.09, 0.42, 0.18, 0.1); _fill(ctx, "#cfcfcf")
        if night:
            ctx.move_to(-0.08, 0.52); ctx.line_to(-0.6, 1.8); ctx.line_to(0.6, 1.8); ctx.line_to(0.08, 0.52); ctx.close_path()
            g = cairo.LinearGradient(0, 0.52, 0, 1.8)
            g.add_color_stop_rgba(0, 1, 0.96, 0.8, 0.45); g.add_color_stop_rgba(1, 1, 0.96, 0.8, 0.0)
            ctx.set_source(g); ctx.fill()
    elif pid == "letter":
        ctx.rectangle(-0.24, 0.02, 0.48, 0.32); _fill(ctx, "#f2e6c8")
        ctx.move_to(-0.24, 0.02); ctx.line_to(0, 0.2); ctx.line_to(0.24, 0.02); ctx.set_line_width(0.025); ctx.stroke()
    elif pid == "key":
        ctx.arc(0, 0.1, 0.09, 0, 2 * math.pi); _fill(ctx, "#c9a23a")
        ctx.rectangle(-0.025, 0.18, 0.05, 0.36); _fill(ctx, "#c9a23a")
        ctx.rectangle(0.0, 0.42, 0.1, 0.04); _fill(ctx, "#c9a23a"); ctx.rectangle(0.0, 0.5, 0.08, 0.04); _fill(ctx, "#c9a23a")
    elif pid == "book":
        ctx.rectangle(-0.22, 0.0, 0.44, 0.32); _fill(ctx, "#7a2f2a")
        ctx.rectangle(-0.18, 0.04, 0.36, 0.24); ctx.set_source_rgba(1, 1, 1, 0.12); ctx.fill()
    elif pid == "umbrella":
        ctx.rectangle(-0.02, -0.9, 0.04, 1.0); _fill(ctx, "#2a2a2a")
        ctx.arc(0, -0.9, 0.6, math.pi, 0); ctx.close_path(); _fill(ctx, "#22252e")
        ctx.arc(0.06, 0.1, 0.06, 0, math.pi); ctx.set_line_width(0.03); ctx.stroke()
    elif pid == "stick":
        ctx.move_to(0, -0.3); ctx.line_to(0.05, 1.5); ctx.set_source_rgb(*_rgb("#6b4a2a")); ctx.set_line_width(0.06); ctx.stroke()
    elif pid == "bell":
        ctx.rectangle(-0.03, 0.0, 0.06, 0.12); _fill(ctx, "#6b4a2a")
        ctx.move_to(-0.18, 0.42); ctx.curve_to(-0.16, 0.12, 0.16, 0.12, 0.18, 0.42); ctx.close_path(); _fill(ctx, "#d1a83c")
    elif pid == "bag":
        ctx.arc(0, 0.12, 0.12, math.pi, 0); ctx.set_line_width(0.03); ctx.set_source_rgb(*_rgb("#3a2a1a")); ctx.stroke()
        ctx.rectangle(-0.22, 0.12, 0.44, 0.38); _fill(ctx, "#8a6a4a")
    elif pid == "phone":
        ctx.rectangle(-0.08, 0.0, 0.16, 0.3); _fill(ctx, "#1d1d22")
        ctx.rectangle(-0.06, 0.03, 0.12, 0.23); ctx.set_source_rgba(0.6, 0.8, 1.0, 0.8 if night else 0.4); ctx.fill()
    elif pid == "mirror":
        ctx.rectangle(-0.03, 0.0, 0.06, 0.2); _fill(ctx, "#8a6a2a")
        ctx.save(); ctx.scale(1, 1.3); ctx.arc(0, 0.32, 0.16, 0, 2 * math.pi); ctx.restore(); _fill(ctx, "#cfe3ee", "#8a6a2a")
    elif pid == "pot":
        ctx.arc(0, 0.32, 0.3, 0, 2 * math.pi); _fill(ctx, "#b0582a")
        ctx.rectangle(-0.12, -0.02, 0.24, 0.08); _fill(ctx, "#b0582a")
    elif pid == "basket":
        ctx.arc(0, 0.1, 0.25, math.pi, 0); ctx.set_line_width(0.03); ctx.set_source_rgb(*_rgb("#6b4a2a")); ctx.stroke()
        ctx.move_to(-0.32, 0.1); ctx.line_to(0.32, 0.1); ctx.line_to(0.24, 0.42); ctx.line_to(-0.24, 0.42); ctx.close_path()
        _fill(ctx, "#c49a5a")
    elif pid == "flute":
        ctx.rectangle(-0.03, -0.3, 0.06, 0.9); _fill(ctx, "#c8a060")
    elif pid == "conch":
        ctx.save(); ctx.scale(1, 0.7); ctx.arc(0, 0.25, 0.22, 0, 2 * math.pi); ctx.restore(); _fill(ctx, "#f4ece0")
    elif pid == "garland":
        for k in range(9):
            a = math.pi * (0.1 + 0.8 * k / 8)
            ctx.arc(0.32 * math.cos(a), 0.12 + 0.45 * math.sin(a), 0.06, 0, 2 * math.pi)
            _fill(ctx, "#f08a1a" if k % 2 else "#ffd24a", "#a0521a", 0.015)
    elif pid == "doll":
        ctx.arc(0, 0.1, 0.09, 0, 2 * math.pi); _fill(ctx, "#f0c8a0")
        ctx.move_to(-0.12, 0.42); ctx.line_to(0, 0.18); ctx.line_to(0.12, 0.42); ctx.close_path(); _fill(ctx, "#c23a3a")
    elif pid == "box":
        ctx.rectangle(-0.4, 0.0, 0.8, 0.5); _fill(ctx, "#6b4a2a")
        ctx.rectangle(-0.4, 0.0, 0.8, 0.12); _fill(ctx, "#7a5a3a")
        ctx.rectangle(-0.05, 0.1, 0.1, 0.1); _fill(ctx, "#c9a23a")
    ctx.restore()
