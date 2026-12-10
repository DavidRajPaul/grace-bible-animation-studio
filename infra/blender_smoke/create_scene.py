"""Build a disposable scene for the INFRA-001A Blender runner check."""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector


def arguments() -> Path:
    tail = sys.argv[sys.argv.index("--") + 1 :]
    if len(tail) != 2 or tail[0] != "--output-dir":
        raise SystemExit("Usage: blender ... -- --output-dir DIR")
    return Path(tail[1]).resolve()


def material(name: str, color: tuple[float, float, float, float]):
    item = bpy.data.materials.new(name)
    item.diffuse_color = color
    return item


out_dir = arguments()
out_dir.mkdir(parents=True, exist_ok=True)
blend_path = out_dir / "infra_smoke.blend"

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x = 320
scene.render.resolution_y = 180
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.render.fps_base = 1.0
scene.frame_start = 1
scene.frame_end = 120
scene.display.shading.light = "STUDIO"
scene.display.shading.color_type = "MATERIAL"
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True

bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, -1))
floor = bpy.context.object
floor.name = "SmokeTest_Floor"
floor.data.materials.append(material("SmokeTest_Floor_Material", (0.13, 0.16, 0.2, 1)))

bpy.ops.mesh.primitive_cube_add(size=1.5, location=(0, 0, 0))
cube = bpy.context.object
cube.name = "SmokeTest_RotatingCube"
cube.data.materials.append(material("SmokeTest_Cube_Material", (0.12, 0.46, 0.78, 1)))
cube.rotation_euler = (0, 0, 0)
cube.keyframe_insert(data_path="rotation_euler", frame=1)
cube.rotation_euler = (0, 0, 6.283185307179586)
cube.keyframe_insert(data_path="rotation_euler", frame=120)
for action in bpy.data.actions:
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"

bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.55, location=(1.5, 0, -0.1))
sphere = bpy.context.object
sphere.name = "SmokeTest_Sphere"
sphere.data.materials.append(material("SmokeTest_Sphere_Material", (0.82, 0.32, 0.12, 1)))

bpy.ops.object.camera_add(location=(4.2, -7, 3.4))
camera = bpy.context.object
camera.name = "SmokeTest_Camera"
camera.data.type = "ORTHO"
camera.data.ortho_scale = 6.2
camera.rotation_euler = (Vector((0, 0, -0.1)) - camera.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = camera

scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print(json.dumps({"saved_blend": str(blend_path), "blender_version": bpy.app.version_string}))
