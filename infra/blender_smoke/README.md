# INFRA-001A Blender smoke test

This disposable fixture checks whether a clean Linux runner can run a pinned Blender release, create and save a native `.blend`, reopen that file in a separate Blender process, render a short frame sequence, encode a five-second MP4, and retain both files with a machine-readable report. It is an infrastructure diagnostic with primitive geometry, not a production scene or artistic acceptance artifact.

The GitHub Actions workflow uses the standard `ubuntu-24.04` runner on this public repository, Blender 4.3.2 from the official Blender release archive, and FFmpeg from Ubuntu. GitHub documents standard hosted runners as free for public repositories. The workflow downloads Blender’s official SHA-256 manifest and checks the archive before extraction.

The uploaded workflow artifact contains `infra_smoke.blend`, `infra_smoke.mp4`, and `render_report.json`. It is a temporary GitHub Actions artifact, not durable private storage. The report includes version, runner, renderer, dimensions, frame count, render time, FFprobe metadata, file sizes and SHA-256 hashes. It does not test private native project access, owner phone playback, or the workflow-dispatch experience. Those remain separate gates.
