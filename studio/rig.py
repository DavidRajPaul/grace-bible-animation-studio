"""Reusable hierarchical 2D skeleton with forward kinematics and two-bone IK.

A rig is pure data (JSON). Bones form a tree; each bone has a parent-relative
joint position ``at`` and a rest rotation. Animation channels add rotation
(``<bone>.rot``) or translation (``<bone>.x``/``<bone>.y``) on top of the rest
pose. IK chains (legs, arms) override FK rotations so feet stay planted on the
ground and hands can reach world targets. Everything is solved in *character
space*: the root sits at the origin and the character faces +x; mirroring and
world placement happen afterwards, so a left-facing actor uses the same clips.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from .geometry import Affine, two_bone_ik, lerp
from .validation import require, number, pair, safe_id


@dataclass
class Bone:
    name: str
    parent: str | None
    at: tuple[float, float]
    rest: float = 0.0
    length: float = 0.0


@dataclass
class IKChain:
    name: str
    upper: str
    lower: str
    end: str
    bend: float
    l1: float
    l2: float
    keep_end_level: bool = False  # feet stay flat on the ground


@dataclass
class Rig:
    id: str
    data: dict
    bones: dict[str, Bone]
    order: list[str]
    ik: dict[str, IKChain]
    ankle_height: float
    height: float
    stance: float
    source: Path | None = None
    children: dict[str, list[str]] = field(default_factory=dict)

    @staticmethod
    def load(path: str | Path) -> "Rig":
        path = Path(path)
        return Rig.from_dict(json.loads(path.read_text()), source=path)

    @staticmethod
    def from_dict(data: dict, source: Path | None = None) -> "Rig":
        require(isinstance(data, dict), "Rig must be an object")
        rid = data.get("id")
        require(safe_id(rid), f"Invalid rig id: {rid!r}")
        raw = data.get("bones")
        require(isinstance(raw, list) and raw, f"{rid}: rig has no bones")
        bones: dict[str, Bone] = {}
        order: list[str] = []
        for b in raw:
            name, parent = b.get("name"), b.get("parent")
            require(safe_id(name) and name not in bones, f"{rid}: invalid or duplicate bone {name!r}")
            require(parent is None or parent in bones, f"{rid}: bone {name} must follow its parent {parent!r}")
            at = b.get("at", [0, 0])
            require(pair(at, 2), f"{rid}: bone {name} has invalid 'at'")
            rest, length = b.get("rest", 0.0), b.get("length", 0.0)
            require(number(rest) and number(length) and length >= 0, f"{rid}: bone {name} has invalid rest/length")
            bones[name] = Bone(name, parent, (float(at[0]), float(at[1])), float(rest), float(length))
            order.append(name)
        roots = [n for n in order if bones[n].parent is None]
        require(roots == ["root"], f"{rid}: rig needs exactly one parentless bone named 'root'")
        children: dict[str, list[str]] = {n: [] for n in order}
        for n in order:
            if bones[n].parent:
                children[bones[n].parent].append(n)
        ik: dict[str, IKChain] = {}
        for c in data.get("ik", []):
            name, up, lo, end = c.get("name"), c.get("upper"), c.get("lower"), c.get("end")
            require(safe_id(name) and name not in ik, f"{rid}: invalid IK chain {name!r}")
            require(all(x in bones for x in (up, lo, end)), f"{rid}: IK chain {name} names unknown bones")
            require(bones[lo].parent == up and bones[end].parent == lo, f"{rid}: IK chain {name} must be upper->lower->end")
            for child, parent in ((lo, up), (end, lo)):
                require(abs(bones[child].at[0]) < 1e-6 and bones[child].at[1] > 0,
                        f"{rid}: IK bone {child} must sit on its parent's +y axis")
                require(abs(bones[child].rest) < 1e-6 or child == end, f"{rid}: IK bone {child} needs zero rest rotation")
            bend = c.get("bend", 1)
            require(bend in (1, -1), f"{rid}: IK bend must be 1 or -1")
            ik[name] = IKChain(name, up, lo, end, float(bend), bones[lo].at[1], bones[end].at[1], bool(c.get("keep_end_level", False)))
        height, ankle, stance = data.get("height"), data.get("ankle_height", 0), data.get("stance", 0)
        require(number(height) and height > 0 and number(ankle) and ankle >= 0 and number(stance) and stance >= 0,
                f"{rid}: invalid height/ankle_height/stance")
        return Rig(rid, data, bones, order, ik, float(ankle), float(height), float(stance), source, children)

    # ------------------------------------------------------------------ solving
    def solve(self, channels: dict[str, float], targets: dict[str, tuple[tuple[float, float], float]] | None = None) -> dict[str, Affine]:
        """Return character-space transforms for every bone.

        ``targets`` maps IK chain name -> ((x, y) end position in character space, weight 0..1).
        """
        local_rot = {n: self.bones[n].rest + channels.get(n + ".rot", 0.0) for n in self.order}
        world: dict[str, Affine] = {}

        def compute(name: str):
            b = self.bones[name]
            tx = b.at[0] + channels.get(name + ".x", 0.0)
            ty = b.at[1] + channels.get(name + ".y", 0.0)
            local = Affine.translate(tx, ty) @ Affine.rotate(local_rot[name])
            world[name] = (world[b.parent] @ local) if b.parent else local

        for n in self.order:
            compute(n)
        if not targets:
            return world
        for chain_name, (target, weight) in targets.items():
            chain = self.ik.get(chain_name)
            if chain is None or weight <= 0:
                continue
            up, lo, end = self.bones[chain.upper], self.bones[chain.lower], self.bones[chain.end]
            parent_angle = world[up.parent].angle if up.parent else 0.0
            shoulder = world[chain.upper].origin
            u_world, l_rel, _, _ = two_bone_ik(shoulder, target, chain.l1, chain.l2, chain.bend)
            ik_up = u_world - parent_angle - up.rest
            ik_lo = l_rel - lo.rest
            local_rot[chain.upper] = _angle_lerp(local_rot[chain.upper], ik_up, weight)
            local_rot[chain.lower] = _angle_lerp(local_rot[chain.lower], ik_lo, weight)
            if chain.keep_end_level:
                # The foot keeps its animated tilt relative to the ground, not the shin.
                lower_world = parent_angle + local_rot[chain.upper] + up.rest + local_rot[chain.lower]
                desired = end.rest + channels.get(chain.end + ".rot", 0.0)
                local_rot[chain.end] = _angle_lerp(local_rot[chain.end], desired - lower_world, weight)
            for n in self._subtree(chain.upper):
                compute(n)
        return world

    def _subtree(self, name: str) -> list[str]:
        out, stack = [], [name]
        while stack:
            n = stack.pop()
            out.append(n)
            stack.extend(reversed(self.children[n]))
        # keep parent-first ordering
        idx = {n: i for i, n in enumerate(self.order)}
        return sorted(out, key=idx.__getitem__)

    def rest_foot_positions(self) -> dict[str, tuple[float, float]]:
        """Character-space ankle positions of each leg chain in the rest pose."""
        world = self.solve({})
        return {c.name: world[c.end].origin for c in self.ik.values() if c.keep_end_level}

    def leg_chains(self) -> list[IKChain]:
        return [c for c in self.ik.values() if c.keep_end_level]


def _angle_lerp(a: float, b: float, w: float) -> float:
    d = (b - a + 180.0) % 360.0 - 180.0
    return a + d * w if w < 1 else a + d


def leg_length(rig: Rig) -> float:
    legs = rig.leg_chains()
    return min(c.l1 + c.l2 for c in legs) if legs else rig.height * 0.45


def hip_height(rig: Rig) -> float:
    world = rig.solve({})
    legs = rig.leg_chains()
    if not legs:
        return rig.height * 0.5
    return -world[rig.ik[legs[0].name].upper].origin[1]


def clamp_reach(rig: Rig, chain: IKChain, world: dict[str, Affine], target: tuple[float, float]) -> float:
    """Distance by which the chain cannot reach ``target`` (0 when reachable)."""
    s = world[chain.upper].origin
    return max(0.0, math.hypot(target[0] - s[0], target[1] - s[1]) - (chain.l1 + chain.l2) * 0.999)


__all__ = ["Rig", "Bone", "IKChain", "leg_length", "hip_height", "clamp_reach", "lerp"]
