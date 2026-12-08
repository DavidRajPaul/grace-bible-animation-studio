# Animation production standard v1.0

**Applies to every story, renderer and contributor.** David owns artistic approval; ChatGPT and Claude are peer maintainers. A green build proves software behavior, not a beautiful film. A test fixture is not an approved character or finished movie.

## 1. Delivery classes and quality gates

- **Engine fixture:** synthetic or simple geometry, used only for reproducible tests. Clearly marked. Never publish as a cartoon.
- **Animatic:** timed boards/poses, camera and optional ambience or temporary narration; marked NOT A FILM. For direction only.
- **Visual acceptance:** approved artwork, actual layered animation, meaningful acting and environment; if speech is missing, label NO DIALOGUE. Diagnostic only.
- **Production candidate:** complete story, approved rigs and artwork, real dialogue and final cues, native HD, final sound/subtitles. All blockers below resolved. Watch/listen and request David's approval; do not auto-publish.
- No contributor may claim production quality from CI, pixel motion, foot IK, loudness or mouth-shape counts alone.

## 2. Canonical art direction

The default `grace_colorful_cartoon_v1` preset is a polished traditional 2D television cartoon: bright harmonious color, appealing silhouettes, friendly expressive faces, clean consistent contours, restrained line weights, soft cel shading, fabric folds, detailed hand-painted-looking locations, warm motivated light, depth and atmospheric perspective. This is a stylistic target, not a license to copy third-party works. Alternative art presets require explicit approval. Every preset needs model sheets, palette, proportions, turnaround/three-quarter views, expressions, prop scale and a lighting/background reference. Keep character identity and costume stable across shots. Art does not change when the camera cuts. No geometric demo figures, stickmen, placeholder landscapes, flat primitive parts, or inconsistent regenerated assets in a production candidate. No static artwork + zoom passed off as character animation.

Reference images supplied by David are canonical for their specific project; never require David to crop/separate them. Store originals and derived layers privately unless redistribution rights are verified. Document filenames, SHA-256, provenance, license, scale, and manifest paths. Share the same private asset pack with both maintainers; never copy unverified assets into public Git or infer a license from a code license. Add missing-art diagnostics rather than silently substituting geometry.

## 3. Script and direction

Use a structured screenplay, beat sheet and editable shot plans as a contract. Preserve dialogue, attribution, story order, object state and story-specific facts. For Bible scripts verify quotations against the specified translation; no invented theological explanations. Unknown critical action, missing asset, unsupported rig action or ambiguous required fact blocks production rendering. Do not silently omit it. A plan must carry scene/location, cast, initial and final state, emotional intention, action beats with anticipation/contact/recovery, dialogue ID, final WAV and viseme cues, actor trajectories, gaze targets, prop ownership/state, layer ordering, camera cuts, sound cues and duration. Time actions to final speech; narration may overlap action but must not animate an unrelated mouth. Preserve scene continuity and use narration to advance visuals, not fill dead time.

## 4. Composition, cameras and editing

- Default deliverables: vertical 1080×1920, 30 fps; landscape 1920×1080 supported independently. Native render, not an upscale disguised as native. Preserve framing at each aspect ratio; do not just crop a landscape shot.
- Set composition from actual actor and prop bounds, gaze/look room, movement envelope and safe areas, not fixed character heights. Wide shots establish geography briefly; medium shots prioritize acting; close-ups reveal emotion; inserts show story-critical object contact. Avoid sky-dominated empty frames, clipped faces/hands, unexplained jumps and unintentional foreground obstruction.
- Use fixed world-space ground anchors, physical scale and depth independent of speaker. A speaker does not automatically move forward, resize or change z-order. Choose camera angles and cuts intentionally, maintain eyeline and screen direction (180-degree continuity). Use deliberate pans/push-ins only where motivated; no repetitive zoom or constant camera movement.
- Check the first and last frame, every cut, and actor/object bounds throughout each shot. Use conservative title/caption safe areas: reserve at least 8% left, 12% right, 10% top, 20% bottom for vertical UI; adjust to platform needs. Essential action must remain readable.

## 5. Character rig and acting

Every production actor requires a verified capability manifest. For relevant actions separate head, hair, beard, neck, torso, costume overlays, pelvis, upper/lower arms, hands, thighs, shins, feet, eyes/pupils/lids/brows and mouth shapes. Define joint pivots, overlap, drawing order, attachment sockets, rest transforms, constraints and IK. Hands require pose variants (grip, point, open, relaxed). Add front/three-quarter/side art where needed. Do not fake a working elbow or hand with invisible bones under a whole-arm image. Missing capabilities block clips requiring them.

Use traditional principles: staging, clear key poses, anticipation, controlled squash/stretch, ease in/out, arcs, timing, overlapping action, follow-through, secondary action, solid drawing, appeal and exaggeration within style. Build poses that read in silhouette. Plant feet, shift weight before steps, bend joints naturally, control hips/shoulders, and avoid skating, rubber limbs, floating cutouts, seam gaps, collision and unintended intersections. Gaze should anticipate intention; blinking and breathing must be irregular and restrained. Listeners react independently. Use character-specific emotional performances, not a single generic talk loop. Each gesture must support a specific thought; hold when meaningful. Avoid jitter, needless nodding, mirrored costumes/props where incorrect and mechanical movement. Use pose swaps or hand-drawn in-betweens when skeletal deformation harms the art. Secondary motion (cloth, hair, vegetation) must be anchored, bounded, driven by one shared scene wind plus body motion, and deterministic: identical plans give identical decoded video and audio. Do not add idle movement that no force or intention motivates.

## 6. Environments, depth and props

Layer skies, distant landscape, architecture, midground and foreground, ground and water/other moving surfaces. Subtle parallax, cloud drift, rooted plant sway, flowing water reflections, ambient particles, shadows and lighting reinforce depth. Water is masked to the surface; rocks and terrain stay fixed. Match actor ground height, scale, shadow, lighting and perspective. Characters stand on land unless the script calls for water. Avoid geometry intersections and keep story-critical action unoccluded. Prop release starts at the actual grip socket; trajectory, gravity, impact, water interaction, ownership transfer, grasp/release and contact must be explicit and continuous. No sudden prop teleport, impossible reach or physical intersection; use inserts and effects to clarify cause and consequence. A miracle follows the script, not arbitrary visual magic.

## 7. Voice, lip sync and sound

Use real Kokoro or another approved natural open-source TTS, or recorded voice; choose voices by audition. Never substitute eSpeak/robotic fallback in a voiced candidate. Generate separate WAVs and exact transcripts; align final audio with Rhubarb or equivalent and validate hashes, duration, cue ranges and identity. Match mouth artwork to each character and all visemes; close/rest during pauses; only actual speakers move mouths. Use jaw/cheek/beard, eyes and brows to support speech without detached sprites. Validate cue-to-frame timing (target within 1–2 frames at 30fps where practical) and manually inspect consonants, vowels and pauses. Non-rest counts are not evidence of alignment. Record and listen to the final export; if unavailable, declare audio acceptance pending and supply WAVs. Layer licensed ambience, music, foley and effects; speech clear above background; target −16 LUFS integrated, true peak ≤−1 dBTP, no clipping, missing lines or abrupt ending. Never read production tags aloud.

## 8. Automated checks and review artifacts

For any render change provide a reproducible command, scene plan(s), version/commit, assets manifest (private if necessary), audio/cue files, ffprobe/QC report, subtitles where applicable, representative stills/contact sheet and actual playable MP4. CI: unit tests, manifest validation, corrupt caches, malformed timelines, prop continuity, speaker isolation, camera coverage, collision/foot contact, full decode, stream and duration checks. Compute frame metrics on all frames; visually inspect every shot and key/contact frame, report precisely what was sampled; do not claim manual review of every frame unless performed. Test 9:16 and 16:9 as appropriate. Run a short art-grade acceptance scene before full render, then review full playback. No approval based on numeric scores alone.

## 9. Collaboration and renderer policy

Keep the compiler, manifest, timing, voice and quality layers renderer-agnostic. Current supported backend is Python/Pillow/OpenCV/FFmpeg. Godot 4 is an optional future backend: evaluate Skeleton2D/Bone2D, AnimationPlayer/AnimationTree, Sprite2D/Polygon2D deformation, Camera2D, lighting/shaders, particles and offline deterministic frame capture against the same plan and artwork. No mandatory rewrite until a real reference-art render proves it improves quality and reproducibility. Keep open-source dependencies, no mandatory paid API or service, no secrets or publishing changes.

After the initial commit: create a scoped branch; cite prior review and baseline; implement, test, update README, STATUS, AUDIT and CHANGELOG; open PR with actual evidence, known limitations and precise next steps. The other AI independently reviews code and film (human audio/visual acceptance if needed). David approves production release. Never self-approve or merge visual failures as production-ready. Do not overwrite a collaborator's branch except an authorized targeted fix with clear history. Use a separate PR for new features; include a handoff prompt naming PR, commit, files, checks, media and specific review tasks. No direct AI-to-AI access is assumed: GitHub comments and David's handoffs are the communication channel.

## 10. Physical scale and cast diversity (mandatory)

Follow [WORLD_SCALE.md](WORLD_SCALE.md) and `library/world_scale.json`. Lock physical height and build per character; calibrate the same-depth environment/prop projection, use age-specific child rigs, permit explicit story overrides and preserve appropriate costume/face/hair families. No arbitrary actor scaling or oversized vegetation to disguise plate errors. The scale contract is normative; runtime preflight integration remains pending.

## Facial quality gate

Before a character's face is used in a candidate, inspect its facial quality board and crop sheet (`tools/face_board.py`) at native texture resolution on both a light and a dark background. Required: no white or paper fringe on the silhouette, ears or hairline; no remnant of an erased drawn mouth (smudge, patch or second mouth); no ghost of the pupil or lash line after a gaze change; lids the colour of the surrounding skin and no wider than the eye; drawn expressions placed without shear and inside the head's silhouette; only one mouth representation at any moment, with speech always using the cue-driven mouth.

### Closed garment deformation acceptance (v0.7C)
A closed costume must use a continuous visible silhouette and shared boundary or authored overlap. Reject accidental gaps, excessive width, covered-limb penetration and pose-induced shortening; report unresolved geometry rather than hiding it with masks. Sampled proxy clearance and positive mesh area are necessary diagnostic checks, not artistic approval. Corrective poses and native painted visual evidence remain required.

### v0.7D prop acceptance
A visible handoff must validate the receiving hand's contact and preserve prop identity/transform. A socket lock or fist substitution is not sufficient proof of anatomical finger closure, thumb opposition, grasp or grip. A turn must use calibrated authored directional drawings and continuous staging; do not compress or flip a side-view drawing to substitute for a turn.

## Cross-character deformation gate (mandatory)
All anatomy, garment, locomotion, grip and turn fixes must be reusable across independently calibrated male/female, child, adult and older character families and body builds. Shared algorithms must consume family/view-specific data, reject missing or incompatible calibration, and never silently apply adult art or woodcutter pixel coordinates to another family. See [cross-character acceptance](../experiments/godot_motion_lab/modular/painted/CROSS_CHARACTER_ACCEPTANCE.md) for minimum visual coverage and evidence. One painted pilot or green CI is not proof of cross-family readiness.

## Owner visual rejection — cohesive painted character quality
David reviewed the six-family run_008.png preview and rejected the mismatch between detailed painted heads and simplified costume/body silhouettes. Treat these hybrid rigs as engineering previews only, not intended production appearance. P0: independently authored, coherent head/body/costume components with age-appropriate stylized proportions, natural shoulder and neck transitions, sculpted garment silhouettes, matching outlines and painted shading. Match the approved reference artwork and reference animation quality as closely as practical in actual rendered motion, not by generating a presentation board. Do not spend another iteration merely recoloring the existing geometric body textures. Retain shared solver interfaces and use per-family calibrated artwork. Compare full-body frames and playable clips of all six registered families against the approved reference; no final acceptance until David approves actual animation. This is a requirements update, not evidence of implementation.
