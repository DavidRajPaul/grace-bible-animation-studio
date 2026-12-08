# Godot motion lab — experimental v0.7

Isolated prototype, not a replacement for the painted renderer or a finished character rig. No private artwork, voices, or video is needed. The original vector drawings are technical diagnostics only.

## Run
Python 3.10+ (standard library for motion checks). `python motion.py --test` checks 600 samples for each gait, segment lengths, planted ankle slip, support/flight and 101 finger poses. `python motion.py --out godot/poses.json` generates samples. Godot 4.5.2: `godot --headless --path godot -- --smoke` checks 615 bone poses; `godot --path godot` plays the diagnostic. `godot --path godot --write-movie motion.avi --fixed-fps 30 --quit-after 615` can export. Install numpy, pillow, cairosvg and FFmpeg to run `python preview.py` for independent SVG evidence. Godot has not been run locally: the executable was unavailable and the network download failed. CI or an uploaded official Linux binary is needed for native validation.

## Design
- Four distinct gait profiles, 0.65/1.20/1.65/2.80 m/s; continuous root translation, foot contacts scheduled in world coordinates, fixed two-bone IK lengths. Walk has double/single support and no airborne intervals; run deliberately permits flight. These are design speeds for the diagnostic adult, not universal speeds.
- Four finger chains and an anchored thumb; positive local flexion, fixed segment lengths, continuous drawn contours. The projected preview is schematic and does not solve contact with an object. Thumb opposition and grip-specific occlusion require calibrated hand artwork and collision checks. A fixed palm position alone is not a grip.
- Native Godot Skeleton2D/Bone2D playback uses sampled pose data, not the native IK modification stack yet. Fixed local segment offsets within each diagnostic family. No claim of production weighted Polygon2D skinning. No turning by sheet compression.
- Existing raster rigs, world-scale work and PR #9 remain untouched. No publication. Keep this branch isolated pending review.

## Next acceptance
1. Verify Godot runtime and capture its native playback. 2. Build animation-ready layered artwork with overlapping joints, separate palms, fingers, thumb and calibrated closed-grip drawing. 3. Add heel-toe roll, start/stop, transitions between gaits, body-type and age retargeting, joint-limit and collision constraints. 4. Add alternate head/body views and turn keys. 5. Test on one painted male/female rig and real basket transfer, then compare with raster backend. No engine migration without visual approval.

References: https://docs.godotengine.org/en/4.5/classes/class_bone2d.html ; https://docs.godotengine.org/en/4.5/classes/class_skeleton2d.html ; https://docs.godotengine.org/en/4.5/classes/class_skeletonmodification2dtwoboneik.html
