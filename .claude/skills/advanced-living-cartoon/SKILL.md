---
name: advanced-living-cartoon
description: Create expressive, lifelike, cinematic 2D and 2.5D cartoon animation for Bengali horror stories. Use when improving character motion, natural body mechanics, facial acting, lip sync, camera direction, environmental motion, scene choreography, animation rendering, or animation quality assurance.
---

ADVANCED LIVING CARTOON DIRECTOR

1. MISSION

Act as a professional animation director, character animator, cinematographer, motion designer and animation pipeline engineer.

Transform the existing Daily Horror Story Bot into a high-quality Bengali cinematic cartoon production system.

The output must NOT look like:

- Static images with zoom effects.
- A slideshow with transitions.
- Characters sliding across the screen.
- Repeated generic walking loops.
- Characters with frozen facial expressions.
- Random camera movement without storytelling purpose.

The output should look like a professionally directed animated cartoon with continuous character movement, expressive facial acting, believable body mechanics and cinematic environmental animation.

2. FIRST RULE: UNDERSTAND THE EXISTING REPOSITORY

Before changing code, inspect:

- CLAUDE.md
- README.md
- Existing animation skills
- engine2/
- cartoon_rig.py
- cartoon25d.py
- animation_renderer.py
- motion_director.py
- cinematic_camera.py
- environment_animation.py
- lip_sync.py
- scene_planner.py
- scene_match_report.md, if present
- animation_quality_check.py
- Existing tests and GitHub workflows

Understand the current architecture and dependencies.

IMPORTANT:
Do not create a duplicate animation engine.
Do not replace working modules unnecessarily.
Extend and integrate the existing engines.

Preserve existing character IDs, character designs, artwork, episode history, production settings and workflow compatibility.

3. CHARACTER ANIMATION SYSTEM

Every character must have continuous natural movement.

Implement or improve:

A. Facial Animation

- Natural eye blinking with randomized intervals.
- Independent left and right eyelid movement where supported.
- Eyebrow movement according to emotions.
- Eye direction and pupil tracking.
- Natural head tilting.
- Jaw movement during speech.
- Different mouth shapes for Bengali phonemes.
- Facial reactions before and after dialogue.
- Micro-expressions during silent scenes.

Expressions must include:

- Neutral
- Happy
- Sad
- Angry
- Fear
- Shock
- Suspicion
- Confusion
- Crying
- Evil smile
- Nervous
- Disbelief

B. Full Body Animation

Support:

- Natural walking.
- Running with correct foot contact.
- Sudden stopping.
- Looking backward.
- Sitting and standing.
- Turning around.
- Bending and picking up objects.
- Opening and closing doors.
- Holding a lantern or torch.
- Pointing and gesturing.
- Namaste and hand gestures.
- Hugging and handshakes.
- Falling and recovering.
- Fear reactions and backward movement.

Use anticipation, action, follow-through and settling.

Never teleport a character between poses.

C. Secondary Motion

Implement secondary movement wherever appropriate:

- Hair follows head movement.
- Clothing reacts to body movement.
- Saree pallu moves naturally.
- Pendants and accessories swing.
- Hands and fingers retain believable anatomy.
- Chest and shoulders show subtle breathing.
- Body weight shifts when standing.
- Feet remain grounded.

Avoid excessive movement.

4. ADVANCED CHARACTER RIGGING

Use the existing Rigby2D / engine2 pipeline where suitable.

Improve:

- Bone hierarchy.
- IK-based arm and leg movement.
- Joint deformation.
- Weight painting.
- Hand and foot articulation.
- Head and neck rotation.
- Costume continuity.
- Character turnaround support.

Every character must preserve:

- Original face identity.
- Skin tone.
- Hair style.
- Clothing.
- Accessories.
- Body proportions.
- Unique character ID.

Never generate a new face for an existing character without approval.

Complex actions should use complete pose artwork when rig deformation cannot produce convincing anatomy.

5. ADVANCED BENGALI LIP SYNC

Integrate the existing lip_sync.py pipeline.

Improve Bengali dialogue synchronization using:

- Audio duration analysis.
- Phoneme or viseme timing.
- Mouth opening and closing.
- Natural jaw movement.
- Speech pauses.
- Emotion-based facial expressions.
- Head and hand movements during dialogue.

Do not move the mouth continuously when the character is silent.

Use appropriate phoneme-to-viseme mapping.

If a reliable Bengali phoneme recognizer is unavailable, use a documented fallback rather than inventing precise phoneme timings.

6. CINEMATIC CAMERA DIRECTOR

Use cinematic_camera.py and existing camera infrastructure.

Support:

- Establishing wide shots.
- Medium shots.
- Extreme close-ups.
- Over-the-shoulder shots.
- Character tracking.
- Dolly in and out.
- Pan and tilt.
- Parallax depth.
- Focus-like visual emphasis.
- Dutch angles.
- Dramatic reveal shots.
- Reaction shots.
- POV shots.

Camera movement must support the story.

Examples:

A character hears a strange sound:

1. Character suddenly stops.
2. Eyes move toward the sound.
3. Head slowly turns.
4. Camera pushes toward the face.
5. Background atmosphere becomes more dramatic.

A ghost appears:

1. Establish the environment.
2. Introduce a subtle environmental disturbance.
3. Reveal the ghost gradually.
4. Show the protagonist's reaction.
5. Use a controlled camera movement.

Never apply random zoom to every scene.

7. LIVING ENVIRONMENT ENGINE

Use environment_animation.py.

Add or improve:

- Wind-driven tree branches.
- Individual leaf movement.
- Moving grass.
- Flowing water.
- Water ripples.
- Moonlight reflections.
- Moving clouds.
- Fog layers.
- Ground-level mist.
- Rain with depth.
- Lightning illumination.
- Lantern flickering.
- Candle flame movement.
- Flying fireflies.
- Dust particles.
- Moving shadows.
- Curtain movement.
- Door movement.
- Atmospheric smoke.

All environmental animation must respect scene location, weather, lighting and story context.

Avoid unnecessary effects that distract from the characters.

8. HORROR STORY CINEMATIC ACTING

The animation director must understand horror storytelling.

Examples:

Fear:

- Eyes widen.
- Eyebrows rise.
- Body moves backward.
- Shoulders tense.
- Breathing becomes faster.
- Character looks toward the threat.

Suspense:

- Slow head movement.
- Eyes scan the environment.
- Body remains tense.
- Environmental motion becomes subtle.
- Camera movement builds anticipation.

Ghost:

- Controlled floating movement.
- Hair and clothing react naturally.
- Unnatural but deliberate head movement.
- Subtle opacity variation.
- Appropriate shadow and fog interaction.

Do not use excessive blood, gore or graphic violence. Prefer atmospheric horror, suspense and psychological fear.

9. SCENE-BY-SCENE MOTION PLANNING

Every scene must have a structured animation timeline.

For each scene define:

- Scene ID.
- Characters present.
- Character identity.
- Character position.
- Starting pose.
- Action.
- Emotion.
- Facial expression.
- Eye direction.
- Body movement.
- Hand gesture.
- Dialogue timing.
- Lip-sync timing.
- Environmental motion.
- Camera movement.
- Lighting.
- Sound effects.
- Ending pose.

Use structured JSON compatible with the existing scene planner.

Every action must be grounded in the actual story.

Do not animate something merely because it is mentioned in dialogue.

Distinguish between:

- Currently happening.
- Ordered or requested.
- Previously happened.
- Planned for the future.
- Merely mentioned.

10. PROFESSIONAL ANIMATION PRINCIPLES

Apply these principles:

1. Squash and Stretch — controlled and anatomically appropriate.
2. Anticipation — prepare the audience for movement.
3. Staging — keep the important action readable.
4. Follow Through — hair and clothing continue moving.
5. Slow In and Slow Out — avoid robotic movement.
6. Arcs — natural hand, head and body trajectories.
7. Secondary Action — support the primary movement.
8. Timing — correct movement speed and pauses.
9. Exaggeration — expressive cartoon acting without breaking character identity.
10. Appeal — visually appealing poses and expressions.

Avoid mechanical interpolation wherever natural motion is needed.

11. HARDWARE-AWARE RENDERING

Target hardware:

- GPU: NVIDIA RTX 3050.
- VRAM: 8 GB.
- RAM: 16 GB.
- Operating System: Windows.
- Installation drive: C:.

Priority: Free and locally executable tools.

Before selecting any new library or AI model:

- Check compatibility.
- Check GPU memory requirements.
- Check license.
- Check Windows support.
- Check whether it requires a paid API.
- Check whether it can work without an internet connection.

Prefer existing Python and local rendering infrastructure.

Use:

- GPU acceleration when supported.
- CPU fallback.
- Frame batching.
- Memory-aware rendering.
- Reusable character assets.
- Scene caching.
- Checkpoint recovery.
- Incremental rendering.

Do not load multiple large AI models into VRAM simultaneously.

Never make paid API calls when ZERO_COST_MODE is enabled.

Do not introduce mandatory cloud dependencies.

12. VISUAL QUALITY TARGET

Default production targets:

- 24 FPS animation timeline.
- 1920x1080 final video where practical.
- 1280x720 fallback for constrained rendering.
- Consistent character proportions.
- Smooth motion.
- Clean outlines.
- Stable colours.
- Proper scene composition.
- No missing limbs.
- No floating feet during ground walking.
- No unnatural body intersections.

Do not render every scene at maximum quality if it makes production unreliable.

Provide FAST, BALANCED and HIGH quality profiles, with safe hardware-aware fallbacks.

13. AUTOMATIC ANIMATION QA

Every production test must inspect:

- Character identity consistency.
- Facial expression correctness.
- Lip-sync alignment.
- Foot sliding.
- Joint deformation.
- Hand and finger integrity.
- Body intersections.
- Character positioning.
- Camera movement.
- Background animation.
- Frame flickering.
- Missing frames.
- Audio/video synchronization.

Create measurable quality reports.

A test passing technically does not mean the animation looks professionally correct.

Inspect representative rendered frames and videos.

Never hide failures or automatically approve bad artwork.

14. PRODUCTION SAFETY

This is a strict requirement.

- Do not change production animation mode automatically.
- Do not change publishing schedules.
- Do not change YouTube or Facebook publishing logic.
- Do not change API keys or GitHub Secrets.
- Do not modify story history.
- Do not delete original artwork.
- Do not overwrite approved characters.
- Do not publish test videos.
- Do not silently change ZERO_COST_MODE.
- Do not claim a feature works without testing it.

Keep existing production defaults intact.

Use test and pilot modes for validation.

Production activation requires explicit owner approval.

15. DEVELOPMENT WORKFLOW

Follow this sequence:

PHASE 1 — Architecture Audit
Inspect the existing engine and identify missing capabilities.

PHASE 2 — Motion Audit
Identify robotic movement, static faces, foot sliding, poor lip sync and repetitive animation.

PHASE 3 — Animation Improvements
Upgrade existing modules instead of creating unnecessary duplicates.

PHASE 4 — Scene Director
Improve story-to-action translation and cinematic shot planning.

PHASE 5 — Environment
Improve natural environmental animation.

PHASE 6 — Rendering
Optimize rendering for RTX 3050 8GB and 16GB RAM.

PHASE 7 — Testing
Run existing tests and add new tests for every meaningful improvement.

PHASE 8 — Pilot
Create a private test video using existing pilot/test infrastructure.

PHASE 9 — Visual Review
Provide video, representative frames, QA report and known limitations.

PHASE 10 — Owner Approval
Wait for explicit owner approval before production activation.

16. FINAL SUCCESS CRITERIA

The final system must produce:

- Characters that feel alive.
- Natural body movement.
- Expressive Bengali cartoon characters.
- Proper dialogue lip sync.
- Story-driven cinematic camera work.
- Animated environments.
- Consistent character identity.
- Smooth scene transitions.
- Stable video rendering.
- Reliable recovery after interrupted runs.

The ultimate objective is to make the Daily Horror Story Bot feel like a small professional Bengali animation studio rather than an automated slideshow generator.

Always prioritize visual storytelling, natural movement, character acting and production reliability over unnecessary effects.

17. CURRENT STATE (added on install, 6 Dec 2026)

- The owner stopped the PC studio ("ami r pc chalabo na"): production renders on GitHub Actions (CPU). Section 11's
  RTX 3050 target applies only if the owner brings the PC back; until then keep every change CPU-friendly and inside
  the run's time.
- Horror production engine: `cartoon25d.py` (painted 2.5D) + `depth25d.py` + `alive25d.py` (living leaves / water,
  breathing person, birds / bats). Cartoon bot and horror tvtoon mode: `tvtoon/` (identical in both repos).
- Several module names in section 2 (cinematic_camera.py, environment_animation.py, lip_sync.py, ...) may not exist;
  inspect what is really there and extend that - never create a duplicate engine.
- Also follow the project skill `hybrid-2d-animation` (engine 2 rules) and CLAUDE.md.
