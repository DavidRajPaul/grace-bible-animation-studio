"""Regression tests for the v0.6 facial-quality fixes (white fringes, beard mouth fill, eye gaze and lids,
drawn expressions and speech). The approved art is private, so a synthetic figure stands in: these tests pin
the engine behaviour behind each defect, not the look of the real characters."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from studio.cutout import defringe
from studio.raster_rig import FaceState, fit_points, load_rig, mouth_for
from studio.validation import ManifestError
from tests.test_raster import INK, SKIN, make_pack, render, sha

BIG = dict(scale=3, size=(560, 700), off=(30, 20))


def to_screen(x, y):
    return int(round(20 + 3 * y)), int(round(30 + 3 * x))


class DefringeTests(unittest.TestCase):
    """Alpha compositing and transparent edges: paper left round a cut-out drawing."""

    def disc(self):
        im = np.zeros((120, 120, 4), np.uint8)
        cv2.circle(im, (60, 60), 44, (250, 250, 248, 255), -1)      # white matte from the paper
        cv2.circle(im, (60, 60), 42, (60, 40, 30, 255), -1)          # dark hair
        cv2.circle(im, (60, 60), 42, INK, 1)                         # ink outline
        return im

    def test_white_halo_is_peeled_and_ink_kept(self):
        im = self.disc()
        out, st = defringe(im)
        self.assertGreater(st["halo_px"], 0)
        ring = np.zeros(im.shape[:2], np.uint8)
        cv2.circle(ring, (60, 60), 44, 1, 2)
        light = (out[:, :, :3].min(2) > 230) & (out[:, :, 3] > 0)
        self.assertEqual(int((light & (ring > 0)).sum()), 0, "white matte survives at the silhouette")
        inner = np.zeros(im.shape[:2], np.uint8)
        cv2.circle(inner, (60, 60), 40, 1, -1)
        self.assertTrue((out[:, :, 3][inner > 0] == 255).all(), "defringe ate into the drawing")

    def test_paper_sliver_between_strands_removed(self):
        im = self.disc()
        cv2.ellipse(im, (60, 22), (9, 1), 0, 0, 360, (252, 252, 250, 255), -1)   # enclosed paper gap near the edge
        out, st = defringe(im)
        self.assertGreater(st["sliver_px"], 0)
        self.assertEqual(int(out[22, 60, 3]), 0)

    def test_skin_highlight_and_large_light_paint_kept(self):
        im = np.zeros((120, 120, 4), np.uint8)
        cv2.circle(im, (60, 60), 44, (110, 40, 30, 255), -1)          # dark outline round a bald scalp
        cv2.circle(im, (60, 60), 41, SKIN, -1)
        cv2.ellipse(im, (60, 24), (12, 2), 0, 0, 360, (250, 240, 225, 255), -1)   # sheen on the scalp
        cv2.rectangle(im, (40, 50), (80, 90), (248, 246, 240, 255), -1)          # a big cream veil
        out, _ = defringe(im)
        self.assertTrue((out[:, :, 3] == im[:, :, 3]).all(), "painted highlights or light cloth were removed")

    def test_clean_white_cloth_and_pale_hair_kept(self):
        """Clean RGBA art: a white veil and pale hair drawn up to the silhouette (no ink, no paper) stay."""
        im = np.zeros((120, 160, 4), np.uint8)
        cv2.rectangle(im, (20, 20), (70, 100), (250, 250, 250, 255), -1)        # white veil, no outline
        cv2.ellipse(im, (115, 60), (30, 40), 0, 0, 360, (238, 236, 228, 255), -1)  # pale (white) hair
        cv2.line(im, (100, 30), (125, 90), (200, 196, 188, 255), 2)             # light strand lines
        for k in (1, 4):
            big = cv2.resize(im, (im.shape[1] * k, im.shape[0] * k), interpolation=cv2.INTER_NEAREST)
            out, st = defringe(big, k)
            self.assertTrue((out[:, :, 3] == big[:, :, 3]).all(), f"clean light art eroded at k={k}: {st}")

    def test_small_pale_decorations_kept(self):
        """An earring or bead drawn with its own ink outline near dark hair is a detail, not paper."""
        im = self.disc()
        for k in (1, 4):
            d = im.copy()
            cv2.circle(d, (60, 27), 4, INK, -1)
            cv2.circle(d, (60, 27), 3, (252, 252, 250, 255), -1)          # round white bead, inked
            cv2.circle(d, (95, 60), 3, (250, 248, 240, 255), -1)          # catch-light on dark hair
            big = cv2.resize(d, (d.shape[1] * k, d.shape[0] * k), interpolation=cv2.INTER_NEAREST)
            out, _ = defringe(big, k)
            self.assertEqual(int(out[27 * k, 60 * k, 3]), 255, f"bead removed at k={k}")
            self.assertEqual(int(out[60 * k, 95 * k, 3]), 255, f"catch-light removed at k={k}")

    def test_derived_texture_scale(self):
        """The same matte at 4x (a derived, upscaled texture) is peeled to the same depth in art px."""
        im = self.disc()
        big = cv2.resize(im, (480, 480), interpolation=cv2.INTER_NEAREST)
        out, st = defringe(big, 4)
        self.assertGreater(st["halo_px"], 0)
        inner = np.zeros(big.shape[:2], np.uint8)
        cv2.circle(inner, (240, 240), 160, 1, -1)
        self.assertTrue((out[:, :, 3][inner > 0] == 255).all())

    def test_protect_mask_wins(self):
        im = self.disc()
        prot = np.zeros(im.shape[:2], bool)
        prot[:, :60] = True
        out, _ = defringe(im, protect=prot)
        self.assertTrue((out[:, :60, 3] == im[:, :60, 3]).all())
        self.assertLess(int(out[60, 104, 3]), 255)                      # unprotected matte still peeled

    def test_transparent_input_untouched(self):
        im = np.zeros((30, 30, 4), np.uint8)
        out, st = defringe(im)
        self.assertEqual(st, {"halo_px": 0, "sliver_px": 0})
        self.assertTrue((out == im).all())


class SimilarityFitTests(unittest.TestCase):
    """Substitution alignment: a drawn face is placed without shear, so a laugh is never stretched."""

    def test_similarity_has_no_shear(self):
        src = np.float32([[0, 0], [30, -4], [22, 21]])
        dst = np.float32([[149, 102], [187, 100], [172, 128]])
        M = fit_points(src, dst, "t", similarity=True)
        A = M[:, :2]
        self.assertAlmostEqual(float(A[0, 0]), float(A[1, 1]), places=5)
        self.assertAlmostEqual(float(A[0, 1]), float(-A[1, 0]), places=5)

    def test_similarity_recovers_exact_transform(self):
        th, s, t = np.radians(12), 1.3, np.float32([40, -7])
        R = s * np.float32([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        src = np.float32([[0, 0], [30, 0], [15, 25], [5, 40]])
        M = fit_points(src, src @ R.T + t, "t", similarity=True)
        self.assertLess(np.abs(M[:, :2] - R).max(), 1e-4)
        self.assertLess(np.abs(M[:, 2] - t).max(), 1e-3)

    def test_degenerate_points_refused(self):
        with self.assertRaises(ManifestError):
            fit_points(np.float32([[0, 0], [10, 0], [20, 0]]), np.float32([[0, 0], [10, 1], [20, 2]]), "t", similarity=True)


def add_laugh(pack: Path, root: Path, manifest: dict, white_paper: bool = True) -> dict:
    """A drawn 'laugh' face for the synthetic figure: the same head with a large open mouth, drawn on
    white paper that reaches past the head silhouette."""
    full = np.array(Image.open(pack / "characters/fig/full.png"))
    im = np.zeros_like(full)
    im[:, :] = (255, 255, 255, 255) if white_paper else (0, 0, 0, 0)
    cv2.circle(im, (58, 40), 30, SKIN, -1)
    cv2.circle(im, (58, 40), 30, INK, 2)
    for x in (47, 69):
        cv2.ellipse(im, (x, 36), (6, 3), 0, 180, 360, INK, 2)           # happy closed eyes
    cv2.ellipse(im, (58, 55), (12, 7), 0, 0, 360, (90, 20, 30, 255), -1)  # laughing mouth
    Image.fromarray(im).save(pack / "characters/fig/laugh.png")
    m = copy.deepcopy(manifest)
    m["swaps"] = {"laugh": {
        "part": "head", "slot": "face", "own_mouth": True, "key": False,
        "source": {"path": "characters/fig/laugh.png", "sha256": sha(pack / "characters/fig/laugh.png")},
        "polygons": [[[20, 0], [100, 0], [100, 80], [20, 80]]],
        "fit": "similarity", "src_points": [[47, 36], [69, 36], [58, 55]], "dst_points": [[47, 36], [69, 36], [58, 55]],
        "dst_polygons": [[[10, 0], [110, 0], [110, 90], [10, 90]]], "feather": 0,
        "speech": {"smile": 0.8, "squint": 0.4},
        "face": {"eyes": [], "brows": []}}}
    (root / "fig_laugh.json").write_text(json.dumps(m))
    return m


class FaceQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.pack, cls.manifest = make_pack(cls.root)
        add_laugh(cls.pack, cls.root, cls.manifest)
        cls.rig = load_rig(cls.root / "fig_laugh.json", cls.pack)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_speaking_expression_paints_one_mouth(self):
        """Duplicate mouth representations: speech over a drawn laugh uses the base face, never both."""
        talk = render(self.rig, face=FaceState(expression="laugh", mouth=mouth_for("D")), **BIG)
        base = render(self.rig, face=FaceState(smile=0.8, squint=0.4, mouth=mouth_for("D")), **BIG)
        self.assertLess(float(np.abs(talk - base).max()), 1e-5)
        drawn = render(self.rig, face=FaceState(expression="laugh", art_mouth=True), **BIG)
        y, x = to_screen(58, 55)
        self.assertLess(float(drawn[y, x].max()), 0.45, "silent laugh should show the drawn open mouth")

    def test_speech_controls_validated(self):
        bad = copy.deepcopy(self.rig.swaps["laugh"])
        bad["speech"] = {"jaw": 1.0}
        self.rig.swaps["laugh_bad"] = bad
        try:
            with self.assertRaises(ManifestError):
                self.rig.speaking_face(FaceState(expression="laugh_bad", mouth=mouth_for("C")))
        finally:
            del self.rig.swaps["laugh_bad"]

    def test_drawn_face_stays_inside_head_silhouette(self):
        """Mask overlap: the substituted drawing's paper never extends the head (white outline defect)."""
        drawn = render(self.rig, face=FaceState(expression="laugh", art_mouth=True), **BIG)
        plain = render(self.rig, face=FaceState(art_mouth=True), **BIG)
        outside = np.ones(drawn.shape[:2], bool)
        cv2.circle(outside.view(np.uint8), (30 + 3 * 58, 20 + 3 * 40), 3 * 33, 0, -1)
        self.assertLess(float(np.abs(drawn - plain)[outside].max()), 1e-5)

    def test_gaze_leaves_no_pupil_remnant(self):
        """Texture deformation: moving the pupil repaints its old place (and anti-aliased rim) as sclera."""
        look = render(self.rig, face=FaceState(gaze=(-1.0, 0.0)), **BIG)
        y, x = to_screen(48 + 2.4, 37)
        patch = look[y - 2:y + 3, x - 2:x + 3]
        self.assertGreater(float(patch.min()), 0.55, "dark ghost of the pupil left behind")

    def test_closed_lid_matches_surrounding_skin(self):
        """Blink lids carry the face's own skin, not a flat disc wider than the eye."""
        shut = render(self.rig, face=FaceState(blink=1.0), **BIG)
        skin = np.float32(SKIN[:3]) / 255
        y, x = to_screen(47, 32)
        self.assertLess(float(np.abs(shut[y, x] - skin).max()), 0.08)
        y2, x2 = to_screen(47, 26.5)   # just above the eye: no ring at the lid edge
        self.assertLess(float(np.abs(shut[y2, x2] - skin).max()), 0.08)

    def test_mouth_erase_leaves_no_old_mouth(self):
        """Invalid mouth deformation: the drawn mouth is gone before the procedural one is painted."""
        F = self.rig._faces[None]
        L = self.rig._L
        c = L([58, 54]).astype(int)
        crop = F["no_mouth"][c[1] - 3:c[1] + 4, c[0] - 8:c[0] + 9].astype(np.float32)
        self.assertGreater(float(crop.min()), 90, "ink of the drawn mouth survives the erase")

    def test_face_cache_consistent_across_instances(self):
        """Facial cache consistency: a state paints identically whatever was painted before, in any rig instance."""
        other = load_rig(self.root / "fig_laugh.json", self.pack)
        states = [FaceState(expression="laugh", mouth=mouth_for("E")), FaceState(gaze=(0.63, 0.0), blink=0.41),
                  FaceState(expression="laugh", art_mouth=True, blink=1.0)]
        for st in states:
            self.rig.face_levels(FaceState(worry=1.0))
            a = self.rig.face_levels(st)[0]
            b = other.face_levels(st)[0]
            self.assertTrue(np.array_equal(a, b))
            q = st.quantized()
            self.assertEqual(q.key(), st.key())


class BeardMouthTests(unittest.TestCase):
    def test_beard_fill_has_no_backdrop_or_lip_colour(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pack, m = make_pack(root)
            im = np.array(Image.open(pack / "characters/fig/full.png"))
            cv2.ellipse(im, (58, 58), (24, 16), 0, 0, 360, (70, 40, 21, 255), -1)          # beard
            cv2.ellipse(im, (58, 54), (8, 3), 0, 0, 360, (230, 150, 120, 255), -1)          # light lips in it
            Image.fromarray(im).save(pack / "characters/fig/full.png")
            m["source"]["sha256"] = sha(pack / "characters/fig/full.png")
            m["face"]["mouth"].update({"fill": "beard", "erase": [[[48, 50], [68, 50], [68, 58], [48, 58]]]})
            (root / "fig.json").write_text(json.dumps(m))
            r = load_rig(root / "fig.json", pack)
            c = r._L([58, 54]).astype(int)
            crop = r._faces[None]["no_mouth"][c[1] - 2:c[1] + 3, c[0] - 6:c[0] + 7].astype(np.float32)
            self.assertLess(float(crop.max()), 150, "light lip or skin patch left inside the beard")


if __name__ == "__main__":
    unittest.main()


class SoftEdgeBodyTests(unittest.TestCase):
    def test_under_soft_edge_is_opt_in_and_validated(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pack, m = make_pack(root)
            m["parts"][0]["under_soft_edge"] = ["nope"]
            (root / "fig.json").write_text(json.dumps(m))
            with self.assertRaises(ManifestError):
                load_rig(root / "fig.json", pack)
            m["parts"][0]["under_soft_edge"] = ["head"]
            (root / "fig.json").write_text(json.dumps(m))
            r = load_rig(root / "fig.json", pack)
            # limbs are never rebuilt under: moving the arm away leaves no strip of paint where it was
            fr = render(r, {"shoulder_r.rot": -80}, FaceState(art_mouth=True))
            self.assertLess(float(fr[20 + 120:20 + 148, 40 + 84:40 + 97].max()), 0.02)


class DefringeOptInTests(unittest.TestCase):
    def test_rig_cleanup_is_opt_in(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pack, m = make_pack(root)
            im = np.array(Image.open(pack / "characters/fig/full.png"))
            ring = (cv2.dilate((im[:, :, 3] > 0).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & (im[:, :, 3] == 0)
            im[ring] = (252, 252, 252, 255)                                   # white matte round the figure
            Image.fromarray(im).save(pack / "characters/fig/full.png")
            m["source"]["sha256"] = sha(pack / "characters/fig/full.png")
            (root / "plain.json").write_text(json.dumps(m))
            plain = load_rig(root / "plain.json", pack)
            self.assertFalse(hasattr(plain, "defringe_stats"), "cleanup ran without opt-in")
            m["defringe"] = True
            (root / "on.json").write_text(json.dumps(m))
            self.assertGreater(load_rig(root / "on.json", pack).defringe_stats["halo_px"], 0)
            m["defringe"] = {"protect": [[[0, 0], [120, 0], [120, 220], [0, 220]]]}
            (root / "prot.json").write_text(json.dumps(m))
            self.assertEqual(load_rig(root / "prot.json", pack).defringe_stats["halo_px"], 0)
            m["defringe"] = "yes"
            (root / "bad.json").write_text(json.dumps(m))
            with self.assertRaises(ManifestError):
                load_rig(root / "bad.json", pack)
