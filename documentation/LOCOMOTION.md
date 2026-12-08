# Locomotion, reach, handoff and facing (v0.7)

Everything here works on the raster mesh rigs (`studio/raster_rig.py`). Nothing needs private art except the
acceptance scene; the unit tests use synthetic geometry.

## Walking: planted feet (`studio/locomotion.py`)
A walk is a plan, not a looped clip. An actor lists `walks`: `{"t0", "t1", "x0", "x1"}` (optionally `step_m`,
`lift`, `dip`, `arm_swing`). `plan_walk` lays out foot placements first and derives the body from them.

- The root is the mean of the two feet. The first and last steps are half steps, so the actor starts and stops with
  both feet together.
- A stance foot never moves. A swing foot lifts on a sine arc (`0.09 * step + 4` art px) and pitches its toe.
- The hips dip by what two-bone IK needs to reach the next planted foot, plus 30% bounce, so the stance leg stays
  in contact even at long strides.
- Skirt and hem bones follow the feet (`hem_follow` 0.3). Longer strides shear the hem, so keep `step_m` near
  0.34 x height.
- A step must last between 0.2 and 1.2 s; the plan is refused otherwise.
- The rig must have `thigh_*`, `knee_*` and `ankle_*` bones; a rig without legs is refused with a clear error.
  Because FK walk clips would slide the feet, `library/painted_clips/walk_cycle.json` was removed.
- QC `locomotion` reports measured stance slip per actor (villager: 0.29 px, about 2 mm, over six steps).

## Reach and prop handoff (`studio/reach.py`)
- `reach.r` / `reach.l` tracks take a world `[x, y]` for the palm socket, or `null` to release. Start every track
  with `[0, null]`: before its first key a track holds the first value.
- Shoulder, elbow and wrist are solved by the same two-bone solver (elbow bends down). Reach channels bypass the
  calibrated pose limits because the IK result is a position constraint, not an acting choice.
- Props: `attach` (`upright` keeps it vertical) and `handoff` (`from` and `to` are `{actor, socket}`, with
  `duration`). The prop travels palm to palm and ownership changes when the move ends.
- QC `handoffs` records the palm gap at the midpoint and the largest prop step (acceptance scene: 0.88 px).
- Limit: there is no closed-grip hand drawing, so the open drawn hand sits behind the basket handle.

## Facing (labelled interim)
`facing` tracks take `right`, `left` or a number in [-1, 1] (never 0). Only the approved right-facing art exists, so
an actor must opt in with `"mirror": {"reason": "..."}`; QC lists `mirrored_actors`. A turn squashes the drawing
about the feet (minimum |scale| 0.14, `turn_time` 0.32 s), flips it, and flips the gaze. Mirroring also flips
costume asymmetry (belt side, shawl). Replace with drawn left-facing views when they exist.

## Reproduce
```
python tools/build_v07_scene.py
python -m studio.raster_scene projects/v07_basket_handoff/scene.json --pack PACK --derived PACK_x4 \
  --kokoro kokoro-v1.0.onnx --voices voices-v1.0.bin --rhubarb rhubarb --cache CACHE --out OUT
python -m studio.raster_scene projects/v07_basket_handoff/scene_vertical.json ...   # 1080x1920
python -m pytest tests -q
```
