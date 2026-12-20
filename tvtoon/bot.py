"""THE HORROR BOT'S CARTOON (ANIM_MODE=tvtoon - the production default from 23 Nov 2026, the owner's decision:
"from now on the horror story comes out as a cartoon").

main.py makes the story, its voices (Gemini, with Chirp only as the approved fallback), the sound, subtitles,
thumbnail and uploads exactly as before. This module only replaces the PICTURES: every story scene (and the cold-open
hook) becomes a tvtoon cartoon scene, timed to the bot's own recorded lines:

  * the place, time of day, weather, cast, vehicles, seats, ghost disguise / reveal come from story.episode_from_story;
  * every spoken line is placed at the exact time it is heard in the bot's scene sound ('at'), with the bot's own
    clean line recording for the lip-sync - no voice is generated here, nothing is spoken twice;
  * a ghost's change happens just before the line that follows it in the story, so it is finished when it speaks;
  * the clip is encoded exactly like main.py's other clips (size, fps, codec, sound) so everything joins as before.

If anything fails for a scene, main.py makes that scene the classic way (nothing is lost)."""
import copy
import json
import os
import re
import subprocess

from tvtoon import characters as CH
from tvtoon import story as STY

_STATE = {}


def plan(story):
    """the episode plan of the whole story (cached for this run)"""
    key = (story.get("title"), len(story.get("scenes") or []))
    if _STATE.get("key") != key:
        _STATE["key"] = key
        try:                                               # (19 Dec 2026) the model video's character sheet dresses the
            from tvtoon import char_studio as _CSb         # story's people before they are cast
            if story.get("_yt_sheet") and _CSb.on():
                _CSb.enrich(story, story["_yt_sheet"])
        except Exception:
            pass
        try:                                               # (16 Dec 2026) the production bible first (preprod.py)
            from tvtoon import preprod as PPD
            PPD.build(story, bot="horror")
        except Exception as e:
            print("  pre-production skipped:", str(e)[:100])
        # (the characters made at night come from the library; a horror story's scenes are night unless they say
        # otherwise - owner, 15 Dec 2026: a scene of the 2 PM horror video was drawn on a sunny afternoon)
        _STATE["ep"] = STY.episode_from_story(dict(story, _horror=True))
        _objects_into(story, _STATE["ep"])
    return _STATE["ep"]


def _objects_into(story, ep):
    """(owner, 20 Dec 2026) every thing the story names gets drawn (tvtoon/objectart.py) - the episode keeps the list"""
    try:
        from tvtoon import objectart as OA
        if OA.on():
            ep["objects"] = OA.prepare(story)
    except Exception as e:
        print("  prop master skipped:", str(e)[:100])


def _names(ep):
    """story speaker name (lower case) -> actor id"""
    return {str(k).lower(): v["actor"] for k, v in ep.get("cast", {}).items()}


_HON = ("babu", "da", "dada", "di", "didi", "kaka", "mama", "mashi", "pishi", "ji", "bhai", "shri", "sri", "mr", "mrs",
        "বাবু", "দা", "দাদা", "দি", "দিদি", "কাকা", "মামা", "মাসি", "পিসি", "জি", "ভাই", "শ্রী", "মশাই", "মশায়")


def _fuzzy_actor(names, speaker):
    """(owner, 16 Dec 2026: "Dialogue periye jachhe tobu kotha bolche na") a line whose speaker is written a little
    differently from the cast ('ভোলানাথ দা' / 'Bholanath' / 'bholanath babu') was taken for narration: nobody's mouth
    moved and the camera did not go to him. Honorifics, spaces and dots are ignored, and one name inside the other
    counts - only when exactly ONE cast name fits."""
    sp = str(speaker or "").strip().lower()
    if not sp or sp in ("narrator", "কথক", "সূত্রধর", "narration") or os.environ.get("TVTOON_FUZZY_SPEAKER") == "0":
        return None

    def norm(x):
        ws = [w for w in re.split(r"[\s\.\-_,]+", str(x).lower()) if w and w not in _HON]
        return "".join(ws)
    n_sp = norm(sp)
    if len(n_sp) < 2:
        return None
    hits = {v for k, v in names.items() if norm(k) and (norm(k) == n_sp or (min(len(norm(k)), len(n_sp)) >= 3 and
                                                                          (norm(k) in n_sp or n_sp in norm(k))))}
    return hits.pop() if len(hits) == 1 else None


def _setup_beats(base):
    """the beats of a scene that are not lines: sitting, riding, driving (all from the start, under the lines)"""
    out = []
    for b in base.get("beats", []):
        if "say" in b or "narrate" in b or "pause" in b or b.get("transform") or b.get("from_story"):
            continue                                       # (the story's own actions are placed on the line times)
        b = dict(b)
        b.pop("with_prev", None)
        b["at"] = 0.0
        if "drive_to" in b:
            b["background"] = True
        out.append(b)
    return out


def _transform_anchor(base):
    """{actor: ('before' | 'after', line text)} for the ghost's change in this story scene"""
    out = {}
    bs = base.get("beats", [])
    for i, b in enumerate(bs):
        if not b.get("transform"):
            continue
        nxt = next((x for x in bs[i + 1:] if x.get("say") and x.get("who") == b["who"]), None)
        prv = next((x for x in reversed(bs[:i]) if x.get("say") and x.get("who") == b["who"]), None)
        out[b["who"]] = ("before", nxt["say"]) if nxt else ("after", prv["say"]) if prv else ("before", None)
    return out


def part_spec(ep, si, lines, subs, line_wavs, dur, W, H, fps):
    """the tvtoon scene for one part of the bot's video. lines = the part's spoken lines (dicts with speaker, text,
    emotion), subs = [(start, length, is_narrator, text)] from the bot's scene sound, line_wavs = the clean line
    recordings, dur = the part's sound length"""
    base = ep["scenes"][max(0, min(si, len(ep["scenes"]) - 1))]
    spec = {"location": base["location"], "world": copy.deepcopy(base.get("world", {})), "cast": copy.deepcopy(base["cast"]),
            "vehicles": copy.deepcopy(base.get("vehicles", [])), "fps": int(fps), "size": [int(W), int(H)],
            "subtitles": False, "t_start": 0.0, "look": os.environ.get("TVTOON_LOOK") or ep.get("look") or "horror"}
    names = _names(ep)
    ids = {c["id"] for c in spec["cast"]}
    spec["phase"] = round(si / max(1, len(ep["scenes"]) - 1), 3)      # (the art director's colour script)
    try:                                                   # (15 Dec 2026) a NEW place opens with a drone shot
        prev_ = ep["scenes"][si - 1] if si > 0 else None
        spec["new_place"] = prev_ is None or prev_.get("location") != base.get("location") or \
            (prev_.get("world") or {}).get("place") != (base.get("world") or {}).get("place")
    except Exception:
        spec["new_place"] = si == 0
    for k_ in ("shot_style", "setpiece_kind", "old_era", "camera_note", "staging"):   # (16 Dec 2026) the production bible
        if base.get(k_):
            spec[k_] = base[k_]
    if base.get("establish_ext") and spec.get("new_place"):
        spec["establish_ext"] = base["establish_ext"]       # the building seen from a drone before its inside
    anchors = _transform_anchor(base)
    texts = [str(ln.get("text", "")).strip() for ln in lines]
    spec["part_text"] = " ".join(str(ln.get(x_, "")) for ln in lines for x_ in ("text", "en", "action"))[:6000]
    try:                                                   # (20 Dec 2026) the things this part's words name
        from tvtoon import objectart as OA
        spec["objects"] = [o for o in (ep.get("objects") or [])
                           if o.get("png") and any(w in spec["part_text"] for w in o.get("words") or [])][:6]
        OA.CURRENT = spec["objects"]
    except Exception:
        pass
    try:                                                   # (owner, 20 Dec 2026, a reference clip) a new outdoor village
        # place opens on the WHOLE village seen from above (tvtoon/overview.py): houses, pond, paths, mist, stars - and
        # blinking fairy lights on the roofs when the story is festive
        if spec.get("new_place") and not spec.get("establish_ext") and os.environ.get("TVTOON_OVERVIEW", "1") != "0" \
                and base.get("location") in ("village_courtyard", "village_road", "pukur_ghat") and spec.get("duration", 99) > 7:
            spec["establish_ext"] = "village_overview"
            w_ = spec.setdefault("world", {})
            w_["festive_text"] = (str(ep.get("title", "")) + " " + spec["part_text"])[:3000]
    except Exception:
        pass
    for actor, (mode, txt) in list(anchors.items()):          # a hook taken from after the change: already a ghost
        if txt in texts:
            continue
        order = [str(b.get("say", "")) for b in base.get("beats", []) if b.get("say")]
        pos_t = order.index(txt) if txt in order else -1
        first = next((order.index(x) for x in texts if x in order), None)
        if first is not None and pos_t >= 0 and (first > pos_t or (first == pos_t and mode == "after")):
            for c in spec["cast"]:
                if c["id"] == actor:
                    c.pop("disguise", None)
        anchors.pop(actor)
    if os.environ.get("TVTOON_ADD_SPEAKERS", "1") != "0":
        # (owner 30 Nov 2026: "not everyone lip-syncs") a person who SPEAKS in this part but is not in the scene's cast
        # was treated as narration - his voice played while nobody moved his mouth. He is put in the scene now.
        shown_ = {str(v.get("actor") if isinstance(v, dict) else v[0]): (v.get("shown") if isinstance(v, dict) else v[1])
                  for v in (ep.get("cast") or {}).values()}
        for k_, ln_ in enumerate(lines[:len(subs)]):
            a_ = names.get(str(ln_.get("speaker", "")).lower())
            if not a_ or a_ in ids or subs[k_][2]:
                continue
            try:
                CH.get(a_)
            except Exception:
                continue
            used_x = [float(c_.get("x", 0)) for c_ in spec["cast"]]
            x_ = next((x for x in (1250, 1950, 700, 2500, 1600, 2200) if all(abs(x - u) > 380 for u in used_x)), 1600 + 120 * len(used_x))
            spec["cast"].append({"id": a_, "x": x_, "z": 0.0, "name_bn": shown_.get(a_) or ""})
            ids.add(a_)
    try:                                                   # (30 Nov 2026) the prop master + the flashback department
        spec.update(_props_and_past(lines[:len(subs)], subs, names, ids, ep))
    except Exception:
        pass
    beats = _setup_beats(base)
    from tvtoon import actions as AC                       # the story moves the characters, on the bot's line times
    from tvtoon import director_ai as DA
    sky = spec["location"] == "sky"                        # (2 Dec 2026) the scene is in the air (flight.py)
    spec["sky"] = sky
    ai = {}
    try:                                                   # the AI scene director reads the part first
        nm_ = {c["id"]: (c.get("name_bn") or CH.get(c["id"]).get("name_bn") or c["id"]) for c in spec["cast"]}
        beh_ = {v.get("actor"): v.get("behaviour") for v in (ep.get("cast") or {}).values() if v.get("behaviour")}
        nm_ = {k_: (f"{v_} - acts like this: {beh_[k_]}" if beh_.get(k_) else v_) for k_, v_ in nm_.items()}
        ai = DA.ask([(str(ln.get("speaker", "")), str(ln.get("text", ""))) for ln in lines[:len(subs)]], nm_,
                    place=str((base.get("world") or {}).get("text") or base.get("place") or spec["location"])
                    + (f" | staging: {(base.get('world') or {}).get('_blocking')}" if (base.get("world") or {}).get("_blocking") else "")
                    + (f" | animate the way this week's most-watched cartoons do: {ep.get('trend_anim')}" if ep.get("trend_anim") else ""),
                    sky=sky,
                    cache_dir=os.environ.get("TVTOON_CACHE") or None)
    except Exception:
        ai = {}
    dr = AC.Director(spec["cast"], AC.name_map(ep.get("cast", {})),
                     fixed=[b["who"] for b in beats if b.get("sit") or b.get("ride")],
                     still=base.get("location") == "boat" or (base.get("world", {}).get("kind") in ("palki", "hold")),
                     sky=sky, ai=ai)
    try:                                                   # (15 Dec 2026) outdoors people can arrive from far
        from tvtoon import paintbg as _PBo
        _ind = base.get("location") in ("ghar", "zamindar_bari", "train_inside", "bus_inside", "tram_inside", "boat", "car_inside") or \
            any(k_ in str((base.get("world") or {}).get("kind", "")).lower() for k_ in ("room", "hall", "inside"))
        dr.outdoor = not _ind and not sky
        dr.roadside = dr.outdoor and bool(_PBo.road_clause(json.dumps(base.get("world") or {}, ensure_ascii=False) + " " +
                                                           " ".join(texts)[:3000]))
    except Exception:
        dr.outdoor = False
    dr.prepare(lines[:len(subs)], lambda ln_: (lambda a_: a_ if a_ in ids else None)(names.get(str(ln_.get("speaker", "")).lower())))
    try:                                                   # (15 Dec 2026) chairs / a table / tea from the words
        from tvtoon import furniture as FU
        FU.plan(spec, spec.get("part_text", ""))
    except Exception:
        pass
    try:                                                   # (15 Dec 2026) a disguise / new look from the story
        from tvtoon import disguise as DG
        earlier_ = [str(b_.get("say") or b_.get("narrate") or "") for sc_ in ep["scenes"][:max(0, si)]
                    for b_ in sc_.get("beats", [])]
        DG.apply(spec, earlier_, [" ".join(str(ln_.get(x_, "")) for x_ in ("text", "en", "action")) for ln_ in lines],
                 dr.who_in, CH.get)
    except Exception:
        pass
    changed = set()
    last = None
    end = 0.0
    for k, ln in enumerate(lines):
        if k >= len(subs):
            break
        st, du, nar, tx = subs[k]
        text = str(ln.get("text", "")).strip()
        actor = names.get(str(ln.get("speaker", "")).lower()) or _fuzzy_actor(names, ln.get("speaker"))
        wav = line_wavs[k] if k < len(line_wavs) and line_wavs[k] and os.path.exists(line_wavs[k]) else None
        for a, (mode, txt) in anchors.items():                 # the change, finished before this line
            if a not in changed and mode == "before" and txt == text:
                beats.append({"who": a, "transform": True, "at": max(0.0, st - 1.9), "background": True})
                changed.add(a)
        raw = str(ln.get("emotion") or "").lower()
        if actor in ids and not nar:
            spec_a = CH.get(actor)
            disguised = any(c["id"] == actor and c.get("disguise") for c in spec["cast"]) and actor not in changed
            is_ghost = spec_a.get("ghost") is not None and not disguised
            emo = (STY.GHOST_EMO.get(raw) if is_ghost else None) or STY.EMO.get(raw)
            to = last if last and last != actor else next((c["id"] for c in spec["cast"] if c["id"] != actor), None)
            b = {"who": actor, "say": text or tx, "to": to, "at": st}
            if wav:
                b["audio"] = wav
            items, g_, e_ = dr.line(ln, actor, to)
            g_ = g_ or DA.talk_gesture(text, k)              # (2 Dec 2026) the hands that go with the words
            emo = emo or (None if is_ghost else e_)
            if emo:
                b["emotion"] = emo
            if g_:
                b["gesture"] = g_
            beats.append(b)
            beats += AC.timed(items, st, du)
            last = actor
        else:
            # (24 Nov 2026) the narration no longer sits on one wide shot: the first line shows the place, then the
            # camera goes to whom the line is about - medium, a two-shot, a close-up on the frightening lines
            named = [a_ for a_ in dr.who_in(text + " " + str(ln.get("en", "")) + " " + str(ln.get("action", ""))) if a_ in ids]
            n_nar = sum(1 for x_ in beats if "narrate" in x_)
            if n_nar == 0:
                shot_t = "wide"
            elif raw in ("eerie", "scared", "terrified", "scare", "shocked", "creepy", "chilling", "tense", "panic"):
                shot_t = "close" if n_nar % 2 else "medium"
            else:
                shot_t = ("medium", "two", "wide", "medium", "full")[n_nar % 5]
            b = {"narrate": text or tx, "at": st, "shot_type": shot_t}
            if named or shot_t != "wide":
                b["who"] = named[0] if named else (spec["cast"][n_nar % len(spec["cast"])]["id"] if spec["cast"] else None)
                if b["who"] is None:
                    b.pop("who")
            if wav:
                b["audio"] = wav
            beats.append(b)
            items, _g, _e = dr.line(ln, None)
            beats += AC.timed(items, st, du)
        end = max(end, st + du)
        for a, (mode, txt) in anchors.items():                 # ... or right after its only line
            if a not in changed and mode == "after" and txt == text:
                beats.append({"who": a, "transform": True, "at": st + du + 0.1, "background": True})
                changed.add(a)
    beats.append({"pause": max(0.3, dur - end), "at": end})
    spec["beats"] = beats
    try:                                                   # (14 Dec 2026) someone gets into a car and it drives off
        from tvtoon import carride as CR
        veh_, cb_ = CR.plan(spec, lines, subs, names, ids, dr.who_in)
        if veh_:
            spec["vehicles"] = list(spec.get("vehicles") or []) + [veh_]
            for b_ in cb_:
                if b_.get("car_board"):
                    spec["beats"] = CR.tidy(spec["beats"], b_["who"], b_["at"])
            spec["beats"] = spec["beats"] + cb_
    except Exception:
        pass
    try:                                                   # (15 Dec 2026) the place's own things: a shop with its
        from tvtoon import setpieces as TST                # goods and seller, a well, a shrine ... (setpieces.py)
        roles_ = {v.get("actor"): f"{v.get('shown', '')} {k} {v.get('behaviour', '')}" for k, v in (ep.get("cast") or {}).items()}
        TST.plan(spec, base.get("story_place", ""), spec.get("part_text", ""), roles_)
    except Exception:
        pass
    try:                                                   # (19 Dec 2026) people in a car beside a tea stall: the
        if spec.get("location") == "car_inside" and not spec.get("establish_ext"):   # stall is seen first, outside
            from tvtoon import setpieces as TST2
            f_ = TST2.find(str(base.get("story_place", "")) + " " + str(spec.get("part_text", ""))[:400])
            if f_:
                spec["establish_ext"] = "village_road"
                spec["establish_setpiece"] = f_[1]
    except Exception:
        pass
    try:                                                   # (14 Dec 2026) a bird flies up onto a branch (perch.py)
        from tvtoon import perch as PC
        pr_ = PC.plan(lines, subs, names, ids, dr.who_in, CH.get)
        if pr_:
            spec["perch"] = pr_
    except Exception:
        pass
    return spec


INSPECTED = []        # (30 Nov 2026) what the AI inspector saw in this run's parts (for the report)


def render_part(spec, audio, out, W, H, fps, sr, work_dir, log=print):
    """render the cartoon scene and encode it exactly like main.py's clips (the bot's own scene sound). Then the AI
    inspector watches it (landscape parts only); a part with a severe fault is drawn once more the SAFE way."""
    if os.environ.get("TVTOON_SAFE_FRAMES") == "1" and not spec.get("safe"):
        spec = dict(spec, safe=True)              # (video_review lessons: people were cut off in the last film)
    d = _render_part(spec, audio, out, W, H, fps, sr, work_dir, log)
    if W > H and not spec.get("safe") and os.environ.get("TVTOON_INSPECT") != "0":
        try:
            from tvtoon import inspect_ai as IA
            who = ", ".join(str(c.get("name_bn") or c.get("id")) for c in spec.get("cast") or [])
            try:                                   # (owner, 14 Dec 2026: "nijey video dekhe tar por analysis kore post
                from tvtoon import characters as _CHi   # korun") the inspector knows the STORY of this part
                who = "; ".join(f"{c.get('name_bn') or c.get('id')} ({(_CHi.get(c.get('id')) or {}).get('category', '')})"
                                for c in spec.get("cast") or [])
            except Exception:
                pass
            w_ = spec.get("world") or {}
            said_ = " / ".join(str(b.get("say") or "")[:90] for b in (spec.get("beats") or []) if b.get("say"))[:700]
            rep = IA.inspect(out, f"Place of this scene: {w_.get('place') or spec.get('place') or spec.get('location')}. "
                                  f"Time: hour {spec.get('hour', w_.get('hour', ''))}. Look: {spec.get('look', '')} "
                                  f"({'a horror story - it must feel dark and frightening' if spec.get('look') == 'horror' else 'a cartoon'}). "
                                  f"People: {who}. What is said in it: {said_}", log=log)
            if rep is not None:
                INSPECTED.append({"part": os.path.basename(out), "issues": rep["issues"], "redone": bool(rep["severe"])})
            if rep and rep["severe"]:
                log(f"  inspector: {os.path.basename(out)} - " + "; ".join(f"{i['kind']} at {i.get('second')}s"
                                                                          for i in rep["issues"][:3]) + " - drawn again safely")
                sp2 = dict(spec, safe=True)
                kinds_ = {str(i.get("kind", "")).lower() for i in rep.get("issues") or []}
                story_set_ = bool((sp2.get("world") or {}).get("_story_set"))
                if (rep.get("bg_bad") or (story_set_ and kinds_ & {"float", "weather", "background", "scale", "story"})) \
                        and (sp2.get("bg_image") or (sp2.get("world") or {}).get("_bg_image")):
                    # (14 Dec 2026) a painted set with people in it / the wrong place / a table top under the feet:
                    # the part is drawn on our own drawn place instead of that painting
                    sp2.pop("bg_image", None)
                    sp2["world"] = {k: v for k, v in (sp2.get("world") or {}).items() if k != "_bg_image"}
                    log("  inspector: the painted background did not fit - our own drawn place is used")
                d = _render_part(sp2, audio, out, W, H, fps, sr, work_dir, log)
                try:
                    import studio_house as _SH
                    _SH.house_log(os.path.join(os.getcwd(), "assets"), "AI পরিদর্শক",
                                  f"{os.path.basename(out)}: {rep['issues'][0]['kind']} - নিরাপদভাবে আবার আঁকা হলো")
                except Exception:
                    pass
        except Exception as e:
            log("  inspector skipped:", str(e)[:100])
    return d


PAST_RX = r"(বছর আগে|বছর আগের|অনেক দিন আগে|সেদিন রাতে|ছোটবেলায়|অতীতে|তখন আমি|সেই সময়|ফ্ল্যাশব্যাক|years ago|long ago|in those days|flashback)"


def _props_and_past(lines, subs, names, ids, ep):
    """the objects people hold in this part (prop master) and whether the part tells the PAST (flashback)"""
    import re as _re
    from tvtoon import props as PRP
    shown = {}
    for k_, v_ in (ep.get("cast") or {}).items():
        a_ = v_.get("actor") if isinstance(v_, dict) else v_[0]
        shown[str(k_).lower()] = a_
    held, last = {}, None
    for k, ln in enumerate(lines):
        txt = " ".join(str(ln.get(f, "")) for f in ("text", "en", "action"))
        a_ = names.get(str(ln.get("speaker", "")).lower())
        nar = subs[k][2] if k < len(subs) else True
        found = [p for p in PRP.find(txt) if p in PRP.HELD]
        if found:
            who = a_ if (a_ in ids and not nar) else next((shown[n] for n in shown if n and n in txt.lower() and shown[n] in ids), None)
            who = who or (last if last in ids else None)
            if who and who not in held:
                held[who] = found[0]
        if a_ in ids and not nar:
            last = a_
    first = " ".join(str(ln.get("text", "")) + " " + str(ln.get("en", "")) for ln in lines[:2])
    past = os.environ.get("FLASHBACK") != "0" and bool(_re.search(PAST_RX, first, _re.I))
    return {"props_held": held, "flashback": past}


def _luma(path):
    """the mean brightness (0-255) of a clip, from a few frames"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "fps=1,scale=160:-2,signalstats,"
                        "metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=300)
    vals = [float(x.split("=")[1]) for x in r.stdout.split() if x.startswith("lavfi.signalstats.YAVG=")]
    return sum(vals) / len(vals) if vals else None


def colorist(raw, look):
    """(30 Nov 2026) the colourist: a scene too dark for a phone screen is lifted to the house brightness (horror
    stays dark but readable; the cartoon stays bright). Returns a filter or ''."""
    if os.environ.get("COLORIST") == "0" or os.environ.get("HOUSE") == "0":
        return ""
    try:
        y = _luma(raw)
    except Exception:
        y = None
    if not y:
        return ""
    target = 62.0 if str(look or "").lower() in ("horror", "cinematic", "film") else 96.0
    if y >= target - 6:
        return ""
    g = max(1.0, min(1.6, (target / max(8.0, y)) ** 0.55))
    return f"eq=gamma={g:.3f}:brightness={min(0.06, (target - y) / 900):.3f},"


def past_look(on):
    """the flashback department: old film - sepia, grain, a soft vignette"""
    if not on:
        return ""
    return ("colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131,noise=alls=9:allf=t,"
            "vignette=PI/4.5,")


def ghost_flicker(spec):
    """the VFX artist: while a ghost is in the scene the light trembles a little"""
    if os.environ.get("GHOST_VFX") == "0":
        return ""
    try:
        if not any(CH.get(c["id"]).get("ghost") is not None and not c.get("disguise") for c in spec.get("cast") or []):
            return ""
    except Exception:
        return ""
    return "eq=brightness='0.03*sin(t*7.1)*sin(t*2.3)':eval=frame,"


def color_script(phase, look):
    """the art director's colour script (owner, 30 Nov 2026): a warm start, a colder middle, a dark climax and a
    dawn-like end - a gentle grade on top of the drawing (the cartoon look gets half of it, never the dark)."""
    if phase is None or os.environ.get("COLOR_SCRIPT") == "0" or os.environ.get("HOUSE") == "0":
        return ""
    kids = str(look or "").lower() not in ("horror", "cinematic", "film")
    k = 0.5 if kids else 1.0
    f = lambda x: f"{x * k:.3f}"
    if phase < 0.3:
        return f"colorbalance=rm={f(0.05)}:bm={f(-0.04)},"
    if phase < 0.7:
        return f"colorbalance=rm={f(-0.03)}:bm={f(0.06)},eq=saturation={1 - 0.08 * k:.3f},"
    if phase < 0.92 and not kids:
        return "colorbalance=bm=0.07:bs=0.04,eq=brightness=-0.05:saturation=0.86,"
    return f"colorbalance=rm={f(0.04)}:gm={f(0.015)}:bm={f(-0.03)},eq=brightness={0.025 * k:.3f},"


def _render_part(spec, audio, out, W, H, fps, sr, work_dir, log=print):
    from tvtoon import scene as SC
    raw = os.path.join(work_dir, os.path.basename(out).replace(".mp4", "_tvtoon.mp4"))
    try:                                                 # the part's spec kept for a re-render / a check
        import pickle
        with open(raw.replace(".mp4", "_spec.pkl"), "wb") as f_:
            from tvtoon import characters as CH_
            pickle.dump({"spec": spec, "specs": CH_.SPECS}, f_)
    except Exception:
        pass
    _st, sc = SC.render(spec, raw, work_dir=os.path.join(work_dir, "_tvtoon_" + os.path.basename(out).replace(".mp4", "")),
                        log=lambda *a: None)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", audio],
                             capture_output=True, text=True).stdout.strip() or 0)
    fol = None
    if os.environ.get("TVTOON_FOLEY") != "0":            # the footsteps, the door, the falls - exactly on the picture
        try:
            fol = sc.foley_wav(raw.replace(".mp4", "_foley.wav"), sr)
        except Exception:
            fol = None
    if fol:
        aud_in = ["-i", audio, "-i", fol, "-filter_complex", "[1:a][2:a]amix=inputs=2:duration=first:normalize=0[a]",
                  "-map", "0:v", "-map", "[a]"]
    else:
        aud_in = ["-i", audio, "-map", "0:v", "-map", "1:a"]
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw] + aud_in +
                       ["-t", f"{d:.2f}", "-vf", f"scale={W}:{H},{colorist(raw, spec.get('look'))}"
                        f"{past_look(spec.get('flashback')) or color_script(spec.get('phase'), spec.get('look'))}"
                        f"{ghost_flicker(spec)}tpad=stop_mode=clone:stop_duration=30,format=yuv420p",
                        "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "3500k",
                        "-bufsize", "7000k", "-c:a", "aac", "-b:a", "160k", "-ar", str(sr), "-ac", "2", out],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-600:])
    return d


def still(ep, si, out_jpg, W, H):
    """one picture of a story scene (its place, people, time of day) - used where main.py needs a picture of the
    scene (the title card, the hook's backup, teasers), so no picture service is needed for the scenes"""
    import cv2
    from tvtoon import scene as SC
    base = ep["scenes"][max(0, min(si, len(ep["scenes"]) - 1))]
    spec = {"location": base["location"], "world": copy.deepcopy(base.get("world", {})), "cast": copy.deepcopy(base["cast"]),
            "vehicles": copy.deepcopy(base.get("vehicles", [])), "size": [int(W), int(H)], "fps": 24, "subtitles": False,
            "look": os.environ.get("TVTOON_LOOK") or ep.get("look") or "horror",
            "beats": [dict(b, at=0.0) for b in _setup_beats(base)] + [{"pause": 2.5, "at": 0.0, "shot": "wide"}]}
    sc = SC.Scene(spec)
    t = 1.6
    f = 0.0
    while f < t:                                               # let the springs settle (turns, seats)
        for c in sc.order:
            sc.perf[c].state(f, sc)
        f += 1 / 24.0
    cv2.imwrite(out_jpg, sc.render_frame(t), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return out_jpg


def _mood(text):
    t = str(text or "").lower()
    for words, emo in ((("scared", "fear", "terrif", "afraid", "ভয়", "डर"), "scared"),
                       (("laugh", "funny", "joke", "হাসি", "हँस"), "laughing"),
                       (("angry", "furious", "রাগ", "गुस्"), "angry"),
                       (("surpris", "shock", "amazed", "wonder", "অবাক", "हैरान"), "surprised"),
                       (("sad", "cry", "tears", "দুঃখ", "কান্না", "दुख"), "sad")):
        if any(w in t for w in words):
            return emo
    return "happy"


def poster(ep, hero, second, out_jpg, W, H, moment="", subject="center", prefer=None, bg_image=None):
    """29 Nov 2026 (owner: 'the automatic thumbnails must be made with THESE vector characters'): the thumbnail
    picture drawn by the cartoon itself - the story's own place (its painted set when it has one) and the hero (and
    the second character) BIG in the frame, with the face and gesture of the moment. No picture service, and it
    looks exactly like the video. hero / second = the story's names or cast ids."""
    import cv2
    import cairo
    import numpy as np
    from tvtoon import scene as SC
    from tvtoon import sheets as SH
    from tvtoon import puppet as PP
    cast = ep.get("cast") or {}
    ident = lambda n: (cast.get(n) or {}).get("actor") or next(
        (v.get("actor") for k, v in cast.items() if str(k).lower() == str(n or "").lower()), None) or \
        (n if n in CH.SPECS else None)
    h_id, s_id = ident(hero), ident(second) if second else None
    if not h_id:
        raise ValueError("no hero for the poster")
    scenes = ep["scenes"]
    has = lambda b, c: any(x.get("id") == c for x in b.get("cast") or [])
    order = sorted(range(len(scenes)), key=lambda i: (not has(scenes[i], h_id), not (s_id and has(scenes[i], s_id)),
                                                      not (scenes[i].get("world") or {}).get("_bg_image"), i))
    if prefer is not None and 0 <= int(prefer) < len(scenes) and has(scenes[int(prefer)], h_id):
        order = [int(prefer)] + [i for i in order if i != int(prefer)]   # (5 Dec 2026) the story's best scene
    base = scenes[order[0]]
    spec = {"location": base["location"], "world": copy.deepcopy(base.get("world", {})), "cast": [],
            "vehicles": [], "size": [int(W), int(H)], "fps": 24, "subtitles": False, "life": False,
            "look": os.environ.get("TVTOON_LOOK") or ep.get("look") or "kids",
            "beats": [{"pause": 2.0, "at": 0.0, "shot": "wide"}]}
    bg = None
    if bg_image and os.path.exists(bg_image):                    # (5 Dec 2026, owner) a painted story background
        src = cv2.imread(bg_image)                               # (a painted picture) behind OUR vector characters
        if src is not None:
            sh_, sw_ = src.shape[:2]
            k_ = max(W / float(sw_), H / float(sh_))
            src = cv2.resize(src, (int(round(sw_ * k_)), int(round(sh_ * k_))), interpolation=cv2.INTER_CUBIC)
            y0_, x0_ = (src.shape[0] - int(H)) // 2, (src.shape[1] - int(W)) // 2
            bg = np.ascontiguousarray(src[y0_:y0_ + int(H), x0_:x0_ + int(W)])
            bg = cv2.GaussianBlur(bg, (0, 0), 1.4 * H / 1080.0)
    if bg is None:
        bg = SC.Scene(spec).render_frame(1.0)                   # the place alone (BGR)
        bg = cv2.GaussianBlur(bg, (0, 0), 2.2 * H / 1080.0)      # a little depth of field behind the people
    rgba = cv2.cvtColor(bg, cv2.COLOR_BGR2BGRA)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(W), int(H))
    buf = np.ndarray((int(H), surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    buf[:, :int(W)] = rgba
    surf.mark_dirty()
    ctx = cairo.Context(surf)
    PP.SCENE_LIGHT = PP.light_for(((base.get("world") or {}).get("hours") or [[0, 12.0]])[0][1], "", base["location"])
    mood = _mood(moment)
    ges = {"happy": "explain", "laughing": "belly_laugh", "scared": "scared", "angry": "point", "surprised": "shrug",
           "sad": None}.get(mood)
    # (4 Dec 2026) subject = where the thumbnail director wants the people: the title takes the other side
    xs = {"right": (0.86, 0.64, 0.68), "left": (0.14, 0.36, 0.32)}.get(subject, (0.70, 0.33, 0.5))
    if H > W:                                                    # tall: the two stand close together in the middle
        xs = (0.70, 0.36, 0.5)
    people = [(s_id, W * xs[0], 0.86, "surprised" if mood != "sad" else "sad", None)] \
        if s_id and s_id != h_id else []
    people.append((h_id, W * (xs[1] if people else xs[2]), 1.0, mood, ges))
    for cid, x, k, emo, g in people:                             # (the second one first: the hero stands in front)
        pp = PP.make(CH.SPECS[cid]) if hasattr(PP, "make") else PP.Puppet(CH.SPECS[cid])
        st = SH.still_state(cid, pp, emo, g, 0.25 if x < W / 2 else -0.25)
        if H > W and (CH.SPECS[cid].get("animal")):             # an animal / bird at its own size, not a person's
            from tvtoon import perch as _PC
            bird_ = _PC.is_bird(CH.SPECS[cid])
            sc = H * (0.13 if bird_ else 0.26) / pp.P["H"]
            SH.draw_still(ctx, pp, st, x + (0.06 * W if bird_ else 0.0), H * (0.62 if bird_ else 0.965), sc)
        elif H > W:                                             # (15 Dec 2026) a tall cover: the whole figure,
            sc = H * 0.58 * k / pp.P["H"]                        # feet near the bottom, the face below the title
            SH.draw_still(ctx, pp, st, x, H * (0.965 - 0.03 * (1 - k)), sc)
        else:
            sc = H * 1.05 * k / pp.P["H"]                        # knees-up: the faces big
            SH.draw_still(ctx, pp, st, x, H * (1.0 + 0.30 * k), sc)
    surf.flush()
    out = np.ndarray((int(H), surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :int(W), :3].copy()
    cv2.imwrite(out_jpg, out, [cv2.IMWRITE_JPEG_QUALITY, 93])
    return out_jpg


_NAMED = [("black", (25, 20, 18)), ("dark brown", (70, 45, 30)), ("brown", (120, 80, 50)), ("tan", (190, 140, 100)),
          ("light brown", (210, 160, 120)), ("white", (240, 238, 230)), ("cream", (235, 225, 195)), ("grey", (130, 130, 130)),
          ("silver grey", (200, 200, 200)), ("red", (190, 30, 40)), ("maroon", (120, 25, 35)), ("orange", (235, 130, 40)),
          ("saffron", (240, 150, 50)), ("yellow", (240, 200, 60)), ("gold", (200, 160, 50)), ("green", (50, 130, 60)),
          ("dark green", (30, 80, 40)), ("light green", (130, 200, 120)), ("blue", (40, 80, 170)), ("navy blue", (30, 40, 90)),
          ("sky blue", (110, 170, 220)), ("purple", (90, 45, 140)), ("pink", (230, 120, 160)), ("khaki", (170, 150, 100))]


def colour_name(hexcol):
    h = str(hexcol or "").lstrip("#")
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except Exception:
        return ""
    return min(_NAMED, key=lambda kv: sum((a - c) ** 2 for a, c in zip(kv[1], (r, g, b))))[0]


def look_words(cid):
    """how ONE of our vector characters really looks, in words (for a thumbnail prompt the owner pastes elsewhere)"""
    sp = CH.SPECS.get(cid) or {}
    col = sp.get("colours") or {}
    cos = sp.get("costume") or {}
    typ = cos.get("type", "")
    body = sp.get("body") or {}
    parts = []
    age = sp.get("age")
    female = typ in ("saree", "frock") or sp.get("gender") == "female"
    child = (sp.get("heads") or 5) < 4
    noun = ("girl" if female else "boy") if child else ("woman" if female else "man")
    parts.append(("an old " if age and age >= 60 and not child else "a little " if child else "a ") + noun)
    if body.get("belly", 0) >= 0.08:
        parts.append("round-bellied, plump")
    elif body.get("shoulder", 0.7) >= 0.8:
        parts.append("broad-shouldered")
    else:
        parts.append("slim")
    parts.append(f"{colour_name(col.get('skin'))} skin")
    hair = (sp.get("hair") or {}).get("style", "")
    if "bald" in hair:
        parts.append("bald head" + (" with a small tuft" if "tiki" in hair or "tuft" in hair else ""))
    elif hair:
        parts.append(f"{colour_name(col.get('hair'))} hair ({hair.replace('_', ' ')})")
    f = sp.get("face") or {}
    if f.get("moustache"):
        parts.append(f"{f['moustache']} moustache")
    if f.get("beard"):
        parts.append("beard")
    if f.get("glasses") or "glasses" in (sp.get("accessories") or []):
        parts.append("round glasses")
    dress = {"kurta_dhoti": f"a {colour_name(col.get('kurta'))} kurta over a {colour_name(col.get('dhoti'))} dhoti",
             "shirt_trousers": f"a {colour_name(col.get('shirt'))} shirt and {colour_name(col.get('trousers'))} trousers",
             "tshirt_shorts": f"a {colour_name(col.get('tshirt'))} t-shirt and {colour_name(col.get('shorts'))} shorts",
             "saree": f"a {colour_name(col.get('saree'))} saree with a {colour_name(col.get('border'))} border and a "
                      f"{colour_name(col.get('blouse'))} blouse",
             "frock": f"a {colour_name(col.get('frock'))} frock"}.get(typ, "")
    if dress:
        parts.append("wearing " + dress)
    acc = [a for a in (sp.get("accessories") or []) if a not in ("glasses",)]
    if "shawl" in acc:
        parts.append(f"a {colour_name(col.get('shawl'))} shawl over the shoulders")
    for a in acc:
        if a in ("turban", "crown", "pagri", "topi", "cap"):
            c_ = colour_name(col.get(a) or col.get("hat"))
            parts.append(f"{'an' if c_[:1] in 'aeiou' else 'a'} {c_} {a}")
    return ", ".join(p for p in parts if p)


VECTOR_STYLE = ("flat 2D vector cartoon in the exact style of an Indian Bengali TV cartoon: clean dark-brown outlines "
                "of even thickness, smooth flat colours with one soft cel-shade, gentle volume light, simple friendly "
                "faces with big expressive eyes, about 6 heads tall, no photo-realism, no 3D render")


def poster_prompt(ep, hero, second, place="", moment="", tall=False):
    """the thumbnail prompt the owner can paste into an image tool - it describes OUR vector characters exactly,
    so his picture looks like the video (owner, 29 Nov 2026)"""
    cast = ep.get("cast") or {}
    ident = lambda n: (cast.get(n) or {}).get("actor") or next(
        (v.get("actor") for k, v in cast.items() if str(k).lower() == str(n or "").lower()), None)
    who = []
    for n in (hero, second):
        cid = ident(n) if n else None
        if cid:
            who.append(f"{n}: {look_words(cid)}")
    mood = _mood(moment)
    return (f"A YouTube thumbnail, {'9:16 tall' if tall else '16:9 wide'}, {VECTOR_STYLE}. "
            + (" ".join(f"{'Main character, big in the foreground' if k == 0 else 'Second character, a little behind'} - {w}."
                        for k, w in enumerate(who)))
            + f" Their faces show strong {mood} emotion, bright eye contact with the viewer."
            + (f" The moment: {str(moment).rstrip('.')}." if moment else "")
            + (f" Background: {place}, softly blurred, in the same flat vector style." if place else "")
            + " Bright, high-contrast colours, clean composition with empty space at the top for a title. "
              "No text, no letters, no logos, no watermark.")
