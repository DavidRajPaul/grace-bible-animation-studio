# Directional metric pose — v0.7C engineering checkpoint

Status: **experimental CPU review, not approved art, not production or native Godot integration**. Parent: `36a54307aa855c0c242dbc6e567fdf0090f96fbb`, PR #11. Original covered side renderer is still the default.

## Implementation

- `directional_pose.py`: one evaluation of registered `family_gait.pose` per actor and frame. Lift forward/down coordinates into constant, calibrated lateral planes. Body/neck/shoulder/waist and wrist sockets are in metres. Side projection is a lossless adapter to the original gait/coverage; front projects the same joint positions. Explicit supported-mode validation; registered older-adult brisk motion is labeled as brisk in a run comparison, never falsely called running. Parallel planes are an initial 2.5D approximation: no true pelvis yaw/roll, lateral weight transfer, arm abduction, foot yaw, turn or perspective yet.
- `directional_surfaces.py`: front envelopes from the existing tangent-fillet sagittal limb surface; actual projected drawn leg and sandal polygons feed the established conservative `fit_rows` and `audit_rows` band solver. Front hip-plane waist uses independent body widths and ease; rounded outward hem extension. The existing side garment and rejected sewn solver are unchanged. This does not establish physical cloth or pixel-level contact.
- `directional_material.py`: validated skin base, shadow, highlight, ambient and outline shared by procedural face, neck, limbs and hands. Old private painted heads are intentionally not retinted: no semantic masks/approved directional art exist. Legacy painting path remains available, but is not certified by this material contract.
- `directional_art.py`, `directional_shapes.py`: optional reusable vector face/hair/neck shapes, anatomically sized relaxed hand/thumb/finger silhouette, continuous side wrist boundary and rounded sleeve cap, independently configurable headband/veil/belt, separated rear and front head layers. No sex- or name-based solver dispatch. `directional_appearances.json` supplies explicit fixture choices; these are review-only vector drawing substitutions, not approved painted heads. Headbands and veils follow projected head anchors, belts fitted waist; deterministic simple phase-based hanging tail motion. Headband/veil fit is a curve approximation, not collision-solved fabric.
- `procedural_review.actor` is the existing renderer entry point: default behavior preserved; opt-in front consumes a `MetricPose`, and opt-in side uses the same pose and new shared components. This is a lab-level integration, NOT integration into `studio/` or native Godot.
- `directional_evidence.py`: evaluates one sample per actor/time, passes it to both view calls, renders real synchronized CPU video using CairoSVG/FFmpeg at 250 px/m across the six registered families. No AI-generated presentation image or private art in public Git.

## Reproduction

From this directory, with private palettes restored to `/private/art/<family>/palette.json`:

```sh
python -m pip install numpy pillow cairosvg
python -m unittest test_directional test_covered_garment test_procedural_tailor test_sewn_drape -v
python directional_evidence.py --registry hybrid_families.json --art /private/art --out /tmp/directional-review --frames 72 --fps 24
```

FFmpeg/FFprobe are required for video evidence. Six families, 22 supported gait profiles, 24 phase samples each (528) for exact sagittal-state/fixed-bone/contact and front polygon-band checks. Existing side coverage, 25 costume drafts and sewn regression tests retained. CI adds this test suite using synthetic colors; it is not native visual validation.

## Visual review and remaining gates

Actual front and side walking/running comparisons use same physical time, scale and joint state. Four registered young/adult families run; two older families use their existing brisk profiles. Before/after review caught a neckline gap and rear veil painted over the neck; corrected by increasing the concealed neck overlap and separating back hair/veil from face/top wraps. The new vector art remains visibly below the approved illustrated target (profile face identity, shoulders, wrists/fingers, broad stiff hem, cloth folds, sandals, front gait depth and lateral weight shift). It must not replace approved painted artwork. All six need artistic review; do not describe these clips as production-ready. No new native runtime or mobile proof; no actual physical cloth, complete sleeve/upper pattern, finger grip/turn, or lighting milestone. Preserve old side implementation and earlier recovery artifacts. Next: art-directed reusable directional anatomical components and transverse kinematics, rounded garment silhouette refinement, complete sewn pattern integration and real native review. No main merge, production publishing changes or episode release.
