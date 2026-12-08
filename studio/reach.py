"""Arm reach and prop contact for painted rigs (documentation/LOCOMOTION.md, "Reaching and handing over").

``reach_arm`` solves shoulder and elbow rotations (two-bone IK, elbow bending down) so a rig's palm socket lands on a
world point; the torso's own pose (hips, chest, root) is taken into account, so a leaning or dipping body still
touches the target. ``Handoff`` describes a prop passed from one actor's socket to another's: the prop is carried at
the giver's palm, travels between the two palms while both hands meet at the same world point, and is carried by the
receiver afterwards. Contact is measured (``contact_gap``), never assumed.
"""
from __future__ import annotations

import math

import numpy as np

from .locomotion import LegGeometry, solve_leg
from .validation import require


def _rot_deg(m: np.ndarray) -> float:
    return math.degrees(math.atan2(float(m[1, 0]), float(m[0, 0])))


def arm_geometry(rig, side: str) -> LegGeometry:
    b = rig.m["bones"]
    sock = rig.m.get("sockets", {}).get(f"palm_{side}")
    require(sock is not None and f"shoulder_{side}" in b and f"elbow_{side}" in b,
            f"{rig.id}: reaching with the {side} arm needs shoulder_{side}, elbow_{side} and a palm_{side} socket")
    return LegGeometry(tuple(map(float, b[f"shoulder_{side}"]["pivot"])), tuple(map(float, b[f"elbow_{side}"]["pivot"])),
                       tuple(map(float, sock["at"])))


def reach_arm(rig, side: str, ch: dict, place: np.ndarray, target_world, palm_deg: float | None = None) -> dict:
    """Shoulder, elbow and wrist rotations (degrees) putting the palm socket on ``target_world`` (world px) for the
    pose ``ch`` placed by ``place`` (3x3 or 2x3 art -> world affine). Returns {} entries plus ``short`` (px unreachable)."""
    require(len(target_world) == 2 and all(math.isfinite(float(v)) for v in target_world), f"{rig.id}: reach target must be a finite [x, y]")
    geo = arm_geometry(rig, side)
    A = np.vstack([np.asarray(place, np.float64)[:2], [0, 0, 1]])
    inv = np.linalg.inv(A)
    t_art = inv @ np.array([float(target_world[0]), float(target_world[1]), 1.0])
    # the shoulder's posed position and the rotation its parent (chest) has already applied
    G = rig.pose({c: v for c, v in ch.items() if not c.startswith((f"shoulder_{side}", f"elbow_{side}", f"wrist_{side}"))})
    Gs = np.asarray(G[f"shoulder_{side}"], np.float64)
    sh = Gs[:, :2] @ np.asarray(geo.hip) + Gs[:, 2]
    parent_rot = _rot_deg(np.asarray(G[f"shoulder_{side}"]))
    sock = rig.m["sockets"][f"palm_{side}"]
    sol = solve_leg(geo, (0, 0), parent_rot, 0.0, (float(t_art[0]), float(t_art[1])), 0.0, forward=1, bend_axis=1, joint=(float(sh[0]), float(sh[1])))
    w2 = parent_rot + sol["thigh"] + sol["knee"]
    wrist = 0.0 if palm_deg is None else _wrap(float(palm_deg) - float(sock.get("angle", 0)) - w2)
    return {f"shoulder_{side}.rot": sol["thigh"], f"elbow_{side}.rot": sol["knee"], f"wrist_{side}.rot": wrist, "short": sol["short"]}


def _wrap(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


def contact_gap(p, q) -> float:
    """Distance (world px) between a prop's grip point and a palm socket."""
    return float(np.linalg.norm(np.asarray(p, np.float64) - np.asarray(q, np.float64)))
