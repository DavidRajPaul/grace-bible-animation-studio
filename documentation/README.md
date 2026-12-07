# Grace In A Minute — 2D Bible Animation Studio v0.1

**Status: playable engineering preview, NOT approved for release.** 12.6 s, 30 fps, 540x960 native raster, 1080x1920 upscaled H.264/AAC. User-supplied artwork, no regenerated characters. No production deployment or publishing changes.

## Reproduce
Linux with Python 3, FFmpeg, libespeak.so.1, DejaVu fonts. Python packages: Pillow, NumPy, OpenCV, SciPy. Run from this directory:

```sh
python rendering/prepare.py
python rendering/voices.py
python rendering/render.py
ffprobe -v error -show_streams previews/acceptance_final.mp4
ffmpeg -v error -i previews/acceptance_final.mp4 -f null -
```
The delivered MP4 was recovered from a partially encoded first pass and 55 separately rendered tail frames; the revised rendering command creates a new native-size preview then scales it. The revised full render command has not been rerun end-to-end after that change. `--frames-only` exports frames, audio and SRT without encoding. Existing rendered deliverables are separate links in the chat.

## Assets and animation
`assets/reference_sheet.png` and `assets/reference_style.jpg` are original user-supplied canonical illustrations. `prepare.py` cuts transparent body, head and one gesture-arm layer for each principal actor, plus 9 prototype mouth overlays, worker sprites, character reference sheets, river crops and axe-head silhouette. `rigs/characters.json` contains source crop bounds, pivots, masks and face coordinates. `render.py` composites animated heads, arms, blinking and subtle background accents; positions and timing are prototype hardcoded by camera. This is NOT a complete skeletal rig: separate forearms/hands, legs, eyes/pupils/brows, clothing, prop attachments, expression sets, walking/chopping/recovery clips, layered parallax and tracking remain incomplete. `episodes/acceptance.json` records the scene schedule. `episode001_planned.json` is the full proposed timeline, not a rendered film.

## Voice and lip cues
Offline eSpeak was available; Kokoro and Rhubarb were not present, and external model downloads failed DNS resolution. eSpeak's synthesis event callback provides timed phonemes from the same PCM that was synthesized; these are mapped to Rhubarb-like mouth labels. This is not independently forced-aligned or visually verified within 1–2 frames. Speech is clearly measurable, but intelligibility and voice quality were not auditioned by ear in this environment. Replace WAVs with Kokoro af_heart, bm_george, am_michael and regenerate timings using Rhubarb with the exact transcript. The simple mouth art and expressions need redesign, including a genuinely closed resting mouth. The user did not approve fallback voices for publication.

## Provenance and licensing
Artwork was supplied by the user; underlying generation/tool licenses and commercial-use permissions are not independently verified. No external recordings were used: prototype ambience, bird chirps and musical tones are synthesized by source code. Runtime dependencies: Pillow (HPND), NumPy/SciPy (BSD), OpenCV (Apache 2.0 for modern releases), FFmpeg (LGPL/GPL depending build), eSpeak (GPLv3 or later); check installed versions and distribution obligations. KJV lines verified against https://www.biblegateway.com/passage/?search=2%20Kings%206%3A1-7&version=KJV . No channel logo added; authentic file not retrieved. No credentials included.

## Quality gate
- PASS: actual source artwork retained; distinct characters; head/arm motion and mouth cue data; exact 12.6s video/audio; 378 frames; H.264/AAC; full decode; audio non-silent; true peak below -1 dBFS.
- PARTIAL: source separation and root pivots; eye contact and hand gestures; subtitle and scene layout; lip cues; loudness approximately -18 LUFS (target -16); limited original ambience.
- NOT PASS: professional voice, complete layered skeletal rig, distress/relief expressions, natural viseme artwork, independent lip-sync validation, full episode and branded thumbnail. Full episode deliberately not rendered under acceptance gate. No upload, paid resources, repository commit or production changes.
