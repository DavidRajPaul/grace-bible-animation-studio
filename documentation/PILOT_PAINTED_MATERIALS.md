# Pilot-first painted textile materials (experimental)

The first film is the Axe Head That Floated (2 Kings 6:1–7). Prefer existing approved artwork and calibrated meshes, not another full procedural cast redesign.

`studio.painted_material.bake_textile` neutralizes the sample's color and modulates existing paint inside an explicit grayscale mask. Alpha and unmasked pixels remain unchanged. Tile coordinates are local to the drawing and baked before deformation. This is not a lighting system.

An opt-in `textiles` list in a raster rig can specify layer (including explicit substitution layer names), texture and mask objects with pack-relative path and SHA256, strength (0–0.3), tile_px (original drawing pixels). Mask is the original drawing's full extent, with white specifying cloth, black protecting skin, eyes, hair, ink and trim. Use separately calibrated masks for different layers or swaps. Never replace the approved source or commit private artwork. The mask and texture are checked even on warm caches; baking occurs after the untextured separation cache and before texture pyramids and mesh rendering.

Private six-second visual proof uses the recovered original character sheet and an uploaded CC0 fabric sample from Heathal's OpenGameArt Texture pack seamless. A standalone cutout proof, not the production rig, demonstrates the material in context. It uses subtle raster sway, a static mirrored Elisha stance for composition (not a turn), and a painted river plate from the sheet. No recorded voices, locomotion, grasp, native Godot or final episode acceptance. The original complete voiced asset pack and voice models were not recovered. All private evidence and source image stay in the asset vault/Library.

Next: recover or rebuild calibrated approved rigs, record and align dialogue, then build and inspect each required shot of the 35–50 second story. Do not publish without owner approval.
