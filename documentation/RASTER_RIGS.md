# Painted-art rigs and directed scenes (0.4)

This path animates **approved painted character art** without redrawing it as vector
shapes. It sits beside the vector engine from 0.3. Both share voice recording (`studio/voice.py`),
lip-sync validation, audio mixing and loudness mastering, and they follow the same
[animation standard](ANIMATION_STANDARD.md).

0.6 adds drawing substitutions, garment overlays, rig variants, a skeleton contract and retargeted clips on the same renderer: see [CHARACTER_CREATOR.md](CHARACTER_CREATOR.md).

## Pipeline

```mermaid
flowchart LR
  P[Private asset pack] --> U[Optional 4x upscale<br/>tools/upscale_art.py]
  P --> S[Layer separation<br/>studio/raster_rig.py]
  U --> S
  M[Rig manifest<br/>library/raster_rigs/*.json] --> S
  S --> R[Mesh-skinned rig + face painter]
  J[Shot plan<br/>projects/*/scene.json] --> D[Directed scene<br/>studio/raster_scene.py]
  V[Kokoro + Rhubarb] --> D
  R --> D
  D --> O[1080x1920 MP4 + QC JSON + SRT]
```

## What the rig does

* **Separation from the complete drawing.** Each part (head, arms) is cut from `full.png`,
  either with the pack's separation mask or with a manifest polygon. A pack mask is used only
  if its SHA-256 matches the manifest. What a removed part was hiding (the torso under an arm,
  the collar under a beard) is rebuilt: `fill` polygons are inpainted from neighbouring paint
  and given an ink edge. Thin slivers next to the body are filled automatically. Each part is
  cut a little wider than its soft edge, so no ghost outline stays on the body when the part
  moves.
* **Mesh skinning.** Each part is covered by a triangle grid. Every vertex is weighted to
  bones by distance to bone segments, with optional `pin` and `only` regions and vertical
  `ramps` (for example, the jaw below the mouth line). Drawing rasterizes the deformed
  triangles into a triangle-id buffer, maps each covered pixel back to the texture with
  that triangle's inverse affine, and samples once with `cv2.remap` from a mip level
  that matches the screen scale. Elbows, wrists, necks, the torso and the beard bend
  continuously, without the seams of rigid cut pieces.
* **Face acting painted into the head texture.** This happens before deformation, so the
  face moves with the head and jaw:
  * blinks and partial lids (lid zone, skin fill, lash line);
  * gaze (pupil pixels copied, shifted and clipped to the eyeball);
  * brow worry, raise and stern (brow pixels lifted out, the skin inpainted, then redrawn
    rotated);
  * all nine Rhubarb mouth shapes (lip line, opening, teeth, tongue and lower lip) with
    smile or frown corners and eased transitions.

  The drawing's own mouth is restored when the character is silent and the plan asks for
  it, for example the approved grin at the end.
* **Planted feet.** Acting rotates the hips, chest, neck, head and arms only. The root bone
  never moves, and QC measures this (`max_root_motion_art_px`).
* **Honest refusals.**
  * A missing or changed approved drawing raises an error, with no placeholder.
  * Mirroring approved art is refused, because it swaps the staff hand and the costume
    stripes.
  * Voice comes only from Kokoro, aligned with Rhubarb, with no fallback.

## Directed scene (shot plan)

`projects/axe_head_acceptance/scene.json` is the editable contract required by §3 of the
standard. It contains:

* the location art and its hash, with water, reeds, canopy and grass masks, and optional depth layers (0.5);
* an optional shared `wind` (0.5);
* actors with their rig, ground position, height and voice;
* dialogue IDs and text, with start times fitted to the recorded takes;
* per-actor acting curves for bones, gaze, brows, smile and the drawing's own mouth;
* prop events: attach to a hand socket, throw, float, sunk, rise;
* water effects (splash, rings, foam), sounds and camera shots with depth of field.

The plan is written by hand for this acceptance scene. The Fountain compiler does not
generate painted-art plans yet.

## Commands

```sh
# optional asset preparation (CPU, about 2 min); needs torch and the BSD-3 Real-ESRGAN weights
python tools/upscale_art.py --weights RealESRGAN_x4plus_anime_6B.pth --src PACK/assets --out PACK/x4 \
  --only characters/elisha/full.png characters/woodcutter/full.png props/axe_head.png environments/river_detail.png
# render the acceptance scene (4 cores: about 4 min for 14 s at 1080x1920)
python -m studio.raster_scene projects/axe_head_acceptance/scene.json --pack PACK/assets --derived PACK/x4 \
  --kokoro kokoro-v1.0.onnx --voices voices-v1.0.bin --rhubarb rhubarb --out previews/axe_head_acceptance_1080x1920.mp4
```

The `.qc.json` next to the MP4 records:

* stream and decode checks and loudness;
* per-line audio SHA-256;
* lip-sync plumbing counts per actor;
* the prop's jump at release and its landing error;
* root motion.

## Known limits (not hidden)

* **Resolution.** The approved character art is about 480×700 and the location is
  778×390. The 4× Real-ESRGAN copy is derived art, not native-resolution artwork, so
  backgrounds in medium shots are soft and are blurred deliberately as depth of field.
  Native high-resolution drawings from the illustrator would remove this limit.
* **One drawing per character.** Large arm raises stretch the sleeves. Arms that cross
  another actor read ambiguously. Hands have only a mesh finger curl (0.5). A grip or a
  pointing hand needs drawings, and the asset manifest refuses them until they exist.
  Cloth, hair and headband tails bend on anchored chains
  ([SECONDARY_MOTION.md](SECONDARY_MOTION.md)). There is no turnaround, so characters cannot face left and cannot walk.
  Feet stay planted.
* **Mouth drawings.** The pack's `mouth_*.png` files are 27×4 px strokes and are not used.
  Mouths are drawn procedurally in the characters' line and colour style. An illustrator's
  mouth chart would be better.
* **Inpainting.** Inpainting under the arms and beard is plain (OpenCV Telea) and can show
  soft patches when a part moves far.
* **Approval.** No one has listened to the audio or approved the visuals. The numbers in
  QC show the pipeline is wired correctly, not that the film is good.

## Godot 4 as an optional backend (evaluation, no migration proposed)

Godot 4 provides what a cutout pipeline needs:

* `Skeleton2D` and `Bone2D`, with `Polygon2D` meshes skinned by painted bone weights;
* `AnimationPlayer` and `AnimationTree` for keyed and blended acting;
* `Camera2D`, `PointLight2D` with normal maps, shaders and `GPUParticles2D` for water;
* Movie Maker mode (`--write-movie out.avi` or a PNG sequence), which renders at a fixed
  frame rate regardless of real time, so offline output is deterministic.

Sources:
[2D skeletons](https://docs.godotengine.org/en/4.5/tutorials/animation/2d_skeletons.html),
[cutout animation](https://docs.godotengine.org/en/4.5/tutorials/animation/cutout_animation.html),
[creating movies](https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html).

What it would and would not change here:

* The mesh skinning in `studio/meshwarp.py` is the same technique as `Polygon2D` skinning,
  so rig quality would not improve by itself. The limits above come from the art (one
  pose, low resolution), not from the renderer.
* Godot would give real-time preview and editing of weights and keys in an editor, GPU
  speed, lighting with normal maps (if normal maps were painted), and particle water.
  The first two help artists most.
* Costs:
  * a second runtime;
  * GDScript or C# glue to import our manifests and shot plans;
  * Movie Maker needs a real rendering driver (`--headless` uses a dummy renderer), so CI
    and cloud renders would need a virtual display with software Vulkan or OpenGL.

Recommendation: keep the Python engine as the reference renderer. Build a small
exporter that writes our rig manifest and shot plan to a Godot scene (`Polygon2D` and
`Skeleton2D` with the same weights, plus `AnimationPlayer` tracks from the acting curves).
Then render the same 14 s plan in both backends and compare frame quality, render time
and determinism, frame by frame, before any migration decision. That comparison has
**not** been run yet.
