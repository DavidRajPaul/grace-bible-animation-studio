"""Attach encoded-video and file-integrity measurements to the smoke report."""
from pathlib import Path
import hashlib
import json
import os
import sys

out_dir = Path(sys.argv[1]).resolve()
report_path = out_dir / "render_report.json"
report = json.loads(report_path.read_text())
for name in ("infra_smoke.blend", "infra_smoke.mp4"):
    path = out_dir / name
    if not path.is_file() or path.stat().st_size == 0:
        raise SystemExit(f"Missing output {path}")
    report[name] = {
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
report["ffprobe"] = json.loads((out_dir / "ffprobe.json").read_text())
report["ffmpeg_version"] = (out_dir / "ffmpeg-version.txt").read_text().strip()
if os.environ.get("BLENDER_ARCHIVE_SHA256"):
    report["blender_archive_sha256"] = os.environ["BLENDER_ARCHIVE_SHA256"]
video = next(stream for stream in report["ffprobe"]["streams"] if stream["codec_type"] == "video")
duration = float(report["ffprobe"]["format"]["duration"])
if video["width"] != 320 or video["height"] != 180 or int(video["nb_read_frames"]) != 120 or abs(duration - 5.0) > 0.05:
    raise SystemExit(f"Unexpected MP4 properties: {video=} {duration=}")
if report["output_frames"] != 120:
    raise SystemExit(f"Expected 120 rendered frames, got {report['output_frames']}")
report_path.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
