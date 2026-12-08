"""Tests for painted-art (raster) rigs and directed scenes.

The approved art is private, so these tests build a small synthetic drawing and asset pack
at runtime. They check engine behaviour, not artistic quality.
"""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from studio.meshwarp import Mesh, draw_mesh, grid_mesh, segment_weights, skin
from studio.raster_rig import FaceState, affine, load_rig, mouth_for, VISEMES
from studio.raster_scene import LEAD, Scene, Take, curve_at, render_frame, validate_curve
from studio.validation import ManifestError

INK = (40, 25, 20, 255)
SKIN = (240, 170, 120, 255)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def draw_figure(path: Path):
    """A 120x220 'character': torso, round head with eyes, brows and mouth, and a right arm."""
    im = np.zeros((220, 120, 4), np.uint8)
    cv2.rectangle(im, (35, 70), (80, 200), (180, 60, 50, 255), -1)            # torso
    cv2.rectangle(im, (35, 70), (80, 200), INK, 2)
    cv2.rectangle(im, (82, 72), (96, 150), (230, 210, 170, 255), -1)          # arm
    cv2.rectangle(im, (82, 72), (96, 150), INK, 2)
    cv2.circle(im, (58, 40), 30, SKIN, -1)                                    # head
    cv2.circle(im, (58, 40), 30, INK, 2)
    for x in (47, 69):
        cv2.ellipse(im, (x, 36), (6, 7), 0, 0, 360, (250, 250, 250, 255), -1)
        cv2.circle(im, (x + 1, 37), 3, (5, 5, 5, 255), -1)
        cv2.line(im, (x - 6, 24), (x + 6, 22), (30, 20, 15, 255), 3)          # brows
    cv2.ellipse(im, (58, 54), (9, 4), 0, 0, 180, INK, 2)                      # mouth
    Image.fromarray(im).save(path)
    head = np.zeros_like(im)
    m = np.zeros(im.shape[:2], np.uint8)
    cv2.circle(m, (58, 40), 32, 255, -1)
    head[:, :, 3] = np.minimum(m, im[:, :, 3])
    Image.fromarray(head).save(path.with_name("head.png"))


def make_pack(root: Path):
    pack = root / "pack"
    (pack / "characters/fig").mkdir(parents=True)
    (pack / "environments").mkdir()
    (pack / "props").mkdir()
    draw_figure(pack / "characters/fig/full.png")
    plate = np.zeros((200, 360, 3), np.uint8)
    plate[:90] = (120, 180, 235)
    plate[90:150] = (60, 120, 200)
    plate[150:] = (200, 170, 120)
    Image.fromarray(plate).save(pack / "environments/plate.png")
    prop = np.zeros((10, 40, 4), np.uint8)
    prop[:, :] = (120, 80, 40, 255)
    Image.fromarray(prop).save(pack / "props/stick.png")
    full = pack / "characters/fig/full.png"
    rig = {
        "id": "fig", "source": {"path": "characters/fig/full.png", "sha256": sha(full)},
        "foot": [58, 205], "height_px": 200,
        "bones": {"root": {"pivot": [58, 205]}, "chest": {"parent": "root", "pivot": [58, 140]},
                  "head": {"parent": "chest", "pivot": [58, 70]}, "jaw": {"parent": "head", "pivot": [58, 54]},
                  "shoulder_r": {"parent": "chest", "pivot": [89, 76]}, "elbow_r": {"parent": "shoulder_r", "pivot": [89, 112]}},
        "sockets": {"palm_r": {"bone": "elbow_r", "at": [89, 148], "angle": 90}},
        "parts": [
            {"name": "body", "z": 0, "mesh_step": 8, "falloff": 20, "fill": [[[36, 66], [80, 66], [80, 80], [36, 80]]],
             "skin": [{"bone": "root", "from": [58, 210], "to": [58, 170]}, {"bone": "chest", "from": [58, 160], "to": [58, 70]}]},
            {"name": "arm_r", "z": 2, "mesh_step": 6, "falloff": 8, "polygons": [[[80, 70], [98, 70], [98, 152], [80, 152]]],
             "skin": [{"bone": "shoulder_r", "from": [89, 76], "to": [89, 110]}, {"bone": "elbow_r", "from": [89, 114], "to": [89, 150]}]},
            {"name": "head", "z": 3, "mesh_step": 6, "falloff": 12, "face": True,
             "mask": {"path": "characters/fig/head.png", "sha256": sha(pack / "characters/fig/head.png")},
             "skin": [{"bone": "head", "from": [58, 20], "to": [58, 50]}, {"bone": "jaw", "from": [58, 60], "to": [58, 70]}],
             "ramps": [{"bone": "jaw", "y": [55, 66], "max": 1.0}]},
        ],
        "face": {"skin": list(SKIN[:3]), "ink": list(INK[:3]),
                 "eyes": [{"center": [47, 36], "r": [7, 8], "pupil": [48, 37], "pupil_r": [3, 3]},
                          {"center": [69, 36], "r": [7, 8], "pupil": [70, 37], "pupil_r": [3, 3]}],
                 "brows": [{"box": [39, 19, 55, 28], "pivot": [41, 25], "inner": [53, 22], "side": 1},
                           {"box": [61, 17, 77, 27], "pivot": [75, 22], "inner": [63, 24], "side": -1}],
                 "mouth": {"center": [58, 56], "width": 16, "erase": [[[47, 52], [69, 52], [69, 62], [47, 62]]]}},
    }
    (root / "fig.json").write_text(json.dumps(rig))
    return pack, rig


def render(r, ch=None, face=None, size=(200, 260), scale=1.0, off=(40, 20)):
    fr = np.zeros((size[1], size[0], 3), np.float32)
    M = affine(np.eye(2, dtype=np.float32) * scale, np.array(off, np.float32))
    r.draw(fr, M, ch or {}, face)
    return fr


class MeshWarpTests(unittest.TestCase):
    def test_identity_draw_reproduces_texture(self):
        tex = np.zeros((40, 60, 4), np.float32)
        tex[5:35, 10:50] = (0.5, 0.2, 0.1, 1.0)
        verts, tris = grid_mesh((tex[:, :, 3] * 255).astype(np.uint8), 8)
        mesh = Mesh(verts, tris, np.ones((len(verts), 1), np.float32), ["b"])
        pts = skin(mesh, {"b": affine(np.eye(2, dtype=np.float32), (0, 0))})
        out = np.zeros((40, 60, 3), np.float32)
        draw_mesh(out, tex, verts, tris, pts)
        self.assertLess(np.abs(out - tex[:, :, :3]).max(), 1e-3)

    def test_weights_follow_nearest_bone(self):
        v = np.array([[0, 0], [0, 100]], np.float32)
        w = segment_weights(v, [(np.array([0, -10.]), np.array([0, 10.])), (np.array([0, 90.]), np.array([0, 110.]))], 10)
        self.assertGreater(w[0, 0], 0.99)
        self.assertGreater(w[1, 1], 0.99)


class RasterRigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.pack, cls.manifest = make_pack(cls.root)
        cls.rig = load_rig(cls.root / "fig.json", cls.pack)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_refuses_missing_or_changed_art(self):
        with self.assertRaises(ManifestError):
            load_rig(self.root / "fig.json", self.root / "nowhere")
        bad = copy.deepcopy(self.manifest)
        bad["source"]["sha256"] = "0" * 64
        p = self.root / "bad.json"
        p.write_text(json.dumps(bad))
        with self.assertRaises(ManifestError):
            load_rig(p, self.pack)

    def test_mirroring_is_never_the_default_and_is_bounded(self):
        import numpy as np
        a = self.rig.placement(10, 20, 100)
        self.assertGreater(a[0, 0], 0)                                   # as approved: faces screen right
        m = self.rig.placement(10, 20, 100, -1.0)
        self.assertAlmostEqual(m[0, 0], -a[0, 0])                        # the labelled interim mirror
        self.assertTrue(np.allclose(m @ np.append(self.rig.foot, 1), [10, 20]))   # feet stay planted through a turn
        for bad in (0.0, 1.5, float("nan")):
            with self.assertRaises(ManifestError):
                self.rig.placement(0, 0, 100, bad)

    def test_rest_pose_matches_drawing(self):
        fr = render(self.rig, face=FaceState(art_mouth=True))
        src = np.array(Image.open(self.pack / "characters/fig/full.png")).astype(np.float32) / 255
        ref = np.zeros_like(fr)
        a = src[:, :, 3:4]
        ref[20:240, 40:160] = src[:, :, :3] * a
        diff = np.abs(fr - ref)
        # outside the face (repainted brows) the layered rig reproduces the drawing
        diff[20 + 15:20 + 32, 40 + 36:40 + 80] = 0
        self.assertLess(float(np.mean(diff)), 0.01)

    def test_elbow_bends_forearm_not_shoulder(self):
        G0 = self.rig.pose({})
        G1 = self.rig.pose({"elbow_r.rot": -60})
        from studio.raster_rig import apply
        self.assertLess(np.linalg.norm(apply(G1["elbow_r"], [89, 112]) - [89, 112]), 1e-3)
        moved = np.linalg.norm(apply(G1["elbow_r"], [89, 148]) - apply(G0["elbow_r"], [89, 148]))
        self.assertGreater(moved, 25)

    def test_moving_head_leaves_no_ghost(self):
        fr = render(self.rig, {"head.x": 60}, FaceState(art_mouth=True))
        # where the head used to be (above the torso) there must be no paint left
        region = fr[20 + 12:20 + 60, 40 + 34:40 + 82]
        self.assertLess(float(region.max()), 0.02)

    def test_blink_covers_pupils_and_gaze_moves_them(self):
        open_ = render(self.rig, face=FaceState(), scale=3, size=(560, 700), off=(30, 20))
        shut = render(self.rig, face=FaceState(blink=1.0), scale=3, size=(560, 700), off=(30, 20))
        look = render(self.rig, face=FaceState(gaze=(1.0, 0.0)), scale=3, size=(560, 700), off=(30, 20))
        eye = (slice(20 + 3 * 28, 20 + 3 * 45), slice(30 + 3 * 40, 30 + 3 * 55))
        dark = lambda f: (f[eye].max(2) < 0.1)
        self.assertLess(dark(shut).sum(), dark(open_).sum() * 0.35)
        cx = lambda f: np.nonzero(dark(f))[1].mean()
        self.assertGreater(cx(look), cx(open_) + 1.5)

    def test_mouth_shapes_differ_and_rest_is_closed(self):
        frames = {v: render(self.rig, face=FaceState(mouth=mouth_for(v)), scale=3, size=(560, 700), off=(30, 20)) for v in VISEMES}
        mouth = (slice(20 + 3 * 48, 20 + 3 * 66), slice(30 + 3 * 44, 30 + 3 * 72))
        dark = {v: int((f[mouth].max(2) < 0.45).sum()) for v, f in frames.items()}
        self.assertGreater(dark["D"], dark["X"] * 2)
        self.assertGreater(dark["D"], dark["B"])
        self.assertEqual(len({round(v / 10) for v in dark.values()}) > 3, True)


class RasterSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.pack, _ = make_pack(root)
        plan = {
            "fps": 10, "resolution": [90, 160], "duration": 3.0,
            "location": {"image": "environments/plate.png", "sha256": sha(cls.pack / "environments/plate.png"),
                         "water": [[[0, 90], [360, 90], [360, 150], [0, 150]]]},
            "actors": {"a": {"rig": "fig.json", "x": 100, "y": 190, "height": 100, "voice": {"voice": "x"}},
                       "b": {"rig": "fig.json", "x": 200, "y": 190, "height": 100, "voice": {"voice": "y"}}},
            "dialogue": [],
            "shots": [{"start": 0, "end": 3.0, "from": [150, 120, 160]}],
            "acting": {"a": {"elbow_r.rot": [[0, 0], [1.0, -40], [1.5, 30]]}},
            "props": {"stick": {"source": "props/stick.png", "sha256": sha(cls.pack / "props/stick.png"), "length": 12,
                                "events": [{"t": 0, "type": "attach", "actor": "a", "socket": "palm_r"},
                                           {"t": 1.5, "type": "throw", "to": [250, 120], "duration": 0.6},
                                           {"t": 2.1, "type": "float", "at": [250, 120]}]}},
            "effects": [{"type": "splash", "t": 2.1, "at": [250, 120]}, {"type": "rings", "t": 2.1, "at": [250, 120]}],
        }
        (root / "proj").mkdir()
        cls.plan_path = root / "proj" / "scene" / "scene.json"
        cls.plan_path.parent.mkdir()
        cls.plan_path.write_text(json.dumps(plan))
        cls.scene = Scene(cls.plan_path, cls.pack, None, None, cache=root / "cache", root=root)
        cls.scene.takes = [Take("a", 0.5, 1.0, [{"start": 0, "end": 0.3, "value": "D"}, {"start": 0.3, "end": 1.0, "value": "B"}],
                                np.ones(10), Path("x.wav"), "l1", "Hello")]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_curves(self):
        self.assertAlmostEqual(curve_at([[0, 0], [1, 10, "linear"]], 0.5), 5.0)
        self.assertEqual(curve_at([[0, 3]], 9), 3.0)
        with self.assertRaises(ManifestError):
            validate_curve([[1, 0], [0, 1]], "x")

    def test_only_the_speaker_moves_lips(self):
        vis_a, _, _ = self.scene.mouth("a", 0.6)
        vis_b, mb, _ = self.scene.mouth("b", 0.6)
        self.assertEqual(vis_a, "D")
        self.assertEqual(vis_b, "X")
        self.assertEqual(mb["open"], 0.0)
        self.assertEqual(self.scene.mouth("a", 1.6 - LEAD + 0.01)[0], "X")

    def test_throw_starts_at_grip_and_lands_on_target(self):
        before = self.scene.prop_state("stick", 1.5 - 1e-4)
        after = self.scene.prop_state("stick", 1.5 + 1e-4)
        land = self.scene.prop_state("stick", 2.1 - 1e-4)
        self.assertLess(np.linalg.norm(before["pos"] - after["pos"]), 0.2)
        self.assertLess(np.linalg.norm(land["pos"] - np.array([250, 120])), 0.5)
        self.assertIsNotNone(self.scene.prop_state("stick", 2.5)["under"])

    def test_feet_stay_planted_while_acting(self):
        rig = self.scene.actors["a"]["rig"]
        from studio.raster_rig import apply
        for t in np.linspace(0, 3, 13):
            ch, _, _ = self.scene.channels("a", float(t))
            G = rig.pose(ch)
            self.assertLess(np.linalg.norm(apply(G["root"], rig.foot) - rig.foot), 1e-4)

    def test_frame_renders(self):
        f = render_frame(self.scene, 21)
        self.assertEqual(f.shape, (160, 90, 3))
        self.assertGreater(f.std(), 5)


if __name__ == "__main__":
    unittest.main()


class ShotValidationReviewTests(unittest.TestCase):
    def test_rejects_gap_overlap_and_nonfinite_camera(self):
        from studio.raster_scene import validate_shots
        from studio.validation import ManifestError
        good = [{"start": 0, "end": 1, "from": [150, 120, 160]},
                {"start": 1, "end": 2, "from": [150, 120, 100]}]
        validate_shots(good, 2, 30, (1080, 1920))
        for second in (dict(good[1], start=1.1), dict(good[1], start=0.9),
                       dict(good[1], **{"from": [150, 120, float("nan")]})):
            with self.subTest(second=second), self.assertRaises(ManifestError):
                validate_shots([good[0], second], 2, 30, (1080, 1920))
        with self.assertRaises(ManifestError):
            validate_shots(good[:1], 2, 30, (1080, 1920))


class DeterminismTests(unittest.TestCase):
    def test_actor_seed_is_stable_across_processes(self):
        import subprocess, sys
        code = "from studio.raster_scene import stable_seed; print(stable_seed('elisha'))"
        root = Path(__file__).resolve().parents[1]
        seeds = {subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=True,
                                env={**__import__("os").environ, "PYTHONHASHSEED": h}).stdout.strip() for h in ("1", "2", "3")}
        self.assertEqual(len(seeds), 1)


class FaceCacheOrderTests(unittest.TestCase):
    def test_quantized_state_round_trips_to_same_key(self):
        from studio.raster_rig import FaceState, mouth_for
        a = FaceState(blink=0.31, gaze=(0.12, -0.04), worry=0.26, raise_=0.07, smile=-0.33, mouth=mouth_for("C", "B", 0.4))
        q = a.quantized()
        self.assertEqual(q.key(), a.key())
        self.assertEqual(q.quantized(), q)
