"""Anchored secondary motion: cloth panels, headband tails and hair locks.

This is deliberately *not* a cloth solver. Each free piece of costume or hair is a short
chain of deformation bones (two or three) whose first pivot is fixed to a body bone. Each
chain bone is a damped angular spring that is pushed by:

* the scene's shared ``Wind`` at the chain's world position;
* inertia: the anchor's acceleration (the body moving under the cloth);
* gravity follow: when the anchor rotates, the free end tends to keep hanging;
* follow-through: a child bone receives the reaction of its parent's angular acceleration,
  so ends lag behind roots.

The mesh skinning in ``raster_rig`` then bends the painted layer continuously. Roots stay
pinned because the first pivot is transformed by the parent bone only.

Determinism: the simulation runs at a fixed sub-step (``SUBSTEPS`` per frame) from a fixed
warm-up before ``t = 0``, in float64, sequentially, once per scene; frames then read the
precomputed table. The result therefore does not depend on frame order, worker count or
cache history.

Collision is handled as per-chain angle limits with a stiff soft stop: the limits are set
per chain in the rig manifest (for example, a headband tail may not swing into the face).
That is enough for small, art-directed motion and avoids interpenetration tests.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .validation import require, number

SUBSTEPS = 8          # per frame: 240 Hz at 30 fps
WARMUP = 2.5          # seconds simulated before t=0 with t=0 conditions held


@dataclass
class Material:
    name: str
    freq_hz: float          # natural swing frequency (lighter, shorter = higher)
    damping: float          # damping ratio (0.1 floaty .. 1 critically damped)
    wind_deg: float         # steady deflection in degrees per unit of perpendicular wind
    inertia: float = 1.0    # response to anchor acceleration (0..2)
    follow: float = 0.6     # 0: rigidly rotates with anchor, 1: keeps hanging when anchor tilts
    coupling: float = 0.5   # child reaction to parent's angular acceleration (follow-through)

    @property
    def k(self) -> float:
        return (2 * math.pi * self.freq_hz) ** 2

    @property
    def c(self) -> float:
        return 2 * self.damping * math.sqrt(self.k)


def material_from(name: str, spec: dict) -> Material:
    for key, lo, hi in (("freq_hz", 0.1, 8), ("damping", 0.02, 2), ("wind_deg", 0, 90), ("inertia", 0, 3), ("follow", 0, 1),
                        ("coupling", 0, 1)):
        if key in spec:
            require(number(spec[key]) and lo <= spec[key] <= hi, f"material {name}: {key} must be in {lo}..{hi}")
    for key in ("freq_hz", "damping", "wind_deg"):
        require(key in spec, f"material {name}: missing {key}")
    return Material(name, **{k: float(v) for k, v in spec.items() if k in Material.__dataclass_fields__ and k != "name"})


@dataclass
class Chain:
    name: str
    bones: list[str]
    anchor: str              # parent of the first chain bone (fixed attachment)
    points: np.ndarray       # pivots of each bone + tip, rest art px, shape (n+1, 2)
    material: Material
    limits: tuple[float, float]   # degrees, per bone (relative to its parent)
    weight: list[float]           # per-bone share of the material's wind response
    freq_scale: float = 1.0       # longer/shorter piece of the same material


def chains_from_manifest(manifest: dict, materials: dict[str, Material]) -> list[Chain]:
    out = []
    bones = manifest["bones"]
    used_names, used_bones = set(), set()
    for c in manifest.get("chains", []):
        name = c.get("name", "?")
        require(isinstance(name, str) and name and name not in used_names, "secondary chains need unique names")
        used_names.add(name)
        require(isinstance(c.get("bones"), list) and c["bones"], f"chain {name}: needs bones")
        for b in c["bones"]:
            require(isinstance(b, str) and b in bones and b not in used_bones, f"chain {name}: unknown or reused bone {b}")
            used_bones.add(b)
        for a, b in zip(c["bones"], c["bones"][1:]):
            require(bones[b].get("parent") == a, f"chain {name}: {b} must be a child of {a}")
        anchor = bones[c["bones"][0]].get("parent")
        require(anchor is not None, f"chain {name}: the first bone needs a body parent (the attachment)")
        require(c.get("material") in materials, f"chain {name}: unknown material {c.get('material')!r}")
        require(isinstance(c.get("tip"), list) and len(c["tip"]) == 2, f"chain {name}: needs a tip point")
        limits = c.get("limits", [-10, 10])
        require(isinstance(limits, (list, tuple)) and len(limits) == 2, f"chain {name}: expected two limits")
        lo, hi = limits
        require(number(lo) and number(hi) and lo < 0 < hi, f"chain {name}: limits must straddle 0")
        pts = np.array([bones[b]["pivot"] for b in c["bones"]] + [c["tip"]], np.float64)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        require(np.isfinite(pts).all() and np.all(seg > 2), f"chain {name}: bone lengths must be > 2 px")
        w = c.get("weights", [1.0] * len(c["bones"]))
        require(isinstance(w, list) and len(w) == len(c["bones"]) and all(number(v) and 0 <= v <= 4 for v in w), f"chain {name}: one finite weight 0..4 per bone")
        fs = c.get("freq_scale", 1.0)
        require(number(fs) and 0.25 <= fs <= 4, f"chain {name}: freq_scale must be 0.25..4")
        out.append(Chain(name, list(c["bones"]), anchor, pts, materials[c["material"]], (float(lo), float(hi)), [float(x) for x in w], float(fs)))
    return out


def _rot_deg(M) -> float:
    return math.degrees(math.atan2(float(M[1, 0]), float(M[0, 0])))


def _apply(M, p):
    return np.array([M[0, 0] * p[0] + M[0, 1] * p[1] + M[0, 2], M[1, 0] * p[0] + M[1, 1] * p[1] + M[1, 2]])


def simulate(chains: list[Chain], pose_at, wind, world_x_of, fps: int, n_frames: int) -> dict:
    """Return ``{"angles": {bone: np.ndarray(n_frames)}, "stats": {...}}``.

    ``pose_at(t)`` -> bone matrices (rest art px -> posed art px) *without* chain offsets.
    ``world_x_of(p)`` maps a posed art point to world x (for sampling the wind).
    """
    dt = 1.0 / (fps * SUBSTEPS)
    angles = {b: np.zeros(n_frames) for ch in chains for b in ch.bones}
    stats = {ch.name: {"max_abs_deg": 0.0, "limit_frames": 0} for ch in chains}
    if not chains or n_frames <= 0:
        return {"angles": angles, "stats": stats}
    th = {ch.name: np.zeros(len(ch.bones)) for ch in chains}
    om = {ch.name: np.zeros(len(ch.bones)) for ch in chains}
    hist = {ch.name: [] for ch in chains}       # last anchor positions for acceleration
    warm = int(round(WARMUP / dt))
    total = warm + (n_frames - 1) * SUBSTEPS + 1
    G0 = pose_at(0.0)
    for step in range(total):
        tau = (step - warm) * dt
        held = step < warm
        G = G0 if held else pose_at(tau)
        t_wind = 0.0 if held else tau
        for ch in chains:
            A = G[ch.anchor]
            p0 = _apply(A, ch.points[0])
            h = hist[ch.name]
            h.append(p0)
            if len(h) > 3:
                h.pop(0)
            acc = (h[-1] - 2 * h[-2] + h[-3]) / (dt * dt) if len(h) == 3 else np.zeros(2)
            phi = math.radians(_rot_deg(A))
            m = ch.material
            k, c = m.k * ch.freq_scale ** 2, m.c * ch.freq_scale
            wx = world_x_of(p0)
            w = wind.vector(t_wind, wx) if wind is not None else np.zeros(2)
            t_, o_ = th[ch.name], om[ch.name]
            lo, hi = math.radians(ch.limits[0]), math.radians(ch.limits[1])
            ang = phi
            prev_alpha = 0.0
            for i in range(len(ch.bones)):
                ang += t_[i]
                d = ch.points[i + 1] - ch.points[i]
                L = float(np.hypot(*d))
                ca, sa = math.cos(ang), math.sin(ang)
                dx, dy = (ca * d[0] - sa * d[1]) / L, (sa * d[0] + ca * d[1]) / L
                perp = np.array([-dy, dx])
                target = -phi * m.follow if i == 0 else 0.0
                f_wind = math.radians(m.wind_deg) * k * ch.weight[i] * float(w @ perp)
                f_inert = -m.inertia * float(acc @ perp) / L
                alpha = k * (target - t_[i]) - c * o_[i] + f_wind + f_inert - m.coupling * prev_alpha
                if t_[i] > hi:
                    alpha += -40 * k * (t_[i] - hi) - 4 * c * o_[i]
                elif t_[i] < lo:
                    alpha += -40 * k * (t_[i] - lo) - 4 * c * o_[i]
                o_[i] += alpha * dt
                t_[i] += o_[i] * dt
                # hard guard: never past 1.25x the limit even under a violent pose change
                lower, upper = lo * 1.25, hi * 1.25
                if t_[i] < lower:
                    t_[i], o_[i] = lower, max(0.0, o_[i])
                elif t_[i] > upper:
                    t_[i], o_[i] = upper, min(0.0, o_[i])
                prev_alpha = alpha
            if not held and (step - warm) % SUBSTEPS == 0:
                f = (step - warm) // SUBSTEPS
                at_limit = False
                for i, b in enumerate(ch.bones):
                    deg = math.degrees(t_[i])
                    angles[b][f] = deg
                    stats[ch.name]["max_abs_deg"] = max(stats[ch.name]["max_abs_deg"], abs(deg))
                    at_limit |= not (ch.limits[0] <= deg <= ch.limits[1])
                stats[ch.name]["limit_frames"] += int(at_limit)
    for s in stats.values():
        s["max_abs_deg"] = round(s["max_abs_deg"], 3)
    return {"angles": angles, "stats": stats}
