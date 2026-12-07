"""Keyframed animation clips, easing, and additive layered blending.

Clips are reusable acting phrases (point, nod, shrug, chop, despair...).
They store *offsets* from the rest pose, so the same clip plays on any rig
with matching bone names, and several clips can overlap (e.g. a head nod
during a pointing gesture). Each segment chooses its own spacing, so
animators can author anticipation, overshoot, holds and slow-in/slow-out.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .geometry import smoothstep
from .validation import require, number, safe_id

EASES = {"linear", "ease", "in", "out", "hold", "overshoot", "settle"}
CHANNEL = re.compile(r"^[A-Za-z0-9_]+\.(rot|x|y)$|^face\.[a-z_]+$")


def ease(kind: str, u: float) -> float:
    u = max(0.0, min(1.0, u))
    if kind == "linear":
        return u
    if kind == "in":
        return u * u
    if kind == "out":
        return 1 - (1 - u) * (1 - u)
    if kind == "hold":
        return 0.0
    if kind == "overshoot":
        # back-out: passes ~8% beyond the target then settles onto it
        s = 1.4
        v = u - 1
        return 1 + v * v * ((s + 1) * v + s)
    if kind == "settle":
        # damped spring arrival for follow-through
        return 1 - math.exp(-6 * u) * math.cos(9 * u) if u < 1 else 1.0
    return smoothstep(u)


@dataclass
class Curve:
    keys: list[tuple[float, float, str]]

    @staticmethod
    def parse(raw, duration: float, where: str) -> "Curve":
        require(isinstance(raw, list) and raw, f"{where}: empty curve")
        keys = []
        for k in raw:
            require(isinstance(k, list) and 2 <= len(k) <= 3 and number(k[0]) and number(k[1]), f"{where}: invalid key {k!r}")
            e = k[2] if len(k) == 3 else "ease"
            require(e in EASES, f"{where}: unknown ease {e!r}")
            require(-1e-9 <= k[0] <= duration + 1e-9, f"{where}: key time outside clip")
            keys.append((float(k[0]), float(k[1]), e))
        require(all(a[0] < b[0] for a, b in zip(keys, keys[1:])), f"{where}: key times must increase")
        return Curve(keys)

    def at(self, t: float) -> float:
        k = self.keys
        if t <= k[0][0]:
            return k[0][1]
        for (t0, v0, e), (t1, v1, _) in zip(k, k[1:]):
            if t <= t1:
                return v0 + (v1 - v0) * ease(e, (t - t0) / (t1 - t0))
        return k[-1][1]


@dataclass
class Clip:
    name: str
    duration: float
    channels: dict[str, Curve]
    blend_in: float = 0.15
    blend_out: float = 0.25
    loop: bool = False
    description: str = ""

    @staticmethod
    def from_dict(d: dict) -> "Clip":
        name = d.get("name")
        require(safe_id(name), f"Invalid clip name {name!r}")
        dur = d.get("duration")
        require(number(dur) and dur > 0, f"{name}: invalid duration")
        chans = d.get("channels")
        require(isinstance(chans, dict) and chans, f"{name}: no channels")
        curves = {}
        for ch, raw in chans.items():
            require(CHANNEL.match(ch), f"{name}: invalid channel name {ch!r}")
            curves[ch] = Curve.parse(raw, dur, f"{name}.{ch}")
        bi, bo = d.get("blend_in", 0.15), d.get("blend_out", 0.25)
        require(number(bi) and number(bo) and bi >= 0 and bo >= 0, f"{name}: invalid blend times")
        return Clip(name, float(dur), curves, float(bi), float(bo), bool(d.get("loop", False)), d.get("description", ""))

    def sample(self, t: float) -> dict[str, float]:
        if self.loop:
            t = t % self.duration
        return {ch: c.at(t) for ch, c in self.channels.items()}


class ClipLibrary:
    def __init__(self, clips: dict[str, Clip] | None = None):
        self.clips = clips or {}

    @staticmethod
    def load_dir(path: str | Path) -> "ClipLibrary":
        lib = ClipLibrary()
        for f in sorted(Path(path).glob("*.json")):
            data = json.loads(f.read_text())
            for d in data if isinstance(data, list) else [data]:
                clip = Clip.from_dict(d)
                require(clip.name not in lib.clips, f"Duplicate clip {clip.name}")
                lib.clips[clip.name] = clip
        return lib

    def __getitem__(self, name: str) -> Clip:
        require(name in self.clips, f"Unknown clip {name!r}")
        return self.clips[name]

    def __contains__(self, name: str) -> bool:
        return name in self.clips


@dataclass
class ClipInstance:
    clip: Clip
    start: float
    end: float | None = None  # None: play once; later than clip end: hold the last pose
    speed: float = 1.0
    weight: float = 1.0

    @property
    def stop(self) -> float:
        return self.end if self.end is not None else self.start + self.clip.duration / self.speed

    def envelope(self, t: float) -> float:
        if t < self.start or t >= self.stop:
            return 0.0
        w = 1.0
        if self.clip.blend_in > 0:
            w = min(w, smoothstep((t - self.start) / self.clip.blend_in))
        if self.clip.blend_out > 0:
            w = min(w, smoothstep((self.stop - t) / self.clip.blend_out))
        return w * self.weight

    def sample(self, t: float) -> dict[str, float]:
        local = (t - self.start) * self.speed
        if not self.clip.loop:
            local = min(local, self.clip.duration)
        return self.clip.sample(local)


def blend(instances: list[ClipInstance], t: float, into: dict[str, float] | None = None) -> dict[str, float]:
    out = into if into is not None else {}
    for inst in instances:
        w = inst.envelope(t)
        if w <= 0:
            continue
        for ch, v in inst.sample(t).items():
            out[ch] = out.get(ch, 0.0) + v * w
    return out
