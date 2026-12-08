# Body-driven procedural tailoring — v0.7C reset

Owner rejected independent generated torso/costume images and mismatched body/head/hand proportions. The existing atlas and material experiments remain isolated as historical diagnostics, not production asset strategy. Do not generate another per-character costume atlas.

## Implementation
- `procedural_tailor.py`: separate side-view body dimensions from wardrobe geometry, deriving initial stylized measurements from the existing metric family and body-build presets (not anthropometric research). Hand and head sizes come from family proportions. Pattern drafting returns two matching front/back tabard panels, open neckline/armholes/hem and four paired seam lengths in metres. Ease and flare are design inputs; no raster clothing required.
- Projected costume fitting uses body waist/depth and garment ease/flare. Existing gait and fillet/cloth envelope retained. `procedural_review.py` renders a continuous upper/lower outline, material-coordinate fold strokes, procedural sleeves, limbs, hands and sandals using CairoSVG, NumPy and the original registry; existing identity head images are optional. Basic procedural fallback face is a diagnostic, not an accepted modular face system.
- Five local tests pass: body dimensions invariant to wardrobe-width changes, 25 distinct metric draft variants with matching seam geometry, ease/flare change fit, invalid data rejected, 528 sampled gait poses across 22 modes have no proxy flags. Two complete 24-frame 24fps six-family CPU clips decode. No new generated assets. Actual screenshot confirms style still too simplistic, sleeves appear patch-like, wrist/sandal anatomy and garment knee bulges remain. Do not promote this preview to production.

## Open-source integration investigation
FreeSewing (https://freesewing.eu/docs/about/) offers measurement-driven parametric pattern drafting; GarmentCode (https://github.com/maria-korosteleva/GarmentCode) offers programmatic sewing patterns and a 3D draping pipeline; Blender cloth sewing springs (https://docs.blender.org/manual/en/5.1/physics/cloth/settings/shape.html) can join pattern edges. Evaluate licenses and a small reproducible biblical tunic experiment before adopting external dependencies. None of these three has been integrated or executed yet. The current two-panel draft is not physically sewn, no sleeve pattern, no material-length conservation, no true cloth simulation. Flat panel draft and side-view projection are separate outputs, not a simulated sewing-to-drape pipeline.

## Reproduce
From the painted lab, with NumPy, CairoSVG, Pillow and FFmpeg:
```
python -m unittest test_procedural_tailor
python procedural_review.py --registry hybrid_families.json --art /private/art --heads /private/previous-project/textures --out /tmp/procedural-review --frames 24
```
Omit --heads for primitive procedural diagnostic faces. The palette data may be independently authored; no new raster full bodies or costumes required. Public branch contains only code. Native integration remains pending.

## Next gates
Body measurement data independent of costumes, coherent stylized reusable anatomy components (head/face, hands, feet, neck and shoulder), parametric sewing patterns with sleeves and matching seam lengths, actual stitched/draped garment experiment, shared material and fold model, native playback and owner-reviewed real frames across six families. Demonstrate onboarding many characters through parameters/components, not per-character images. Keep v0.7C open; v0.7D held, no merge/publish.
