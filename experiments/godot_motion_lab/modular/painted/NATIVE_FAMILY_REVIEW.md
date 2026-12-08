# Native textured-family review — v0.7C (not accepted)

## Implemented

- An opt-in indexed textured 2D playback exporter, `native_family_export.py`, uses the shared metric family gait, joint fillets and closed-garment contours. No character-name branches, no pre-rendered frame images. One ordered command stream includes sprite quads, continuous arm/leg and sleeve strips and cloth meshes; per-family assets and calibration remain data. Native Godot 4.5.2 Compatibility renders the actual indexed triangles using RenderingServer. Python still prepares poses; this is not a live Godot Skeleton2D/IK solver.
- `prepare_painted_textures.py` prepares six independently painted head/neck images from a private generated sheet, and converts the prior independently designed SVG body/limb/garment components into textures. Neck and shoulder dimensions were recalibrated in `hybrid_families.json`; original registry and approved woodcutter art are preserved. New artwork is a review candidate, not a replacement for the approved woodcutter identity. Deterministic pigment grain and broad relief shading supplement the vector material. Cloth UV fold motion is continuous, with anchored side/hem coordinates; a sleeve underlap and shared cuff overlap reduce attachment discontinuities. This is texture/material animation, not physical folds or an approved painted body.
- CPU review `render_mesh_review.py` consumes the same command stream. Two 24-frame clips at 24 fps, 1200x1080, fully decoded; 48 total frames x 6 families, 3,744 commands; zero sampled solver flags. The selected stills have been visually inspected. The heads are substantially more detailed than the bodies, the sleeve/cuff seams remain visible in places, and garment contours still look stiff or bulge on some poses. Actual painted-pixel collision proof is not established.

## Native runtime evidence

GitHub Actions Godot motion lab run 48097626936 at code checkpoint a3db8cac26cdb292a2ace00f7829481c6fb100ff succeeded. Godot 4.5.2, Mesa llvmpipe via Xvfb. Native capture test generated six real viewport PNGs (walk/run, indices 0/3/7), tested all six tiles for foreground pixels and changing image hashes. Uploaded artifact 16182719938, SHA256 ad3f4e7cf388d280d6fe33db6a94aeb52c743bced3a601abec2ad44261bfcba5. Uses deliberately synthetic test textures, not private character art. [Run](https://github.com/DavidRajPaul/grace-bible-animation-studio/actions/runs/48097626936) / [captures](https://github.com/DavidRajPaul/grace-bible-animation-studio/actions/runs/48097626936/artifacts/16182719938).

## Reproduce

From this directory, with NumPy/Pillow (fixture) or CairoSVG/OpenCV/Pillow/FFmpeg (private art):

```
python native_family_export.py --registry hybrid_families.json --out /tmp/native-fixture --fixture --frames 8
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a -s "-screen 0 1280x1200x24" godot --path /tmp/native-fixture --rendering-method gl_compatibility --audio-driver Dummy -- --capture-test
python prepare_painted_textures.py --registry hybrid_families.json --art /private/art --sheet /private/painted_heads.png --out /tmp/private-textures
python native_family_export.py --registry hybrid_families.json --texture-root /tmp/private-textures --metadata /tmp/texture_metadata.json --out /tmp/private-native --frames 24
python render_mesh_review.py --project /tmp/private-native --out /tmp/review
```

Private native project is self-contained with root project.godot, 48 texture files, mesh_frames.json and both gait modes. No Python required at playback. No native private artwork or Xogot execution verified locally. All 35 preceding unit tests pass locally; public fixture native rendering is separately verified.

## Acceptance and next step

V0.7C remains open. Only new painted head/neck components are illustrated at the new target detail level; bodies are still vector-based. Two attempted generated torso sheets returned misleading promotional boards; discarded, not evidence or assets. Professional painted independent torso, limb, hand, sandal and garment components for every family still need creation/calibration and visual refinement. The native pipeline supports these future textures without new family-specific solver code. Continuous visible seams, actual paint coverage, natural cloth shape/folds, correct anatomy and private native playback require inspection before David's final approval. V0.7D remains on hold. No publishing, production renderer changes or unfinished merge.
