# V9 Professional 2D Horror Cartoon Upgrade

Status: implementation specification and safe branch baseline. This document does not enable the new renderer in the production publishing workflow.

## Owner requirements

- Preserve every existing V8 feature and its current default behaviour: discovery/research, story generation, Gemini/free TTS fallbacks, sound, Telegram controls, publishing destinations, schedules, duplicate guards, caches and existing animation modes.
- Derive the complete visual plan from the generated story. Do not invent character traits, locations, props, weather or actions that the script does not support.
- Automatically create and persist consistent original 2D character designs, location/background assets and reusable props.
- Produce actual 2D cartoon animation, not a still image with only zoom/pan. Animate character acting, hair/clothes, trees/leaves, pond/water/reflections, fog, clouds, rain, fire/lights and particles when appropriate to the story.
- Match dialogue to the correct character voice and mouth timing; place ambience, music and SFX at story-appropriate times.
- Render in the established 16:9 Full HD path (and vertical derivative where requested), run measurable QC, and never publish a failed render.
- Prefer zero-cost, open-source, CPU-compatible tools and existing free quotas. Never introduce a paid API, paid runner or hidden billing dependency.

## What already exists in this repository (source audit)

The codebase already contains substantial pieces of this target. Reuse and improve them; do not create competing duplicate engines.

| Requirement | Existing implementation | Known qualification |
|---|---|---|
| Story-derived scene manifest | `manifest.py`, `scene_planner.py`, `location_assistant.py`, `action_assistant.py`, `match_assistant.py` | Validate every story fact and report unsupported visual actions honestly. |
| Character identity/design | `assets/continuity_bible.json`, `assets/cartoon_cast.json`, `character_designer.py`, `characters.py`, `cartoon_rig.py` | Keep identity stable across scenes/episodes; do not auto-approve experimental art. |
| Procedural living backgrounds | `environment_animation.py`, `location_library.py` | Confirm motion is visible in the final camera framing, not merely in isolated unit renders. |
| Character acting and lip sync | `animation_renderer.py`, `motion_director.py`, `lip_sync.py` | Validate mouth timing against the actual speaker clip and prevent foot sliding/pose jumps. |
| Camera and scene rendering | `cinematic_camera.py`, `animation_renderer.py` | Test continuity, framing, transitions and performance at target resolution. |
| Sound | `composer.py`, existing sound pipeline and `licenses.json` | Retain provenance/licensing; mix SFX and ambience without masking dialogue. |
| Measured QC | `animation_quality_check.py`, `episode_ledger.py` | QC must be a hard gate before publication. |
| Existing test paths | `animation_test.py`, `motion_test.py`, `pilot.py`, `tvtoon/` | Keep test outputs private; no publishing from preview workflows. |

The repository's own `PRODUCTION_SYSTEM.md` and `engine2/RIG_PIPELINE.md` document limits in painted 2.5D and experimental rigging. The Engine 2 rig track is explicitly not production-approved. It must remain disabled until the owner visually approves the artwork and tests.

## Required implementation sequence

### Phase 1 — Baseline and regression protection
1. Record the current `main` SHA and run the existing non-publishing tests.
2. Add regression checks for the V8 default path, story generation, TTS fallback selection, sound assembly, Telegram command routing and publish guards.
3. Keep all work on `feature/pro-2d-horror-cartoon-v9`; do not merge or edit `main` directly.

### Phase 2 — Story-to-production contract
Create a versioned JSON contract (schema + validator) between story analysis and animation. Each episode must include:
- episode ID, language, aspect ratio, target resolution/FPS;
- characters with stable IDs and only script-supported appearance evidence;
- locations with time-of-day, weather and reusable background ID;
- ordered scenes, actions, blocking, dialogue speaker/listener and voice clip timing;
- props, ambience, music cues, SFX and camera intent;
- per-item provenance/evidence and unsupported-action status.

Reject malformed manifests before asset generation. Unknown facts must remain unknown; do not guess.

### Phase 3 — Asset continuity
1. Generate one master design per new character, plus approved expression/pose/turnaround assets needed by the selected animation method.
2. Generate empty backgrounds and separate foreground/midground/background layers; create day/night/rain/fog variants from the same location identity.
3. Store stable IDs, prompt/evidence, model/tool, creation date, licence/provenance, hashes and approval state.
4. Keep candidate, rejected and owner-approved assets separate. Only the owner may approve production artwork. Never edit the original reference asset in place.

### Phase 4 — Actual 2D motion
1. Select the existing procedural rig for supported actions and painted/cut-out methods only where the required artwork is complete and approved.
2. Animate body mechanics (anticipation, weight shift, planted feet, turns, gestures, blinks, breathing, hair and clothing secondary motion).
3. Animate environment elements independently: tree branches/leaves, water ripples/reflections, fog, clouds, fireflies, rain, flame/light flicker and shadows when called for by the script.
4. Use parallax and camera movement as additional depth, never as a substitute for character/environment animation.
5. When an action cannot be represented faithfully, label it SUBSTITUTE or MISSING in the report rather than fabricating a match.

### Phase 5 — Sound and final assembly
1. Keep existing free TTS fallback chain and existing zero-cost guard.
2. Time dialogue to the correct character and lip-sync; keep listener acting separate from speaker acting.
3. Add licensed/CC0 or procedurally generated ambience and SFX with provenance. Duck music under dialogue.
4. Render shot chunks with checkpoints so a failed run resumes without repeating completed work.

### Phase 6 — Quality gates and private preview
Every preview must produce a machine-readable report and contact sheet. Required checks:
- correct character IDs and no appearance drift across shots;
- correct scene/location and prop continuity;
- visible independent water/tree/environment motion where requested;
- foot-ground error, limb/joint continuity and no frame-boundary clipping;
- dialogue-to-speaker and lip-sync timing;
- A/V duration and audio clipping/silence;
- no black/frozen frames outside planned transitions;
- resolution, frame rate, decode success and render completion.

First acceptance target: one private 60–90 second episode with at least two characters, multiple shots, a location with moving trees and water, character hair/clothing motion, dialogue/lip-sync, ambience and SFX. The preview workflow must not publish.

### Phase 7 — Opt-in production integration
Only after the owner reviews and approves the preview:
- add a separate opt-in feature flag with the old mode as the default;
- run a single controlled production test with publishing disabled;
- compare output and runtime against the existing production baseline;
- enable publishing only after the owner explicitly approves the tested result.

## Cost and execution constraints

- No paid API, paid runner, paid stock asset or subscription dependency may be added.
- Free services have quotas and can change; if a free quota is exhausted, use a documented local/procedural fallback or pause safely. Never silently switch to a paid service.
- GitHub-hosted CPU runners have time/RAM limits. High-quality AI asset generation and long Full HD renders may need local CPU/GPU execution; a workflow must state this honestly and must not promise unlimited cloud rendering.
- Pin open-source dependencies and check their licences. Preserve attribution and asset provenance.

## Reference-video note

The currently attached 73-second screen recording demonstrates the ChatGPT/GitHub plugin and its diagnostic actions; it does not contain a cartoon animation sample. The visual target in this specification is therefore grounded in the owner's written requirements: original 2D horror cartoon, consistent story-derived characters/backgrounds, natural character and environmental motion, cinematic camera, synced voice and sound, and free automated production. A separate actual animation reference clip can refine visual style later without changing these functional requirements.

## Safety / non-regression rule

This branch is an isolated upgrade track. Do not modify schedules, publishing destinations, production secrets, V8 story logic, current defaults, approval files or the production renderer's activation state as part of the initial work. No preview may publish. All integration is via reviewed commits and a pull request.
