"""Render a directed scene with approved painted art: rigs, voices, lip sync, props, water and camera.

Input is an editable shot plan (JSON) — the contract described in the animation standard
§3: location, cast, dialogue IDs and final takes, per-actor acting curves, gaze, prop
ownership/events, effects and camera shots. Speech is recorded with Kokoro and aligned
with Rhubarb through ``studio.voice``; there is no fallback voice. Mouth shapes come only
from each speaker's own aligned cues.

The painted location is animated in place (water flow and glints, reed and canopy sway)
and characters are mesh-skinned ``RasterCharacter`` rigs drawn at native output
resolution.
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import os
import tempfile
import subprocess
import time
import zlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import audio
from .lipsync import energy_envelope
from .motion import ease
from .assets import AssetLibrary, default_library
from .raster_rig import FaceState, RasterCharacter, affine, apply, compose, load_rig, mouth_for, sha256, VISEMES
from .painted_clips import check_curve, check_retarget, check_step_track, clamp_to_limits, clip_channels, clip_face, merge_step_track, merged_clip_tracks, retarget_clips
from .secondary import chains_from_manifest, simulate
from .wind import Wind
from .reach import arm_geometry, reach_arm
from .locomotion import FEET, LegGeometry, gait_at, plan_walk, position_at, walk_channels
from .world_scale import GroundScale, check_character, load_profile
from .validation import ManifestError, require, number, pair

LEAD = 0.04          # mouth shapes lead the sound slightly
EASE_IN = 0.06       # seconds to blend into each new mouth shape


# ---------------------------------------------------------------- utilities
def curve_at(keys: list, t: float, default: float = 0.0) -> float:
    if not keys:
        return default
    if t <= keys[0][0]:
        return float(keys[0][1])
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            e = a[2] if len(a) > 2 else "ease"
            return float(a[1] + (b[1] - a[1]) * ease(e, (t - a[0]) / max(1e-6, b[0] - a[0])))
    return float(keys[-1][1])


def stable_seed(name: str) -> int:
    """Per-actor seed that is identical in every process (built-in hash() is salted per run)."""
    return zlib.crc32(name.encode("utf-8"))


def validate_curve(keys, where):
    require(isinstance(keys, list) and keys, f"{where}: empty curve")
    for k in keys:
        require(isinstance(k, list) and 2 <= len(k) <= 3 and all(number(v) for v in k[:2]), f"{where}: bad key {k!r}")
    require(all(a[0] < b[0] for a, b in zip(keys, keys[1:])), f"{where}: key times must increase")


def validate_shots(shots, duration, fps, size):
    require(type(fps) is int and 6 <= fps <= 60, "fps must be an integer from 6 to 60")
    require(number(duration) and 0 < duration <= 1800, "invalid scene duration")
    require(len(size) == 2 and all(type(v) is int and 2 <= v <= 4096 and v % 2 == 0 for v in size),
            "resolution must contain two positive even dimensions <= 4096")
    require(isinstance(shots, list) and shots, "scene needs camera shots")
    end = 0.0
    for i, shot in enumerate(shots):
        require(isinstance(shot, dict), f"shot {i}: expected object")
        a, b = shot.get("start"), shot.get("end")
        require(number(a) and number(b) and abs(a - end) <= 1e-6 and a < b <= duration + 1e-6,
                f"shot {i}: shots must be contiguous, ordered and inside the scene")
        for name in ("from", "to"):
            if name == "from" or name in shot:
                camera = shot.get(name)
                require(pair(camera, 3) and camera[2] > 0, f"shot {i}: invalid camera {name}")
        end = b
    require(abs(end - duration) <= 1e-6, "shots must cover the scene")


@dataclass
class Take:
    actor: str
    start: float
    duration: float
    cues: list
    energy: np.ndarray
    audio: Path
    line_id: str
    text: str


# ---------------------------------------------------------------- location
class PaintedLocation:
    """A painted plate animated in place with masked deformation fields.

    Optional ``layers`` split the plate into depth planes for parallax. Each layer lists
    ``polygons`` (and optional ``exclude`` polygons) in plate pixels and a ``depth`` factor:
    1.0 is the ground the actors stand on, < 1 is farther (moves less when the camera
    moves), > 1 is foreground drawn over the actors. What a nearer layer hides is
    inpainted in every farther layer, so a small camera move reveals painted continuation
    rather than holes. With a ``Wind``, reeds, grass and canopy respond to the same gusts
    as clothing; without one, the 0.4 idle sway is kept for older plans.
    """

    def __init__(self, spec: dict, pack: Path, derived: Path | None, wind: "Wind | None" = None):
        src = pack / spec["image"]
        require(src.is_file(), f"location art {spec['image']} missing from the asset pack")
        require(sha256(src) == spec["sha256"], f"location art {spec['image']} does not match its approved hash")
        base = np.array(Image.open(src).convert("RGB"))
        self.world = np.array([base.shape[1], base.shape[0]], np.float32)
        tex = base
        if derived is not None:
            up = derived / spec["image"]
            man = derived / "upscale_manifest.json"
            if up.is_file() and man.is_file():
                info = json.loads(man.read_text())["files"].get(spec["image"])
                if info and info["output_sha256"] == sha256(up) and info["source_sha256"] == spec["sha256"]:
                    tex = np.array(Image.open(up).convert("RGB"))
        self.k = tex.shape[1] / base.shape[1]
        self.wind = wind
        H, W = base.shape[:2]

        def poly(name, blur, src_spec=spec):
            m = np.zeros((H, W), np.float32)
            for p in src_spec.get(name, []):
                cv2.fillPoly(m, [np.asarray(p, np.int32)], 1.0)
            return cv2.GaussianBlur(m, (0, 0), blur) if blur else m
        b = base.astype(np.float32)
        water_color = ((b[:, :, 2] > b[:, :, 0] * 1.05) & (b[:, :, 1] > b[:, :, 0])).astype(np.float32)
        self.water = poly("water", 1.5) * cv2.GaussianBlur(water_color, (0, 0), 1.0)
        yy = np.mgrid[:H, :W][0].astype(np.float32)
        self.reeds = poly("reeds", 2.0)
        if "reeds_base_y" in spec:
            self.reeds *= np.clip((spec["reeds_base_y"] - yy) / 60.0, 0, 1)
        self.canopy = poly("canopy", 4.0)
        self.grass = poly("grass", 2.0)
        self.ambience = spec.get("ambience", {"wind": 0.3, "water": 0.6, "birds": 0.5})
        # depth layers (farthest first); the implicit ground layer (depth 1) holds everything unassigned
        layers = []
        assigned = np.zeros((H, W), np.float32)
        for i, ls in enumerate(spec.get("layers", [])):
            require(number(ls.get("depth")) and 0.2 <= ls["depth"] <= 1.6 and ls["depth"] != 1.0,
                    f"location layer {i}: depth must be in 0.2..1.6 and not 1.0 (the ground)")
            m = poly("polygons", 0, ls)
            if ls.get("exclude"):
                m *= 1 - poly("exclude", 0, ls)
            m *= 1 - assigned
            assigned = np.maximum(assigned, m)
            layers.append((float(ls["depth"]), ls.get("name", f"layer{i}"), m))
        layers.append((1.0, "ground", 1 - assigned))
        layers.sort(key=lambda q: q[0])
        self.layers = []
        tex_f = tex.astype(np.float32) / 255
        for j, (depth, name, m) in enumerate(layers):
            nearer = np.zeros((H, W), np.float32)
            for d2, _, m2 in layers:
                if d2 > depth:
                    nearer = np.maximum(nearer, m2)
            rgb = tex_f
            if nearer.any() and len(layers) > 1:
                hole = cv2.dilate((nearer > 0.5).astype(np.uint8), np.ones((5, 5), np.uint8))
                fill = cv2.inpaint(base, hole, 6, cv2.INPAINT_TELEA)
                fill = cv2.resize(fill, (tex.shape[1], tex.shape[0]), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
                hk = cv2.resize(hole, (tex.shape[1], tex.shape[0]), interpolation=cv2.INTER_NEAREST)[:, :, None] > 0
                rgb = np.where(hk, fill, tex_f)
            if j == 0:
                alpha = np.ones((tex.shape[0], tex.shape[1]), np.float32)
            else:
                alpha = cv2.resize(cv2.GaussianBlur(m, (0, 0), 0.6), (tex.shape[1], tex.shape[0]), interpolation=cv2.INTER_LINEAR)
            rgba = np.dstack([rgb * alpha[:, :, None], alpha]).astype(np.float32)
            lv = [rgba]
            for _ in range(2):
                lv.append(cv2.pyrDown(lv[-1]))
            self.layers.append(dict(depth=depth, name=name, levels=lv))
        self.levels = [tex_f] + [None, None]   # kept for compatibility; layers hold the pyramids

    def _sway(self, wx, wy, t, samp):
        water, reeds, canopy, grass = samp(self.water), samp(self.reeds), samp(self.canopy), samp(self.grass)
        wave = water * (0.55 * np.sin(wy * 1.3 + t * 3.1) + 0.30 * np.sin(wx * 0.11 - wy * 0.35 + t * 2.2))
        if self.wind is None:
            dx = (wave + reeds * 1.6 * np.sin(t * 1.7 + wx * 0.05) * (0.7 + 0.3 * np.sin(t * 0.63 + wx * 0.013))
                  + grass * 0.9 * np.sin(t * 2.1 + wx * 0.09)
                  + canopy * 1.1 * np.sin(t * 1.1 + wx * 0.021) * (0.6 + 0.4 * np.sin(t * 0.47)))
            dy = water * 0.18 * np.sin(wx * 0.5 + t * 2.4) + canopy * 0.35 * np.sin(t * 1.3 + wx * 0.04)
            return dx, dy
        # Same wind as the clothing, sampled on a coarse x grid (the gust front travels across the plate).
        xs = np.linspace(-20, float(self.world[0]) + 20, 96)
        w_fast = np.interp(wx, xs, self.wind.lagged(t, xs, 0.12)).astype(np.float32)     # reeds, grass
        w_slow = np.interp(wx, xs, self.wind.lagged(t - 0.15, xs, 0.45)).astype(np.float32)  # heavy canopy
        mag = np.abs(w_fast)
        # Plants bend away from the wind (sign of the force), plus a flutter that grows with wind speed.
        # Displacement is sampled from upwind, so the image moves downwind: subtract.
        flutter = np.sin(t * 7.3 + wx * 0.21) * 0.35 + np.sin(t * 11.1 - wx * 0.37) * 0.2
        dx = (wave - reeds * (3.2 * w_fast + mag * flutter * 1.2)
              - grass * (1.6 * w_fast + mag * flutter * 0.6)
              - canopy * (2.0 * w_slow + np.abs(w_slow) * np.sin(t * 3.1 + wx * 0.05) * 0.6))
        dy = (water * 0.18 * np.sin(wx * 0.5 + t * 2.4) + canopy * (0.35 * np.sin(t * 1.3 + wx * 0.04) - 0.5 * np.abs(w_slow))
              + reeds * 0.6 * mag)
        return dx, dy

    def _sample_layer(self, layer, cam_inv, size, dx, dy):
        Wo, Ho = size
        xs, ys = np.meshgrid(np.arange(Wo, dtype=np.float32), np.arange(Ho, dtype=np.float32))
        wx = cam_inv[0, 0] * xs + cam_inv[0, 1] * ys + cam_inv[0, 2]
        wy = cam_inv[1, 0] * xs + cam_inv[1, 1] * ys + cam_inv[1, 2]
        per_px = 1.0 / max(1e-6, math.sqrt(abs(np.linalg.det(cam_inv[:, :2]))))
        lvl = 0
        while lvl < 2 and per_px / self.k * (2 ** (lvl + 1)) <= 1.2:
            lvl += 1
        k = np.float32(self.k / (2 ** lvl))
        return cv2.remap(layer["levels"][lvl], ((wx + dx) * k).astype(np.float32), ((wy + dy) * k).astype(np.float32),
                         cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT101)

    def render(self, cam_inv: np.ndarray, size, t: float, blur: float = 0.0, layer_cam=None, front: bool = False,
               frame: np.ndarray | None = None) -> np.ndarray:
        """cam_inv: 2x3 screen px -> world. ``layer_cam(depth)`` gives each depth plane's inverse camera.

        ``front=False`` draws every layer up to the ground (depth <= 1) and returns a new frame;
        ``front=True`` composites the foreground layers (depth > 1) over ``frame`` in place.
        """
        Wo, Ho = size
        xs, ys = np.meshgrid(np.arange(Wo, dtype=np.float32), np.arange(Ho, dtype=np.float32))
        cam_inv = cam_inv.astype(np.float32)
        wx = cam_inv[0, 0] * xs + cam_inv[0, 1] * ys + cam_inv[0, 2]
        wy = cam_inv[1, 0] * xs + cam_inv[1, 1] * ys + cam_inv[1, 2]
        samp = lambda m: cv2.remap(m, wx, wy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        dx, dy = self._sway(wx, wy, t, samp)
        dx, dy = dx.astype(np.float32), dy.astype(np.float32)
        out = np.zeros((Ho, Wo, 4 if front else 3), np.float32)
        for layer in self.layers:
            if (layer["depth"] > 1.0) != front:
                continue
            inv = cam_inv if (layer_cam is None or layer["depth"] == 1.0) else layer_cam(layer["depth"]).astype(np.float32)
            px = self._sample_layer(layer, inv, size, dx, dy)
            out *= 1 - px[:, :, 3:4]
            out[:, :, :3] += px[:, :, :3]
            if front:
                out[:, :, 3:4] += px[:, :, 3:4]
        if front:
            if not out[:, :, 3].any():
                return frame
            if blur > 0.3:   # foreground is nearer than the focus plane: softer than the background
                out = cv2.GaussianBlur(out, (0, 0), blur * 1.4)
            frame *= 1 - out[:, :, 3:4]
            frame += out[:, :, :3]
            return frame
        glint = samp(self.water) * np.clip(np.sin(wx * 0.43 + wy * 1.9 - t * 3.6) * np.sin(wx * 0.07 - wy * 0.9 + t * 2.7), 0, 1) ** 6
        out += glint[:, :, None] * np.float32([0.30, 0.32, 0.30])
        if blur > 0.3:
            out = cv2.GaussianBlur(out, (0, 0), blur)
        return np.clip(out, 0, 1)


# ---------------------------------------------------------------- scene
class Scene:
    def __init__(self, plan_path: Path, pack: Path, derived: Path | None, voice_engine=None, cache: Path = Path("build/raster"),
                 root: Path | None = None):
        self.path = Path(plan_path)
        self.root = root or self.path.parents[2]
        p = json.loads(self.path.read_text())
        self.p = p
        self.fps = p.get("fps", 30)
        self.size = tuple(p["resolution"])
        self.duration = p["duration"]
        validate_shots(p.get("shots"), self.duration, self.fps, self.size)
        self.pack, self.derived = Path(pack), Path(derived) if derived else None
        self.wind = Wind(p["wind"]) if "wind" in p else None
        self.loc = PaintedLocation(p["location"], self.pack, self.derived, self.wind)
        self.actors = {}
        for aid, a in p["actors"].items():
            self.actors[aid] = dict(a, rig=load_rig(self.root / a["rig"], self.pack, self.derived, cache / "rigs"))
        self.lib: AssetLibrary | None = default_library(self.root)
        for aid, a in self.actors.items():
            if self.lib is not None and a["rig"].id in self.lib.d.get("characters", {}):
                self.lib.check_rig(a["rig"].id, a["rig"].m)
        self._apply_world_scale()
        self._busy: set = set()
        self._plan_walks()
        self.acting = {aid: dict(ch) for aid, ch in p.get("acting", {}).items()}
        self.clips: dict[str, list] = {}
        self.limits: dict[str, dict] = {}   # calibrated range guarding every actor's final pose
        self.limit_hits: dict[str, dict] = {}
        for aid, chans in self.acting.items():
            require(aid in self.actors, f"acting for unknown actor {aid}")
            if "clips" in chans:
                self.clips[aid] = retarget_clips(chans.pop("clips"), self.actors[aid]["rig"], self.root, self.duration)
                rig_id = self.actors[aid]["rig"].id

                def known(side, rig_id=rig_id):
                    if self.lib is None or rig_id not in self.lib.d.get("characters", {}):
                        return {}
                    return self.lib.character(rig_id).get("hands", {}).get(side, {})
                for track, keys in merged_clip_tracks(self.clips[aid], known).items():
                    if keys:
                        chans[track] = merge_step_track(chans.get(track), keys)
            for c, keys in chans.items():
                if c == "face.expression":
                    self._validate_expression(aid, keys)
                    continue
                if c == "facing":
                    check_step_track(keys, f"acting.{aid}.facing", self.duration, lambda v: v in ("left", "right"), "'left' or 'right'")
                    mir = self.actors[aid].get("mirror")
                    require(all(k[1] == "right" for k in keys) or (isinstance(mir, dict) and isinstance(mir.get("reason"), str) and mir["reason"].strip()),
                            f"acting.{aid}.facing: facing left uses the mirrored drawing, a labelled interim; the actor needs "
                            f"\"mirror\": {{\"reason\": ...}} to opt in (costume and prop sides flip)")
                elif c.startswith("reach."):
                    self._validate_reach(aid, c, keys)
                elif c == "look" or c.startswith("hand."):
                    self._validate_track(aid, c, keys)
                else:
                    check_curve(keys, f"acting.{aid}.{c}", self.duration)
        # Every actor whose rig is calibrated (retarget limits) has its final pose guarded, whether it is driven by
        # clips, by hand-keyed acting or both: a manual key cannot bend a drawing past what still looks drawn.
        for aid, a in self.actors.items():
            if a["rig"].m.get("retarget", {}).get("limits"):
                self.limits[aid] = check_retarget(a["rig"].m)[1]
        self.takes: list[Take] = []
        if voice_engine is not None:
            self.record(voice_engine)
        self._blinks = {aid: self._blink_times(aid) for aid in self.actors}
        self._prepare_props()
        self._eyes = {}
        for aid, a in self.actors.items():
            f = a["rig"].face_spec
            self._eyes[aid] = np.mean([e["center"] for e in f["eyes"]], axis=0) if f else a["rig"].foot - (0, a["rig"].height_px * 0.85)
        self._sec: dict[str, dict] = {}
        self.secondary_stats: dict[str, dict] = {}
        self._simulate_secondary()

    # ---------- discrete tracks (look targets, hand poses) ----------
    def _validate_track(self, aid, name, keys):
        check_step_track(keys, f"acting.{aid}.{name}", self.duration, lambda v: True, "a value")
        for k in keys:
            v = k[1]
            if name == "look":
                if isinstance(v, list):
                    ok = len(v) == 2 and all(number(x) for x in v)
                else:
                    ok = isinstance(v, str) and (v == "camera" or v in self.actors or v in self.p.get("props", {}))
                require(ok and v != aid, f"acting.{aid}.look: unknown target {v!r}")
            else:
                rig_id = self.actors[aid]["rig"].id
                require(self.lib is not None, f"acting.{aid}.{name}: hand poses need library/asset_manifest.json")
                self.lib.hand_pose(rig_id, name.split(".", 1)[1], v)   # raises for unknown or missing-art poses

    def _validate_reach(self, aid, name, keys):
        side = name.split(".", 1)[1]
        require(side in ("r", "l"), f"acting.{aid}.{name}: reach.r or reach.l")
        check_step_track(keys, f"acting.{aid}.{name}", self.duration, lambda v: True, "a target")
        arm_geometry(self.actors[aid]["rig"], side)      # refuses rigs without the arm bones or the palm socket
        for k in keys:
            v = k[1]
            ok = v is None or (isinstance(v, list) and len(v) == 2 and all(number(x) and math.isfinite(float(x)) for x in v)) or \
                (isinstance(v, str) and v.startswith("prop:") and v[5:] in self.p.get("props", {}))
            require(ok, f"acting.{aid}.{name}: target must be null (let go), a world [x, y] or 'prop:<id>', not {v!r}")

    def _validate_expression(self, aid, keys):
        rig = self.actors[aid]["rig"]
        faces = rig.slots().get("face", [])
        check_step_track(keys, f"acting.{aid}.face.expression", self.duration, lambda v: v is None or isinstance(v, str), "a name or null")
        for k in keys:
            require(k[1] is None or k[1] in faces, f"acting.{aid}.face.expression: {rig.id} has no drawn expression {k[1]!r} "
                                                   f"(drawn: {faces or 'none'})")

    def expression(self, aid, t):
        keys = self.acting.get(aid, {}).get("face.expression")
        if not keys:
            return None
        prev, cur, u = self._track_at(keys, t, 1.0 / self.fps)
        return cur

    def hand_swaps(self, aid, t) -> dict:
        """Drawing substitutions for hand poses that have art (switch half-way through the pose blend)."""
        out = {}
        rig_id = self.actors[aid]["rig"].id
        if self.lib is None:
            return out
        for name, keys in self.acting.get(aid, {}).items():
            if not name.startswith("hand."):
                continue
            side = name.split(".", 1)[1]
            prev, cur, u = self._track_at(keys, t, 0.18)
            pose = self.lib.character(rig_id)["hands"][side][cur if u >= 0.5 else prev]
            out[f"hand.{side}"] = pose.get("swap")
        return out

    @staticmethod
    def _track_at(keys, t, blend):
        """(previous value, current value, eased mix 0..1) for a step track with a short transition."""
        prev, cur, t0 = keys[0][1], keys[0][1], keys[0][0]
        for k in keys:
            if k[0] <= t:
                prev, cur, t0 = cur, k[1], k[0]
        u = 1.0 if t < keys[0][0] else min(1.0, max(0.0, (t - t0) / blend))
        return prev, cur, u * u * (3 - 2 * u)

    def _look_point(self, target, t):
        if target == "camera":
            return None
        if isinstance(target, list):
            return np.asarray(target, np.float32)
        if target in self.actors:
            b = self.actors[target]
            rig = b["rig"]
            return apply(self.place(target, t), self._eyes[target])
        st = self.prop_state(target, t)
        return None if st is None else np.asarray(st["pos"], np.float32)

    def _gaze_to(self, aid, target, t):
        a = self.actors[aid]
        eye = apply(self.place(aid, t), self._eyes[aid])
        p = self._look_point(target, t)
        if p is None:
            return 0.0, 0.0
        d = p - eye
        reach = float(a.get("look_reach", 26.0))
        return float(np.clip(d[0] / reach, -1, 1)), float(np.clip(d[1] / reach, -0.7, 0.8))

    def gaze(self, aid, t):
        keys = self.acting.get(aid, {})
        gx, gy = curve_at(keys.get("gaze.x", []), t), curve_at(keys.get("gaze.y", []), t)
        if "look" in keys:
            prev, cur, u = self._track_at(keys["look"], t, 0.12)    # eyes lead: a quick saccade
            a0, a1 = self._gaze_to(aid, prev, t), self._gaze_to(aid, cur, t)
            gx += a0[0] + (a1[0] - a0[0]) * u
            gy += a0[1] + (a1[1] - a0[1]) * u
        return gx * (1.0 if self.facing(aid, t) > 0 else -1.0), gy

    def _reach(self, aid: str, side: str, ch: dict, t: float, keys) -> dict:
        """Arm channels putting the palm socket on the reach target (world point or a prop), blended in and out."""
        a = self.actors[aid]
        prev, cur, u = self._track_at(keys, t, float(a.get("reach_blend", 0.4)))
        place = self.place(aid, t)
        names = [f"{j}_{side}.rot" for j in ("shoulder", "elbow", "wrist")]

        def solve(v):
            if v is None:
                return None
            if isinstance(v, str):
                key = (aid, v)
                require(key not in self._busy, f"acting.{aid}.reach.{side}: {v} is carried by {aid} itself; reach for a point or another actor's prop")
                self._busy.add(key)
                try:
                    st = self.prop_state(v[5:], t)
                finally:
                    self._busy.discard(key)
                require(st is not None, f"acting.{aid}.reach.{side}: {v} is not on screen at t={t:.2f}")
                v = st["pos"]
            return reach_arm(a["rig"], side, ch, place, v)

        s0, s1 = solve(prev), solve(cur)
        out = {}
        for c in names:
            base = ch.get(c, 0.0)
            v0 = base if s0 is None else s0[c]
            v1 = base if s1 is None else s1[c]
            out[c] = v0 + (v1 - v0) * u
        return out

    def hand_channels(self, aid, t) -> dict:
        out = {}
        rig_id = self.actors[aid]["rig"].id
        for name, keys in self.acting.get(aid, {}).items():
            if not name.startswith("hand."):
                continue
            side = name.split(".", 1)[1]
            prev, cur, u = self._track_at(keys, t, 0.18)
            c0, c1 = self.lib.hand_pose(rig_id, side, prev), self.lib.hand_pose(rig_id, side, cur)
            for c in set(c0) | set(c1):
                out[c] = out.get(c, 0.0) + c0.get(c, 0.0) + (c1.get(c, 0.0) - c0.get(c, 0.0)) * u
        return out

    # ---------- secondary motion ----------
    def _simulate_secondary(self):
        n = int(round(self.duration * self.fps)) + 1
        for aid, a in self.actors.items():
            rig = a["rig"]
            if not rig.m.get("chains"):
                continue
            require(self.lib is not None, f"{aid}: secondary-motion chains need library/asset_manifest.json materials")
            chains = chains_from_manifest(rig.m, self.lib.materials)
            s = a["height"] / rig.height_px
            fx = float(rig.foot[0])
            res = simulate(chains, lambda t, aid=aid: rig.pose(self.channels(aid, t, secondary=False, face=False)[0]), self.wind,
                           lambda p, a=a: a["x"] + (p[0] - fx) * s, self.fps, n)
            self._sec[aid] = res["angles"]
            self.secondary_stats[aid] = res["stats"]

    def secondary_at(self, aid, t) -> dict:
        tab = self._sec.get(aid)
        if not tab:
            return {}
        f = t * self.fps
        i = int(math.floor(f))
        u = f - i
        out = {}
        for b, arr in tab.items():
            i0 = min(max(i, 0), len(arr) - 1)
            i1 = min(i0 + 1, len(arr) - 1)
            out[b] = float(arr[i0] * (1 - u) + arr[i1] * u)
        return out

    # ---------- voice ----------
    def record(self, engine):
        self.takes = []
        seen = set()
        last_end = {}
        for d in self.p["dialogue"]:
            require(d["id"] not in seen, f"duplicate line id {d['id']}")
            seen.add(d["id"])
            a = self.actors.get(d["actor"])
            require(a is not None and "voice" in a, f"line {d['id']}: speaker {d['actor']} has no voice profile")
            take = engine.record(d["id"], d["text"], a["voice"], lipsync=True)
            require(take.cues, f"line {d['id']}: no aligned mouth cues")
            x, sr = audio.read_wav(take.audio)
            start = float(d["start"])
            require(start >= last_end.get(d["actor"], 0.0) - 1e-6, f"line {d['id']} overlaps the speaker's previous line")
            require(start + take.duration <= self.duration + 1e-6, f"line {d['id']} runs past the end of the scene")
            last_end[d["actor"]] = start + take.duration
            self.takes.append(Take(d["actor"], start, take.duration, take.cues, energy_envelope(x, sr, self.fps), take.audio, d["id"], d["text"]))

    def mouth(self, aid: str, t: float) -> tuple[str, dict, float]:
        """(viseme, mouth params, energy) for an actor; rest unless they are the speaker."""
        tt = t + LEAD
        for tk in self.takes:
            if tk.actor == aid and tk.start <= tt < tk.start + tk.duration:
                local = tt - tk.start
                prev, cur, c0 = "X", "X", 0.0
                for c in tk.cues:
                    if c["start"] <= local < c["end"]:
                        cur, c0 = c["value"], c["start"]
                        break
                    prev = c["value"]
                u = (local - c0) / EASE_IN
                e = float(tk.energy[min(len(tk.energy) - 1, int(local * self.fps))]) if len(tk.energy) else 0.0
                return cur, mouth_for(cur, prev, u), e
        return "X", mouth_for("X"), 0.0

    # ---------- acting ----------
    def _blink_times(self, aid):
        rng = np.random.default_rng(stable_seed(aid))
        out, t = [], rng.uniform(0.6, 1.8)
        while t < self.duration:
            out.append(t)
            t += rng.uniform(2.2, 4.8)
        extra = self.p["actors"][aid].get("blinks", [])
        return sorted(out + list(extra))

    def _plan_walks(self):
        """Walks (``actors.<id>.walks``) move an actor along the ground on planted feet: the root follows the feet
        (see studio/locomotion.py) and the leg bones are solved by IK. Needs a rig with legs; y stays constant."""
        self.walks: dict[str, list] = {}
        self._leg_geo: dict[str, dict] = {}
        for aid, a in self.actors.items():
            specs = a.get("walks")
            if specs is None:
                continue
            rig = a["rig"]
            require(isinstance(specs, list) and specs, f"actor {aid}: walks must be a non-empty list")
            bones = rig.m["bones"]
            need = [f"{j}_{f}" for j in ("thigh", "knee", "ankle") for f in FEET]
            missing = [n for n in need if n not in bones]
            require(not missing, f"actor {aid}: {rig.id} has no articulated legs (missing bones {missing}); "
                                 f"a standing drawing is never slid along the ground as a walk")
            self._leg_geo[aid] = {f: LegGeometry(*(tuple(map(float, bones[f"{j}_{f}"]["pivot"])) for j in ("thigh", "knee", "ankle")))
                                  for f in FEET}
            hm = float(a.get("height_m", 1.6))
            ppm = self.ground.px_per_m(float(a["y"])) if getattr(self, "ground", None) is not None else None
            walks, x = [], float(a["x"])
            for i, sp in enumerate(specs):
                where = f"actor {aid}.walks[{i}]"
                require(isinstance(sp, dict), f"{where} must be an object")
                step_m = float(sp.get("step_m", 0.34 * hm))
                if ppm is None:
                    require(number(sp.get("step_px")), f"{where}: give step_px (or a calibrated location.scale and step_m)")
                    step_px = float(sp["step_px"])
                else:
                    step_px = step_m * ppm
                w = plan_walk(dict(sp, x0=sp.get("x0", x)), step_px, where)
                require(not walks or w.t0 >= walks[-1].end - 1e-6, f"{where}: starts before the previous walk ends")
                require(w.end <= self.duration + 1e-6, f"{where}: the last footfall ({w.end:.2f}s) is after the scene ends")
                walks.append(w)
                x = w.x1
            self.walks[aid] = walks

    def facing(self, aid: str, t: float) -> float:
        """+1 facing as drawn (screen right), -1 mirrored (labelled interim), squashed through a turn between."""
        keys = self.acting.get(aid, {}).get("facing")
        if not keys:
            return 1.0
        prev, cur, u = self._track_at(keys, t, float(self.actors[aid].get("turn_time", 0.32)))
        s0, s1 = (1.0 if v == "right" else -1.0 for v in (prev, cur))
        v = s0 + (s1 - s0) * u
        return math.copysign(max(0.14, abs(v)), v) if s0 != s1 else s0

    def place(self, aid: str, t: float) -> np.ndarray:
        a = self.actors[aid]
        return a["rig"].placement(*self.pos(aid, t), a["height"], self.facing(aid, t))

    def pos(self, aid: str, t: float) -> tuple[float, float]:
        """Where the actor's feet are at time t (world px); constant unless it has walks."""
        a = self.actors[aid]
        walks = self.walks.get(aid)
        return (position_at(walks, float(a["x"]), t) if walks else float(a["x"]), float(a["y"]))

    def _apply_world_scale(self):
        """Metric actors on a calibrated plate: screen height follows from height_m and where the feet stand.
        A plan either calibrates its location (``location.scale``) and gives physical heights, or uses the legacy
        pixel ``height`` everywhere; mixing them is refused so a scene cannot be half calibrated."""
        spec = self.p["location"].get("scale")
        self.scale_report = None
        if spec is None:
            for aid, a in self.actors.items():
                require("height_m" not in a, f"actor {aid}: height_m needs a calibrated location (location.scale)")
                require(number(a.get("height")), f"actor {aid}: height (px) required without location.scale")
            return
        prof = load_profile(self.root)
        self.ground = GroundScale(spec, prof)
        rep = self.ground.report()
        rep["actors"] = {}
        for aid, a in self.actors.items():
            require("height" not in a, f"actor {aid}: on a calibrated location give height_m (metres), not a pixel height")
            rig = a["rig"]
            rec = {}
            if self.lib is not None and rig.id in self.lib.d.get("characters", {}):
                c = self.lib.character(rig.id)
                rec = {k: c[k] for k in ("sex", "age_family", "age", "body_type", "height_m", "height_reason") if k in c}
            if "height_m" in a:   # a scene may only change a character's identity height as an explicit story override
                if "height_m" in rec and abs(float(a["height_m"]) - float(rec["height_m"])) > 1e-6:
                    require(isinstance(a.get("height_reason"), str) and a["height_reason"].strip(),
                            f"actor {aid}: height_m {a['height_m']} differs from {rig.id}'s {rec['height_m']} m; give height_reason")
                rec["height_m"] = a["height_m"]
                if "height_reason" in a:
                    rec["height_reason"] = a["height_reason"]
            require("height_m" in rec, f"actor {aid}: no physical height (height_m) for {rig.id} in the asset manifest or plan")
            rep["warnings"] += check_character(prof, aid, rec)
            stature = float(rig.m.get("stature_px", rig.height_px))
            require(0 < stature <= rig.height_px * 1.05, f"{rig.id}: stature_px must be positive and within the drawing")
            ppm = self.ground.px_per_m(float(a["y"]))
            a["height"] = float(rec["height_m"]) * ppm * rig.height_px / stature
            rep["actors"][aid] = {"rig": rig.id, "height_m": float(rec["height_m"]), "ground_y": a["y"], "px_per_m": round(ppm, 3),
                                  "stature_px": round(float(rec["height_m"]) * ppm, 2), "drawing_px": round(a["height"], 2)}
            if "stature_px" not in rig.m:
                rep["warnings"].append(f"{rig.id}: no stature_px (sole to crown); using the full drawing height")
        self.scale_report = rep

    def channels(self, aid: str, t: float, secondary: bool = True, face: bool = True) -> tuple[dict, FaceState, float]:
        a = self.actors[aid]
        keys = self.acting.get(aid, {})
        ch = {c: curve_at(k, t) for c, k in keys.items() if "." in c and not c.startswith(("face.", "gaze.", "hand.", "reach."))}
        for c, v in clip_channels(self.clips.get(aid, []), t).items():
            ch[c] = ch.get(c, 0.0) + v
        for c, v in self.hand_channels(aid, t).items():
            ch[c] = ch.get(c, 0.0) + v
        reached: set = set()     # channels solved by reach IK: contact outranks the calibrated pose range
        for side in ("r", "l"):
            rk = self.acting.get(aid, {}).get(f"reach.{side}")
            if rk:
                got = self._reach(aid, side, ch, t, rk)
                ch.update(got)
                reached.update(got)
        if aid in self.walks:
            a_ = self.actors[aid]
            s_ = a_["height"] / a_["rig"].height_px
            hp = tuple(map(float, a_["rig"].m["bones"]["hips"]["pivot"]))
            for w in self.walks[aid]:
                for c, v in walk_channels(w, t, self._leg_geo[aid], hp, s_, skirt="skirt_l" in a_["rig"].m["bones"]).items():
                    ch[c] = ch.get(c, 0.0) + v
        if "weight" in keys:
            # weight onto the leading (+) or back (-) leg: hips travel, chest and head counter-balance; feet stay planted
            w = curve_at(keys["weight"], t)
            ch["hips.x"] = ch.get("hips.x", 0.0) + 5.0 * w
            ch["hips.rot"] = ch.get("hips.rot", 0.0) - 1.1 * w
            ch["chest.rot"] = ch.get("chest.rot", 0.0) + 1.8 * w
            ch["head.rot"] = ch.get("head.rot", 0.0) - 0.8 * w
        rng_phase = (stable_seed(aid) % 1000) / 1000 * 6.28
        # breathing and idle weight shift (never touching the planted root/feet)
        breath = math.sin(2 * math.pi * t / 3.7 + rng_phase)
        ch["chest.sy"] = ch.get("chest.sy", 1.0) * (1 + 0.006 * breath)
        ch["chest.rot"] = ch.get("chest.rot", 0.0) + 0.35 * breath
        ch["hips.rot"] = ch.get("hips.rot", 0.0) + 0.5 * math.sin(2 * math.pi * t / 5.9 + rng_phase * 1.7)
        ch["head.rot"] = ch.get("head.rot", 0.0) + 0.6 * math.sin(2 * math.pi * t / 4.3 + rng_phase * 0.7)
        vis, mouth, energy = self.mouth(aid, t)
        # speech accents: the head rides the syllable energy a little
        ch["head.rot"] += 1.4 * (energy - 0.35) * (1 if vis != "X" else 0)
        ch["jaw.y"] = ch.get("jaw.y", 0.0) + mouth["open"] * float(a.get("jaw_drop", 5.0))
        if aid in self.limits:   # the combined pose (acting, clips, hands, weight) stays inside the calibrated range
            ch, hit = clamp_to_limits(ch, {c: v for c, v in self.limits[aid].items() if c not in reached})
            for c in hit:
                self.limit_hits.setdefault(aid, {}).setdefault(c, set()).add(round(t * self.fps))
        blink = 0.0
        for b in self._blinks[aid]:
            d = t - b
            if 0 <= d < 0.20:
                blink = max(blink, 1 - abs(d - 0.07) / 0.13 if d > 0.07 else d / 0.07)
        blink = max(blink, curve_at(keys.get("face.blink", []), t, 0.0))
        if secondary:
            for b, deg in self.secondary_at(aid, t).items():
                ch[f"{b}.rot"] = ch.get(f"{b}.rot", 0.0) + deg
        if not face:      # pose only (props, secondary-motion sampling): eye lines are not needed
            return ch, FaceState(), energy
        face = FaceState(
            blink=min(1.0, blink),
            gaze=self.gaze(aid, t),
            worry=curve_at(keys.get("face.worry", []), t), raise_=curve_at(keys.get("face.raise", []), t),
            smile=curve_at(keys.get("face.smile", []), t), mouth=mouth,
            art_mouth=vis == "X" and (curve_at(keys.get("face.art_mouth", []), t) > 0.5 or
                                      bool(a["rig"].swaps.get(self.expression(aid, t) or "", {}).get("own_mouth"))),
            squint=curve_at(keys.get("face.squint", []), t), expression=self.expression(aid, t))
        for c, v in clip_face(self.clips.get(aid, []), t).items():
            setattr(face, c, getattr(face, c) + v)
        return ch, face, energy

    # ---------- props ----------
    def _prepare_props(self):
        self.props = {}
        for pid, spec in self.p.get("props", {}).items():
            src = self.pack / spec["source"]
            require(src.is_file() and sha256(src) == spec["sha256"], f"prop {pid}: approved source art missing or changed")
            im = np.array(Image.open(src).convert("RGBA"))
            if self.derived is not None and (self.derived / spec["source"]).is_file():
                up = np.array(Image.open(self.derived / spec["source"]).convert("RGBA"))
                if up.shape[1] % im.shape[1] == 0:
                    k = up.shape[1] // im.shape[1]
                    if "crop" in spec:
                        x0, y0, x1, y1 = spec["crop"]
                        im = up[y0 * k:y1 * k, x0 * k:x1 * k]
                    else:
                        im = up
                elif "crop" in spec:
                    x0, y0, x1, y1 = spec["crop"]
                    im = im[y0:y1, x0:x1]
            elif "crop" in spec:
                x0, y0, x1, y1 = spec["crop"]
                im = im[y0:y1, x0:x1]
            if "keep" in spec:          # polygon in crop coords (art px) selecting the prop's pixels
                kk = im.shape[1] / (spec["crop"][2] - spec["crop"][0])
                m = np.zeros(im.shape[:2], np.uint8)
                cv2.fillPoly(m, [np.round(np.asarray(spec["keep"], np.float32) * kk).astype(np.int32)], 255, cv2.LINE_AA)
                im = im.copy()
                im[:, :, 3] = np.minimum(im[:, :, 3], m)
            ys, xs = np.nonzero(im[:, :, 3] > 8)
            im = im[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            if spec.get("rotate"):
                im = np.array(Image.fromarray(im).rotate(spec["rotate"], Image.Resampling.BICUBIC, expand=True))
            a = im[:, :, 3:4].astype(np.float32) / 255
            pm = np.dstack([im[:, :, :3] * a / 255, a]).astype(np.float32)
            levels = [pm]
            for _ in range(3):
                levels.append(cv2.pyrDown(levels[-1]))
            self.props[pid] = dict(spec, levels=levels, wpx=im.shape[1], events=sorted(spec["events"], key=lambda e: e["t"]))
        self._prop_state_cache = {}

    def prop_state(self, pid: str, t: float) -> dict | None:
        """World position, angle (deg), scale and water clip state for a prop at time t."""
        pr = self.props[pid]
        ev = [e for e in pr["events"] if e["t"] <= t + 1e-9]
        if not ev:
            return None
        e = ev[-1]
        kind = e["type"]
        if kind == "hide":
            return None
        if kind == "attach":
            p, ang = self.socket_world(e["actor"], e["socket"], t)
            return dict(pos=p, angle=(0.0 if e.get("upright") else ang) + e.get("angle", 0.0), under=None)
        if kind == "handoff":
            # carried at the giver's palm, travels between the two palms while both hands meet, then carried by the
            # receiver; ownership changes when the move ends. The hands must actually meet (QC: handoff_report).
            g, rc = e["from"], e["to"]
            u = min(1.0, max(0.0, (t - e["t"]) / e["duration"]))
            u = u * u * (3 - 2 * u)
            p0, a0 = self.socket_world(g["actor"], g["socket"], t)
            p1, a1 = self.socket_world(rc["actor"], rc["socket"], t)
            ang0 = (0.0 if e.get("upright") else a0) + g.get("angle", e.get("angle", 0.0))
            ang1 = (0.0 if e.get("upright") else a1) + rc.get("angle", e.get("angle", 0.0))
            return dict(pos=p0 + (p1 - p0) * u, angle=ang0 + (ang1 - ang0) * u, under=None)
        if kind == "throw":
            t0 = e["t"]
            # start exactly where the grip socket was at release
            start = self._release(pid, t0)
            u = min(1.0, (t - t0) / e["duration"])
            to = np.asarray(e["to"], np.float32)
            pos = start["pos"] + (to - start["pos"]) * u + np.array([0, -e.get("arc", 40) * 4 * u * (1 - u)], np.float32)
            return dict(pos=pos, angle=start["angle"] + e.get("spin", 0) * u, under=None, scale=1 - e.get("shrink", 0.0) * u)
        if kind in ("float", "sunk", "rise"):
            at = np.asarray(e.get("at", self._landing(pid, e["t"])), np.float32)
            bob = math.sin((t - e["t"]) * 2.2) * e.get("bob", 0.6)
            ang = e.get("angle", 0.0) + math.sin((t - e["t"]) * 1.6) * e.get("rock", 2.0)
            if kind == "sunk":
                return None
            if kind == "rise":
                u = min(1.0, (t - e["t"]) / e["duration"])
                depth = e.get("depth", 14) * (1 - ease("out", u))
                return dict(pos=at + (0, depth + bob * u), angle=ang * u + e.get("tilt", 0) * (1 - u), under=at[1], scale=1.0)
            drift = np.asarray(e.get("drift", [0, 0]), np.float32) * (t - e["t"])
            return dict(pos=at + (0, bob) + drift, angle=ang, under=at[1] + e.get("waterline", 0.0) + drift[1], scale=1.0)
        return dict(pos=np.asarray(e.get("at", [0, 0]), np.float32), angle=e.get("angle", 0.0), under=None)

    def socket_world(self, aid: str, socket: str, t: float):
        """World position and angle of an actor's grip socket at time t (through its full posed channels)."""
        a = self.actors[aid]
        ch, _, _ = self.channels(aid, t, face=False)
        return a["rig"].socket(socket, a["rig"].pose(ch), self.place(aid, t))

    def _release(self, pid, t0):
        key = (pid, t0)
        if key not in self._prop_state_cache:
            self._prop_state_cache[key] = self.prop_state(pid, t0 - 1e-4)
        return self._prop_state_cache[key]

    def _landing(self, pid, t):
        prev = [e for e in self.props[pid]["events"] if e["t"] < t and e["type"] == "throw"]
        return prev[-1]["to"] if prev else [0, 0]

    def draw_prop(self, frame, pid, st, to_screen, scale_world):
        pr = self.props[pid]
        s = pr["length"] / pr["wpx"] * scale_world * st.get("scale", 1.0)     # screen px per prop px
        lvl = 0
        while lvl < 3 and s * (2 ** (lvl + 1)) <= 1.2:
            lvl += 1
        tex = pr["levels"][lvl]
        s *= 2 ** lvl
        h, w = tex.shape[:2]
        anchor = np.asarray(pr.get("anchor", [0.5, 0.5]), np.float32) * (w, h)
        c = apply(to_screen, st["pos"])
        R = cv2.getRotationMatrix2D((float(anchor[0]), float(anchor[1])), -st["angle"], s)
        R[:, 2] += c - anchor
        H, W = frame.shape[:2]
        x0, y0 = int(max(0, c[0] - (w + h) * s)), int(max(0, c[1] - (w + h) * s))
        x1, y1 = int(min(W, c[0] + (w + h) * s)), int(min(H, c[1] + (w + h) * s))
        if x1 <= x0 or y1 <= y0:
            return
        R[:, 2] -= (x0, y0)
        warped = cv2.warpAffine(tex, R, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderValue=0)
        a = warped[:, :, 3:4]
        rgb = warped[:, :, :3]
        if st.get("under") is not None:
            # below the waterline the prop is seen through water: tinted, faded and wobbling
            wl = apply(to_screen, (0, st["under"]))[1] - y0
            yy = np.arange(y1 - y0, dtype=np.float32)[:, None, None]
            below = np.clip((yy - wl) / 3.0, 0, 1)
            sub = 0.35 * (1 - np.clip((yy - wl) / (40 * s * 4), 0, 0.6))
            water = np.float32([0.18, 0.42, 0.55])
            rgb = rgb * (1 - below) + (rgb * 0.45 + water * a * 0.55) * below * sub / 0.35 * 0.6
            a = a * (1 - below) + a * below * sub
        region = frame[y0:y1, x0:x1]
        region *= 1 - a
        region += rgb


# ---------------------------------------------------------------- effects
def _ellipse_layer(shape, c, axes, thick, alpha):
    m = np.zeros(shape, np.uint8)
    cv2.ellipse(m, (int(c[0] * 16), int(c[1] * 16)), (max(1, int(axes[0] * 16)), max(1, int(axes[1] * 16))), 0, 0, 360, 255,
                -1 if thick < 0 else max(1, int(thick)), cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255 * alpha


def draw_water_fx(frame, fx_list, t, to_screen, s):
    H, W = frame.shape[:2]
    for fx in fx_list:
        dt = t - fx["t"]
        c = apply(to_screen, fx["at"])
        if fx["type"] == "rings" and 0 <= dt < fx.get("life", 3.0):
            for j in range(fx.get("count", 4)):
                q = dt - j * 0.35 + fx.get("age", 0.0)
                life = fx.get("ring_life", 2.6)
                if 0 <= q < life:
                    r = (2.5 + fx.get("speed", 11) * q) * s
                    fade = (1 - q / life) ** 1.5 * fx.get("strength", 1.0)
                    light = _ellipse_layer((H, W), c, (r, r * 0.26), max(2.0, 0.55 * s), 0.8 * fade)
                    dark = _ellipse_layer((H, W), c + (0, 0.35 * s), (r * 0.97, r * 0.25), max(1.5, 0.5 * s), 0.28 * fade)
                    frame *= 1 - dark[:, :, None] * 0.5
                    frame += light[:, :, None] * (np.float32([0.92, 0.97, 1.0]) - frame) * 0.9
        if fx["type"] == "splash" and 0 <= dt < 1.2:
            rng = np.random.default_rng(int(fx["t"] * 1000))
            n = fx.get("drops", 26)
            ang = rng.uniform(-1.25, 1.25, n)
            spd = rng.uniform(18, 40, n) * fx.get("size", 1.0)
            size = rng.uniform(0.55, 1.25, n)
            lay = np.zeros((H, W), np.uint8)
            hl = np.zeros((H, W), np.uint8)
            g = 70.0
            for a_, v_, z_ in zip(ang, spd, size):
                x = c[0] + math.sin(a_) * v_ * dt * s * 0.55
                y = c[1] - (math.cos(a_) * v_ * dt - 0.5 * g * dt * dt) * s * 0.55
                if y > c[1] + 1.5 * s:
                    continue
                rr = z_ * s * 0.75 * fx.get("size", 1.0) * (1 - dt / 1.4)
                if rr < 0.4:
                    continue
                vy = -(math.cos(a_) * v_ - g * dt)
                stretch = 1 + min(1.2, abs(vy) / 30)
                cv2.ellipse(lay, (int(x * 16), int(y * 16)), (int(rr * 16), int(rr * stretch * 16)), 0,
                            0, 360, 255, -1, cv2.LINE_AA, shift=4)
                cv2.circle(hl, (int((x - rr * 0.3) * 16), int((y - rr * 0.4) * 16)), max(1, int(rr * 0.35 * 16)), 255, -1, cv2.LINE_AA, shift=4)
            # crown: a short-lived column of white water
            if dt < 0.45:
                hcol = max(0.0, 1 - (dt / 0.45 - 0.5) ** 2 * 4) * 13 * s * fx.get("size", 1.0)
                wcol = 2.6 * s * fx.get("size", 1.0)
                for kk in range(9):
                    f = kk / 8
                    rx = wcol * (1 - 0.75 * f) * 0.62
                    jx = rng.uniform(-0.35, 0.35) * wcol
                    cy_ = c[1] - hcol * f * 0.92
                    cv2.ellipse(lay, (int((c[0] + jx * f) * 16), int(cy_ * 16)), (int(rx * 16), int(rx * 1.25 * 16)), 0, 0, 360, 255, -1, cv2.LINE_AA, shift=4)
                # crown sheet at the base
                cv2.ellipse(lay, (int(c[0] * 16), int(c[1] * 16)), (int(wcol * 1.4 * 16), int(wcol * 0.45 * 16)), 0, 180, 360, 255, -1, cv2.LINE_AA, shift=4)
            L = lay.astype(np.float32)[:, :, None] / 255
            edge = (cv2.dilate(lay, np.ones((3, 3), np.uint8)).astype(np.float32)[:, :, None] / 255 - L).clip(0, 1)
            frame += edge * (np.float32([0.16, 0.38, 0.52]) - frame) * 0.55
            frame += L * (np.float32([0.93, 0.97, 1.0]) - frame) * 0.95
            frame += (hl.astype(np.float32)[:, :, None] / 255) * (1 - frame) * 0.8
        if fx["type"] == "foam" and 0 <= dt < fx.get("life", 2.0):
            r = (3 + 4 * dt) * s
            fade = (1 - dt / fx.get("life", 2.0))
            lay = _ellipse_layer((H, W), c, (r, r * 0.25), -1, 0.35 * fade)
            lay = cv2.GaussianBlur(lay, (0, 0), 0.8 * s)
            frame += lay[:, :, None] * (np.float32([0.95, 0.98, 1.0]) - frame)


def contact_shadow(frame, c, rx, ry, strength=0.32):
    H, W = frame.shape[:2]
    pad = int(rx * 2.2 + 4)
    x0, y0, x1, y1 = int(c[0] - pad), int(c[1] - pad), int(c[0] + pad), int(c[1] + pad)
    x0c, y0c, x1c, y1c = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    m = np.zeros((y1 - y0, x1 - x0), np.float32)
    cv2.ellipse(m, (pad, pad), (int(rx), max(1, int(ry))), 0, 0, 360, 1.0, -1)
    m = cv2.GaussianBlur(m, (0, 0), max(1.0, ry * 0.6))[y0c - y0:y1c - y0, x0c - x0:x1c - x0]
    frame[y0c:y1c, x0c:x1c] *= (1 - strength * m)[:, :, None]


# ---------------------------------------------------------------- camera
def _cam_matrix(scene: Scene, cx: float, cy: float, h: float) -> np.ndarray:
    Wo, Ho = scene.size
    world = scene.loc.world
    h = min(float(h), float(world[1]), float(world[0]) * Ho / Wo)
    w = h * Wo / Ho
    cx = float(np.clip(cx, w / 2, world[0] - w / 2))
    cy = float(np.clip(cy, h / 2, world[1] - h / 2))
    s = Ho / h
    return affine(np.eye(2, dtype=np.float32) * s, np.array([Wo / 2 - s * cx, Ho / 2 - s * cy], np.float32))


def layer_camera(scene: Scene, t: float, depth: float) -> np.ndarray:
    """Inverse camera for a depth plane. Within a shot a plane at ``depth`` travels ``depth`` times the
    camera's move and zooms by the zoom ratio to the power ``depth``; at each cut all planes realign, so a
    cut never reveals more than the shot's own move."""
    shot = next((s for s in scene.p["shots"] if s["start"] <= t < s["end"]), scene.p["shots"][-1])
    a, b = np.asarray(shot["from"], np.float64), np.asarray(shot.get("to", shot["from"]), np.float64)
    u = ease(shot.get("ease", "ease"), (t - shot["start"]) / (shot["end"] - shot["start"]))
    c = a + (b - a) * u
    cx, cy = a[:2] + (c[:2] - a[:2]) * depth
    h = a[2] * (c[2] / a[2]) ** depth
    return cv2.invertAffineTransform(_cam_matrix(scene, cx, cy, h))


def camera(scene: Scene, t: float) -> tuple[np.ndarray, dict]:
    shot = next((s for s in scene.p["shots"] if s["start"] <= t < s["end"]), scene.p["shots"][-1])
    a, b = np.asarray(shot["from"], np.float32), np.asarray(shot.get("to", shot["from"]), np.float32)
    u = ease(shot.get("ease", "ease"), (t - shot["start"]) / (shot["end"] - shot["start"]))
    cx, cy, h = a + (b - a) * u
    Wo, Ho = scene.size
    world = scene.loc.world
    h = min(float(h), float(world[1]), float(world[0]) * Ho / Wo)
    w = h * Wo / Ho
    # keep the frame inside the painted plate
    cx = float(np.clip(cx, w / 2, world[0] - w / 2))
    cy = float(np.clip(cy, h / 2, world[1] - h / 2))
    s = Ho / h
    M = affine(np.eye(2, dtype=np.float32) * s, np.array([Wo / 2 - s * cx, Ho / 2 - s * cy], np.float32))
    return M, shot


def grade(frame: np.ndarray) -> np.ndarray:
    H, W = frame.shape[:2]
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    v = ((xx / W - 0.5) ** 2 * 1.1 + (yy / H - 0.46) ** 2) * 1.0
    vign = 1 - 0.22 * np.clip(v, 0, 1)
    out = frame * vign[:, :, None]
    out = out * np.float32([1.02, 1.0, 0.97])
    return np.clip(out, 0, 1)


_VIGNETTE = {}


def render_frame(scene: Scene, i: int) -> np.ndarray:
    t = i / scene.fps
    M, shot = camera(scene, t)
    s = float(M[0, 0])
    inv = cv2.invertAffineTransform(M)
    lcam = lambda depth: layer_camera(scene, t, depth)
    frame = scene.loc.render(inv, scene.size, t, blur=shot.get("dof", 0.0), layer_cam=lcam)
    fx = scene.p.get("effects", [])
    # depth order: things farther away (smaller ground y) first
    items = []
    for pid in scene.props:
        st = scene.prop_state(pid, t)
        if st is not None:
            # props in the water sit at their waterline depth; carried/thrown props draw in front
            depth = st["pos"][1] if st.get("under") is not None else scene.props[pid].get("depth", 1e9)
            items.append((depth, "prop", pid, st))
    for aid, a in scene.actors.items():
        items.append((a["y"], "actor", aid, None))
    draw_water_fx(frame, [f for f in fx if f.get("layer", "back") == "back"], t, M, s)
    for depth, kind, key, st in sorted(items, key=lambda q: q[0]):
        if kind == "prop":
            scene.draw_prop(frame, key, st, M, s)
            continue
        a = scene.actors[key]
        rig: RasterCharacter = a["rig"]
        ch, face, _ = scene.channels(key, t)
        ax, ay = scene.pos(key, t)
        place = scene.place(key, t)
        foot = apply(M, (ax, ay))
        contact_shadow(frame, foot + (0, 0.5 * s), a["height"] * 0.24 * s, a["height"] * 0.035 * s, a.get("shadow", 0.3))
        tint = np.asarray(a.get("tint", [1.0, 0.985, 0.95]), np.float32)
        rig.draw(frame, compose(M, place), ch, face, tint=tint, swaps=scene.hand_swaps(key, t))
    draw_water_fx(frame, [f for f in fx if f.get("layer") == "front"], t, M, s)
    scene.loc.render(inv, scene.size, t, blur=shot.get("fg_dof", shot.get("dof", 0.0)), layer_cam=lcam, front=True, frame=frame)
    frame = grade(frame)
    return np.uint8(np.round(frame * 255))


# ---------------------------------------------------------------- whole render
_SCENE = None


def _work(i):
    return i, render_frame(_SCENE, i).tobytes()


def render(scene: Scene, out: Path, workers: int = 4, frames: list[int] | None = None, audio_only: bool = False) -> dict:
    require(frames is None and not audio_only, "partial raster output is not supported by this full-film renderer")
    require(scene.takes or not scene.p.get("dialogue"), "voiced raster output requires recorded dialogue")
    global _SCENE
    _SCENE = scene
    out.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(scene.duration * scene.fps))
    idx = frames if frames is not None else list(range(n))
    Wo, Ho = scene.size
    t0 = time.time()
    tmp = out.with_suffix(".video.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{Wo}x{Ho}", "-r", str(scene.fps), "-i", "-",
           "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    ctx = mp.get_context("fork")
    with ctx.Pool(workers) as pool:
        for i, buf in pool.imap(_work, idx, chunksize=2):
            proc.stdin.write(buf)
    proc.stdin.close()
    require(proc.wait() == 0, "video encode failed")
    render_s = time.time() - t0
    # audio
    dialogue = [{"audio": tk.audio, "start": tk.start} for tk in scene.takes]
    splashes = [f["t"] for f in scene.p.get("effects", []) if f["type"] == "splash"]
    wind_env = None
    if scene.wind is not None:
        # the wind bed follows the same gusts the picture shows (sampled where the actors stand)
        xs = [a["x"] for a in scene.actors.values()] or [0.0]
        tt = np.arange(int(round(scene.duration * audio.SR))) / audio.SR
        coarse = np.arange(0, scene.duration + 0.05, 0.02)
        env = np.mean([np.abs(scene.wind.envelope(coarse, x)) for x in xs], axis=0)
        wind_env = np.interp(tt, coarse, env)
    mix = audio.mix_scene(scene.duration, dialogue, scene.loc.ambience, [], splashes, seed=11, fade=0.35, wind_env=wind_env)
    rng = np.random.default_rng(3)
    for w in scene.p.get("sounds", []):
        j = int(w["t"] * audio.SR)
        if w["type"] == "whoosh":
            L = int(0.32 * audio.SR)
            u = np.arange(L) / audio.SR
            s = audio._noise(rng, L, 500, 3500) * np.sin(np.pi * u / 0.32) ** 2 * 0.05 * w.get("gain", 1.0)
        elif w["type"] == "plop":
            L = int(0.5 * audio.SR)
            u = np.arange(L) / audio.SR
            s = np.sin(2 * np.pi * (520 - 260 * u) * u) * np.exp(-u * 14) * 0.08 * w.get("gain", 1.0) + audio._noise(rng, L, 800, 5000) * np.exp(-u * 20) * 0.02
        else:
            continue
        s = s[:max(0, len(mix) - j)]
        mix[j:j + len(s)] += s
    raw = out.with_suffix(".mix.wav")
    audio.write_wav(raw, mix)
    mastered = out.with_suffix(".master.wav")
    loud = audio.loudnorm(raw, mastered)
    srt = out.with_suffix(".srt")
    srt.write_text(make_srt(scene))
    with tempfile.TemporaryDirectory(dir=out.parent) as export_dir:
        final = Path(export_dir) / "candidate.mp4"
        subs = ["-i", str(srt)] if scene.takes else []
        maps = ["-map", "2", "-c:s", "mov_text", "-metadata:s:s:0", "language=eng"] if scene.takes else []
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-i", str(mastered)] + subs +
                       ["-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"] + maps +
                       ["-movflags", "+faststart", str(final)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(final), "-f", "null", "-"], check=True)
        os.replace(final, out)
    for f in (tmp, raw):
        f.unlink(missing_ok=True)
    return {"render_seconds": round(render_s, 1), "frames": len(idx), "loudness_pass1": loud}


def make_srt(scene: Scene) -> str:
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    out = []
    for i, tk in enumerate(sorted(scene.takes, key=lambda q: q.start), 1):
        out.append(f"{i}\n{ts(tk.start)} --> {ts(tk.start + tk.duration)}\n{tk.text}\n")
    return "\n".join(out)


def locomotion_report(scene: Scene) -> dict:
    """Measured from the posed rig, not from the plan: how far each planted foot slides on the ground, and how far it
    sinks into or floats above the ground line (world px and metres). A walk that slides its feet fails here."""
    rep = {}
    for aid, walks in scene.walks.items():
        a = scene.actors[aid]
        rig = a["rig"]
        ppm = scene.ground.px_per_m(float(a["y"])) if getattr(scene, "ground", None) is not None else None
        slip, height_err, steps, runs_n = 0.0, 0.0, 0, 0
        for w in walks:
            steps += w.n
            runs = {f: [[]] for f in FEET}
            for i in range(int(w.t0 * scene.fps), int(w.end * scene.fps) + 1):
                t = i / scene.fps
                g = gait_at(w, t)
                ch, _, _ = scene.channels(aid, t, secondary=False, face=False)
                G = rig.pose(ch)
                place = scene.place(aid, t)
                for f in FEET:
                    piv = np.asarray(rig.m["bones"][f"ankle_{f}"]["pivot"], np.float32)
                    pt = apply(compose(place, G[f"ankle_{f}"]), piv)
                    rest = apply(place, piv)
                    if g["swinging"] == f or not (w.t0 <= t <= w.end):
                        if runs[f][-1]:
                            runs[f].append([])
                    else:
                        runs[f][-1].append((float(pt[0]), float(pt[1] - rest[1])))
            for f in FEET:
                for r in runs[f]:
                    if len(r) > 1:
                        runs_n += 1
                        xs = [q[0] for q in r]
                        slip = max(slip, max(xs) - min(xs))
                        height_err = max(height_err, max(abs(q[1]) for q in r))
        rec = {"walks": len(walks), "steps": steps, "planted_intervals": runs_n,
               "max_stance_slip_world_px": round(slip, 3), "max_stance_height_error_world_px": round(height_err, 3)}
        if ppm:
            rec["max_stance_slip_m"] = round(slip / ppm, 4)
            rec["step_length_m"] = [round(w.step_px / ppm, 3) for w in walks]
        rep[aid] = rec
    return rep


def handoff_report(scene: Scene) -> dict:
    """Prop ownership transfers, measured on the posed rigs: how close the giver's and the receiver's palms are while
    the prop changes hands, and the largest frame-to-frame jump of the prop (a floating or snapping prop shows here)."""
    rep = {}
    for pid, pr in scene.props.items():
        for e in pr["events"]:
            if e["type"] != "handoff":
                continue
            n0, n1 = int(round(e["t"] * scene.fps)), int(round((e["t"] + e["duration"]) * scene.fps))
            gaps, jumps, last = [], [], None
            for i in range(n0 - 2, n1 + 3):
                t = i / scene.fps
                st = scene.prop_state(pid, t)
                if st is None:
                    continue
                if last is not None:
                    jumps.append(float(np.linalg.norm(st["pos"] - last)))
                last = st["pos"]
                if n0 <= i <= n1:
                    pg, _ = scene.socket_world(e["from"]["actor"], e["from"]["socket"], t)
                    pr_, _ = scene.socket_world(e["to"]["actor"], e["to"]["socket"], t)
                    gaps.append(float(np.linalg.norm(pg - pr_)))
            mid = gaps[len(gaps) // 2] if gaps else None
            rep[f"{pid}@{e['t']}"] = {"from": e["from"]["actor"], "to": e["to"]["actor"], "duration": e["duration"],
                                      "palm_gap_at_midpoint_px": round(mid, 2) if mid is not None else None,
                                      "min_palm_gap_px": round(min(gaps), 2) if gaps else None,
                                      "max_prop_step_px_per_frame": round(max(jumps), 2) if jumps else None}
    return rep


def qc(scene: Scene, out: Path) -> dict:
    """Frame-by-frame plumbing checks plus stream probes. Not artistic acceptance."""
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)],
                                      capture_output=True, text=True, check=True).stdout)
    dec = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(out), "-f", "null", "-"], capture_output=True, text=True)
    n = int(round(scene.duration * scene.fps))
    lips = {aid: {"speaking_frames": 0, "frames_matching_cue": 0, "non_rest_while_silent": 0} for aid in scene.actors}
    feet = {aid: 0.0 for aid in scene.actors}
    for i in range(n):
        t = i / scene.fps
        for aid, a in scene.actors.items():
            vis, _, _ = scene.mouth(aid, t)
            speaking = any(tk.actor == aid and tk.start <= t + LEAD < tk.start + tk.duration for tk in scene.takes)
            if speaking:
                lips[aid]["speaking_frames"] += 1
                tk = next(tk for tk in scene.takes if tk.actor == aid and tk.start <= t + LEAD < tk.start + tk.duration)
                local = t + LEAD - tk.start
                want = next((c["value"] for c in tk.cues if c["start"] <= local < c["end"]), "X")
                lips[aid]["frames_matching_cue"] += vis == want
            elif vis != "X":
                lips[aid]["non_rest_while_silent"] += 1
            ch, _, _ = scene.channels(aid, t)
            rig = a["rig"]
            G = rig.pose(ch)
            feet[aid] = max(feet[aid], float(np.linalg.norm(apply(G["root"], rig.foot) - rig.foot)))
    props = {}
    for pid, pr in scene.props.items():
        for e in pr["events"]:
            if e["type"] == "throw":
                before = scene.prop_state(pid, e["t"] - 1e-4)
                after = scene.prop_state(pid, e["t"] + 1e-4)
                land = scene.prop_state(pid, e["t"] + e["duration"] - 1e-4)
                props[pid] = {"release_jump_world_units": round(float(np.linalg.norm(before["pos"] - after["pos"])), 3),
                              "landing_error_world_units": round(float(np.linalg.norm(land["pos"] - np.asarray(e["to"]))), 3)}
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    return {
        "file": out.name, "decode_errors": dec.stderr.strip() or None,
        "video": {"codec": v["codec_name"], "width": v["width"], "height": v["height"], "fps": v["r_frame_rate"], "frames": int(v.get("nb_frames", 0)),
                  "duration": float(v["duration"])},
        "audio": {"codec": a["codec_name"], "sample_rate": int(a["sample_rate"]), "duration": float(a["duration"])},
        "loudness": audio.measure_loudness(out),
        "dialogue": [{"id": tk.line_id, "actor": tk.actor, "start": tk.start, "duration": round(tk.duration, 3), "cues": len(tk.cues),
                      "audio_sha256": sha256(tk.audio)} for tk in scene.takes],
        "lip_sync": lips,
        "max_root_motion_art_px": feet,
        "secondary_motion": scene.secondary_stats,
        "world_scale": scene.scale_report,
        "locomotion": locomotion_report(scene),
        "handoffs": handoff_report(scene),
        "mirrored_actors": {aid: a["mirror"]["reason"] for aid, a in scene.actors.items() if isinstance(a.get("mirror"), dict)},
        "pose_limit_frames": {aid: {c: len(fr) for c, fr in hits.items()} for aid, hits in scene.limit_hits.items()},
        "wind": scene.p.get("wind"),
        "props": props,
        "note": "Automated plumbing checks only. Artistic quality, lip accuracy and audibility need human review.",
    }


def main(argv=None):
    import argparse
    from .voice import VoiceEngine
    ap = argparse.ArgumentParser(description="Render a painted-art shot plan with real voices (Kokoro + Rhubarb).")
    ap.add_argument("plan", type=Path)
    ap.add_argument("--pack", type=Path, required=True, help="private asset pack 'assets' folder (approved art)")
    ap.add_argument("--derived", type=Path, help="derived (upscaled) art folder with upscale_manifest.json")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--kokoro", default="models/kokoro-v1.0.onnx")
    ap.add_argument("--voices", default="models/voices-v1.0.bin")
    ap.add_argument("--rhubarb", default="rhubarb")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--cache", type=Path, default=Path("build"))
    args = ap.parse_args(argv)
    engine = VoiceEngine(args.kokoro, args.voices, rhubarb=args.rhubarb, cache=args.cache / "voice")
    scene = Scene(args.plan, args.pack, args.derived, engine, cache=args.cache / "raster", root=Path.cwd())
    info = render(scene, args.out, workers=args.workers)
    report = qc(scene, args.out)
    report.update(info)
    args.out.with_suffix(".qc.json").write_text(json.dumps(report, indent=1, default=str))
    print(json.dumps({k: report[k] for k in ("video", "audio", "loudness", "lip_sync", "props", "render_seconds")}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
