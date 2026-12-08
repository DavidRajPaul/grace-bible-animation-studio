"""World scale (metres): ground-plane calibration, profile checks, explicit story overrides and metric
actors in scenes. Synthetic art only."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from studio.raster_scene import Scene
from studio.validation import ManifestError
from studio.world_scale import GroundScale, check_character, child_height, load_profile
from tests.test_raster import make_pack, sha

REPO = Path(__file__).resolve().parents[1]
PROF = load_profile(REPO)


class GroundScaleTests(unittest.TestCase):
    def test_px_per_metre_grows_below_the_horizon(self):
        g = GroundScale({"horizon_y": 100, "references": [{"kind": "door", "base": [0, 200], "height_px": 190}]}, PROF)
        self.assertAlmostEqual(g.px_per_m(200), 100.0)          # 1.9 m door, 190 px
        self.assertAlmostEqual(g.px_per_m(300), 200.0)          # twice as far below the horizon: twice the scale
        self.assertAlmostEqual(g.metres(300, 340), 1.7)
        with self.assertRaises(ManifestError):
            g.px_per_m(90)                                      # above the horizon is not ground

    def test_horizon_is_fitted_from_two_depths(self):
        refs = [{"height_m": 1.0, "base": [0, 200], "height_px": 50}, {"height_m": 1.0, "base": [0, 300], "height_px": 100}]
        g = GroundScale({"references": refs}, PROF)
        self.assertAlmostEqual(g.horizon, 100.0, places=4)
        with self.assertRaises(ManifestError):
            GroundScale({"references": refs[:1]}, PROF)          # one depth and no horizon cannot be calibrated

    def test_report_flags_out_of_range_plate_elements(self):
        g = GroundScale({"horizon_y": 100, "references": [{"kind": "door", "base": [0, 200], "height_px": 190}],
                         "checks": [{"name": "giant grass", "kind": "short_grass", "base": [0, 300], "height_px": 120},
                                    {"name": "reeds", "kind": "reeds", "base": [0, 300], "height_px": 200}]}, PROF)
        rep = g.report()
        self.assertEqual([w.split(" ")[0] for w in rep["warnings"]], ["giant"])
        self.assertEqual({i["name"]: i["metres"] for i in rep["items"]}["reeds"], 1.0)

    def test_invalid_references_are_refused(self):
        for r in ({"kind": "spaceship", "base": [0, 200], "height_px": 10}, {"kind": "door", "base": [0, 200], "height_px": -5},
                  {"kind": "door", "height_px": 10}):
            with self.subTest(r), self.assertRaises(ManifestError):
                GroundScale({"horizon_y": 100, "references": [r]}, PROF)


class GroundScaleGuardTests(unittest.TestCase):
    """Malformed, non-finite, negative, above-horizon, unknown and contradictory calibration records are refused."""
    DOOR = {"kind": "door", "base": [0, 200], "height_px": 190}
    NAN, INF = float("nan"), float("inf")

    def refuses(self, spec):
        with self.assertRaises(ManifestError):
            GroundScale(spec, PROF)

    def test_malformed_records(self):
        for bad in ("door", 7, None, ["door"]):
            with self.subTest(reference=bad):
                self.refuses({"horizon_y": 100, "references": [bad]})
            with self.subTest(check=bad):
                self.refuses({"horizon_y": 100, "references": [self.DOOR], "checks": [bad]})
        self.refuses({"horizon_y": 100, "references": [self.DOOR], "checks": {"kind": "rock"}})
        self.refuses({"horizon_y": 100, "references": [dict(self.DOOR, base=[0])]})
        self.refuses({"horizon_y": 100, "references": [dict(self.DOOR, base=[0, "200"])]})
        self.refuses({"horizon_y": 100, "references": [dict(self.DOOR, name=5)]})
        self.refuses({"horizon_y": 100, "references": [self.DOOR], "residual_tolerance": 2})

    def test_non_finite_and_negative_values(self):
        for k, v in (("height_px", self.NAN), ("height_px", self.INF), ("height_px", 0), ("height_px", -190),
                     ("height_m", self.NAN), ("height_m", self.INF), ("height_m", -1.9), ("height_m", 0),
                     ("base", [0, self.NAN]), ("base", [self.INF, 200])):
            with self.subTest(field=k, value=v):
                self.refuses({"horizon_y": 100, "references": [dict(self.DOOR, **{k: v})]})
                self.refuses({"horizon_y": 100, "references": [self.DOOR], "checks": [{"kind": "rock", "base": [0, 300],
                                                                                       "height_px": 20, k: v}]})
        for h in (self.NAN, self.INF, "100"):
            with self.subTest(horizon=h):
                self.refuses({"horizon_y": h, "references": [self.DOOR]})

    def test_points_above_the_horizon(self):
        self.refuses({"horizon_y": 100, "references": [self.DOOR, {"kind": "rock", "base": [0, 90], "height_px": 5}]})
        self.refuses({"horizon_y": 100, "references": [self.DOOR], "checks": [{"kind": "rock", "base": [0, 60], "height_px": 5}]})
        with self.assertRaises(ManifestError):
            GroundScale({"horizon_y": 100, "references": [self.DOOR]}, PROF).px_per_m(self.NAN)

    def test_unknown_kinds_and_explicit_custom(self):
        self.refuses({"horizon_y": 100, "references": [self.DOOR], "checks": [{"kind": "spaceship", "base": [0, 300], "height_px": 20}]})
        self.refuses({"horizon_y": 100, "references": [{"kind": "spaceship", "height_m": 3, "base": [0, 200], "height_px": 300}]})
        self.refuses({"horizon_y": 100, "references": [{"kind": "custom", "base": [0, 200], "height_px": 60}]})   # custom needs height_m
        self.refuses({"horizon_y": 100, "references": [self.DOOR], "checks": [{"base": [0, 300], "height_px": 20}]})  # say custom
        g = GroundScale({"horizon_y": 100, "references": [self.DOOR, {"name": "jar", "kind": "custom", "height_m": 0.6, "base": [0, 200], "height_px": 60}],
                         "checks": [{"name": "statue", "kind": "custom", "base": [0, 300], "height_px": 400}]}, PROF)
        statue = [i for i in g.report()["items"] if i["name"] == "statue"][0]
        self.assertTrue(statue["unprofiled"])
        self.assertIsNone(statue["range"])
        self.assertAlmostEqual(statue["metres"], 2.0)

    def test_contradictory_references(self):
        jar = {"name": "jar", "height_m": 0.6, "base": [0, 200], "height_px": 60}
        GroundScale({"horizon_y": 100, "references": [self.DOOR, jar]}, PROF)                  # consistent: 100 px/m
        self.refuses({"horizon_y": 100, "references": [self.DOOR, dict(jar, height_px=120)]})  # jar says 200 px/m
        GroundScale({"horizon_y": 100, "residual_tolerance": 0.5, "references": [self.DOOR, dict(jar, height_px=75)]}, PROF)
        refs = [{"height_m": 1.0, "base": [0, 200], "height_px": 50}, {"height_m": 1.0, "base": [0, 300], "height_px": 100},
                {"height_m": 1.0, "base": [0, 250], "height_px": 140}]                             # third breaks the line
        self.refuses({"references": refs})

    def test_report_states_its_anchors(self):
        rep = GroundScale({"horizon_y": 100, "references": [self.DOOR]}, PROF).report()
        self.assertEqual(rep["anchors"], ["door = 1.9 m (door default)"])
        self.assertIn("assume", rep["conditional"])
        self.assertAlmostEqual(rep["items"][0]["residual"], 0.0)


class ProfileTests(unittest.TestCase):
    def test_child_heights_interpolate_the_anchors(self):
        self.assertAlmostEqual(child_height(PROF, 5, "boy"), 1.10)
        self.assertAlmostEqual(child_height(PROF, 7, "girl"), (1.15 + 1.27) / 2)
        with self.assertRaises(ManifestError):
            child_height(PROF, 30, "girl")

    def test_unusual_height_needs_a_story_reason(self):
        ok = {"sex": "male", "age_family": "adult", "height_m": 1.75}
        self.assertEqual(check_character(PROF, "a", ok), [])
        tall = dict(ok, height_m=2.05)
        with self.assertRaisesRegex(ManifestError, "height_reason"):
            check_character(PROF, "a", tall)
        self.assertTrue(check_character(PROF, "a", dict(tall, height_reason="Goliath"))[0].startswith("a: story height override"))
        child = {"sex": "female", "age_family": "school_age", "age": 8, "height_m": 1.75}
        with self.assertRaises(ManifestError):                   # an adult-sized eight-year-old is not silently accepted
            check_character(PROF, "c", child)
        with self.assertRaises(ManifestError):
            check_character(PROF, "b", dict(ok, body_type="giant"))


class MetricSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.pack, rig = make_pack(cls.root)
        rig["stature_px"] = rig["height_px"] * 0.95
        (cls.root / "fig.json").write_text(json.dumps(rig))
        (cls.root / "library").mkdir()
        shutil.copy(REPO / "library" / "world_scale.json", cls.root / "library" / "world_scale.json")
        lib = {"version": 1, "materials": {}, "families": {"body": {"b": {}}, "head": {"h": {"body": "b"}}},
               "characters": {"fig": {"rig": "fig.json", "body": "b", "head": "h", "sex": "male", "age_family": "adult", "height_m": 1.7}}}
        (cls.root / "library" / "asset_manifest.json").write_text(json.dumps(lib))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def scene(self, actors, scale=True, name="s"):
        plan = {"fps": 10, "resolution": [90, 160], "duration": 1.0,
                "location": {"image": "environments/plate.png", "sha256": sha(self.pack / "environments/plate.png")},
                "actors": actors, "dialogue": [], "shots": [{"start": 0, "end": 1.0, "from": [150, 120, 160]}]}
        if scale:
            plan["location"]["scale"] = {"horizon_y": 60, "references": [{"kind": "door", "base": [300, 160], "height_px": 95}]}
        d = self.root / "proj" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "scene.json").write_text(json.dumps(plan))
        return Scene(d / "scene.json", self.pack, None, None, cache=self.root / "cache", root=self.root)

    def test_actor_height_follows_metres_and_depth(self):
        s = self.scene({"a": {"rig": "fig.json", "x": 100, "y": 160}, "b": {"rig": "fig.json", "x": 200, "y": 190}})
        rep = s.scale_report["actors"]
        self.assertAlmostEqual(rep["a"]["px_per_m"], 50.0)
        self.assertAlmostEqual(rep["a"]["stature_px"], 85.0)    # 1.7 m sole to crown at 50 px/m
        self.assertAlmostEqual(s.actors["a"]["height"], 85.0 / 0.95, places=3)   # whole drawing incl. hair
        self.assertAlmostEqual(s.actors["b"]["height"] / s.actors["a"]["height"], 130 / 100)   # nearer = larger

    def test_pixel_heights_and_unexplained_overrides_are_refused_on_calibrated_plates(self):
        with self.assertRaisesRegex(ManifestError, "height_m"):
            self.scene({"a": {"rig": "fig.json", "x": 100, "y": 160, "height": 90}}, name="px")
        with self.assertRaisesRegex(ManifestError, "height_reason"):
            self.scene({"a": {"rig": "fig.json", "x": 100, "y": 160, "height_m": 1.5}}, name="ovr")
        s = self.scene({"a": {"rig": "fig.json", "x": 100, "y": 160, "height_m": 1.5, "height_reason": "story: a short man"}}, name="ok")
        self.assertAlmostEqual(s.scale_report["actors"]["a"]["height_m"], 1.5)
        with self.assertRaisesRegex(ManifestError, "calibrated location"):
            self.scene({"a": {"rig": "fig.json", "x": 100, "y": 160, "height_m": 1.7, "height": 90}}, scale=False, name="mix")

    def test_repository_scene_and_scale_board_are_valid(self):
        p = REPO / "projects" / "v06_world_scale_riverbank" / "scene.json"
        spec = json.loads(p.read_text())["location"]["scale"]
        rep = GroundScale(spec, PROF).report()
        self.assertEqual(rep["warnings"], [])
        board = json.loads((REPO / "library" / "scale_boards" / "v06_cast.json").read_text())
        from tools.scale_board import status_tags
        for f in board["figures"]:
            self.assertEqual(len(status_tags(f)), 2, f["label"])     # art and rig are separate axes
            if f["rig"] == "full_body":
                self.assertEqual(f["art"], "approved", f["label"])
            if f["art"] != "planned":   # planned assets have no art yet, only a height
                self.assertGreater(f["sole_y"], f["crown_y"], f["label"])
            self.assertGreater(f["height_m"], 0.5)


if __name__ == "__main__":
    unittest.main()
