# SKS Production - horror production system (audit, 11 Dec 2026)

The owner's "ULTIMATE MASTER PROMPT" (11 Dec 2026) asks for a complete production pipeline. Most of it already runs
in this repository; this page maps every module of that prompt to the code that does the job, says honestly what is
missing, and lists what was added on 11 Dec 2026. Details of each piece are in `CLAUDE.md` (one bullet per change).

Everything runs on GitHub Actions (Ubuntu CPU runners, no GPU, the owner's PC is off). Paid services: none. Free tiers
used: Gemini (story, voices, checks; daily limits), Cloudflare Workers AI (pictures; ~90 a day safety budget,
`prodreport.py`), Freesound CC0 sounds, YouTube Data / Analytics API, Facebook Graph API.

| Prompt module | Where it lives | State |
|---|---|---|
| Story research | `discovery.py`, `craft_school.py` (craft + cinema skills), `true_web_story` + `fact_keeper` in `main.py` (8 PM reported account, labelled 'লোকমুখে প্রচলিত', content fixed to the source) | working |
| Horror story intelligence | `main.py` writer team (pitch room `studio_house.py`, `story_variety.py` shapes, `universe_rule` Kuyashapur, `brain.rule()`), STORY_STRENGTH rules, `story_doctor` | working |
| Story originality | `originality.py` **(new, 11 Dec)** local DNA ledger `assets/story_dna.json` + `monetize_gate.similar` before posting | working (new) |
| Story quality validation | `story_doctor` scores, 1st AD rewrite (`studio_crew.first_ad`), 5-person test audience, strict listener, script coordinator | working |
| Script & dialogue | scenes with lines / action / mood / place / ambience; dialogue coach, censor, consultant, clearance, punch-up (`studio_crew.py`) | working |
| Character & scene bible | `assets/continuity_bible.json` (`autopilot.py`), series voice memory, cast sheet | working |
| Cinematic production | painted 2.5D engine `cartoon25d.py` + `depth25d.py` (depth parallax, fog, rays, shadows) + `alive25d.py` (leaves, water, breathing, birds only under open sky) + `act25d.py` (faces, blink, jaw, PARTIAL) + `walkcycle.py` (walking only with approved pose packs) | working; real walking/turning limited (one painted picture per shot) |
| Sound design | `composer.py` (own drones / raga motifs), Freesound CC0 with relevance + SOUND_BAN, ducking mixer, ghost voice chain, `licenses.json` | working |
| Thumbnail intelligence | `thumb_story.py` (story blueprint, hook line, quality loop, **three concepts A/B/C - new**), `thumb_director.py` (designs, horror genre look - new), `thumb_tester` (studio_crew) | working |
| Title & metadata | `honest_meta`, policy officer (`autopilot.py`), `monetize_gate.check_words`, chapters, hashtags | working |
| Video quality control | `episode_ledger.py` QC gate (decode, black, frozen, frame rate, sound drop-outs), `tvtoon/inspect_ai.py`, `picture_inspector`, `monetize_gate.py` | working |
| Publishing | `post_to_youtube` / `post_to_facebook` (`main.py`, `extras.py`), scheduled publishAt, Reels, Story, duplicate guard (`slot_done`, `reel_ledger.json`) | working |
| Analytics | `brain.py` (best / weakest videos, retention `drop_lessons`), line timelines + YouTube retention (`autopilot.py`), thumbnail tester (CTR 48 h), second chance titles, weekly / monthly reports + `growth_report.py` **(new)**: per-episode reports from the platforms' own numbers (views, watch minutes, average %, subscribers, opening at 25 %, biggest drop, TRAFFIC SOURCES; Facebook views / average watch), `assets/episode_metrics.json`, cautious lessons only with >= 5 episodes a group -> `brain.json` growth_notes -> the next brief | working (new); impressions / CTR are not in the YouTube Analytics API, so never claimed |
| Next-episode optimisation | `brain.rule()` and craft skills in every brief, `credit_from_history`, directors' meeting rules | working |
| Content calendar | cron-job.org dispatch (02:00 write, 10:00 / 16:00 video runs IST), night assets, 1st AD, self-heal (`autopilot.heal_plan`) | working |

## Added on 11 Dec 2026
* `originality.py` - the story's DNA (summary, opening, ending, reveal, lines, ghost, names, place, shape) is
  compared with every earlier story; "repeat" = the 1st AD writes the story again once before production. Series
  stories may keep their people. `ORIGINALITY=0` off.
* Three thumbnail concepts (`thumb_story.CONCEPTS`): A cinematic supernatural = the main thumbnail; B psychological
  fear = the second thumbnail (its own picture when the Cloudflare budget has > 20% left, else the first one
  mirrored; `THUMB_CONCEPT_B=0` = always mirrored); C mystery = a ready prompt in `work/thumbnail_concepts.json`.
* Horror genre look (dark styles, ghost-dominant cameras, `HORROR_GENRE` prompt rule, `horror_grade`, 'ভূতের গল্প'
  badge, QC point reads_as_horror_at_a_glance).

* `growth_report.py` - the growth desk (both repos): daily episode reports + lessons; `GROWTH_REPORT=0` off.

## Honest limits
* Blender / EEVEE is not used: the GitHub CPU runners and the 6-hour job limit make a Blender render of a 15-25 min
  episode impractical; the painted 2.5D engine (OpenCV + Pillow + FFmpeg + MiDaS depth) does the camera, depth and
  living-background work instead.
* No CTR or "viral" claim is made anywhere; the thumbnail tester decides only after 48 h of real impressions.
* Free daily limits (Gemini voices / text, Cloudflare pictures) cap how many remakes a video can get.
