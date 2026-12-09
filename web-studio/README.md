# Grace Studio V0.4 — integrated closure candidate (not artist-approved)

One adult character Ari. Browser-only character/rig lab; no private artwork in public code. Prior V0.4b is preserved. The entire V0.4 closure pass includes independently drawn profile head/body/clothing/feet, shared spatial gait projection, walk/run with contact/flight, adjustable all-four-limb mesh strip rows, shoulder/cuff and profile ankle continuity corrections, and visual comparison with world-relative floor markers. No expansion or episode production.

## Run
Open `rig-lab.html`. Choose walk or run, switch Front/Profile under Limb deformation, use the skeletal overlay, and adjust elbow/knee blending or individual limb row weights. JSON saves appearance and mesh parameters (not pose restoration); PNG export uses the visible view. Front manual IK remains editable. `index.html` is the reference import library. The profile view is available for gait, not every manual pose. A camera view switch uses the same world state, not independent motion.

## Reproduce
`python build.py`; `node test-rig.mjs`; `node test-closure.mjs`; `python test_browser.py` (Playwright, Chromium); `node render-closure.mjs`; `python render_video.py` (CairoSVG, FFmpeg). The 8-second paired video is 1080x756, 24 FPS, 192 frames, decoded. All reports are in the private checkpoint. The first four seconds walk, second four seconds run. Camera follows root; ticks in profile move relative to the character.

## Results and limitations
15,376 limb surface samples (961 time samples per view and gait, four limbs). 14,176 ordinary weighted strips, 674 corrected strips, 526 explicitly segmented overlapping strips; no sampled invalid final triangles or contour fallback. The segmented case is not a continuous weighted mesh. Signed triangle areas do not prove all possible user weight edits, lack of self-intersection or physical collision. Corrective geometry may override custom rows during a folded pose. Legacy tests (including 1,681 sole walk and 1,921 run states) remain; raw continuous run arm mesh rejection still occurs, now routed through an explicit layer substitution. Actual browser tests include profile toggle, row and knee edits, JSON round-trip, PNG, manual wrist drag and mobile viewport. No claim of real iPhone verification.

## Acceptance
The side artwork improves movement readability, but simple frontal foreshortening and profile garment/hand/foot style remain unapproved. Root, balance and flight are kinematic, not force-based; torso/head are authored deformable/rigid curves, not full-body paintable mesh; no individual finger articulation, direct editable bind skeleton, complete directional turnaround or physical scene collisions. V0.4 functionality candidate only, owner visual and complete rig acceptance remain open. V0.5 can build on this branch but must not be represented as production-ready or complete while these gates remain. No production workflow changes or publication.
