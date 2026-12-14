# V9 Visual Reference Standard — Owner supplied videos

This document records the two owner-supplied videos as the visual reference set for V9. They are references for visual language and animation quality, not assets to copy or redistribute.

## Reference A — first supplied video
Use its original 2D TV-cartoon presentation as a guide for readable character acting, clear outlines, expressive faces, scene staging and character consistency.

## Reference B — second supplied video (640x360, 25 fps, approx. 5m25s)
Observed visual traits:
- Flat/painted 2D cartoon characters with clean dark contours and simple, controlled colour regions.
- Adult male character: recognisable head shape, short dark hair, moustache, expressive brows/eyes, collared shirt, shoulder bag; proportions remain stable between wide and close shots.
- Cinematic night palette: deep navy/blue exterior, dark tree silhouettes, warm amber interior light.
- Strong shot variety: establishing train/station shot, medium and close character shots, long shot against landscape, dark forest silhouette, interior close-ups.
- Character emotion is communicated through brows, eyelids, mouth shape, posture and framing.
- The reference has a deliberately simple 2D look; do not turn it into 3D, photorealistic art, generic emoji/vector icons or a still-image slideshow.

## V9 construction requirements
1. Preserve a single identity sheet per character and reuse it across every shot.
2. Prefer the dedicated `tvtoon` layered vector puppet and rig pipeline over slicing a single painted body image into visible body cutouts.
3. Draw limb parts in overlapping joint groups with round joins/caps and hidden overlap under sleeves, cuffs, collars and clothing shapes. At normal playback size there must be no white gaps, exposed seams, floating hands/feet or visible rectangular cutout edges.
4. Keep outline weight, face geometry, hair silhouette, costume palette and proportions stable across poses and camera scales.
5. Use close-up capable face acting: blinks, brows, eyelids, mouth/viseme shapes and emotional changes; avoid oversized generic eyes unless the selected character sheet explicitly calls for them.
6. Use story-derived location/time/weather/props and cinematic light: cool moonlit exteriors, warm practical lights indoors, fog/rain only when story supports them.
7. Animate environmental elements only when present in the selected scene: trees/fronds, leaves, water ripples, smoke, rain, fog and practical light flicker. Motion should be subtle, layered and not loop synchronously.
8. Use wide, medium, close-up and reaction shots. Do not reuse the same camera framing for the whole episode.
9. Sound effects and ambience must be scene-grounded, mixed below dialogue; never fabricate a sound source absent from the scene.
10. Keep preview private. Do not change the daily production workflow, publish automatically, or approve character assets automatically.

## Acceptance checks before calling a preview successful
- Render a new story, not the fixed pond demo.
- Produce a character identity/model sheet and pose/expression samples.
- Inspect at least one full-body shot and one close-up at native output resolution.
- No visible cutout seams/gaps at shoulders, elbows, wrists, hips, knees or ankles.
- Character identity and clothing remain stable across shots.
- Camera changes, environmental animation and dialogue timing are visible in the rendered episode.
- Run technical QA, then require owner visual approval. A green CI check alone is not artistic approval.

## Honest current limitations
The existing TV Toon engine is a layered vector puppet system, not hand-drawn frame-by-frame animation. Its README currently records only one finished location and incomplete true side/back views. Those are known gaps to improve, not features to claim as complete.
