# Modular character assembly (experimental)

Two original side-view vector characters, assembled from authored local-coordinate shapes, not cropped reference pictures. Both reuse the same corrected motion solver. The 17 visible slots have stable pivots and parent IDs; face, hair, tunic cut, sleeve cut and palette can be swapped within the one adult-side-view family. The limbs and feet share geometry. Recipe validation rejects unknown or incompatible fields. This is a rigid-sprite proof, NOT a painted production rig: joints have visible seams, face art is simpler than Grace references, neck/spine artwork is limited, clothes are short with a separately rotated hem, no long-robe collision, hand grip, expressions, directional views, size retargeting or child rig is implemented. No generated image extraction or new paid dependency.

Run from `experiments/godot_motion_lab`:

```
python modular/test_components.py
python modular/components.py godot/modular_poses.json
 godot --path godot res://modular.tscn
 godot --headless --path godot res://modular.tscn -- --modular-smoke
python modular/preview.py --out /tmp/grace-modular
```

Preview requires CairoSVG and FFmpeg. The supplied MP4 is Python/SVG, not native Godot rendering. Godot scene uses native Bone2D parent chains and separate Sprite2D textures; CI smoke verifies attachment transforms, not raster appearance. The mobile ZIP contains a standalone project.godot and pose file; the repository retains its existing main scene. Native runtime not verified locally.

## Production direction

Keep the existing painted engine as fallback. Author new component art against a common skeleton template, with full concealed overlaps and compatible view/age/build contracts. Use hand-drawn corrective shapes and weighted mesh regions for elbows/knees, separate sleeves and garment panels and actual object-specific grip layers. Store provenance, license, anchors, z-order, bone weights, material, facing, expression and supported action metadata for production assets. No asset is approved simply by matching a pivot. Start with two artist-grade compatible characters and prove real Godot rendered walk, run, stop and grip, then add views and story-required actions. Only then grow the cast. AI-assisted artwork is optional offline asset preparation, never a required per-frame video model. Do not copy third-party code/art without checking license; separate art distribution rights from engine license.

Research: https://helpcentre.toonboom.com/hc/en-ca/articles/57086408296339-About-2D-Animation-workflows-with-Toon-Boom-Harmony ; https://www.toonboom.com/floyd-county-productions-on-animating-hit-monkey ; https://www.toonboom.com/studio-unagi-on-blending-traditional-and-rigged-animation-in-bestiale ; https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html ; https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html ; https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator ; https://github.com/lucimoon/custom-sprite-2d ; https://huggingface.co/Qwen/Qwen-Image-Layered .

## Wardrobe and continuous limbs

See [WARDROBE_STUDY.md](WARDROBE_STUDY.md) for the isolated two-character wardrobe study, fixed-size split panels and continuous rounded limb contours. This is still an SVG-rendered motion study, not native Godot cloth, approved painted artwork or a production character rig.

## Painted modular artwork pilot

See [painted/README.md](painted/README.md) for the independently illustrated side-view sprite assembly and private self-contained mobile playback package. It preserves separate wardrobe panels but is still an experiment with joint and garment seams, not a native weighted skin or finished production character. The source repository intentionally excludes generated private art and pose data.
