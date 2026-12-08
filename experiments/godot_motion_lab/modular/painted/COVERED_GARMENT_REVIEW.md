# Covered curved-hem diagnostic — v0.7C

David's ordered gates: (1) garment-leg separation, (2) pointy hems, (3) consistent body/head/hand proportions, (4) reusable costume drafting, (5) Klaus-inspired art-directed lighting, texture and depth. Do not advance to aesthetic lighting as a substitute for silhouette quality.

The previous sewn solver was rejected for strain and penetration. This opt-in 2D corrective contour is NOT a repair to the 3D simulation or a physical sewing implementation. It computes exact band intersections of the same fillet leg and sandal polygons drawn by the procedural renderer. Conservative shared rows cover both adjacent bands with 8mm clearance, outward-only side-gradient relaxation and smoothing, and explicit waist/width conflicts. A fitted hip-plane waist uses the body measurement and ease (not a pose-dependent arbitrary width increase). Rounded quadratic hem corners extend slightly below the nominal coverage boundary, not inward through the legs; no exposure-hiding mask. Both legs and raised feet are included. This is one shared implementation for all registered families, with no new artwork.

Reproduce from the painted lab, with NumPy, CairoSVG, Pillow and FFmpeg:
```
python -m unittest test_covered_garment test_procedural_tailor test_sewn_drape
python procedural_review.py --registry hybrid_families.json --art /private/art --heads /private/heads --out /tmp/covered --frames 24 --covered
```

Actual CPU walk/run clips (24 frames each at 24 fps) decode. All 2,640 sampled poses across 22 supported family/gait combinations pass conservative polygon band and width checks; max reported deficit is floating point noise (~4.86e-17m). This proves the nominal lower garment band coverage at sampled poses, not subframe collision, 3D cloth strain, or visual perfection. A lifted foot can broaden the rear dress contour; this remains visually stiff. Current heads/hands/shoulder and art style are unchanged. The hem extends below the nominal length by roughly 1.5–2.1cm in these profiles. Legacy sewn/default modes remain available. No native Godot validation of this new contour. No new generated images. Keep v0.7C open, v0.7D held. Next: visual contour refinement and proportional anatomy calibration, then complete pattern drafting before lighting.
