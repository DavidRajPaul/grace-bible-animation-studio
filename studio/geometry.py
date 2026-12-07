"""2D affine transforms, curve tessellation and analytic two-bone IK.

Conventions: x grows right, y grows down (image space). Angles are degrees;
a positive rotation turns clockwise on screen. A bone's local +y axis is the
direction the bone points in its rest pose (limbs hang down at rest).
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

Point = tuple[float, float]


class Affine:
    """Immutable 2D affine transform: x' = a*x + b*y + c, y' = d*x + e*y + f."""

    __slots__ = ("a", "b", "c", "d", "e", "f")

    def __init__(self, a=1.0, b=0.0, c=0.0, d=0.0, e=1.0, f=0.0):
        self.a, self.b, self.c, self.d, self.e, self.f = a, b, c, d, e, f

    @staticmethod
    def translate(x: float, y: float) -> "Affine":
        return Affine(1, 0, x, 0, 1, y)

    @staticmethod
    def rotate(degrees: float) -> "Affine":
        r = math.radians(degrees)
        cs, sn = math.cos(r), math.sin(r)
        return Affine(cs, -sn, 0, sn, cs, 0)

    @staticmethod
    def scale(sx: float, sy: float | None = None) -> "Affine":
        return Affine(sx, 0, 0, 0, sx if sy is None else sy, 0)

    def __matmul__(self, o: "Affine") -> "Affine":
        """self @ o applies o first, then self."""
        return Affine(
            self.a * o.a + self.b * o.d, self.a * o.b + self.b * o.e, self.a * o.c + self.b * o.f + self.c,
            self.d * o.a + self.e * o.d, self.d * o.b + self.e * o.e, self.d * o.c + self.e * o.f + self.f,
        )

    def apply(self, p: Sequence[float]) -> Point:
        x, y = p
        return (self.a * x + self.b * y + self.c, self.d * x + self.e * y + self.f)

    def apply_many(self, pts: Iterable[Sequence[float]]) -> list[Point]:
        a, b, c, d, e, f = self.a, self.b, self.c, self.d, self.e, self.f
        return [(a * x + b * y + c, d * x + e * y + f) for x, y in pts]

    def inverse(self) -> "Affine":
        det = self.a * self.e - self.b * self.d
        if abs(det) < 1e-12:
            raise ValueError("Singular transform")
        a, b, d, e = self.e / det, -self.b / det, -self.d / det, self.a / det
        return Affine(a, b, -(a * self.c + b * self.f), d, e, -(d * self.c + e * self.f))

    @property
    def origin(self) -> Point:
        return (self.c, self.f)

    @property
    def angle(self) -> float:
        """World angle (degrees) of the local +y axis relative to straight down."""
        return math.degrees(math.atan2(-self.b, self.e))

    @property
    def scale_factor(self) -> float:
        return math.sqrt(abs(self.a * self.e - self.b * self.d))

    def tuple(self):
        return (self.a, self.b, self.c, self.d, self.e, self.f)


def direction_angle(dx: float, dy: float) -> float:
    """Angle (degrees) that rotates the local +y axis onto vector (dx, dy)."""
    return math.degrees(math.atan2(-dx, dy))


def two_bone_ik(root: Point, target: Point, l1: float, l2: float, bend: float = 1.0) -> tuple[float, float, Point, float]:
    """Solve a planar two-bone chain.

    Returns (upper_world_angle, lower_relative_angle, reached_point, stretch_error).
    ``bend`` (+1/-1) chooses which side the middle joint (knee/elbow) bends to.
    Unreachable targets are clamped to 99.9% of full extension so the limb never
    snaps straight; ``stretch_error`` reports the remaining distance.
    """
    dx, dy = target[0] - root[0], target[1] - root[1]
    dist = math.hypot(dx, dy)
    max_reach = (l1 + l2) * 0.999
    min_reach = abs(l1 - l2) * 1.001 + 1e-6
    d = min(max(dist, min_reach), max_reach)
    base = direction_angle(dx, dy) if dist > 1e-9 else 0.0
    cos_a = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    a = math.degrees(math.acos(max(-1.0, min(1.0, cos_a))))
    cos_k = (l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2)
    k = 180.0 - math.degrees(math.acos(max(-1.0, min(1.0, cos_k))))
    upper = base + bend * a
    lower = -bend * k
    r = math.radians(base)
    reached = (root[0] - d * math.sin(r), root[1] + d * math.cos(r))
    return upper, lower, reached, dist - d


def catmull_rom(points: Sequence[Point], closed: bool = True, samples: int = 6) -> list[Point]:
    """Smooth a control polygon with a centripetal-free uniform Catmull-Rom spline."""
    n = len(points)
    if n < 3:
        return list(points)
    out: list[Point] = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = points[(i - 1) % n] if closed else points[max(i - 1, 0)]
        p1 = points[i]
        p2 = points[(i + 1) % n]
        p3 = points[(i + 2) % n] if closed else points[min(i + 2, n - 1)]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    if not closed:
        out.append(tuple(points[-1]))
    return out


def ellipse_points(cx: float, cy: float, rx: float, ry: float, rotate: float = 0.0, samples: int = 40) -> list[Point]:
    r = math.radians(rotate)
    cs, sn = math.cos(r), math.sin(r)
    pts = []
    for i in range(samples):
        t = 2 * math.pi * i / samples
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * cs - y * sn, cy + x * sn + y * cs))
    return pts


def capsule_points(a: Point, b: Point, ra: float, rb: float, samples: int = 10) -> list[Point]:
    """Tapered limb outline between two joint centres."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ang = math.atan2(dy, dx)
    pts = []
    for i in range(samples + 1):
        t = ang - math.pi / 2 + math.pi * i / samples
        pts.append((b[0] + rb * math.cos(t), b[1] + rb * math.sin(t)))
    for i in range(samples + 1):
        t = ang + math.pi / 2 + math.pi * i / samples
        pts.append((a[0] + ra * math.cos(t), a[1] + ra * math.sin(t)))
    return pts


def smoothstep(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def ease_value(kind: str, u: float) -> float:
    """Camera/move easing: 'linear', 'ease' (slow in/out), 'in', 'out'."""
    u = max(0.0, min(1.0, u))
    if kind == "linear":
        return u
    if kind == "in":
        return u * u * u
    if kind == "out":
        return 1 - (1 - u) ** 3
    return u * u * u * (u * (u * 6 - 15) + 10)
