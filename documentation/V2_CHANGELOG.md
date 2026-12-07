# V2 — fixed-stage dialogue and environment motion

## Implemented and tested locally
- World coordinates and fixed foot anchors with fixed drawing order; speaker selection only changes the mouth cue, not staging.
- Camera changes come from the JSON storyboard, and the entire composed scene is framed together.
- Actor-specific head and arm keyframes, eased interpolation, independent blinks, and a woodcutter concerned expression reconstructed from approved artwork.
- Water texture displacement restricted by shoreline/color masks, reed-tip sway and canopy movement.
- Contact shadows and planted feet; no standing on the water.
- Visual-only export with captions and procedural river/bird ambience. Existing eSpeak cue timing is retained solely as an animation reference; the rejected voice is not in this export.
- Separate `record_voices.py` integration for Kokoro ONNX + Rhubarb and `retime_v2.py` which retimes scene/acting tracks to recorded takes. Recorded WAV/cue SHA-256 and exact transcript checks prevent accidental use of stale cues or fallback audio. This integration was syntax checked, not executed against real models.

## Run
From the project root, in an environment with Python, Pillow, NumPy, SciPy, OpenCV and FFmpeg:

```sh
python rendering/render_v2.py --mode visual
```

For natural recorded dialogue, install `kokoro-onnx` and compatible Kokoro model/voice files plus the Rhubarb executable. Keep everything isolated from the existing production renderer.

```sh
python rendering/record_voices.py --model /path/kokoro-v1.0.onnx --voices /path/voices-v1.0.bin --rhubarb /path/rhubarb
python rendering/retime_v2.py
python rendering/render_v2.py --mode release
```

The mode called `release` only gates on audio and alignment provenance; it does not certify artistic quality. Listen to the exported speech and review the final composite before considering it for publishing. No publishing code is included.

## Limitations
The visual is still limited cutout animation, not a fully articulated television-quality character performance. A fully independent hand/leg rig, expressive drawn pose changes, foreground occlusion, full episode effects/props and the nine-shot finished episode remain incomplete. The 540x960 render is a diagnostic clip, not a 1080x1920 release master. The natural audio path remains unverified due to local DNS/network failure and missing models. No remote deployment, paid resource, or GitHub branch was changed.

## Research
- Toon Boom traditional animation workflow: https://learn.toonboom.com/modules/animation-workflow/topic/traditional-animation-workflow
- Toon Boom principles: https://helpcentre.toonboom.com/hc/en-ca/articles/57087608774931-About-the-12-Principles-of-Animation
- Toon Boom multiplane: https://learn.toonboom.com/modules/staging1/topic/about-multiplane1
- Toon Boom layout and posing: https://learn.toonboom.com/modules/layout-cleanup/topic/what-is-layout-posing
