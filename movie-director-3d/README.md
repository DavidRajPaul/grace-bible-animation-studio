# Grace Movie Director 3D (renderer-independent foundation)

Independent ChatGPT workstream while Gemini owns the character creator on PR #13. This module is based on main and has no imports from or edits to web-studio-3d/. No integration, merge or deployment assumed. No paid dependencies or external AI services.

## Run
Node 22+:
```sh
node --test movie-director-3d/timeline.test.mjs
node movie-director-3d/compile.mjs movie-director-3d/examples/axe-head.json /tmp/grace-director
```
The compiler produces a normalized timeline, audio manifest, three sampled frame states and WebVTT captions. It does NOT render images, synthesize voices, infer visemes or create an MP4.

## Contract
The AI director will output version 1 scene JSON, then strict validation rejects bad actor references, paths, timing, unsupported clips, overlapping same-speaker lines, camera gaps and nonfinite coordinates. Scenes are contiguous in whole frames; scene-local seconds, metres, +Y up, +Z forward, heading degrees. Motion/expression/gaze are held keys; position, heading, wind and camera interpolate; camera cuts use half-open intervals. Actor identity references a separate character JSON asset catalog key. Dialogue points to optional audio and manually/alignment-provided visemes; no fabricated audio timings. Props are static references. Crossfade metadata is emitted; a future engine adapter must implement transitions, seekable animation and deterministic physics.

The sample is a 12-second fictional blocking exercise inspired by 2 Kings 6:1–7, not a quotation or completed Bible episode. Its character/environment paths are unresolved placeholders. Voice names are existing project voice IDs, not a promise of generated audio.

## Integration boundary after Gemini finishes
- Character loader resolves actor.character via a controlled catalog, then uses Gemini's approved character JSON schema.
- Scene loader resolves environment and prop asset IDs.
- At each frame, apply position/heading, clip/time/fade, independent expression + viseme channels, gaze, camera, wind. Current studio has a single expression selector; adapter requires separate expression/viseme API and multiple independent character instances.
- Renderer owns skeleton retargeting, spring physics, floor contact, camera visibility, materials and export. Timeline sampling is deterministic, not a guarantee that physics can be randomly sought; render sequentially from a reset state or implement snapshots.
- TTS/forced-alignment stage produces actual audio durations and viseme cues; validate updated timing before rendering. Do not silently estimate or represent missing audio as available.
- Future stages: environment library, multi-actor adapter, offline render with synchronized audio, automated QC, script-to-plan generation. Only integrate after branch ownership coordination. No production publishing.
