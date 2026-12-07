# Wind, secondary motion and depth layers (0.5)

This is the minimal secondary-motion system proposed in [ASSET_LIBRARY.md](ASSET_LIBRARY.md).
It is not a cloth or hair simulator. It adds anchored follow-through to the few costume and
hair pieces that need it, drives them and the painted vegetation with one shared wind, and
splits the painted location into depth planes so that restrained camera moves show parallax.

## Shared wind (`studio/wind.py`)

A scene's `wind` block defines a steady breeze plus gust envelopes. A gust enters at
`origin_x` and travels across the location at `front_speed`. Upwind trees move first, then the
characters' clothing, then the reeds and canopy downwind. Turbulence is a sum of fixed sine
partials with phases from a CRC32 of `seed`.

The wind value is a pure function of `(t, x)`, so every consumer sees the same gust at the same
place. Consumers are clothing and hair chains, reeds, grass, canopy and the ambience track,
whose wind bed swells with the gusts.

## Anchored chains (`studio/secondary.py`)

The rig manifest lists `chains`. A chain is two or three deformation bones whose first bone is a
child of a body bone (the attachment), plus a tip point, a material and angle limits:

```json
{"name": "tail_a", "bones": ["tail_a1", "tail_a2"], "tip": [28, 166],
 "material": "linen_light", "limits": [-8, 40], "weights": [1.0, 1.15]}
```

Each bone is a damped angular spring. These forces act on it:

- **wind** across the bone;
- **inertia** from the attachment's acceleration;
- **gravity follow**: the piece keeps hanging when the body tilts;
- **follow-through**: the reaction to the parent bone's angular acceleration, so the tips lag the roots.

Materials live in `library/asset_manifest.json`: frequency, damping ratio, wind response,
inertia, follow and coupling. Heavy wool lags and moves a few degrees. A thin linen tail moves
the most.

**Collision.** Collision is handled with angle limits and a stiff soft stop, not with
intersection tests. For example, a headband tail may swing outward 24° (hard guard 30°) but only 6–8° toward the
neck. QC reports the maximum angle and the number of frames spent at a limit.

**Attachment.** Roots cannot detach. The first pivot is transformed by the parent bone only,
and the mesh near the attachment is weighted to the body. A test checks this.

**Determinism.** The simulation runs once per scene before any frame is drawn. It uses a fixed
240 Hz sub-step, a 2.5 s warm-up held at the `t = 0` conditions and float64 arithmetic.
Frames read the table, so the output does not depend on frame order, worker count or cache
state. Tests render the same frame from two scene instances in different orders and compare
the pixels exactly.

## Cloth layers in the rig (`studio/raster_rig.py`)

New part options:

| Option | Purpose |
|---|---|
| `hide_source` | A moving cloth layer's pixels are never used as inpaint sources for what is rebuilt under it, and empty background is never pulled into rebuilt paint. |
| `subtract` | Remove an earlier layer from this one, for example the sleeve that overlaps the shawl. |
| `select` | Keep only light pixels inside the polygon, plus their ink outline, for example headband tails over dark hair. `always` polygons are kept whole. |
| `cut_from` | Lift this layer out of an earlier part, for example the tails out of the head mask. That part's `fill` polygons then rebuild what was underneath (hair) from its own paint. |
| `fill_color` (body) | Fill large hidden regions with a flat under-colour with the neighbouring shading. This is used for the robe under the shawl, where a long inpaint smear read badly. |

## Depth layers (`PaintedLocation`)

`location.layers` assigns plate regions to depth planes:

- `depth < 1` is farther away (sky and town 0.6, far bank 0.82, water 0.93);
- `1.0` is the ground the actors stand on (everything not assigned);
- `depth > 1` is foreground, drawn over the actors and defocused more.

Each farther plane has the nearer planes' regions inpainted, so a move reveals painted
continuation rather than a hole. Within a shot, a plane moves `depth` times the camera move
and zooms by the zoom ratio to the power `depth`. At a cut, all planes realign, so no cut can
reveal more than one shot's move.

## Acting additions (`studio/raster_scene.py`)

| Track | Purpose |
|---|---|
| `look: [[t, target], ...]` | Eye lines from world positions. A target is an actor, a prop, a world point or `"camera"`. The eyes move in a quick 0.12 s saccade. `gaze.x` and `gaze.y` curves still add on top. |
| `weight` | A weight shift onto the leading (+) or back (−) leg. The hips travel, the chest and head counterbalance, and the root stays planted. |
| `hand.<side>: [[t, pose], ...]` | Hand poses from the asset manifest. `deform` poses are bone presets. A pose marked `missing` (no approved drawing) is refused at load time. |
| `face.squint` | Lower lids rise, for example with a smile or a thinking look. |

## Limits

- Bending is planar and rigid per bone. Extreme folds or a shawl blown off the shoulder need drawn substitutions.
- The headband tails show faint ink remnants at very large angles (over 30°) on some frames. The approved art has the tails overlapping the hair with no separate drawing.
- Angle limits stand in for collision, so a piece of cloth can still pass in front of a hand drawn on another layer.
- Parallax layers come from one painting. Inpainted continuation behind trees and tents is plausible only for small moves. A true reverse angle still needs new background art.
- Finger curl is a mesh bend of the open hand. A real grip or a pointing hand needs new drawings, which the manifest marks as `missing`.
