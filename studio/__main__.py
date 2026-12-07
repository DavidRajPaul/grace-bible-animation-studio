"""Command line: compile a script to scene plans, render a film, or check a project.

    python -m studio compile projects/riverside_demo/project.json --voice-dir /opt/models
    python -m studio render  projects/riverside_demo/project.json --voice-dir /opt/models --out previews/demo.mp4
    python -m studio render  projects/riverside_demo/project.json --animatic --out previews/animatic.mp4
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .project import Project, REPO
from .validation import ManifestError, contained_path


def _voice(args):
    if args.animatic:
        return None
    from .voice import VoiceEngine
    d = Path(args.voice_dir or os.environ.get("STUDIO_VOICE_DIR", ""))
    model = Path(args.kokoro_model) if args.kokoro_model else d / "kokoro-v1.0.onnx"
    voices = Path(args.kokoro_voices) if args.kokoro_voices else d / "voices-v1.0.bin"
    rhubarb = args.rhubarb or os.environ.get("RHUBARB", "rhubarb")
    return VoiceEngine(model, voices, rhubarb, cache=REPO / "build" / "voice")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("compile", "render"):
        p = sub.add_parser(name)
        p.add_argument("project")
        p.add_argument("--voice-dir", help="folder holding kokoro-v1.0.onnx and voices-v1.0.bin (or STUDIO_VOICE_DIR)")
        p.add_argument("--kokoro-model")
        p.add_argument("--kokoro-voices")
        p.add_argument("--rhubarb", help="path to the rhubarb executable (or RHUBARB)")
        p.add_argument("--animatic", action="store_true", help="silent, watermarked timing preview; never a finished film")
        p.add_argument("--plans", help="write/read compiled plans JSON here (default build/<project>/plans.json)")
        if name == "render":
            p.add_argument("--out", required=True)
            p.add_argument("--workers", type=int)
            p.add_argument("--captions", action="store_true", help="burn captions into the picture (soft subtitles are always included)")
            p.add_argument("--frames", help="comma-separated times (s): write PNG stills instead of a film")
            p.add_argument("--scenes", help="comma-separated scene ids to render")
            p.add_argument("--resolution", help="override output resolution, e.g. 1920x1080")
            p.add_argument("--preset", default="medium")
    args = ap.parse_args(argv)
    try:
        project = Project.load(args.project)
        if getattr(args, "resolution", None):
            w, h = (int(v) for v in args.resolution.lower().split("x"))
            project.data.setdefault("output", {})["resolution"] = [w, h]
        from .script import Compiler
        comp = Compiler(project, voice=_voice(args), animatic=args.animatic)
        title, plans = comp.compile(contained_path(REPO, project.data["script"]).read_text())
        plans_path = Path(args.plans) if args.plans else REPO / "build" / project.data["id"] / ("plans_animatic.json" if args.animatic else "plans.json")
        plans_path.parent.mkdir(parents=True, exist_ok=True)
        plans_path.write_text(json.dumps({"title": title, "scenes": plans}, indent=1))
        for p in plans:
            for w in p.get("warnings", []):
                print(f"warning [{p['id']}]: {w}", file=sys.stderr)
        print(f"compiled {len(plans)} scene(s), {sum(p['duration'] for p in plans):.2f}s -> {plans_path}")
        if args.cmd == "compile":
            return 0
        if not args.animatic and any(p.get("warnings") for p in plans):
            raise ManifestError("Unresolved screenplay warnings: fix the scene plan/script before voiced rendering. Use --animatic only for diagnostics.")
        from .render import render_film
        if args.scenes:
            keep = set(args.scenes.split(","))
            plans = [p for p in plans if p["id"] in keep]
        frames = [float(x) for x in args.frames.split(",")] if args.frames else None
        qc = render_film(project, plans, contained_path(REPO, args.out), workers=args.workers, captions=args.captions,
                         animatic=args.animatic, frames_only=frames, preset=args.preset)
        print(json.dumps(qc, indent=1))
        return 0
    except ManifestError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
