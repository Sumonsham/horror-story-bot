"""THE AI SCENE DIRECTOR (owner, 2 Dec 2026: "ekjon director add korun scene er jonno je scene create korbe golpo er
moto ... jemon golpo temon scene r temon character er movement hoi. Haat vaaj hoi, angul movement hoi").

The word lists in actions.py catch what a sentence SAYS in so many words ("ran", "বসল"). A director also reads what
it MEANS: "মায়ের সমস্ত নিষেধ উড়িয়ে দিয়ে ... মাটিতে পা ঠুকলেন" is a stamp and a take-off, "বুড়ো আঙুল দেখিয়ে" is a
thumbs-up, "একে একে তিনটে কথা" is counting on the fingers. Before a part is drawn, Gemini reads its lines (with who is in
the scene) and gives, line by line, what each person's BODY does - chosen from the moves, acts and hand gestures the
puppets can really perform (VOCAB). Only what the story implies; nothing for its own sake. The director in actions.py
merges it with its own findings (its own word-found moves always win; the AI only adds).

Without a key, in a test, or with TVTOON_AI_DIRECTOR=0 nothing is asked - the word lists alone direct, as before.
talk_gesture() is the offline part: the hand that goes with the words ("আমি" -> a hand on the chest, "তুমি" -> an open
palm to the listener, "এক, দুই, তিন" -> counting on the fingers, "থামো" -> a raised palm)."""
import json
import os
import re

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-flash-lite-latest", "gemini-flash-latest"]

MOVES = ["enter", "leave", "run", "run_away", "approach", "walk", "sit", "stand", "hide", "step_back", "chase", "grab"]
BODY = ["jump", "dance", "fall", "bow", "nod", "shake", "takeoff", "land", "cruise"]
HANDS = ["namaste", "wave", "point", "point_up", "clap", "laugh", "think", "shrug", "bless", "give", "scared",
         "hand_chest", "offer", "stop", "chop", "count", "beckon", "head_scratch", "thumbs_up", "arms_crossed", "proud",
         "reach", "pinch", "spread_arms", "look_back", "turn_away", "turn_around"]
VOCAB = MOVES + BODY + HANDS

ASK = """You are the animation director of a Bengali 2D TV cartoon. The puppets can only do these actions:
MOVES: {moves}
BODY: {body}  (takeoff = leaps up into the sky and flies off the top of the picture; land = comes down from the sky;
               cruise = flies along through the sky in the flying pose)
HANDS: {hands}  (hand_chest = hand on own chest "I / me"; offer = open palm towards the listener; stop = raised palm;
               chop = hand chops the air for emphasis; count = counting on the fingers; beckon = "come here";
               thumbs_up; pinch = fingers pinched while explaining; spread_arms = both arms wide "so big / all this";
               turn_around = turns the whole body round to look at something behind; look_back = a glance over the
               shoulder; leave = walks away from the camera into the distance)
Scene place: {place}{sky}
People in the scene (id: name): {people}
Lines (index, speaker, text):
{lines}
For every line, say what each person's BODY does, as a film director would stage it - only what the line says or
clearly implies (an action told by the narrator; a natural hand gesture for a spoken line; a listener's reaction),
at most 2 actions per person per line, nothing random. React to what is SAID in each line the way a real person
would: a frightening line -> the listener steps back or is scared; a question -> think / shrug; a greeting ->
namaste; a sound or a call from behind -> turn_around; nobody moves when the line gives no reason. A spoken "I will fly" is NOT a flight. In the sky nobody sits
or walks (use cruise). Answer ONLY JSON: {{"lines": [{{"i": 0, "acts": [{{"who": "<id>", "do": "<action>"}}]}}]}}"""


def _call(prompt, key, timeout=60):
    import requests
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
    for m in (os.environ.get("TVTOON_DIRECTOR_MODELS") or ",".join(MODELS)).split(","):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m.strip()}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=timeout)
            if r.status_code != 200:
                continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(re.sub(r"^```(?:json)?|```$", "", txt.strip()))
        except Exception:
            continue
    return None


def ask(lines, people, place="", sky=False, log=print, cache_dir=None):
    """lines: [(speaker, text)], people: {id: name} -> {line index: {actor id: [acts]}} (empty when not asked)"""
    key = os.environ.get("GEMINI_API_KEY")
    if os.environ.get("TVTOON_AI_DIRECTOR") == "0" or os.environ.get("MOCK") == "1" or not key or not lines or not people:
        return {}
    import hashlib
    note = os.environ.get("TARGET_MOVE_NOTE", "")[:320]        # (26 Dec 2026, target_gap) how the trending target acts
    sig = hashlib.sha1(json.dumps([lines, sorted(people.items()), place, sky, note], ensure_ascii=False).encode()).hexdigest()[:14]
    cpath = os.path.join(cache_dir, f"director_{sig}.json") if cache_dir else None
    if cpath and os.path.exists(cpath):
        try:
            return {int(k): v for k, v in json.load(open(cpath, encoding="utf-8")).items()}
        except Exception:
            pass
    prompt = ASK.format(moves=", ".join(MOVES), body=", ".join(BODY), hands=", ".join(HANDS), place=place or "-",
                        sky=" (IN THE SKY: everyone is in the air)" if sky else "",
                        people="; ".join(f"{k}: {v}" for k, v in people.items()),
                        lines="\n".join(f"{i}. {sp}: {str(tx)[:300]}" for i, (sp, tx) in enumerate(lines)))
    if note:
        prompt += "\nACTING STYLE to reach (from the trending target video; use it to choose richer acts): " + note
    js = None
    from tvtoon import gkeys as _GK
    for k_ in _GK.keys() or [key]:                     # (19 Dec 2026) the next key when one gives no answer
        js = _call(prompt, k_)
        if js:
            break
    out = {}
    for row in (js or {}).get("lines", []) if isinstance(js, dict) else []:
        try:
            i = int(row.get("i"))
        except Exception:
            continue
        for a in row.get("acts") or []:
            who, do = str(a.get("who", "")), str(a.get("do", "")).strip().lower()
            if who in people and do in VOCAB:
                acts = out.setdefault(i, {}).setdefault(who, [])
                if do not in acts and len(acts) < 2:
                    acts.append(do)
    if cpath:
        try:
            json.dump(out, open(cpath, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            pass
    if out:
        log(f"  AI director: {sum(len(v) for d in out.values() for v in d.values())} acts for {len(out)} lines")
    return out


# ------------------------------------------------------------------------------------ the hands that go with words
_TALK = [
    ("count", r"(এক[,\s]+দুই|একটা[,\s]+দুটো|প্রথমত|প্রথম কথা|দুটো কথা|তিনটে|তিনটি|তিনটা|one,? two|first(ly)?,|three things|"
              r"एक,? दो|पहली बात|तीन बातें)"),
    ("stop", r"(থামো|থাম!|থামুন|দাঁড়াও!|খবরদার|সাবধান|stop!|wait!|halt|रुको|ठहरो|खबरदार)"),
    ("beckon", r"(এদিকে এসো|এদিকে আয়|কাছে এসো|কাছে আয়|চলে এসো|আয় আয়|come here|come with me|इधर आओ|पास आओ)"),
    ("thumbs_up", r"(দারুণ|চমৎকার|বাহ!|শাবাশ|খুব ভালো|great|well done|excellent|बहुत बढ़िया|शाबाश|वाह)"),
    ("spread_arms", r"(এত বড়|বিশাল|বিরাট|সারা পৃথিবী|গোটা|so big|huge|the whole world|इतना बड़ा|विशाल|सारी दुनिया)"),
    ("head_scratch", r"(বুঝতে পারছি না|কী জানি|কে জানে|ভাবছি|hmm+|i wonder|no idea|समझ नहीं|पता नहीं)"),
    ("hand_chest", r"(^|\s)(আমি|আমার|আমাকে|i |i'm|my |me |मैं|मेरा|मुझे)"),
    ("offer", r"(^|\s)(তুমি|তোমার|তোমাকে|আপনি|আপনার|তুই|তোর|you|your|तुम|तुम्हारा|आप)"),
]
_TALK_RX = [(g, re.compile(rx, re.I)) for g, rx in _TALK]
GESTURE_OF = {"count": "count", "stop": "stop", "beckon": "beckon", "thumbs_up": "thumbs_up", "spread_arms": "spread_arms",
              "head_scratch": "head_scratch", "hand_chest": "hand_chest", "offer": "offer", "chop": "chop",
              "pinch": "pinch_explain", "proud": "hips"}


def talk_gesture(text, k=0):
    """the hand gesture that goes with a spoken line, from its own words (None: the speaker's normal talking hands)"""
    if os.environ.get("TVTOON_TALK_HANDS") == "0":
        return None
    t = str(text or "")
    for g, rx in _TALK_RX:
        if rx.search(t):
            if g in ("hand_chest", "offer") and k % 2:         # (not on every single line: people vary)
                continue
            return GESTURE_OF[g]
    return None
