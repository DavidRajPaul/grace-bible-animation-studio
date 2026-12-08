"""PR 7 review fixes: source verification before the separation cache, explicit optional clip poses,
retarget validation with a guarded final pose, conflicting features, degenerate fits, strict
``extends`` and safe asset paths. Synthetic art only."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from studio.painted_clips import check_retarget, clamp_to_limits, merged_clip_tracks, retarget_clips
from studio.raster_rig import fit_points, load_rig
from studio.raster_scene import Scene
from studio.validation import ManifestError
from tests.test_raster import render, sha
from tests.test_v06 import V06Base


class CacheVerificationTests(V06Base):
    def copy_pack(self, name):
        p = self.root / name
        shutil.copytree(self.pack, p)
        return p

    def test_cold_and_warm_cache_give_identical_layers(self):
        cache = self.root / "cache_cw"
        cold = load_rig(self.root / "fig.json", self.pack, cache_dir=cache)
        self.assertEqual(len(list(cache.glob("*.npz"))), 1)
        warm = load_rig(self.root / "fig.json", self.pack, cache_dir=cache)
        np.testing.assert_array_equal(render(cold), render(warm))
        for sw in ("point",):
            for a, b in zip(cold.variants["arm_r"][sw], warm.variants["arm_r"][sw]):
                np.testing.assert_array_equal(a, b)

    def test_warm_cache_refuses_missing_or_changed_swap_art(self):
        pack = self.copy_pack("pack_tamper")
        cache = self.root / "cache_tamper"
        load_rig(self.root / "fig.json", pack, cache_dir=cache)          # warm the cache
        (pack / "sheet.png").unlink()
        with self.assertRaisesRegex(ManifestError, "missing"):
            load_rig(self.root / "fig.json", pack, cache_dir=cache)
        im = np.array(Image.open(self.pack / "sheet.png"))
        im[0, 0] = (1, 2, 3)
        Image.fromarray(im).save(pack / "sheet.png")
        with self.assertRaisesRegex(ManifestError, "changed"):
            load_rig(self.root / "fig.json", pack, cache_dir=cache)

    def test_changed_derived_swap_texture_changes_the_cache_key(self):
        derived = self.root / "x2"
        (derived / "characters/fig").mkdir(parents=True, exist_ok=True)
        files = {}
        for rel in ("characters/fig/full.png", "sheet.png"):
            im = Image.open(self.pack / rel)
            im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(derived / rel)
            files[rel] = {"source_sha256": sha(self.pack / rel), "output_sha256": sha(derived / rel)}
        (derived / "upscale_manifest.json").write_text(json.dumps({"files": files}))
        cache = self.root / "cache_derived"
        a = load_rig(self.root / "fig.json", self.pack, derived, cache)
        # a different (but provenance-correct) derived copy of the swap art must not reuse the old layers
        im = np.array(Image.open(derived / "sheet.png"))
        im[:, :, 0] = 255 - im[:, :, 0]
        Image.fromarray(im).save(derived / "sheet.png")
        files["sheet.png"]["output_sha256"] = sha(derived / "sheet.png")
        (derived / "upscale_manifest.json").write_text(json.dumps({"files": files}))
        b = load_rig(self.root / "fig.json", self.pack, derived, cache)
        self.assertEqual(len(list(cache.glob("*.npz"))), 2)
        self.assertFalse(np.array_equal(a.variants["arm_r"]["point"][0], b.variants["arm_r"]["point"][0]))
        # a derived copy that is not a uniform integer scale is refused
        Image.open(self.pack / "sheet.png").resize((401, 240)).save(derived / "sheet.png")
        files["sheet.png"]["output_sha256"] = sha(derived / "sheet.png")
        (derived / "upscale_manifest.json").write_text(json.dumps({"files": files}))
        with self.assertRaisesRegex(ManifestError, "uniform integer scale"):
            load_rig(self.root / "fig.json", self.pack, derived, cache)

    def test_unsafe_source_paths_are_refused(self):
        for bad in ("../outside.png", "/etc/passwd", "a\\b.png"):
            m = copy.deepcopy(self.base)
            m["swaps"]["point"]["source"] = {"path": bad, "sha256": "0" * 64}
            p = self.root / "unsafe.json"
            p.write_text(json.dumps(m))
            with self.assertRaisesRegex(ManifestError, "unsafe|leaves"):
                load_rig(p, self.pack)


class FitAndFeatureTests(V06Base):
    def variant(self, extra: dict, name):
        p = self.root / name
        p.write_text(json.dumps({"id": name[:-5], "extends": "fig.json", **extra}))
        return p

    def test_degenerate_fits_are_refused(self):
        f = np.float32
        with self.assertRaisesRegex(ManifestError, "coincide"):
            fit_points(np.array([[1, 1], [2, 1]], f), np.array([[0, 0], [10, 0]], f), "x")
        with self.assertRaisesRegex(ManifestError, "collinear"):
            fit_points(np.array([[0, 0], [10, 0], [20, 0]], f), np.array([[0, 0], [10, 0], [0, 10]], f), "x")
        with self.assertRaisesRegex(ManifestError, "scales area"):
            fit_points(np.array([[0, 0], [100, 0]], f), np.array([[0, 0], [5, 0]], f), "x")
        self.assertEqual(fit_points(np.array([[0, 0], [10, 0], [0, 10]], f), np.array([[5, 5], [15, 5], [5, 15]], f), "x").shape, (2, 3))

    def test_two_features_on_one_part_are_refused(self):
        sw = copy.deepcopy(self.base["swaps"]["worried"])
        sw["slot"] = "feature"
        sw.pop("own_mouth")
        sw.pop("face")
        p = self.variant({"swaps": {"eyes2": sw, "eyes3": copy.deepcopy(sw)}, "features": ["eyes2", "eyes3"]}, "twofeat.json")
        with self.assertRaisesRegex(ManifestError, "overwrite"):
            load_rig(p, self.pack)

    def test_strict_extends(self):
        cases = {
            "unknown_replace.json": {"replace": [{"name": "tail", "z": 1, "skin": []}]},
            "dup_replace.json": {"replace": [{"name": "head", "z": 1, "skin": []}, {"name": "head", "z": 2, "skin": []}]},
            "dup_part.json": {"parts": [{"name": "head", "z": 1, "skin": []}]},
            "unknown_field.json": {"colour": "blue"},
        }
        for name, extra in cases.items():
            with self.subTest(name), self.assertRaises(ManifestError):
                load_rig(self.variant(extra, name), self.pack)


class ClipContractTests(V06Base):
    def test_unknown_hand_pose_is_refused_unless_optional(self):
        inst = retarget_clips([{"clip": "offer_open_palm_r", "at": 0}], self.rig, self.root, 5.0)
        lacks_open = lambda side: {"relaxed": {}}
        # the library clip declares its open palm optional: dropped for a character without that drawing
        keys = merged_clip_tracks(inst, lacks_open)["hand.r"]
        self.assertNotIn("open", [k[1] for k in keys])
        self.assertIn("open", [k[1] for k in merged_clip_tracks(inst, lambda s: {"relaxed": {}, "open": {}})["hand.r"]])
        required = [dict(inst[0], optional=set())]
        with self.assertRaisesRegex(ManifestError, "does not list"):
            merged_clip_tracks(required, lacks_open)

    def test_gains_and_limits_are_validated(self):
        for rt in ({"gain": {"elbow_r.rot": float("nan")}}, {"gain": {"elbow_r.rot": 9}}, {"gain": {"elbow_r.spin": 1}},
                   {"limits": {"elbow_r.rot": [10, -10]}}, {"limits": {"nobone.rot": [-1, 1]}},
                   {"limits": {"elbow_r.rot": [-1, float("inf")]}}, {"limit": {}}):
            m = dict(self.rig.m, retarget=rt)
            with self.subTest(rt), self.assertRaises(ManifestError):
                check_retarget(m)
        for use in ({"clip": "nod_small", "at": 0, "gain": -1}, {"clip": "nod_small", "at": 0, "gain": float("nan")},
                    {"clip": "nod_small", "at": 0, "speed": float("inf")}, {"clip": "nod_small", "at": 0, "loop": True}):
            with self.subTest(use), self.assertRaises(ManifestError):
                retarget_clips([use], self.rig, self.root, 5.0)

    def test_clamp_reports_hits(self):
        ch, hit = clamp_to_limits({"elbow_r.rot": -55.0, "head.rot": 3.0}, {"elbow_r.rot": (-20, 20)})
        self.assertEqual(ch["elbow_r.rot"], -20)
        self.assertEqual(hit, ["elbow_r.rot"])

    def test_final_pose_with_stacked_clips_manual_and_hand_channels_stays_in_range(self):
        (self.root / "library").mkdir(exist_ok=True)
        lib = {"version": 1, "materials": {}, "families": {"body": {"b": {}}, "head": {"h": {"body": "b"}}},
               "characters": {"fig": {"rig": "fig.json", "body": "b", "head": "h",
                                      "hands": {"r": {"relaxed": {"kind": "deform", "channels": {}},
                                                      "bent": {"kind": "deform", "channels": {"elbow_r.rot": -30}}}}}}}
        (self.root / "library" / "asset_manifest.json").write_text(json.dumps(lib))
        plan = {"fps": 10, "resolution": [90, 160], "duration": 3.0,
                "location": {"image": "environments/plate.png", "sha256": sha(self.pack / "environments/plate.png")},
                "actors": {"a": {"rig": "fig.json", "x": 100, "y": 190, "height": 100}},
                "dialogue": [], "shots": [{"start": 0, "end": 3.0, "from": [150, 120, 160]}],
                "acting": {"a": {"elbow_r.rot": [[0, -25]], "hand.r": [[0, "relaxed"], [0.5, "bent"]],
                                 "clips": [{"clip": "offer_open_palm_r", "at": 0.5}, {"clip": "talk_beat_r", "at": 0.6}]}}}
        d = self.root / "proj" / "stack"
        d.mkdir(parents=True, exist_ok=True)
        (d / "scene.json").write_text(json.dumps(plan))
        try:
            scene = Scene(d / "scene.json", self.pack, None, None, cache=self.root / "cache", root=self.root)
        finally:
            (self.root / "library" / "asset_manifest.json").unlink()
        lo, hi = scene.limits["a"]["elbow_r.rot"]
        for i in range(30):
            ch, _, _ = scene.channels("a", i / 10, secondary=False, face=False)
            self.assertTrue(lo <= ch["elbow_r.rot"] <= hi, (i, ch["elbow_r.rot"]))
        self.assertGreater(len(scene.limit_hits["a"]["elbow_r.rot"]), 0)


class TrackValidationTests(V06Base):
    """Bounded-track validation shared by clips and plans, and the pose guard for hand-keyed actors."""

    def plan(self, acting, name):
        plan = {"fps": 10, "resolution": [90, 160], "duration": 3.0,
                "location": {"image": "environments/plate.png", "sha256": sha(self.pack / "environments/plate.png")},
                "actors": {"a": {"rig": "fig.json", "x": 100, "y": 190, "height": 100}},
                "dialogue": [], "shots": [{"start": 0, "end": 3.0, "from": [150, 120, 160]}], "acting": {"a": acting}}
        d = self.root / "proj" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "scene.json").write_text(json.dumps(plan))
        return Scene(d / "scene.json", self.pack, None, None, cache=self.root / "cache", root=self.root)

    def test_manual_only_actor_is_guarded_by_limits(self):
        scene = self.plan({"elbow_r.rot": [[0, -25], [1.0, -80], [2.0, 60]]}, "manual")
        lo, hi = scene.limits["a"]["elbow_r.rot"]
        for i in range(30):
            ch, _, _ = scene.channels("a", i / 10, secondary=False, face=False)
            self.assertTrue(lo <= ch["elbow_r.rot"] <= hi, (i, ch["elbow_r.rot"]))
        self.assertGreater(len(scene.limit_hits["a"]["elbow_r.rot"]), 0)

    def test_malformed_plan_tracks_refused(self):
        bad = {"time past the end": {"elbow_r.rot": [[0, 0], [4.5, 10]]},
               "negative time": {"head.rot": [[-1, 0], [1, 2]]},
               "unordered curve": {"head.rot": [[1, 0], [0.5, 2]]},
               "bad ease": {"head.rot": [[0, 0], [1, 2, 7]]},
               "unordered expression": {"face.expression": [[1.0, None], [0.5, None]]},
               "expression past the end": {"face.expression": [[0, None], [9, None]]},
               "expression not a name": {"face.expression": [[0, 3]]},
               "unordered look": {"look": [[1, "camera"], [0, "camera"]]},
               "empty curve": {"face.smile": []}}
        for name, acting in bad.items():
            with self.subTest(name), self.assertRaises(ManifestError):
                self.plan(acting, name.replace(" ", "_"))

    def test_malformed_clip_tracks_refused(self):
        clip_dir = self.root / "library" / "painted_clips"
        good = json.loads((clip_dir / "nod_small.json").read_text())
        cases = {"face_past_end": {"face": {"face.smile": [[0, 0], [good["duration"] + 1, 0.5]]}},
                 "face_unordered": {"face": {"face.smile": [[0.5, 0], [0.2, 0.5]]}},
                 "hand_unordered": {"hand.r": [[0.5, "relaxed"], [0.1, "open"]]},
                 "hand_past_end": {"hand.r": [[0, "relaxed"], [good["duration"] + 2, "open"]]},
                 "hand_not_a_name": {"hand.r": [[0, 5]]},
                 "expr_unordered": {"face.expression": [[0.5, "joy"], [0.2, None]]},
                 "expr_duplicate": {"face.expression": [[0.2, "joy"], [0.2, "worry"]]},
                 "expr_negative": {"face.expression": [[-0.3, "joy"]]},
                 "expr_past_end": {"face.expression": [[0, "joy"], [good["duration"] + 1, None]]},
                 "expr_not_a_name": {"face.expression": [[0, ""]]},
                 "expr_not_a_list": {"face.expression": "joy"}}
        for name, extra in cases.items():
            c = dict(good, id=f"bad_{name}", **extra)
            (clip_dir / f"bad_{name}.json").write_text(json.dumps(c))
            try:
                with self.subTest(name), self.assertRaises(ManifestError):
                    retarget_clips([{"clip": f"bad_{name}", "at": 0}], self.rig, self.root, 5.0)
            finally:
                (clip_dir / f"bad_{name}.json").unlink()

    def test_clip_expression_track_with_null_reset_is_accepted(self):
        clip_dir = self.root / "library" / "painted_clips"
        good = json.loads((clip_dir / "nod_small.json").read_text())
        c = dict(good, id="expr_ok", **{"face.expression": [[0, "joy"], [good["duration"] / 2, None]]})
        (clip_dir / "expr_ok.json").write_text(json.dumps(c))
        try:
            uses = retarget_clips([{"clip": "expr_ok", "at": 1.0}], self.rig, self.root, 5.0)
            self.assertEqual([k[1] for k in uses[0]["tracks"]["face.expression"]], ["joy", None])
        finally:
            (clip_dir / "expr_ok.json").unlink()


if __name__ == "__main__":
    unittest.main()
