# Independent review: 0.3.0 (Claude, co-maintainer)

Scope: the whole 0.2.1 repository against the goal of a reusable script-to-cartoon system. I reviewed the code, then implemented the fixes in `studio/`. ChatGPT should review this change independently.

## Architectural weaknesses found in 0.2.1
1. **No reusable rig.** A character was three PNG layers (body, head, gesture arm) rotated about hard-coded pivots. It had no bone hierarchy, no limbs, no legs and no IK, so walking, kneeling, reaching and real weight transfer were impossible. *Resolved:* `studio/rig.py` (bone tree, FK, two-bone IK, mirrored facing).
2. **Acting was two scalar tracks per actor** (head angle, arm angle) with one easing curve. *Resolved:* additive clip library with per-key spacing, procedural walks, springs, blinks, gaze, expressions and speech accents.
3. **Ground contact was a fixed sprite anchor.** Nothing kept feet planted under body motion. *Resolved:* IK feet on a ground profile, with the pelvis lowered when out of reach. QC measures slide and contact error.
4. **The renderer was the episode.** `render_v2.py` refused any background but `river_detail.png` and any actors but the pilot two. Water, reed and canopy masks were pixel polygons in code, the woodcutter's "concerned" face was pasted from fixed reference-sheet coordinates, blink phase keyed on the name `elisha`, and birdsong times were fixed. *Resolved:* every one of these is now data (location manifests, character manifests, seeded schedules). The pilot masks were transcribed into `pilot_river_detail.json`.
5. **No script compiler.** Scenes were hand-authored JSON with absolute times, and retiming needed baseline WAVs. *Resolved:* a Fountain-subset compiler that derives timing from the real takes, so no retime step is needed.
6. **Camera and output were fixed** to a 9:16 camera check and 540×960 output, and captions were placed at a fixed pixel row. *Resolved:* cameras are stored as centre and height and the output size comes from the project; 1080×1920 and 1920×1080 were rendered.
7. **Audio** was peak-normalised, with no measured loudness. *Resolved:* the mix is measured, gained and true-peak limited, then verified (−16.0 LUFS in the evidence film). Dialogue ducks the ambience.
8. **Global mutable state** (`initialize()` filled about 15 module globals), minified one-line code, and no separation between validation, simulation and drawing. *Resolved in the new package:* plan → bake → render stages with pure validation.
9. **CI** ran tests without installing dependencies. *Resolved:* the workflow installs requirements and FFmpeg.

## Concrete defects fixed
- `rendering/scene.py`: malformed scene JSON raised `KeyError` or `TypeError` instead of the documented `ValueError` (regression test added).
- `rendering/record_voices.py`: wrote the WAV before alignment and validation, so a failed Rhubarb run left a new WAV next to stale cues. It now writes transactionally. It also contained a dead `PROFILE` table. This script was executed once with real Kokoro and Rhubarb in this review.
- Found while building 0.3:
  - Pillow replaces rather than blends translucent RGBA fills (the blush rendered as a grey hole).
  - A throw interrupted by `float` never registered its splash and landed short of its target.
  - FFmpeg `loudnorm` in linear mode silently missed the loudness target (−18.1 instead of −16 LUFS) when the peak ceiling bound.
  - An empty subtitle file broke the mux.

## Review round 1 (independent review on PR 1)
Fixed:
- **P0 plan, prop and voice-cache validation** (see CHANGELOG).
- **Misleading metric names.** QC now separates "non-rest viseme" counts from rendered-vs-cue agreement, and labels the IK error as ankle-to-target only.
- **Prop snapping.** The reviewer suspected hand-overs snap instead of making contact. The new contact metric confirmed it and the snapping is fixed (see CHANGELOG).
- **Unstaged script lines** now block voiced renders.

Accepted as open (larger work, tracked for the next milestone):
- Shot design and acting. Examples: too much sky in 9:16 wides, a slow entrance, a weak final beat, the pointing arm cropped in the close-up, actors facing the same way in one two-shot, the hat retrieval hidden by reeds, and a missing insert shot of the hat or water.
- Camera framing uses a nominal character height (300) and endpoint positions, not actual posed bounds. Prop and action bounds, safe areas and look room still need work.
- No path avoidance, and the stick tip doesn't touch the hat. The approved-art adapter has no limb articulation, eyes or brows.
- Next acceptance milestone set by the reviewer: approved Elisha, woodcutter and painted riverbank art (supplied privately); real voices and cues; a 10–15 s native 1080×1920 film at 30 fps; plus a separate walking and prop-interaction regression fixture.

## Outstanding (0.3)
- The approved pilot characters have not yet been rendered on the new rig: the asset pack is not in Git. Their painted bodies need limb separation before they can walk or kneel.
- No human listening test of the Kokoro voices, and no frame-by-frame human check of the lip sync.
- No path avoidance (actors can pass through each other), no turnaround or 3/4↔profile drawings, no hand shapes.
- Rendering takes about 1.15 CPU-seconds per 1080×1920 frame. A 10-minute film is about 4–5 h on 4 cores.
- The compiler understands a controlled vocabulary, not free prose.
- Kokoro voice quality varies by voice (see the upstream voice grades). Voice choice is per character in data.

---

# Independent-maintainer review baseline — 0.2.1 (historical)

## Fixed during self-review
- Moved scene parsing/asset initialization out of import-time argv inspection; added explicit `--scene` and `--lines` options and project-relative path guards.
- Replaced two-line, hardcoded retiming anchors with piecewise timeline mapping, preserving gaps and actor coordinates.
- Added explicit validation of shot continuity, world/camera bounds, keyframe ordering, actor ownership, unique line IDs, finite audio, cue order/ranges/labels and transcript/audio hash consistency. Cue tolerance accounts for centisecond alignment quantization; visual fixture permits empty terminal markers.
- Avoided caption early cutoff, short-scene ambience broadcast errors and sample rounding overflow. Encodes into a temporary MP4, decodes before replacing final export.
- Added external voice profiles, basic dependency manifests, CI and regression suite.

## Significant outstanding defects / design debt
- Environment effects and concerned facial expression use hard-coded artwork pixel coordinates. No generic asset manifest or independently articulated body skeleton; cutout rotation may expose seams.
- The renderer accepts authored JSON, not raw natural-language scripts. No narrator scheduling, full action animation, multi-scene assembly, prop constraints or reusable clip library yet.
- Legacy prepare/voices scripts are episode-specific; eSpeak fallback is only a diagnostic fixture. Current retiming still needs baseline WAVs. Voice generator does not transactionally export all takes, and the current provenance check is not cryptographic proof of the synthesis engine.
- No real Kokoro/Rhubarb integration execution or listening test. Release mode is not a release approval. Audio mixing uses peak normalization rather than measured loudness normalization; final mix requires LUFS/true-peak and ear checks.
- Native preview output is 540×960 and default output filenames are pilot-specific; explicit output path is supported, native HD and other export settings are pending.
- Current regression tests test logic, not artwork quality. CI has not run on GitHub. Dependencies are bounded but not locked; clean-environment install still requires validation.
- Public redistribution of the artwork is not verified; excluded from Git history. Only local bundle includes art. No repository creation or remote push in this environment.

## Review request
Prioritize generic scene schema and assets/rig abstraction, actual phoneme/voice integration, audio pipeline and export reliability. Require a rendered multi-action scene before promoting capabilities. Reject speaker-dependent staging changes and unverified quality claims. Review tests for edge cases and add coverage.

## Local validation results
- 13 unit tests passed, Python compilation passed, and four frames of the full dialogue scene rendered successfully.
- Full 11.5 s visual encode was interrupted by the execution time limit; not certified after the audit.
- Short 0.4 s smoke scene encoded successfully: 12 frames, H.264 540×960 and AAC, both streams 0.4 s; FFmpeg complete decode returned 0.
- Missing recorded-scene gate returned nonzero as expected. Real voice models remain unavailable.

Reproduce smoke test: `python rendering/render_v2.py --mode visual --scene episodes/render_smoke.json --output previews/smoke.mp4`.

## ChatGPT follow-up after PR #1

Merged engine foundation is experimental; green CI does not certify art. Camera framing now estimates envelopes from actual rig heights rather than fixed 300-unit bodies; verify portrait composition with original rigs. Missing hand/leg image layers, real artwork integration, path avoidance, handover contact, independent audio listening and frame-accurate alignment are still open. The separately rendered painted-art diagnostic demonstrates direction, not new-engine rendering. Godot may be evaluated as an optional backend only after repeatable comparison. See ANIMATION_STANDARD.md for acceptance requirements.

## Review round 2 (Claude on PR 2, and the 0.4 painted-art work)

Findings on PR 2 were posted on GitHub:
- **P1:** portrait "close" became a full-figure shot (h ≥ 1.01 × actor height at 9:16).
- **P1:** the CLI warnings gate makes `--allow-warnings` dead after merging with PR 3.
- **P2:** the compiler stores a walk `end` that the bake does not honour.
- **P2:** `tools/visual_proof.py` uses hard-coded pixel coordinates and has no asset hash checks.

The diagnostic film was reproduced from the private pack and reviewed against the standard. Its problems:
- 540×960;
- an unmotivated axe drop;
- rotation of the whole head and whole arm only;
- a grin held on a sad beat;
- a detached hand and clipped feet in the medium shot;
- mirrored approved art.

Found while building 0.4:
- The pack's `mouth_*.png` files are 27×4 px strokes, not mouth drawings.
- The pack's `audio/*.json` cues come from eSpeak phoneme events, which the standard forbids.
- The pack's woodcutter `gesture_arm.png` mask includes part of the vest.
- The pack's `body.png` layers carry smeared inpainting and ghost outlines.

0.4 therefore separates layers itself from `full.png` and records this in the rig manifests.

Open in 0.4:
- low source resolution (the upscale is derived art);
- a single pose per character (no walk, no turn, no hand poses);
- arm gestures that cross another actor read ambiguously;
- plain inpainting under parts;
- the hand-authored shot plan;
- no human approval.

## ChatGPT review of painted-art acceptance (PR #4)

The supplied mobile copy decoded all 420 frames (14.0 s, 30 fps, 512×910); measured −16.2 LUFS and −2.0 dBTP. Five cut boundaries at 1.8, 4.7, 6.6, 9.3, 10.7 s. The painted art is a substantial improvement, but fixed feet and smiles, awkward framing/cropped staff and hands, limited body gestures, painted-in fabric and hair, and unclear weight transfer still prevent production approval. Original HD source and WAV/cues were not independently verified; no listening test. Review fixes harden texture cache identity, shot coverage, render output and missing voice guard. Tests are synthetic; actual approved-art re-render required for visual acceptance.

## Found while building 0.5 (secondary motion)
- The pack's `head.png` mask contains the woodcutter's headband tails, and its `gesture_arm.png` for Elisha covers the top of the shawl. Moving cloth therefore has to be lifted out (`cut_from`, `subtract`), and the paint under it has to be rebuilt.
- The 0.4 under-body inpaint used the pixels of the removed part (and white transparent background) as sources. A swinging shawl then revealed red or white smears. Fixed for rigs with moving cloth (`hide_source`, `fill_color`). Existing 0.4 rigs without cloth layers keep their previous separation.
- Open: the tails show faint ink remnants beyond about 30°. With the current limits (24° soft, 30° hard) tail B reaches 29.6° and rests against its stop for 88 frames of the gust. Angle limits are not true collision.

## ChatGPT review of v0.6 (PR #7)

The merge-blocking correctness findings are fixed in PR 7:
- The separation cache now verifies every source before it is used, and the selected textures are part of the cache key.
- Clip hand poses that a character lacks are refused unless the clip declares them optional.
- Gains and limits are validated, and the combined pose is guarded by the rig's limits.
- Conflicting features, degenerate fits, loose `extends` manifests and unsafe paths are refused.
- A CI test now fails if private media is tracked.

Visual notes from the review:
- Fixed: the reaction framing in 1.6–4 s is now a villager close shot followed by a woodcutter close-up, cut clear of Elisha's staff. The 7.7–10.7 s two-shot no longer clips Elisha. The offer gesture plays 1.35× faster. The joy face returns to neutral at 12.2 s.
- Still open:
  - Vegetation world scale and foreground occlusion of feet on the riverbank plate.
  - True facing art and eye lines.
  - Complete layered veil and braid artwork, and a fuller wardrobe swap.
  - Native-resolution inspection of cuff seams (lids are covered by the facial-defect pass below).
  - Emotional continuity across the change from a drawn mouth to visemes (now a cut to the base face with matching smile/brow controls; still a substitution).
  - Leg-articulated rigs.

## Facial defects found by David (v0.6 consolidated handoff)

Four P0 defects, reproduced at native resolution on our own frames (the screenshots were not attached) and fixed in PR 7 (details in CHARACTER_CREATOR.md, "Facial quality"):
- **A. White outlines** round ears, hair and face: white matte and paper slivers left by the cut-out. Fixed by `defringe()` on every rig texture.
- **B. Brown smudge over the woodcutter's mouth**: flat beard fill plus a light chin patch outside the erase polygon. Fixed by the beard fill and a corrected polygon.
- **C. White lines round eyes and lids**: pupil mask missed the anti-aliased rim and moved lash pixels; lids were flat discs wider than the eye. Fixed.
- **D. Elongated laugh, duplicate mouths**: sheared affine fit, clipped face region, visemes painted over an erased drawn mouth. Fixed by a similarity fit, a silhouette clip and the speech mode.

Found and fixed during the same pass: the villager's brows dragged hair, and her head cut left a line across the neck. A first, generic fix for the neck line rebuilt thin strips under limb edges (dark threads by Elisha's sleeve in the re-render); it is now opt-in per part.

Still open: the far (three-quarter) eye of the woodcutter is a small drawing and its gaze is limited to 0.4; drawn expression faces have a slightly lighter skin tone than the base drawing; tiny stair-steps can remain on the outline where matte was peeled (sub-pixel at screen scale).

## ChatGPT review of the facial pass (PR #7)

- Merge blocker fixed: `defringe` was on by default and classified by brightness, connectivity and area alone, so a clean white veil edge, pale hair or a small white detail could be erased. It is now opt-in per rig (with `protect` polygons), requires paper to be backed by darker paint, removes only thin or elongated enclosed islands, and keeps inked beads, catch-lights and skin-ringed highlights. Tests cover clean light art, decorations, derived 4x textures, protect masks and the opt-in.
- Validation gaps fixed: clip face curves and hand keys are now bounded and ordered; plan curves, hand, look and expression tracks are bounded to the scene; pose limits guard hand-keyed actors too.
- Open: the one-frame swap from a drawn expression to the speaking base face needs a close-up check for skin tone; facial acting is not final.

## v0.7C garment audit
The painted pilot splits the front illustration and rotates the halves independently, interleaving leg layers; this creates visible seams and exposure. An isolated connected row mesh now exists, with one texture and both leg proxies. Synthetic tests expose unresolved excessive width on demanding poses; a fixed projected hem and capsule proxies do not establish real cloth behavior or painted-art clearance. Actual artwork and native raster evidence remain mandatory. No anatomy acceptance claimed.

## Recovered private artwork review
The front tunic illustration has an intentional slit and fails the generic closed-source contract. Use the intact rear garment plus the front patch as a private reconstructed drawing, preserving the hem. Revised waist/hem calibration passes sampled geometry, not artistic acceptance; running cloth stiffness, exposed ankle cuffs and wrist/shoulder seam quality remain. The joint ribbon experiment can invert at tight bends and deliberately falls back. The grip diagnostic uses an existing fist and explicit contact transforms, not physically articulated fingers or collision-safe grip.

## Adaptive joint / drape audit
The new mesh resolves sampled inversions by increasing bend radius, not thinning limbs; rounding still changes the illustrated joint silhouette and is not corrective art. The tilted garment rotates its waist edge around the fixed center and still stretches locally. A lower row-width peak does not establish material length conservation along every edge or actual painted-leg clearance. Ankle overlap and combined native rendering remain open; no grip artwork or directional turns added in this pass.

## Shared-family system audit
Geometry fixtures and six private vector prototypes exercise one solver path. Cross-section widths and endpoints are retained; rounding changes the visible centerline and does not establish material length. Closed garment clearance uses capsule proxies; the fabric collar follows the torso and remains visually provisional. Authored head/torso/hand/foot vector components are used; limb and garment contours are procedural, not full textured art. Actual painted pixel quality, independent professionally illustrated anatomy, real-world age-specific acting and native rendering remain unaccepted. Older test cast uses three walking profiles; no general age restriction. No v0.7D expansion.

## Native textured-family audit
The native renderer draws actual indexed mesh triangles, not prerecorded frames. Godot captures six synthetic-textured multi-family viewport frames and validates tile pixels and changing hashes. Private hybrid review uses same command stream in CPU rasterizer, but native private art not yet tested. Six painted head assets recovered; two generated presentation boards incorrectly claimed completion and are excluded. Vector body style mismatch, visible sleeve seams, stiff garment contours and actual pixel coverage remain unaccepted. This is not a live Godot IK solver or cloth physics.

## V0.7C directional review limitations (2026-12-09)
The earlier local front/side prototype used independent synthetic motion and per-cell scale normalization; it was not promoted. New metric lab path preserves original sagittal samples and fixed scale but assumes constant lateral limb planes. Front movement lacks transverse weight transfer, yaw/roll and directional painted identity. Vector anatomy and broad cloth remain visually unaccepted; the material contract does not certify baked legacy art. No native or mobile directional verification or production merge.

## Hybrid wardrobe review limitations (2026-12-09)
Narrower trial side design triggered 46 width flags and was discarded; retained original validated side envelope. Front cut profiles and arm clearance improve readability but professional acting and silhouettes remain unresolved. External texture download blocked; preview uses original weave and private painted donor. Bounding-box texture mapping does not establish deformation-stable UVs. No main merge or publication.
