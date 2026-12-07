# Independent-maintainer review baseline — 0.2.1

## Fixed during self-review
- Moved scene parsing/asset initialization out of import-time argv inspection; added explicit `--scene` and `--lines` options and project-relative path guards.
- Replaced two-line, hardcoded retiming anchors with piecewise timeline mapping, preserving gaps and actor coordinates.
- Added explicit validation of shot continuity, world/camera bounds, keyframe ordering, actor ownership, unique line IDs, finite audio, cue order/ranges/labels and transcript/audio hash consistency. Cue tolerance accounts for centisecond alignment quantization; visual fixture permits empty terminal markers.
- Avoided caption early cutoff, short-scene ambience broadcast errors and sample rounding overflow. Encodes into a temporary MP4, decodes before replacing final export.
- Added external voice profiles, basic dependency manifests, CI and regression suite.

## Significant outstanding defects / design debt
- Environment effects and concerned facial expression use hard-coded artwork pixel coordinates. No generic asset manifest or independently articulated body skeleton; cutout rotation may expose seams.
- The renderer accepts authored JSON, not raw natural-language scripts. No narrator scheduling, full action animation, multi-scene assembly, prop constraints or reusable clip library yet.
- Legacy prepare/voices scripts are episode-specific; eSpeak fallback is only a diagnostic fixture. Current retiming still needs baseline WAVs. Voice generator does not transactionally export all takes, and the current provenance check is not cryptographic proof of the synthesis engine.
- No real Kokoro/Rhubarb integration execution or listening test. Release mode is not a release approval. Audio mixing uses peak normalization rather than measured loudness normalization; final mix requires LUFS/true-peak and ear checks.
- Native preview output is 540×960 and default output filenames are pilot-specific; explicit output path is supported, native HD and other export settings are pending.
- Current regression tests test logic, not artwork quality. CI has not run on GitHub. Dependencies are bounded but not locked; clean-environment install still requires validation.
- Public redistribution of the artwork is not verified; excluded from Git history. Only local bundle includes art. No repository creation or remote push in this environment.

## Review request
Prioritize generic scene schema and assets/rig abstraction, actual phoneme/voice integration, audio pipeline and export reliability. Require a rendered multi-action scene before promoting capabilities. Reject speaker-dependent staging changes and unverified quality claims. Review tests for edge cases and add coverage.

## Local validation results
- 13 unit tests passed, Python compilation passed, and four frames of the full dialogue scene rendered successfully.
- Full 11.5 s visual encode was interrupted by the execution time limit; not certified after the audit.
- Short 0.4 s smoke scene encoded successfully: 12 frames, H.264 540×960 and AAC, both streams 0.4 s; FFmpeg complete decode returned 0.
- Missing recorded-scene gate returned nonzero as expected. Real voice models remain unavailable.

Reproduce smoke test: `python rendering/render_v2.py --mode visual --scene episodes/render_smoke.json --output previews/smoke.mp4`.
