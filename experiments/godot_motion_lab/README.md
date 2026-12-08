# Godot motion lab — experimental v0.7

Isolated prototype; not a replacement for the painted renderer or a finished character rig. No private artwork, voice files or video required. Diagnostic drawings are original simplified artwork.

## Run
Python 3.10+ (standard library for the numerical checks):

```sh
python motion.py --test
python motion.py --out godot/poses.json
python joint_skin.py --out godot/joint_skin.json
godot --headless --path godot -- --smoke
godot --headless --path godot res://joint_skin.tscn -- --skin-smoke
godot --path godot
godot --path godot res://joint_skin.tscn
```
Install numpy, pillow, cairosvg and FFmpeg for `python preview.py` and `python skin_preview.py`. Local Python/SVG evidence is not a native Godot movie. The official Godot 4.5.2 binary was unavailable locally; GitHub Actions provides native runtime verification. Check the latest commit's CI rather than assuming an older pass applies.

## Full-body gait
Four configurable design profiles (0.65/1.20/1.65/2.80 m/s) use the same stride phase for pelvis, waist, chest, neck, head, feet and arms. The torso is a segmented fixed-length chain; dynamic lean and flex, projected opposing hip/shoulder offsets, restrained head counter-pitch, delayed hair/hem motion and connected limb contours supplement continuous root translation. The offsets are a side-view approximation, not 3D axial rotation. Independent foot placement retains grounded walking and deliberate running flight. The diagnostic shoe is flat: heel/toe roll, start/stop and seamless gait transitions, physical terrain and age/build-specific gaits remain pending. No jump arc is applied to walking. Tests cover 2,400 gait samples, including leg/arm/spine lengths, support and stance ankle drift, and 101 finger poses. They do not certify artistic gait quality.

## Weighted joint skin
`joint_skin.py` generates one two-bone elbow strip with normalized blend weights, fixed 110px lengths and a constrained 0–90 degree flex range. It tests all integer angles and rejects inverted triangles (minimum area ratio ~0.189). This is limited proof of topology, not a general collision or volume guarantee; inner-elbow compression is still substantial. Extreme bends require calibrated corrective drawings or local mesh adjustments. Godot `joint_skin.tscn` constructs an actual weighted Polygon2D bound to two Bone2D nodes and tests paths, weights and rigid wrist position at 91 angles. The independent SVG preview shows the same weights; headless smoke does not establish rendered skin pixels. Use actual artist-authored limbs and clothing textures in a subsequent visual acceptance test.

## Hand and turns
Connected finger chains and an anchored thumb with fixed lengths are retained. Handle collision, calibrated thumb opposition, real gripping art and layer-aware contact remain pending. Use independently authored facing drawings, not paper-like horizontal compression.

## Next acceptance and long-term direction
1. Prove painted overlapping limbs, localized weighted skinning and correct grip (reach, contact, transfer, release) on one approved character.
2. Add heel-toe support, acceleration, stopping, walk/run transitions, constrained IK and facing drawings. Demonstrate native capture and compare with the painted renderer; no migration without visual approval.
3. Finish the first complete 35–50s vertical Bible short (The Axe Head That Floated) with validated speech, physical actions, backgrounds, editing and owner approval.
4. Expand compatible character identities, body/age families, wardrobe and environments as episodes require. Keep script, art, rigs, motion and renderer modular; future episodic cartoons and a reusable product are longer-term goals, not claims of current capability.

Keep existing painted engine and Claude's PRs untouched. No private media in Git, paid services or publishing. Code and asset rights are distinct; verify licenses before distributing art or models.

References: https://www.animationmentor.com/blog/tutorial-animating-human-walk-cycle/ ; https://www.animationmentor.com/blog/new-2d-animation-workshop-walk-cycles-character-movement/ ; https://docs.godotengine.org/en/4.5/classes/class_polygon2d.html ; https://docs.godotengine.org/en/4.5/classes/class_bone2d.html

## Extended stance and clothed transfer

See [STANCE_AND_CLOTHING.md](STANCE_AND_CLOTHING.md). The active gait sampler now uses heel/flat/toe support and a reach-constrained pelvis rather than the previous low pelvis. Native smoke includes sole-contact checks. The private six-character raster diagnostic is reproducible from the existing handoff artwork, but is not production skinning or complete character articulation.

## Modular character construction

See [modular/README.md](modular/README.md) for the first independent, original SVG component and compatible-recipe prototype. No extracted reference art; native attachment smoke pending fresh CI, local diagnostic verified. This does not replace artist-grade painted artwork or establish production acceptance.
