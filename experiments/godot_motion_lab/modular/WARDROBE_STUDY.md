# Modular wardrobe study (v0.7 experimental)

The v0.7 scope was tightened around reusable modular artwork and natural full-body motion. This isolated study reuses the existing side-view recipes and gait solver; it does not alter the painted renderer. The sleeve and limb contours are generated independently, and the split garment panels have fixed lengths and bounded angular motion. The art is original SVG diagnostic artwork, not approved painted art. No extracted reference art, no AI video service.

Run from the repository's `experiments/godot_motion_lab/modular` directory:

```sh
python cloth_study.py --out /tmp/wardrobe-preview
```

Requires Python, CairoSVG and FFmpeg. In the standalone source ZIP, run from the root. The resulting silent 8-second clip covers four gait profiles at 1024x576, 30 fps. Full decode: 240 frames. `verify()` checks 1,920 panel samples, fixed length and width, and bounded tilt; these checks do not establish cloth collision safety, correct skin deformation at every joint, or artistic quality. Long/full robes, corrective shapes, realistic fingers and grasp, multi-view art, emotional acting, and native Godot rendering of these new dynamic contours are pending. No production changes or publication.

## Mobile testing
Xogot supports Git cloning in its newer release. Clone the repository, switch to `chatgpt/godot-motion-lab`, and open `experiments/godot_motion_lab/godot/project.godot`. Python-generated animation data is required by the existing scenes; use the self-contained mobile project package when generated data is absent. The wardrobe study is currently a Python/SVG render, not a new native mobile scene.
