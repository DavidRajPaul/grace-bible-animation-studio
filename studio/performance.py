"""Bake a scene plan into per-frame poses for every actor.

The bake is sequential and deterministic (seeded), so secondary motion such
as follow-through springs can be simulated, and the result can be inspected
by QC before any pixels are drawn. Rendering frames is then embarrassingly
parallel.

Layering order for each actor and frame:
  1. procedural life: breathing, micro weight-shift, blinks, eye darts
  2. locomotion (procedural footstep walk) and authored clips (additive)
  3. expressions (cross-faded face channels) and speech-driven head accents
  4. overlap/follow-through springs on head and hands
  5. constraints: feet locked to the ground with leg IK (pelvis lowered when a
     foot would be out of reach), hand IK to reach targets and held props
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .character import Character, EXPRESSIONS
from .geometry import Affine, smoothstep, lerp
from .motion import ClipInstance, ClipLibrary, blend
from .rig import leg_length, hip_height
from .validation import require

FOLLOW = {"head.rot": 9.0, "hand_near.rot": 7.0, "hand_far.rot": 7.0, "forearm_near.rot": 11.0, "forearm_far.rot": 11.0}


@dataclass
class ActorPose:
    root: tuple[float, float]
    facing: int
    scale: float
    channels: dict[str, float]
    world: dict[str, Affine]          # character-space bone transforms
    mouth: str = "X"
    feet: dict[str, tuple[float, float]] = field(default_factory=dict)   # planted world ankle targets
    planted: dict[str, bool] = field(default_factory=dict)

    def to_world(self) -> Affine:
        return Affine.translate(*self.root) @ Affine.scale(self.facing * self.scale, self.scale)

    def bone_world(self, bone: str) -> Affine:
        return self.to_world() @ self.world[bone]


@dataclass
class Step:
    foot: str
    t0: float
    t1: float
    x0: float
    x1: float


@dataclass
class Walk:
    start: float
    end: float
    x0: float
    x1: float
    steps: list[Step]

    def root_x(self, t: float) -> float:
        u = (t - self.start) / (self.end - self.start)
        # gentle acceleration on the first step and deceleration on the last
        e = 0.18
        if u <= 0:
            v = 0.0
        elif u >= 1:
            v = 1.0
        elif u < e:
            v = (u * u / (2 * e)) / (1 - e)
        elif u > 1 - e:
            w = 1 - u
            v = 1 - (w * w / (2 * e)) / (1 - e)
        else:
            v = (u - e / 2) / (1 - e)
        return lerp(self.x0, self.x1, v)


def plan_walk(start: float, x0: float, x1: float, facing: int, feet: dict[str, float], stance: float,
              leg: float, scale: float, step_time: float = 0.52) -> Walk:
    """Footstep plan for a walk from x0 to x1 (world). ``feet`` maps leg chain -> current world x."""
    dist = abs(x1 - x0)
    target_step = leg * scale * 0.62
    n = max(2, math.ceil(dist / target_step))
    dur = n * step_time
    walk = Walk(start, start + dur, x0, x1, [])
    d = 1 if x1 >= x0 else -1
    # lead with the trailing foot (the one furthest behind in the travel direction)
    order = sorted(feet, key=lambda k: feet[k] * d)
    pos = dict(feet)
    half = stance * scale / 2
    final = {}
    # in its final stance the near leg is in front, relative to the new facing
    for name in feet:
        sign = 1 if name.endswith("near") else -1
        final[name] = x1 + facing * sign * half
    for i in range(n):
        foot = order[i % 2]
        t0, t1 = start + i * step_time, start + (i + 1) * step_time
        if i >= n - 2:
            nx = final[foot]
        else:
            nx = walk.root_x(t1) + d * target_step * 0.5
        walk.steps.append(Step(foot, t0, t1, pos[foot], nx))
        pos[foot] = nx
    return walk


class Performer:
    """Evaluates one actor over time."""

    def __init__(self, actor_id: str, character: Character, spec: dict, clips: ClipLibrary, seed: int, ground):
        self.id = actor_id
        self.char = character
        self.rig = character.rig
        self.scale = float(spec.get("scale", 1.0))
        self.facing = int(spec.get("facing", 1))
        x, y = spec["mark"]
        self.x = float(x)
        self.ground = ground
        self.clips = clips
        self.rng = random.Random(seed)
        self.seed = seed
        self.instances: list[ClipInstance] = []
        self.walks: list[Walk] = []
        self.turns: list[tuple[float, int]] = []
        self.expressions: list[tuple[float, str]] = [(0.0, spec.get("expression", "neutral"))]
        self.looks: list[tuple[float, object]] = []
        self.reaches: list[dict] = []
        self.blinks = self._blink_schedule()
        self.leg = leg_length(self.rig)
        self.max_drop = hip_height(self.rig) * 0.62   # deepest crouch the legs allow

    # ------------------------------------------------------------ scheduling
    def _blink_schedule(self, horizon: float = 3600) -> list[float]:
        t, out = self.rng.uniform(0.4, 2.0), []
        while t < horizon and len(out) < 4000:
            out.append(t)
            if self.rng.random() < 0.18:   # occasional double blink
                out.append(t + 0.32)
            t += self.rng.uniform(2.2, 5.2)
        return out

    def add_clip(self, name: str, start: float, end: float | None = None, weight: float = 1.0, speed: float = 1.0):
        self.instances.append(ClipInstance(self.clips[name], start, end, speed, weight))

    def add_walk(self, start: float, to_x: float, step_time: float = 0.52) -> float:
        x0 = self.position_x(start)
        facing = 1 if to_x >= x0 else -1
        if abs(to_x - x0) < 1:
            return start
        if facing != self.facing_at(start):
            self.turns.append((start, facing))
        feet = self._stance_feet(x0, facing)
        w = plan_walk(start, x0, to_x, facing, feet, self.rig.stance, self.leg, self.scale, step_time)
        self.walks.append(w)
        self.walks.sort(key=lambda q: q.start)
        return w.end

    def add_turn(self, t: float, facing: int):
        self.turns.append((t, facing))
        self.turns.sort()

    def add_expression(self, t: float, name: str):
        require(name in EXPRESSIONS, f"Unknown expression {name!r}")
        self.expressions.append((t, name))
        self.expressions.sort(key=lambda q: q[0])

    def add_look(self, t: float, target):
        self.looks.append((t, target))
        self.looks.sort(key=lambda q: q[0])

    def add_reach(self, start: float, end: float, target, hand: str = "near"):
        self.reaches.append({"start": start, "end": end, "target": target, "hand": hand})

    # ------------------------------------------------------------ evaluation
    def facing_at(self, t: float) -> int:
        f = self.facing
        for tt, ff in self.turns:
            if tt <= t:
                f = ff
        return f

    def walk_at(self, t: float) -> Walk | None:
        for w in self.walks:
            if w.start <= t < w.end:
                return w
        return None

    def position_x(self, t: float) -> float:
        x = self.x
        for w in self.walks:
            if t >= w.end:
                x = w.x1
            elif t >= w.start:
                return w.root_x(t)
        return x

    def _stance_feet(self, x: float, facing: int) -> dict[str, float]:
        half = self.rig.stance * self.scale / 2
        return {c.name: x + facing * (1 if c.name.endswith("near") else -1) * half for c in self.rig.leg_chains()}

    def feet_at(self, t: float) -> tuple[dict[str, tuple[float, float]], dict[str, float], dict[str, bool]]:
        """World ankle targets, extra foot rotation and planted flags."""
        facing = self.facing_at(t)
        ankle = self.rig.ankle_height * self.scale
        w = self.walk_at(t)
        rot, planted = {}, {}
        if w is None:
            xs = self._stance_feet(self.position_x(t), facing)
            out = {k: (x, self.ground(x) - ankle) for k, x in xs.items()}
            return out, {k: 0.0 for k in out}, {k: True for k in out}
        # replay the step plan up to t
        pos = self._stance_feet(w.x0, facing)
        out = {}
        for s in w.steps:
            if t >= s.t1:
                pos[s.foot] = s.x1
        for k, x in pos.items():
            out[k] = (x, self.ground(x) - ankle)
            rot[k], planted[k] = 0.0, True
        for s in w.steps:
            if s.t0 <= t < s.t1:
                u = (t - s.t0) / (s.t1 - s.t0)
                e = smoothstep(u)
                x = lerp(s.x0, s.x1, e)
                lift = 16 * self.scale * math.sin(math.pi * min(1.0, u * 1.1))
                out[s.foot] = (x, self.ground(x) - ankle - max(0.0, lift))
                rot[s.foot] = 28 * math.sin(math.pi * u) * (1 - u) ** 2 - 16 * math.sin(math.pi * u) * u * u
                planted[s.foot] = False
        return out, rot, planted

    def expression_channels(self, t: float, fade: float = 0.35) -> dict[str, float]:
        cur, prev, t_change = "neutral", "neutral", -1e9
        for tt, name in self.expressions:
            if tt <= t:
                prev, cur, t_change = cur, name, tt
        u = smoothstep((t - t_change) / fade)
        a, b = EXPRESSIONS.get(prev, {}), EXPRESSIONS.get(cur, {})
        return {k: lerp(a.get(k, 0.0), b.get(k, 0.0), u) for k in set(a) | set(b)}

    def life_channels(self, t: float, walking: bool) -> dict[str, float]:
        s = self.seed * 0.37
        ch = {
            "chest.rot": 0.9 * math.sin(2 * math.pi * t / 4.1 + s),
            "pelvis.y": 0.8 * math.sin(2 * math.pi * t / 4.1 + s),
            "head.rot": 1.6 * math.sin(2 * math.pi * t / 6.7 + 2 * s),
            "upper_arm_near.rot": 1.5 * math.sin(2 * math.pi * t / 4.1 + s + 0.6),
            "upper_arm_far.rot": -1.2 * math.sin(2 * math.pi * t / 4.1 + s + 0.9),
            "forearm_near.rot": -14.0, "forearm_far.rot": -10.0,
        }
        if not walking:
            # slow, unmotivated weight shift with both feet locked
            ch["pelvis.x"] = 2.6 * math.sin(2 * math.pi * t / 5.9 + s)
            ch["torso.rot"] = -0.8 * math.sin(2 * math.pi * t / 5.9 + s)
        # blinks
        lid = 0.0
        for b in self.blinks:
            if b > t:
                break
            dt = t - b
            if dt < 0.16:
                lid = max(lid, math.sin(math.pi * dt / 0.16))
        ch["face.lid"] = lid
        return ch

    def walk_channels(self, t: float, w: Walk) -> dict[str, float]:
        ch = {}
        for s in w.steps:
            if s.t0 <= t < s.t1:
                u = (t - s.t0) / (s.t1 - s.t0)
                ch["pelvis.y"] = -4.5 * math.sin(math.pi * u)
                arm = 16 * math.cos(math.pi * u) * (1 if s.foot.endswith("near") else -1)
                ch["upper_arm_near.rot"] = -arm
                ch["upper_arm_far.rot"] = arm
                ch["forearm_near.rot"] = -10 - 8 * max(0.0, -arm / 16)
                ch["forearm_far.rot"] = -10 - 8 * max(0.0, arm / 16)
                ch["chest.rot"] = 4.0
                ch["head.rot"] = -2.5 + 1.5 * math.sin(2 * math.pi * u)
        # ease the walking pose in/out over the first and last step
        k = min(smoothstep((t - w.start) / 0.25), smoothstep((w.end - t) / 0.25))
        return {c: v * k for c, v in ch.items()}


def bake(plan: dict, characters: dict[str, Character], clips: ClipLibrary, ground, speech) -> tuple[list[dict[str, ActorPose]], dict[str, Performer]]:
    """Return (frames, performers): frames is one {actor_id: ActorPose} per frame.

    ``speech`` is a callable (actor, t) -> (viseme, energy) supplied by the lip-sync module.
    """
    fps = plan["fps"]
    n = round(plan["duration"] * fps)
    performers: dict[str, Performer] = {}
    for i, (aid, spec) in enumerate(plan["actors"].items()):
        performers[aid] = Performer(aid, characters[spec["character"]], spec, clips, 1000 + i * 77, ground)
    for a in sorted(plan.get("actions", []), key=lambda q: q["start"]):
        p = performers[a["actor"]]
        kind = a["type"]
        if kind == "clip":
            p.add_clip(a["clip"], a["start"], a.get("end"), a.get("weight", 1.0), a.get("speed", 1.0))
        elif kind == "walk":
            p.add_walk(a["start"], a["to"], a.get("step_time", 0.52))
        elif kind == "turn":
            p.add_turn(a["start"], a["facing"])
        elif kind == "expression":
            p.add_expression(a["start"], a["expression"])
        elif kind == "look":
            p.add_look(a["start"], a["target"])
        elif kind == "reach":
            p.add_reach(a["start"], a["end"], a["target"], a.get("hand", "near"))
        else:
            raise ValueError(f"Unknown action type {kind!r}")
    springs: dict[str, dict[str, list[float]]] = {aid: {} for aid in performers}
    frames: list[dict[str, ActorPose]] = []
    dt = 1.0 / fps
    for f in range(n):
        t = f / fps
        poses = {}
        roots = {aid: (p.position_x(t), p.ground(p.position_x(t))) for aid, p in performers.items()}
        for aid, p in performers.items():
            w = p.walk_at(t)
            ch = p.life_channels(t, w is not None)
            if w is not None:
                for k, v in p.walk_channels(t, w).items():
                    ch[k] = ch.get(k, 0.0) + v
            blend(p.instances, t, ch)
            for k, v in p.expression_channels(t).items():
                ch[k] = ch.get(k, 0.0) + v
            vis, energy = speech(aid, t)
            if energy > 0:
                # speech accents: small head bobs and brow lifts follow vocal energy
                ch["head.rot"] = ch.get("head.rot", 0.0) - 2.2 * energy
                ch["face.brow_raise"] = ch.get("face.brow_raise", 0.0) + 0.25 * energy
            facing = p.facing_at(t)
            # gaze: toward a target actor/point, otherwise toward the current speaker
            target = None
            for tt, tg in p.looks:
                if tt <= t:
                    target = tg
            if target is None:
                for other in performers:
                    if other != aid and speech(other, t)[1] > 0:
                        target = other
            if target is not None:
                tx = roots[target][0] if isinstance(target, str) and target in roots else (target[0] if isinstance(target, (list, tuple)) else None)
                if tx is not None:
                    ch["face.look_x"] = ch.get("face.look_x", 0.0) + max(-1.0, min(1.0, (tx - roots[aid][0]) * facing / 120.0))
            # follow-through springs (critically damped) on head and hands
            st = springs[aid]
            for k, omega in FOLLOW.items():
                target_v = ch.get(k, 0.0)
                x, v = st.get(k, [target_v, 0.0])
                a_ = omega * omega * (target_v - x) - 2 * omega * v
                v += a_ * dt
                x += v * dt
                st[k] = [x, v]
                ch[k] = x
            ch = {k: v for k, v in ch.items() if math.isfinite(v)}
            # ---------------- constraints
            rx, ry = roots[aid]
            feet, foot_rot, planted = p.feet_at(t)
            for k, r in foot_rot.items():
                end = p.rig.ik[k].end
                ch[end + ".rot"] = ch.get(end + ".rot", 0.0) + r
            s = p.scale

            def to_char(pt):
                return ((pt[0] - rx) * facing / s, (pt[1] - ry) / s)
            targets = {k: (to_char(v), 1.0) for k, v in feet.items()}
            for r in p.reaches:
                wgt = min(smoothstep((t - r["start"]) / 0.35), smoothstep((r["end"] - t) / 0.35)) if r["start"] <= t < r["end"] else 0.0
                if wgt > 0:
                    tg = r["target"]
                    pt = roots[tg] if isinstance(tg, str) and tg in roots else tg
                    targets["arm_" + r["hand"]] = (to_char(pt), wgt)
            # whole-body reach: when a hand target is beyond the arm, bend at the hips and
            # lower the pelvis (knees bend via leg IK) instead of snapping the prop to the hand
            for k, (tgt, wgt) in list(targets.items()):
                if not k.startswith("arm_") or k not in p.rig.ik:
                    continue
                c = p.rig.ik[k]
                for _ in range(6):
                    w0 = p.rig.solve(ch, None)
                    sx, sy = w0[c.upper].origin
                    short = math.hypot(tgt[0] - sx, tgt[1] - sy) - (c.l1 + c.l2) * 0.97
                    if short <= 0.5 or tgt[1] <= sy:
                        break
                    if tgt[0] > sx - 5 and ch.get("chest.rot", 0.0) < 75:
                        ch["chest.rot"] = ch.get("chest.rot", 0.0) + min(12.0, short * 0.35) * wgt
                    room = p.max_drop - ch.get("pelvis.y", 0.0)
                    if room > 0:
                        ch["pelvis.y"] = ch.get("pelvis.y", 0.0) + min(room, short * 0.8) * wgt
            world = p.rig.solve(ch, None)
            # keep feet reachable: lower the pelvis instead of stretching or floating
            drop = 0.0
            for k, (tgt, _) in targets.items():
                if not k.startswith("leg_"):
                    continue
                c = p.rig.ik[k]
                sx, sy = world[c.upper].origin
                reach = (c.l1 + c.l2) * 0.985
                dx = tgt[0] - sx
                if abs(dx) < reach:
                    need = (tgt[1] - sy) - math.sqrt(reach * reach - dx * dx)
                    drop = max(drop, need)
            if drop > 0:
                ch["pelvis.y"] = ch.get("pelvis.y", 0.0) + drop
            world = p.rig.solve(ch, targets)
            poses[aid] = ActorPose((rx, ry), facing, s, ch, world, vis, feet, planted)
        frames.append(poses)
    return frames, performers


def foot_slide(frames: list[dict[str, ActorPose]], characters_by_actor: dict[str, Character]) -> float:
    """Largest frame-to-frame movement (world units) of any foot that is planted in both frames."""
    worst = 0.0
    for a, b in zip(frames, frames[1:]):
        for aid, pa in a.items():
            pb = b.get(aid)
            if pb is None or pa.facing != pb.facing:
                continue
            for chain in characters_by_actor[aid].rig.leg_chains():
                if pa.planted.get(chain.name) and pb.planted.get(chain.name):
                    xa = pa.bone_world(chain.end).origin
                    xb = pb.bone_world(chain.end).origin
                    worst = max(worst, math.hypot(xa[0] - xb[0], xa[1] - xb[1]))
    return worst
