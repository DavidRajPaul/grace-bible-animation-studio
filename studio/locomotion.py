"""Planted-foot walking for painted rigs (documentation/LOCOMOTION.md).

A walk is planned from the feet, not from the body: the root travels from x0 to x1 because the feet are placed
on the ground in turn, and the root is the average of the two feet. A stance foot therefore never moves in the
world (no sliding), and the leg angles are solved by two-bone IK from the hip to the foot, so the same drawing
of a leg (thigh, shin, foot layers on the ``painted_biped_v1`` bones) can walk any distance at any scale.

Steps alternate: the first and the last step are half steps (the feet start and end together), the steps between
are full strides. Each swing lifts the foot, pitches it toe-down at push-off and toe-up at landing, and the hips
dip between steps and rise over the planted leg. Everything is deterministic and closed-form in time.

Units: ``x`` and lifts are world pixels, bones and rest geometry are art pixels; ``s`` is world px per art px.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .validation import number, require

FEET = ("l", "r")


def _pos(v) -> bool:
    return number(v) and math.isfinite(float(v)) and float(v) > 0


def smooth(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


@dataclass
class Walk:
    t0: float
    t1: float
    x0: float
    x1: float
    step_px: float
    lead: str
    swing: float
    lift_px: float
    dip_px: float
    arm_swing: float
    steps: list = field(default_factory=list)
    n: int = 0
    T: float = 0.0
    sign: int = 1

    @property
    def end(self) -> float:
        return self.t0 + self.n * self.T


def plan_walk(spec: dict, step_px: float, where: str = "walk") -> Walk:
    """Plan the footfalls of one walk. ``spec``: t0, t1, x0, x1, optional lead (``"r"``/``"l"``), swing (fraction of a
    step spent in the air), lift (world px), dip (art px), arm_swing (degrees). ``step_px``: world px per step."""
    for k in ("t0", "t1", "x0", "x1"):
        require(number(spec.get(k)) and math.isfinite(float(spec[k])), f"{where}.{k} must be a finite number")
    t0, t1, x0, x1 = (float(spec[k]) for k in ("t0", "t1", "x0", "x1"))
    require(t1 > t0 >= 0, f"{where}: t1 must be after t0")
    require(_pos(step_px), f"{where}: step length must be positive")
    dist = abs(x1 - x0)
    require(dist >= 0.25 * step_px, f"{where}: walk distance {dist:.0f}px is shorter than a quarter step ({step_px:.0f}px)")
    lead = spec.get("lead", "r")
    require(lead in FEET, f"{where}: lead must be 'l' or 'r'")
    swing = float(spec.get("swing", 0.86))
    require(0.4 <= swing <= 0.98, f"{where}: swing must be between 0.4 and 0.98")
    lift = float(spec.get("lift", 0.09 * step_px + 4))
    require(_pos(lift) and lift < step_px, f"{where}: lift must be positive and below the step length")
    n = max(2, int(round(dist / step_px)) + 1)
    s_r = dist / (n - 1)                 # root progress per full step; also the foot separation at double support
    T = (t1 - t0) / n
    require(T >= 0.2, f"{where}: {n} steps in {t1 - t0:.2f}s is faster than 5 steps a second; lengthen the walk or take fewer steps")
    require(T <= 1.2, f"{where}: steps would last {T:.2f}s each; shorten the time or the step length")
    w = Walk(t0, t1, x0, x1, step_px=s_r, lead=lead, swing=swing, lift_px=lift,
             dip_px=float(spec.get("dip", 16.0)), arm_swing=float(spec.get("arm_swing", 9.0)), n=n, T=T,
             sign=1 if x1 >= x0 else -1)
    other = "l" if lead == "r" else "r"
    pos = {"l": 0.0, "r": 0.0}
    for k in range(n):
        f = lead if k % 2 == 0 else other
        disp = s_r if k in (0, n - 1) else 2 * s_r
        w.steps.append({"k": k, "foot": f, "t0": t0 + k * T, "t1": t0 + k * T + swing * T, "a": pos[f], "b": pos[f] + disp})
        pos[f] += disp
    return w


def gait_at(w: Walk, t: float) -> dict:
    """Foot displacements (px along the walk direction), lifts, hip dip and swing progress at time ``t``."""
    pos = {"l": 0.0, "r": 0.0}
    lift = {"l": 0.0, "r": 0.0}
    swinging = None
    u_sw = 0.0
    for st in w.steps:
        if t >= st["t1"]:
            pos[st["foot"]] = st["b"]
        elif t >= st["t0"]:
            u = (t - st["t0"]) / (st["t1"] - st["t0"])
            e = smooth(u)
            pos[st["foot"]] = st["a"] + (st["b"] - st["a"]) * e
            lift[st["foot"]] = w.lift_px * math.sin(math.pi * u) ** 1.2
            swinging, u_sw = st["foot"], u
        else:
            break          # later steps have not started
    root = (pos["l"] + pos["r"]) / 2
    walking = w.t0 <= t < w.end
    dip = 0.0
    phase = 0.0
    if walking:
        k = min(w.n - 1, int((t - w.t0) / w.T))
        phase = (t - w.t0 - k * w.T) / w.T
        env = min(smooth((t - w.t0) / (0.6 * w.T)), smooth((w.end - t) / (0.6 * w.T)))
        dip = w.dip_px * env * (1 - math.sin(math.pi * phase))
    return {"pos": pos, "lift": lift, "root": root, "dip": dip, "walking": walking, "swinging": swinging,
            "u": u_sw, "phase": phase}


def foot_pitch(u: float, foot_pitch_deg: float = 20.0) -> float:
    """Toe-down at push-off, level in mid swing, toe-up as the heel lands (degrees, clockwise positive)."""
    return foot_pitch_deg * (1 - smooth(u * 2.2)) ** 1.5 - 0.55 * foot_pitch_deg * smooth((u - 0.55) / 0.45) ** 2


@dataclass
class LegGeometry:
    hip: tuple
    knee: tuple
    ankle: tuple


def _ang(v) -> float:
    return math.degrees(math.atan2(v[1], v[0]))


def solve_leg(geo: LegGeometry, hips_pivot, hips_rot: float, dip: float, target, foot_world_deg: float,
              forward: int = 1, bend_axis: int = 0, joint=None) -> dict:
    """Two-bone IK in art space. ``target``: ankle position (art px) in the placed drawing. Returns the thigh, knee
    and ankle rotations (degrees, additive to the rest pose) and the unreachable remainder (art px).

    The same solver reaches with arms: pass the posed shoulder as ``joint``, the parent's rotation as ``hips_rot``,
    the elbow bending along ``bend_axis`` 1 (down) with ``forward`` +1; ``geo`` is (shoulder, elbow, grip point)."""
    px, py = hips_pivot
    c, s_ = math.cos(math.radians(hips_rot)), math.sin(math.radians(hips_rot))
    hx, hy = geo.hip[0] - px, geo.hip[1] - py
    H = tuple(joint) if joint is not None else (px + c * hx - s_ * hy, py + s_ * hx + c * hy + dip)
    v1 = (geo.knee[0] - geo.hip[0], geo.knee[1] - geo.hip[1])
    v2 = (geo.ankle[0] - geo.knee[0], geo.ankle[1] - geo.knee[1])
    l1, l2 = math.hypot(*v1), math.hypot(*v2)
    dx, dy = target[0] - H[0], target[1] - H[1]
    dist = math.hypot(dx, dy)
    d = min(max(dist, abs(l1 - l2) * 1.001 + 1e-6), l1 + l2)
    beta = math.degrees(math.atan2(dy, dx))
    a = math.degrees(math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)))))
    best = None
    for sgn in (1, -1):
        phi1 = beta + sgn * a
        kx = H[0] + l1 * math.cos(math.radians(phi1))
        ky = H[1] + l1 * math.sin(math.radians(phi1))
        score = forward * ((kx, ky)[bend_axis] - ((H[0] + target[0]) / 2, (H[1] + target[1]) / 2)[bend_axis])
        if best is None or score > best[0]:
            best = (score, phi1)
    phi1 = best[1]
    K = (H[0] + l1 * math.cos(math.radians(phi1)), H[1] + l1 * math.sin(math.radians(phi1)))
    phi2 = _ang((target[0] - K[0], target[1] - K[1])) if dist < l1 + l2 - 1e-6 else phi1
    rho1, rho2 = _ang(v1), _ang(v2)
    w1 = _wrap(phi1 - rho1)
    w2 = _wrap(phi2 - rho2)
    return {"thigh": _wrap(w1 - hips_rot), "knee": _wrap(w2 - w1), "ankle": _wrap(foot_world_deg - w2),
            "short": max(0.0, dist - d), "knee_pos": K}


def _wrap(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


def walk_channels(w: Walk, t: float, geo: dict, hips_pivot, s: float, forward: int | None = None,
                  skirt: bool = False, hem_follow: float = 0.3) -> dict:
    """Pose channels for the legs, hips and arm counter-swing at time ``t``. ``geo``: {"l": LegGeometry, "r": ...}
    in art px; ``s`` world px per art px. Empty when the walk is not under way (the actor stands)."""
    g = gait_at(w, t)
    ch: dict = {}
    if t < w.t0 or t > w.end + 1e-9:
        return ch
    fw = forward if forward is not None else w.sign
    side = 0.0 if g["swinging"] in (None, w.lead) else 1.0     # which foot is in the air decides the sway side
    hips_rot = 1.2 * fw * (-1 if side else 1) * math.sin(math.pi * g["phase"]) if g["walking"] else 0.0
    tgts, pitches = {}, {}
    for f in FEET:
        rel = (g["pos"][f] - g["root"]) * w.sign / s      # foot position relative to the root, in art px
        tgts[f] = (geo[f].ankle[0] + rel, geo[f].ankle[1] - g["lift"][f] / s)
        pitches[f] = foot_pitch(g["u"]) * fw if g["swinging"] == f else 0.0
    # The hips drop exactly as far as the planted legs need to reach (a straight leg cannot span a long step), plus a
    # little cartoon bounce between steps: the planted foot stays on the ground at any stride length.
    need = 0.0
    for f in FEET:
        gm = geo[f]
        reach = (math.hypot(gm.knee[0] - gm.hip[0], gm.knee[1] - gm.hip[1]) + math.hypot(gm.ankle[0] - gm.knee[0], gm.ankle[1] - gm.knee[1]))
        dx, vy = tgts[f][0] - gm.hip[0], tgts[f][1] - gm.hip[1]
        room = (0.985 * reach) ** 2 - dx * dx
        need = max(need, vy - math.sqrt(room) if room > 0 else vy)
    dip = (max(need, 0.0) + 0.3 * g["dip"]) if g["walking"] else 0.0
    g["dip"] = dip
    for f in FEET:
        sol = solve_leg(geo[f], hips_pivot, hips_rot, dip, tgts[f], pitches[f], forward=fw)
        ch[f"thigh_{f}.rot"] = sol["thigh"]
        ch[f"knee_{f}.rot"] = sol["knee"]
        ch[f"ankle_{f}.rot"] = sol["ankle"]
    if skirt:   # a long hem is carried by the feet under it: forward with the stepping foot, a little up as it lifts
        for f in FEET:
            ch[f"skirt_{f}.x"] = hem_follow * (g["pos"][f] - g["root"]) * w.sign / s
            ch[f"skirt_{f}.y"] = -hem_follow * 0.6 * g["lift"][f] / s
    ch["hips.y"] = g["dip"]
    ch["hips.rot"] = hips_rot
    if w.arm_swing and g["walking"]:
        a = w.arm_swing * fw * (-1 if side else 1) * math.sin(math.pi * g["phase"])
        ch["shoulder_r.rot"] = a
        ch["shoulder_l.rot"] = -a
    return ch


def position_at(walks: list, x_start: float, t: float) -> float:
    """World x of the actor's root at time ``t`` given its (time-ordered) walks."""
    x = x_start
    for w in walks:
        if t < w.t0:
            return x
        if t >= w.end:
            x = w.x1
            continue
        return w.x0 + w.sign * gait_at(w, t)["root"]
    return x
