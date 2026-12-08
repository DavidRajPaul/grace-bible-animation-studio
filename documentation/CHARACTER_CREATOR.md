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
- **Woodcutter `worry`, `shock` and `joy`.** Drawn expression faces are placed with a least-squares
  similarity fit (`"fit": "similarity"`) at both eyes and the nostril: rotation, uniform scale and shift
  only, so a laugh is never sheared or stretched. The drawn face is clipped one art pixel inside the head's
  own silhouette, so the reference sheet's paper never shows. They carry `own_mouth`: while the character
  is silent, the drawing's own mouth shows. While he speaks, the **base face** is painted instead, with the
  expression carried by the procedural controls in the swap's `speech` entry (joy: `smile` 0.8, `squint`
  0.5; shock: `raise_` 1; worry: `worry` 1). There is only ever one mouth on screen.

Plans use them as tracks:

```json
"hand.r": [[0, "relaxed"], [4.95, "point"], [6.75, "relaxed"]],
"face.expression": [[0, "worry"], [1.55, "shock"], [3.7, null], [10.75, "joy"]]
```

A hand swap switches halfway through the pose blend. An expression switches on the frame it is keyed.
A missing or changed drawing is refused, and so is a drawing in the wrong slot or an expression the
rig does not have.

## Facial quality (v0.6 facial-defect pass)

Four defects were found at native resolution and fixed in the engine, each with a regression test in
`tests/test_face_quality.py` (synthetic art; the real art is private):

| Defect | Cause | Fix |
|---|---|---|
| White outlines round ears, hair and face | White matte left on the cut-out silhouette, and paper trapped between hair strands that a flood fill from outside cannot reach | `cutout.defringe()` peels white or cream paper connected to the outside when darker paint (the ink outline, hair strands) backs it on the inner side, and removes enclosed paper islands near the silhouette that are thin or elongated (gaps between strands). Clean white cloth or pale hair drawn to the silhouette, inked beads and earrings, catch-lights and skin-ringed highlights are kept. **Opt-in per rig** (`"defringe": true`, or `{"protect": [polygons]}` for intentional white details), because it classifies by colour and shape, not provenance; the woodcutter, Elisha and the young villager opt in |
| Brown smudge and light patch over the woodcutter's mouth | The drawn mouth was erased with one flat beard colour, and the light chin patch under the lips was outside the erase polygon | Mouth `"fill": "beard"` rebuilds the erased area from the beard around it (coarse inpaint, never from the backdrop); the erase polygon now covers the chin patch. Used for the woodcutter and Elisha |
| White lines round the eyes and lids | Gaze painted a flat sclera colour over a pupil mask that missed its anti-aliased rim and also moved part of the lash line; lids were flat-coloured ellipses wider than the eye | The pupil is the dark paint inside the drawn pupil ellipse only. Its old place and rim are repainted with the eye's own sclera colour, the moved pupil is clipped to the eyeball, and the outline is re-composited on top. Lids use the face's skin with the eyes inpainted away, limited to the eye and feathered. Far eyes can move less (`"gaze": 0.4`) |
| Elongated, irregular laugh; two mouths when speaking | A 3-point affine fit sheared the joy face; the face region clipped the wide mouth; speech painted visemes on top of the erased drawn mouth | Similarity fit, a larger face region clipped to the head silhouette, and the speech mode described above |

Also fixed: the villager's brows dragged a block of hair with them (brow `clip` outline, tapered into the
hairline), and her head cut left a thin line across the neck (body `under_soft_edge: ["head"]`,
opt-in per part so limbs are not affected).

Inspect any rig with `python -m tools.face_board RIG --pack PACK --derived X4 --scale 2 --out board.png --crops crops.png`.
The board shows neutral, smile, worry, surprise, compassion, half and full blink, gaze left/right/up,
every drawn expression (silent, speaking and blinking), all nine visemes and expression-plus-speech
states, each on a light and a dark half. The crop sheet enlarges eyes and lids, brows and hairline,
mouth corners, jaw or beard, and both cheek edges at native texture resolution. Separation cache version v17.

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
- **Gains and limits**: gains must be finite numbers in (0, 4]. Limits must be finite, ordered and on real `<bone>.{rot,x,y,sx,sy}` channels. For every actor whose rig has limits (clip-driven or hand-keyed), the **final** pose (explicit acting, clips, hand poses and weight shift together) is clamped to the rig's calibrated limits. QC reports the frames where that happens (`pose_limit_frames`).
- **Tracks**: curves in clips and plans need finite values, strictly increasing times inside the clip or scene and a valid ease; hand-pose, look and expression tracks need increasing times inside the scene and a pose name, target, or expression name (or null).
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
- **Fits are point fits.** Overlays use two or three points; expression faces use a similarity fit. They match within a
  few pixels, and the feathered edges hide small mismatches. A real artist pass would redraw seams.
- **Drawn expressions switch on a frame.** Silent drawn face to speaking base face is a substitution cut, as in
  drawn animation; the drawn faces are on slightly different skin tones from the base drawing.
- **Expressions are whole-face drawings.** Only five exist: Elisha's pointing hand and the woodcutter's
  worry, shock and joy, with joy and relief nearly identical in the source. Elisha has no drawn
  expressions wired yet. The concept poster's other expression and hand drawings are illustrative
  and too small to use.
- **World scale of the riverbank plate.** The painted reeds and leaves are drawn large, and the actors are placed small against them, so in wide shots the plants read as giant and foreground leaves hide the villager's feet. Fixing this means separating near and far vegetation and anchoring plant sizes to an adult's height as defined in [WORLD_SCALE.md](WORLD_SCALE.md) and `library/world_scale.json`. Scaling the whole plate is not the fix. Runtime scale checks are not implemented yet.
- **Facing.** Every character faces screen right or the camera, even in exchanges. True facing drawings are still needed for eye lines.
- **Approval.** David has not listened to or watched any of this. Passing tests is not artistic acceptance.
