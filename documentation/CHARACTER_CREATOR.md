# Character creator: substitutions, garments, variants and reusable clips (0.6)

This is the first working slice of the v0.6 "dynamic asset library and character creator".
It builds new characters from **actual illustrated drawings** and keeps them animatable with
the existing Python mesh renderer. It does not generate characters procedurally, and it does not
recolour one garment and call it a new one.

What exists now:

| Piece | What it does | Where |
|---|---|---|
| Concept cut-out | Lifts one character off a flat-paper concept sheet into a private, hashed `full.png` | `tools/extract_concept_character.py`, `studio/cutout.py` |
| Rig calibration sheet | Rest pose with pivots and sockets, the rebuilt body layer and test poses, side by side | `tools/rig_preview.py` |
| Drawing substitutions (`swaps`) | A drawn hand or face replaces part of a layer, on the same mesh | `studio/raster_rig.py` |
| Garment overlays (`overlay` parts) | A garment drawn on another character is placed on this one as its own layer and chain | `studio/raster_rig.py` |
| Rig variants (`extends`) | Costume and face variants reuse the base rig's drawing, bones and calibration | `studio/raster_rig.py` |
| Baked features (`features`) | Another eye, brow or nose drawing of the same family becomes part of the identity | `studio/raster_rig.py` |
| Skeleton contract | Shared bone names, parents and capabilities for painted standing characters | `library/skeletons/painted_biped_v1.json` |
| Painted clips | Additive acting clips in contract bone names, retargeted per rig with gains and limits | `library/painted_clips/`, `studio/painted_clips.py` |

## The new character: young villager

The first female rig is built from the **young villager** on the v0.6 concept sheet
(`concepts/female_character_sheet.png`, SHA-256 `c7409e1e…`). This is concept art, and David has not
approved it as production art yet.

```sh
python tools/extract_concept_character.py PACK/../concepts/female_character_sheet.png \
  --sha256 c7409e1ed001a545d6139d6cff3f8a4863c89a652c6fb9bef4cf544cb0e8230d \
  --box 20 0 380 941 --floor 900 --open-below 836 --margin 48 \
  --out PACK/characters/young_villager/full.png
# the village mother and mature woman are cut the same way (no margin), as garment and feature sources
python tools/extract_concept_character.py ... --box 385 0 795 941 --floor 900 --open-below 829 --out PACK/characters/village_mother/full.png
python tools/extract_concept_character.py ... --box 810 0 1230 941 --floor 900 --open-below 874 --out PACK/characters/mature_woman/full.png
```

The background is removed by a flood fill from the crop border, so the ink outline protects light
costume paint, such as the cream dress. Between the feet, enclosed paper and the soft ground shadow
are removed below `--open-below`. The 48 px margin leaves room for garments wider than the drawing.

`library/raster_rigs/young_villager.json` (434×982 px, 4× derived texture) has:

- the contract bones: root, hips, chest, neck, head and jaw, with both arms split at shoulder, elbow and wrist;
- a head layer with painted face acting: blink, gaze, brows, the nine Rhubarb mouths and a jaw ramp;
- the **veil drape** (`linen_veil`) and the **braid** (`hair_braid`), each as a separate layer on an
  anchored two-bone chain driven by the shared wind;
- `palm_r` and `palm_l` sockets;
- a `retarget` block of calibrated limits. The screen-left arm is kept to small moves, because
  the veil is drawn behind it and is not rebuilt there.

## Garment shape substitution (not a recolour)

`young_villager_shawl.json` **extends** the base rig. It adds the fringed blue over-shawl drawn on
the *village mother* concept. Two pieces are cut from her drawing:

- a **shoulder cape** over the left upper arm, skinned to the chest and the left shoulder, with a wool
  chain for the fringe;
- a **long panel** behind the right arm, on a two-bone wool chain from the chest.

Both pieces are fitted with three points: the collar, the sash knot and the left shoulder. The
silhouette changes, and so do the layer order and the secondary motion. The villager's own drawing
and calibration are unchanged.

```json
{"id": "young_villager_shawl", "extends": "young_villager.json",
 "parts": [{"name": "shawl_panel", "z": 1.5, "overlay": {"source": {"path": "...mother/full.png", "sha256": "..."},
            "polygons": [[...]], "src_points": [[248,205],[250,345],[90,215]], "dst_points": [[248,260],[254,400],[96,270]]},
            "skin": [...]}],
 "chains": [{"name": "shawl_panel", "bones": ["panel_1","panel_2"], "material": "wool_heavy", ...}]}
```

## Facial variation

`young_villager_almond.json` bakes the **almond eyes, straighter brows and nose** of the *mature
woman* concept into the villager's head. The features are fitted at both eye centres and the nose
tip, inside a feathered region. Blinks, lids (coloured from the skin around each eye), gaze and
brow acting are then painted from the new drawing. Because this changes the face, it is a
different actor. A plan cannot switch it mid-shot, so the character's identity stays fixed within a scene.

## Drawing substitutions for the approved cast

Substitutions come from the **approved reference sheet** (`reference_sheet.png`, the same art set):

- **Elisha `point_up_r`.** The pointing "emphasis" hand is placed at his wrist along the forearm. In
  the rest pose it points toward the water. With the forearm raised, it points up. The asset manifest
  hand pose `point` (kind `art`) selects it, and the open hand drawn under it is erased.
- **Woodcutter `worry`, `shock` and `joy`.** Drawn expression faces are fitted at both eyes and the mouth,
  inside a feathered face region below the headband. They carry `own_mouth`: while the character is
  silent, the drawing's own mouth shows. While he speaks, the procedural visemes are used, so his lips
  stay matched to the cues.

Plans use them as tracks:

```json
"hand.r": [[0, "relaxed"], [4.95, "point"], [6.75, "relaxed"]],
"face.expression": [[0, "worry"], [1.55, "shock"], [3.7, null], [10.75, "joy"]]
```

A hand swap switches halfway through the pose blend. An expression switches on the frame it is keyed.
A missing or changed drawing is refused, and so is a drawing in the wrong slot or an expression the
rig does not have.

## Skeleton contract and retargeted clips

`painted_biped_v1` fixes the bone names, parents and sign convention. `_r` is the arm on the screen-right
side of the drawing, and positive `rot` turns a bone clockwise on screen. The contract groups bones into
capabilities: `torso`, `head`, `arm_r`, `arm_l` and `legs`. A clip lists what it `needs`, so the
same clip can play on any rig that has those capabilities:

```json
"clips": [{"clip": "offer_open_palm_r", "at": 1.2}, {"clip": "nod_small", "at": 6.9, "gain": 0.8}]
```

Clips are additive and relative to each drawing's rest pose. Each rig scales them with
`retarget.gain` and clamps them to `retarget.limits`. Hand-pose keys in a clip are applied only
where the character lists that pose, and a pose marked `missing` still raises. Six clips ship:
`offer_open_palm_r`, `talk_beat_r`, `listen_tilt`, `nod_small`, `hand_in_r` and `walk_cycle`.
**No current rig has legs**, so `walk_cycle` is refused on every one of them. This is deliberate: feet
stay planted and nothing fakes a walk.

## What is checked (review hardening)

- **Before any cached layers are used**, every drawing a rig depends on is checked: the base drawing, separation masks, garment overlays and substitutions must all be present and match their hashes. For each one, the texture actually chosen (the original or a provenance-checked derived copy) goes into the cache key. A warm cache cannot hide missing or changed art, and a different upscale makes new layers. A derived copy must be an exact, uniform integer scale of its original.
- **Asset paths** must be relative and must stay inside the pack.
- **Point fits** are refused when the points coincide or are collinear, or when the fit collapses or explodes the drawing.
- **Several `features` on one part** are refused. Each is fitted to the base drawing alone, so they would overwrite one another.
- **`extends`** refuses unknown fields, a `replace` of a part that does not exist or is replaced twice, and added parts whose names already exist.
- **Clip hand poses** that a character does not list are refused, unless the clip declares that hand `optional`. `offer_open_palm_r` declares its open palm optional, because only Elisha has that drawing.
- **Gains and limits**: gains must be finite numbers in (0, 4]. Limits must be finite, ordered and on real `<bone>.{rot,x,y,sx,sy}` channels. For actors that use clips, the **final** pose (explicit acting, clips, hand poses and weight shift together) is clamped to the rig's calibrated limits. QC reports the frames where that happens (`pose_limit_frames`).
- `tests/test_repo_hygiene.py` fails CI if any image, audio, video, model weight or private-pack path is tracked in Git.

## Calibrating a new rig

1. Cut the drawing (`extract_concept_character.py`), then upscale it together with everything else in
   the derived folder. `upscale_art.py` rewrites its manifest, so pass every `--only` file in one run.
2. Write pivots, part polygons, `fill` and `fill_color` (what is under an arm), face eyes, brows and
   mouth, and chains.
3. Run `python -m tools.rig_preview RIG --pack PACK --derived X4 --pose "name:bone.rot=..,hand.r=..,face=.."`
   and look at the rest pose, the rebuilt body and each pose. Tighten the polygons, and set
   `retarget.limits` to the range that still looks drawn.
4. Add the character to `library/asset_manifest.json` with its families, costume layers, sockets, hand poses
   and expressions. `check_rig` verifies every promised part, chain, socket and drawing.

## Known limits

- **Concept art, not approved art.** The villager, the shawl and the almond features come from
  ChatGPT's concept sheet. The face resolution is about 80 px across before the 4× upscale.
- **One view.** All characters face three-quarter right or the camera. There is no turnaround,
  reverse angle or mirrored facing variant yet.
- **No legs, no walk.** Long dresses hide the legs, and the drawings have no separate thighs or shins.
  Walking needs new art.
- **What a moved arm reveals is painted plainly.** Under the villager's arms it is a flat
  under-dress colour. Her screen-left arm is limited because the veil behind it is not rebuilt.
- **Fits are affine.** Overlays and faces are placed with two or three points. They match within a
  few pixels, and the feathered edges hide small mismatches. A real artist pass would redraw seams.
- **Expressions are whole-face drawings.** Only five exist: Elisha's pointing hand and the woodcutter's
  worry, shock and joy, with joy and relief nearly identical in the source. Elisha has no drawn
  expressions wired yet. The concept poster's other expression and hand drawings are illustrative
  and too small to use.
- **World scale of the riverbank plate.** The painted reeds and leaves are drawn large, and the actors are placed small against them, so in wide shots the plants read as giant and foreground leaves hide the villager's feet. Fixing this means separating near and far vegetation and anchoring plant sizes to an adult's height as defined in [WORLD_SCALE.md](WORLD_SCALE.md) and `library/world_scale.json`. Scaling the whole plate is not the fix. Runtime scale checks are not implemented yet.
- **Facing.** Every character faces screen right or the camera, even in exchanges. True facing drawings are still needed for eye lines.
- **Approval.** David has not listened to or watched any of this. Passing tests is not artistic acceptance.
