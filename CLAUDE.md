# Daily Horror Story bot - notes for Claude

## Character animation (engine 2)
Use the project skill `.claude/skills/hybrid-2d-animation/SKILL.md` for ANY of the following:
- character artwork, layers, rigs or poses;
- walk, sit, gesture or lip-sync animation;
- character framing;
- the `char_sheet`, `library_sync`, `hybrid_test` or `rig_test` modes.

Ground rules (details in the skill and `engine2/RIG_PIPELINE.md`):
- Production stays on the existing engine. `ART_MODE` stays off, and engine 2 is never enabled without the owner's visual approval.
- Never publish, never change history, schedules or the website from a test mode, and never call Cloudflare without an explicit request.
- Only the owner writes approvals (`assets/character_library/APPROVALS.json`). Technical QA is not approval.
- No secrets, tokens or personal data in the repository.

## Realistic living cartoon (owner, 6 Dec 2026)
Use the project skill `.claude/skills/realistic-living-cartoon/SKILL.md` for any animation quality work (character
acting, body movement, faces, Bengali lip-sync, camera, living backgrounds, rigging, motion continuity, rendering).

## The TV cartoon (tvtoon) is production (owner's decision, 23 Nov 2026)
- The owner decided that the horror story now comes out as a cartoon. NOTE (checked 30 Nov 2026): `horror-story.yml` now sets `ANIM_MODE: ${{ vars.ANIM_MODE || 'cartoon25d' }}` - the horror videos are made by the painted 2.5D engine (`cartoon25d.py`, 'Shot-by-Shot Painted 2.5D Engine active' in the log); tvtoon draws the horror scenes only when the repo variable ANIM_MODE=tvtoon. The cartoon bot always uses tvtoon. So tvtoon-only features (AI inspector, props, colourist, flashback, ghost VFX, colour script) reach the horror videos only in tvtoon mode.
- `tvtoon/bot.py` replaces only the scene pictures. The bot's own lines, voices, sound, subtitles, thumbnail and uploads are unchanged. A scene that fails is made the classic way.
- Voices: tests use Chirp only; the normal story mode uses Gemini.
- Approvals: the owner gave a standing approval for every tvtoon character (`tvtoon/approvals.json` `_all`). He is not to be asked again.
- The Cartoon Studio (`tvtoon/studio.py`) turns the owner's own story into a finished episode. When he gives a story in chat, run `python -m tvtoon.studio <story.txt> <out> --voice ...` and deliver `final_episode.mp4` with its reports; don't ask about agents, backgrounds or characters. On GitHub, a story uploaded to `studio/inbox/` starts the "Cartoon Studio" workflow.
- The story moves the characters (`tvtoon/actions.py`): every movement the script names is acted; talking people face each other; places have their own people by day (`tvtoon/life.py`); the cinematic look is the default (`TVTOON_LOOK=flat` turns it off).
- Night character assets (owner's schedule, 23 Nov 2026): horror 2:00 write, 4:00 mode `assets` (only the new characters: `tvtoon/prep.py` Story Scout -> Character Asset Builder, saved in `assets/tvtoon_library.json`), 9:30 run for the 2 PM video, 15:00 run for the 8 PM video. CHECKED 7 Dec 2026 from the run list: cron-job.org actually dispatches the horror runs at 02:00, 10:00 and 16:00 IST (every day since 28 Nov, on the minute); GitHub's own clocks (22:00 / 05:45 / 11:15 UTC) arrive 5-9 HOURS late and the 05:45 / 11:15 ones are skipped (repo variable BACKUP_CLOCK=0); telegram-poll's */15 clock really runs only every ~6 h. The cartoon bot: 23:00 `write` (tomorrow's 3 stories), 2:00 `assets`, 2:30 / 8:30 / 14:30 runs for 7 AM / 1 PM / 7 PM. The animation is drawn to the voices' timing, so it is made in the video run after the voices.
- Every recorded line is checked for a voice that repeats itself (`tvtoon/voicecheck.py`); the repeat is cut.
- The cartoon sister bot (Sumonsham/hindi-story-bot) uses the same engine (`tvtoon/kids.py`, `tvtoon/kidsbot.py`); keep the `tvtoon/` folder identical in both repos.
- Narration style (owner, 24 Nov 2026): `voice_style.py` measured the approved reference recordings (assets/style_sample_*.mp3) into the LOCKED `assets/voice_style_profile.json` (speed, pauses, pitch movement, sentence endings, dynamics, whispers, opening / middle / final). The narrator's Gemini direction, the pauses between lines and a gentle narrator speed change (x0.90-1.06, pitch kept) follow it; every episode gets `narration_consistency_report.json`. The presenter's own voice is NOT cloned (a real person's voice) - only his style. Rebuild only when the owner changes the reference: `python voice_style.py build`.
- Before posting (`episode_ledger.py`): the story ledger (every sentence P01.L01.S01 followed into the audio timeline), the QUALITY GATE (full decode, picture + sound, size, length vs sound, no black stretch >= 4 s - a failed video is NOT posted, `QC_GATE=0` turns the gate off) and the delivery package `work/episode_<slot>/` (story, screenplay, timelines, manifests, SEO, reports, platform-confirmed links, the 20-role production register).
- Acting audit (owner, 24 Nov 2026): nobody stands still under the narration - `scene.py _idle_acting` gives every character its own small acts (looks round, glances, folds arms, hand to chin, nods, a step and back, a frightened flinch) wherever the story gives it nothing for ~3 s (`TVTOON_IDLE_ACT=0` turns it off); a long narration line is cut wide -> medium -> two-shot; the writer's words step back / grab / cover the nose / hold the lantern / look around are acted; an outdoor place the lists do not know is never drawn as a room; fog drifts, storms flash. The heartbeat "fear meter" overlay is OFF (repo variable `FEAR_METER=1` brings it back).
- Studio polish (owner, 29 Nov 2026: "no low-effort look, a little like real people"): tvtoon puppets have nearer
  real-life proportions (`puppet.real_k`, adults ~6 heads; `TVTOON_REAL_PROP=0` = old), sloping shoulders, a draped
  shawl, a loose dhoti, a soft volume light and a contact shadow (`TVTOON_POLISH=0` / `TVTOON_SHAPE_V2=0` turn them
  off). The camera keeps headroom and never slices a person at the frame edge (`scene._clear_edges`,
  `TVTOON_CLEAR_EDGES=0`). Cartoon endings are policy-safe: no "write 1/2" or "write your name" comment asks, and a
  made-for-kids video asks nothing (`KIDS_SAFE_END=0` = old).
- Channel features (owner, 30 Nov 2026): the owner's own 2-20 s Telegram voice clips open the story (horror: any
  voice; a voice followed within 11 min (owner, 5 Dec 2026) by the text 'কার্টুন' belongs to the cartoon bot), every 3rd invented story
  happens in our own town Kuyashapur with recurring townspeople (`universe_rule`, UNIVERSE=0 off), a TRUE
  'কথকের ডায়েরি' folklore note under each story (`narrator_diary`, DIARY=0 off), `ONE_A_DAY=1` = only the 8 PM video.
  Cartoon bot: vector-drawn thumbnails, the owner's Telegram thumbnail ('কার্টুন সকাল/দুপুর/সন্ধ্যা'), a matching
  prompt in the night list, a weekly 'এভাবেই তৈরি হয় আমাদের কার্টুন' Short (MAKING_OF=0 off). The owner's switches
  are passed as repo variables in the workflow env.
- The bot's brain (owner, 30 Nov 2026): `brain.py` (same file in both repos) keeps a long memory in
  `assets/brain.json`: our own best / weakest videos (YouTube + Facebook), the words that keep returning in the week's
  most watched titles, Google search suggestions, Wikipedia folklore subjects (weekly), the video doctor's lessons, and
  a storytelling-craft playbook (max 6 rules) learnt by letting Gemini watch the first 4 minutes of one much-watched
  video a day (craft only, never plot). `brain.rule()` goes into every story brief; the daily Telegram report gets one
  line; Sundays it adds the 2 hand links (end screen of the week's best video, related video of the best Short).
  Switches: BRAIN=0, BRAIN_WATCH=0, WEEKLY_LINKS=0.
- Channel plus (owner, 30 Nov 2026): `channel_plus.py` (same file in both repos). Horror: the story's night has today's
  real Kolkata weather (Open-Meteo), Mon/Fri the written Short is the latest story's storyteller's diary, Kuyashapur
  stories get a pin on the ghost map marked as fiction (map labels say 'লোকমুখে প্রচলিত'). Both: on Saturdays the
  viewers' comments (YouTube + Facebook) give story wishes (`assets/viewer_ideas.json`, the narrator says 'আপনাদের
  অনুরোধে', never a name); a monthly report card on the 1st. Cartoon: the season in the story, 'আজকের শব্দ' line by
  the hero at the end, each main character's own day (`CHAR_DAY_STARS`). Switches: WEATHER_STORY, DIARY_SHORT,
  VIEWER_IDEAS, SEASON, WORD_OF_DAY, CHAR_DAY, MONTHLY, KUYASHAPUR_PIN (=0 off).
- Autopilot (owner, 30 Nov 2026): `autopilot.py` (same file in both repos). (1) self-healing: the workflow's failure
  step `python autopilot.py heal .` explains the error in Bengali and re-dispatches the run ONCE (input heal=1) only
  if nothing was posted (`uploaded.flag`), it was a dispatched non-test run; (2) `tvtoon/inspect_ai.py` - Gemini watches
  every finished landscape part, a severe fault -> the part is redrawn with spec `safe` (wide/two shots, no hand at
  the face, no idle acts); (3) the listening check also flags clearly mispronounced words (remade); (4) the policy
  officer wraps post_to_youtube / post_to_facebook (title, description, tags, thumbnail image); (5) line timelines
  `assets/line_timelines/<yt id>.json` + YouTube retention -> `brain.json` drop_lessons; (6) second chance: one honest
  new title for a weak video (3-7 days); (7) content gaps (Wednesdays) -> brain.json gaps; (8) Sunday week plan on
  Telegram; (9) continuity checker + `assets/continuity_bible.json` (series, Kuyashapur, recurring cartoon cast);
  (10) plain-word Telegram orders: control.py poll -> control.json "orders" (bot-state); the cartoon reads them from the
  public raw bot-state URL; used orders in `assets/orders_used.json`. Switches: SELF_HEAL, TVTOON_INSPECT,
  POLICY_OFFICER, LINE_RETENTION, SECOND_CHANCE, GAP_FINDER, WEEK_PLAN, CONTINUITY, PLAIN_ORDERS (=0 off).
- Production house (owner, 30 Nov 2026): `studio_house.py` (same file in both repos); every department logs to
  `assets/house_log.json`, the producer's call sheet heads the daily Telegram report. Writing: pitch room (3 pitches,
  best chosen, `pitch_bank.json`), showrunner (monthly season, `season_plan.json`; horror only for Kuyashapur
  stories), costume / action / lyricist (Fri, cartoon) rules, directors' meeting rules (`house_rules.json`, Sundays),
  verified policy rules (`policy_rules.json`). After writing: 5-person test audience (mends lines), leitmotifs
  (`leitmotifs.json`). Video: colour script (`tvtoon/bot.color_script`, spec phase), storyboard to the owner + Telegram
  channel teaser, title in the subtitles (`title_event`), 5-second credits clip (not black - the QC gate), licence
  ledger (`licenses.json`). Cartoon casting registry (`voice_registry.json`; horror already has
  series_voice_memory). Desks: accountant (counts only), legal status check (Mon), fans (hashed ids, monthly
  thanks), archive page `docs/library.html` (horror), policy watch (Tue): Gemini + Google Search -> the producer opens
  each source, official domains only, Gemini verifies against the page text -> only verified rules are used.
  Switches (=0 off): HOUSE (all), PRODUCER, PITCH_ROOM, SHOWRUNNER, TEST_AUDIENCE, COLOR_SCRIPT, STORYBOARD,
  LEITMOTIF, CASTING, CREDITS, TITLE_CARD, ARCHIVE, MARKETING, ACCOUNTANT, LEGAL, FANS, DIRECTORS, POLICY_WATCH;
  PRODUCTION_NAME = the house's name in the credits (default "SKS Production", the owner's choice).
- The crew (owner, 30 Nov 2026: "every one must do the WHOLE job"): `studio_crew.py` + `composer.py` (same in both
  repos). Censor board (every line, 2 rounds, strict for made-for-kids), dialogue coach (a way of speaking per person,
  rewrite + re-check), voice director (Gemini listens to the strongly-felt lines, remakes the unfelt ones via
  gemini_line, listens again; VOICE_DIRECTOR_MAX=10), subtitle editor (spelling only - write_ass already splits and
  times the pieces; SUB_NAME follows), thumbnail tester (click rate 48 h -> the kept second thumbnail, result after
  3 days, `thumb_tests.json`), 1st AD (after the night prep: every slot written / doctored / voice limit; a story with
  doctor low < 6 is written once more; cartoon: a missing story dispatches mode=write). Composer: our own raga tunes
  ('motif:<name>|mood', 'tune:<name>') through get_oneshot; leitmotifs use them; the Friday rhyme is said over a tune.
  tvtoon: colourist (lifts too-dark clips), flashback look (sepia + grain when a part tells the past), ghost VFX (fog at
  the feet, trembling light), prop master (`tvtoon/props.py`, 20 vector objects held in the hand). Cartoon mixer: the
  bed set by the voice's loudness and re-measured (horror already had it). Switches (=0 off): CREW, CENSOR,
  DIALOGUE_COACH, VOICE_DIRECTOR, SUBTITLE_EDITOR, THUMB_TESTER, FIRST_AD, AD_REWRITE, COMPOSER, COLORIST, FLASHBACK,
  GHOST_VFX, MIXER.
- Script department (owner, 30 Nov 2026, `studio_crew.py`): subject consultant (real-world details of the era /
  place / rituals / procedures, 2 rounds), clearance reader (real living people, brands, addresses, institutions in a
  bad light -> invented names, 2 rounds), punch-up writer (horror only: the 5-6 peak moments sharpened; a second judge
  keeps a new line only when it frightens more), script coordinator (`Coordinator`: every pass after writing is
  guarded - lost lines, a changed ending or >40% rewritten = the pass is undone; drafts with old->new changes in
  `assets/script_drafts/<date>@<slot>.json`, kept 14 days). Order (horror): consultant, clearance, censor, coach,
  punch-up, test audience, strict listener. Cartoon: consultant, clearance, censor, coach. Switches (=0 off):
  CONSULTANT, CLEARANCE, PUNCH_UP, SCRIPT_COORDINATOR.
- Video upgrade (owner, 2 Dec 2026; video only - the story, the voices and the schedule untouched):
  tvtoon: `tvtoon/flight.py` (the sky is its own place `sky` with clouds streaming past; take-off / flying pose /
  landing / hovering from the story's words; TVTOON_FLIGHT=0), `tvtoon/director_ai.py` (the AI scene director: Gemini
  reads each part and adds the body acts and hand gestures the word lists missed; TVTOON_AI_DIRECTOR=0; talk hands
  from the words, TVTOON_TALK_HANDS=0), new hand shapes + jointed fingers + living fingers (TVTOON_FINGERS=0), the feet
  line read from each painting (`paintbg.floor_line`, measured + Gemini, TVTOON_FLOOR=0 / TVTOON_FLOOR_AI=0).
  Horror 2.5D: `depth25d.py` - a real depth map per painting (MiDaS small ONNX, MIT, cached by the workflow in
  ~/.cache/sks_depth; fallback without it), depth parallax, depth fog, light rays, the character's floor + wall shadow
  (person-shaped cut-outs only), camera jolt + light tremble on thumps in the sound, heartbeat edges on frightened
  lines, a dip to dark into a frightening close-up. Switches C25D_DEPTH, C25D_FOG3D, C25D_RAYS, C25D_SHADOW,
  C25D_SOUNDFX, C25D_FEAR, C25D_DIP (=0 off). QC gate (episode_ledger) also checks the frame rate, a frozen picture
  >= 20 s and a sound drop-out >= 8 s (QC_DEEP=0 = only the old checks).
- The owner's own voice (owner, 2 Dec 2026, confirmed "Haa, banan"): `owner_clone.py` (same file in both repos). The
  opening line and the goodbye are spoken by the normal voice system as before, then ONLY those lines get the owner's
  tone colour (OpenVoice V2 converter, MIT, CPU; model from the official HF page, cached ~/.cache/sks_openvoice; his
  voice print from HIS OWN Telegram clips only, never stored in the repo). ON by default since 5 Dec 2026 (OWNER_CLONE=0 off);
  horror mode `clone_test` sends him before/after samples on Telegram (nothing posted). Any failure = the bot's own
  voice. Policy: YouTube lists cloning one's own voice for voice-overs as minor (the bot already sets
  containsSyntheticMedia); Meta asks a label for realistic AI voices - a video that used it says so in the description.
- Thumbnail art director (owner, 4 Dec 2026): `thumb_director.py` (same file in both repos). Gemini reads the story
  (the ghost as told, the most gripping moment, the place); six choices (picture style, camera, palette, title place,
  letter look, frame effect) + the tall title place come from the video's date@slot so consecutive videos share
  NONE of them (repeat only after ~72 000 videos; same story = same design in the night list, the morning picture
  and the run). No red anywhere (palettes, prompts, red in the picture turned to the palette colour). Horror: a ghost
  always, the story's TITLE always on it (both bots now write the title). 16:9 and 9:16 have their own layouts;
  the second (B) thumbnail = the next design, title mirrored with the picture. The Telegram / ChatGPT prompt has the
  same design AND the title to write on the picture. extras.title_poster(design=...) draws it; the cartoon's own
  drawn picture puts the people where the design leaves room (tvtoon/bot.poster subject=). THUMB_DIRECTOR=0 = old
  formula, THUMB_DIRECTOR_AI=0 = no Gemini reading.
- Monetisation + growth (owner, 5 Dec 2026, "very strictly"): `monetize_gate.py` (same in both repos) - the last
  check before posting: honest labels (AI label, AI note), originality vs the last 60 summaries, title / description
  / tags (Gemini, mended once, checked again), the first 7 s + 14 moments + both thumbnails looked at against YouTube's
  advertiser-friendly rules (kids rules for made-for-kids); bad moments blurred, a bad thumbnail remade softer with the
  next design; still failing = NOT posted (policy_block.flag, Telegram note, self-heal skips it). MONETIZE_GATE=0 off.
  Thumbnail auto-repair (owner, 6 Dec 2026, after a block for 'a person hanging'): a flagged thumbnail is remade up to
  TWICE by the bot (horror `_remake_thumbs(rnd)`: 0 = a NEW story picture with the strict prompt, 1 = the place, mist
  and a light with nobody in it; a story frame darkened if no picture can be made), even when the owner's Telegram
  picture was the one flagged. thumb_story never lets hanging / noose / dangling feet / suicide into a prompt.
  The censor board's rubric carries the official categories (first 3 lines fully clean). Facebook originality:
  `reel_ok` / `reel_note` in extras.fb_post_reel - the same Reel (frame hashes) is never posted twice, a reused
  caption gets its own first line (assets/reel_ledger.json, REEL_ORIGINAL=0 off). `story_variety.py` - every story
  its own shape from date@slot (form, haunting, place, time, hero, turn, ending; cartoon: form, value, place, fun,
  ending), consecutive stories share none (STORY_VARIETY=0 off). `growth.py` - Reels / teasers open on the most
  striking frame (TEASER_STRIKING=0 off); the video's first part never fades in from black and its first 1.5 s are a
  little brighter (FIRST_FRAME_BRIGHT=0 off); the full-story link comment under the Reel waits until both are live.
- The owner's own intro video (owner, 5 Dec 2026): after the night title list he may send a ~16 s video of himself
  (made 16:9) on Telegram with '1' / '2' as caption or as a text within 11 minutes (`intro_video_inbox`, ids only in
  `assets/owner_voice/intro_video.json`). `add_owner_intro` (main.py) + `owner_intro.py` put it at the very start:
  YouTube gets the 16:9 film, Facebook's 9:16 film gets the same clip big in the middle over a blurred copy; the
  timeline (chapters, Reels, retention) moves with it; the QC gate counts it. Max 30 s kept; black letter-box bars are cut; our own soft music (composer.py drone + bansuri, different per
  slot, ducked under his voice) plays behind him (OWNER_INTRO_MUSIC=0 off). With every story in the night title list the bot sends the words for his intro
  (`intro_script`: 18-26 words, hook first, no spoiler / true-story claim / like-comment ask) + a scene idea.
  OWNER_INTRO=0 off.
  ORDER (owner, 5 Dec 2026): the story's most frightening 10 s (`owner_intro.hook_start`: loudest sudden moment,
  not the first minute, not the last quarter; `cut`) -> his intro -> the story (INTRO_HOOK=0 = no hook). When his
  intro video is there, his generic greeting voice clip is left out of the start (his story-specific words stay).
  The owner's tag window after a voice / photo / video is 11 minutes (was 10), both bots.
- Story-aware thumbnails (owner, 5 Dec 2026, two master prompts): `thumb_story.py` (same file in both repos) under
  thumb_director: Gemini reads the COMPLETE story -> Story Visual Blueprint (subject, people with gender/age, place,
  mystery, symbol, object, atmosphere, emotion, episode, 3-5 real candidate scenes scored with the prompt's weights)
  -> best scene; picture prompt = story facts + style + strict negative block (horror blood-free: gore words turned
  into atmosphere; cartoon: 2D TV style, identity lock); the exact title set by OUR typesetter (never painted);
  quality loop `TS.run` (technical + Gemini 10-point score, < THUMB_MIN 6.5 -> better prompt, max THUMB_TRIES 3
  pictures, every attempt kept, thumbnail_report.json, assets/thumb_versions.json). The owner's NO-RED rule wins
  over the prompt's 'red light'. The PLACE word of the title (`TS.place_word`: 'কলকাতার' in 'কলকাতার উলুমেরিয়া')
  is drawn bigger (own line x1.4, or same line x1.35, or at least gold) in bright gold with a glow; the ChatGPT
  prompt asks the same (THUMB_PLACE_BIG=0 off). Switches THUMB_STORY=0, THUMB_QC=0. Picture model: the first
  picture of a video = Lucid Origin (only ~2 free a day), retries = FLUX.2 klein. CARTOON (owner, 5 Dec 2026):
  Cloudflare FLUX.2 paints the story's own place as an EMPTY 2D background (`thumb_bg_prompt`) and OUR vector
  characters are drawn in front (`tvtoon/bot.poster(bg_image=, prefer=best scene)`); attempt 3 = the scene's own
  drawn set (THUMB_CF_BG=0 = no painted background).
- Character look v3 (owner, 5 Dec 2026: "below average ... natural human, no visible cut parts"): tvtoon/puppet.py +
  profile.py `STYLE_V3` (TVTOON_STYLE_V3=0 = before): natural proportions kept (real_k unchanged); clean faces (no
  under-eye lines, a short light lower lid, soft round cheeks instead of cheek lines, a smaller iris so the eye white
  shows, a second catch-light, no pale nose stroke); smaller hands; sturdier neck; thinner inner line; the shirt
  falls straight (no low pillow belly); the SHOULDER SEAM is painted over inside the body (`Puppet._blend_shoulder`,
  profile too); profile: a real body depth (no 'backpack' torso), a thicker neck, a bald man's side fringe drawn as
  hair behind the ear.
- Living painting + animation-ready stories (owner, 5 Dec 2026: "chul urbe, pukurer jol norbe, haoa debe, gaach
  dulbe - golpo onujayi"): `tvtoon/livebg.py` finds the leafy parts and the water of each painted set once (colour +
  place; the sky's blue never counts) and every frame sways the leaves (slow sway + flutter) and ripples the water
  (+ scattered glints) with the SAME camera matrix (TVTOON_LIVE_BG=0 off). Wind = the scene's `nature.wind`
  (calm 0.2 / breeze 0.6 / strong 1.0 / storm 1.35 -> world `_wind`) or the story's words (`wind_from_words`); hair
  and cloth already follow Scene.wind. Cartoon writer prompt: every character has `behaviour` (how it moves, habits,
  gestures -> the AI scene director), every scene `nature` (time, weather, wind, water, trees, things that move ->
  the painting prompt via `nature_words`) and `blocking` (who starts where, moves where, faces whom -> the director).
- Real 2.5D depth (owner, 6 Dec 2026: "2.5D cartoon ... camera nolle gaach nore na"; the PC studio is paused, GitHub
  automation stays): `tvtoon/depthpar.py` - a depth map per painted set (MiDaS small via onnxruntime, cached
  ~/.cache/sks_depth in both workflows; fallback depth without it); as the camera moves, near trees/bushes slide
  faster than the mid-ground and the far hills/sky hardly move; the move fades out at the frame sides (no edge
  streaks). TVTOON_DEPTH=0 = the old flat slide.
- The place lives on its own (owner, 6 Dec 2026: "sudhu camera movement noi, originally jeno nore"):
  `tvtoon/ambient.py` - drawn flocks of birds cross the sky (flap + glide; a horror night gets bats; never in close
  shots), rings open on the painting's pond (+ now and then a fish's splash), butterflies by day; livebg's leaves now
  sway in rolling gusts with the tree tops bending more than the bushes. TVTOON_AMBIENT=0 off.
- Rounded, lit characters (owner, 6 Dec 2026: "character gulo realistic korun"): `tvtoon/shade3d.py` - each puppet
  is drawn on its own canvas (`scene._draw_shaded`), every area closed by the parts' own outlines (not the thin face
  lines) gets a soft round relief lit from the sun's side in the scene's light colour (sheen + form shadow + a light
  shadow where parts meet). Ghosts are left as before. TVTOON_SHADE3D=0 off.
  Cinematic finish (owner, 6 Dec 2026: "fully realistic cinematic"): the parts' outlines take a deep shade of their own
  colour instead of black (TVTOON_SOFT_LINE=0 off) and the place's light wraps a few pixels round each character's
  edge (TVTOON_LIGHT_WRAP=0 off). The owner stopped the PC studio for good ("ami r pc chalabo na"): everything runs on
  GitHub; `studio_pc/` in the cartoon repo is unused.
- Story + voice fixes (owner, 6 Dec 2026: "kotha ketey jachhe ... 2 to gemini key alternet ... golpo compact ... story
  teller gola vari ... sohorer name highlight"): (1) `_post_watch` - a writing request refused for the DAY on one key
  goes at once to the other key(s) (`KEY_DAY_OUT` per key+model); a model is skipped only when every key has used
  it; (2) extras voice batches: a cut that would drop > max(2.5 s, 25%) of a recording is recorded once more instead
  (TTS_DROP_RETRY=0 off); a line remade by the voice check is twice-checked WITH its neighbours and the whole
  story once more at the end (TWICE_FINAL=0 off) - lines were heard twice; the other key answering 400-404 for a
  model is never asked for it again and the caller gets the limit answer (next model); (3) the storyteller: NO pitch shift (the owner heard it as robotic, 6 Dec evening) - a warm EQ
  (bass shelf + a little less 3.4 kHz, NARR_WARM=0 off) and the deep-voice direction; NARR_DEEP=<semitones> only by hand; (4) STORY_STRENGTH 10-13 (compact, line-to-line, thrill, characters speak their own
  words) + the editor may cut decoration (accepts >= 82% of the words); (5) the thumbnail always carries the town's
  name, big and gold: when the title names no place, the story's district goes in front ('জলপাইগুড়ির ...').
- Daily web story + pro self-repair + Shorts (owner, 6 Dec 2026): (1) the 8 PM story is a reported West Bengal
  account found on the web every day (Google search grounding: news, books, Wikipedia, documentary / news videos -
  facts only, our own characters; DAILY_WEB_STORY=0 off) unless that day's 2 PM story already was one; labelled
  'লোকমুখে প্রচলিত', never 'সত্য ঘটনা'. (2) `autopilot.heal_plan`: the second try switches OFF only the optional extra
  that broke (the traceback's own files, then Gemini reading the error + the log tail `run_log_tail.txt` against
  `HEAL_SWITCHES`; never QC_GATE / MONETIZE_GATE / POLICY_OFFICER / CENSOR); dispatched as heal="1:SWITCH,..." and
  the workflow exports SWITCH=0 for that run (both repos). (3) The Short / trailer opens on the story's ghost with the
  hook line big at the top (`_ghost_hook_card`, also the ghost at the end; SHORT_GHOST_HOOK=0 off).
- Craft school (owner, 6 Dec 2026, a STRICT rule: "sob golpo ek rokom ... prottek din ... sikhbe, skill save korbe,
  sei vabei golpo banabe"): `craft_school.py` - once a day (daily monitor, or at story time) TWO sources in rotation
  (a classic writer's story via Google, Google craft articles, a Wikipedia narrative-technique article, how the
  best Bengali audio narrations are told) -> Gemini distils 2-4 SKILLS each (kind: plot / structure / opening /
  suspense / twist / dialogue / atmosphere / delivery / ending; HOW only, never a plot, name or sentence) ->
  saved for good in `assets/craft_skills.json`. Every story gets its own 5 skills (least used, never the last 6
  stories' ones) as "TODAY'S CRAFT - A STRICT RULE" in the writer's brief; `uses` remembers which. CRAFT_SCHOOL=0 off.
  Cartoon too (6 Dec 2026): `craft_school.py` is the same file in both repos (bot="cartoon" studies children's
  storytellers: Upendrakishore, Sukumar Ray, Thakurmar Jhuli, Gopal Bhar, Panchatantra, Jataka, Aesop...); the 7 PM
  cartoon grows from a real Bengal folk tale found on the web (`web_seed`, DAILY_WEB_STORY=0 off); cartoon
  STORY_STRENGTH 9-11. Skills of stories far above / below the usual views are re-weighed (`credit_from_history`).
  Cartoon voices: Google's voice day (13:30 -> 13:30 IST) holds the 7 PM, 7 AM and 1 PM videos (~36 requests); each
  video now keeps its FAIR SHARE (left / videos still to come) with fuller requests (VOICE_FAIR_SHARE=0 off) - the
  1 PM video used to stop with no voice left. The cartoon keeps ONE free TTS key (Google's rules).
- Ghost voice + picture inspector (owner, 6 Dec 2026 evening): the ghost's voice ONLY from its reveal (story's
  ghost_reveal / first laugh or jump scare; unknown = from 60% of the story, GHOST_FROM_START=1 = old) and with NO echo
  (deeper + a dark under-voice + a thin cold breath; GHOST_ECHO=1 = the old echo chain) - echo made words unclear.
  `picture_inspector` (main.py): Gemini looks at every new scene picture against the moment (people: number, gender,
  age, clothes; place / time / objects; hands, fingers, arms, legs, feet; absurd things; words) - score < 6.5 with
  faults -> made ONCE more with the faults named, the better kept; max PIC_RECHECK_MAX=12 remakes a video
  (PIC_RECHECK=0 off).
- No echo + content fixed (owner, 6 Dec 2026): no voice gets an echo / room sound (the ghost's mix reverb only with
  VOICE_ROOM=1; every TTS direction asks for a dry close recording, `extras.DRY_VOICE`, both repos). A story from a
  reported account keeps its content exactly (TRUE_WEB_RULE "THE CONTENT IS FIXED"); `fact_keeper` reads the
  finished story against `STATE["web_report"]` and mends only contradicting lines (FACT_KEEPER=0 off); craft skills
  and the cartoon's web seed change only HOW a story is told, never what it is about.
- Cinema school (owner, 6 Dec 2026: "cinematic skill"): `craft_school.py` school="cinema" - once a day 2 sources
  (film-makers / animators' techniques via Google, Wikipedia film-craft articles, craft articles, YouTube channels)
  -> picture SKILLS (camera / lighting / colour / composition / editing / sound) in `assets/cinema_skills.json`;
  every video gets its own 4 (`cinema_rule`): horror -> `CINEMA_NOTE` in every picture prompt (`set_cinema`, the
  prebuilt shots too - which now also get the `picture_inspector`); cartoon -> every painted set's prompt (kept bright
  for children). CINEMA_SCHOOL=0 off.
- The horror picture comes alive (owner, 6 Dec 2026: "horror video animation aro realistic"): `alive25d.py` in
  cartoon25d.render_frame_25d - the painting's leaves sway in rolling gusts (tops more than bushes), its water
  ripples with glints and rings, the cut-out person breathes and sways from the feet up (no stiff sticker), birds by
  day / bats at night cross the sky (tvtoon/ambient, never in a close-up). Masks once per painting; ~+40 ms a frame.
  Switches (=0 off): C25D_ALIVE (all), C25D_LEAVES, C25D_WATER, C25D_BODY, C25D_SKY.
- The painted person acts + no vector horror (owner's master prompts, 7 Dec 2026): `alive25d.body` - breathing
  (calm ~15/min, frightened ~30/min and deeper), weight sway, the HEAD's own tilt/turn on the voice's stresses, slow
  looks in silence, pulled back + trembling in fear, the JAW opening with the voice (only when a face is found and big
  enough, never in silence; C25D_JAW=0 off), legs/hips swaying in step with shoulder counter-swing; walking / running:
  the camera TRACKS the person (the background moves, the person no longer slides across; C25D_TRACK=0 = old).
  The horror video never uses the drawn puppet engines: ANIM_MODE tvtoon / cartoon / cutout -> the painted 2.5D engine
  unless HORROR_VECTOR_LEGACY=1 (no silent fallback). Limits (honest): one painted picture per shot - real walking legs,
  turnarounds and drawn mouth shapes would need many more free pictures per character than the daily free limit.
- Production desk (owner's final master prompt, 7 Dec 2026: premium horror on GitHub Actions + Cloudflare Workers AI,
  PC off, run from Android): `prodreport.py` - every Cloudflare picture request is counted (model, account 1/2,
  ok / error class auth / quota / rate / unsupported_model / safety / api) in `assets/cf_usage.json` (14 days, no
  prompt, no key); a rate / server error gets at most 2 short waits, a refused key moves to account 2, 4006 as before
  -> account 2 -> Agnes; daily safety budget CF_DAILY_BUDGET (default 90, both accounts) - past 85% the optional
  picture-inspector remakes stop (the story's own pictures never). Workflow step "Check the Cloudflare keys" (token
  verify only, prints ok / auth failed). Every finished or gate-stopped video gets `work/production_report.json/.md`
  + `work/contact_sheet.jpg` (12 frames), uploaded with the subtitles in the run's artifact. Secrets are named
  CF_ACCOUNT_ID / CF_API_TOKEN (+ _2). Switches: PRODUCTION_REPORT=0, CF_LEDGER=0.
- Bengali-only dialogue (owner, 7 Dec 2026): a character speaks Hindi-mixed Bengali ONLY when the story itself says
  he / she is not Bengali (`explicitly_non_bengali`: Marwari, Bihari, Punjabi, 'অবাঙালি'...; jobs and surnames no
  longer count); a stranger / ghost / unknown person speaks natural Bengali. `bengali_purity_pass` rewrites a Bengali
  speaker's line with 2+ Hindi words in Bengali script ('উসকে বাদ ... যব রুপেয়া') once, same meaning
  (BENGALI_PURITY=0 off). Writer prompt + voice direction follow the same rule.
- Face + body acting (owner's master prompts, 7 Dec 2026) - BUILT, TESTED (PARTIAL), **ON in production by the
  owner's direct order** ("sob chalu korun r push korun eta amar order", 7 Dec 03:22): the workflow passes
  `C25D_ACT: ${{ vars.C25D_ACT || '1' }}` (repo variable C25D_ACT=0 = off) and caches ~/.cache/sks_act; render cost
  measured ~+11% (12 s clip: 60.8 s vs 54.8 s). LBF needs opencv-contrib (not installed in CI) -> 5-point faces there. `act25d.py` (faces once per painting: YuNet + OpenCV LBF 68 points +
  MediaPipe Pose ONNX from OpenCV Zoo via onnxruntime, `vendor/opencv_zoo` Apache-2, models cached
  ~/.cache/sks_act; orientation first - front / three-quarter / side profile (visible eye behind the nose, silhouette
  lip line, jaw hinge) / skull (jaw only); blink = the painted lid slides down, gaze, brows, fear / anger (widen,
  squint, lip press), mouth A / O / closed with a dark inside only for a closed painted mouth; confidence by face
  size; speaker found by name via the cast sheet, unsure = no mouth moves; body: RBF warp from the pose handles).
  `lipsync_bn.py`: Rhubarb Lip Sync phonetic (MIT, downloaded once) + Bengali vowel colour, or Bengali text + voice
  energy; narration never moves a mouth. Tests: `face_matrix.py` (PASS / PARTIAL / FAIL / N/A by measured face
  regions), `facial_test.py`, `acting_test.py`, workflow mode `acting_test` (nothing posted). Honest state: PARTIAL -
  see the owner's animation_qa_report (blink smear, side-profile O, subtle emotions on small faces, up-looking
  faces untested). Backup branch before this work: `backup-before-acting-2026-12-07`.
- Floating + double-image fix (owner, 7 Dec 2026) - VERIFIED and APPROVED by the owner ("Ok. Yes", 7 Dec 03:00):
  ON in production - the workflow passes `C25D_LOCK: ${{ vars.C25D_LOCK || '1' }}`; repo variable C25D_LOCK=0 = old
  look (`cartoon25d._lock_on()`; outside the workflow unset = on only together with C25D_ACT=1).
  Root causes found frame by frame: the cut-out person had its own camera (2-7% extra zoom growing through the shot,
  +28% extra pan, a whole-picture bob / scale / rock while speaking and at rest) -> feet up to 40 px off the painted
  ground; and a 6-frame crossfade between two framings of the SAME painting showed the person twice. With the lock
  the person gets exactly the camera + depth-parallax of the ground under its feet (story motions like recoil /
  tremble / ghost float still added) and a change between framings of the same painting is a clean cut (new
  paintings still crossfade). Measured: 0.0 px off the ground and 0 double-image frames in all tests
  (`stability_test.py`, `ghost_test.py`; `cartoon25d.TRACE` records every frame's transforms; meta `force_shot`
  forces a camera move, kind `static` for tests). Cloudflare: failover note on Telegram when account 2 takes over,
  Agnes counted in `assets/cf_usage.json` as 'agnes'; `tests/test_cf_failover.py`. Real walking / running / turning
  are NOT supported by one painted picture per shot (would need 4-8 full-pose pictures per character).
- REAL walking test (owner, 7 Dec 2026 03:31: "the woman appears almost frozen ... fix the actual locomotion"):
  `walkcycle.py` + workflow mode `walk_test` - 8 COMPLETE walk-cycle pose pictures of the character (FLUX.2 klein with
  her own cut-out as the reference image; made ONCE, cached in assets/walk_poses/<shot>/), cut out, identity-checked
  (costume colours vs the reference), `leg_check` (the lower 35% of the silhouette must change between phases - a
  frozen pose = FAIL), walking across her own inpainted painting at her stride's speed with a contact shadow; full-body
  + feet close-up + pose sheet + locomotion_qa.json to Telegram. Not posted. Cost: 8 Cloudflare pictures once.
  PRODUCTION (owner's order "apni jog korun ... final video te dekhe nebo", 7 Dec 03:45): ON (HORROR_FULL_BODY_ANIMATION,
  =0 off). `main._walk_prepass` before the clips: the paintings shown during walk / run lines get a pose pack
  (`walkcycle.prepare_pack`: only a single full-figure person, feet inside the picture; 8 poses in the owner's
  8-frame order 1 left planted ... 8 weight left; identity + leg checks - a failed check = the usual scene); at most
  WALK_MAX_SETS (2) new packs a video and never past the picture safety budget; `cartoon25d._walk_layer` draws the
  pose of the moment travelling at her stride's speed (no fake bob / camera track then).
- Walk engine v2 (owner's 8-pose master prompt, 7 Dec 2026) in `walkcycle.py` (no new engine): `split_sheet` (pose
  sheet -> single poses, any count; incomplete / duplicate / distorted flagged), `load_common` (one common scale),
  `order_cycle` (the loop with the smallest silhouette change; file order kept within 8%), `consistency` (head / body /
  feet bands vs the pack median, WALK_CONSIST_MIN 0.75 - a pose that differs = the pack is NOT used), optical-flow
  in-betweens (`inbetween`: DIS flow, short blend window, the head never cross-fades; warp error > 34 or overlap < 0.7
  or ghost > 0.12 -> a clean cut), planted-foot ground lock (`support_steps`: even body speed from the measured foot
  steps), light matched to the painting, `frame_layer_v2`: she walks at most 60% of the width around her painted spot
  and then STOPS on a key pose (never slid / slowed / scrolled). Directions ltr / rtl only (mirror); toward / away from
  the camera NOT supported. Settings: HORROR_WALK_ENABLED / _FPS / _SPEED (slow|normal|fast) / _INTERPOLATION /
  _GROUND_LOCK / _DIRECTION (auto|ltr|rtl) / _POSE_COUNT / _MAX_TRAVEL / _FACING. walk_test also renders v2 from the
  cached poses (no Cloudflare). First real pack (assets/walk_poses/shot_03_00): legs move, measured planted-foot
  slide mean ~1.2 px/frame, but 5 of 8 poses differ in face / feet (shoes) -> production rejects that pack.
- Walk v2 identity + long-line fix (owner, 7 Dec 2026 09:37): `identity_gate` rejects a pose BEFORE the cycle is built
  when its face / hair, clothing or feet band differs (WALK_CONSIST_MIN), its body proportions differ (>20%), its
  costume differs from the painted person, or the vision judge (production: Gemini `_vision`, `JUDGE_PROMPT`, free)
  says another face / hair / outfit, distorted, or another FOOTWEAR than the character's (the reference's, else the
  majority; barefoot never becomes shoes). Fewer than HORROR_WALK_MIN_POSES (6) left = no walking, reason logged.
  (HORROR_WALK_GATE=0 only in the engine tests.) The cached shot_03_00 poses: only 2 of 8 pass -> no walking for her.
  `pin_feet`: each cycle frame is placed so the foot on the ground stays put (most frames 0 px; the pictures' own
  mismatches stay as a few 20-55 px re-pins); in-betweens re-grounded (feet off ground 15 -> 4 px). `Walker`
  (cartoon25d._walk_layer, one per clip process): `plan_line` fits the pace to the line (down to
  HORROR_WALK_MIN_PACE 0.6), she sets off from her painted spot toward the larger space, eases in from 35% speed and
  stops ON a contact pose; when the middle 60% is used up she WALKS IN PLACE (legs / arms go on, never frozen); after
  a walk line she stands where she stopped, settling + breathing, and the next walk line starts from there (turns
  round when no room ahead). Tests: `walk_long_test.py` (30 s, 60 s, long line, walk-stop-walk, ltr, rtl; walk_test
  mode runs it). Honest limits: in-place on a still painting = the feet slide against the floor (a treadmill) - real
  tracking would need a wider painting; toward / away from camera not supported.
- Walk production gate (owner's final production fix prompt, 7 Dec 2026 15:25): `walkcycle.production_gate` - Gemini
  Vision looks at EVERY pose on its own next to the master reference (one request per pose; 9 points: face, hair/bun,
  saree, blouse, proportions, legs/feet, footwear, style, distortion; one footwear for the character); no key / no
  answer = verification UNAVAILABLE = nothing approved; partial answers = those poses unverified. Local colour /
  proportion checks are reported SEPARATELY ("local_heuristics"); a pose passes only when both pass; >= 6 of 8 =
  approved. Report numbering: pose_number 1-based (file 00_1_... = pose 1), index 0-based. Then `best_continuous`:
  the passing poses (or the best subset >= 6) must make a CONTINUOUS walk - planted foot max <= 20 px, p95 <= 10,
  mean <= 3 at every frame change, and one cycle must carry her >= 0.35 body heights forward (marching on the spot is
  not walking) - else no walking. `master_reference` (master.json + master_reference.jpg, Gemini description incl.
  footwear) goes into every pose prompt; without Gemini no pose picture is made (no wasted credit).
  `regeneration_plan` lists what new pictures would be needed (never generated without the owner's yes). The
  engine-test path (`prepare_pack(engine_test=True)`, walk_long_test --gate-off) marks the pack `engine_test` and
  `cartoon25d._walk_layer` refuses such a pack unless WALK_ENGINE_TEST=1 (tests only). No instant flip round: with no
  room ahead she walks in place. walk_test with input character=gate = only the production gate on the cached poses
  (Gemini, Telegram, nothing generated / posted).
  COST RULE (owner, 7 Dec 2026 15:25: "do not spend Cloudflare image-generation credits without my explicit
  approval"): new walking pose pictures are made ONLY with the repo variable HORROR_WALK_GENERATE=1 (workflow default
  0) - otherwise only already-made poses can be used, so production walks only when approved poses exist. First real
  Gemini verdict (walk_test character=gate, run 47796120997): reference barefoot; poses 1, 4, 5, 8 sandals, 7 heels;
  2 and 6 passed Gemini but failed the local face/hair + proportion checks; only pose 3 passed both -> 1/8 -> static.
- Strict pose generation (owner's master prompt, 7 Dec 2026 16:06: "the goal is not 8 pretty pictures - 8 realistic,
  continuous walking poses of the SAME woman"): `walkcycle.generate_strict` - Gemini writes the Character Identity
  Specification first (no Gemini = nothing generated); the 8 poses are made one by one as consecutive frames with up to
  3 reference images (FLUX.2 klein input_image_0..2, each <= 504 px: the master, frame 1, the previous frame), the
  full spec + the absolute BAREFOOT rule in every prompt; Gemini checks each pose at once; a failed pose is remade
  only within the owner's retry budget (default 0). `walk_generate.py` = Stage A (production_gate, barefoot required)
  + Stage B (best_continuous, the PRODUCTION renderer, measured slide / off-ground / frozen frames, Gemini looks at
  the rendered MP4 for identity drift) -> one of APPROVED FOR PRODUCTION / REJECTED — IDENTITY / FOOTWEAR / WALKING
  CONTINUITY / FOOT CONTACT FAILURE / GEMINI UNAVAILABLE; files character_identity_spec.json,
  walking_pose_validation.json, walking_continuity_qa.json, walking_preview.mp4 (kept in
  assets/walk_poses/shot_03_00_v2/). Run ONLY with the owner's yes: dispatch mode walk_test, character
  `generate` (or `generate+N` = up to N remakes) -> the workflow sets HORROR_WALK_GENERATE=1 for that run. Walking
  pose pictures use Cloudflare only (never Agnes - it takes no reference picture). Production (HORROR_WALK_GENERATE=1)
  uses the same strict generator for new poses (HORROR_WALK_RETRIES, default 0).
- Hook line + fixes (owner, 10 Dec 2026: "Thumbnail e hook line ta likhen tar niche likhben golper title"): both bots'
  thumbnails (thumb_director.render hook=, via extras.THUMB_HOOK) carry the HOOK LINE on top (bright white, smaller)
  and the story's title under it. `thumb_story.hook_line`: Gemini copywriter writes 5 hooks from THIS story + a
  5-viewer panel scores them (off-story / dishonest dropped; no title repeat, no 'সত্য ঘটনা', no like/subscribe, no
  gore / suicide words, no emoji); fallback = the writer's thumbnail_text / tagline (whole clause only).
  THUMB_HOOK=0 off. Same thumb_story.py / thumb_director.py in both repos. Also: the owner-voice install step ran
  never (`vars.OWNER_CLONE != '0'` is false for an UNSET variable) -> `format('{0}', vars.OWNER_CLONE) != '0'`;
  render_clips no longer drops ALL clips to simple motion when one long acting clip passes 15 min (stall = no clip
  finished for CLIP_STALL_MIN 40 min; a failed clip is made again alone); cartoon character Short: beats of
  characters not in the Short are dropped (crashed with 'acts').
- Birds + casting + sound fixes (owner, 10 Dec 2026 evening: "pakhi ghoreo urche ... meyer gola but chele te
  bolche"): birds / bats / butterflies fly only under OPEN SKY (`tvtoon/ambient.open_sky`: indoor kinds / words =
  never; the painting's top quarter must be >= 30% sky with >= 12% real blue / night-blue - a white wall or red
  curtain is not sky; tvtoon scene + horror alive25d, `L["place"]` from the clip meta). CASTING CHECKER
  (`tvtoon/prep.costume_wrong` + `audit_library`): a woman is never drawn in a man's dhoti-kurta / shirt (Ahalya,
  Ma Kali read as men with a woman's voice), a youth / god >= 15 never in a small boy's t-shirt + shorts (Lakshmana,
  Arjuna, Vishnu were); new designs that break it are redrawn; `_base`: a young man / god = dhoti-kurta grown body, a
  woman = saree unless salwar / modern words. 14 wrong library characters taken out (4 redrawn now, the rest at the
  next asset run). Freesound: SOUND_BAN on names + tags in both bots ('Hush Rachel Orgasm' had been used in a kids'
  cartoon); the cartoon's sound must also NAME what was asked.
- Horror thumbnails that read as HORROR (owner, 11 Dec 2026: "horror story seta toh manush bujhtei parche na ...
  dekhei manush click kore"): thumb_director H_STYLES / H_CAMERAS / H_PALETTES are now all dark, ghost-dominant
  (no sunny yellow / comic / watercolour looks; the ghost's face big in every camera); `thumb_story.HORROR_GENRE`
  goes right after the style in every horror picture prompt (never cut by the 1990 limit): the ghost big and close,
  its face clearly supernatural, a terrified face near, low-key light, one cold light, mist (HORROR_GENRE=0 off);
  `horror_grade` (deep blacks, cold tint, less colour, vignette round the subject; dark pictures lifted only to 72,
  HORROR_GRADE=0 off); a 'ভূতের গল্প' badge in a free corner (HORROR_BADGE=0 / HORROR_BADGE_TEXT); the quality
  check scores reads_as_horror_at_a_glance (<= 4 -> score <= 5.5 -> a new picture).
- ULTIMATE MASTER PROMPT (owner, 11 Dec 2026, "eta ager sathe add korun r push korun"): audit in
  `PRODUCTION_SYSTEM.md` (every module -> its file, honest limits). New: `originality.py` (local story DNA ledger
  `assets/story_dna.json`: summary / opening / ending / reveal / lines / ghost / names / concept; "repeat" -> the 1st
  AD writes the story again once; posted self + series people ignored; ORIGINALITY=0 off) and three thumbnail
  concepts (`thumb_story.CONCEPTS`: A main, B = the second thumbnail's OWN picture when > 20% picture budget is left
  (THUMB_CONCEPT_B=0 = mirrored), C = prompt in work/thumbnail_concepts.json). Backup branch
  `backup-before-ultimate-2026-12-11`.
- Growth desk (owner, 11 Dec 2026 "Sob kore din"): `growth_report.py` (same file in both repos) in the daily monitor
  next to retention_lessons: videos 3-14 days old get ONE episode report from YouTube Analytics (views, watch
  minutes, avg duration / %, subscribers, % still watching at 25 %, biggest drop, traffic sources by
  insightTrafficSourceType) + Facebook video_insights; saved in `assets/episode_metrics.json`; `learn` compares groups
  only with >= 5 episodes each -> max 3 notes in brain.json `growth_notes` (brain.rule adds them to every brief) +
  Bengali lines in the daily report. Impressions / CTR are not in the API - never claimed. GROWTH_REPORT=0 off.
- Freshness desk (owner, 11 Dec 2026: "golper style sob somoy unique hobe ... kono kichui tei jeno ek rokom na lage
  ... sob golpoi ek rokom lagche"): `freshness.py`. Found: Kurseong 3x in 2 days, the same constable + boatman in
  both stories of one day, every story midnight + winter fog / storm (the real December weather was forced into every
  story), door knock, police outpost, brass object, 'সেই / শেষ / অভিশপ্ত / কুয়াশা' titles, 'আজও ... ভেসে আসে'
  endings. Now every horror story's brief (after story_variety, part 1, not classic) gets a STRICT block: its own
  time + weather (14), world (16), opening device (14), ending device (12) - date/slot pick, never one of the last 6;
  NOT the last 6 stories' towns / names (series + Kuyashapur universe exempt), NOT the elements found in 2+ of the
  last 8 (ELEMENTS regexes), NOT the repeated title words, no echo ending after a recent one. Reads story DNA +
  history + the other story written the same night. The real-weather line runs only with FRESHNESS=0 or
  WEATHER_STORY=1. After writing: the 1st AD's `FR.stale` score >= 3 -> written again once. Story keeps
  `_fresh_desk`; DNA keeps `_fresh` (rotation memory). FRESHNESS=0 off.
- Story collection check (owner, 11 Dec 2026: "golpo collect korar logic ta ki ache? seta ki kaaj korche?"): the
  write-run logs of 4-11 Dec show the 8 PM reported-account search (`true_web_story`), the source-story search and
  the discovery research ALL got 429 from Google Search grounding every night (first key only, 3 models) -> no
  reported account all week; AUTO_DISCOVER's free pool (Google News RSS, Trends, Wikipedia: ~186 topics) still works.
  Fix: the search now tries every key (_gem_text_keys) x 3 models, logs Google's 429 message, remembers (key, model)
  in SEARCH_OUT; then OUR OWN RESEARCH `web_research.py` (no Search quota): Wikipedia en + bn extracts and news
  headlines fetched by the bot, Gemini (normal request via _gem_call) only reads them; accepted only when the place it
  names appears in the sources it cites and it is not already used; sources -> description as before.
- Cartoon second key (owner, 12 Dec 2026: "cartoon bot ta ekhono gemini key ses hoye jachhe. 2nd key laganor
  bebostha korun ... quota ses hole logic change"): the cartoon's daily-story.yml passes GEMINI_API_KEY_2/3 and
  GEMINI_TTS_KEY_2/3; its main.py got the horror's `_gem_text_keys` + `_post_watch` (a writing request refused for the
  day on one key goes to the next key at once; a model is dropped only when every key is out); extras.tts_keys reads
  GEMINI_TTS_KEY_2..6 and the voice budget is 36 PER KEY (TTS_DAY_BUDGET = per key). Before: 12 Dec both the 7 AM and
  1 PM cartoons STOPPED with 0 voice requests left. The text key is never used for voices (it may be billed).
- Cartoon becomes a PAINTED 2D cartoon (owner, 13 Dec 2026, after a Reel whose viewers left in the first second:
  "Background, cartoon ektao valo hochhe na ... 2d new cartoon banan story wise daily toiri hobe"): the drawn tvtoon
  puppets (square heads, sack bodies) did not match the good painted sets. Cartoon daily-story.yml: ANIM_MODE default
  `painted` (repo variable ANIM_MODE=tvtoon = the puppets back), CARTOON_STYLE 2d, C25D_ACT/LOCK 1, C25D_KIDS 1, sks_act
  cache. main.py: no puppets / tvtoon plan in painted mode -> the classic route paints every shot of the story with
  the story's own cast sheet (new 2D ART_STYLE: hand-drawn feature-film look, natural proportions, same design in
  every picture) -> each part gets `c25` meta and is rendered by the horror's `cartoon25d.render_scene` (copied with
  depth25d / alive25d / act25d / lipsync_bn / walkcycle / vendor; same cartoon25d.py in both repos). C25D_KIDS=1 in
  `detect_weather`: a bright day unless the story says night, mist only when named; C25D_FEAR / C25D_DIP default 0
  there. Also: cartoon tags naming another series / hero are left out (the gate blocked the 12 Dec video for
  'gopal bhar new episode' on a Gita story), and every finished cartoon leaves a QA sheet in assets/qa/cartoon_<hour>.jpg
  (top row = the first 3 seconds).
- Vector cartoon again + V4 look (owner, 14 Dec 2026: "victor character rakhte bollam. Sudhu aro morden r aro
  realistic"; "body shape ... realistic, dress ... realistic indian traditional"; "background hatey aka ... jibonto";
  "background er modhye boro cartoon er chaya"): the cartoon's ANIM_MODE default is `tvtoon` again (repo variable
  ANIM_MODE=painted = the painted 2D cartoon). tvtoon STYLE V4 (TVTOON_STYLE_V4=0 = before): thinner lines, adults
  ~6.6 heads, a man's kurta never wider at the hips than the chest with a straight hem, shoulders capped, a REAL
  draped dhoti with the pleated kochi (puppet.body_parts), shade3d deeper relief + light from above + rim light. Kids
  sets: hand-painted gouache style (paintbg.KIDS_STYLE, TVTOON_HANDPAINT=0 = old); a set with painted FACES in it
  (paintbg.people, YuNet) is painted again with paintbg.NO_PEOPLE (cartoon main.py, PAINT_PEOPLE_CHECK=0 off).
  Drifting clouds over the open sky (tvtoon/livebg TVTOON_CLOUDS=0; alive25d only with C25D_KIDS=1 or
  C25D_CLOUDS=1). cartoon25d: the cut-out person's hole is filled tight with the nearest painted colours (the old
  blurred 13 px fill showed as a pale person-shaped halo; C25D_CLEAN_HOLE=0 = old); kids mode CUTS between places
  (C25D_SCENE_FADE=1 = the dip; the horror keeps its dip). Cartoon mode `tvtoon_demo` (nothing posted). The painted
  puppet-rig experiment in the cartoon repo (paintrig.py, rigscene.py) was stopped by the owner - unused.
  3D look (owner, 14 Dec 2026: "vector character ke aro stylish, morden, realistic r 3d type kore din"):
  shade3d TVTOON_3D (=0 off) - rounder volumes, wrapped light, cool-tinted core shadow, soft specular sheen, back rim
  light, ambient occlusion along the edges, softer lines.
  Model style (owner, 14 Dec 2026: sent a Bengali rainy-night village horror cartoon - "thik same vabe ... dutor
  jonnoi", "reference video er charcter er moto same style er victor character"): TVTOON_REAL_FACE (=0 off) - natural
  eyes with a lid crease and a fuller iris, a modelled nose, thicker brows, stubble + smile lines on grown men, no pink
  cheeks on men, a longer face with a firm jaw; village dress: sleeveless vest (ganji, ends at the hips), gamchha
  (`gamchha_head` / `gamchha_waist` / `gamchha_neck`, checked), `costume.lower = lungi` (checked); prep dresses village
  men (farmer, fisherman, boatman, labourer, tea seller...) so unless the story names other clothes. shade3d matte +
  brighter (faint sheen); scene TVTOON_LIFT (default 1.12, a gentle lift of the darks); rain streaks + wet haze when the
  scene's weather / place says rain (TVTOON_RAIN=0 off). The HORROR production engine is still the painted 2.5D one -
  the vector look for horror videos only after the owner approves the demo (ANIM_MODE + HORROR_VECTOR_LEGACY).
  Completed + HORROR SWITCHED (owner, 14 Dec 2026 08:21: "Ok ... sob complete kore push korun duto bot ei"):
  horror-story.yml ANIM_MODE default `tvtoon` + HORROR_VECTOR_LEGACY default 1 (repo variable ANIM_MODE=cartoon25d = the
  painted 2.5D engine back). Horror tvtoon sets use paintbg.HORROR_STYLE (hand-painted, readable night) and get the
  painted-people check. "Big shadow in the background" (owner's screenshot of the 7 AM cartoon): the cinema school's
  'profile backlighting the SUBJECT' note made FLUX paint a huge dark figure into the set - set prompts now start
  'An EMPTY place with nobody in it, no figure and no silhouette', `paintbg.set_cinema` drops cinema sentences about a
  subject / person / silhouette / face, and `paintbg.silhouettes` (a dark, head-narrower-than-body blob in a bright
  set; doors / windows = full rectangles skipped) counts in `paintbg.people` -> the set is painted again.
  Colourful sets (owner: "background ta eto sada keno ... colorful korun"): `paintbg.vivid` on every loaded set
  (haze taken off, CLAHE, colour x1.35; horror only CLAHE; TVTOON_VIVID=0 off); kids look by day: real contrast, no
  lift toward white, colour x1.32 on the frame; KIDS_STYLE asks VIVID SATURATED colours, no haze. Also: profile view
  draws the gamchha (head / waist / neck) and the checked lungi, a looser side dhoti; the scared gesture = one fist at
  the chest, the other hand drawn in (the two open hands held out looked odd in close shots); front dhoti closer to
  the legs (it read as a balloon skirt).
  Horror vector fixes (owner, 14 Dec 2026 14:22, the 2 PM storyboard: "Horror bot e ei video ta toh hoi ni"): the
  2 PM run was still drawing after 4 hours (tvtoon parts one after the other on one core) and its sets had the
  story's PEOPLE painted in (make_image() adds the cast sheet + reference picture). Now: `make_empty_set` paints each
  set from the place alone (no cast, no action words, wide eye-level view with open floor, 1344x768); the tvtoon parts
  are drawn after the voices loop side by side (`render_tv_parallel`, a process per core, max 4, longest first;
  a failed part = the classic way; TVTOON_PARALLEL=0 = one by one, TVTOON_WORKERS=n).
  Vector horror = no realistic pre-made pictures (`vector_horror()`): the 2 AM write run, the 4 AM assets run and the
  morning run no longer build the realistic cinematic shots / painted-2D assets (they spent up to ~70 Cloudflare
  pictures a story and looked different from the cartoon); the video run paints its own empty sets.
- Framing + a bird on the branch (owner, 14 Dec 2026, the 7 AM cartoon: "Pic ketey jachhe. Pakhi giye daal e bosche
  na"): `tvtoon/perch.py` - the story's words put a bird on a branch ('ডালে বসল / ঝুলে দোল খাচ্ছে', the bird's own
  'আমি ডালে ...'): it flies up (wings flapping) to the branch of OUR vector tree drawn beside it (trunk, limbs, lit leafy
  crown, swaying) and sits or hangs upside down swinging; 'ডাল থেকে নেমে এল' = down; a bird's take-off on the ground
  now goes up into the tree (it flew out of the top of the picture); the others look up at it (TVTOON_PERCH=0 off).
  Framing (TVTOON_FRAME_FIX=0 = before): the camera frames a bird where it is (scene.gy_eff(t) / reach); a close /
  medium shot never shows a body without its head (a taller person beside the subject) or an animal sliced by the
  bottom edge - pushed out of the frame or a two-shot; over-the-shoulder only between people of similar height; a
  'full' / 'two' shot of an animal no longer frames a bird as big as a person; the view stays inside the painted set
  (no dark band at the bottom); sky birds only in wider shots. On a painted set the drawn place's own foreground
  (bamboo poles, bushes) is no longer drawn in front of the people (TVTOON_PAINTED_FORE=1 = back).
- Trend studio + best go-live time (owner, 14 Dec 2026: "Ebar theke amar moto noi. Youtube, facebook theke trending
  story ... sei onusare video banaben"; "Kon time e better performance korbe sei onusare video post korte hobe"):
  CARTOON `trend_studio.py` - each new episode (write run, per slot) is modelled on this week's most-watched Bengali
  CARTOON on YouTube (extras.yt_trending + trends.json; live-action natok / songs / films left out; never the same video
  twice, 3 slots = 3 videos): Gemini WATCHES it (first 6 min) -> blueprint (why watched, kind of story, structure,
  character roles with look/clothes/manner, places, hook, humour, pacing, dialogue, HOW it is animated) -> the writer's
  STRICT model + the animation notes to the tvtoon AI director (story['_trend'] -> ep['trend_anim']); originality
  guard: Gemini compares with the video's own plot / names / lines - too close = written again once
  (assets/trend_models.json, TREND_STUDIO=0 off; epics / series keep their subject and take only hook, pacing, humour,
  animation). Facebook gives no API to see other pages' Reels and the bot never logs in - Facebook = our own numbers.
  BOTH: `best_time.py` in extras.plan_publish - each slot goes live at -30 / 0 / +30 / +60 / +90 min, chosen by the
  median plays of the page's own Reels that went live near that clock time (last 35 days, >= 3 Reels; else the
  history's stats; one slot in three may try an unknown time to learn); history keeps 'pub_off';
  assets/best_time.json; BEST_TIME=0 = the slot hour. Also (Meta Creator assistant advice): Reel captions max 400
  letters / 5 hashtags (extras.reel_caption, FB_CAPTION_TIDY=0 off); cartoon story_variety C_ANGLE (gadget/science
  magic, everyday Bengali home comedy, folk magic - one each a day, best moment in the first 3 seconds,
  CARTOON_ANGLE=0 off); daily 'তুমি হলে কী করতে?' moral picture (MORAL_Q=0 off); making-of Short Wed + Sun.
- The owner's horror review + reference style (owner, 14 Dec 2026 evening, the 2 PM video: "golpo wise video hoyeche?
  ... background thik hoyeche? ... nijey video dekhe tar por analysis kore post korun"; "vul kichu thakle next post e
  seta thik kore"; reference "ভূত বন্ধু" frame by frame: "chehara, mukh, body parts ... etao vector character"):
  (1) scene: no rain inside a room / hall (`Scene._indoor`, TVTOON_RAIN_INDOOR=1 = back); the painting's water moves
  and pond rings appear only when the place names water and is outdoors (`_water_named`) - a blue-grey night painting
  was read as water (white rings in the air, wavy walls). (2) `tvtoon/inspect_ai.py` also checks story / background
  (painted people) / scale (cast on a table) / weather / cast; a bad background -> the part is redrawn on our own
  drawn place. (3) `video_review.py` - the director's last look before posting: 16 frames of the whole film + the
  story -> Gemini score + faults (Telegram to the owner, work/video_review.json); the film IS posted (only a broken
  one, score <= VIDEO_REVIEW_MIN 1, is held) and its faults become LESSONS (`assets/video_lessons.json`) that the next
  video run applies first (`apply_next`: INSPECT_BG_STRICT, TVTOON_RAIN/AMBIENT=0, TVTOON_SAFE_FRAMES, horror
  TVTOON_LIFT=1.0, SET_PROMPT_NOTE in the next set prompts; an owner's repo variable always wins). VIDEO_REVIEW=0 /
  VIDEO_LESSONS=0 off. (4) REFERENCE STYLE (TVTOON_REF_STYLE=0 = before): talk shown hips-up and big (medium =
  H/(0.62 h)), people talk turned toward the camera (horror `_talk_view` front, a light 3/4 turn, no spring swing into
  profile), grown-up faces (`puppet._ref`: almond eyes under a heavy lid, low thick brows, a nose built from its shadow
  side + nostril wings, a moustache on most men, a longer face, small ears), slim adult bodies (widths measured
  against ~6 heads, TVTOON_REF_BODY=0; legs >= 0.47, no sack belly unless described fat, TVTOON_REAL_BODY=0).
  Honest state: closer to the reference but not the same - the reference's characters are an artist's hand-drawn
  rigs; ours are drawn by code (arms still read as tubes at the shoulder).
  FLAT TV LOOK (owner, 14 Dec 2026 23:15, a SSOFTOONS-style Bengali horror cartoon: "Ei rokom kore din"):
  `tvtoon/__init__.py` sets TVTOON_SHADE3D=0 + TVTOON_LIGHT_WRAP=0 by default (flat colours, one cel shadow, crisp
  dark lines; TVTOON_FLAT_TV=0 = the shaded 3D look); the talking single shot is CHEST-UP (medium = H/(0.50 h), the
  head about a third of the picture); an arm whose hand is out at the side is drawn BEHIND the body so the clothes
  cover its top (no tube stuck on at the shoulder, TVTOON_ARM_BEHIND=0 off); necks wider (NECK_W 0.225/0.205); set
  prompts = flat 2D vector TV backgrounds (paintbg.FLAT_KIDS / FLAT_HORROR: clean flat shapes, soft gradients,
  moonlit blue night for horror) instead of gouache.
  Faces / hair / dress + living backgrounds (owner, 14 Dec 2026 23:24-23:28: "Face, chul, dress same dekhte hobe na?";
  "Background tao reference video er moto same hobe all animated. Ohetuk kaaj hobe na"): grown men's crop /
  side_part hair = a full side-parted mass with a parting and a soft sheen (`hair_parts` ref_hair); a LINE nose with
  nostril curls (TVTOON_REF_NOSE=shade = the shadow nose); a brown iris + black pupil in a white almond; arched
  brows; no stubble pad; real shirt collars (long points on the chest), no fold lines on clothes. livebg: lamps / lit
  windows in a painted set flicker (TVTOON_LAMP_FLICKER=0 off), a horror night outdoors or a misty / foggy place gets
  two bands of drifting ground mist (TVTOON_MIST=0 off). life.py: no strangers in horror scenes
  (TVTOON_HORROR_LIFE=1 = back).
  Calm bodies (owner, 14 Dec 2026 23:39: "Manush gulo kapche keno? Tara kapbe na. Jokhon hete jabe tokhoni hete
  jabe ... pakhi dokaner vitor diye ure jachhe"): animator CALM (TVTOON_CALM=0 = before): the idle breath / sway /
  head / arm motion at 30-40 %, a frightened person trembles only in the first 0.8 s (a startle, then still), no
  happy bounce, smaller talk nods; idle acts never 'step' / 'bounce' / 'hold_breath'; no camera-operator drift; sky
  flocks only in an open wide day shot (never horror, indoors / under a roof, or a close view).

- Living hand-drawn backgrounds + Reel scripts (owner, 14 Dec 2026 23:50-23:51: "background hatey aka sketch2d ...
  bisti, biddut chonkachhe, haoa, ghorer chal urche, dhulo urche, ratre chand utheche, keu gari te uthche, gari jachhe
  ... golpo sei vabe likhben"; a "Reel Script Master Prompt" PDF for both bots). tvtoon: set prompts are hand-drawn 2D
  layouts with ink outlines (`paintbg.SKETCH_*`, TVTOON_SKETCH=0 = flat TV prompt) and every loaded set gets
  `paintbg.sketchify` (flat colour washes + an ink line in a deep shade of its own colour + faint grain).
  `tvtoon/skyfx.py` reads the part's own words (`spec.part_text`, the scene's `world._nature`): lightning (a bolt in the
  painting's sky behind trees/roofs + a cold blink; in a room only the blink), the moon (only a clear night, not in rain /
  storm / indoors, never a second moon; 'চাঁদ উঠল' = it rises from behind the trees), dust low over the ground, straw /
  thatch / leaves flying in a storm or 'চাল উড়ে গেল' (TVTOON_SKYFX / _LIGHTNING / _MOON / _DUST / _DEBRIS=0).
  `tvtoon/carride.py` + vehicles 'car' (Ambassador shape, a driver in the front window): 'গাড়িতে উঠল' -> the car drives
  in, stops beside that person, he gets in (seen in the back window), it drives out of the picture while the camera
  stays on the place; 'গাড়ি চলে গেল' alone = a standing car drives off (TVTOON_CAR_RIDE=0). A wide shot no longer zooms
  out after someone driving away. Writers (both bots): ANIMATION_DETAIL block + scene `nature.sky` / `moving` /
  `blocking` (ANIM_DETAIL=0 off). `reel_script.py` (same in both repos): the PDF's method on OUR story - audience,
  3 angles -> best, 3 text + 3 spoken hooks -> best, hook -> value -> payoff (no spoiler) -> ONE calm CTA (none for
  made-for-kids), retention review, cover; used for the Reel caption (horror short_desc, cartoon reel_desc) and the big
  words on top of the horror Reel / trailer (reel_words). No like / share / comment asks, no 'সত্য ঘটনা', nothing not in
  the story. REEL_SCRIPT=0 = the old captions.
- Cinematic acting, not a stage (owner, 15 Dec 2026 00:07-00:09: "Sobai samne dik e takiye kotha bola, nora chora ei
  rokom noi ... cinematic"; "audience er samne stage e perform korche"): TVTOON_CINE_TALK (=0 = the 14 Dec reference
  look) - people who talk stand turned TO each other (a clear three-quarter, 0.52-0.66), the talk is filmed shot /
  reverse shot OVER THE LISTENER'S SHOULDER (3 lines in 4; the listener seen from behind, bigger, near the frame edge
  - scene._draw_person), the side-by-side two-shot only now and then; quiet talking hands (TALK_CYCLE_CINE: mostly at
  rest, a small open hand in front of the body); idle acts only after 6.5 s of nothing, 6-10 s apart (only a look /
  a nod).
- Real vehicle sizes (owner, 15 Dec 2026 00:21: "gari, cycle, toto, rikshow, auto, bus sob kichu sothik size e ...
  jeno toy na mone hoi"): vehicles.SIZE_K / SPEC give every vehicle its real height + length next to a 1.70 m man
  (car 1.5 m, bus 3.1, tram 3.3, auto 1.7, toto 1.8, cycle-rickshaw 1.9 with the hood; bicycle / motorbike were already
  right; buses / trams get as many windows as their length holds) - tests/test_tvtoon.py checks it
  (TVTOON_REAL_VEHICLES=0 = the old sizes). New kind 'rickshaw' (cycle-rickshaw: hood, seat box, footboard, puller
  pedalling on the front saddle, passengers on the seat). carride: 'রিকশায় / টোটোতে / অটোতে / গাড়িতে উঠল' -> that
  vehicle comes, the person gets on, it goes; open vehicles bring a silent driver (seat 0); story.py ride scenes
  pick rickshaw / toto / auto from the place words.
- Platform thumbnails (owner, 15 Dec 2026: the two thumbnail master prompts - "STORY-WISE CINEMATIC HORROR
  THUMBNAIL GENERATION ENGINE" and "INTELLIGENT STORY-WISE CARTOON THUMBNAIL GENERATION ENGINE", "duto bot er
  khetre use kore push korun"): `platform_thumbs.py` (same file in both repos) after the bot's own thumbnail:
  Gemini reads the whole story (the horror prompt's 19 points / the cartoon prompt's 20 points + the cartoon's
  character sheet) and writes 5 titles, 5 hooks, 3 phrases, 3 concepts with the prompts' scores -> the best are
  chosen (bait / 'সত্য ঘটনা' / gore words never); THREE thumbnails: youtube_thumbnail.png (the bot's own 16:9, as made),
  facebook_story.png and reels_cover.png (1080x1920, each its OWN picture from its own prompt - Cloudflare through
  the bot's cf_request; the cartoon paints the place EMPTY and draws OUR vector cast in front, tvtoon/bot.poster now
  frames tall covers with whole figures and animals at their own size). Titles are typeset by thumb_director.render
  (Pillow + libraqm, glyph check; new tall zone 'reels' inside the profile grid's 3:4 crop). Quality per image:
  exact size, decodes, not empty, not a duplicate (dhash), every title letter drawable, YuNet faces (advisory),
  Gemini story score (thumb_story.check); a failed one is made once more; a failed picture is never reported as
  made. Files: work/output/thumbnails/<slot>/ (horror) or work/output/cartoon_thumbnails/<slot>/ (cartoon) + the
  prompts' JSON reports, uploaded in the run's artifact. Use: the Facebook Story cover = the Facebook film's tall
  thumbnail (unless the owner sent his own); the Reels cover goes to the owner on Telegram (the Reels API takes no
  cover - PLATFORM_THUMBS_TG=0 off). 2 extra pictures a video, only while > 25 % of the picture budget is left.
  CLI: generate_thumbnails.py (horror) / generate_cartoon_thumbnails.py (cartoon) <story.json>. PLATFORM_THUMBS=0
  off, PLATFORM_THUMBS_PICS=0 = reports only. tests/test_platform_thumbs.py.
- Channel logo (owner, 15 Dec 2026 08:05-08:09: "duto logo ... video er right corner e channel logo hisabe bose choto
  kore"; "logo aro choto hobe"): `channel_logo.py` (same in both repos) + each repo's own `assets/channel_logo.png`
  (the owner's picture cut round: horror 'Daily Horror Story', cartoon 'লিটল লুমি স্টোরিজ'). Small (7 % of the height,
  ~50 px at 720p), 90 % opaque, top-right corner of: the main 16:9 film, the Facebook 9:16 film (on the picture's own
  corner) and the horror trailer / Reel clips (cartoon: portrait_source = Facebook film + Reels); the 'Like - Share'
  pill moves left of it. CHANNEL_LOGO=0 off, CHANNEL_LOGO_SIZE (share of the height), CHANNEL_LOGO_ALPHA.
- Natural behaviour in every story (owner, 15 Dec 2026 08:39: "prottek golpe character normal behave korbe. Sudhu
  sobai samne dariye samne takiye dialogue bolbe seta ekdom cholbe na ... cinematic"): with TVTOON_CINE_TALK on
  (default) - under the narration nobody stands facing the camera: each person keeps a natural turn toward the
  nearest person in the scene (alone: toward the middle of the place) (animator `idle_turn`); story.py stages the
  scene's people like a film, not a line-up: closer together and at different depths (x -220 / +230 / -620 / +640,
  z 0 / 0.16 / 0.06 / 0.24); talk = shot / reverse shot over the listener's shoulder (see above).
  Follow-up (owner, 15 Dec 2026 08:43: "ja baki ache sob kichu thik kore push korun"): in the WIDER shots of a
  conversation (two / wide / full) the speakers stand FACE TO FACE in the true side view (animator.side_want,
  `tgt_talk`); over-the-shoulder / medium / close shots keep the three-quarter; narration idle turn 0.62 (near) /
  0.45. Fixed: the head-turn spring blew up when time JUMPED (a single still, a preview, a seek: turn values of
  10^11) - a jump > 0.12 s now settles the turn at once (production renders frame by frame, but stills / inspector
  frames / test sheets showed people facing front because of it). TVTOON_CINE_TURN scales the 3/4 turn (max 0.8).
  Real three-quarter (owner, 15 Dec 2026 08:52: "sob kichu sompurno kore din final"): the 3/4 turn used to look
  almost frontal (features moved 0.27 of the half-head width, the shirt front stayed dead centre). puppet
  STRONG_34 (TVTOON_STRONG_34=0 = before): features move 0.40 / nose 0.58 / mouth 0.42 toward the look, the far
  eye closes in and narrows, the far cheek + jaw flatten and the chin moves with the look (`head_points`); the
  clothes' front (collar, placket, buttons, pocket) turns with the body (clipped to the torso). Honest limit kept:
  the characters are drawn by code, not an artist's hand-made rigs.
- Production-house places (owner, 15 Dec 2026 10:10: "diner belai jhapsa keno ... prominent, high quality"; "bagan,
  jomir majh khan theke gari peruchhe ... rasta thakbe, gram hole gramer rasta, sohor hole sohorer rasta"; "dur theke
  asche ... drone shot ei gulo keno nei?"): (1) `paintbg.sketchify` by DAY keeps the painting sharp (no colour
  flattening; unsharp mask + CLAHE, a light ink line; TVTOON_CRISP_DAY=0 = before), night keeps one gentle wash;
  (2) `paintbg.road_clause` - a scene whose words have a vehicle / a road / someone walking along or coming from far
  gets a VILLAGE ROAD or (town words) a CITY ROAD painted right across the lower picture into the distance, in both
  bots' set prompts (TVTOON_ROAD=0 off); (3) DRONE opening (`scene._drone_ok`, `framing` establish): a part that
  starts a NEW outdoor painted place (bot `spec.new_place`) opens for 4 s high and wide over the whole painting and
  glides down / forward onto the people (TVTOON_DRONE=0 off); (4) ARRIVING FROM FAR (actions `FAR_RX`, Director
  `outdoor` / `roadside`): outdoors, a first entrance with distance words (or on a road) is a walk FROM THE DISTANCE
  toward the camera - small and far up the road, growing, legs and arms swinging (beat `arrive`, animator
  `arrives`, scene `_draw_person`; TVTOON_ARRIVE_FAR=0 = the old walk-in from the side).
- Night road scene (owner, 15 Dec 2026 10:13: "gramer ratrer scene, ekta lok ratre rastar side diye hetey jachhe,
  paas diye gari peruchhe, garir light er chota gele perulo, paas er dhaan khet ratre haoai dulche ... pencil
  sketch e"): scene `_headlights` - at night (`_night`: the world's hour, else horror = night) every car / bus / auto /
  toto / bike / tram throws a warm cone along the road ahead + a pool of light on the ground, ADDED over the people,
  so whoever it sweeps over is lit as it passes (TVTOON_HEADLIGHTS=0 off); vehicles' paint is darkened at night like
  the place (TVTOON_VEHICLE_NIGHT=0 off). `tvtoon/pencil.py` - a PENCIL-SKETCH finish of the whole frame (colour-dodge
  pencil lines, hatching that gets denser / crossed in the darks, paper grain, the tone kept in graphite so night stays
  dark, 50 % of the scene's own colour as a thin wash): OFF by default - TVTOON_PENCIL=1 (repo variable) or the part's
  spec 'pencil' turns it on; TVTOON_PENCIL_COLOR = colour kept. Demo files night_road_pencil.mp4 / night_road_color.mp4
  were sent to the owner (drawn village_road world: road, paddy waving in the wind, palms, a tea stall).
- Pencil ON + own paths (owner, 15 Dec 2026 10:27: "sob kichu kore chalu kore din r push kore din duto repo te"):
  `tvtoon/pencil.py` is ON by default in both bots (TVTOON_PENCIL=0 repo variable = off; ~40 ms a 720p frame).
  `paintbg.road_clause` picks the path from the words: beside a pond / river ghat = an earthen footpath along the
  bank; across the fields / 'আল' = a raised ridge path between the paddy; a vehicle = a village road (town words: a
  city road); anyone walking outdoors = at least a path.
- Drivers + faces V5 (owner, 15 Dec 2026 10:29-10:30: "chul, dari, goph, dress, chok, kotha bola mukh, daat sob gulo aro
  realistic, prominent r modern hobe"; "je garir driver ba chalok thake sei garir kintu chalok ba driver thakte hobe"):
  `vehicles.Vehicle.needs_driver` - when nobody of the story sits on seat 0 (scene sets `v.driven` each frame), the
  vehicle draws its own quiet driver (`draw_seated_man`: legs to the pedals / footrest by IK, hands on the handlebar;
  auto / toto: the cab panel hides his legs; a cycle-rickshaw puller wears a checked gamchha), the driver's head and
  shoulders in the cab window of a bus / tram / locomotive; a car's window driver only when no cast member drives; a
  cycle / motorbike gets one only while moving (TVTOON_AUTO_DRIVER=0 off). puppet FACE_V5 (TVTOON_FACE_V5=0 = before):
  hair strands + sheen band (long hair falls in strands), moustache / beard with hair texture and shade + tufts, eyes
  with a limbal ring, a lighter inner iris, the upper lid's shadow, fine lashes; talking mouth with upper / lower lips
  (lip highlight; men a skin-toned lip), a row of upper teeth with gaps that follows the lip, lower teeth on wide sounds,
  a shaded tongue with its groove, dark corners; closed mouth with a soft lower lip (a woman's lip bow); shirts / kurtas
  with stitched seams, a collar shadow and buttons that catch the light.
- Feet on open floor + night horror scenes (owner, 15 Dec 2026 11:10, the 2 PM storyboard: "character er paa gulo
  sothik jaigai thakche na" - a boy stood in a boat, on rubble, on a counter, on a wall; one scene was a sunny drawn
  railway in a night horror story): the floor reading (`paintbg.floor_line`, Gemini) now also returns `stand` = the
  open-floor stretches across the picture on the feet line (no boat / water / table / counter / bed / wall / rubble),
  cached in <set>.floor.json; `paintbg.stand_shift` + `strip(shift=)` slide the painting sideways (max 35 % of its
  width, its mirrored continuation fills the gap) so the cast stands on that open floor (TVTOON_STAND_ZONES=0 off).
  `tvtoon/bot.plan` marks the story `_horror` -> `story.episode_from_story` starts every scene at night (21.5) unless
  the place / first lines name another time (before: a story whose title had no night word fell to 15.5 = afternoon).
  NOTE: the 15 Dec 2 PM run was dispatched at 10:00 IST, before the pencil push (~10:30), so it had no pencil finish.
- Set pieces: a real tea stall and every kind of village thing (owner, 15 Dec 2026 14:26 on the 2 PM storyboard: "Sitting
  thik nei. Rastar upore bose ache, chayer dokan mone hochhe na. Cha er dokan e cha thakbe, ketli thakbe, ekta lok cha
  bikri korche thakbe"; 14:29: "Ei rokom python script baniye rakhun sob rokom element er jonno joto rokomer hoi"):
  `tvtoon/setpieces.py` - when the scene's place names one, OUR vector set piece stands in it (drawn world or on top of
  a painted set). SHOPS (tea, sweets, grocery, paan, vegetables, fish, tailor, any small shop): tin roof, bamboo posts,
  woven back wall, the shop's own goods on the shelves / counter / front beam (tea: kettle on a glowing clay oven,
  steam, glasses, clay cups, rusk jar, bananas; sweets: glass case of rosogolla / sandesh / jilipi, karai, doi pots;
  grocery: open sacks, hand balance; ...), a hurricane lantern glowing at night, a tin sign with a picture of the goods,
  and the SELLER behind the counter (a cast member whose role is the seller, else a silent extra; the counter hides him
  from the waist down; every 9 s he reaches over - the tea kettle lifts and pours into a glass). The stall stands beside
  the group so counter + seller stay in view; customers who sit get a long wooden BENCH (not a mora on the tarmac);
  the drawn village road then puts people on the earthen yard with the tarmac in front of their feet. THINGS
  (tubewell with a working handle and water, well with pulley, village shrine with flag + flickering lamp, bus-stop
  shed with bench + sign, flickering lamp post with moths, haystack, bullock cart, post box, bench). `story.place_of`:
  a shop / thing place that would have been a room goes outdoors (village road / city street / courtyard); never inside
  a room / vehicle / sky / boat. Painted sets get `setpieces.paint_clause` (via paintbg.road_clause): paint the open
  ground, NOT the stall. TVTOON_SETPIECES=0 off (TVTOON_TEA_STALL=0 only the shops). Sample sheets sent to the owner.
- CARTOON: the reference-script style + trending topics, no subject categories (owner, 15 Dec 2026 18:10, sent the
  script of 'लालची ब्राह्मण (Lalchi Brahman) Hindi Kahaniya Animated Stories': "Script ta valo kore analysis korun, eta
  amar cartoon story engine e implement korbo ... Ami je subject category bolechilam segulo r thakbe na. Internet,
  google, facebook, youtube theke sob theke trending topic niye ei style script onujayi apni video banaben"): cartoon repo
  `kahani_style.py` (KAHANI_STYLE=0 = the old programme, repo variable; KAHANI_TOPICS=0 = style without the trend).
  STYLE (`REFERENCE`, `style_rule`): a family moral drama with grown-up everyday people, 12 beats (ordinary life + a
  daydream -> the comic slap -> an unfair setback -> the low point in a humble room where an old ADVICE is planted ->
  a scheme -> the disguise / new life -> it works -> the big temptation -> the two leads split -> greed grows ->
  the consequence -> the advice pays off, return, sorry, hug; the moral shown, never preached), present-tense
  narration that SHOWS the screen (where we are, each person's clothes / hair / glasses when first seen, what they
  do), short quick dialogue, 5-8 side characters each with one scene, 5-8 places, archetype title ('লোভী ...').
  TOPIC (`pick`): once a day the pool = Google Trends India daily RSS + Google News (bn + en-IN) + YouTube's most
  watched story cartoons of the week (extras.yt_trending with `QUERIES` like 'bangla golpo cartoon', 'hindi kahaniya
  cartoon'); Facebook has no API to see other pages (our own numbers only). Gemini chooses ONE trend per slot (the
  day's 3 slots take 3 different ones) and writes the premise in the 12 beats - only the trend's SITUATION, never a
  real person / tragedy / politics / religion / crime victim (`BAD_TOPIC` filter on the pool and the premise);
  assets/kahani_topics.json. main.write_story: KAHANI on -> category 'kahani' for every slot (the weekly grid,
  Gopal-at-noon, festival specials, epics, series, the 1 PM vote, the folk-tale web seed and the subject angles
  (CARTOON_ANGLE) are skipped); the owner's own Telegram story and his plain-word orders still win (orders = a hint to
  the topic pick); trend_studio studies a much-watched story cartoon LIKE the reference (its QUERIES) but gives only
  hook / pacing / humour / animation (the 12 beats are fixed). No trend readable -> `FALLBACK` premises in the same
  style. Honest limit: a disguise is written as the same character's new look, but the tvtoon cast keeps one costume
  per character. tests/test_kahani.py.
- Dress V6 (owner, 15 Dec 2026 19:48, after the Hindi-kahani reference video; the Cloudflare cut-out rig test was
  dropped by the owner - "Baad din" - and its test workflows removed): `tvtoon/puppet.py` DRESS_V6
  (TVTOON_DRESS_V6=0 = before): a kurta with a round band collar, a buttoned placket and side slits; rolled sleeve
  cuffs (a saree blouse's cuff in the border colour); a saree whose WIDE pallu covers the chest, the saree itself
  wrapping the waist (no bare midriff unless the design says `costume.midriff`), a printed dot pattern, a border on
  both pallu edges and fanned front pleats; new accessories `gamchha_shoulder` (a checked gamchha over one shoulder
  with a fringe), `nehru_vest` (a sleeveless jacket over the kurta), `patched` (worn clothes). prep: a gamchha with no
  place named goes over the shoulder; 'jacket / koti / bundi' + kurta = nehru_vest; 'patched / তালি' = patched;
  village men may get the shoulder gamchha in the rotation.
- EVERYTHING ON (owner, 15 Dec 2026 20:00: "All total chalu korun sob r push korun duto bot e"):
  RIG V2 (TVTOON_RIG_V2, now default ON: no shadow split on bare arms, hand IK - the tea seller's fist on the kettle
  handle) + `tvtoon/interact.py` (TVTOON_INTERACT) merged from the sample branch: give / pick up / put / push / hug /
  kneel (+pray) / cry / laugh / ask / doubt with real contact (contact QA in scene.ix_qa), the head turns before the
  body with a blink (TVTOON_TURN_LEAD), elders >= 65 stoop (TVTOON_ELDER_STOOP), a per-scene cast "patch" (new look).
  The STORY now drives them (`actions.py` ix_* cues: ধাক্কা দিল / জড়িয়ে ধরল / হাঁটু গেড়ে / তুলে নিল / হাতে তুলে দিল /
  সন্দেহ ...; "A pushed B" = only A acts; a spoken question = brows up; crying / laughing = the whole body) as scene beats
  {"ix": {...}} -> scene._ix_beats -> interact.setup. `tvtoon/disguise.py` (TVTOON_DISGUISE): "সাধুর ছদ্মবেশে /
  ভিখারি সেজে / জমিদারের বেশে / disguised as" -> that character's sadhu / beggar / rich look from that part on (same face
  and body), until "ছদ্মবেশ খুলে / আসল রূপে" (bot.part_spec reads the earlier scenes too). Talk like the reference: the
  speaker's open palm toward the listener in the talking-hands cycle (TVTOON_REF_TALK). setpieces: a street-food CART
  ('foodcart': ঠেলা / ফুচকা / ঝালমুড়ি / পরোটার দোকান ...; wheels, striped canopy, stove + tawa + steam, pots, the vendor
  behind it) and at a bus stop a bus drives in, stops, waits and goes on (TVTOON_BUS_STOP). Completed (owner, 20:11 "Ja baki ache sob complete korun"): the bus is drawn THREE-QUARTER from the front
  (`vehicles._bus34`, TVTOON_BUS_34=0 = the side view: side receding, front face with windshield + driver, route board,
  headlights, grille, bumper, elliptical wheels); a listener closer than 330 px gets a small explaining hand instead of
  the palm held out (`Perf.near_talk`); a shot during a whole-body touch (push / hug / kneel / pick up / give / put) is
  never closer than a full shot.
- Gods from their iconography + real drivers (owner, 15 Dec 2026 20:15-20:35: "hanuman ji er description apni net theke
  niye ... boro lej, gym kora cehara, dhuti type langot, mathai mukut, haat e goda kokhono kandhe kokhono haat e ...
  Kono god character apnar moto banaben na"; "Bus driver ta jeno originally character bose thake"; "driver stairing dhore
  ... samner dik e takiye ... majhe majhe side diye takai bus darale"; "gari ta je dik e jachhe driver sei dik e"):
  `tvtoon/kids.py` gods rebuilt from sourced iconography (Wikipedia "Hanuman" + "Hindu iconography", The Met
  "Recognizing the Gods", mahavidya.ca "Iconography of Hanuman", the Hanuman Chalisa): HANUMAN = vanara face, sindoor /
  golden complexion, bare muscular chest (`costume.bare` + `_muscles`), long raised tail (`tail`, front + profile,
  sways), short langot (`costume.lower = langot`, bare legs, barefoot), mukut, kundala, armlets, wristbands, golden
  kamarbandh, sacred thread, the GADA alternating 9 s on the shoulder / 7 s upright in the hand (`tvtoon/attributes.py`,
  `carry` / `carry_mode`, IK arm). Others: Rama + Arjuna bow, Krishna flute, Shiva (bare, tiger-skin dhoti, crescent
  moon, third eye, vibhuti, snake round the neck, trishul with damaru), Balarama plough, Bhima gada, Kartik vel, Durga
  trishul, Lakshmi red saree + lotus, Saraswati + Narada veena; new Vishnu (chakra), Kali (khadga), Indra (vajra).
  prep.AssetBuilder: a story's god (`deity_of`; ambiguous everyday names like Ram / Lakshmi only with a divine context)
  is never designed freely - he gets that iconography. Switches TVTOON_ATTRIBUTES, TVTOON_TAIL. Completed 20:39 ("sob kichu
  sesh korun"): extra arms from the iconography behind the body (`puppet._more_arms_part`: spec "arms" + "arm_objects";
  Durga 10 with khadga / chakra / bow / lotus / gada / conch / vajra / vel, Vishnu 4 with chakra + conch), Ravana's ten
  heads (`_more_heads_part`, spec "heads_n"), the vahanas standing beside their god (spec "vahana", scene adds them as
  silent extras: Durga lion, Ganesha mouse, Kartik + Saraswati peacock, Shiva Nandi, Lakshmi owl, Indra white elephant;
  TVTOON_VAHANA=0 off), the vanara muzzle in profile too (TVTOON_DIVINE_FORMS=0 = no extra arms / heads). Limits: the
  extra arms / heads are front-view only; Vishnu's Garuda and Saraswati's swan are not drawn (no such animal yet).
  `tvtoon/cabdriver.py` (TVTOON_CAB_DRIVER): a bus / car / tram / train driver is one of our puppets seen through the
  windshield / front window, both hands on the steering wheel (ik_arms), facing the way the vehicle goes (the drawing
  mirrors with its direction), a short side glance now and then (often while it stands at a stop, rarely while it runs).
  Auto / toto / rickshaw drivers were already seated men at the handlebar, facing forward.
- Our own drawn places + furniture in use (owner, 15 Dec 2026 20:46-20:47: "Background kokhono download hobe na, background
  pensil sketch hobe ... jeta choto hoyar kotha character theke seta choto hobe. Jemon table, chair ... character ese
  chair e bose table theke cha khabe"; "sob animation engine diye animation korte hobe"): the painted (Cloudflare) sets
  are OFF in both bots - `HYBRID_25D_BG` now defaults to 0 in main.py and the workflows (repo variable HYBRID_25D_BG=1 =
  painted sets back); every place is our drawn, animated world with the pencil finish. `tvtoon/furniture.py`
  (TVTOON_FURNITURE): a part naming a chair seats its sitters on a real chair (seat at knee height, back to the shoulder
  blades); a table (or tea) puts a table beside the sitter (top at 0.44 of his height, 0.55 H wide) with a glass of tea on
  a saucer, steaming; "চা খেল / চায়ে চুমুক দিল / sipped / चाय पी" (actions ix_drink) = reach, pick up, to the mouth,
  sip (head back, eyes half shut), put back, let go; the shot stays full while he does it.
- Every thing of our stories has its own engine (owner, 15 Dec 2026 20:50: "Amake keno egulo bolte hobe? ... reality
  logic wise prottek tar engine banan joto rokom lage horror r cartoon story bot theke dekhe"): `tvtoon/things.py`
  (TVTOON_THINGS, one off with TVTOON_THING_<USE>=0), built from what the two bots' own stories use most
  (assets/script_drafts counted: doors 241, tea 205, eating 163, chests 126, books / diaries, phones 93, lamps lit / put
  out 99, beds / blankets, fire, cooking pots, drums, bells, money, umbrellas, brooms). The story's narration / action
  words (actions.py -> {"ix": {"kind": "use", ...}}) start each use, at real size for the person: phone at the ear,
  letter / book read (pages turn), writing in a diary, eating rice from a plate (hand to plate and mouth), a DOOR beside
  him that swings open / shut (dark inside) or is knocked (it shakes), a diya lit by the hand (flame catches, glow) / blown
  out (smoke), SLEEP on a cot under a blanket (the scene lays the body down, eyes shut; "ঘুম ভাঙল" = he sits up), a chest
  opened (lid on its hinge, gold glows when the story speaks of gold), a drum at the waist, a hanging bell pulled, a
  broom swept (dust), cooking at a clay oven (pot steaming), a fire of sticks (flames, sparks, glow), notes counted, an
  umbrella OPEN over the head. Completed 21:05 ("kichu baki rakhben na"): each thing
  has its OWN SOUND in the foley track (`things.foley_events` -> scene.foley: door creak + slam, three knocks, the match
  strike + flare, the blow, a chest's creak + coins, dhol strokes, a ringing bell, broom scratches, fire crackle, pot
  bubbling, paper rustle, pen scratch, plate clinks, a sleeper's breath, the sip of tea); the open book / letter is held in
  BOTH hands (drawn between them); a person using a thing turns to it in the front / three-quarter view (never stuck in
  profile with no hands to hold it). Limit: the objects are drawn by code (simple shapes, pencil-finished).
- Real arms, never an X over the chest (owner, 15 Dec 2026 21:16, a screenshot of crossed arms: "Haat er ei movement ta khub
  annoying ... realistic movement korun"): `animator.solve_legs` (the hand-to-world IK every engine uses) now takes, of the
  two ways an arm can bend, the one whose ELBOW hangs down and stays on its own side of the body (never across the chest);
  a single reach is done by the arm NEAREST the target (`st["ik_swapped"]`, read by the things / tea / attribute drawings
  so the object stays in the hand that holds it); things.py: a book / letter is held with the arms out at its two edges,
  money in one hand at the chest, the fire warms the near hand, an umbrella and a phone are drawn upright in the world
  whichever hand holds them, the free arm rests by the side during a one-handed use. A hand working in front of the body
  (an IK target within ~1.3 shoulder widths of the body's middle) is drawn IN FRONT of the body - its forearm is never
  hidden behind the chest (owner, 21:22: "Taka er posture tai ekta haat er samner portion ta dhaka geche").
- Sleeper + vahanas finished (owner, 15 Dec 2026 21:33: "sob thik kore push kore din"): a sleeper lies ON HIS BACK on the
  cot, face up, head on the pillow, arms along the body (things.apply draws him in the true side view while `lie`;
  TVTOON_SLEEP_UP=0 = the old front view on its side); a god's vahana WALKS AFTER the god (its moves copied 0.35 s later,
  one body-length behind; TVTOON_VAHANA_FOLLOW=0 off) and stands clear of him (gaps elephant 660 / lion 450 / bull 470 /
  peacock 290); Nandi is a plain white zebu bull with a hump (animal `plain` + `hump`). Still not drawn: Garuda, the swan.
- CARTOON series 'সাধক বামাক্ষ্যাপা' (owner, 16 Dec 2026 00:26: "bama er jonmo theke mirttu porjonto ... internet theke ...
  full story save ... part wise ... kono kichu baniye na ... proti din ratre"): cartoon repo `assets/series/bamakhepa.json`
  = his life from the sources (en + bn Wikipedia, Tarapith + Nigamananda Wikipedia, kalimandir.org, greenmesg.org and
  others listed in the file) as 14 parts in order (birth 22 Feb 1837 Atla ... passing 18 July 1911 Tarapith), each with
  its facts, people, places and sources, + the whole life in Bengali (`full_story_bn`). ALL AGES (owner, 16 Dec 2026 01:13: "Channel ta choto, boro sobar"):
  nothing is left out - hemp, going without clothes, the temptation story, the Nagen Panda patient and the hernia
  patient's despair are TOLD by the narrator in calm words only, never drawn (he is always drawn in his waist cloth, no
  blood); the series is not marked made-for-kids (made_for_kids() covers only the small children's kinds); the
  Maharani of Natore is not named because the sources disagree. `sadhak_series.py`: the 7 PM slot takes the next part
  every night (parts counted from the POSTED history - a failed night is made again) until all 14 are out; it is a
  GOD_SERIES entry (faithful devotional rule, respectful Bengali, MYTH looks, sources in the description); the part's
  facts go into the writer's brief (team_story facts, make_story rule); no trend studio / craft school / season /
  song / viewer-wish rules for it; beliefs are told as 'ভক্তরা বিশ্বাস করেন / লোকমুখে শোনা যায়', never 'সত্য ঘটনা'.
  tvtoon kids.py fixed looks: `bamakhepa` (dark brown, black jata + beard, bare chest, rudraksha, red-ochre waist cloth),
  `bama_balak` (the boy), `kailashpati` (white jata, saffron cloth), `tara` (Ma Tara: blue, four arms, sword + lotus);
  prep.deity_of picks them by name ('বামা' alone only with Tarapith / Atla / sadhak words; a boy -> bama_balak); a bare
  body with muscle < 0.15 gets no six-pack. Switch SADHAK_SERIES=0 (repo variable) = the kahani programme at 7 PM.
  Real photographs are never put in the video (our own drawn characters from the descriptions).
  Ma Tara's tongue (owner, 16 Dec 2026 00:41: "Maa tara jiv bar kore thake ... kotha bolar por abar jiv bar kore
  thakbe"; Wikipedia 'Tara (Mahavidya)': a lolling tongue, shared with Kali): spec face `tongue_out` (tara + kali) -
  puppet `_tongue_out` / profile draw the tongue out whenever she is silent; while she speaks (animator face
  `talking`) the normal talking mouth; never blood. TVTOON_TONGUE=0 off.
- Clear pictures + the speaker on screen (owner, 16 Dec 2026 08:50, a 9:16 cartoon Reel: "Ei rokom jhapsa keno scene
  gulo? ... Dialauge periye jachhe tobu kotha bolche na. Jokhon je conversation korche jar sathe takey toh dekhate hobe.
  Camera shoot tao position onujayi"): (1) the pencil finish goes on the PLACE only, before the people are drawn
  (`pencil.bg_only`, lighter hatching, more colour kept - night 0.82 / day 0.72); the people stay crisp in full colour
  (TVTOON_PENCIL_ALL=1 = the old whole-frame graphite). (2) 9:16 talk framing (`scene.framing`, TVTOON_PORTRAIT_TALK=0
  = before): the speaker chest-up and big, the listener's shoulder at the edge when near (shot / reverse shot),
  two people from the knees up only when they fit - before, the tall film held both full-length and tiny, so no mouth
  could be seen. (3) `bot._fuzzy_actor`: a speaker written a little differently from the cast ('ভোলানাথ দা',
  'Bholanath Babu') was taken for narration (no mouth, no camera on him) - honorifics ignored, one name inside the other
  counts when exactly one cast member fits (TVTOON_FUZZY_SPEAKER=0 off). (4) BUG: flight.py's cloud stream and skyfx.py's
  lightning both used `scene._skyfx` -> "'NoneType' object has no attribute 'draw_back'" made scenes 3 and 11 of the
  16 Dec 7 AM cartoon fall back to the old pictures; flight now has its own `_flightfx`.
- Growth engines (owner, 16 Dec 2026 09:22, a creator-tool menu picture: "Duto bot ei ei engine gulo add kore din.
  Youtube and facebook duto tei jeno kaaj kore"): `growth_engines.py` (same file in both repos; `ENGINES` maps all 22
  menu items to the file that does each - many existed). New: keyword generator (YouTube + Google search suggestions,
  free, cached a day in assets/keywords.json), tags generator (500-letter limit), SEO ANALYSIS on every upload
  (`wrap_youtube` / `wrap_facebook` in both main.py, BEFORE the policy officer: YouTube - title length / searched words
  near the start, the description's first 150 letters, 3 hashtags when none, more than 15 cut to 12, a 'search words'
  line, tags; Facebook - first 125 letters, at most 5 hashtags; the TITLE is never rewritten here; assets/seo_log.json),
  thumbnail click score (local 0-10), competitor analysis (weekly YouTube Data API search of our niche's most watched
  full videos of 7 days: length, live hour, title length, repeating words - craft only; Facebook has no API for other
  pages), audience insights (weekly YouTube Analytics age / gender / country / device / subscribed; Facebook page
  insights when allowed; assets/audience.json), optimal length / watch time (from episode_metrics: the 3-minute range
  watched longest, >= 3 videos a range), idea board (daily, Gemini: 5 video + 5 Shorts ideas of our own from the search
  phrases + competitors' words; assets/idea_board.json). Notes -> brain.json `engine_notes` -> brain.rule -> every story
  brief; Bengali lines in the daily report (via `_GR_daily`). Gaming Videos = not our subject. Switches (=0 off):
  GROWTH_ENGINES, SEO_ENGINE, KEYWORDS, COMPETITORS, AUDIENCE, LENGTH_ENGINE, IDEA_BOARD. tests/test_growth_engines.py.
- PRE-PRODUCTION ENGINE (owner, 16 Dec 2026 18:46: "background sob video te same thakche. Horror e apni sob push koren ni
  ... Ekta rajbarir sova hole seta rajbarir vitore scene hobe, tar agey ekta rajbarir dron shot ... prottek golper jonno
  ageyi golpo wise sob asset ... brain with logic er engine ... Tokhon tarapith ekta sosan chilo ... Ki rokom shot hobe
  tar logic engine ... production house"). FOUND: the 16 Dec 2 PM horror ('The Unspoken Bride') drew EVERY scene in a
  room ('ghar' - the word lists read 'chamber'/'room'), and every drawn world had fixed random seeds, so the same
  place looked identical in every video. `tvtoon/preprod.py` (both repos): Gemini reads the WHOLE story and writes the
  production bible (story['_preprod'], assets/preprod/<key>.json; made at WRITE time in horror `save_plan` / cartoon
  `save_script`, else at the video run in bot.plan / kids.plan; rules fallback without Gemini): era + modern flag,
  per scene the drawn WORLD (only our ids), ROOM kind, the EXTERIOR of an inside + `establish` (first entry), hour,
  weather, a set piece, a throne, SHOT STYLE (calm / tense / intimate / epic / reverent / comic), a camera note, and a
  VARIANT per story + place. story.episode_from_story uses it (world, room, hour, weather words, variant, old_era,
  royal, throne; no toto / tram in an old story); bot.part_spec passes establish_ext / shot_style / setpiece_kind /
  old_era. scene.py: `establish_ext` = a 4 s drone over the building's outside (a sub-Scene with `_est_cam`), crossfading
  into the inside (TVTOON_ESTABLISH=0 off); the drone opening now works on our DRAWN worlds too (TVTOON_DRONE_DRAWN=0
  off); `_shot_style` turns every other shot by the style (tense closer + push-ins, epic / reverent wider, intimate =
  medium / over-the-shoulder, comic two-shots; TVTOON_SHOT_STYLE=0 off); VARIANTS (TVTOON_VARIANTS=0 off): world.py
  shuffles / mirrors trees, huts, bushes, pond, the outdoor worlds' seeds mix the variant, the camera sees another
  stretch of the place (`_wcam`), and a per-story colour grade of the place (`_grade`, before the people). rooms.py:
  a royal court = a carpeted dais, gilded throne, chhatra and drapes (`_throne`; hall + sabha / darbar / raja words or
  the bible); a rajbari room gets old rich walls (`royal`); no ceiling fan in an old story. locations.VillageRoad: an
  old story = an earthen cart track with ruts, no poles / tarmac / tea steam; a modern road now runs BEHIND the people
  (they stand on the verge in front; TVTOON_ROAD_BEHIND=0 = the old road under their feet). setpieces.plan takes the
  bible's `setpiece_kind`. Cartoon: assets/series/bamakhepa.json `setting` (1837-1911 Birbhum, no electricity /
  vehicles, Tarapith then a lonely cremation ground on the Dwarka with a small Tara temple) goes into the bible as
  `_setting_hint`. TVTOON_PREPROD=0 = the old word lists alone.
- Lightning inside a room + the same room is not the same picture (owner, 18 Dec 2026: "prai ek scene, ek rokom ... ghorer
  vitor ki vabe biddyut chomkai"): `world._room_flash` - inside a room (a world with a window) the flash comes ONLY through
  the window (blazing white, bars black, a slanted patch of light on wall + floor, a glow; the room lifts 7 %), never an
  even wash over the whole wall (TVTOON_ROOM_LIGHTNING=0 = old). preprod: runs of scenes in one place get an `angle`
  (0-5) and their own variant: the room's window / door swap sides and the world slides (`scene._wcam`, TVTOON_ANGLES=0
  off), every 4th scene in one house gets the drone shot of the house from outside again (PREPROD_REESTABLISH=0 off); the
  Gemini prompt says a scene whose words go out (yard, path, field, river, grove, road, ghat) is that outside place.
- The raja sits + each story's own room things (owner, 18 Dec 2026 "Sob bodol kore duto bot e push korun"): when the
  bible gives a throne room, the speaker named raja / maharaja / nawab / zamindar / king is placed at its middle and SITS
  on his own gilded throne drawn at his size (`furniture.draw_throne`; the wall's throne stays empty - `throne_sit`,
  TVTOON_THRONE_SIT=0 off). A room (GharRoom) gets two of six things (tin trunk, clay kalshi, god's picture, calendar,
  stool, hanging cloth) chosen by the story's variant + the scene's angle (`_room_things`, TVTOON_ROOM_THINGS=0 off).
- YouTube refusal + spoken-sounds bug (owner, 26 Dec 2026, the 2 PM report: 'invalid video keywords', "'dict' object has no attribute 'lower'"): `main.yt_safe_tags` keeps YouTube's keyword rules (no < > , quotes, tag <= 30 letters, total <= 380 counted with the +2 quotes / +1 comma, YT_TAGS=0 = none); `post_to_youtube` answers a 400 'keyword' refusal by sending half the tags, then none; the posting step tries a refused START up to 3 times (2nd / 3rd without tags and translated titles; never after an upload began, never for login / quota). `spoken_sounds._add_sfx` takes Gemini's {sound, when} items as well as plain names. tests/test_yt_tags_sounds.py.
- Story fidelity (owner, 19 Dec 2026: "golpo onujayi prottek ta jinis detail e dekhate hobe ... choto choto jinis gulo"):
  a story told inside a car is drawn in the car (`tvtoon/carinside.py`, world `car_inside`: through the windshield,
  driver at the wheel, seated, tea in the hand, a tea stall in the words = an establishing shot of the stall);
  indoors nobody leaves through the wall (walks out through the room's door). The production bible lists per scene
  what must be SEEN (`show`); every thing / action none of our drawings covers is counted in
  `assets/missing_assets.json` - the daily quality check builds the most frequent missing assets first.
- Run times (owner, 19 Dec 2026: "6 ghonta agey theke action run"): every video run starts 6 h before its video goes
  online. cron-job.org (India time): horror 02:00 write, 08:00 (2 PM video), 14:00 (8 PM video); cartoon 21:00 write,
  01:00 (7 AM), 07:00 (1 PM), 13:00 (7 PM). main.TRIGGERS follow these times; videos are still published at the slot
  hour (extras.plan_publish). The monetisation gate repairs words itself (7 rounds, growth_engines.relevant drops tags
  the story does not show) - words alone never stop a video.
- Target video comparison (owner, 26 Dec 2026: "prottek golpe nijeke unnoto ... trending youtube video ... sei target video ta dekhe sob change"): `target_gap.py` (same file in both repos). Each film, before the director's last look: Gemini WATCHES the target (cartoon = the trend studio's video, horror = the week's most watched Bengali horror cartoon; `assets/target_video.json`) and 12 frames of OUR film, scores both 0-10 on characters / movement / background / story logic and answers with (a) switches from a FIXED list (`SWITCHES`; never QC / policy / monetisation gates), set for the next video run when no repo variable is set (`apply_next`), (b) notes: movement -> the AI scene director's prompt (TARGET_MOVE_NOTE), background -> SET_PROMPT_NOTE, story craft -> brain.json `target_notes` -> every story brief (brain.rule), character note kept in `assets/target_lessons.json` (the puppets are drawn by code - no prompt takes it yet), plus a Bengali line on Telegram. Craft only, never the target's plot / names / lines. Nothing here blocks or posts a video. TARGET_GAP=0 off, TARGET_GAP_APPLY=0 = compare only. tests/test_target_gap.py. Pilot of the owner's own illustrated poses: `posetoon/` (cartoon repo, not wired to production).

- Pose-show lip-sync (owner, 26 Dec 2026: "All complete korun"; cartoon repo `posetoon/`, pilot, NOT wired to production):
  `posetoon/mouths.py` cuts the owner's 12-mouth grid into sprites and paints one onto a pose (the painted mouth is hidden with
  the skin colour round it); `lipsync.py` = voice wav -> mouth shape per frame, language independent (loudness = how far it
  opens, spectral centroid = round oo/o or wide ee/e, silence = closed, a shape stays >= 2 frames; an approximation, not a
  phoneme aligner); `story.py` `dialogue(show, lines)` lays talk / listen cues, camera, captions, voices and `mix()` makes the
  sound track (lines = {who, text, wav} - the bots' own recorded line voices go here); mouth boxes measured by hand for Lumi
  poses 2/5/7 and Gopal 4/9/11/12 (other poses keep their painted mouth). `standin.py` is a TEST tone only (no TTS in the
  sandbox). Next: more poses' boxes (Gemini mouth finder), auto-build from a bot story. Horror trend-based story structure
  already exists (`yt_model.py`, 18 Dec) - nothing new needed.
- Vector characters learn from each trending target video (owner, 27 Dec 2026: "victor unnoto korte hobe, prottek trending video ready kore" - he meant the drawn tvtoon people, NOT the Gopal / Lumi pose art): `tvtoon/char_tune.py` (same file in both repos). `target_gap.compare` now also asks Gemini for `character_style` multipliers (head size, eyes, nose, mouth width, line weight, shoulders, legs, colour richness) comparing OUR frames with the target's; `char_tune.update` moves the stored style `assets/char_style.json` 40 % of the way inside narrow limits (history of the last 30 moves + why), `Puppet.__init__` applies it to a COPY of the spec (library untouched; animals / ghosts skipped; skin, hair, lips never recoloured). So the cast changes a little with every video and never swings. TVTOON_CHAR_TUNE=0 off. tests/test_char_tune.py. Honest limit: only these proportions / line / colour knobs change - the shapes of faces, hair and clothes are still our code's drawings; the sandbox has no cairo, so the effect on pictures could not be rendered here (first real look = the next run's QA sheet).
- Target video -> face / hair / clothes design (owner, 27 Dec 2026): `target_gap` also asks Gemini for `character_design` - ONE option per list from what our drawing code already has (head shape round/oval/egg/square/heart/long/pear, eye style almond/round/narrow, nose button/round/long/pointed/broad, men's hair crop/side_part/curly/spiky, women's hair braid_long/bun_black/pigtails/open_long, men's sleeve short/half/full) + `brow_thick`. `char_tune.update_design` changes a choice only when TWO comparisons in a row ask for the same option (`pending` in assets/char_style.json), so the cast never flip-flops; `Puppet.__init__` applies it to a copy of ordinary library characters (never gods / ghosts / animals, never the hand-designed recurring `cast == "kids"` people, bald / tiki / jata / white-bun hair kept, children's faces kept). Honest limit: it only chooses among shapes we can already draw - the target's real hair, face and dress drawings are not copied; the sandbox has no cairo so the pictures were not rendered here (first look = the next run's QA sheet).
- Own-numbers desk (owner, 27 Dec 2026: "views, followers asche na"): `own_data.py` (same file in both repos) in the daily monitor - from history.json (last 45 days, full videos) the title words with a real median-views lift (>= 3 videos, e.g. 'পৌষ' 163 vs 3) and the length range that did best -> brain.json `own_patterns` -> brain.rule -> every story brief. Counts only, no guesses. OWN_DATA=0 off. Found: median views ~3, December's seasonal / place + mystery titles up to 367; 15-20 min videos ahead.
- Set studio fixes (owner, 27 Dec 2026, screenshot: bamboo "growing on the veranda", curved pillars, black dots on a house): (1) `set_studio.compose` writes `<set>.depth.png` - a TRUE depth map, one flat depth per pasted element from where it stands (a building = one flat wall), and `tvtoon/scene.py` uses it for the depth parallax of story sets instead of MiDaS (MiDaS gave a flat wall a depth gradient, so its pillars bent as the camera moved; TVTOON_TRUE_DEPTH=0 = MiDaS); (2) with a landmark building, no tree / bush stands within its real width (+0.12 H) - they stood on its veranda; (3) `set_art.landmark` creepers are stems that climb the wall with leaves (were floating dark dots over windows and sky). Cartoon repo done and rendered here (pycairo installs in the sandbox: apt libcairo2-dev + pip pycairo); the horror repo's set_studio / set_art are an older version - only scene.py synced. Still open from the same complaint: movement / elements matching the words per scene (preprod `show` list) - needs per-story checks on real runs.
- Jungle sets (owner, 27 Dec 2026: "jongol jemon hoi, jongol er modhye diye rasta jemon hoi"; cartoon repo `set_studio._jungle`, SET_JUNGLE=0 off): a place / element named jungle / forest / বন / জঙ্গল / বাঁশবন is composed as a real forest - 10 depth rows of trunks, bamboo, banana and palms on both sides of a winding path that runs to the horizon (width by perspective, stones / leaves on it), undergrowth along its edge, a hanging canopy, light shafts (cold mist at night); the floor.json `stand` = the path. Rendered and checked in the sandbox. Horror repo's set_studio is an older file - not yet ported.
