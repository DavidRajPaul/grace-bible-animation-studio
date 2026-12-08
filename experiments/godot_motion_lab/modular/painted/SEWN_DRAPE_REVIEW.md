# Sewn lower garment drape experiment (v0.7C, rejected for production)

Two measurement-driven flat panels are mapped into an actual connected 3D mesh, with shared vertex indices on both side seams. The waist ring is pinned. Position-based distance constraints, weak bend constraints, gravity and capsule leg contact are applied using NumPy; the result is projected into the existing optional procedural SVG renderer. Same implementation for all six registered families, existing head identities unchanged. There is no raster costume input, no new generated art, no external cloth dependency. This is a lower-garment-only experiment, not a complete tunic sewing pipeline. The upper body, sleeves, hands and sandals still use the previous procedural diagnostic.

## Reproduction

From this directory, with NumPy, CairoSVG, Pillow and FFmpeg:
```
python -m unittest test_sewn_drape test_procedural_tailor
python sewn_review.py --registry hybrid_families.json --art /private/art --heads /private/heads --out /tmp/sewn --mode walk --frames 24
python audit_sewn.py --registry hybrid_families.json --mesh /tmp/sewn/walk_mesh.json --mode walk --out /tmp/sewn/walking_audit.json
```

Ten local tests passed (five new). Six-family walking CPU clip: 24 decoded frames at 24 FPS, 1200x1080. 144 saved family-frame samples are finite; the provisional 10% maximum absolute edge strain threshold fails all 144. Nine samples exceed the 1 mm vertex-to-leg-proxy penetration threshold; worst 16.68 mm. Worst local absolute edge strain ~297%, worst per-frame p95 strain ~15.2%. Neither numerical nor artistic acceptance. Visible triangle faceting and knee bulges. No self collision, no continuous triangle contact, no accurate fabric stiffness/material parameters or upper sewn sleeves. Full two-mode command timed out after walking; running clip not provided. Blender/GarmentCode not installed/executed; sandbox network unavailable, so used local NumPy implementation. Native Godot integration unmodified. Keep previous renderer default; do not merge. Next: repair solver contact and strain (consistent capsule wrapping, self collision and realistic pattern fit), compare an actual open-source cloth solver, then reusable anatomy and sleeves. Keep v0.7D held.
