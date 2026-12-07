# Painted asset catalog — next step after v0.5

## What is implemented

`studio/painted_catalog.py` loads a versioned, private JSON catalog of actual RGBA artwork and independently checks every image's SHA-256. A family defines a canvas size, view and ordered slots. An item identifies the family, view, slot, file and provenance. A recipe selects exactly one compatible item for each slot. The compositor produces a deterministic RGBA drawing and a provenance record. Environment, prop, texture, effect, audio, pose and motion resources can be indexed and resolved with the same file integrity check.

This is complementary to the existing `library/asset_manifest.json` and `studio/assets.py`, which remain authoritative for rig capabilities, hand poses, materials and secondary motion. The painted catalog stores concrete artwork choices, not a competing runtime animation engine.

The private pilot catalog contains 4 original character families, 31 image entries, 6 assembled drawings (4 originals and 2 palette studies), 2 painted river plates and a separate axe head. The original drawings reconstruct exactly on visible pixels. Its layers are **disjoint palette-region extractions**, not artist-authored interchangeable limb meshes. Workers are whole-drawing entries. Color variants are prototype art, not approved new characters. The private art stays outside Git.

## Usage

From the repository root, after extracting the separately supplied private catalog:

```sh
python -m studio.painted_catalog /path/to/catalog/catalog.json --choices woodcutter_3q
python -m studio.painted_catalog /path/to/catalog/catalog.json --recipe /path/to/catalog/woodcutter_palette_study.json --out build/art/woodcutter_study.png
python -m studio.painted_catalog /path/to/catalog/catalog.json --resource riverbank_plate
```

To prepare a same-geometry rig candidate from a palette-only recipe:

```sh
python -m studio.painted_catalog /path/to/catalog/catalog.json \
  --recipe /path/to/catalog/woodcutter_palette_study.json \
  --base-rig library/raster_rigs/woodcutter.json \
  --pack /path/to/private/assets \
  --rig-out build/woodcutter_study_rig.json
```

A structured cast request can also use `--request /path/to/catalog/cast_request.json --out build/art/worker_study.png` to resolve default parts plus explicit compatible overrides. This is the interface for eventual script compiler integration, not an automatic free-prose parser.

The helper verifies the original source hash, canvas, exact alpha silhouette, source-aligned item metadata and calibrated mask hashes. It writes a new private source drawing and a copy of the calibrated rig with an updated source hash and review-required marker. It preserves the existing rig ID (for capability/hand/material lookups); a scene may refer to the generated manifest as a separate actor instance. It does **not** automatically approve the art or infer new pivots. Internal landmarks, texture seams, silhouettes, motion and face painting still require visual review; matching alpha alone is not proof. Never use a palette-study candidate as a replacement for an established character without approval.

The locally verified evidence is the catalog assembly itself and nine new unit tests. The rig-candidate helper was tested with synthetic calibrated geometry. Claude independently rendered the palette candidate through v0.5 (14 s, native 1080×1920, reported full decode and −16.1 LUFS). The engine path is verified by that review, but the study art has an unrecolored tail, colored hair streaks and edge speckles; it is not approved. Before rendering at comparable quality, regenerate a derived texture for the generated source with tools/upscale_art.py --only, including all required derived files in one run because the manifest is rewritten. Keep the original approved pack read-only where possible; the current candidate helper writes into the private pack, so use a working copy. No new final cartoon was rendered in this PR. An eight-second silent artwork showcase is private, and is not animation-quality evidence.

## Next artist-authored asset packs

Grow the library in coherent families and views, with actual drawings, overlapping seams, pivots, attachment sockets and deformation weights. Do not substitute a color region for a rigged garment. Prioritize:
1. Proper hand substitutions (relaxed, open, point, grip), left/right facing drawings, mouth/expression sheets and leg/foot poses for the current cast.
2. Independent hair locks, beard tips, robes, sleeves, footwear and headband variants, with material-specific motion profiles.
3. Compatible adult, child and female body/head families; independently drawn eyes, eyebrows, noses, mouths and hair with consistent linework. Keep established character recipes locked.
4. Reusable standalone tree species, bushes, flowers, rocks, houses, terrain, river/water planes, mountains and sky; use depth layers, rooted wind deformation and masks. Add prop drawings and grip/socket metadata when needed.
5. Compile script cast and location requirements to a deterministic recipe selection. Missing compatible art is an explicit error/review task, not permission to generate a random low-quality character. Integrate the actual approved recipe into the raster engine, then demonstrate a full scene.

The goal is a practical reusable library, not a universal face generator, editor or complex database. Preserve the existing Python mesh renderer and voice/alignment pipeline. Prioritize finishing the first full cartoon before bulk-producing assets. Review PRs and actual videos independently. No production publishing without David's approval.
