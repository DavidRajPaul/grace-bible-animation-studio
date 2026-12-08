# Painted modular side-view study (v0.7C, experimental)

The source is a newly generated illustrated component sheet, not body parts cut from a complete character pose. It is a concept, not approved production art. Thirteen transparent PNG files include two garment panel derivatives. The head/hair/beard are still one drawing; sleeves and limb contours are not fully continuous; the front and rear garment assets are rigid panel transformations, not collision-aware fabric. Only one facing angle and two hand poses are supported. No voice or object interaction. Garment panels retain constant scale while their rotations follow the leg and delayed gait phase. The reference cell bounds and pivots are source-specific. Do not use this as evidence of full character customization or native weighted skinning.

The six-second Python/OpenCV H.264 preview uses 180 frames at 30 fps and the same prepared affine matrices as the included Godot Sprite2D playback. The project was not run in Godot in this environment. To open it in Xogot, extract the mobile zip and import the directory containing project.godot. All PNGs and poses.json are included; no Python required on the phone. The code only replays sampled poses; it is not a replacement for the existing Skeleton2D lab. The mobile result may differ slightly in edge filtering.

Reproduce on a desktop with Python, NumPy, OpenCV, Pillow, FFmpeg, the matching motion.py/stance_gait.py and the private sheet (1448×1086):

```
python painted_study.py --sheet private_component_sheet.png --out .
```

Keep privately generated art and media out of the public code repository. Review the remaining knee, shoulder, robe/vest and ankle seams before accepting this as production artwork. Next steps: independent face/hair, reconstructed joint underlays, weighted and corrective clothing poses, native visual validation, then grip and directional drawings.
