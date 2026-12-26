"""Sounds are HEARD, never SPOKEN (owner, 19 Dec 2026: "Awaz, ba onno shobdo sob mukhe bolche ... Sudhu dialauge
thakbe").

The voices used to say the noises themselves ('ঢং... ঢং...', 'খ্রিং খ্রিং করে', 'ঠক ঠক') and the narrator kept
describing them ('একটা ধাতব খটখট শব্দ ভেসে এল'). Now:
  * RULE goes into the writers' prompts (both bots);
  * scrub(story) takes every imitated noise out of the spoken words (text + voice_text) and turns it into a real
    sound effect on that line ("sfx"); a narrator sentence that only tells a noise is dropped and the noise is played
    instead (Gemini rewrites such narrator lines when a key is there; a dialogue line keeps its words - a person may
    say 'শুনলি?' - only the imitated noise goes).
Same file in both repos. SPOKEN_SOUNDS=0 = off.
"""
import json
import os
import re

RULE = """
- SOUNDS ARE HEARD, NEVER SPOKEN (owner's strict rule): no line - narrator or character - imitates a noise
  (never 'ঢং ঢং', 'ঠক ঠক', 'খটখট', 'ক্যাঁচ', 'খ্রিং খ্রিং', 'দুম', 'ধপাস', 'হা হা হা', 'ঝনঝন', 'টুং', 'शोर' words,
  'खट-खट', 'टन-टन'), and the narrator NEVER describes what is heard ('একটা শব্দ ভেসে এল', 'আওয়াজ হল', 'ফোন বেজে
  উঠল খ্রিং খ্রিং করে'). The noise itself goes into that line's "sfx" (an English sound name, "when": before /
  during / after) and the listener HEARS it. The voices say only the story's words: the characters' dialogue and,
  where needed, short narration of what is SEEN and DONE - never of what is heard.
"""

ONO = {  # imitated noises -> the sound to play instead
    "ঢং": "heavy bell tolling slowly", "ঢঙ": "heavy bell tolling slowly", "টং": "small metal bell ring",
    "ঠক": "knocking on a wooden door", "খট": "knocking on a wooden door", "ঠুক": "knocking on a wooden door",
    "টক": "knocking on a wooden door", "কটকট": "wooden plank creaking", "ক্যাঁচ": "old wooden door creaks open",
    "কাঁচকোঁচ": "old wooden door creaks open", "ক্যাঁচক্যাঁচ": "wooden floor creaking",
    "খ্রিং": "old telephone ringing", "ক্রিং": "old telephone ringing", "ট্রিং": "old telephone ringing",
    "ঝন": "metal pots falling and clattering", "ঝনঝন": "metal pots falling and clattering",
    "দুম": "heavy thud", "দড়াম": "door slams shut", "ধড়াম": "door slams shut", "ধপাস": "body falls on floor thud",
    "ধপ": "heavy thud", "ধুপ": "heavy thud", "টিক": "clock ticking", "টিকটিক": "clock ticking",
    "টুং": "small bell ring", "টুংটাং": "small bells ringing", "শোঁ": "strong wind howling", "সোঁ": "strong wind howling",
    "শোঁশোঁ": "strong wind howling", "সোঁসোঁ": "strong wind howling", "হু": "strong wind howling",
    "ঘড়ঘড়": "heavy rattling breath", "ফোঁস": "snake hissing", "ফোঁসফোঁস": "snake hissing",
    "টুপটাপ": "water dripping", "টপটপ": "water dripping", "টুপ": "water dripping", "চড়চড়": "wood cracking",
    "মড়মড়": "wood cracking", "মটমট": "branches snapping", "হা": "evil laugh echo", "হাহা": "evil laugh echo",
    "হি": "eerie giggle", "হিহি": "eerie giggle", "খিলখিল": "children laughing", "খক": "coughing", "খুকখুক": "coughing",
    "ঘেউ": "dog barking", "ঘেউঘেউ": "dog barking", "মিয়াঁও": "cat meowing", "কা": "crow cawing",
    "টন": "bell ring", "खट": "knocking on a wooden door", "ठक": "knocking on a wooden door", "धड़ाम": "door slams shut",
    "धम": "heavy thud", "ट्रिन": "old telephone ringing", "हा": "evil laugh echo", "ही": "eerie giggle",
}
_L = r"\u0980-\u09FF\u0900-\u0963\u0966-\u097F"
_STEMS = sorted(ONO, key=len, reverse=True)
_STEM = "(?:" + "|".join(re.escape(s) for s in _STEMS) + ")"
# a noise said aloud: the stem twice or more ('ঠক ঠক', 'ঢং... ঢং...', 'খট-খট', 'টিকটিক'), or a one-word noise that
# stands alone between punctuation ('দুম!'), with an optional 'করে' / 'শব্দে' after it
_RX_REP = re.compile(rf"(?<![{_L}])((?:{_STEM})(?:[\s\-–…\.,!]*(?:{_STEM})){{1,}})(?![{_L}])[\s…\.,!]*"
                     rf"(?:(?:করে|কোরে|করে উঠল|শব্দে|আওয়াজে|आवाज़\s*से|करके)(?![{_L}]))?")
_RX_ONE = re.compile(rf"(?:^|(?<=[\.,!?।…\"'“‘\(\s]))((?:{'|'.join(re.escape(s) for s in _STEMS if len(s) >= 2)}))"
                     rf"(?=\s*[!…।])[!…]*")
# narrator words that tell a noise
SOUND_TELL = re.compile(r"শব্দ|আওয়াজ|আওয়াজ|ধ্বনি|বেজে উঠ|বাজতে লাগ|ভেসে এল|ভেসে আস|শোনা গেল|শোনা যাচ্ছ|"
                        r"কানে এল|গর্জন|রিংটোন|आवाज़|आवाज|सुनाई|गूँज|बज उठ")


def on():
    return os.environ.get("SPOKEN_SOUNDS", "1") != "0"


def _sound_of(chunk):
    for s in _STEMS:
        if s in chunk:
            return ONO[s]
    return "eerie sound"


def _strip(text):
    """the text without its imitated noises + the sounds they were"""
    found = []

    def cut(m):
        found.append(_sound_of(m.group(1)))
        return " "
    t = _RX_REP.sub(cut, str(text))
    t = _RX_ONE.sub(cut, t)
    t = re.sub(r"\s+([,\.!?।…])", r"\1", t)
    t = re.sub(r"([,।])\s*([,।\.!?])", r"\2", t)
    t = re.sub(r"^[\s,\.…!।]+", "", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t, found


def _is_narr(ln):
    sp = str(ln.get("speaker", "")).strip().lower()
    return (not sp) or sp.startswith("narrat") or sp in ("কথক", "সূত্রধর", "कथावाचक")


def _add_sfx(ln, sounds, when="during"):
    sfx = [x for x in (ln.get("sfx") or []) if isinstance(x, dict) and x.get("sound")]
    have = {str(x["sound"]).lower() for x in sfx}
    for s in sounds:
        w = when
        if isinstance(s, dict):                    # Gemini's own {"sound", "when"} items (was: 'dict' has no .lower)
            w = str(s.get("when") or when)
            s = s.get("sound", "")
        s = str(s).strip()
        if s and s.lower() not in have and len(sfx) < 3:
            sfx.append({"sound": s, "when": w})
            have.add(s.lower())
    ln["sfx"] = sfx


ASK = """You edit the spoken lines of a {kind} video. OWNER'S STRICT RULE: sounds are HEARD (played as sound
effects), never SPOKEN. For each line below:
- NARRATOR line: remove every part that tells or imitates a noise ('একটা শব্দ ভেসে এল', 'ফোন বেজে উঠল', 'ক্যাঁচ
  করে', 'আওয়াজ হল'); keep everything that tells what is SEEN or DONE, word for word as far as possible, same
  language, natural grammar. If nothing is left, text = "".
- CHARACTER line: keep the words exactly; only remove an imitated noise ('ঠক ঠক', 'হা হা হা'). A character may still
  speak ABOUT a sound ('ওই আওয়াজটা শুনলি?') - keep that.
- For every noise you removed give a sound effect: an ENGLISH short name of the real sound ('old telephone
  ringing', 'wooden floor creaking', 'conch shell blowing'), "when": "before" | "during" | "after".
Never add new story content. Return ONLY JSON: [{{"i": <number>, "text": "...", "sfx": [{{"sound": "...", "when":
"..."}}]}}] for every line given.

LINES:
{lines}
"""


def _jparse(s):
    if not s:
        return None
    s = str(s).strip()
    m = re.search(r"\[.*\]", s, re.S)
    try:
        return json.loads(m.group(0) if m else s)
    except Exception:
        return None


def scrub(story, ask=None, kind="Bengali story", log=print):
    """takes the spoken noises out of a story's lines (in place). ask(prompt) -> text (Gemini) or None.
    Returns the number of lines changed."""
    if not on() or not isinstance(story, dict):
        return 0
    scenes = [sc for sc in story.get("scenes") or [] if isinstance(sc, dict)]
    changed = 0
    # 1) the imitated noises - every line, both text and voice_text
    for sc in scenes:
        for ln in sc.get("lines") or []:
            if not isinstance(ln, dict):
                continue
            t0 = str(ln.get("text", ""))
            t1, found = _strip(t0)
            if found:
                ln["text"] = t1
                if ln.get("voice_text"):
                    vt, _ = _strip(str(ln["voice_text"]))
                    ln["voice_text"] = vt if re.sub(r"<[^>]*>", "", vt).strip() else ""
                    if not ln["voice_text"]:
                        ln.pop("voice_text")
                _add_sfx(ln, found, "before" if not t1 else "during")
                changed += 1
    # 2) narrator lines that tell a noise -> Gemini takes the telling out (the noise becomes the sound effect)
    todo = []
    for si, sc in enumerate(scenes):
        for li, ln in enumerate(sc.get("lines") or []):
            if isinstance(ln, dict) and _is_narr(ln) and SOUND_TELL.search(str(ln.get("text", ""))):
                todo.append((si, li, ln))
    if todo and ask and os.environ.get("MOCK") != "1":
        for k in range(0, len(todo), 30):
            part = todo[k:k + 30]
            ans = _jparse(ask(ASK.format(kind=kind, lines="\n".join(
                f"{n}. [narrator] {ln.get('text', '')}" for n, (_, _, ln) in enumerate(part)))))
            if not isinstance(ans, list):
                log("  spoken sounds: Gemini gave no answer - only the imitated noises were taken out")
                break
            for a in ans:
                try:
                    n = int(a.get("i"))
                    _, _, ln = part[n]
                except Exception:
                    continue
                old = str(ln.get("text", ""))
                new = re.sub(r"\s{2,}", " ", str(a.get("text", ""))).strip()
                sfx = [{"sound": str(x.get("sound", ""))[:60], "when": str(x.get("when") or "during")}
                       for x in (a.get("sfx") or []) if isinstance(x, dict) and re.search(r"[a-z]", str(x.get("sound", "")))]
                if new == old.strip():
                    continue
                # a guard: the rewrite may only REMOVE (no new story); keeps at most the old words
                ow, nw = set(old.split()), new.split()
                if nw and sum(w.strip(",.!?।…") in {o.strip(",.!?।…") for o in ow} for w in nw) < 0.7 * len(nw):
                    continue
                ln["text"] = new
                ln.pop("voice_text", None)
                _add_sfx(ln, sfx or ["eerie sound"], "before" if not new else "during")
                changed += 1
    # 3) a sound tied to a word that is no longer said plays during the line; a line left with no words: its sound
    #    goes before the next line, the empty line goes
    for sc in scenes:
        for ln in sc.get("lines") or []:
            if isinstance(ln, dict):
                for x in ln.get("sfx") or []:
                    if isinstance(x, dict) and str(x.get("word", "")).strip() and \
                            str(x["word"]).strip(" .,!?।") not in str(ln.get("text", "")):
                        x.pop("word", None)
                        x.setdefault("when", "during")
    for sc in scenes:
        lines = sc.get("lines") or []
        keep = []
        carry = []
        for ln in lines:
            if not isinstance(ln, dict):
                keep.append(ln)
                continue
            if carry:
                _add_sfx(ln, carry, "before")
                carry = []
            if not re.sub(r"[\s,\.!?।…\-–\"'“”‘’]", "", str(ln.get("text", ""))):
                carry = [str(x["sound"]) for x in (ln.get("sfx") or []) if isinstance(x, dict) and x.get("sound")]
                continue
            keep.append(ln)
        if carry and keep and isinstance(keep[-1], dict):
            _add_sfx(keep[-1], carry, "after")
        if keep:                                     # (a scene is never left with no line at all)
            sc["lines"] = keep
    if changed:
        log(f"  spoken sounds: {changed} line(s) - the noise is now HEARD as a sound effect, not said by the voice")
    return changed
