# Capability matrix — 0.6.0

## 0.6 character creator (concept art, pending approval)

The 0.6 evidence is `v06_showcase_1920x1080.mp4` (13.5 s, 405 frames, 1920×1080 at 30 fps, from `projects/v06_character_showcase/scene.json`) and `v06_lineup_1920x1080.mp4` (8 s, `projects/v06_retarget_lineup/scene.json`: one set of clips on four rigs). Both are private review evidence and are not published.

Showcase QC: decode passed; −16.2 LUFS, −1.9 dBTP; lip cues 70/70 (villager), 89/89 (Elisha) and 76/76 (woodcutter), with 0 non-rest visemes while silent. Secondary maxima: villager veil 5.5°, braid 3.4°, shawl cape and panel 3.5°; render 260 s on 4 cores.

| Capability (0.6) | State | Evidence / limits |
|---|---|---|
| Female rig from concept art (young villager): veil and braid chains, painted face acting | **Implemented, rendered** | Concept art, not approved. No legs. Screen-left arm limited |
| Garment shape substitution (shawl from another drawing, own layers and chains) | **Implemented, rendered** | Affine 3-point fit. Lower shawl panel omitted |
| Facial variation (almond eyes, brows, nose baked from another drawing) | **Implemented, rendered (lineup)** | Modest change. Slight hair smudge above one brow |
| Drawing substitutions: Elisha pointing hand; woodcutter worry, shock and joy faces | **Implemented, rendered** | Drawn mouths only while silent; speaking switches to the base face with matching controls (one mouth). Grip and stick contact unchanged |
| Facial quality pass: no white fringes, clean beard mouth, gaze and lids without remnants, unsheared laughs | **Implemented, tested, rendered** | `tools/face_board.py` boards and crops; 16 regression tests. Far-eye gaze limited; drawn faces slightly lighter skin |
| Skeleton contract `painted_biped_v1` and retargeted additive clips | **Implemented, rendered** | Six clips. `walk_cycle` refused on every rig (no legs) |
| World-scale-correct vegetation and foreground occlusion on the riverbank plate | Open | Plants read oversized in wide shots (PR 7 review) |
| Script-to-recipe integration | Not started | P2 |

**Not passed yet:** human audio and visual approval. See [CHARACTER_CREATOR.md](CHARACTER_CREATOR.md).

## 0.5 secondary motion and coverage

The 0.5 evidence is `axe_head_secondary_1080x1920.mp4`: 14.0 s, 420 frames, 1080×1920 at 30 fps, rendered from `projects/axe_head_secondary/scene.json`. There is also a 1920×1080 side-by-side against the 0.4 render. Both are private review evidence, not published.

The three Kokoro takes are byte-identical to 0.4 (same SHA-256), so one soundtrack serves both halves of the comparison.

QC results:
- decode passed; −16.1 LUFS, −2.0 dBTP;
- lip cues 73/73 and 93/93, with 0 non-rest visemes while silent;
- root motion 0;
- stick release jump 0.018 and landing error 0.011.

Secondary motion maxima (re-rendered on main with the current tail limits, 24° soft and 30° hard; tail B rests against its stop for most of the gust):

| Piece | Max angle | Frames at a limit |
|---|---|---|
| Woodcutter tail A | 25.7° | 10 |
| Woodcutter tail B | 29.6° (soft limit 24°, hard guard 30°) | 88 |
| Elisha's shawl panels | 5.3° and 5.5° | 0 |
| Hair locks | under 2.9° | — |

**Not passed yet:** human audio and visual approval.

| Capability (0.5) | State | Evidence / limits |
|---|---|---|
| Shared scene wind (gust front, turbulence) driving cloth, hair, vegetation and the wind sound | **Implemented, rendered** | Pure function of time and place; tests |
| Anchored cloth and hair chains (shawl, headband tails, hair locks) | **Implemented, rendered** | Planar bone bends; angle limits instead of collision; faint tail ink remnants at very large angles |
| Deterministic secondary motion | Implemented | Fixed-step precomputation; frame-order test; full re-render compared by stream hash (see PR) |
| Minimal asset manifest (families, layers, sockets, hands, materials) | Implemented | Current cast only; no drawn substitutions exist yet |
| Hand poses | Partial | `deform` finger curl only; grip and point are marked missing (need drawings) |
| Eye lines from world targets, weight shifts, squint | Implemented, rendered | Hand-authored targets |
| Riverbank depth planes with parallax | Implemented, rendered | One painting, inpainted behind occluders, so only small moves are safe; no reverse angles |
| Coverage: close-ups, reaction, insert, motivated moves | Rendered in the acceptance scene | Hand-authored shot plan |

## 0.4 painted-art acceptance scene

The 0.4 evidence is `axe_head_acceptance_1080x1920.mp4`: 14.0 s, 420 frames, native 1080×1920 at 30 fps, H.264/AAC with mov_text subtitles. It is rendered from `projects/axe_head_acceptance/scene.json` with the **approved Elisha and woodcutter art** (private pack, 4× Real-ESRGAN derived copy). Its three lines are real Kokoro 1.0 takes (woodcutter `am_michael`, Elisha `bm_george` at speed 0.88), aligned with Rhubarb 1.14.

QC results:
- full decode passed; −16.2 LUFS, −2.0 dBTP;
- 73/73 and 93/93 speaking frames match the aligned cues, with 0 non-rest visemes while silent;
- root (feet) motion is 0;
- the stick moves 0.017 world units at release and lands 0.011 from its target.

The video is kept outside Git (AGENTS.md). Render time is 225 s on 4 CPU cores.

**Not passed yet:** human listening and visual approval. Known limits are in [RASTER_RIGS.md](RASTER_RIGS.md#known-limits-not-hidden): upscaled rather than native art, one drawing per character (no walking, no left-facing turn, no hand poses), procedural mouths, and the hand-written shot plan (not yet compiled from Fountain).

| Capability (0.4) | State | Evidence / limits |
|---|---|---|
| Approved painted characters rigged (head, neck, jaw, arms with elbows and wrists, torso, planted feet) | **Implemented, rendered** | Mesh-skinned; tests on synthetic art; large arm raises stretch sleeves |
| Face acting on painted art (blink, gaze, brows, 9 visemes, drawing's own mouth) | **Implemented, rendered** | Mouths are procedural in the art's style; the pack's mouth sprites are unusable |
| Painted location animated in place (water, reeds, canopy, grass), splash, rings, rising iron | Implemented, rendered | Single plate, no true parallax layers |
| Directed shot plan with cuts, depth of field, voices and props | Implemented | Hand-authored JSON; Fountain does not compile to it yet |
| Godot 4 backend | Evaluated on paper | No side-by-side render yet; see RASTER_RIGS.md |

## 0.3 vector engine


Evidence for 0.3.0: `previews/riverside_demo_1080x1920.mp4` (48.04 s, 1153 frames), rendered from `projects/riverside_demo/script.fountain` with real Kokoro 1.0 voices and Rhubarb 1.14 cues. QC: full decode passed, −15.9 LUFS integrated, −1.9 dBTP, planted-foot slide 0.0, and ankle-to-IK-target error 0.0. These are numeric checks, not visual contact or collision checks. On the frame a hand takes a prop, it moves at most 16 world units (character height is about 300). Rendered visemes match the Rhubarb cues on all speaking frames, which checks the pipeline, not phoneme accuracy. An independent review (PR 1) rated visual and acting acceptance as **not passed**. See AUDIT.md. The same plans were also rendered at 1920×1080. The film uses original MIT-licensed **engine test characters**, not the approved pilot characters, because the private asset pack is not in the repository.

| Capability | State | Evidence / limits |
|---|---|---|
| Hierarchical skeletal rig (FK, two-bone IK, mirrored facing) | **Implemented, tested** | `studio/rig.py`; unit tests for IK reach, validation and foot targets |
| Reusable additive acting clips with per-key spacing | **Implemented, tested** | 17 clips in `library/clips/` (point, gasp, crouch, throw, wave, talk beats…) |
| Procedural walk with footstep planning; locked feet; weight shift; crouch | **Implemented, tested** | Foot slide and contact error measured in QC; no run cycle or stairs |
| Follow-through springs, blinks, breathing, gaze at speaker | Implemented | Seeded and deterministic |
| Parametric faces: 9 visemes, expressions, eyelids, brows | Implemented | Vector characters; painted mouth overlays supported |
| Natural speech (Kokoro) and aligned lip sync (Rhubarb) | **Implemented, run with real models** | Strict cue validation, SHA-256 provenance, cache. **Not yet judged by a person.** |
| Only the speaker gets visemes; staging independent of speech | Tested | `test_only_speaker_gets_visemes`, `test_staging_independent_of_speaker` |
| Script-to-scene compiler (Fountain subset + verb lexicon) | **Implemented, tested** | Handles cast, props, walk, turn, look, gestures, kneel, pick up, give, throw, prop drift/fly, narration, parentheticals. Unknown sentences become warnings. Not free-form natural language. |
| Automatic camera planning (wide, two-shot, singles, close-up push-in, follow-pan) | Implemented | Aspect-independent plans; no handheld or rack focus |
| Layered animated environments (parallax, water, wind, drift, foreground occlusion) | **Implemented, tested** | Data-driven effects; pilot masks re-expressed as data |
| Props and object interactions | Implemented, tested | Attach, worn, throw, float, drift, hand-over; whole-body reach; QC prop-contact jump; no stick-tip contact or finger grasp |
| Multi-scene films with continuity | Implemented | Single encode, fades on `FADE TO:` |
| Native HD export (any even resolution) with soft subtitles | **Implemented** | H.264 yuv420p BT.709, AAC 48 kHz, mov_text, SRT sidecar |
| Loudness mastering and QC report | Implemented | Measure, gain, true-peak limit, verify; `*.qc.json` |
| Approved pilot characters on the new rig | Adapter written, **not rendered** | `studio/adapters.py`; the asset pack is needed. Painted bodies have no separate legs, so they support standing dialogue only. |
| Pilot environment as data | Manifest written, **not rendered** | `library/locations/pilot_river_detail.json` |
| Legacy v0.2 pilot renderer | Retained | `record_voices.py` now run once with real Kokoro and Rhubarb (transactional); `retime_v2.py` still needs baseline WAVs |
| Path avoidance, turnaround drawings, hand poses, cloth | Pending | Actors can overlap when crossing |
| Human listening and visual approval | Pending | Required before any release |
| Publication | Not connected | No upload or publishing code |

No production deployment or publishing is connected. Engine evidence films are diagnostics, not approved episodes.

## Independent follow-up (production standards branch)

- Shared animation quality standard: [ANIMATION_STANDARD.md](ANIMATION_STANDARD.md), required reading for all maintainers.
- The generic compiler now plans from actor-specific height envelopes, includes action points and intermediate walk boundaries, and removes the automatic close-up push-in. Exact transformed silhouette/hand bounds and collision avoidance remain pending. Unresolved compiler warnings block voiced exports via PR #3's render-level guard. Portrait close-up framing corrected after Claude's review.
- `tools/visual_proof.py`: locally rendered 8-second 540×960, 30fps painted-art diagnostic; 240 frames, H.264/AAC matching durations and full decode passed. Uses private approved art with masked water motion, axe fall and reaction/ two-shot. No dialogue, no generic-engine integration, no claim of final-quality animation. Actual art quality, articulated legs/hands, real Kokoro and full scene remain pending.

- Modular asset library and secondary motion design: [ASSET_LIBRARY.md](ASSET_LIBRARY.md). Implementation pending; prioritize two costume pieces and a single wind test.

## Painted catalog follow-up (unreleased)

- Compatible family/view/slot selection, structured cast defaults and overrides, deterministic RGBA composition, resource hash verification, and same-silhouette rig-candidate export are implemented in `studio/painted_catalog.py`.
- Nine local unit tests passed; the private catalog reconstructs four existing drawings and contains two prototype palette studies, 31 artwork entries, two river plates and an axe prop. This is artwork assembly evidence, not an articulated new character or film.
- Fully independent drawn features, wardrobe meshes, new body families, hand substitutions, environmental object collections and script-to-catalog integration remain pending. See [PAINTED_CATALOG.md](PAINTED_CATALOG.md).

## v0.6 concept-art and handoff follow-up (unreleased)

- Four new female designs, facial comparison and wardrobe silhouette concepts are supplied privately. Independent facial features, female skeletal rigs, true wardrobe substitutions and retargeted painted walk cycles are pending.
- The silent female concept motion study is 10 s, 1280×720, 30 fps, 300 frames, H.264; full decode passed. It uses image deformation, not skeletal animation or audio-aligned speech. Reproduction source: `tools/female_motion_preview.py` (relocated CLI syntax-checked; not re-rendered after relocation).
- All current private evidence and asset packs are consolidated in the handoff archive indexed by `library/private_art_index.json`. See [v0.6 handoff](V06_HANDOFF.md).
- The v0.5 tail-angle figures above are from Claude's pre-review comparison. Merged PR #5 subsequently lowered the tail limit; Claude's main re-render reports tail A 25.7° and tail B 29.6°; tail B spends about 88 frames near its stop. This is reported evidence, not an independent ChatGPT re-render.

## World scale and cast diversity

[WORLD_SCALE.md](WORLD_SCALE.md) and `library/world_scale.json` define canonical metric heights, age profiles, body builds, environment/prop dimensions, overrides and grounding. New ten-character adult/child lineup is private concept art. Renderer integration and scale-board validation are pending.

## v0.7C connected garment slice (experimental, not accepted)
Pure Python geometry and CPU texture warp implemented in the Godot motion lab. Local synthetic geometry fixture: 240 rendered frames across four gait profiles and two lengths; no waist flags, 2 brisk and 40 running frames flagged for excessive width (either silhouette). Five geometry tests pass. No approved painted render, native Godot render, second calibrated body family, or anatomical improvement is claimed. See the lab's `modular/painted/CONNECTED_GARMENT.md`.

## Recovered painted v0.7C/D diagnostics (not accepted)
CPU review: 240 knee-length gait frames without proxy waist/width flags after calibration changes; 60 normal-walk frames for each of two lengths using the same art. The width baseline was enlarged; actual cloth physics and full pixel clearance are not proven. Joint ribbons fail triangle checks for all running elbow samples and some running knees; shoulder appearance also regresses. The axe socket is locked over 75 carry frames; release is illustrated, handoff is unit-tested only. No articulated fingers, thumb opposition, directional turn, second body family or native painted runtime validation. Mobile package structure checked, not executed. Fifteen local unit tests and original gait checks pass.

## Adaptive-joint and tilted-drape continuation (not accepted)
Two 240-frame private CPU comparison clips decode successfully. Adaptive radius: no flagged inversions in 960 sampled limb poses, including the previously failing running elbows. Original shoulder cap restored. Tilted drape with narrower baseline reduces peak running row width from 185.17 to 158.50px; all 240 sampled proxy checks pass. These do not prove seamless joint pixels or physically correct cloth. Ankle underlap experiment remains separate; combined render stopped at 210/240 frames. 18 local unit tests pass. Grip artwork, turns, new body family and native combined playback are outstanding.

## Shoulder / wrist correction candidate
See `experiments/godot_motion_lab/modular/painted/IMPLEMENTATION_MATRIX.md`. Shoulder torso-local socket moved rearward/upward; all arm-chain transforms translated together. Four-gait private CPU comparison, 60 frames at 15fps with time-normalized cycles, no sampled flags. Wrist alignment and concealed overlap improved in three still crops. 22 local tests pass. Neither candidate is owner accepted, mobile integrated, or production ready.

## Cross-character acceptance gate
Owner requires common fixes for all character families. Shared solver interfaces and independent calibrated male/female, child and older-adult visual evidence are mandatory before acceptance. Only one adult-average side-view painted family is currently calibrated in this lab; other families remain unverified. See the cross-character acceptance contract and implementation matrix.

## Shared calibration implementation (not accepted)
Metric Family/chain plus shared socket and concealed overlap functions; six synthetic fixtures, 732 fixed-length pose samples, 37 smooth-grid rejection flags (25 broader-radius candidates; 12 unresolved). 27 tests locally pass. Real painted ankle comparison with shoulder/wrist correction: 48 decoded frames, prior connected cloth. One painted family only; shared production assembly, independent artwork, age-specific gait and native combined render pending.

## Shared family system v0.7C (review candidate)
Common fillet, view/family registry, family-specific locomotion and closed garment solver. Six independently designed private vector side-view candidates (not approved painted artwork); 22 gait modes, 1,452 signed joint and 2,640 gait samples without sampled geometry flags; 35 local tests. Three CPU comparison videos decoded; original painted pilot also tested. No native combined rendering or production acceptance. See the lab's `SHARED_FAMILY_SYSTEM.md`.

## Native textured family review (not accepted)
Actual Godot 4.5.2 multi-character indexed rendering verified on six viewport captures with synthetic fixtures (run 48097626936). New private hybrid cast has six painted heads, previous vector body/limb/garment textures and a self-contained Godot project. 48 CPU frames decoded, 35 local regression tests pass. Body art, natural cloth silhouettes and joint continuity remain below target; no private native device validation or final approval. See `experiments/godot_motion_lab/modular/painted/NATIVE_FAMILY_REVIEW.md`.

## Painted material review (not accepted)
Shared palette-aware material transfer upgrades all six hybrid rigs (42 textures), retains exact alpha, heads and mesh JSON. Four new tests pass; actual CPU walking/run evidence, exact capture manifest and sampled overlap audit. No change to geometry, no private native render or final artistic acceptance. See painted lab PAINTED_MATERIAL_REVIEW.md.

## Painted torso atlas review
Six new independently painted upper costumes integrated into registered rigs via data-driven landmarks, with concealed sleeve underlay and child contour correction. Original heads, legs, feet and garment geometry unchanged. Actual six-family CPU evidence and four local tests; no private native verification or final artistic acceptance. See painted lab PAINTED_TORSO_REVIEW.md.

## Sewn lower garment experiment (rejected)
Measurement-based welded panel topology and local PBD solver, optional projected CPU preview. Six family walk clip decoded, 144 finite samples, all exceed provisional edge-strain gate, nine exceed sampled penetration tolerance. No external cloth solver integration, no sewn sleeves, no private native playback or final acceptance. See lab SEWN_DRAPE_REVIEW.md.

## V0.7C directional metric laboratory checkpoint (unreleased)
PR #11 adds opt-in shared metric pose and front projected polygon coverage using the existing family gait, registry and tailor. Six-family CPU review, 528 sampled pose and front coverage checks, 22 local tests and six decoded 3-second clips. Existing side default retained. Parallel lateral planes are not full 3D kinematics; no approved new art, native directional runtime, production integration, complete sewn wardrobe or V0.7C acceptance. See `experiments/godot_motion_lab/modular/painted/DIRECTIONAL_METRIC_REVIEW.md`.

## Hybrid wardrobe review (unreleased)
PR #11 opt-in six reusable cuts, shared metric arm-plane rotation, front contour correction and raster material layer. 264 sampled states and 25 local tests passed; six three-second CPU clips. Bounds-mapped texture is not skinned UVs. No native directional runtime or approved professional art. V0.7C incomplete.
