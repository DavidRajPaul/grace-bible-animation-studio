# Independent painted torso atlas — v0.7C review candidate

Six newly generated isolated upper-costume drawings, not a generated milestone board, are individually calibrated by neck, belt, belt width and shoulder landmarks. The opt-in atlas preparation aligns each torso to the metric hip/neck coordinates, translates the whole corresponding arm chain without changing its segment lengths, fills the painted armhole with a concealed sleeve underlay, and applies a child-specific chest-silhouette correction as asset data. Garment and sleeve material colors are retargeted to the new upper costume; lower garment mesh and shape remain unchanged. The new assets are private; the public solver and calibration contain no image binaries.

Reproduction (from the painted lab):
```
python -m unittest test_painted_torso_atlas
python painted_torso_atlas.py --project /private/material-project --registry hybrid_families.json --atlas /private/painted_torso_atlas.png --calibration painted_torso_calibration.json --out /tmp/torso-project
python audit_pixel_attachments.py --project /tmp/torso-project --out /tmp/pixel_audit.json --frames 0 8 16
```

Actual CPU render: walk/run frame 8 and paired before/after screenshots; two complete one-second, 8 fps sampled clips decode. All 288 sampled attachment overlaps remain nonzero. Head, leg, foot and garment commands are byte-equivalent at JSON object level; only torso and arm chain commands change. Four new unit tests pass locally. This does not demonstrate no penetration, natural shoulders, or full-rate animation acceptance. Independent painted torsos improve upper-body cohesion, but sleeves, lower garment silhouette and child anatomy still need refinement. The generation attempt for matching lower garments produced a false completion board and was discarded. No private native Godot playback has been verified in this slice. v0.7C remains unaccepted and v0.7D held. No production merge or publication.
