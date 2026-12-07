"""Regression tests for camera-planning envelopes (not visual acceptance)."""
import unittest
from pathlib import Path
from studio.project import Project
from studio.script import Compiler
from studio.plan import camera_at

ROOT = Path(__file__).resolve().parents[1]


class FramingTests(unittest.TestCase):
    def setUp(self):
        self.project = Project.load(ROOT / "projects/riverside_demo/project.json")
        self.compiler = Compiler(self.project, animatic=True)
        self.compiler.loc = self.project.location("riverbank", load_pixels=False)
        self.compiler.scene = {
            "actors": {"mira": {"character": "mira", "mark": [900, 1000], "scale": 1}},
            "actions": [],
        }
        self.compiler.aspect = 9 / 16

    def test_actor_scale_changes_envelope(self):
        small = self.compiler._frame("two", ["mira"], [], 0, 1)
        self.compiler.scene["actors"]["mira"]["scale"] = 1.5
        large = self.compiler._frame("two", ["mira"], [], 0, 1)
        self.assertGreater(large[2], small[2])
        self.assertLess(large[1], small[1])

    def test_walk_interpolation_and_reversal(self):
        self.compiler.scene["actions"] = [
            {"type": "walk", "actor": "mira", "start": 0, "end": 2, "to": 1300},
            {"type": "walk", "actor": "mira", "start": 2, "end": 4, "to": 900},
        ]
        self.assertAlmostEqual(self.compiler._positions_at(1)["mira"], 1100)
        self.assertAlmostEqual(self.compiler._positions_at(3)["mira"], 1100)
        # The intermediate excursion must contribute to the framing envelope.
        moving = self.compiler._frame("two", ["mira"], [], 0, 4)
        self.compiler.scene["actions"] = []
        still = self.compiler._frame("two", ["mira"], [], 0, 4)
        self.assertGreater(moving[2], still[2])

    def test_vertical_prop_point_changes_framing(self):
        base = self.compiler._frame("two", ["mira"], [], 0, 1)
        prop = self.compiler._frame("two", ["mira"], [(900, 200)], 0, 1)
        self.assertGreater(prop[2], base[2])
        plan = {"shots": [{"start": 0, "end": 1, "camera": prop}]}
        x, y, w, h = camera_at(plan, .5, 9 / 16,
                               (self.compiler.loc.width, self.compiler.loc.height))
        self.assertLessEqual(y, 200)
        self.assertGreaterEqual(y + h, 1000)

    def test_portrait_close_is_close_not_full_body(self):
        from types import SimpleNamespace
        self.compiler.state = {"mira": SimpleNamespace(facing=1)}
        close = self.compiler._frame("close", ["mira"], [], 0, 1, "mira")
        self.assertLessEqual(close[2], self.project.characters["mira"].rig.height * 0.51)
