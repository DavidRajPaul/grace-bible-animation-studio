# Grace Animation Studio

An open-source, script-driven 2D animation production system for expressive, family-friendly cartoon films. The long-term goal is to transform a structured story into a complete animated film using reusable artwork, rigs, performances, cameras, voice and sound. Bible storytelling is the first application, not an architectural constraint.

**Status: experimental (0.6.0).** A generic engine (`studio/`) compiles a screenplay into multi-scene films. It has hierarchical rigs, IK-planted feet, acting clips, real Kokoro voices with Rhubarb lip sync, layered animated environments, props, automatic cameras and native-HD export. Since 0.4 the approved painted Elisha and woodcutter art is animated with mesh-skinned raster rigs, painted-in face acting and a directed 1080×1920 acceptance scene with Kokoro voices and Rhubarb lip sync ([painted-art rigs](documentation/RASTER_RIGS.md)). 0.5 added deterministic wind-driven cloth and hair, and 0.6 adds a first character creator: drawn hand and face substitutions, garment shapes taken from other drawings, rig variants and clips retargeted through a shared skeleton contract ([character creator](documentation/CHARACTER_CREATOR.md)). Nothing has had human listening or visual approval yet. It is not yet a production-ready studio. See [current capabilities](documentation/STATUS.md), [architecture](documentation/ARCHITECTURE.md), [review findings](documentation/AUDIT.md) and [changelog](CHANGELOG.md).

## Painted artwork assembly (experimental)

The [painted asset catalog](documentation/PAINTED_CATALOG.md) resolves a structured cast request into compatible artwork choices and produces a deterministic RGBA drawing plus provenance. Same-geometry palette studies may derive a review-required rig candidate. The private artwork pack is not in Git; complete new anatomy, hand drawings, and facing poses still need calibration.

The [v0.6 maintainer handoff](documentation/V06_HANDOFF.md) records session recovery, the private asset inventory and acceptance milestones. The checksum index is `library/private_art_index.json`. The four female concepts and their silent 10-second motion study are diagnostic artwork, not calibrated rigs.

## Character and environment scale

The [world-scale standard](documentation/WORLD_SCALE.md) and `library/world_scale.json` define consistent metric heights, age-appropriate child designs, body-build variation, environment dimensions and story overrides. This is a required art contract; renderer integration remains pending.

## Animation production standard

See [Modular artwork and secondary motion](documentation/ASSET_LIBRARY.md) for the incremental asset-library design. The v0.5 shared wind and secondary motion are implemented; the v0.6 catalog and new character artwork are under review.

All contributors follow the [shared visual, acting, sound and acceptance rules](documentation/ANIMATION_STANDARD.md). The current Python backend remains supported; Godot 4 is an optional future rendering backend, not a dependency. A production candidate must use approved art, natural recorded voices, verified rig capabilities, cinematic framing and human visual/audio approval. Engine fixtures and animatics are not films.

The camera compiler now uses actor-size envelopes and sampled walk boundaries rather than one reference height; unresolved screenplay warnings block voiced rendering via the render-level guard in PR #3. These changes require independent visual validation.

## Pipeline

```mermaid
flowchart LR
  A[Script] --> B[Structured scene and acting plan]
  B --> C[Voice recording and alignment]
  C --> D[Timeline and key poses]
  D --> E[Character and environment compositor]
  E --> F[Audio mix and video render]
  F --> G[Technical checks and human review]
```

Scripts are written in a [Fountain](https://fountain.io) subset. Action lines use a controlled, extensible verb vocabulary (`library/verbs.json`). The compiler writes inspectable scene plans (`build/<project>/plans.json`) before anything is drawn.

## Quick start (studio engine)

Requires Python 3.11+, FFmpeg/FFprobe and DejaVu fonts. For dialogue it also needs the Kokoro v1.0 model files (`kokoro-v1.0.onnx`, `voices-v1.0.bin`, from the [kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases)) and the [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync/releases) executable. All of these are free and open source, and no API key or subscription is needed.

```sh
pip install -r requirements-voice.txt          # includes requirements.txt
python -m unittest discover -s tests -v
# compile the demo script and inspect the plans (records and caches voices)
python -m studio compile projects/riverside_demo/project.json --voice-dir /path/to/kokoro --rhubarb /path/to/rhubarb
# render a native 1080x1920 film with a QC report next to it
python -m studio render projects/riverside_demo/project.json --voice-dir /path/to/kokoro --rhubarb /path/to/rhubarb --out previews/demo.mp4
# the same script in landscape, or a few stills for review
python -m studio render projects/riverside_demo/project.json ... --resolution 1920x1080 --out previews/demo_16x9.mp4
python -m studio render projects/riverside_demo/project.json ... --frames 2,10,30 --out previews/still.mp4
```

`--animatic` renders a silent timing preview without voice models. It is watermarked and is never a finished film.

## Painted-art rigs (approved characters)

The approved art stays in a private asset pack outside Git. Rig manifests in `library/raster_rigs/` hold only coordinates and SHA-256 hashes, and refuse to rig a drawing that does not match. See [documentation/RASTER_RIGS.md](documentation/RASTER_RIGS.md) for the commands, the optional 4× upscale step and known limits.

Secondary motion (0.5) adds a shared scene wind, anchored cloth and hair chains, depth planes for parallax, eye-line targets, weight shifts and manifest hand poses. It is deterministic. See [documentation/SECONDARY_MOTION.md](documentation/SECONDARY_MOTION.md) and the minimal asset manifest in `library/asset_manifest.json`.

```sh
python -m studio.raster_scene projects/axe_head_secondary/scene.json --pack PACK/assets --derived PACK/x4 \
  --kokoro kokoro-v1.0.onnx --voices voices-v1.0.bin --rhubarb rhubarb --out previews/axe_head_secondary_1080x1920.mp4
python -m studio.raster_scene projects/axe_head_acceptance/scene.json --pack PACK/assets --derived PACK/x4 \
  --kokoro kokoro-v1.0.onnx --voices voices-v1.0.bin --rhubarb rhubarb --out previews/axe_head_acceptance_1080x1920.mp4
```

### Character creator (0.6)

New characters are cut from concept sheets (`tools/extract_concept_character.py`), calibrated with `python -m tools.rig_preview`, and varied with `extends` rigs, garment overlays, baked facial features and drawn substitutions. Painted clips in `library/painted_clips/` are retargeted to any rig that meets `library/skeletons/painted_biped_v1.json`. See [documentation/CHARACTER_CREATOR.md](documentation/CHARACTER_CREATOR.md).

```sh
python -m studio.raster_scene projects/v06_character_showcase/scene.json --pack PACK/assets --derived PACK/x4 \
  --kokoro kokoro-v1.0.onnx --voices voices-v1.0.bin --rhubarb rhubarb --out previews/v06_showcase_1920x1080.mp4
```

Facial quality: `python -m tools.face_board RIG --pack PACK --derived X4 --scale 2 --out board.png --crops crops.png` renders every facial state and enlarged crops at native resolution (see documentation/CHARACTER_CREATOR.md, "Facial quality").

## Legacy pilot renderer (v0.2)

Requires Python 3.11+ (local audit used 3.13), FFmpeg/FFprobe and DejaVu Sans fonts. Linux is the verified environment. The visual renderer also needs the separately supplied pilot asset pack extracted at `assets/`. No API keys or publishing credentials are needed.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python rendering/render_v2.py --mode visual --frames-only
python rendering/render_v2.py --mode visual
```

The visual diagnostic has ambience and captions, but deliberately omits the rejected synthetic speech. It is a native 540×960 preview, not a release master. `--scene`, `--lines` and `--output` accept project-relative paths. Other environments and rigs are not supported by the current compositor. `scratch` mode is a deprecated engineering-only eSpeak diagnostic; never distribute it as a finished film.

### Recorded dialogue

Install `requirements-voice.txt`, obtain compatible Kokoro ONNX model and voice files under their respective licenses, and install Rhubarb Lip Sync. No automatic paid service or robotic fallback is permitted.

```sh
pip install -r requirements-voice.txt
python rendering/record_voices.py --model /path/model.onnx --voices /path/voices.bin --rhubarb /path/rhubarb
# Listen to every WAV before proceeding.
python rendering/retime_v2.py
python rendering/render_v2.py --mode release
```

`release` is a historical CLI name for the recorded-voice diagnostic, not a publication approval. It checks cue ranges, transcript, WAV hash and timeline, but cannot judge a performance. The Kokoro/Rhubarb path is not verified against real models locally. It still outputs 540×960. The legacy V1 scripts are retained for provenance, not recommended for production.

## Visual acceptance diagnostic

With the privately supplied asset pack extracted under `assets/`, run `python tools/visual_proof.py --root . --out previews/painted_proof.mp4`. This separate 8-second, 540×960 visual study tests an object insert, splash, reaction shot and stable two-shot using the approved painted artwork. It contains ambience only, is clearly marked diagnostic, and is not a render from the generic engine. It does not certify full-body rigging, voice, or native-HD release quality.

## Project structure

| Directory | Purpose |
|---|---|
| `assets/` | Separately licensed reference art, character layers, environments, props, voice takes |
| `studio/` | Generic engine: rig, motion, performance, environment, props, compiler, voice, audio, render |
| `library/` | Reusable characters, clips, locations, props and the verb lexicon (original MIT test content); `raster_rigs/` holds coordinate-only rig manifests for private approved art |
| `projects/` | Project manifests, scripts and shot plans (`riverside_demo` engine demo, `axe_head_acceptance` and `axe_head_secondary` approved-art scenes) |
| `rigs/` | v0.2 pilot actor masks and joint coordinates |
| `episodes/` | Scene definitions, dialogue, voice profiles; pilot fixture only |
| `rendering/` | Asset preparation, validation, timing, voice and raster compositor |
| `tests/` | Automated regression tests |
| `tools/` | Optional asset preparation (`upscale_art.py`) |
| `validation/` | Measured results and diagnostic logs (local package) |
| `documentation/` | Architecture, audit, capability and contributor notes |
| `previews/` | Locally generated diagnostics (not tracked) |

## Development priorities

1. Owner review of the 0.5 acceptance scene (secondary motion, eye lines, coverage), including listening to the Kokoro voices and a frame-accurate lip-sync review.
2. Drawn substitutions where deformation is not enough: grip and pointing hands, a turned head, and walking or crouching poses.
3. Once the acceptance scene passes, complete the full first episode rather than more technical demonstrations.
4. Faster rendering (layer caching, GPU or Skia), thumbnails, and release approval workflow.

## Contributing (humans and AI agents)

Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Use focused branches and PRs; run tests; supply actual rendered evidence for visual changes. Keep the general README and capability matrix accurate, and record changes in the changelog. Do not replace approved art or deploy/publish anything without approval. No dependency on the Grace In A Minute production workflows.

## License and assets

Project code is offered under the MIT license in [LICENSE](LICENSE). User-supplied reference illustrations, derived art, voice/media files, logos and model weights are excluded from that grant until their rights are verified. See [asset policy](assets/README.md). Content in `library/` and `projects/riverside_demo/` is original work released under MIT. Third-party software keeps its own licenses: Kokoro code and weights (Apache-2.0), Rhubarb Lip Sync (MIT, with bundled PocketSphinx under BSD), FFmpeg (LGPL/GPL depending on the build), and Pillow, NumPy, SciPy and OpenCV (permissive). The private working asset package is not automatically cleared for public redistribution.

## Experimental Godot motion laboratory

See [Godot motion lab](experiments/godot_motion_lab/README.md) for the isolated v0.7 anatomical motion experiment: deterministic continuous-root gait profiles and connected finger chains, with a native Godot Bone2D playback adapter and smoke workflow. The existing painted renderer remains unchanged. The initial native Godot hierarchy smoke passed. The follow-up adds linked pelvis, spine, chest, neck, head and arm motion, plus a constrained weighted joint experiment. Local diagnostic and numerical tests do not establish native rendered skin quality; check the latest CI. Artist-grade skinning and grip/contact remain pending.

### Connected garment experiment (v0.7C, unaccepted)
An opt-in side-view row-mesh and premultiplied texture warp replaces the split tunic panels in a diagnostic painted adapter. See [connected garment study](experiments/godot_motion_lab/modular/painted/CONNECTED_GARMENT.md). This is not the production renderer; artwork review and joint continuity remain outstanding.

### Recovered painted-art follow-up (unaccepted)
The experimental v0.7C/D lab can render the recovered private adult woodcutter with continuous fabric and explicit axe-contact ownership, and export a private native Polygon2D mobile preview. See [reproduction and remaining blockers](experiments/godot_motion_lab/modular/painted/CONNECTED_GARMENT.md). No native painted quality or production approval is claimed.

### Adaptive joint and drape study (experimental)
The isolated lab adds angle-dependent joint rounding and a tilted connected garment surface. See [reproduction and limits](experiments/godot_motion_lab/modular/painted/CONNECTED_GARMENT.md). This is a private-art diagnostic, not an accepted animation engine milestone.
