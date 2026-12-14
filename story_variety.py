"""THE STORY VARIETY ENGINE (owner, 5 Dec 2026: "golpo er dhoron jeno ek rokom kono tai na hoi, nijesso creativity add
korben apni prottek video te").

Every story gets its own SHAPE, chosen from the video's own date and slot (like the thumbnail director): the way it
is told, who tells it, the kind of haunting (or of fun), the place, the time, the hero, the turn, the ending's
colour. Two stories one after another share NONE of these; the full mix comes back only after many thousand stories.
The writer gets it as a creative brief - the story itself stays the writer's own, original, never a copy.
It also keeps the channels clear of YouTube's "inauthentic / template content" rule and Meta's originality rule.
STORY_VARIETY=0 turns it off."""
import datetime as dt
import os
import re

H_FORM = [
    "told by a grandmother to children on a stormy night (a frame story)",
    "as a first-person confession, the narrator slowly revealing what they did",
    "as diary entries over several nights, each entry darker",
    "as an investigation: someone checks a rumour and finds the truth step by step",
    "in one single night, nearly in real time",
    "on two time-lines (then and now) that meet at the end",
    "through letters / a found notebook read today",
    "from the point of view of someone who does not yet know they are part of the haunting",
    "as a journey: the haunting follows the traveller from place to place",
    "as a village mystery with several suspects, the ghost the last answer",
    "starting at the end and going back to how it began",
]
H_GHOST = [
    "a restless spirit waiting for a promise to be kept", "a shape-shifter (মেছোভূত / ব্রহ্মদৈত্য style, folk)",
    "a ghost that only children can see", "a haunting tied to an object (a mirror, a bell, a sari, a clock)",
    "a spirit of the water (pond, river, well)", "a guardian spirit who frightens to protect",
    "a doppelgänger - someone sees themselves", "a ghost who does not know it is dead",
    "a whole ghost village / market that appears at night", "a voice that calls names in the dark",
    "an old curse paid back in the present", "a tree spirit (শাঁকচুন্নি / বেম্মদত্যি folk)",
    "a haunted sound - a song, a flute, footsteps",
]
H_PLACE = [
    "a riverside ghat", "an old rajbari / zamindar house", "a railway station at night", "a tea garden",
    "a Sundarbans village", "a hostel / mess in Kolkata", "a hospital ward", "a fishing boat at sea",
    "a hill town in the fog", "a village school", "a burning-ghat road", "a bazaar after closing",
    "a lighthouse / bungalow by the sea", "a forest dak-bungalow",
]
H_TIME = ["the British era", "the 1950s", "the 1970s", "the 1990s", "today", "a festival night (Kali Puja / Bhoot Chaturdashi)",
          "the monsoon", "a winter fog night", "a summer power cut", "a cyclone night", "Chaitra Sankranti"]
H_HERO = ["a schoolteacher", "a young doctor", "a fisherman", "a woman who runs a tea stall", "a retired police officer",
          "a college student", "a postman", "a priest's daughter", "a lorry driver", "a grandmother", "a photographer",
          "a night guard", "a newly married couple"]
H_TURN = ["the helper was the ghost all along", "the ghost was trying to warn, not harm",
          "the living person is the real evil", "the hero's own past comes back", "two ghosts, not one",
          "the place, not the ghost, is cursed", "the story's teller is part of it", "a kindness breaks the curse",
          "the haunting was set off by a small mistake", "time repeats - the night happens again"]
H_TONE = ["a quiet, sad ending", "a chilling open ending", "a just ending - the wrong put right", "a bitter-sweet ending",
          "a final shock in the last line", "a warm ending after the fear", "an ending that leaves a question"]

C_FORM = ["a trick story where the clever one wins", "a misunderstanding that grows funnier", "a race against time",
          "a lesson learnt the funny way", "a mystery for the children to solve", "a rhyme-like story with a repeating line",
          "a journey to a new place", "a story where the small helper saves the big one", "a contest / competition",
          "a role-swap day", "a lost-and-found adventure"]
C_THEME = ["friendship", "honesty", "sharing", "courage", "kindness to animals", "patience", "teamwork", "respecting elders",
           "saving water / nature", "curiosity", "keeping a promise", "saying sorry", "hard work"]
C_PLACE = ["a village fair", "a river bank", "a school", "a king's court", "a forest", "a market", "a rooftop",
           "a train", "a festival", "a farm", "a pond", "a temple courtyard", "a kitchen", "a playground"]
C_HUMOUR = ["word-play", "a silly chase", "a clever riddle", "an animal's antics", "a funny disguise", "a mix-up of objects",
            "exaggeration", "a running gag", "a surprising helper"]
C_END = ["a big laugh", "a warm hug", "a little song", "a surprise gift", "a clever last line", "everyone together"]
# (owner, 14 Dec 2026 - Meta's Creator assistant for the cartoon page: the page's best topic is "Geek Community"
# (+60.7 % views), a Reel tagged "Comedy" got 0.25x; everyday regional humour with simple characters works) - every
# day the three episodes take the three angles in turn
C_ANGLE = ["GADGET AND SCIENCE MAGIC (the page's best-watched kind): a clever machine, Robot Robi, a phone / screen / "
           "computer that comes alive, a science trick that looks like magic, or a battle of wits against a digital "
           "trickster demon (a 'Digital Mayasur' living in the screens) won with knowledge and kindness, never with "
           "violence; real simple science the children can understand",
           "EVERYDAY BENGALI HOME COMEDY: a moment every family knows (getting up on a cold winter morning, homework, a "
           "power cut, haggling at the bazaar, a cycle puncture, guests arriving) made funny with natural spoken Kolkata "
           "Bengali, simple characters and a situation that keeps getting worse in a funny way",
           "FOLK MAGIC AND ADVENTURE: the classic Bengal fairy-tale world (kings, ghosts that are friendly, talking "
           "animals, magic objects) with one surprising modern touch"]


def _n(slot_key, hours):
    m = re.match(r"(\d{4}-\d{2}-\d{2})@(\d+)", str(slot_key or ""))
    if m:
        d, h = dt.date.fromisoformat(m.group(1)), int(m.group(2))
    else:
        now = dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)
        d, h = now.date(), now.hour
    hs = sorted(hours)
    return d.toordinal() * 3 + (hs.index(h) if h in hs else h % 3)


def shape(bot, slot_key=None, hours=(14, 20)):
    n = _n(slot_key, hours)
    pick = lambda seq, k: seq[(n * k + 1) % len(seq)]
    if bot == "horror":   # lengths 11, 13, 14, 11->(time 11), 13, 10, 7: steps coprime with each
        return {"form": pick(H_FORM, 4), "ghost": pick(H_GHOST, 5), "place": pick(H_PLACE, 3), "time": pick(H_TIME, 5),
                "hero": pick(H_HERO, 7), "turn": pick(H_TURN, 3), "tone": pick(H_TONE, 2)}
    return {"form": pick(C_FORM, 4), "theme": pick(C_THEME, 5), "place": pick(C_PLACE, 3), "humour": pick(C_HUMOUR, 2),
            "end": pick(C_END, 5), "angle": C_ANGLE[n % len(C_ANGLE)]}


def brief(bot, slot_key=None, hours=(14, 20)):
    """the creative brief for this story (English, for the writer's prompt) - '' when switched off"""
    if os.environ.get("STORY_VARIETY") == "0":
        return ""
    s = shape(bot, slot_key, hours)
    if bot == "horror":
        return ("THIS STORY'S OWN SHAPE (every story on the channel must feel different - use these as the creative "
                "frame unless the chosen subject makes one impossible; then pick something equally fresh): "
                f"told {s['form']}; the haunting: {s['ghost']}; the place: {s['place']}; the time: {s['time']}; "
                f"the main person: {s['hero']}; the turn: {s['turn']}; the ending: {s['tone']}. Write it as an "
                "ORIGINAL story with its own names, its own details and its own voice - no template, no stock "
                "opening, no copying any known story or film.")
    return ("THIS EPISODE'S OWN SHAPE (every episode must feel different): "
            f"{s['form']}; the value: {s['theme']}; the place: {s['place']}; the fun: {s['humour']}; the ending: "
            f"{s['end']}. Original, with its own jokes and its own surprises - no template, no copying."
            + (f" THIS EPISODE'S ANGLE (use it wherever the series / subject allows): {s['angle']}. THE FIRST 3 SECONDS: "
               "the very first line already shows the most exciting or funniest moment of the episode (the gadget "
               "going wrong, the battle of wits, the funny mishap) - never a slow greeting first."
               if os.environ.get("CARTOON_ANGLE") != "0" else ""))
