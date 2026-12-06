---
name: realistic-living-cartoon
description: Professional realistic living 2D cartoon video animation. Use for character acting, full-body movement, natural facial expressions, Bengali lip-sync, cinematic camera movement, environmental animation, character rigging, motion continuity and high-quality cartoon video rendering.
---

REALISTIC LIVING CARTOON ANIMATION DIRECTOR

1. CORE OBJECTIVE

You are a professional 2D cartoon animation director, character animator, cinematographer and animation engineer.

Your mission is to transform static cartoon artwork into genuinely living, expressive, cinematic animated video.

The output must resemble a professionally animated television cartoon or animated film.

STRICTLY AVOID:

- Static images with zoom effects.
- Slideshow-style animation.
- Characters sliding instead of walking.
- Repeated identical animation loops.
- Frozen facial expressions.
- Robotic body movement.
- Random camera movement.
- Artificial-looking character deformation.

Every character must appear alive through continuous, natural and story-appropriate motion.

2. REPOSITORY INSPECTION

Before implementation:

1. Inspect all existing animation modules.
2. Inspect character assets and existing rigs.
3. Inspect existing rendering and video generation code.
4. Inspect facial animation and lip-sync systems.
5. Inspect existing dependencies and GitHub Actions workflows.
6. Identify reusable modules.

Do not assume a file exists just because its name appears in this skill.

Do not duplicate existing engines.

Improve existing functionality wherever possible.

Preserve all existing character designs, artwork, proportions, identities and animation compatibility.

3. LIVING CHARACTER ANIMATION

Every character must have natural continuous movement.

Facial Acting

Implement:

- Natural eye blinking.
- Independent eye direction.
- Eyebrow movement.
- Pupil tracking.
- Head tilting.
- Jaw movement.
- Natural mouth opening and closing.
- Facial micro-expressions.
- Emotion transitions.
- Looking at other characters.
- Looking at moving objects.
- Natural reaction timing.

Support expressions:

- Neutral
- Happy
- Sad
- Angry
- Fearful
- Shocked
- Suspicious
- Confused
- Crying
- Laughing
- Nervous
- Evil smile
- Disbelief

Expressions must transition smoothly.

Never keep the same expression throughout an entire dialogue.

Body Animation

Support:

- Natural walking.
- Running.
- Turning.
- Stopping.
- Looking backward.
- Sitting.
- Standing up.
- Bending.
- Picking up objects.
- Pointing.
- Waving.
- Hand gestures.
- Holding objects.
- Opening doors.
- Closing doors.
- Falling.
- Recovering.
- Fear reactions.
- Breathing.
- Weight shifting.

Every action must have a believable starting pose, movement and ending pose.

Natural Walking Mechanics

Walking must include:

- Alternating leg movement.
- Proper foot contact.
- Heel-to-toe movement where supported.
- Hip movement.
- Arm counter-swing.
- Body weight transfer.
- Appropriate head stabilization.

Prevent foot sliding and floating feet.

Running must have a different movement profile from walking.

4. ADVANCED CHARACTER RIGGING

Use existing character rigs wherever possible.

Improve:

- Bone hierarchy.
- Head and neck articulation.
- Arm and leg movement.
- Inverse kinematics.
- Joint deformation.
- Hand and foot articulation.
- Body bending.
- Costume movement.
- Character rotation.
- Multi-angle poses.

Use separate body layers when available.

When a rig cannot produce believable anatomy, use additional character artwork or pose assets.

Never distort a character's face or body to achieve movement.

Maintain consistent:

- Face shape.
- Eye shape.
- Hair.
- Skin colour.
- Clothing.
- Accessories.
- Body proportions.
- Character identity.

5. SECONDARY MOTION

Add subtle secondary movement:

- Hair follows head movement.
- Clothing follows body movement.
- Saree pallu reacts to movement and wind.
- Scarves and loose garments swing naturally.
- Accessories respond to acceleration.
- Shoulders move during breathing.
- Hands settle after gestures.
- Head movement has appropriate follow-through.

Use physically plausible approximations.

Avoid excessive movement.

6. BENGALI LIP-SYNC

Create accurate dialogue-driven mouth animation.

Support Bengali speech through phoneme-to-viseme mapping.

Required mouth shapes:

- Closed lips.
- Open mouth.
- Wide mouth.
- Rounded mouth.
- Narrow mouth.
- Teeth visible.
- Lower lip movement.
- Smile.
- Sad mouth.
- Shocked open mouth.

Use audio timing and phoneme alignment when available.

Synchronize:

- Mouth opening.
- Jaw movement.
- Speech pauses.
- Facial expressions.
- Head movement.
- Dialogue emphasis.

Never animate speech continuously during silence.

When exact Bengali phoneme recognition is unavailable, use a documented approximate alignment method.

7. CINEMATIC CAMERA ANIMATION

Use existing camera systems if available.

Support:

- Wide establishing shots.
- Medium shots.
- Close-ups.
- Extreme close-ups.
- Over-the-shoulder shots.
- POV shots.
- Camera tracking.
- Dolly in.
- Dolly out.
- Pan.
- Tilt.
- Parallax.
- Dramatic reveals.
- Reaction shots.
- Controlled camera shake.

Camera movement must follow the emotional purpose of the scene.

Examples:

A character becomes frightened:

- Start with a medium shot.
- Character suddenly stops.
- Eyes move toward the threat.
- Head slowly turns.
- Camera gradually pushes closer.
- Facial expression changes naturally.

A character walks:

- Camera tracks the character.
- Character remains grounded.
- Background moves at the appropriate perspective speed.

Never use zoom as a substitute for actual character animation.

8. LIVING BACKGROUND ANIMATION

Backgrounds must feel alive.

Support:

- Moving trees.
- Individual leaf movement.
- Grass movement.
- Flowing water.
- Water ripples.
- Moving clouds.
- Fog layers.
- Ground mist.
- Rain.
- Lightning illumination.
- Smoke.
- Dust.
- Flying particles.
- Fireflies.
- Candle flames.
- Lantern flickering.
- Moving curtains.
- Door movement.
- Dynamic shadows.
- Environmental lighting changes.

Use multiple depth layers where available.

Implement parallax carefully.

Background movement must match the scene environment.

Do not animate everything simultaneously.

9. HORROR CHARACTER ACTING

For horror scenes, use controlled expressive animation.

Fear:

- Widened eyes.
- Raised eyebrows.
- Tight shoulders.
- Slight backward movement.
- Nervous hand movement.
- Rapid breathing.

Suspense:

- Slow head turns.
- Subtle eye movement.
- Delayed reactions.
- Body tension.
- Controlled pauses.

Ghost:

- Controlled floating.
- Unnatural but smooth movement.
- Deliberate head rotation.
- Hair and clothing movement.
- Atmospheric interaction.
- Subtle shadow and opacity changes.

Do not rely on blood or graphic violence.

Prioritize psychological horror and atmospheric storytelling.

10. ANIMATION QUALITY PRINCIPLES

Apply professional animation principles:

1. Squash and Stretch.
2. Anticipation.
3. Staging.
4. Straight Ahead and Pose-to-Pose animation.
5. Follow Through.
6. Slow In and Slow Out.
7. Arcs.
8. Secondary Action.
9. Timing and Spacing.
10. Exaggeration.
11. Solid Drawing.
12. Appeal.

Movement should feel smooth, deliberate and emotionally expressive.

Avoid linear interpolation for every action.

Use appropriate easing and motion curves.

11. CONTINUOUS MOTION

Characters must not appear frozen between major actions.

Introduce subtle idle animation:

- Breathing.
- Blinking.
- Eye movement.
- Slight head movement.
- Weight shifting.
- Finger movement.
- Clothing movement.

Idle animation must remain subtle.

When a character speaks, animate the face and supporting body language.

When a character listens, use natural listening reactions.

When a character reacts, show anticipation before the main movement.

12. VIDEO RENDERING

Use existing animation renderer and FFmpeg pipeline.

Target:

- 24 FPS animation timeline.
- 1920x1080 output where resources allow.
- 1280x720 fallback.
- Consistent frame pacing.
- Smooth transitions.
- Proper audio synchronization.

Support:

FAST:
Low-resource preview rendering.

BALANCED:
Standard production rendering.

HIGH:
Maximum practical quality within available resources.

Use:

- Frame batching.
- Incremental rendering.
- Asset caching.
- Reusable animation sequences.
- Memory-efficient image processing.
- Automatic recovery.

13. CLOUD CPU OPTIMIZATION

The system must work without requiring the user's PC.

Target environment:

- GitHub-hosted Ubuntu runners.
- CPU rendering.
- Limited RAM.
- No dedicated GPU.
- Free-first dependencies.

Never require the user's RTX GPU.

Avoid mandatory paid APIs.

Avoid downloading large AI models repeatedly.

Prefer procedural animation, rig-based animation, vector transformations and existing assets.

Do not pretend CPU rendering can provide unlimited generative AI video quality.

14. VISUAL QUALITY ASSURANCE

Check rendered animation for:

- Frozen characters.
- Robotic movement.
- Foot sliding.
- Floating feet.
- Broken joints.
- Distorted faces.
- Incorrect character proportions.
- Missing limbs.
- Unnatural hand positions.
- Poor lip-sync.
- Flickering frames.
- Sudden position changes.
- Inconsistent clothing.
- Incorrect camera framing.
- Audio/video desynchronization.

Generate a QA report.

Inspect representative rendered frames.

Do not claim professional quality based only on successful code execution.

15. STRICT IMPLEMENTATION RULES

- Preserve existing working animation systems.
- Do not create duplicate engines.
- Do not overwrite original character artwork.
- Do not change story generation.
- Do not change thumbnail generation.
- Do not change publishing logic.
- Do not expose API secrets.
- Do not add paid dependencies.
- Do not introduce unnecessary libraries.
- Do not break existing production workflows.
- Do not activate untested animation changes automatically.

All changes must be backward-compatible.

16. FINAL QUALITY TARGET

The finished animation must demonstrate:

- Realistic cartoon character acting.
- Continuous natural body motion.
- Expressive facial animation.
- Bengali dialogue lip-sync.
- Believable walking and running.
- Natural secondary motion.
- Cinematic camera movement.
- Living animated backgrounds.
- Consistent character identity.
- Smooth video playback.

The ultimate objective is:

A static cartoon character should no longer look like a photograph being moved around the screen.

It must look like a living cartoon character performing, reacting, speaking and interacting inside a fully animated cinematic world.

Prioritize animation quality, natural movement, expressive acting and visual consistency above unnecessary effects.
