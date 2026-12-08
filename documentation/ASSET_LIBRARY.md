# Modular artwork and secondary motion (design; first slice implemented in 0.5)

## Implemented so far (0.5)

These are implemented only for the current episode's cast. See [SECONDARY_MOTION.md](SECONDARY_MOTION.md) for details.

- **Manifest.** `library/asset_manifest.json` and `studio/assets.py` define a style ID, body and head families, costume layers (rig parts plus chains), facial features, sockets, hand poses (`art`, `deform` or `missing`) and cloth and hair materials. Loading validates family compatibility and checks that each rig provides the parts, chains and sockets the manifest promises.
- **Cloth and hair.** Elisha's shawl panels and hair locks, and the woodcutter's headband tails, are separate layers on anchored two-bone chains. One shared wind drives them, together with inertia, gravity follow and follow-through. Angle limits stand in for collision. The simulation is deterministic.
- **Riverbank depth.** The riverbank plate is split into sky, far bank, water, ground and foreground depth planes.

**Still design only:**
- the private pack folder layout below;
- more wardrobe, hands and facing views;
- any drawn substitution (none exist yet; poses without art are refused).

## Added in 0.6 (character creator)
- Drawing substitutions (`swaps`) for hands and whole-face expressions, garment `overlay` parts cut from another hashed drawing, rig variants with `extends`, and baked facial `features`.
- Skeleton contract `library/skeletons/painted_biped_v1.json` and retargetable painted clips in `library/painted_clips/`.
- Manifest entries for the young villager and its shawl and almond-face variants (concept art, pending approval), Elisha's `point` hand as art, and the woodcutter's `worry`, `shock` and `joy` expressions.
- Details, commands and limits: [CHARACTER_CREATOR.md](CHARACTER_CREATOR.md).

Facial data added in the v0.6 facial-defect pass: mouth `fill: "beard"`, per-eye `gaze`, brow `clip`, swap `fit: "similarity"` and `speech`, body `under_soft_edge`, rig `defringe` (see CHARACTER_CREATOR.md, "Facial quality").

## Principle
Build a curated, reusable art library, not a random character generator. Professional 2D rigs combine layered drawings, bone/curve deformation, drawing substitutions and hand-authored key poses. Not every fold or strand needs a separate sprite. Split only what moves, changes depth or is swapped. Reuse animation controls and compatible parts; preserve individual identity, anatomy and costume.

## Minimal data model
Use ordinary versioned JSON and transparent artwork, with a style ID, body/rig family, view, slot, anchors, scale, layer/depth, mesh/weights or rigid socket, material and optional secondary-motion profile. Each asset has a stable ID, provenance, source hash and license. Character manifests select compatible assets and lock proportions, color palette, facing drawings and approved combinations. Reject missing/unsupported combinations; never randomize an established character. No database, GUI editor, procedural character generator or mandatory Godot migration.

Suggested private pack folders:
- characters/approved/<id>/<view>/ : body, head, facial drawing substitutions, costume, hair, hand poses.
- wardrobe/<rig_family>/<view>/ : tunic, robe, shawl front/back, sleeve, belt, headband and tail.
- features/<head_family>/<view>/ : eyes, eyelids, brows, nose, mouth chart, hair, beard and moustache.
- props/ : staff, axe, stick, baskets, tools, each with sockets, scale and contact points.
- environments/<location>/ : sky, far hills, architecture, trees, ground, water, foreground, masks and depth.
- motions/ : reusable pose/clip definitions, optional secondary-motion profiles.

Wardrobe and facial features are compatible within a family and view, not universal. Whole silhouettes, head turn drawings, sleeve seams and hidden overlap art need artist review. An eyebrow or eye may be a drawing substitution rather than a separate object; the nose often remains painted into the head. Use matching palettes and shading; do not stack unrelated art. Store source and derived art privately until rights verified; code and synthetic regression fixtures remain open source.

## Cloth and hair
Start with Elisha's shawl and woodcutter's headband tails. Keep shoulder/knot anchors attached to the body; put two or three deform bones or mesh control points along the free edge. Add bounded damped follow-through driven by a shared time-varying wind vector and actor acceleration. Roots stay pinned, ends respond with delay; heavier fabric moves less, light tails more. Use fixed-timestep deterministic sampling, per-material limits and collision/occlusion masks; no full cloth solver yet. Hair locks and beard tips can use the same mechanism later; avoid whole-head oscillation, rubber sleeves and perpetual sine-wave movement. Use custom drawings for extreme folds and poses. Integrate one wind event with canopy/reeds and clothing so the scene feels coherent.

## Camera direction
Use an establishing shot only as long as needed, then readable medium/close-up shots, object inserts and reactions. Actor and object positions are independent of camera. Keep eyelines and screen direction, meaningful look room, and use actual transformed bounds when available. For parallax use separate background planes with different depth factors; translating a flat painting alone is not a new camera angle. For a real reverse angle, supply matching background and character view art. Use restrained ease-in/out pans/trucks only when motivated; no constant zoom, needless camera shake or clipping. Render portrait compositions natively with legibility in mobile safe areas.

## Next incremental acceptance
1. Two approved facing poses, 3–4 hand drawings, separate shoulder-fixed shawl and headband tail, one riverbank with real depth layers. Keep current voices/mesh renderer.
2. A 5–8 s wind/gesture test: gust begins in foliage, light tail reacts, heavy shawl lags, settles; roots/knots remain fixed. Test zero wind, deterministic replay, max deformation, joint/socket continuity and visual seams.
3. A 10–15 s voiced exchange using natural eye contact, restrained body weight shift, readable hand/prop contact and deliberate shot changes. Include close-up, insert and reaction. Review actual video with audio.
4. Only after passing, add one walking/crouching pose set and build the full episode; expand wardrobe, eyes, hair, props and locations when a new story needs them.

Do not claim arbitrary mix-and-match characters, wind simulation or a production renderer until implemented and verified. Compare the current Python mesh backend with Godot only if the same assets and plan show a meaningful quality/performance advantage.

## Reference practice
- Toon Boom Harmony: https://docs.toonboom.com/help/harmony-25/essentials/getting-started/deformation.html
- Drawing substitutions: https://docs.toonboom.com/help/harmony-21/essentials/cut-out-animation/about-swap-drawing.html
- Multiplane: https://docs.toonboom.com/help/harmony-20/essentials/getting-started/multiplane.html
- Godot 4 cutout: https://docs.godotengine.org/en/4.2/tutorials/animation/cutout_animation.html

## Concrete painted artwork selection

The experimental `studio.painted_catalog` module now implements family/view/slot-compatible artwork composition, deterministic cast request resolution, resource hash verification and same-geometry rig-candidate generation. See [PAINTED_CATALOG.md](PAINTED_CATALOG.md) for the private catalog commands and known limitations. This complements the existing motion/material manifest; the script compiler still needs integration. Palette masks are not articulated wardrobe layers.

## v0.6 art expansion and recovery

The private handoff includes four female concepts with distinct garment silhouettes, a facial-design comparison and an expanded asset concept poster. These images are design targets, not separated interchangeable assets. Prioritize true hand and garment substitutions, one calibrated female base rig, compatible facial changes and reusable painted motion clips before increasing catalog breadth. See [V06_HANDOFF.md](V06_HANDOFF.md) and `library/private_art_index.json`.

## Physical size and character families

Use [WORLD_SCALE.md](WORLD_SCALE.md) and `library/world_scale.json` for metric dimensions, ground/depth anchors, adult and age-specific child defaults, all-gender body-build variation and environment/prop scale. New private lineup is concept art; no newly calibrated rigs are claimed. Add metric manifests and validation incrementally.

## Connected garment contract (experimental)
Closed side-view garments can use the lab's single indexed row mesh and unsplit premultiplied RGBA texture. Calibration includes waist width, projected length, hem width, clearance, proxy radii and width limit. A source with internal transparency is rejected rather than silently filled. This contract is not yet calibrated for another body family, open robes, sleeves, trousers or other views. Preserve original art and private provenance; use authored corrections for demanding poses.

## Recovered painted garment and grip diagnostic
The side-view adult sheet contains a slit-front tunic, intact rear fabric, relaxed and fist hands, but no intermediate grip or directional views. The pilot's reconstructed closed garment uses the existing rear texture plus the front patch; crop coordinates are asset-family-specific. The alternate length uses the same art, not a second independent wardrobe family. Private art, derived textures, sampled poses and videos stay out of Git.
