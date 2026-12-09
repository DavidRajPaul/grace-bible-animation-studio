# v0.7C / v0.7D implementation matrix (2026-12-08)
Scope: David's feedback that the shoulder sits too far forward, then remaining acceptance gates. Keep PR #11 draft.

| Priority | Work | Evidence and state |
|---|---|---|
| P0 | Shoulder placement | Candidate implemented: torso-local socket [83,94] to [62,80]; whole arm chain translated with no scale or angle changes. Four alternatives inspected. 60-frame before/after clip, no sampled flags; owner visual review outstanding. |
| P0 | Wrist attachment | Calibrated existing relaxed/fist wrist openings and feathered concealed edges. Three enlarged comparisons improve visible join. Motion-wide acceptance outstanding. |
| P0 | Ankle attachment | Previous overlap study only; next implementation. |
| P0 | Garment folds, waist and penetration | Connected garment and tilted drape implemented previously; material/painted-pixel clearance and corrective folds not accepted. |
| P0 | Native combined preview | Prior private mobile project only, no new Godot runtime proof. |
| P1 | Grip artwork and thumb/finger articulation | Prior prop socket/ownership only; new artwork and calibrated fingers pending. |
| P1 | Authored directional views and turns | Pending. |
| P1 | Additional compatible family | Pending. |

Reproduce from painted lab directory with Python, NumPy, OpenCV, Pillow, FFmpeg, DejaVu Sans and verified private assets:
```
python review_shoulder.py --assets /private/mobile/assets --out /tmp/shoulder
python review_wrist.py --assets /private/mobile/assets --out /tmp/shoulder
python -m unittest test_socket_fit test_adaptive_joint test_body_fit test_continuous_garment test_grip_contact
```
Local 22 tests pass. Shoulder comparison is 960x640 at 15 fps, 60 decoded frames; one complete cycle per gait normalized to one second, NOT a real-speed gait test. First 30fps render interrupted; discarded. Wrist comparison is still-image evidence only. These are opt-in private-art diagnostics, not integrated into the production renderer or mobile preview. No new source artwork or grip/turn support. The corrected shoulder reveals more of the far arm in certain poses; evaluate silhouette on motion, not just the metric. No artistic acceptance or publishing.

## P0 shared-character acceptance (owner requirement)
All remaining work must use shared family-independent solvers and calibrated data. Cross-character verification is a P0 gate across all rows, not a deferred P1 feature. The six reference families and wardrobe evidence gates are defined in [CROSS_CHARACTER_ACCEPTANCE.md](CROSS_CHARACTER_ACCEPTANCE.md). The existing woodcutter-only candidate remains experimental; no universal support claim.

## Shared calibration implementation slice (v0.7C)
Added metric Family/chain and reusable socket alignment, chain translation and concealed overlap primitives. Shoulder/wrist wrappers now delegate to these primitives; new ankle wrapper preserves foot transform. Six independent synthetic calibration fixtures, 732 sampled arm/leg poses: fixed lengths pass; 37 original smooth-grid flags, 25 have broader-radius candidates, 12 unresolved. Candidate fallback is not enabled for animation because temporal continuity is unverified. 27 local tests pass. Actual woodcutter comparison: 48 frames at 24 fps normal walk/run, decoded, no sampled flags; ankle flap reduced, painted seam review remains. Uses prior vertical connected cloth, not latest tilted drape. No new approved artwork, cross-family gait or native render; legacy body_fit registry is still woodcutter-only. Reproduce: `python -m unittest test_shared_fit test_socket_fit test_adaptive_joint test_body_fit test_continuous_garment test_grip_contact`; `python audit_family_mesh.py`; `python review_shared.py --assets /private/mobile/assets --out /tmp/shared-review`. Next: continuous high-bend corrections, data-driven family/view asset validation and independent art, then shared garment and age-specific locomotion. Do not promote synthetic fixtures to approved profiles.

## Shared family system checkpoint
See [SHARED_FAMILY_SYSTEM.md](SHARED_FAMILY_SYSTEM.md). Tangent-arc solver, data-driven view/family registry, 22 calibrated gait modes and one closed-garment solver exercised across six independently designed vector review families. 1,452 signed joint samples and 2,640 gait samples pass numeric checks; 35 local tests; three playable CPU clips. Original painted woodcutter also uses fillet as opt-in. Private vector assets below target style; not six approved painted families. Native runtime and final visual acceptance remain P0. V0.7D stays on hold.

## Native textured family review (v0.7C)
See [NATIVE_FAMILY_REVIEW.md](NATIVE_FAMILY_REVIEW.md). Native Godot indexed multi-family rendering passes six real viewport captures with synthetic fixtures. Private hybrid cast: six new painted head/neck components, prior SVG body/limb/cloth textures, recalibrated sockets and 48 total CPU-rendered frames (two clips). No private native playback verification. Body art, natural folds and seamless anatomy still require work; no final artistic acceptance. V0.7D held.

## Painted material retargeting
See [PAINTED_MATERIAL_REVIEW.md](PAINTED_MATERIAL_REVIEW.md). 42 private textures upgraded from authorized painted donor; exact existing alpha/head/mesh preserved. Four new local tests; six actual screenshots, 36 crops, 288 sampled overlap checks, two decoded one-second CPU clips (run sampled at 8fps). No new native private verification, independent art or final acceptance. Cloth geometry and visible joint seams remain open.

## Owner visual rejection — cohesive painted character quality
David reviewed the six-family run_008.png preview and rejected the mismatch between detailed painted heads and simplified costume/body silhouettes. Treat these hybrid rigs as engineering previews only, not intended production appearance. P0: independently authored, coherent head/body/costume components with age-appropriate stylized proportions, natural shoulder and neck transitions, sculpted garment silhouettes, matching outlines and painted shading. Match the approved reference artwork and reference animation quality as closely as practical in actual rendered motion, not by generating a presentation board. Do not spend another iteration merely recoloring the existing geometric body textures. Retain shared solver interfaces and use per-family calibrated artwork. Compare full-body frames and playable clips of all six registered families against the approved reference; no final acceptance until David approves actual animation. This is a requirements update, not evidence of implementation.

## Independent painted torso atlas
Six separate upper-costume drawings now integrated with calibrated neck/belt/shoulder landmarks; see [PAINTED_TORSO_REVIEW.md](PAINTED_TORSO_REVIEW.md). Actual CPU frames and sampled clips, 288 sampled overlaps, four new unit tests. Lower garments and sleeve shape still provisional; v0.7C not accepted and v0.7D held.

## Sewn lower garment experiment
See [SEWN_DRAPE_REVIEW.md](SEWN_DRAPE_REVIEW.md). Two actual welded panels, gravity/distance constraints and capsule contact; six-family walking preview and 144 saved geometry samples. All fail provisional maximum strain limit; nine fail 1 mm sampled penetration. Five new tests, no new generated assets. Production and artistic acceptance rejected. v0.7D held.

## Owner ordered correction gates
1. Garment-leg separation — shared opt-in polygon coverage candidate, 2,640 sampled poses pass; actual visual review required.
2. Pointy hems — rounded quadratic corners candidate, two actual six-family clips; rear running dress contour remains stiff.
3. Proportional head/body/hands — next, pending.
4. Reusable complete procedural costume drafting — partial, pending sleeves/actual sewn drape.
5. Klaus-inspired artist-controlled light, texture and depth — held until structure/pattern gates.
See [COVERED_GARMENT_REVIEW.md](COVERED_GARMENT_REVIEW.md). Rejected 3D sewn solver unchanged. No final acceptance, no merge.

## Directional metric pose checkpoint (v0.7C)
See [DIRECTIONAL_METRIC_REVIEW.md](DIRECTIONAL_METRIC_REVIEW.md). Shared metric lab path, 528 original gait state and front polygon coverage checks, 22 local tests and six decoded 3-second CPU clips. Existing side default retained. No native directional runtime, production integration or final artistic acceptance. V0.7D held.

## Hybrid wardrobe correction (v0.7C)
See [HYBRID_WARDROBE_REVIEW.md](HYBRID_WARDROBE_REVIEW.md). Six opt-in cuts, front fitted profiles, shared arm-plane clearance and clipped raster textile materials. 264 sampled states, zero final coverage/width flags; 25 local tests, six decoded three-second CPU clips. Private painted donor not committed; no external download, native Godot directional verification or art acceptance. V0.7C remains open.
