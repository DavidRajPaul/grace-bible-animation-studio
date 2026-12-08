# Anatomical fit study (v0.7C experimental)

This private side-view woodcutter study revises the painted modular prototype. Shoulder sockets are calibrated to the torso artwork, and the head attaches to the torso neck socket. Each arm chain translates with the calibrated socket without changing its bone lengths. The forearm and leg width calibrations are specific to this average-build adult drawing. The split garment panels are longer and follow their associated thigh direction, with fixed per-asset scales. The hem target is at or below the knee in the neutral pose, not guaranteed in all dynamic poses. The current wardrobe still uses rigid panel rotations; fabric clearance, overlap, knee/ankle and sleeve seams and native weighted skinning remain unresolved.

`body_fit.json` and `body_fit.py` establish a narrow compatibility contract: an adult average-build family with named sockets and matched limb/hand/foot/wardrobe families. Other age/build families are refused until separately authored and calibrated. This is not a complete character builder or proof of physical stature retargeting. In particular, the nominal 1.78 m height is an identity setting, not a measured height of the rendered pilot. For future child, slender, fuller, athletic, broad and stocky families, author appropriate anatomical silhouettes and matching garment cuts, socket locations, bone lengths, joint corrective shapes and retargeted gait. Do not merely stretch an adult asset.

Reproduce with the private sheet and motion.py/stance_gait.py from the experiment:

```
python test_body_fit.py
python painted_study.py --sheet private_component_sheet.png --out .
```

Requires Python, NumPy, OpenCV, Pillow and FFmpeg. The 6-second 960x640 silent diagnostic renders 180 frames. It uses sampled affine sprites, not native painted weighted Godot skin. The self-contained mobile project includes the PNGs and poses.json and requires no Python. Native iPhone visual execution of this revision has not been verified. For the root-level Git branch, copy private assets/ and poses.json into the root project folder, never commit them. Use Xogot import on project.godot or open the standalone ZIP folder. No publishing.
