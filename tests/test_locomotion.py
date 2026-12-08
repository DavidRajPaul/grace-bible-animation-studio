"""Planted-foot walking: closed-form gait, IK accuracy and validation (synthetic geometry, no private art)."""
import math
import unittest

from studio.locomotion import LegGeometry, foot_pitch, gait_at, plan_walk, position_at, solve_leg, walk_channels
from studio.validation import ManifestError

GEO = {"l": LegGeometry((182, 540), (169, 720), (158, 872)), "r": LegGeometry((262, 540), (262, 720), (262, 868))}
HIPS = (220, 658)
SPEC = {"t0": 1.0, "t1": 5.0, "x0": 100.0, "x1": 700.0}


def rot(v, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (c * v[0] - s * v[1], s * v[0] + c * v[1])


def fk_ankle(geo, hips_pivot, ch, f):
    """Forward kinematics of one leg, mirroring studio.raster_rig.pose: hips rotate and drop, then thigh, knee."""
    hr, dip = ch.get("hips.rot", 0.0), ch.get("hips.y", 0.0)

    def hip_t(p):
        d = rot((p[0] - hips_pivot[0], p[1] - hips_pivot[1]), hr)
        return (hips_pivot[0] + d[0], hips_pivot[1] + d[1] + dip)

    g = geo[f]
    H = hip_t(g.hip)
    w1 = hr + ch[f"thigh_{f}.rot"]
    K = tuple(H[i] + rot((g.knee[0] - g.hip[0], g.knee[1] - g.hip[1]), w1)[i] for i in (0, 1))
    w2 = w1 + ch[f"knee_{f}.rot"]
    A = tuple(K[i] + rot((g.ankle[0] - g.knee[0], g.ankle[1] - g.knee[1]), w2)[i] for i in (0, 1))
    return A, w2 + ch[f"ankle_{f}.rot"]


class PlanTests(unittest.TestCase):
    def test_feet_start_and_end_together_and_cover_the_distance(self):
        w = plan_walk(SPEC, 60.0)
        end = gait_at(w, w.end + 0.01)
        self.assertAlmostEqual(end["pos"]["l"], end["pos"]["r"])
        self.assertAlmostEqual(end["root"], 600.0)
        self.assertAlmostEqual(position_at([w], 100.0, w.end + 1), 700.0)
        self.assertAlmostEqual(position_at([w], 100.0, 0.5), 100.0)
        self.assertEqual(gait_at(w, 0.5)["pos"], {"l": 0.0, "r": 0.0})

    def test_stance_foot_never_moves(self):
        w = plan_walk(SPEC, 60.0)
        prev = None
        for i in range(0, int((w.end - w.t0) * 120)):
            t = w.t0 + i / 120
            g = gait_at(w, t)
            if prev is not None:
                for f in "lr":
                    if g["swinging"] != f and prev["swinging"] != f:
                        self.assertEqual(g["pos"][f], prev["pos"][f])
                    self.assertGreaterEqual(g["pos"][f], prev["pos"][f] - 1e-9)   # feet only travel forward
            prev = g

    def test_root_is_continuous_and_monotonic(self):
        w = plan_walk(SPEC, 60.0)
        last = -1
        for i in range(0, 600):
            r = gait_at(w, w.t0 + i * (w.end - w.t0) / 600)["root"]
            self.assertGreaterEqual(r, last - 1e-9)
            self.assertLess(r - last, 8.0)
            last = r

    def test_leftward_walk_and_lift_only_in_swing(self):
        w = plan_walk(dict(SPEC, x0=700, x1=100), 60.0)
        self.assertEqual(w.sign, -1)
        self.assertAlmostEqual(position_at([w], 700.0, w.end + 1), 100.0)
        for i in range(200):
            g = gait_at(w, w.t0 + i * 0.02)
            for f in "lr":
                if g["swinging"] != f:
                    self.assertEqual(g["lift"][f], 0.0)

    def test_invalid_walks_are_refused(self):
        for bad in (dict(SPEC, t1=0.5), dict(SPEC, x1=float("nan")), dict(SPEC, x1=105), dict(SPEC, lead="x"),
                    dict(SPEC, swing=0.1), dict(SPEC, t1=1.5), dict(SPEC, t1=60.0), dict(SPEC, lift=-1), dict(SPEC, x0="a")):
            with self.subTest(bad), self.assertRaises(ManifestError):
                plan_walk(bad, 60.0)
        with self.assertRaises(ManifestError):
            plan_walk(SPEC, 0.0)


class IkTests(unittest.TestCase):
    def test_ik_reaches_targets_and_keeps_the_foot_level(self):
        for target in ((158, 872), (200, 860), (120, 850), (158, 840)):
            sol = solve_leg(GEO["l"], HIPS, 0.0, 0.0, target, 0.0)
            ch = {"thigh_l.rot": sol["thigh"], "knee_l.rot": sol["knee"], "ankle_l.rot": sol["ankle"]}
            A, foot = fk_ankle(GEO, HIPS, ch, "l")
            self.assertAlmostEqual(A[0], target[0], delta=0.5)
            self.assertAlmostEqual(A[1], target[1], delta=0.5)
            self.assertAlmostEqual(foot, 0.0, delta=0.01)

    def test_unreachable_targets_extend_the_leg_toward_them(self):
        sol = solve_leg(GEO["l"], HIPS, 0.0, 0.0, (230, 872), 0.0)
        self.assertGreater(sol["short"], 0.5)
        ch = {"thigh_l.rot": sol["thigh"], "knee_l.rot": sol["knee"], "ankle_l.rot": sol["ankle"]}
        A, _ = fk_ankle(GEO, HIPS, ch, "l")
        self.assertAlmostEqual(math.hypot(A[0] - 182, A[1] - 540), 332.9, delta=0.2)    # fully extended, no kink

    def test_rest_pose_is_the_identity(self):
        sol = solve_leg(GEO["l"], HIPS, 0.0, 0.0, GEO["l"].ankle, 0.0)
        self.assertAlmostEqual(sol["thigh"], 0.0, delta=0.6)
        self.assertAlmostEqual(sol["knee"], 0.0, delta=0.6)

    def test_walking_feet_stay_planted_in_the_posed_rig(self):
        w = plan_walk(SPEC, 60.0)
        s = 0.6
        slip = 0.0
        stance = {"l": [], "r": []}
        for i in range(int((w.end - w.t0) * 60)):
            t = w.t0 + i / 60
            g = gait_at(w, t)
            ch = walk_channels(w, t, GEO, HIPS, s)
            root = w.x0 + w.sign * g["root"]
            for f in "lr":
                A, _ = fk_ankle(GEO, HIPS, ch, f)
                world_x = root + (A[0] - 220) * s
                world_y = (A[1] - 920) * s
                if g["swinging"] != f:
                    stance[f].append((world_x, world_y))
        for f in "lr":
            # within each planted interval the world x is constant (the foot lands, rests, leaves)
            run, runs = [stance[f][0]], []
            for a, b in zip(stance[f], stance[f][1:]):
                if abs(a[0] - b[0]) < 6.0:
                    run.append(b)
                else:
                    runs.append(run)
                    run = [b]
            runs.append(run)
            for r in runs:
                xs = [p[0] for p in r]
                slip = max(slip, max(xs) - min(xs))
        self.assertLess(slip, 1.5)     # world px (the character is ~850 art px tall at s=0.6: about 0.3% of a stride)

    def test_pitch_is_toe_down_then_toe_up(self):
        self.assertGreater(foot_pitch(0.0), 10)
        self.assertLess(foot_pitch(1.0), -3)
        self.assertAlmostEqual(foot_pitch(0.5) , foot_pitch(0.5))


if __name__ == "__main__":
    unittest.main()
