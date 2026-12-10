"""Reopen the saved smoke scene and render a numbered PNG sequence."""
from pathlib import Path
import json
import os
import resource
import sys
import time

import bpy


tail = sys.argv[sys.argv.index("--") + 1 :]
if len(tail) != 2 or tail[0] != "--output-dir":
    raise SystemExit("Usage: blender -b scene.blend --python render_scene.py -- --output-dir DIR")
out_dir = Path(tail[1]).resolve()
frames_dir = out_dir / "frames"
frames_dir.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
if Path(bpy.data.filepath).name != "infra_smoke.blend":
    raise RuntimeError(f"Expected reopened .blend, got {bpy.data.filepath!r}")
if scene.camera is None or scene.frame_end - scene.frame_start + 1 != 120:
    raise RuntimeError("Reopened scene is missing its camera or 120-frame range")
if scene.render.engine != "BLENDER_WORKBENCH":
    raise RuntimeError(f"Unexpected renderer {scene.render.engine!r}")

scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(frames_dir / "frame_")
start = time.monotonic()
bpy.ops.render.render(animation=True)
elapsed = time.monotonic() - start

report = {
    "blender_version": bpy.app.version_string,
    "blender_version_tuple": list(bpy.app.version),
    "platform": os.uname().sysname + " " + os.uname().release + " " + os.uname().machine,
    "cpu_count": os.cpu_count(),
    "render_threads": int(os.environ.get("BLENDER_THREADS", "2")),
    "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "blender_archive_sha256": os.environ.get("BLENDER_ARCHIVE_SHA256"),
    "reopened_blend": bpy.data.filepath,
    "renderer": scene.render.engine,
    "resolution": [scene.render.resolution_x, scene.render.resolution_y],
    "fps": scene.render.fps,
    "frames": scene.frame_end - scene.frame_start + 1,
    "render_seconds": round(elapsed, 3),
    "output_frames": len(list(frames_dir.glob("frame_*.png"))),
}
(out_dir / "render_report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report))
