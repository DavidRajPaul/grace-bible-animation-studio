# Grace Studio — Character & Rig Lab (v0.1 prototype)

Artist-first reset. The intended style is hand-drawn 2D, clean silhouette, readable hands and faces, two or three cel-shaded tones, optional texture. The new reference images are private style references, not cleared distributable art. Prior episode and experimental branches are preserved.

Open `index.html` in a modern browser (or serve via any static host), then import a Grace v1 JSON pack or PNG/JPEG/WebP drawing. The public app intentionally contains no private art. Private `Grace-Studio-private.html` is a self-contained local build with a starter gallery (four recovered cast drawings, six rejected legacy family reference screenshots, three new style references). No server or backend, no network calls; exports are local. Export JSON to retain the selected drawing and edited joint calibration; optional pose is recorded for inspection but import restores rest calibration only. Physical height readout is an estimate based on image bounds, not measured world scale. Save exported files before refreshing.

## What works
- Reference gallery, image import, duplication, metadata, reference direction, PNG and JSON export.
- Full-body joint overlay and manual joint calibration via dragging or numeric inputs. The default skeleton is only a guess, never automatically accepted.
- Independent two-bone wrist/ankle IK in a skeleton-only test mode, aspect-correct lengths, unreachable target clamping. No rendered artwork deformation, foot locking, joint angular limits, full-body physics or hand grip is claimed.
- Responsive browser layout. Node regression: `node rig.test.mjs`. The inline solver must match rig.mjs. Private browser interaction check: `python browser_test.py` (Playwright + Chromium; runs local HTML in page content because navigation was blocked in the test sandbox). Browser tests use the private pack and are not run on public CI.

## Next
1. Add an original, neutral-pose, artist-designed character component atlas with eyes, brows, mouths, hairstyles, hands, costume contours and explicit sockets. Keep artistic shapes simple and coherent. Use style references as inspiration, never copy unlicensed art to public Git.
2. Implement actual skinning of those components, joint angle limits, editable weights, pose comparison, hand poses and ground contact; review one character visually before expanding.
3. Add reusable character customization, face expressions and authored front/side/three-quarter/back variants; never fake unseen directions.
4. Expand the rig and physics only after visual acceptance. Movies remain on hold.

This is not a complete character creator, rigged character, production animation engine or hosted website. No production workflows touched.
