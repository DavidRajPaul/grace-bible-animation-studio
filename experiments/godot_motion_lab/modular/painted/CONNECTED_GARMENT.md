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
