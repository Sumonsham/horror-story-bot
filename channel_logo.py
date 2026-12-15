"""The channel's own round logo in the top-right corner of every film (owner, 15 Dec 2026: "duto logo dichhi. Sei
duto jeno video er right corner e channel logo hisabe bose choto kore" - horror: 'Daily Horror Story', cartoon:
'লিটল লুমি স্টোরিজ'). Same file in both repos; each repo keeps its own assets/channel_logo.png (the owner's picture,
cut round, transparent corners). Small (about 7 % of the picture's height), a little see-through, never on top of
the subtitles; the 'Like - Share' pill moves left of it. CHANNEL_LOGO=0 turns it off; CHANNEL_LOGO_SIZE = the share of
the height (default 0.07; owner 15 Dec 08:09 "logo aro choto hobe"), CHANNEL_LOGO_ALPHA (default 0.9)."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "channel_logo.png")


def on():
    return os.environ.get("CHANNEL_LOGO", "1") != "0" and os.path.exists(SRC)


def size_for(height):
    try:
        k = float(os.environ.get("CHANNEL_LOGO_SIZE") or 0.07)
    except ValueError:
        k = 0.07
    return max(36, int(round(height * max(0.04, min(0.2, k)))) // 2 * 2)


def margin(height):
    return max(12, int(height * 0.028))


def make(work, height, name=None):
    """-> the logo PNG sized for a film `height` px tall, in `work` (None when off / missing)"""
    if not on():
        return None
    from PIL import Image
    s = size_for(height)
    out = os.path.join(work, name or f"channel_logo_{s}.png")
    if not os.path.exists(out):
        im = Image.open(SRC).convert("RGBA").resize((s, s), Image.LANCZOS)
        try:
            a = float(os.environ.get("CHANNEL_LOGO_ALPHA") or 0.9)
        except ValueError:
            a = 0.9
        im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0.3, min(1.0, a)))))
        im.save(out)
    return out


def overlay(in_label, input_index, height, out_label="lg", top=0):
    """the ffmpeg filter step that lays input `input_index` (the logo) in the top-right corner of [in_label]
    (`top` = where the film's picture starts, for a tall film whose picture sits in the middle)"""
    m = margin(height)
    return f";[{in_label}][{input_index}:v]overlay=W-w-{m}:{int(top) + m}[{out_label}]"
