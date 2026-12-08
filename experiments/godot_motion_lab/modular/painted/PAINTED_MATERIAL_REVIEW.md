# Painted material retargeting — v0.7C review candidate

The private anatomical-fit woodcutter artwork is used as an authorized **material** donor for existing six registered hybrid characters. This is not six independently painted anatomies. The implementation remaps source texture rows into the existing calibrated target alpha silhouette, preserving local painted relief, stitching, skin line work, and palette. A data-driven torso design choice retains the previous original pattern or adopts a painted vest. No character-specific solver branch. No new face, bone, UV or gait geometry; 42 textures changed, all target alpha planes, six head PNGs and the mesh frame JSON exactly preserved. The original baseline is not overwritten.

Reproduce from the painted lab, with NumPy, OpenCV, Pillow and FFmpeg:

    python -m unittest test_painted_material_transfer
    python painted_material_transfer.py --base /private/prior-mobile --donor /private/anatomical-fit/assets --art /private/art --out /tmp/material-project --designs material_designs.json
    python capture_actual_review.py --project /tmp/material-project --out /tmp/screens --frames 0 8 16
    python audit_pixel_attachments.py --project /tmp/material-project --out /tmp/screens/pixel_audit.json --frames 0 8 16

Four new local tests pass. Six exact CPU frames and 36 direct pixel crops with hash provenance, 288 sampled attachment pairs with zero disjoint pairs; this is expected because alpha/geometry are unchanged and is not a new seam or collision proof. Actual walking clip 24 frames at 24 fps; actual running sample 8 frames at 8 fps (every third source frame), both 1 second and decode. Incomplete 24fps running attempt excluded. New art material quality improves folds and small anatomical details, but vector silhouette distortion, sleeve seams, stiffness, and remaining hem/waist artifacts persist. Independent artist-grade family anatomy and material dynamics remain unaccepted. Native project is supplied privately using previously verified renderer code, but updated private textures have not been rendered natively or tested on device. No generated promotional graphics, no owner acceptance; v0.7D remains on hold.
