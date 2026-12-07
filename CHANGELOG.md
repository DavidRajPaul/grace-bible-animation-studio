# Changelog

### Unreleased — production direction and framing
- Added shared animation production standard, contributor handoff rules and a proposed modular asset/secondary-motion design.
- Improved camera planning using actor-specific heights, action point bounds, and intermediate walk boundaries; eliminated unconditional close-up push-in.
- Use the render-level warning gate from PR #3; correct portrait close-ups after peer review.
- Added reproducible painted-art visual diagnostic (8 s, 540×960, 30 fps, ambience only), using private approved assets; not generic-engine or production acceptance evidence.

### 0.3.0 — independent review follow-up
- Reject negative or duplicate dialogue starts/IDs, out-of-scene prop events and invalid throw/drift durations; validate numeric prop parameters and wear slots.
- Bind cached speech to the aligner binary, transcript, voice profile, WAV checksum and measured duration; revalidate cached mouth cues before reuse.
- Rename lip-sync counters to non-rest viseme frames (not proof of open lips or alignment quality).
- Add regression tests for validation and cache corruption. Art, collision avoidance and production acceptance remain open.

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

## 0.2.1 — 2026-12-07
- Code audit: generalized timeline retiming; scene, camera, keyframe and cue validation; speaker isolation regression coverage; explicit scene CLI, external voice profiles and guarded exports.
- Added general README, contributor/agent instructions, capability matrix, audit notes, requirements and test-only CI.
- Added code-only MIT licensing and private asset exclusion. No new release-quality film or remote deployment.

## 0.2.0
- Fixed speaker-dependent staging; added world anchors, authored acting tracks, animated river/canopy/reeds and visual-only diagnostic export.
- Added unverified Kokoro/Rhubarb integration and recorded speech gate.

## 0.1.0
- Initial limited cutout rig, artwork separation, speech phoneme diagnostic and acceptance preview.
