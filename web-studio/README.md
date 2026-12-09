# Grace Studio V0.4 alpha — sole contact and coordinated walk (candidate)

One character, Ari. This pass extends the existing V0.3 rig and creator rather than changing the cast or building a film. `rig-lab.html` is the standalone browser application; `index.html` is the private-import library entry point. No dependency or network required in the browser. No private reference art in the public code. 

## Implementation
- Rigid foot geometry, fixed heel and toe world pivots, flat stance, continuous swing and actual projected sandal drawing, including closed sole sidewalls.
- World-space support-weight proxy, pelvis side transfer, counter-rotating hip/shoulder axes and coordinated opposite arm swing; fixed spatial segment lengths. Root is still prescribed, not simulated.
- Same 17-degree elevated front projection for the pose and the foot drawing; no fake second character view. Side contact diagram is a skeletal diagnostic only, not directional artwork. Skeleton view marks heel/toe contacts, UI reports contact modes.
- Legacy planar pose and spatial ankle-anchor gait preserved as regression references. No expansion, movie, paid services or publication.

## Reproduce
`python build.py`; `node test-rig.mjs`; `python test_browser.py` (Playwright + Chromium); `node render-preview.mjs`; `python render_video.py` (CairoSVG + FFmpeg); `node render-contact.mjs` (SVG diagram, optionally convert to PNG with CairoSVG). Actual motion preview: 16s, 540x756, 24fps, 384 frames. Contact sheet samples one walk cycle. Previous 384 planar samples, 96 reach tests and 961 legacy walking samples retained. New 1681 sampled poses / 2110 contact samples, 352 heel, 1239 flat, 519 toe; no sampled ground penetration or active contact-coordinate error beyond floating-point precision. See test-report.txt and browser-report.txt. Local Chromium responsive viewport, no actual iPhone verification.

## Acceptance limits
Not complete V0.4. Front art still stylized and walking stiff, especially visible arm swing and torso. Support weight is a kinematic proxy, not center-of-mass or force simulation. Sole contacts are mathematical point tests, not pixel/physics collision certification. No calibrated metric proportions, actual side/rear artwork, run, seated motion, editable mesh weights, true physics or full acting. No hosting or CI verification. Next: natural stride/body action with directional drawings and better shoulder, foot and hand art, running study, rig weight editing. Owner visual approval required before expansion. Old engine branches untouched.

## V0.4b — Running and adjustable arm weights
- `RUN` uses a distinct .8 s gait, .40 stance fraction and 184-unit stride. Shared rigid sole contact, authored aerial arcs, torso lean and opposing arm motion. Kinematic, not dynamics. Original walking retained with stronger lean/arm action.
- Two-bone linear blend strip (`armMesh`) with adjustable elbow blend width and wireframe. Mesh is optional; signed area rejects inverted triangles and reverts to original contour. 460/3842 sampled run arm meshes rejected at default width; not a fully validated mesh or whole-body paint editor. This can switch outlines and is not suitable for production playback. Front run still reads stiff; directional artwork is pending. Closed running fist is a static shape, not finger articulation.
- 1921 running states, 383 aerial samples, 2506 active sole points, zero sampled penetration, length/contact and periodicity checks pass. Prior regression tests pass. Browser test checks running and adjustable weight controls in addition to old tests. Actual walk/run 8-second 540x756 24fps 192-frame video, decode verified. To reproduce full 20s study: `node render-preview.mjs && python render_video.py`.
- No artistic acceptance, hosting, native mobile testing or collision dynamics. Do not expand character library until accepted. Next: directional illustrated character parts, full-body deformable rig and robust weight painting, natural readable stride, visual review.
