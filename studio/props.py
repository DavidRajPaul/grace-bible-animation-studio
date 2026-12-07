"""Props and object interactions: placing, holding, handing over, throwing, floating.

A prop is a small vector drawing with a pivot and a grip point. Its state over
time is a list of events; between events the prop either rests in the world,
follows an actor's hand bone, flies on a ballistic arc, or bobs and drifts on
water. Evaluation is sequential (frame by frame, after actor poses are
baked), so a throw or a release always starts from wherever the hand really
was, and hand-overs between actors never pop.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from .geometry import Affine, lerp, smoothstep
from .shapes import validate_shape
from .validation import require, number, pair, safe_id

EVENTS = {"place", "attach", "throw", "float", "drift", "hide"}


@dataclass
class PropDef:
    id: str
    shapes: list[dict]
    palette: dict
    grip: tuple[float, float]
    grip_rot: float
    scale: float
    wear: dict | None = None

    @staticmethod
    def load(path: str | Path) -> "PropDef":
        d = json.loads(Path(path).read_text())
        pid = d.get("id")
        require(safe_id(pid), f"Invalid prop id {pid!r}")
        require(isinstance(d.get("shapes"), list) and d["shapes"], f"{pid}: prop has no shapes")
        for i, s in enumerate(d["shapes"]):
            validate_shape(s, f"{pid}.shapes[{i}]")
        require(pair(d.get("grip", [0, 0])) and number(d.get("grip_rot", 0)), f"{pid}: invalid grip")
        wear = d.get("wear")
        require(wear is None or (safe_id(wear.get("bone")) and pair(wear.get("at"))), f"{pid}: invalid wear slot")
        return PropDef(pid, d["shapes"], d.get("palette", {}), tuple(d.get("grip", [0, 0])), float(d.get("grip_rot", 0)),
                       float(d.get("scale", 1.0)), wear)

    def wear_transform(self) -> Affine:
        w = self.wear or {"at": [0, 0]}
        return Affine.translate(*w["at"]) @ Affine.rotate(w.get("rot", 0.0))

    def grip_transform(self) -> Affine:
        """Maps prop space into hand-bone space so the grip point sits in the palm."""
        return Affine.translate(0, 8) @ Affine.rotate(self.grip_rot) @ Affine.translate(-self.grip[0], -self.grip[1])


def validate_events(name: str, events: list[dict], actors: set[str], duration: float | None = None, rigs: dict | None = None,
                    wear: dict | None = None):
    require(isinstance(events, list) and events, f"Prop {name}: no events")
    require(events[0].get("type") in ("place", "attach"), f"Prop {name}: first event must place or attach it")
    last = -1e9
    for e in events:
        kind = e.get("type")
        require(kind in EVENTS, f"Prop {name}: unknown event {kind!r}")
        require(number(e.get("t")) and e["t"] >= max(last, 0.0), f"Prop {name}: events must be time-ordered and start at or after 0")
        require(duration is None or e["t"] <= duration + 1e-6, f"Prop {name}: event at {e['t']}s is after the scene ends")
        last = e["t"]
        for k in ("duration", "rot", "bob", "arc", "spin"):
            if k in e:
                require(number(e[k]), f"Prop {name}: {kind} {k} must be a finite number")
        if kind == "place":
            require(pair(e.get("at")), f"Prop {name}: place needs 'at'")
        if kind == "attach":
            require(e.get("actor") in actors and e.get("hand", "near") in ("near", "far"), f"Prop {name}: attach needs a known actor and hand")
            bone = (wear or {}).get("bone") if e.get("worn") else "hand_" + e.get("hand", "near")
            require(not e.get("worn") or wear, f"Prop {name}: worn attach but the prop has no wear slot")
            if rigs is not None:
                require(bone in rigs[e["actor"]].bones, f"Prop {name}: actor {e['actor']} has no bone {bone!r}")
        if kind in ("throw", "drift"):
            require(pair(e.get("to")), f"Prop {name}: {kind} needs 'to'")
            span = e.get("duration", 0.8 if kind == "throw" else 3.0)
            require(number(span) and span > 0, f"Prop {name}: {kind} needs a positive finite duration")


class PropTrack:
    def __init__(self, name: str, prop: PropDef, events: list[dict], scale: float = 1.0):
        self.name, self.prop, self.events, self.scale = name, prop, sorted(events, key=lambda e: e["t"]), scale
        self.pos, self.rot, self.flip = (0.0, 0.0), 0.0, 1.0
        self.active = -1
        self.origin = ((0.0, 0.0), 0.0)
        self.splashes: list[tuple[float, tuple[float, float]]] = []

    def _splash(self, t: float, pos):
        if not any(abs(s[0] - t) < 1e-6 for s in self.splashes):
            self.splashes.append((t, pos))

    def step(self, t: float, bone_world) -> dict | None:
        """Advance to time t. ``bone_world(actor, bone)`` gives that bone's world Affine now.

        Returns a draw state: {'held': (actor, hand)} or {'matrix': Affine} in world space; None if hidden.
        """
        idx = -1
        for i, e in enumerate(self.events):
            if e["t"] <= t:
                idx = i
        if idx < 0:
            return None
        if idx != self.active:
            # a throw that is cut short by the next event (e.g. 'float') still lands and splashes
            for k in range(max(self.active, 0), idx):
                prev = self.events[k]
                if prev["type"] == "throw" and prev.get("splash") and k >= self.active >= 0:
                    self._splash(prev["t"] + float(prev.get("duration", 0.8)), tuple(prev["to"]))
            prev = self.events[idx - 1] if idx > 0 else None
            if prev is not None and prev["type"] == "throw" and t >= prev["t"] + float(prev.get("duration", 0.8)) - 1e-9:
                self.pos = tuple(prev["to"])   # land exactly where the throw was aimed
            self.active = idx
            self.origin = (self.pos, self.rot)   # next motion starts exactly where the prop is
        e = self.events[idx]
        kind, dt = e["type"], t - e["t"]
        (sx, sy), srot = self.origin
        if kind == "hide":
            return None
        if kind == "attach":
            if e.get("worn"):
                bone = self.prop.wear["bone"]
                local = self.prop.wear_transform()
            else:
                bone = "hand_" + e.get("hand", "near")
                local = self.prop.grip_transform()
            m = bone_world(e["actor"], bone) @ local
            self.pos, self.rot = m.origin, m.angle
            self.flip = 1.0 if (m.a * m.e - m.b * m.d) > 0 else -1.0
            return {"held": (e["actor"], bone), "local": local, "worn": bool(e.get("worn")), "matrix": m}
        if kind == "place":
            self.pos, self.rot = tuple(e["at"]), float(e.get("rot", 0.0))
        elif kind == "throw":
            dur = max(float(e.get("duration", 0.8)), 1e-3)
            u = min(1.0, dt / dur)
            tx, ty = e["to"]
            self.pos = (lerp(sx, tx, u), lerp(sy, ty, u) - float(e.get("arc", 120)) * 4 * u * (1 - u))
            self.rot = srot + float(e.get("spin", 360)) * u
            if u >= 1 and e.get("splash"):
                self._splash(e["t"] + dur, tuple(e["to"]))
        elif kind in ("float", "drift"):
            to = e.get("to", (sx, sy))
            u = smoothstep(dt / max(float(e.get("duration", 3.0)), 1e-3)) if kind == "drift" else 0.0
            bob = float(e.get("bob", 4.0))
            settle = smoothstep(dt / 0.6)   # ease from the incoming angle to floating level
            self.pos = (lerp(sx, to[0], u), lerp(sy, to[1], u) + bob * math.sin(dt * 2.6) * settle)
            self.rot = lerp(srot % 360 if abs(srot % 360) < 180 else srot % 360 - 360, 0.0, settle) + 7 * math.sin(dt * 1.9) * settle
        m = Affine.translate(*self.pos) @ Affine.rotate(self.rot) @ Affine.scale(self.flip * self.scale, self.scale)
        return {"matrix": m}
