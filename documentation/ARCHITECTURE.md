# Studio engine architecture (0.3)

The `studio/` package is a generic script-to-cartoon pipeline. Nothing in it names a story, character, location or painting. Those come from data in `library/` and `projects/`. The legacy pilot renderer in `rendering/` is unchanged apart from two defect fixes, and is kept for provenance.

```mermaid
flowchart LR
  S[Fountain script] --> C[Compiler<br/>studio/script.py]
  L[verbs.json lexicon] --> C
  V[Kokoro TTS + Rhubarb<br/>studio/voice.py] --> C
  C --> P[Scene plans JSON<br/>studio/plan.py]
  P --> B[Performance bake<br/>studio/performance.py]
  R[Rigs + clips<br/>rig.py, motion.py] --> B
  B --> F[Frame compositor<br/>render.py, character.py]
  E[Layered location<br/>environment.py] --> F
  O[Props<br/>props.py] --> F
  F --> X[H.264 + loudness master + subtitles + QC]
```

## Stages

| Stage | Module | Input | Output |
|---|---|---|---|
| Compile | `script.py` | Fountain subset, project manifest, verb lexicon | One plan per scene heading, with warnings for anything it could not stage |
| Voice | `voice.py` | Line text, character voice profile | Cached Kokoro WAV, Rhubarb mouth cues, SHA-256 provenance |
| Plan | `plan.py` | Plan JSON (compiled or hand-written) | Validated staging, actions, props, dialogue, shots |
| Bake | `performance.py` | Plan, rigs, clips, ground profile, speech | Per-frame bone transforms for every actor (sequential and deterministic) |
| Props | `props.py` | Prop events, baked poses | Per-frame prop transforms, held or free, plus splash events |
| Render | `render.py` | Baked frames, location layers | Parallel RGB frames streamed to FFmpeg |
| Sound | `audio.py` | Dialogue takes, location ambience, footsteps, splashes | Ducked mix, mastered to −16 LUFS with a −1.5 dBTP ceiling |
| QC | `render.py` | Final MP4 | `*.qc.json`: ffprobe, full decode, loudness, foot slide, ground contact, lip coverage |

## Hierarchical rig (`rig.py`)

* Bones form a tree with parent-relative joint positions (`at`), rest rotations and lengths. A rig must have exactly one parentless bone called `root`, and parents must be listed before their children.
* Channels are additive: `<bone>.rot` in degrees (clockwise is positive), and `<bone>.x` / `<bone>.y` in rig units.
* Two-bone IK chains (`upper → lower → end`) are solved analytically. `bend` picks the side the knee or elbow bends to. Leg chains (`keep_end_level`) keep the foot's animated tilt relative to the ground, not the shin.
* Everything is solved in character space (the root at the origin, facing +x). Facing left mirrors the whole drawing, so one clip library serves both directions.
* The shared biped skeleton is `root → pelvis → torso → chest → neck → head`, with `thigh/shin/foot` and `upper_arm/forearm/hand` in `_near` and `_far` variants. "Near" and "far" mean nearer to or further from the viewer, which is the natural naming for 2D 3/4-view drawings.

## Characters (`character.py`)

* Parts attach to bones. A part is either vector shapes (`poly`, `smooth` Catmull-Rom, `ellipse`, tapered `capsule`, `line`) or a painted **image layer** with a pivot.
* Parts that share a `group` (one arm, one leg) are stroked together and then filled together, so elbows and knees show no seams.
* The face is parametric. It has eyes with pupils that follow `face.look_x/y`, eyelids (`face.lid`, used for blinks and expressions), brows (`face.brow_raise`, `face.brow_knit`) and a mouth that draws the nine Rhubarb/Preston Blair visemes (A–H, X) with smile-driven corners. Painted mouth overlays (`face.mouth_images`) are also supported, so approved cutout art can keep its own mouths.
* Named expressions (`EXPRESSIONS`) are channel presets, and the bake cross-fades between them.
* Drawing happens on a 3× supersampled canvas and is box-filtered down. Characters are vector, so they stay crisp at native 1080p and higher.

## Acting (`motion.py`, `performance.py`)

* Clips are additive keyframe curves, and each key picks its own spacing: `ease`, `linear`, `in`, `out`, `hold`, `overshoot` or `settle`. Authors can therefore build anticipation, overshoot and holds into a clip. Clip instances have blend-in and blend-out envelopes and can be held (`end`).
* Each frame is layered as follows. Procedural life comes first: breathing, a slow weight shift with locked feet, seeded blinks and double blinks. Then the procedural walk and the authored clips. Then expressions. Then speech accents (small head and brow motion that follows the vocal loudness envelope of the real take). Listeners look at whoever is speaking. Critically damped springs add follow-through on the head and hands.
* **Ground contact.** Feet are IK targets on the location's ground profile. When body motion would put a foot out of reach, the pelvis is lowered instead of stretching the leg or letting the foot float. Walks are planned as alternating footsteps: the trailing foot leads, each foot swings on an arc with toe-off and heel-strike tilt, the pelvis bobs and the arms counter-swing. The stance foot never moves. QC measures the slide and contact error of planted feet; both were 0.0 world units in the evidence film.
* Reaches are hand IK with smooth weights, and held props follow the hand bone.

## Environments (`environment.py`)

A location manifest gives its world size, a ground polyline, named stage `marks` (x positions), named `objects` (points such as a river or a tree), an optional water polygon, ambience levels, and back-to-front layers. Each layer is a gradient, vector shapes or an image, with a parallax factor. Layer effects are data:

* `ripple`: water displacement and moving highlights inside a polygon mask
* `sway`: wind bending that grows with height above `base_y`
* `drift`: wrapping horizontal scroll (clouds)

Layers marked `front` are drawn over the actors. Layers are rasterized once (premultiplied alpha) and resampled per frame for the camera rectangle. `library/locations/pilot_river_detail.json` re-expresses the pilot's hard-coded masks from `render_v2.py` as data.

## Props (`props.py`)

Events are `place`, `attach` (to a hand, or `worn` in the prop's wear slot), `throw` (ballistic arc with spin, optional splash), `float`, `drift` and `hide`. Evaluation is sequential, so a throw or hand-over always starts from where the hand really was. A throw interrupted by `float` still lands on its target and registers its splash. The renderer draws ripples around floating props and splash crowns, and the mixer adds splash and footstep foley.

## Script compiler (`script.py`)

The input is a Fountain subset: title page, scene headings, action, character cues (with `(V.O.)`), parentheticals and dialogue. Notes pin down staging:

```
EXT. RIVERBANK - MORNING [[location: riverbank]]
[[cast: BRAM at left facing right, MIRA at offscreen_left]]
[[prop: hat worn by BRAM]]
[[prop: stick at stick_spot]]
[[camera: close BRAM]]   [[pause: 0.5]]
```

* Action lines are read as subject–verb–object sentences. The subject must be a cast member or a prop. Verbs come from `library/verbs.json` (walk, turn, look, point, nod, gasp, kneel, stand, pick up, give, throw, reach, and prop verbs such as "blows into" and "drifts to"). New clip or expression verbs need only a JSON edit.
* Targets resolve to actors, props, location objects or marks. Landing in the water polygon produces a splash and then floating.
* Interactions plan their own approach. "Picks up" walks within reach, crouches if the object is low, reaches, then attaches. "Gives" closes the distance, turns both actors, and makes both reach before the hand-over.
* Parentheticals set an expression (`kindly`, `distressed`…), trigger a gesture (`pointing at the river`), or set an addressee (`to BRAM`). Lines without a gesture get automatic talk beats, and listeners nod now and then.
* Timing comes from the recorded takes. An action paragraph that follows narration plays under it.
* Camera planning: an establishing wide shot, two-shots for the first exchange, then singles, close-ups with a slow push-in for strong emotion, and follow-pans for travelling action. Cameras are stored as centre and height, so the same plan renders at 9:16 or 16:9. Shots shorter than 1.2 s are merged.
* Continuity: actors, facing and props carry over between consecutive scenes in the same location.
* Anything the compiler cannot understand becomes a warning in the plan. It is never silently invented.

## Voices (`voice.py`)

Kokoro ONNX (Apache-2.0 model and code) synthesizes each line with the character's voice profile. Leading and trailing silence is trimmed and 60 ms of padding added. Rhubarb (MIT) aligns the exact WAV with the transcript: PocketSphinx for English, the phonetic recognizer for other languages. Cues are validated strictly (no gaps, full coverage). Takes are cached by a hash of the text, voice settings and model files, and written transactionally. Without the models the build stops. `--animatic` makes a silent, watermarked timing preview and is never a film.

## Adding new content

* **Character:** a JSON with the shared bone names (or your own bones plus matching clips), parts, face and voice. Approved painted art can be split into per-bone image layers. See `studio/adapters.py` for the pilot cutouts.
* **Location:** a JSON with layers, ground, marks, objects and effects.
* **Clip:** add an entry to a file in `library/clips/`, then add verbs for it in `library/verbs.json`.
* **Story:** a new `projects/<id>/project.json` and `script.fountain`.

## Known limits (0.3)

See `STATUS.md` for the full list. In short:

* There is no path planning: actors walking past each other overlap.
* Pose libraries are single-view 3/4. There are no turnaround drawings: a turn flips the drawing instantly.
* There are no hand shapes or cloth simulation.
* Lip-sync accuracy has been checked by data, not yet by a person.
* Rendering takes about 1 s per 1080×1920 frame per CPU core.
