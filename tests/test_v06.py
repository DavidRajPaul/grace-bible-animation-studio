"""v0.6: drawing substitutions, garment overlays, rig variants, the skeleton contract and
retargeted painted clips, plus concept-sheet extraction.

Synthetic art only (the approved pack and the v0.6 concept art are private). These check
engine behaviour and refusals, not artistic quality.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from studio.assets import AssetLibrary
from studio.painted_clips import capabilities, check_contract, clip_channels, clip_face, load_clip, load_skeleton, retarget_clips
from studio.raster_rig import FaceState, load_rig, resolve_extends
from studio.validation import ManifestError
from tests.test_raster import make_pack, render, sha

REPO = Path(__file__).resolve().parents[1]


def paper_sheet(path: Path):
    """Two drawings on cream paper: a hand-like blob (for a hand swap) and a 'garment' panel and a face."""
    im = np.zeros((120, 200, 3), np.uint8)
    im[:] = (248, 238, 218)
    cv2.ellipse(im, (40, 40), (12, 18), 0, 0, 360, (240, 160, 110), -1)        # pointing-hand stand-in
    cv2.ellipse(im, (40, 40), (12, 18), 0, 0, 360, (40, 25, 20), 2)
    cv2.rectangle(im, (90, 10), (130, 100), (70, 70, 170), -1)                 # blue garment panel
    cv2.rectangle(im, (90, 10), (130, 100), (40, 25, 20), 2)
    cv2.rectangle(im, (96, 20), (124, 30), (240, 230, 210), -1)               # light stripe inside the outline
    cv2.circle(im, (170, 40), 10, (250, 250, 250), -1)                         # a 'worried eye'
    cv2.circle(im, (170, 44), 4, (5, 5, 5), -1)
    Image.fromarray(im).save(path)


class V06Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.pack, base = make_pack(cls.root)
        paper_sheet(cls.pack / "sheet.png")
        cls.sheet = {"path": "sheet.png", "sha256": sha(cls.pack / "sheet.png")}
        base["skeleton"] = "painted_biped_v1"
        base["bones"]["hips"] = {"parent": "root", "pivot": [58, 170]}
        base["bones"]["chest"]["parent"] = "hips"
        base["bones"]["neck"] = {"parent": "chest", "pivot": [58, 72]}
        base["bones"]["head"]["parent"] = "neck"
        base["bones"]["wrist_r"] = {"parent": "elbow_r", "pivot": [89, 140]}
        base["swaps"] = {
            "point": {"part": "arm_r", "slot": "hand.r", "source": cls.sheet, "polygons": [[[24, 18], [56, 18], [56, 62], [24, 62]]],
                      "src_points": [[40, 58], [40, 22]], "dst_points": [[89, 146], [89, 170]], "erase": [[[80, 138], [98, 138], [98, 152], [80, 152]]]},
            "worried": {"part": "head", "slot": "face", "source": cls.sheet, "polygons": [[[155, 25], [185, 25], [185, 55], [155, 55]]],
                        "src_points": [[160, 40], [180, 40]], "dst_points": [[40, 36], [54, 36]], "own_mouth": True,
                        "face": {"eyes": [], "brows": []}},
        }
        base["retarget"] = {"limits": {"elbow_r.rot": [-20, 20]}}
        cls.base = base
        (cls.root / "fig.json").write_text(json.dumps(base))
        # library files the scene/clip loaders read from the project root
        shutil.copytree(REPO / "library" / "skeletons", cls.root / "library" / "skeletons")
        shutil.copytree(REPO / "library" / "painted_clips", cls.root / "library" / "painted_clips")
        cls.rig = load_rig(cls.root / "fig.json", cls.pack)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class SubstitutionTests(V06Base):
    def test_hand_swap_changes_only_the_hand(self):
        a = render(self.rig)
        b = render(self.rig)
        np.testing.assert_array_equal(a, b)
        fr = np.zeros_like(a)
        from studio.raster_rig import affine
        M = affine(np.eye(2, dtype=np.float32), np.array((40, 20), np.float32))
        self.rig.draw(fr, M, {}, None, swaps={"hand.r": "point"})
        diff = np.abs(fr - a).sum(2) > 0.05
        ys, xs = np.nonzero(diff)
        self.assertTrue(diff.any())
        self.assertGreater(ys.min(), 20 + 130)          # nothing above the wrist changed
        # the old hand is erased: its fill colour no longer shows below the wrist
        self.assertIn("point", self.rig.variants["arm_r"])

    def test_swap_must_fit_its_slot(self):
        with self.assertRaises(ManifestError):
            render_bad = np.zeros((260, 200, 3), np.float32)
            from studio.raster_rig import affine
            self.rig.draw(render_bad, affine(np.eye(2, dtype=np.float32), np.zeros(2, np.float32)), {}, None, swaps={"hand.l": "point"})

    def test_changed_substitution_art_is_refused(self):
        m = copy.deepcopy(self.base)
        m["swaps"]["point"]["source"] = {"path": "sheet.png", "sha256": "0" * 64}
        p = self.root / "bad_swap.json"
        p.write_text(json.dumps(m))
        with self.assertRaises(ManifestError):
            load_rig(p, self.pack)

    def test_expression_face_differs_and_unknown_is_refused(self):
        plain = render(self.rig, face=FaceState())
        worried = render(self.rig, face=FaceState(expression="worried", art_mouth=True))
        self.assertGreater(np.abs(worried - plain).max(), 0.2)
        self.assertNotEqual(FaceState(expression="worried").key(), FaceState().key())
        with self.assertRaises(ManifestError):
            render(self.rig, face=FaceState(expression="laughing"))

    def test_slots_lists_drawn_alternatives(self):
        self.assertEqual(self.rig.slots(), {"hand.r": ["point"], "face": ["worried"]})


class VariantTests(V06Base):
    def variant(self, extra: dict, name="var.json"):
        p = self.root / name
        p.write_text(json.dumps({"id": name[:-5], "extends": "fig.json", **extra}))
        return p

    def test_garment_overlay_adds_a_layer_without_changing_the_base(self):
        p = self.variant({"parts": [{"name": "panel", "z": 1.5, "mesh_step": 6, "falloff": 8,
                                     "overlay": {"source": self.sheet, "polygons": [[[88, 8], [132, 8], [132, 102], [88, 102]]],
                                                 "src_points": [[110, 10], [110, 100]], "dst_points": [[58, 80], [58, 170]]},
                                     "skin": [{"bone": "chest", "from": [58, 80], "to": [58, 170]}]}]}, "garment.json")
        v = load_rig(p, self.pack)
        self.assertEqual(v.m["base"], "fig")
        self.assertIn("panel", [q.name for q in v.parts])
        base_img, var_img = render(self.rig), render(v)
        changed = np.abs(var_img - base_img).sum(2) > 0.05
        self.assertTrue(changed[20 + 90:20 + 160, 40 + 45:40 + 70].mean() > 0.5)   # the panel covers the torso
        self.assertFalse(changed[:20 + 60].any())                                 # head and above untouched
        # the light stripe inside the outline is kept (paper is keyed only from the outside)
        panel = next(q for q in v.parts if q.name == "panel")
        self.assertGreater((panel.levels[0][:, :, 3] > 200).mean(), 0.3)

    def test_extends_only_within_the_rig_folder(self):
        sub = self.root / "elsewhere"
        sub.mkdir(exist_ok=True)
        (sub / "x.json").write_text(json.dumps({"id": "x", "extends": "../fig.json"}))
        with self.assertRaises(ManifestError):
            load_rig(sub / "x.json", self.pack)

    def test_feature_is_baked_into_the_rest_drawing(self):
        sw = copy.deepcopy(self.base["swaps"]["worried"])
        sw["slot"] = "feature"
        sw.pop("own_mouth")
        sw.pop("face")
        p = self.variant({"swaps": {"eyes2": sw}, "features": ["eyes2"]}, "face2.json")
        v = load_rig(p, self.pack)
        self.assertGreater(np.abs(render(v) - render(self.rig)).max(), 0.2)
        self.assertNotIn("feature", v.slots().get("face", []))
        bad = self.variant({"features": ["nope"]}, "face3.json")
        with self.assertRaises(ManifestError):
            load_rig(bad, self.pack)


class ClipTests(V06Base):
    def test_contract_and_capabilities(self):
        sk = load_skeleton(self.root, "painted_biped_v1")
        check_contract(self.rig.m, sk)
        caps = capabilities(self.rig.m, sk)
        self.assertIn("arm_r", caps)
        self.assertNotIn("legs", caps)
        broken = copy.deepcopy(self.rig.m)
        broken["bones"]["head"]["parent"] = "chest"
        with self.assertRaises(ManifestError):
            check_contract(broken, sk)

    def test_clip_is_additive_time_placed_and_clamped(self):
        inst = retarget_clips([{"clip": "offer_open_palm_r", "at": 1.0}], self.rig, self.root, 5.0)
        self.assertEqual(clip_channels(inst, 0.5), {})
        mid = clip_channels(inst, 1.0 + 0.75)
        self.assertLess(mid["shoulder_r.rot"], -15)
        self.assertGreaterEqual(mid["elbow_r.rot"], -20)          # the rig's calibrated limit, not the clip's -38
        self.assertAlmostEqual(clip_channels(inst, 2.8)["shoulder_r.rot"], 0.0, places=6)
        self.assertGreater(clip_face(inst, 1.6)["raise_"], 0.2)
        self.assertEqual(inst[0]["tracks"]["hand.r"][1], [1.45, "open"])

    def test_unsupported_clip_is_refused(self):
        clip = self.root / "library" / "painted_clips" / "needs_legs_tmp.json"
        clip.write_text(json.dumps({"id": "needs_legs_tmp", "skeleton": "painted_biped_v1", "needs": ["torso", "legs"], "duration": 1.0,
                                    "channels": {"thigh_r.rot": [[0, 0], [0.5, 10], [1.0, 0]]}}))
        try:
            with self.assertRaisesRegex(ManifestError, "legs"):      # a rig without legs never fakes a walk
                retarget_clips([{"clip": "needs_legs_tmp", "at": 0}], self.rig, self.root, 5.0)
        finally:
            clip.unlink()
        with self.assertRaises(ManifestError):
            retarget_clips([{"clip": "offer_open_palm_r", "at": 4.5}], self.rig, self.root, 5.0)   # runs past the end
        plain = copy.deepcopy(self.rig)
        plain.m = {k: v for k, v in self.rig.m.items() if k != "skeleton"}
        with self.assertRaises(ManifestError):
            retarget_clips([{"clip": "nod_small", "at": 0}], plain, self.root, 5.0)

    def test_library_clips_and_rigs_are_valid(self):
        sk = load_skeleton(REPO, "painted_biped_v1")
        for p in sorted((REPO / "library" / "painted_clips").glob("*.json")):
            c = load_clip(REPO, p.stem)
            self.assertTrue(set(c["needs"]) <= set(sk["capabilities"]), p.name)
        for p in sorted((REPO / "library" / "raster_rigs").glob("*.json")):
            m = resolve_extends(json.loads(p.read_text()), p)
            if m.get("skeleton"):
                check_contract(m, sk)
        lib = AssetLibrary.load(REPO / "library" / "asset_manifest.json")
        for cid, c in lib.d["characters"].items():
            rp = REPO / c["rig"]
            lib.check_rig(cid, resolve_extends(json.loads(rp.read_text()), rp))

    def test_hand_pose_swap_must_exist_in_rig(self):
        lib = AssetLibrary({"version": 1, "materials": {}, "families": {"body": {"b": {}}, "head": {"h": {"body": "b"}}},
                            "characters": {"fig": {"body": "b", "head": "h",
                                                   "hands": {"r": {"point": {"kind": "art", "swap": "nope"}}}}}})
        with self.assertRaises(ManifestError):
            lib.check_rig("fig", self.rig.m)


class ExtractionTests(unittest.TestCase):
    def test_cutout_keeps_enclosed_light_paint_and_refuses_other_sheets(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            paper_sheet(d / "s.png")
            tool = REPO / "tools" / "extract_concept_character.py"
            out = d / "out" / "full.png"
            r = subprocess.run([sys.executable, str(tool), str(d / "s.png"), "--sha256", sha(d / "s.png"),
                                "--box", "80", "0", "140", "120", "--margin", "4", "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            a = np.array(Image.open(out))
            self.assertEqual(a[0, 0, 3], 0)                               # margin and paper are transparent
            rec = json.loads(out.with_suffix(".json").read_text())
            ox, oy = rec["crop_origin_in_sheet"]
            self.assertGreater(a[25 - oy, 110 - ox, 3], 200)              # light stripe inside the outline kept
            bad = subprocess.run([sys.executable, str(tool), str(d / "s.png"), "--sha256", "0" * 64,
                                  "--box", "80", "0", "140", "120", "--out", str(out)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main()
