"""Generic multi-scene renderer and exporter.

plans -> (bake poses, step props, mix audio) -> parallel frame compositing ->
H.264 video at the project's native resolution -> two-pass loudness master
-> mux with soft subtitles -> decode/ffprobe/loudness QC report.
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import audio
from .geometry import Affine
from .lipsync import Line, Speech, energy_envelope
from .performance import ActorPose, Performer, bake, foot_slide
from .plan import camera_at, validate_plan
from .project import Project
from .validation import ManifestError
from .props import PropTrack
from .shapes import draw_shape

FONT_CANDIDATES = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]


@dataclass
class SceneJob:
    plan: dict
    location: object
    frames: list[dict[str, ActorPose]]
    props: list[list[tuple[PropTrack, dict]]]     # per frame: drawable prop states
    splashes: list[tuple[float, tuple[float, float]]]
    footsteps: list[float]
    performers: dict[str, Performer]
    fade_in: bool
    fade_out: bool


def prepare_scene(project: Project, plan: dict, fade_in=True, fade_out=True, voiced: bool = True) -> SceneJob:
    loc = project.location(plan["location"], **({"density": project.density} if getattr(project, "density", None) else {}))
    validate_plan(plan, project.characters, project.clips, loc, project.props, voiced=voiced)
    fps = plan["fps"]
    lines = []
    for d in plan.get("dialogue", []):
        cues, env = None, None
        if d.get("actor") and d.get("cues") is not None:
            cues = d["cues"]
            if d.get("audio"):
                x, sr = audio.read_wav(d["audio"])
                env = energy_envelope(x, sr, fps)
        if d.get("actor") and cues is None:
            cues = []
        lines.append(Line(d.get("actor"), d["start"], d["duration"], cues or [], env, fps))
    speech = Speech(lines)
    chars = {a["character"]: project.characters[a["character"]] for a in plan["actors"].values()}
    frames, performers = bake(plan, chars, project.clips, loc.ground, speech)
    tracks = [PropTrack(name, project.props[p["prop"]], p["events"], p.get("scale", 1.0)) for name, p in plan.get("props", {}).items()]
    prop_frames, contacts = [], []
    prev: dict[str, dict] = {}
    for i, poses in enumerate(frames):
        t = i / fps

        def bone_world(actor, bone, poses=poses):
            return poses[actor].bone_world(bone)
        cur = []
        for tr in tracks:
            st = tr.step(t, bone_world)
            if st is not None:
                cur.append((tr, st))
                # contact check at the frame a hand takes the prop (pick-up or hand-over)
                before = prev.get(tr.name)
                if "held" in st and not st.get("worn") and (before is None or before.get("held") != st["held"]) and before is not None:
                    # the visible pop: where the prop is drawn now vs. where it was drawn one frame earlier
                    hand = st["matrix"].origin
                    src = before["matrix"].origin
                    contacts.append({"prop": tr.name, "t": round(t, 3), "to": st["held"][0],
                                     "kind": "hand-over" if "held" in before else "pick-up",
                                     "jump_world_units": round(math.hypot(hand[0] - src[0], hand[1] - src[1]), 2)})
                prev[tr.name] = st
        prop_frames.append(cur)
    splashes = [s for tr in tracks for s in tr.splashes]
    steps = [s.t1 for p in performers.values() for w in p.walks for s in w.steps if s.t1 <= plan["duration"]]
    job = SceneJob(plan, loc, frames, prop_frames, splashes, steps, performers, fade_in, fade_out)
    job.contacts = contacts
    return job


# ---------------------------------------------------------------------- frames
_JOBS: list[SceneJob] = []
_INDEX: list[tuple[int, int]] = []
_OPTS: dict = {}


def _font(size: int):
    for f in FONT_CANDIDATES:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def render_frame(job: SceneJob, i: int, size: tuple[int, int], opts: dict) -> Image.Image:
    W, H = size
    plan, loc = job.plan, job.location
    fps = plan["fps"]
    t = i / fps
    cam = camera_at(plan, t, W / H, (loc.width, loc.height))
    zoom = H / cam[3]
    w2s = Affine.scale(zoom) @ Affine.translate(-cam[0], -cam[1])
    bg = loc.render(cam, size, t, front=False)
    frame = Image.fromarray(np.uint8(np.clip(bg[:, :, :3] * 255 + 0.5, 0, 255)), "RGB").convert("RGBA")
    poses = job.frames[i]
    # soft contact shadows
    sh = np.zeros((H // 4 + 1, W // 4 + 1), np.float32)
    for aid, p in poses.items():
        char = job.performers[aid].char
        x, y = w2s.apply(p.root)
        lift = max(0.0, -min(p.feet[k][1] for k in p.feet) + p.root[1] - char.rig.ankle_height * p.scale) if p.feet else 0
        rx = 0.16 * char.rig.height * p.scale * zoom / 4
        cv2.ellipse(sh, (int(x / 4), int(y / 4)), (max(1, int(rx)), max(1, int(rx * 0.16))), 0, 0, 360, 0.32 * max(0.4, 1 - lift / 40), -1)
    sh = cv2.GaussianBlur(sh, (0, 0), max(1.0, 2.0 * zoom))
    sh = cv2.resize(sh, (W, H), interpolation=cv2.INTER_LINEAR)
    arr = np.asarray(frame).astype(np.float32)
    arr[:, :, :3] *= (1 - sh[:, :, None] * 0.75)
    frame = Image.fromarray(np.uint8(arr), "RGBA")
    # depth-sorted actors and free props
    held: dict[str, list] = {}
    free = []
    for tr, st in job.props[i]:
        if "held" in st:
            actor, bone = st["held"]
            char = job.performers[actor].char
            z = (float(char.face.get("z", 50)) + 1) if st.get("worn") else (29.9 if bone.endswith("near") else -30.1)
            held.setdefault(actor, []).append((bone, z, tr.prop.shapes, st["local"], tr.prop.palette))
        else:
            free.append((st["matrix"].origin[1], tr, st))
    order = sorted([(p.root[1], 0, aid) for aid, p in poses.items()] + [(y + 0.5, 1, (tr, st)) for y, tr, st in free], key=lambda q: (q[0], q[1]))
    ss = opts.get("ss", 3)
    for _, kind, item in order:
        if kind == 0:
            p = poses[item]
            char = job.performers[item].char
            r = char.draw(p.world, p.channels, w2s @ p.to_world(), size, ss, p.mouth, held.get(item))
            if r:
                frame.alpha_composite(r[0], r[1])
        else:
            tr, st = item
            _draw_free(frame, tr.prop.shapes, tr.prop.palette, w2s @ st["matrix"], zoom, ss)
    # water interaction: splash crowns and ripple rings
    over = ImageDraw.Draw(frame, "RGBA")
    for t0, pos in job.splashes:
        dt = t - t0
        if 0 <= dt < 1.2:
            x, y = w2s.apply(pos)
            for k in range(3):
                r = (12 + 70 * (dt - k * 0.18)) * zoom
                if r > 0:
                    a = int(200 * max(0.0, 1 - dt / 1.2))
                    over.ellipse((x - r, y - r * 0.22, x + r, y + r * 0.22), outline=(235, 248, 255, a), width=max(1, int(2.2 * zoom)))
            if dt < 0.5:
                for k in range(9):
                    ang = math.pi * (0.1 + 0.8 * k / 8)
                    v = 120 * zoom
                    px = x + math.cos(ang) * v * dt * (1 if k % 2 else -1)
                    py = y - math.sin(ang) * v * dt * 2.2 + 600 * zoom * dt * dt
                    rr = 3.2 * zoom
                    over.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(225, 244, 255, 230))
    for _, tr, st in free:
        if st.get("matrix") is not None and _in_water(loc, st["matrix"].origin):
            x, y = w2s.apply(st["matrix"].origin)
            for k in range(2):
                ph = ((t * 0.7 + k * 0.5) % 1.0)
                r = (30 + 50 * ph) * zoom
                over.ellipse((x - r, y - r * 0.2 + 6 * zoom, x + r, y + r * 0.2 + 6 * zoom), outline=(230, 246, 255, int(150 * (1 - ph))), width=max(1, int(1.6 * zoom)))
    front = loc.render(cam, size, t, front=True)
    frame = frame.convert("RGB")
    if front is not None:
        base = np.asarray(frame).astype(np.float32) / 255.0
        base = front[:, :, :3] + base * (1.0 - front[:, :, 3:4])
        frame = Image.fromarray(np.uint8(np.clip(base * 255 + 0.5, 0, 255)), "RGB")
    if opts.get("captions"):
        _caption(frame, plan, t, W, H)
    if opts.get("animatic"):
        d = ImageDraw.Draw(frame)
        d.text((W / 2, H * 0.04), "ANIMATIC - NO VOICE - NOT A FILM", anchor="mt", font=_font(max(14, W // 30)), fill=(255, 255, 255), stroke_width=3, stroke_fill=(150, 0, 0))
    k = 1.0
    fd = opts.get("fade", 0.35)
    if job.fade_in and t < fd:
        k = min(k, t / fd)
    if job.fade_out and plan["duration"] - t < fd:
        k = min(k, (plan["duration"] - t) / fd)
    if k < 1:
        frame = Image.fromarray(np.uint8(np.asarray(frame).astype(np.float32) * max(0.0, k)))
    return frame


def _in_water(loc, pt) -> bool:
    poly = loc.data.get("water", {}).get("polygon")
    if not poly:
        return False
    return cv2.pointPolygonTest(np.array(poly, np.float32), (float(pt[0]), float(pt[1])), False) >= 0


def _draw_free(frame: Image.Image, shapes, palette, m: Affine, zoom: float, ss: int):
    from .shapes import tessellate
    pts = [p for s in shapes for p in m.apply_many(tessellate(s)[0])]
    pad = 6 * zoom
    x0, y0 = int(min(p[0] for p in pts) - pad), int(min(p[1] for p in pts) - pad)
    x1, y1 = int(max(p[0] for p in pts) + pad) + 1, int(max(p[1] for p in pts) + pad) + 1
    if x1 <= 0 or y1 <= 0 or x0 >= frame.width or y0 >= frame.height:
        return
    c = Image.new("RGBA", ((x1 - x0) * ss, (y1 - y0) * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(c, "RGBA")
    local = Affine.scale(ss) @ Affine.translate(-x0, -y0) @ m
    for s in shapes:
        draw_shape(d, s, local, palette, m.scale_factor * ss)
    frame.alpha_composite(c.reduce(ss), (x0, y0))


def _caption(frame: Image.Image, plan: dict, t: float, W: int, H: int):
    for d in plan.get("dialogue", []):
        if d["start"] <= t < d["start"] + d["duration"]:
            draw = ImageDraw.Draw(frame)
            font = _font(max(16, W // 22))
            words, rows, cur = d["text"].split(), [], ""
            for w in words:
                nxt = (cur + " " + w).strip()
                if draw.textlength(nxt, font=font) > W * 0.86:
                    rows.append(cur)
                    cur = w
                else:
                    cur = nxt
            rows.append(cur)
            y = H * 0.80
            for r in rows:
                draw.text((W / 2, y), r, anchor="mt", font=font, fill="white", stroke_width=max(2, W // 300), stroke_fill=(30, 28, 24))
                y += font.size * 1.25


def _work(k: int) -> bytes:
    s, i = _INDEX[k]
    return render_frame(_JOBS[s], i, _OPTS["size"], _OPTS).tobytes()


# ---------------------------------------------------------------------- export
def render_film(project: Project, plans: list[dict], out: Path, *, workers: int | None = None, captions: bool = False,
                animatic: bool = False, crf: int = 18, preset: str = "medium", frames_only: list[float] | None = None,
                report: Path | None = None, allow_warnings: bool = False) -> dict:
    global _JOBS, _INDEX, _OPTS
    t_start = time.time()
    size = project.resolution
    unresolved = [f"{p['id']}: {w}" for p in plans for w in p.get("warnings", [])]
    if unresolved and not animatic and not allow_warnings:
        raise ManifestError("Unstaged script lines block a voiced render (fix them, or pass allow_warnings / --allow-warnings):\n  " + "\n  ".join(unresolved))
    jobs = [prepare_scene(project, p, fade_in=(i == 0) or p.get("transition") == "fade",
                          fade_out=(i == len(plans) - 1) or (i + 1 < len(plans) and plans[i + 1].get("transition") == "fade"), voiced=not animatic)
            for i, p in enumerate(plans)]
    _JOBS = jobs
    _INDEX = [(s, i) for s, j in enumerate(jobs) for i in range(len(j.frames))]
    _OPTS = {"size": size, "captions": captions, "animatic": animatic, "ss": 3}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if frames_only is not None:
        paths = []
        for ts in frames_only:
            elapsed = 0.0
            for s, j in enumerate(jobs):
                if ts < elapsed + j.plan["duration"]:
                    i = min(len(j.frames) - 1, int(round((ts - elapsed) * j.plan["fps"])))
                    p = out.parent / f"{out.stem}_{ts:06.2f}s.png"
                    render_frame(j, i, size, _OPTS).save(p)
                    paths.append(str(p))
                    break
                elapsed += j.plan["duration"]
        return {"frames": paths}
    fps = plans[0]["fps"]
    assert all(p["fps"] == fps for p in plans), "All scenes must share one frame rate"
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        tmp = Path(tmp)
        # ---- sound
        mixes = []
        for s, j in enumerate(jobs):
            dl = [d for d in j.plan.get("dialogue", []) if d.get("audio")]
            mixes.append(audio.mix_scene(len(j.frames) / fps, dl, j.location.ambience, j.footsteps, [x[0] for x in j.splashes], seed=11 + s))
        raw = tmp / "mix.wav"
        audio.write_wav(raw, np.concatenate(mixes))
        master = tmp / "master.wav"
        measured = audio.loudnorm(raw, master)
        # ---- picture
        video = tmp / "video.mp4"
        W, H = size
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
               "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", "-colorspace", "bt709",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", str(video)]
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n = workers or max(1, (os.cpu_count() or 2))
        try:
            if n > 1:
                with mp.get_context("fork").Pool(n) as pool:
                    for b in pool.imap(_work, range(len(_INDEX)), chunksize=2):
                        enc.stdin.write(b)
            else:
                for k in range(len(_INDEX)):
                    enc.stdin.write(_work(k))
            enc.stdin.close()
            if enc.wait() != 0:
                raise RuntimeError("FFmpeg video encode failed")
        except BaseException:
            if enc.poll() is None:
                enc.kill()
                enc.wait()
            raise
        # ---- subtitles + mux
        srt = out.with_suffix(".srt")
        srt.write_text(make_srt(plans))
        final = tmp / "final.mp4"
        subs = ["-i", str(srt), "-map", "2:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng"] if srt.read_text().strip() else []
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(master)] + subs[:2] + ["-map", "0:v", "-map", "1:a"] + subs[2:] +
                       ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(final), "-f", "null", "-"], check=True)
        os.replace(final, out)
    qc = quality_report(out, jobs, project, plans, measured, time.time() - t_start)
    (report or out.with_suffix(".qc.json")).write_text(json.dumps(qc, indent=1))
    return qc


def contact_error(job: SceneJob) -> float:
    """Largest distance between a planted ankle and its ground target (IK reach failures)."""
    worst = 0.0
    for poses in job.frames:
        for aid, p in poses.items():
            rig = job.performers[aid].char.rig
            for chain in rig.leg_chains():
                if p.planted.get(chain.name) and chain.name in p.feet:
                    x, y = p.bone_world(chain.end).origin
                    tx, ty = p.feet[chain.name]
                    worst = max(worst, math.hypot(x - tx, y - ty))
    return worst


def make_srt(plans: list[dict]) -> str:
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    out, k, offset = [], 1, 0.0
    for p in plans:
        for d in p.get("dialogue", []):
            out.append(f"{k}\n{ts(offset + d['start'])} --> {ts(offset + d['start'] + d['duration'])}\n{d['text']}\n")
            k += 1
        offset += round(p["duration"] * p["fps"]) / p["fps"]
    return "\n".join(out)


def quality_report(path: Path, jobs: list[SceneJob], project: Project, plans: list[dict], measured: dict, seconds: float) -> dict:
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                                      capture_output=True, text=True, check=True).stdout)
    loud = audio.measure_loudness(path)
    slide, contact = 0.0, 0.0
    lips = {"speaking_actor_frames": 0, "non_rest_viseme_frames_while_speaking": 0, "non_rest_viseme_frames_while_silent": 0,
            "frames_matching_aligned_cue": 0, "note": "Plumbing checks only: rendered visemes vs Rhubarb cues. Phoneme accuracy and audibility need a human review."}
    from .lipsync import Speech as _Speech, Line as _Line
    for j in jobs:
        slide = max(slide, foot_slide(j.frames, {a: p.char for a, p in j.performers.items()}))
        contact = max(contact, contact_error(j))
        fps = j.plan["fps"]
        ref = _Speech([_Line(d["actor"], d["start"], d["duration"], d.get("cues") or [], None, fps) for d in j.plan.get("dialogue", []) if d.get("actor")])
        for i, poses in enumerate(j.frames):
            t = i / fps
            for aid, p in poses.items():
                speaking = any(d.get("actor") == aid and d["start"] <= t + ref.lead < d["start"] + d["duration"] for d in j.plan.get("dialogue", []))
                if speaking:
                    lips["speaking_actor_frames"] += 1
                    lips["non_rest_viseme_frames_while_speaking"] += p.mouth != "X"
                    lips["frames_matching_aligned_cue"] += p.mouth == ref(aid, t)[0]
                elif p.mouth != "X":
                    lips["non_rest_viseme_frames_while_silent"] += 1
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    return {
        "file": str(path), "bytes": path.stat().st_size, "render_seconds": round(seconds, 1),
        "video": {"codec": v["codec_name"], "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"], "frames": int(v.get("nb_frames", 0)),
                  "duration": float(v["duration"]), "pix_fmt": v["pix_fmt"]},
        "audio": {"codec": a["codec_name"], "sample_rate": int(a["sample_rate"]), "channels": a["channels"], "duration": float(a["duration"])},
        "subtitles": any(s["codec_type"] == "subtitle" for s in probe["streams"]),
        "loudness": {"pre_master_input": {k: measured.get(k) for k in ("input_i", "input_tp")}, **loud},
        "decode_ok": True,
        "scenes": [{"id": p["id"], "duration": p["duration"], "shots": len(p["shots"]), "lines": len(p.get("dialogue", []))} for p in plans],
        "max_planted_foot_slide_world_units": round(slide, 4),
        "max_planted_ankle_ik_target_error_world_units": round(contact, 4),
        "ik_note": "Ankle-to-IK-target distance only; not silhouette/sole contact, collision or visual quality.",
        "prop_contacts": [c for j in jobs for c in getattr(j, "contacts", [])],
        "lip_sync": lips,
    }
