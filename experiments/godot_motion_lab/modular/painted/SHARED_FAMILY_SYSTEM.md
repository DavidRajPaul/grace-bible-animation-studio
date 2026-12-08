# Shared family system — v0.7C (review candidate)

## Implemented
- Tangent circular fillet with continuously selected trim radius, fixed endpoints and preserved strip cross-section widths. Rejects impossible thickness/radius or nonpositive triangle areas; not material-length preservation.
- Registry keyed by family and directional view. Validates compatible part and garment tags, complete sockets, gait calibration, asset paths and review status; no per-character solver branches. Six independently calibrated *review-required* vector family records; no approved production family claim.
- Metric, age- and body-specific authored gait profiles, two-bone IK and planted heel/toe contact. Six slow/normal/brisk walkers; four run profiles for the adult and child test cast. The two older characters have no authored run profile (not a general age restriction).
- Shared continuous garment envelope with local tilt and torso-following fabric collar underlap. Same closed-surface solver for tunics, dresses and robes; no claim of physical cloth simulation or all clothing classes.
- Six separately designed vector character component sets held privately, 42 SVG assets, 6 palettes. The preview uses independently authored head/torso/hand/foot art plus procedural calibrated live limb/sleeve/garment contours; strip/garment SVG reference assets are not fully texture-mapped. The artwork is a first review candidate, below the existing approved painted style.
- Original painted pilot uses the same tangent-arc solver as an opt-in alternative, preserving the existing default.

## Reproduce
From this directory with Python, NumPy, Pillow, CairoSVG, OpenCV and FFmpeg:
```
python -m unittest test_family_system test_shared_fit test_socket_fit test_adaptive_joint test_body_fit test_continuous_garment test_grip_contact
python family_audit.py
python family_preview.py --registry illustrated_families.json --art /private/art --out /tmp/walk --frames 48
python family_preview.py --registry illustrated_families.json --art /private/art --out /tmp/run --mode run --frames 36
python review_painted_fillet.py --assets /private/mobile/assets --out /tmp/painted
```

35 local tests passed. Audit: 1,452 signed bend samples (zero inversions, max cross-section error 1.39e-16 m); 2,640 gait samples across 22 family/mode combinations (zero sampled garment flags, clearance-row failures, joint-limit violations or sole penetration; maximum planted-point error 2.22e-16 m). Subdegree continuity tested; no discrete radius switching. Three complete CPU clips decoded: six-family walk 48 frames, six-family run/older walk 36, painted running comparison 24, 24 fps. No flags in rendered samples. These are sampled proxy results, not continuous collision proof or actual painted-pixel coverage. The sleeve/wrist/ankle and cloth silhouettes still need artistic refinement, especially knee-shaped fabric expansion and dress folds. The torso-following collar reduces belt gaps, not a final textile rig. The six-family renderer is SVG/CPU, not native Godot or the production painted renderer. No approved directional art, professional grip, new native mobile playback, final cross-family painted quality or owner acceptance. The old mobile project remains the latest verified structure.

Keep v0.7C open and v0.7D on hold. Next: improve independent artist-grade painted asset sets with calibrated hidden anatomy, actual pixel coverage and temporal visual review, integrate family mesh playback in native Godot, then owner approval. Do not merge unfinished work or publish private art.
