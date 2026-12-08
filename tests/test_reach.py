"""Arm reach IK and handoff contact (synthetic two-bone arm, no private art)."""
import unittest

import numpy as np

from studio.reach import arm_geometry, contact_gap, reach_arm
from studio.validation import ManifestError


class FakeRig:
    """Just enough of a rig for reach: bones, a palm socket and a rotation-aware pose()."""
    id = "fake"
    m = {"bones": {"shoulder_r": {"pivot": [100, 100]}, "elbow_r": {"pivot": [100, 160]}},
         "sockets": {"palm_r": {"at": [100, 220], "angle": 0}}}

    def pose(self, ch):
        import math
        a = math.radians(ch.get("shoulder_r.rot", 0.0))
        c, s = math.cos(a), math.sin(a)
        return {"shoulder_r": np.array([[1, 0, 0], [0, 1, 0]], float)}


PLACE = np.array([[1.0, 0, 50], [0, 1.0, 20], [0, 0, 1]])


def palm_world(sol, rig=FakeRig):
    """Forward kinematics of the planar arm, in art space then the placement."""
    import math
    g = arm_geometry(rig, "r")
    a1 = math.radians(sol["shoulder_r.rot"])
    a2 = a1 + math.radians(sol["elbow_r.rot"])
    ux, uy = g.knee[0] - g.hip[0], g.knee[1] - g.hip[1]
    vx, vy = g.ankle[0] - g.knee[0], g.ankle[1] - g.knee[1]
    rot = lambda x, y, a: (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
    e = rot(ux, uy, a1)
    p = rot(vx, vy, a2)
    return np.array([g.hip[0] + e[0] + p[0] + 50, g.hip[1] + e[1] + p[1] + 20])


class ReachTests(unittest.TestCase):
    def test_palm_lands_on_a_reachable_target(self):
        target = (50 + 160, 20 + 190)
        sol = reach_arm(FakeRig(), "r", {}, PLACE, target)
        self.assertEqual(sol["short"], 0.0)
        self.assertLess(contact_gap(palm_world(sol), target), 0.5)

    def test_unreachable_target_reports_the_shortfall(self):
        sol = reach_arm(FakeRig(), "r", {}, PLACE, (50 + 100, 20 + 900))
        self.assertGreater(sol["short"], 100)

    def test_bad_targets_and_missing_sockets_are_refused(self):
        with self.assertRaises(ManifestError):
            reach_arm(FakeRig(), "r", {}, PLACE, (float("nan"), 0))
        with self.assertRaises(ManifestError):
            arm_geometry(FakeRig(), "l")

    def test_contact_gap_is_euclidean(self):
        self.assertAlmostEqual(contact_gap((0, 0), (3, 4)), 5.0)


if __name__ == "__main__":
    unittest.main()
