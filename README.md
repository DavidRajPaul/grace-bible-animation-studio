# Grace Animation Studio

An open-source, script-driven 2D animation production system for expressive, family-friendly cartoon films. The long-term goal is to transform a structured story into a complete animated film using reusable artwork, rigs, performances, cameras, voice and sound. Bible storytelling is the first application, not an architectural constraint.

**Status: experimental (0.2.1).** A limited-animation pilot dialogue scene is playable. This is not yet a general text-to-cartoon generator or a production-ready studio. See [current capabilities](documentation/STATUS.md), [review findings](documentation/AUDIT.md), and [changelog](CHANGELOG.md).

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

Today the structured scene is authored manually; automatic script breakdown, clip scheduling and full-body animation are planned. The current compositor is tied to pilot art and masks. It must be generalized before claiming arbitrary scene support.

## Quick start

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

## Project structure

| Directory | Purpose |
|---|---|
| `assets/` | Separately licensed reference art, character layers, environments, props, voice takes |
| `rigs/` | Actor masks, joint coordinates and rig definitions |
| `episodes/` | Scene definitions, dialogue, voice profiles; pilot fixture only |
| `rendering/` | Asset preparation, validation, timing, voice and raster compositor |
| `tests/` | Automated regression tests |
| `validation/` | Measured results and diagnostic logs (local package) |
| `documentation/` | Architecture, audit, capability and contributor notes |
| `previews/` | Locally generated diagnostics (not tracked) |

## Development priorities

1. General scene/actor asset manifests, reusable hierarchical skeletal and facial rigs, layered environments and prop attachments.
2. Natural recorded voices, verified phoneme alignment and expressive acting clips; sound mixing and loudness verification.
3. Script-to-scene compiler, reusable action clips, camera planning, scene continuity, narration and multi-scene assembly.
4. Native HD export, subtitle/thumbnail generation, automated render checks, human visual/audio approval.

## Contributing (humans and AI agents)

Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Use focused branches and PRs; run tests; supply actual rendered evidence for visual changes. Keep the general README and capability matrix accurate, and record changes in the changelog. Do not replace approved art or deploy/publish anything without approval. No dependency on the Grace In A Minute production workflows.

## License and assets

Project code is offered under the MIT license in [LICENSE](LICENSE). User-supplied reference illustrations, derived art, voice/media files, logos and model weights are excluded from that grant until their rights are verified. See [asset policy](assets/README.md). Third-party software retains its own licenses. The private working asset package is not automatically cleared for public redistribution.
