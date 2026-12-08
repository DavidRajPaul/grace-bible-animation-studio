# Connected garment study — v0.7C (unaccepted)

The old painted pilot independently rotates two front artwork halves and inserts one leg between them. This opt-in experiment removes both halves and the old rear panel from the layer list, inserts a single textured surface in front of both legs and behind the torso, and keeps the old mobile format unchanged.

## Reproduction

From the repository root, run:

    python experiments/godot_motion_lab/modular/painted/test_continuous_garment.py

With NumPy, OpenCV, Pillow, FFmpeg and the original private 1448x1086 painted component sheet:

    python experiments/godot_motion_lab/modular/painted/connected_study.py --sheet /private/woodcutter_sheet.png --out /tmp/connected-study

This produces a CPU-rendered 8-second MP4 and clearance report, if the artwork passes the closed-silhouette contract. Actual private-art execution has not been verified. The separate private evidence archive includes diagnostic.py and the unchanged stance gait logic to reproduce the synthetic clip. No private art is committed.

## Scope and limitations

One row-indexed mesh, fixed waist and projected hem length, both legs represented by capsule proxies, monotone outward drape, deterministic phase offset, and explicit clearance/width flags. The adapter uses unvalidated projected pixel calibrations; the world-space gait is unchanged. A source with internal transparency is rejected. The row warp preserves texture but flattens the authored hem; the algorithm is not appropriate for open garments or every wardrobe family.

Local synthetic fixture: 960x640, 30 fps, 240 frames, full decode passed. Across four gait profiles and two garment lengths there were no sampled waist flags; two brisk frames and 40 running frames exceeded the 1.45 width-ratio gate on at least one silhouette. These remain rejected, not production-ready. Sampled capsule clearance is not a continuous collision proof, nor a measurement of painted anatomy. Actual painted garment and anatomy acceptance, corrective drawings, second calibrated anatomical family, native Godot pixels, and mobile package remain pending.

No publishing or production renderer modifications. Do not merge as a completed v0.7C milestone.

## Recovered-art follow-up
The original private evidence ZIP now supplies `mobile/assets/`. With NumPy, OpenCV, Pillow, FFmpeg and DejaVu Sans installed, run from this directory:

```
python painted_continuity.py --assets /private/mobile/assets --out /tmp/review
python review_silhouettes.py --assets /private/mobile/assets --out /tmp/review
python review_anatomy.py --assets /private/mobile/assets --out /tmp/review
python grip_study.py --assets /private/mobile/assets --out /tmp/review
python export_mobile.py --assets /private/mobile/assets --out /tmp/mobile-connected
python -m unittest test_body_fit test_continuous_garment test_grip_contact -v
```

The older `connected_study.py` intentionally rejects slit source textures; the new `painted_continuity.py` uses the intact rear drawing plus patch and preserves the hem. The 124px length is fixed; the alternate 164px silhouette uses the same art. Waist and hem calibration changed (hem half-width 67 rather than 55); zero width flags is not an artistic proof. The joint study remains separate and falls back on inverted triangles. All four rendered review clips decode; 15 local tests pass. The native mobile package is generated, not runtime verified. No production merge or public art distribution.

## Adaptive-joint and tilted-drape continuation
Use the verified private baseline assets and run `python continuity_next.py --assets /private/mobile/assets --out /tmp/review` and `python review_drape.py --assets /private/mobile/assets --out /tmp/review`. Each produces a 240-frame 960x640 CPU comparison. The adaptive joint radius increases continuously with bend angle; width cross-sections are preserved and the original proximal sleeve cap is restored. No inverted triangles flagged in 960 sampled limb poses. The garment uses a periodic smooth angle optimization with a 55px hem half-width (previous 67px) and fixed 124px local length; peak running row width falls from 185.17 to 158.50px, with no sampled proxy flags in 240 frames. These are local projected geometry measurements, not physical cloth proof. Waist center is anchored but the waist edge rotates. A shortened ankle cuff was inspected separately; an attempted combined render stopped after 210/240 frames and is not accepted evidence. No new mobile runtime evidence, independently calibrated anatomy family, finger artwork or directional turn. Both v0.7C/D remain unaccepted. Run `python -m unittest test_adaptive_joint test_body_fit test_continuous_garment test_grip_contact` (18 tests locally passed).

### Shoulder and wrist review
See [implementation matrix](IMPLEMENTATION_MATRIX.md) for the latest correction and reproduction commands. The earlier garment and mobile previews remain unchanged; no combined native runtime or new wardrobe acceptance is claimed.
