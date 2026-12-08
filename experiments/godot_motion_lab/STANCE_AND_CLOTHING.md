# Extended-stance locomotion and clothed transfer (experimental)

This isolated experiment fixes the persistent squat in the earlier diagnostic. The new `stance_gait.py` computes heel/flat/toe support about a world anchor, a swing trajectory, and a reach-constrained pelvis. It preserves the previous full-body chain and arm motion in `motion.py`; the native Godot playback now checks rotated sole positions against the support anchor. The gait solver is deliberately planar, not a dynamics or collision simulator. It has no gait-transition planner yet.

## Reproduction

From `experiments/godot_motion_lab`:

```
python motion.py --test
python motion.py --out godot/poses.json
godot --headless --path godot -- --smoke
python preview.py
```

Previous knee flexion (mean during 35–62% of stance, measured at 240 Hz over 10 seconds): 67.4 / 69.3 / 74.0 / 86.8 degrees (slow / normal / brisk / run). Revised: 21.53 / 20.95 / 20.98 / 32.50 degrees. These are diagnostic pose metrics, not clinical or animation quality claims. All four reference profiles retain exact analytic sole support, fixed segment lengths, no penetration at heel and toe, and the required support/flight distinction. The model has an explicit regression check against persistent crouching. It has not been calibrated to live-action motion capture.

## Six-character clothed preview

Requires the user's private `grace-studio-v06-world-scale-handoff-compact.zip`, Pillow, OpenCV, NumPy and FFmpeg. Set `GRACE_CLOTHED_WORK` to a private working directory outside the repository, then extract the named entries below. No source art or preview media is part of this PR.

```
export GRACE_CLOTHED_WORK=/absolute/private/work
mkdir -p "$GRACE_CLOTHED_WORK/private"
unzip -q /absolute/compact.zip 'approved_pack/assets/characters/*/full.png' 'concepts/female_character_sheet.png' 'character_lineup_scale_v06.png' -d "$GRACE_CLOTHED_WORK/private"
python prepare_cast.py
python cast_preview.py
```

The six drawings are the existing Elisha and woodcutter, young and elder women from the female concept sheet, and age-five boy and girl from the prior lineup. Art status remains separate from rig status. Heights in this diagnostic are design values; elder/child and long-robed variants adjust speed, cadence and stride. The renderer is an independent Python/OpenCV raster test, not native Godot painted skinning. It uses manually marked garment boundaries, original torso and face artwork, reconstructed leg silhouettes, rotating original sandal textures, some independently pivoting forearms, and experimental continuous horizontal garment-width adjustment. The 3/4 art and staff-holding pose were not authored for locomotion, so arm swings, hem folds, foot silhouettes, facing, and staff ground contact are not production-ready. Some cloth stretching and small edge artifacts remain. No lip sync or audio in this motion-only study. It is deliberately a diagnostic, not a claim that all six actors are fully rigged or that the film is ready.

## Next quality gate

Do not use ever larger warps to conceal missing anatomy or garment drawings. Replace the most difficult poses with independently authored garment panels and calibrated directional drawings, preserve hand and elbow attachment, implement actual object-contact/closed-grip assets, and verify painted appearance in Godot. Foot-support metrics alone cannot establish natural movement. Add start/stop transitions and validate the first axe-head sequence with actual painted assets.

References: Toon Boom Learn, Walk Analysis (https://learn.toonboom.com/modules/walk-cycle-animation2/topic/walk-analysis); Animation Mentor, Animating Dynamic Run Cycles (https://www.animationmentor.com/blog/animating-dynamic-run-cycles/).
