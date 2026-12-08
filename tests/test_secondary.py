"""Wind, anchored secondary motion, depth layers and the asset manifest (0.5).

Synthetic art only: the approved pack is private. These check engine behaviour and
reproducibility, not artistic quality.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from studio.assets import AssetLibrary
from studio.raster_rig import apply, load_rig, resolve_extends
from studio.raster_scene import Scene, render_frame
from studio.secondary import Material, chains_from_manifest, simulate
from studio.validation import ManifestError
from studio.wind import Wind
from tests.test_raster import make_pack, sha

LIB = {
    "version": 1,
    "materials": {"light": {"freq_hz": 1.7, "damping": 0.25, "wind_deg": 20},
                  "heavy": {"freq_hz": 0.9, "damping": 0.45, "wind_deg": 4}},
    "families": {"body": {"fig_body": {}}, "head": {"fig_head": {"body": "fig_body"}}},
    "characters": {"fig": {"body": "fig_body", "head": "fig_head",
                           "costume": {"cape": {"family": "fig_body", "parts": ["cape"], "chains": ["cape"], "material": "light"}},
                           "sockets": ["palm_r"],
                           "hands": {"r": {"open": {"kind": "art", "channels": {}},
                                           "bent": {"kind": "deform", "channels": {"elbow_r.rot": 20}},
                                           "grip": {"kind": "missing", "note": "needs art"}}}}},
}


def add_cape(rig: dict) -> dict:
    """Give the synthetic figure a cloth panel hanging from the chest, on a two-bone chain."""
    rig = copy.deepcopy(rig)
    rig["bones"]["cape1"] = {"parent": "chest", "pivot": [45, 150]}
    rig["bones"]["cape2"] = {"parent": "cape1", "pivot": [45, 175]}
    rig["parts"].insert(1, {"name": "cape", "z": 1, "mesh_step": 5, "falloff": 6, "hide_source": True,
                            "polygons": [[[36, 120], [56, 120], [56, 200], [36, 200]]],
                            "skin": [{"bone": "chest", "from": [45, 120], "to": [45, 140], "pin": [[[30, 110], [60, 110], [60, 144], [30, 144]]]},
                                     {"bone": "cape1", "from": [45, 150], "to": [45, 175]},
                                     {"bone": "cape2", "from": [45, 175], "to": [45, 200]}]})
    rig["chains"] = [{"name": "cape", "bones": ["cape1", "cape2"], "tip": [45, 200], "material": "light", "limits": [-30, 30]}]
    return rig


class WindTests(unittest.TestCase):
    def test_still_air_is_zero(self):
        w = Wind({})
        self.assertTrue(w.still)
        self.assertEqual(w.strength(1.0, 50.0), 0.0)

    def test_pure_function_of_time_and_place(self):
        spec = {"direction": -1, "base": 0.1, "seed": "s", "gusts": [{"t": 1, "peak": 1}]}
        a, b = Wind(spec), Wind(spec)
        ts = np.linspace(0, 5, 50)
        np.testing.assert_array_equal(a.strength(ts, 300.0), b.strength(ts, 300.0))
        self.assertLess(np.max(a.strength(ts, 300.0)), 0)           # blows toward -x

    def test_gust_front_reaches_upwind_side_first(self):
        w = Wind({"direction": -1, "origin_x": 800, "front_speed": 100, "turbulence": 0,
                  "gusts": [{"t": 0, "peak": 1, "attack": 0.5, "hold": 0, "release": 0.5}]})
        self.assertGreater(w.envelope(1.5, 700), w.envelope(1.5, 200))   # front has reached x=700, not x=200
        self.assertGreater(w.envelope(6.5, 200), w.envelope(6.5, 700))

    def test_rejects_bad_envelope(self):
        with self.assertRaises(ManifestError):
            Wind({"gusts": [{"t": 0, "peak": 1, "attack": 0}]})


class ChainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pack, rig = make_pack(self.root)
        self.rig_manifest = add_cape(rig)
        self.lib = AssetLibrary(copy.deepcopy(LIB))
        self.chains = chains_from_manifest(self.rig_manifest, self.lib.materials)
        p = self.root / "cape.json"
        p.write_text(json.dumps(self.rig_manifest))
        self.rig = load_rig(p, self.pack)

    def tearDown(self):
        self.tmp.cleanup()

    def run_sim(self, wind, pose=None, chains=None, n=60):
        pose = pose or (lambda t: self.rig.pose({}))
        return simulate(chains or self.chains, pose, wind, lambda p: float(p[0]), 30, n)

    def test_still_air_and_still_body_stay_at_rest(self):
        res = self.run_sim(Wind({}))
        for arr in res["angles"].values():
            self.assertEqual(float(np.abs(arr).max()), 0.0)

    def test_replay_is_bit_identical(self):
        w = Wind({"direction": 1, "base": 0.3, "gusts": [{"t": 0.3, "peak": 1.0}]})
        sway = lambda t: self.rig.pose({"chest.rot": 6 * np.sin(3 * t)})
        a, b = self.run_sim(w, sway), self.run_sim(w, sway)
        for k in a["angles"]:
            np.testing.assert_array_equal(a["angles"][k], b["angles"][k])

    def test_wind_direction_and_limits(self):
        right = self.run_sim(Wind({"direction": 1, "base": 1.5}))["angles"]["cape1"]
        left = self.run_sim(Wind({"direction": -1, "base": 1.5}))["angles"]["cape1"]
        # a hanging panel pushed toward +x swings its tip to +x, i.e. negative rotation in y-down screen space
        self.assertLess(right[-1], 0)
        self.assertGreater(left[-1], 0)
        self.assertLessEqual(np.abs(right).max(), 30 * 1.25 + 1e-9)

    def test_heavy_cloth_moves_less_than_light(self):
        w = Wind({"direction": 1, "gusts": [{"t": 0.1, "peak": 1.0}]})
        light = self.run_sim(w)["angles"]["cape2"]
        heavy_spec = copy.deepcopy(self.rig_manifest)
        heavy_spec["chains"][0]["material"] = "heavy"
        heavy = self.run_sim(w, chains=chains_from_manifest(heavy_spec, self.lib.materials))["angles"]["cape2"]
        self.assertLess(np.abs(heavy).max(), np.abs(light).max())

    def test_body_motion_alone_drives_follow_through(self):
        jerk = lambda t: self.rig.pose({"chest.rot": 8.0 if t > 0.5 else 0.0})
        res = self.run_sim(Wind({}), jerk)["angles"]
        self.assertGreater(np.abs(res["cape1"]).max(), 0.5)
        self.assertLess(abs(res["cape1"][-1] - res["cape1"][-2]), 0.5)   # settling, not oscillating forever

    def test_root_stays_attached(self):
        G = self.rig.pose({"cape1.rot": 25, "cape2.rot": -20, "chest.rot": 5})
        pivot = self.rig.bones["cape1"].pivot
        np.testing.assert_allclose(apply(G["cape1"], pivot), apply(G["chest"], pivot), atol=1e-4)

    def test_chain_must_be_parent_linked(self):
        bad = copy.deepcopy(self.rig_manifest)
        bad["bones"]["cape2"]["parent"] = "chest"
        with self.assertRaises(ManifestError):
            chains_from_manifest(bad, self.lib.materials)


class AssetLibraryTests(unittest.TestCase):
    def test_incompatible_head_is_rejected(self):
        bad = copy.deepcopy(LIB)
        bad["families"]["body"]["other_body"] = {}
        bad["families"]["head"]["fig_head"]["body"] = "other_body"
        with self.assertRaises(ManifestError):
            AssetLibrary(bad)

    def test_missing_hand_art_is_refused_not_faked(self):
        lib = AssetLibrary(copy.deepcopy(LIB))
        self.assertEqual(lib.hand_pose("fig", "r", "bent"), {"elbow_r.rot": 20})
        with self.assertRaises(ManifestError):
            lib.hand_pose("fig", "r", "grip")

    def test_rig_must_provide_promised_layers(self):
        lib = AssetLibrary(copy.deepcopy(LIB))
        with tempfile.TemporaryDirectory() as d:
            _, rig = make_pack(Path(d))
        with self.assertRaises(ManifestError):
            lib.check_rig("fig", rig)              # no cape part / chain
        lib.check_rig("fig", add_cape(rig))

    def test_repository_manifest_matches_rigs(self):
        root = Path(__file__).resolve().parents[1]
        lib = AssetLibrary.load(root / "library" / "asset_manifest.json")
        for cid, c in lib.d["characters"].items():
            rp = root / c["rig"]
            lib.check_rig(cid, resolve_extends(json.loads(rp.read_text()), rp))   # costume variants extend a base rig
            chains_from_manifest(resolve_extends(json.loads(rp.read_text()), rp), lib.materials)


class WindySceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.pack, rig = make_pack(root)
        (root / "fig.json").write_text(json.dumps(add_cape(rig)))
        (root / "library").mkdir()
        (root / "library" / "asset_manifest.json").write_text(json.dumps(LIB))
        cls.plan = {
            "fps": 10, "resolution": [90, 160], "duration": 2.0,
            "wind": {"direction": -1, "base": 0.2, "origin_x": 360, "gusts": [{"t": 0.2, "peak": 1.0}]},
            "location": {"image": "environments/plate.png", "sha256": sha(cls.pack / "environments/plate.png"),
                         "reeds": [[[0, 140], [120, 140], [120, 170], [0, 170]]],
                         "layers": [{"name": "sky", "depth": 0.6, "polygons": [[[0, 0], [360, 0], [360, 90], [0, 90]]]},
                                    {"name": "front", "depth": 1.2, "polygons": [[[0, 185], [60, 185], [60, 200], [0, 200]]]}]},
            "actors": {"a": {"rig": "fig.json", "x": 100, "y": 190, "height": 100},
                       "b": {"rig": "fig.json", "x": 200, "y": 190, "height": 100}},
            "dialogue": [],
            "shots": [{"start": 0, "end": 2.0, "from": [140, 120, 160], "to": [160, 120, 150]}],
            "acting": {"a": {"look": [[0, "b"], [1.0, [300, 120]]], "weight": [[0, 0], [1, 0.8]], "hand.r": [[0, "open"], [1, "bent"]]},
                       "b": {"look": [[0, "a"]]}},
        }
        cls.root = root
        cls.scene = cls.make(cls.plan)

    @classmethod
    def make(cls, plan, name="scene"):
        d = cls.root / "proj" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "scene.json").write_text(json.dumps(plan))
        return Scene(d / "scene.json", cls.pack, None, None, cache=cls.root / "cache", root=cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_frames_do_not_depend_on_render_order(self):
        fresh = self.make(self.plan, "again")
        later = render_frame(self.scene, 15)
        first = render_frame(fresh, 15)
        np.testing.assert_array_equal(later, first)
        np.testing.assert_array_equal(render_frame(self.scene, 3), render_frame(fresh, 3))

    def test_cloth_moves_and_stats_are_reported(self):
        st = self.scene.secondary_stats["a"]["cape"]
        self.assertGreater(st["max_abs_deg"], 1.0)
        self.assertIn("cape1", self.scene.secondary_at("a", 1.0))

    def test_eye_lines_point_at_targets(self):
        gx_a, _ = self.scene.gaze("a", 0.5)       # a looks at b, who stands to screen right
        gx_b, _ = self.scene.gaze("b", 0.5)
        self.assertGreater(gx_a, 0.5)
        self.assertLess(gx_b, -0.5)

    def test_weight_shift_keeps_feet_planted(self):
        rig = self.scene.actors["a"]["rig"]
        ch, _, _ = self.scene.channels("a", 1.5)
        self.assertGreater(ch["hips.x"], 2.0)
        G = rig.pose(ch)
        self.assertLess(np.linalg.norm(apply(G["root"], rig.foot) - rig.foot), 1e-4)

    def test_unknown_look_target_and_missing_hand_art_are_rejected(self):
        for acting in ({"a": {"look": [[0, "nobody"]]}}, {"a": {"hand.r": [[0, "grip"]]}}):
            bad = dict(self.plan, acting=acting)
            with self.subTest(acting=acting), self.assertRaises(ManifestError):
                self.make(bad, "bad")

    def test_far_layer_moves_less_than_ground(self):
        from studio.raster_scene import layer_camera
        a0, a1 = layer_camera(self.scene, 0.0, 1.0), layer_camera(self.scene, 1.99, 1.0)
        f0, f1 = layer_camera(self.scene, 0.0, 0.6), layer_camera(self.scene, 1.99, 0.6)
        ground_shift = abs(a1[0, 2] - a0[0, 2])
        far_shift = abs(f1[0, 2] - f0[0, 2])
        self.assertGreater(ground_shift, far_shift)
        self.assertGreater(far_shift, 0)


class IndependentReviewTests(unittest.TestCase):
    def test_nonfinite_wind_rejected(self):
        for spec in ({"front_speed": float("inf")}, {"origin_x": float("nan")}, {"gusts": [{"t": 0, "peak": 1, "attack": float("inf")}]}, {"base": "bad"}):
            with self.subTest(spec=spec), self.assertRaises(ManifestError):
                Wind(spec)

    def test_duplicate_chain_and_nonfinite_weight_rejected(self):
        import copy
        with tempfile.TemporaryDirectory() as d:
            _, rig = make_pack(Path(d))
        rig = add_cape(rig)
        materials = AssetLibrary(LIB).materials
        bad = copy.deepcopy(rig)
        bad["chains"].append(copy.deepcopy(bad["chains"][0]))
        with self.assertRaises(ManifestError):
            chains_from_manifest(bad, materials)
        bad = copy.deepcopy(rig)
        bad["chains"][0]["weights"] = [1, float("nan")]
        with self.assertRaises(ManifestError):
            chains_from_manifest(bad, materials)


if __name__ == "__main__":
    unittest.main()
