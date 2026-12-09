# Grace Studio V0.5–V0.6 — private illustrated creator candidate

## Run
Open `creator-offline.html` from the private checkpoint in a browser. It embeds the supplied private assets. The public `creator.html` uses ordinary ES modules; choose the generated private `creator-pack.json` if it is not already installed locally. No AI service, backend or CDN is required. Existing `rig-lab.html` and `rig-art.mjs` are unchanged; the new calibration renderer is `creator-art.mjs` and UI template is `creator.template.html`.

Reproduce with Python (Pillow, NumPy, SciPy) and Node:
```
python tools/slice_asset_sheet.py private-sheets web-studio/assets/creator-private --preset five-sheets
python web-studio/build_creator.py
node web-studio/test-rig.mjs
node web-studio/test-archetypes.mjs
python tools/test_creator.py
```
The original five uploads are renamed sheet1.jpeg through sheet5.jpeg in the private package. Region presets are calibrated to 1536x864. They must be adjusted if the source dimensions or drawing positions change. Keep private sheets, generated PNGs, packed JSON and offline HTML off the public repo. No artwork redistribution authorization was inferred.

## Implemented
Seven explicit 16-joint skeleton presets with separate limb lengths, shoulder/hip proportions, fixed 640 floor, shared units-per-metre and head-unit metadata; gait contact parameters are family-specific; older gait lean and cadence bias. The default Ari gait regression passes. Eight source body drawings (Ari 3/4 + profile, other six 3/4). 83 shared catalog crops including separate left/right eye crops, hair guide cleanup heuristic, source-region overlapping body and garment crops with metadata, base/ink masks. The browser creator uses a separate source-image cage, face/hair/wardrobe overlay previews, approximate semantic recolors, local cage sliders, 4 cast presets, tabs, available-view filtering, export/import and PNG export. The source artwork is retained as the base; it is not generated anew.

## Verification
6,734 sampled spatial and 6,734 static states across 7 archetypes; fixed bone lengths and analytical sole contact checks pass; no sampled ground penetration; original gait regression passes. Chromium: 168 rendered pose samples, 112 motion-damped to prevent folds (minimum retention 23.73%), zero detected final signed triangle inversions, JSON/PNG export and import, cast switches, desktop and mobile-sized screenshots. 4s paired Ari 3/4 and profile actual 1000x700 24fps 96-frame video, fully decoded.

## Unresolved / not a production release
- Original full-body drawings have no separate layer boundaries, neutral source joints are manually approximated, and projected source joint offsets are not a guaranteed physical skin-to-skeleton match. Body and wardrobe region crops are **overlapping, unseparated calibration candidates**, not independent fully rigged anatomy. The new creator uses a continuous image cage rather than the requested production two-bone per-part meshes. Motion damping substantially reduces stride and arm reach; the visible character's sole contact is not certified. Older static posture is not separately calibrated.
- The new wardrobe overlays do not cleanly fit all bodies; original vest/skin can show, notably the long-sleeved shirt on Heavy Merchant. True seam-aware sleeve, pelvis, thigh, shin and skirt cages are pending. Footwear/nail controls are disabled rather than silently claiming support. Source facial parts have different directions/proportions; individual iris movement, full face masks, rear hair layering and multi-color masks require artist calibration. Profile customization is disabled. The 6 other families have no side artwork. No claim of 360 degree turnarounds, professional motion, all poses, 60 FPS, remote CI, actual iPhone testing or owner sign-off. Do not declare V0.4 or V0.5–V0.6 complete.
- Next: use the supplied isolated Ari arm/hand/foot components and author proper seam masks and neutral bind anchors; integrate with existing per-part renderer, then independently calibrate each archetype and each wardrobe view. Reuse this catalog and UI rather than generate more placeholder characters. No woodcutter movie/publishing changes.
