# Changelog

### Experimental Godot motion lab (unreleased)
- Replace the persistent crouched gait with extended stance, heel-to-toe roll, analytic contact checks and a mid-stance flexion regression guard; keep the full-body skeletal channels.
- Add an isolated six-character clothed art-transfer diagnostic with age/garment-specific cadence and stride. Painted garment/arm quality, authored directional art and true prop contact remain incomplete.
- Add phase-linked pelvis/spine/chest/neck/head gait channels, projected hip/shoulder counter-motion, connected limb contours and delayed hem/hair motion.
- Add a constrained 0–90° two-bone weighted joint strip, CPU mesh checks and native Polygon2D binding smoke. Production art, physical grip and native rendered appearance remain unverified.

## 0.6.2 — 2026-12-07 (facial-defect pass)
- `studio/cutout.py`: `defringe()` removes white matte and paper slivers at a cut-out's silhouette, keeping clean light paint, inked details and highlights; opt-in per rig (`"defringe": true` or `{"protect": [...]}`).
- Review fixes: bounded, ordered validation for every curve and discrete track in clips and plans; the calibrated pose limits now guard hand-keyed actors as well as clip-driven ones. Separation cache v17.
- `studio/raster_rig.py`: mouth `"fill": "beard"` (rebuild the erased mouth from the surrounding beard); eye gaze repaints the old pupil and rim with the eye's own sclera, clips the moved pupil to the eyeball and re-composites the outline; per-eye `gaze` factor; lids from inpainted skin limited to the eye; swap `"fit": "similarity"` (least squares, 2 to 8 points, no shear); face swaps clipped to the head silhouette; swap `speech` controls and `speaking_face()` (one mouth at a time); brow `clip` outline; body `under_soft_edge`. Separation cache v16.
- Rigs: woodcutter (mouth erase and beard fill, refitted worry, shock and joy, far-eye gaze 0.4), Elisha (beard fill), young villager (brow clips, head soft edge).
- `tools/face_board.py`: facial quality board and enlarged crop sheet at native resolution.
- `tests/test_face_quality.py`: 16 tests (alpha and transparent edges, similarity alignment, silhouette overlap, gaze remnant, lid colour, mouth erase, duplicate mouths, speech validation, cache consistency, soft-edge opt-in). Total 153.

## 0.6.0 — 2026-12-07 (character creator, first slice)
- `studio/raster_rig.py`: drawing substitutions (`swaps`, slots `hand.<side>` and `face`) composited onto the base layer on the same mesh; garment `overlay` parts cut from another SHA-256-checked drawing and fitted by 2 or 3 points; `extends` rig variants; baked `features`; expression faces with per-face eye, brow and mouth calibration; per-eye lid colours sampled from the surrounding skin; `fill_color` with `always`. Separation cache version v11.
- `studio/cutout.py` and `tools/extract_concept_character.py`: lift one character off a flat-paper concept sheet into a private, hashed cut-out with a provenance record.
- `studio/painted_clips.py`, `library/skeletons/painted_biped_v1.json` and `library/painted_clips/`: a skeleton contract with capabilities and six additive clips retargeted per rig (gain and limits). Clips that need missing capabilities are refused (`walk_cycle`: no rig has legs).
- Rigs: `young_villager` (veil and braid chains), `young_villager_shawl` (garment shape from the village mother drawing) and `young_villager_almond` (eyes, brows and nose from the mature woman drawing), all from concept art and pending approval. Elisha gets the drawn `point_up_r` hand; the woodcutter gets drawn `worry`, `shock` and `joy` faces.
- Scenes: `face.expression` and drawn hand swaps in plans; `clips` per actor. `projects/v06_character_showcase` (13.5 s, 1920×1080) and `projects/v06_retarget_lineup` (8 s).
- `tools/rig_preview.py`: calibration sheet with rest pose, rebuilt body and test poses.
- Review hardening: sources are verified before the separation cache is used; textures are digested into the cache key; fits, features, `extends` and paths are validated; optional clip poses must be declared; gains and limits are validated and guard the final pose; there is a Git private-media guard (`tests/test_v06_review.py`, `tests/test_repo_hygiene.py`).
- `tests/test_v06.py`: 14 tests. Total: 128.
- Documentation: `documentation/CHARACTER_CREATOR.md` added. STATUS, AUDIT, ASSET_LIBRARY, RASTER_RIGS, SECONDARY_MOTION (current tail limits 24°/30° and re-rendered figures) and README updated.

### Unreleased — painted asset assembly and character concept handoff
- Define shared metric scale and age/body diversity profiles in WORLD_SCALE.md and world_scale.json; add private adult/child concept lineup reference. Runtime integration remains pending.
- Record Claude's independent palette-candidate render, mask defects and derived texture requirement; clarify sheet-specific preview CLI.
- Added versioned source for a silent female concept motion study, private asset/evidence checksum index, and the v0.6 collaboration and acceptance handoff. New female drawings remain uncalibrated; no new production rig or full cartoon is claimed.
- Added a compatible family/slot catalog, structured cast request resolver, deterministic artwork composition and provenance records, resource validation and same-geometry rig-candidate generation.
- Added nine regression tests and a private pilot artwork catalog; no claim of complete new character rigging or production readiness.

## 0.5.0 — 2026-12-07 (secondary motion, eye lines, coverage, depth)
- `studio/wind.py`: one shared, time-dependent scene wind. It has a steady breeze, gust envelopes whose front travels across the location, and seeded turbulence. Its value is a pure function of `(t, x)`.
- `studio/secondary.py`: anchored deformation chains (two or three bones per piece). Each bone is a damped angular spring driven by the wind, attachment inertia, gravity follow and parent follow-through, with per-chain angle limits as collision. The simulation runs once per scene at a fixed 240 Hz with a fixed warm-up, so frames do not depend on order or worker count.
- `library/asset_manifest.json` and `studio/assets.py`: a minimal manifest for the current episode, covering style, body and head families, costume layers, features, sockets, hand poses (`art`, `deform`, `missing`) and cloth and hair materials. It checks compatibility and refuses poses that have no approved art.
- Rigs: Elisha's shawl is cut into two panels on chains from the chest, with the robe under them rebuilt. His hair locks bend inside the head layer and his fingers have a curl bone. The woodcutter's headband tails are lifted out of the head onto two chains, with the hair behind them rebuilt. New part options: `hide_source`, `subtract`, `select`, `cut_from`, part `fill` and body `fill_color`.
- `PaintedLocation`: depth planes with inpainted occlusions and per-plane parallax within each shot, including a foreground plane over the actors. Reeds, grass and canopy now follow the scene wind. Plans without `wind` keep the 0.4 idle sway.
- Acting tracks: `look` (eye lines to actors, props or points, with saccades), `weight` (planted-feet weight shifts), `hand.<side>` (manifest hand poses) and `face.squint`. The ambience wind bed follows the gusts.
- `projects/axe_head_secondary/scene.json`: the 0.4 scene re-directed. It uses the same voices and line timing, with medium close-ups, reaction shots, an insert, motivated camera moves, a gust that crosses the location, and the iron rising as the wind drops.
- QC adds secondary-motion stats (maximum angle and frames at a limit) and the wind specification.
- `tests/test_secondary.py`: 21 tests for still air, replay identity, wind direction, gust front order, limits, heavy versus light cloth, follow-through, root attachment, manifest compatibility, missing-art refusal, eye lines, planted weight shift, order-independent frames and parallax (100 total).
- Documentation: `documentation/SECONDARY_MOTION.md` added. ASSET_LIBRARY, ANIMATION_STANDARD (deterministic, motivated secondary motion), RASTER_RIGS, STATUS and README updated.

## 0.4.0 — 2026-12-07 (approved painted art)
- `studio/meshwarp.py`: triangle-mesh linear blend skinning for raster art, rasterized through a triangle-id buffer and one `cv2.remap` per part, with mip selection by screen scale.
- `studio/raster_rig.py`: rigs for approved painted characters from a coordinate-only manifest. It cuts layers from `full.png` (using pack masks only if their hashes match, or polygons) and rebuilds the body under moved parts with no ghost edges. It provides FK bones, sockets, planted roots, and face acting painted into the head texture: blinks, gaze, brows, nine Rhubarb mouth shapes, the jaw and the drawing's own mouth. It refuses a missing or changed drawing, and refuses to mirror approved art.
- `studio/raster_scene.py`: directed shot-plan renderer. The painted plate is animated in place (water flow and glints, reeds, canopy, grass). It covers prop attach, throw, float, sunk and rise from the grip socket, splash, rings and foam, depth-sorted actors with contact shadows, camera shots with depth of field and a grade. Voices are Kokoro takes aligned by Rhubarb, with speaker-only visemes. It writes a loudness-mastered mix with SRT and a QC JSON.
- `library/raster_rigs/{elisha,woodcutter}.json` and `projects/axe_head_acceptance/scene.json`: a 14 s, 1080×1920, 30 fps acceptance scene of 2 Kings 6:5-7 (KJV).
- `tools/upscale_art.py`: optional CPU Real-ESRGAN (BSD-3) 4× upscale of private art, with a SHA-256 provenance manifest and halo-free alpha.
- `tests/test_raster.py`: 14 tests on synthetic art covering refusals, rest-pose fidelity, no ghost, elbow FK, blink, gaze, mouth shapes, speaker-only lips, throw continuity, planted feet and frame render.
- Documentation: `documentation/RASTER_RIGS.md`, including the Godot 4 evaluation. README, STATUS and AUDIT updated.

### Independent painted-art review follow-up
- Key raster layer caches to actual derived-art hashes and reject non-uniform derived scales.
- Validate shot coverage, finite camera geometry and even output dimensions; guard full-film renders from missing speech and unsupported partial modes. Decode candidate before replacing the final local MP4.
- Add shot coverage regression test. The approved-art acceptance scene was re-rendered after these changes (private evidence); art, voice listening and full-body movement remain unapproved.
- Seed per-actor blinks and idle sway with a stable CRC32 instead of Python's per-process salted `hash()`, so the same plan renders identical frames in every run (regression test added).
- Paint cached face states from their quantized key, so a frame no longer depends on which nearby face state a worker happened to cache first (render order independence verified across a worker pool and a reversed single-process pass).

### Production direction and framing (PR #2, merged before 0.4)
- Added shared animation production standard, contributor handoff rules and a proposed modular asset/secondary-motion design.
- Improved camera planning using actor-specific heights, action point bounds, and intermediate walk boundaries; eliminated unconditional close-up push-in.
- Use the render-level warning gate from PR #3; correct portrait close-ups after peer review.
- Added reproducible painted-art visual diagnostic (8 s, 540×960, 30 fps, ambience only), using private approved assets; not generic-engine or production acceptance evidence.

### 0.3.0 — independent review follow-up
- Reject negative or duplicate dialogue starts/IDs, out-of-scene prop events and invalid throw/drift durations; validate numeric prop parameters and wear slots.
- Bind cached speech to the aligner binary, transcript, voice profile, WAV checksum and measured duration; revalidate cached mouth cues before reuse.
- Rename lip-sync counters to non-rest viseme frames (not proof of open lips or alignment quality).
- Add regression tests for validation and cache corruption. Art, collision avoidance and production acceptance remain open.
- Merged with the parallel review-round-1 implementation below. Kept one validator per rule, `load_cached_take` (now also checks sample rate and silence), and an aligner id made of the Rhubarb version plus its binary digest. Fixed a merge regression where a throw's duration overwrote the scene length during validation.

## 0.3.0 — 2026-12-07
- New generic engine package `studio/`: hierarchical skeletal rigs with two-bone IK and mirrored facing; additive acting clips with per-key spacing (overshoot, settle, hold); procedural footstep walks with locked feet, weight shift and crouch; follow-through springs, blinks and gaze; a parametric face with 9 visemes and named expressions.
- Data-driven layered environments (parallax, water ripple, wind sway, cloud drift, foreground occlusion), props with attach, worn, throw, float, drift and hand-over, and splash and ripple effects.
- Script compiler for a Fountain subset with an extensible verb lexicon (`library/verbs.json`), interaction planning (approach, crouch, reach, hand-over), parenthetical acting, automatic camera planning and scene continuity. Unknown sentences become warnings.
- Kokoro and Rhubarb voice pipeline with content-hash caching, strict cue validation and transactional writes; no robotic fallback (`--animatic` is silent and watermarked).
- Multi-scene renderer at native project resolution (1080×1920 and 1920×1080 rendered), parallel frames, ducked ambience and foley mix, loudness master with true-peak limiting, soft subtitles, and a QC report (decode, loudness, foot slide, ground contact, lip coverage).
- Library: two original MIT test characters (Mira, Bram), a riverbank location, hat and stick props, 17 clips, and the demo project `projects/riverside_demo`.
- Adapter mapping the approved pilot cutouts onto the generic rig, and the pilot river masks as a data manifest (both untested against the real asset pack).
- Fixes: legacy `validate_scene` raised `KeyError` on malformed JSON; `record_voices.py` wrote WAVs before alignment succeeded (now transactional; executed once with real Kokoro and Rhubarb). CI now installs dependencies and FFmpeg; before this it ran the tests without them.
- 34 new tests (47 total), including an end-to-end encode smoke test.
- Review round 1 (independent P0 findings on PR 1):
  - Plan validation now rejects negative or overlapping dialogue, duplicate line IDs, reaches or prop events outside the scene, non-positive throw or drift durations, worn props without a wear slot, and attachments to missing bones.
  - Voiced renders require a readable WAV of the stated length and strict cues for every character line.
  - The voice cache re-checks metadata, WAV length and cues on every read, and includes the Rhubarb version and recognizer in its key.
  - Unstaged script lines now block a voiced render unless `--allow-warnings` is passed.
  - QC metrics were renamed to say what they measure: non-rest visemes, rendered-vs-cue agreement, and ankle-to-IK-target error.
  - A new prop-contact metric caught pick-ups snapping 90–106 units into the hand and hand-overs snapping 50. Fixed with whole-body reach (the pelvis lowers and the torso leans when the arm is short), closer approaches, standing up before walking, and a shared hand-over point. Jumps are now 8, 16 and 1 units.
  - 6 more tests (53 total).

## 0.2.1 — 2026-12-07
- Code audit: generalized timeline retiming; scene, camera, keyframe and cue validation; speaker isolation regression coverage; explicit scene CLI, external voice profiles and guarded exports.
- Added general README, contributor/agent instructions, capability matrix, audit notes, requirements and test-only CI.
- Added code-only MIT licensing and private asset exclusion. No new release-quality film or remote deployment.

## 0.2.0
- Fixed speaker-dependent staging; added world anchors, authored acting tracks, animated river/canopy/reeds and visual-only diagnostic export.
- Added unverified Kokoro/Rhubarb integration and recorded speech gate.

## 0.1.0
- Initial limited cutout rig, artwork separation, speech phoneme diagnostic and acceptance preview.

### v0.7C experimental follow-up (unreleased)
- Add shared-row garment geometry, capsule-based sampled clearance, anchored waist, outward drape, and explicit excessive-width failure reporting; add an opt-in CPU texture warp and painted-pilot adapter. Synthetic evidence only; private painted assets and native visual rendering are not verified. Brisk/run corrective art and anatomy are outstanding.

### v0.7C/D painted-art follow-up (unreleased)
- Recovered the matching private art; use the intact cloth illustration and front patch, revise waist fit, and render all four gaits and an alternate projected length. Add experimental continuous joint ribbons with explicit fallback, validated prop socket ownership, carry/release review, and private native Polygon2D mobile export. Both milestones remain unaccepted.

### v0.7C adaptive joint and drape continuation (experimental)
- Smooth angle-dependent joint rounding with preserved cross-section widths and original shoulder cap. Add tilted single-surface drape with periodic angle optimization and narrower hem calibration. Two private visual comparisons, 18 local unit tests; no artistic acceptance or v0.7D completion.

### v0.7C shoulder and wrist correction candidate
- Add family-specific shoulder socket translation and calibrated wrist overlap, with opt-in painted comparison renderers and four new tests. Keep gait, original art and production paths unchanged; owner review pending.

### v0.7C shared attachment slice
- Extract family-independent metric limb pose and attachment functions; route shoulder and wrist wrappers through shared functions and add ankle overlap candidate. Add six metric fixture profiles, regression tests, high-bend audit and private painted review renderer. No cross-family artistic acceptance.

### v0.7C shared family system (unreleased)
- Add continuous tangent-arc joint fillets, fail-closed family/view registry, calibrated metric gait and shared closed garment drape/waist collar; six vector review families and regression audit. Keep original painted solver default; opt-in comparison. No final painted or native acceptance.

### v0.7C native textured-family slice (unreleased)
- Add shared indexed textured-mesh export and native Godot playback/capture tests, calibrated hybrid head/body asset preparation and CPU command-stream review. New private painted heads; prior vector bodies remain review candidates. Synthetic native capture passes; no private native or artistic acceptance.

### Experimental directional metric review (unreleased)
- Add opt-in shared metric front/side pose, front projected limb envelopes and coverage, reusable material, rounded sleeve/wrist curves and configurable layered headband/veil/belt to the existing procedural review path. Preserve the default side renderer. CPU lab evidence only.

### Experimental hybrid wardrobe (unreleased)
- Add explicit reusable cuts, projected front profiles, shared arm-plane adjustment and clipped raster textile overlays. Preserve legacy side coverage envelope; no final artistic or native directional acceptance.
