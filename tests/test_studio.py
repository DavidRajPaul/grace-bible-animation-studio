"""Regression tests for the generic studio engine (rig, motion, staging, compiler, render)."""
import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio.geometry import Affine, two_bone_ik, catmull_rom
from studio.rig import Rig
from studio.motion import Clip, ClipInstance, ClipLibrary, blend, ease
from studio.character import Character, VISEMES
from studio.lipsync import Speech, Line, validate_cues
from studio.performance import bake, foot_slide, plan_walk
from studio.environment import Location
from studio.plan import camera_at, validate_plan
from studio.props import PropDef, PropTrack, validate_events
from studio.project import Project
from studio.validation import ManifestError
from studio.voice import spoken_text, estimated_duration, VoiceEngine

PROJECT = ROOT / "projects/riverside_demo/project.json"
HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def silent(actor, t):
    return "X", 0.0


class Flat:
    def __call__(self, x):
        return 1000.0


class GeometryTests(unittest.TestCase):
    def test_affine_inverse_and_compose(self):
        m = Affine.translate(10, -4) @ Affine.rotate(33) @ Affine.scale(-1.5, 2)
        p = (3.0, 7.0)
        q = m.inverse().apply(m.apply(p))
        self.assertAlmostEqual(q[0], p[0], 6)
        self.assertAlmostEqual(q[1], p[1], 6)

    def test_two_bone_ik_reaches(self):
        root, target = (0.0, 0.0), (30.0, 80.0)
        up, lo, reached, err = two_bone_ik(root, target, 60, 50, -1)
        a = Affine.rotate(up)
        knee = a.apply((0, 60))
        foot = (a @ Affine.translate(0, 60) @ Affine.rotate(lo)).apply((0, 50))
        self.assertAlmostEqual(foot[0], 30, 4)
        self.assertAlmostEqual(foot[1], 80, 4)
        self.assertGreater(knee[0], 0, "bend=-1 puts the knee on the +x (facing) side")
        self.assertEqual(err, 0)

    def test_two_bone_ik_clamps_unreachable(self):
        *_, err = two_bone_ik((0, 0), (0, 500), 60, 50)
        self.assertGreater(err, 0)

    def test_catmull_rom_passes_through_controls(self):
        pts = [(0, 0), (10, 0), (10, 10), (0, 10)]
        out = catmull_rom(pts, samples=4)
        for p in pts:
            self.assertIn(p, [tuple(round(v, 6) for v in q) for q in out])


class RigTests(unittest.TestCase):
    def setUp(self):
        self.mira = Character.load(ROOT / "library/characters/mira.json")
        self.bram = Character.load(ROOT / "library/characters/bram.json")

    def test_rig_requires_single_root(self):
        bad = {"id": "x", "height": 10, "bones": [{"name": "a"}]}
        with self.assertRaises(ManifestError):
            Rig.from_dict(bad)

    def test_bone_parent_must_precede(self):
        bad = {"id": "x", "height": 10, "bones": [{"name": "root"}, {"name": "b", "parent": "c"}, {"name": "c", "parent": "root"}]}
        with self.assertRaises(ManifestError):
            Rig.from_dict(bad)

    def test_ik_chain_must_be_connected(self):
        d = json.loads((ROOT / "library/characters/mira.json").read_text())
        d["ik"][0]["lower"] = "shin_near"
        with self.assertRaises(ManifestError):
            Rig.from_dict(d)

    def test_feet_reach_targets_under_body_motion(self):
        for c in (self.mira, self.bram):
            rest = c.rig.rest_foot_positions()
            targets = {k: ((v[0] + 4, -c.rig.ankle_height), 1.0) for k, v in rest.items()}
            world = c.rig.solve({"pelvis.x": 6, "pelvis.y": 20, "chest.rot": 15}, targets)
            for k, (tgt, _) in targets.items():
                end = world[c.rig.ik[k].end].origin
                self.assertAlmostEqual(end[0], tgt[0], 3)
                self.assertAlmostEqual(end[1], tgt[1], 3)

    def test_draw_all_visemes(self):
        world = self.mira.rig.solve({})
        for v in VISEMES:
            img, off = self.mira.draw(world, {}, Affine.translate(100, 300), (200, 320), 2, v)
            self.assertGreater(img.getbbox()[3] - img.getbbox()[1], 100)


class MotionTests(unittest.TestCase):
    def test_ease_endpoints(self):
        for k in ("linear", "ease", "in", "out", "overshoot", "settle"):
            self.assertAlmostEqual(ease(k, 0), 0, 6)
            self.assertAlmostEqual(ease(k, 1), 1, 6)
        self.assertGreater(max(ease("overshoot", u / 100) for u in range(101)), 1.0)

    def test_clip_validation(self):
        with self.assertRaises(ManifestError):
            Clip.from_dict({"name": "x", "duration": 1, "channels": {"head.rot": [[0, 0], [0, 1]]}})
        with self.assertRaises(ManifestError):
            Clip.from_dict({"name": "x", "duration": 1, "channels": {"head.spin": [[0, 0]]}})

    def test_additive_blend_and_envelope(self):
        lib = ClipLibrary.load_dir(ROOT / "library/clips")
        inst = ClipInstance(lib["nod"], 1.0)
        self.assertEqual(blend([inst], 0.5), {})
        mid = blend([inst, ClipInstance(lib["nod"], 1.0, weight=0.5)], 1.36)
        self.assertAlmostEqual(mid["head.rot"], 1.5 * lib["nod"].sample(0.36)["head.rot"] * inst.envelope(1.36), 4)

    def test_clip_library_loads(self):
        lib = ClipLibrary.load_dir(ROOT / "library/clips")
        for name in ("point", "nod", "crouch", "throw", "talk_beat", "gasp"):
            self.assertIn(name, lib)


def make_plan(actions, duration=4.0, actors=None):
    return {"id": "t", "location": "riverbank", "fps": 24, "duration": duration,
            "actors": actors or {"mira": {"character": "mira", "mark": [500, 1000], "facing": 1}},
            "actions": actions, "props": {}, "dialogue": [], "shots": [{"start": 0, "end": duration, "camera": [600, 800, 600]}]}


class PerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = Project.load(PROJECT)
        cls.chars = cls.project.characters
        cls.clips = cls.project.clips

    def run_plan(self, plan):
        frames, perf = bake(plan, self.chars, self.clips, Flat(), silent)
        return frames, perf

    def test_idle_and_crouch_keep_feet_planted(self):
        frames, perf = self.run_plan(make_plan([{"type": "clip", "actor": "mira", "clip": "crouch", "start": 0.5, "end": 3.0},
                                                {"type": "clip", "actor": "mira", "clip": "point", "start": 1.0}]))
        self.assertLess(foot_slide(frames, {"mira": self.chars["mira"]}), 1e-6)
        for poses in frames:
            p = poses["mira"]
            for k, tgt in p.feet.items():
                end = p.bone_world(self.chars["mira"].rig.ik[k].end).origin
                self.assertLess(math.hypot(end[0] - tgt[0], end[1] - tgt[1]), 0.05)
        crouched = frames[int(2.0 * 24)]["mira"]
        self.assertGreater(crouched.channels["pelvis.y"], 30, "crouch lowers the pelvis")

    def test_walk_reaches_destination_without_sliding(self):
        frames, perf = self.run_plan(make_plan([{"type": "walk", "actor": "mira", "start": 0.2, "to": 820}], duration=5.0))
        self.assertAlmostEqual(frames[-1]["mira"].root[0], 820, 3)
        self.assertLess(foot_slide(frames, {"mira": self.chars["mira"]}), 1e-6)
        swing = sum(1 for f in frames for v in f["mira"].planted.values() if not v)
        self.assertGreater(swing, 24, "feet actually leave the ground while walking")
        xs = [f["mira"].root[0] for f in frames]
        self.assertTrue(all(b >= a - 1e-9 for a, b in zip(xs, xs[1:])), "root moves monotonically")

    def test_walk_plan_alternates_feet(self):
        w = plan_walk(0, 0, 400, 1, {"leg_near": 8, "leg_far": -8}, 22, 120, 1.0)
        feet = [s.foot for s in w.steps]
        self.assertTrue(all(a != b for a, b in zip(feet, feet[1:])))
        self.assertEqual(feet[0], "leg_far", "the trailing foot steps first")

    def test_only_speaker_gets_visemes(self):
        sp = Speech([Line("mira", 1.0, 1.0, [{"start": 0, "end": 1, "value": "D"}], None, 24)], lead=0.0)
        self.assertEqual(sp("mira", 1.5)[0], "D")
        self.assertEqual(sp("bram", 1.5)[0], "X")
        self.assertEqual(sp("mira", 2.1)[0], "X")

    def test_staging_independent_of_speaker(self):
        actors = {"mira": {"character": "mira", "mark": [500, 1000], "facing": 1}, "bram": {"character": "bram", "mark": [760, 1000], "facing": -1}}
        plan = make_plan([], 2.0, actors)
        a, _ = bake(plan, self.chars, self.clips, Flat(), silent)
        talk = Speech([Line("bram", 0.0, 2.0, [{"start": 0, "end": 2, "value": "C"}], None, 24)])
        b, _ = bake(plan, self.chars, self.clips, Flat(), talk)
        for fa, fb in zip(a, b):
            for k in actors:
                self.assertEqual(fa[k].root, fb[k].root)
                self.assertEqual(fa[k].feet, fb[k].feet)


class CueTests(unittest.TestCase):
    def test_strict_cues(self):
        good = [{"start": 0, "end": 0.4, "value": "X"}, {"start": 0.4, "end": 1.0, "value": "B"}]
        self.assertEqual(len(validate_cues(good, 1.0)), 2)
        for bad in ([{"start": 0, "end": 0.4, "value": "X"}, {"start": 0.6, "end": 1.0, "value": "B"}],
                    [{"start": 0, "end": 0.5, "value": "Q"}],
                    [{"start": 0, "end": 0.5, "value": "A"}]):
            with self.subTest(bad=bad), self.assertRaises(ManifestError):
                validate_cues(bad, 1.0)


class LocationTests(unittest.TestCase):
    def test_manifest_and_ground(self):
        loc = Location.load(ROOT / "library/locations/riverbank.json", ROOT, density=0.25)
        self.assertAlmostEqual(loc.ground(0), 1000)
        self.assertGreater(loc.ground(1280), loc.ground(1100))
        back = loc.render((0, 0, 400, 711), (90, 160), 1.0, front=False)
        self.assertEqual(back.shape, (160, 90, 4))
        self.assertTrue((back[:, :, 3] > 0.99).all(), "back layers are opaque")
        a = loc.render((900, 500, 400, 711), (90, 160), 0.0, front=False)
        b = loc.render((900, 500, 400, 711), (90, 160), 0.5, front=False)
        self.assertGreater(abs(a - b).max(), 0.01, "water/wind animate over time")

    def test_bad_effect_rejected(self):
        d = json.loads((ROOT / "library/locations/riverbank.json").read_text())
        d["layers"][0]["effects"] = [{"type": "explode"}]
        with self.assertRaises(ManifestError):
            Location(d, ROOT, load_pixels=False)


class PropTests(unittest.TestCase):
    def test_events_and_throw_starts_from_hand(self):
        prop = PropDef.load(ROOT / "library/props/hat.json")
        with self.assertRaises(ManifestError):
            validate_events("hat", [{"t": 0, "type": "throw", "to": [0, 0]}], {"a"})
        ev = [{"t": 0, "type": "attach", "actor": "a", "hand": "near"}, {"t": 1, "type": "throw", "to": [300, 0], "duration": 1, "splash": True},
              {"t": 2, "type": "float"}]
        tr = PropTrack("hat", prop, ev)
        hand = Affine.translate(50, 60)
        for i in range(25):
            st = tr.step(i / 24, lambda a, b: hand)
        start = tr.step(1.0, lambda a, b: hand)["matrix"].origin
        held = (hand @ prop.grip_transform()).origin
        self.assertAlmostEqual(start[0], held[0], 4)
        self.assertAlmostEqual(start[1], held[1], 4)
        for i in range(25, 72):
            st = tr.step(i / 24, lambda a, b: hand)
        self.assertEqual(len(tr.splashes), 1)
        self.assertAlmostEqual(st["matrix"].origin[0], 300, 3)


class CompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from studio.script import Compiler
        cls.Compiler = Compiler
        cls.project = Project.load(PROJECT)
        cls.text = (ROOT / "projects/riverside_demo/script.fountain").read_text()
        cls.title, cls.plans = Compiler(cls.project, animatic=True).compile(cls.text)

    def test_demo_compiles_cleanly(self):
        self.assertEqual(self.title["title"], "The Hat and the River")
        self.assertEqual(len(self.plans), 2)
        loc = self.project.location("riverbank", load_pixels=False)
        for p in self.plans:
            self.assertEqual(p["warnings"], [])
            validate_plan(p, self.project.characters, self.project.clips, loc, self.project.props)

    def test_continuity_between_scenes(self):
        s1, s2 = self.plans
        last_walk = [a for a in s1["actions"] if a["type"] == "walk" and a["actor"] == "mira"][-1]
        self.assertEqual(s2["actors"]["mira"]["mark"][0], last_walk["to"])
        hat = s2["props"]["hat"]["events"]
        self.assertEqual(hat[0]["type"], "place", "the hat stays in the river across the cut")
        self.assertEqual([e["type"] for e in hat if e["type"] == "attach"], ["attach", "attach"])

    def test_requires_voice_or_animatic(self):
        with self.assertRaises(ManifestError):
            self.Compiler(self.project)

    def test_unknown_sentence_warns_and_location_checked(self):
        c = self.Compiler(self.project, animatic=True)
        _, plans = c.compile("EXT. RIVERBANK - DAY\n\n[[cast: MIRA at left]]\n\nMIRA juggles three oranges.\n")
        self.assertTrue(any("juggles" in w for w in plans[0]["warnings"]))
        with self.assertRaises(ManifestError):
            c.compile("EXT. MOON - NIGHT\n\nNothing.\n")

    def test_dialogue_lines_do_not_overlap(self):
        for p in self.plans:
            d = p["dialogue"]
            for a, b in zip(d, d[1:]):
                self.assertLessEqual(a["start"] + a["duration"], b["start"] + 1e-6)

    def test_camera_inside_world_for_any_aspect(self):
        for aspect in (9 / 16, 16 / 9):
            for p in self.plans:
                for i in range(0, int(p["duration"] * 4)):
                    x, y, w, h = camera_at(p, i / 4, aspect, (2000, 1125))
                    self.assertAlmostEqual(w / h, aspect, 6)
                    self.assertTrue(x >= -1e-6 and y >= -1e-6 and x + w <= 2000 + 1e-6 and y + h <= 1125 + 1e-6)


class VoiceTests(unittest.TestCase):
    def test_spoken_text(self):
        self.assertEqual(spoken_text("Hello (softly) there [beat] friend."), "Hello there friend.")
        self.assertGreater(estimated_duration("One two three four five six."), 2.0)

    def test_no_fallback_without_models(self):
        with self.assertRaises(ManifestError):
            VoiceEngine("/nonexistent/model.onnx", "/nonexistent/voices.bin")


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg not installed")
class RenderSmokeTests(unittest.TestCase):
    def test_tiny_animatic_film(self):
        from studio.script import Compiler
        from studio.render import render_film
        project = Project.load(PROJECT)
        project.data["output"]["resolution"] = [144, 256]
        project.density = 0.3
        _, plans = Compiler(project, animatic=True).compile(
            "EXT. RIVERBANK - DAY\n\n[[cast: MIRA at left, BRAM at center]]\n\nMIRA walks to right.\n\nBRAM nods.\n")
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            out = Path(d) / "smoke.mp4"
            qc = render_film(project, plans, out, workers=1, animatic=True, preset="ultrafast")
            self.assertTrue(qc["decode_ok"])
            self.assertEqual((qc["video"]["width"], qc["video"]["height"]), (144, 256))
            self.assertAlmostEqual(qc["video"]["duration"], plans[0]["duration"], delta=0.1)
            self.assertLess(qc["max_planted_foot_slide_world_units"], 1e-6)
            self.assertLess(abs(qc["loudness"]["integrated_lufs"] + 16), 1.0)
            self.assertEqual(qc["lip_sync"]["non_rest_viseme_frames_while_silent"], 0)


if __name__ == "__main__":
    unittest.main()


class PilotAdapterTests(unittest.TestCase):
    def test_pilot_cutouts_map_onto_generic_rig(self):
        """Synthetic stand-in layers (the approved art is not in Git) exercise the adapter path."""
        from PIL import Image
        from studio.adapters import pilot_cutout_manifest, PILOT_FOOT_ANCHORS
        spec = json.loads((ROOT / "rigs/characters.json").read_text())["woodcutter"]
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            rel = Path(d).relative_to(ROOT).as_posix()
            folder = Path(d) / "woodcutter"
            folder.mkdir()
            size = tuple(spec["size"])
            for n in ["body", "head", "gesture_arm"] + [f"mouth_{v}" for v in VISEMES]:
                im = Image.new("RGBA", size, (0, 0, 0, 0))
                if not n.startswith("mouth") or n != "mouth_X":
                    im.paste((200, 120, 60, 255), (40, 40, size[0] - 40, size[1] - 40))
                im.save(folder / f"{n}.png")
            m = pilot_cutout_manifest("woodcutter", spec, PILOT_FOOT_ANCHORS["woodcutter"], asset_dir=rel)
            c = Character.from_dict(m, ROOT)
            world = c.rig.solve({"head.rot": 5, "upper_arm_near.rot": -20})
            img, _ = c.draw(world, {}, Affine.translate(200, 700) @ Affine.scale(0.5), (400, 720), 1, "D")
            self.assertIsNotNone(img.getbbox())


class PilotLocationTests(unittest.TestCase):
    def test_pilot_masks_are_data(self):
        loc = Location.load(ROOT / "library/locations/pilot_river_detail.json", ROOT, load_pixels=False)
        self.assertEqual((loc.width, loc.height), (778, 390))
        self.assertEqual(loc.marks["woodcutter"], 194)


class ReviewP0Tests(unittest.TestCase):
    """Regressions for the P0 findings in the independent review of PR 1."""

    @classmethod
    def setUpClass(cls):
        from studio.script import Compiler
        cls.project = Project.load(PROJECT)
        cls.loc = cls.project.location("riverbank", load_pixels=False)
        cls.base = Compiler(cls.project, animatic=True).compile((ROOT / "projects/riverside_demo/script.fountain").read_text())[1]

    def check(self, plan, voiced=False):
        validate_plan(plan, self.project.characters, self.project.clips, self.loc, self.project.props, voiced=voiced)

    def mutate(self, fn, scene=0):
        p = json.loads(json.dumps(self.base[scene]))
        fn(p)
        return p

    def test_dialogue_bounds_and_ids(self):
        def neg(p):
            p["dialogue"][0]["start"] = -0.5
        def dup(p):
            p["dialogue"][1]["id"] = p["dialogue"][0]["id"]
        for fn in (neg, dup):
            with self.subTest(fn=fn.__name__), self.assertRaises(ManifestError):
                self.check(self.mutate(fn))

    def test_reach_and_prop_bounds(self):
        def reach(p):
            r = next(a for a in p["actions"] if a["type"] == "reach")
            r["end"] = p["duration"] + 5
        def zero_throw(p):
            next(e for e in p["props"]["hat"]["events"] if e["type"] == "throw")["duration"] = 0
        def late(p):
            p["props"]["hat"]["events"][-1]["t"] = p["duration"] + 1
        def worn_stick(p):
            p["props"]["stick"]["events"] = [{"t": 0, "type": "attach", "actor": "bram", "worn": True}]
        for fn, scene in ((reach, 1), (zero_throw, 0), (late, 0), (worn_stick, 0)):
            with self.subTest(fn=fn.__name__), self.assertRaises(ManifestError):
                self.check(self.mutate(fn, scene))

    def test_voiced_render_requires_real_takes(self):
        with self.assertRaises(ManifestError):
            self.check(self.base[0], voiced=True)

    def test_voice_cache_revalidates(self):
        import numpy as np
        from scipy.io import wavfile
        from studio.voice import load_cached_take, file_digest
        with tempfile.TemporaryDirectory() as d:
            wav, meta_path = Path(d) / "a.wav", Path(d) / "a.json"
            wavfile.write(wav, 24000, (np.sin(np.arange(24000) / 9) * 9000).astype(np.int16))
            cues = [{"start": 0, "end": 0.5, "value": "X"}, {"start": 0.5, "end": 1.0, "value": "C"}]
            expected = {"engine": "kokoro", "model_id": "m", "voice": "af_heart", "speed": 1.0, "lang": "en-us", "transcript": "hi", "aligner": "r/p"}
            meta = dict(expected, duration=1.0, sample_rate=24000, audio_sha256=file_digest(wav), mouthCues=cues)
            meta_path.write_text(json.dumps(meta))
            self.assertIsNotNone(load_cached_take(wav, meta_path, expected, True))
            self.assertIsNone(load_cached_take(wav, meta_path, dict(expected, transcript="changed"), True), "stale transcript")
            self.assertIsNone(load_cached_take(wav, meta_path, dict(expected, aligner="r2/p"), True), "new aligner")
            meta_path.write_text(json.dumps(dict(meta, mouthCues=cues[:1])))
            self.assertIsNone(load_cached_take(wav, meta_path, expected, True), "cues no longer cover the audio")
            meta_path.write_text(json.dumps(meta))
            wav.write_bytes(wav.read_bytes()[:-200])
            self.assertIsNone(load_cached_take(wav, meta_path, expected, True), "corrupt/truncated WAV")
            meta_path.write_text("{not json")
            self.assertIsNone(load_cached_take(wav, meta_path, expected, True), "corrupt metadata")

    def test_unstaged_lines_block_voiced_render(self):
        from studio.render import render_film
        plan = self.mutate(lambda p: p.__setitem__("warnings", ["Could not stage: 'MIRA juggles'"]))
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            with self.assertRaises(ManifestError):
                render_film(self.project, [plan], Path(d) / "x.mp4", workers=1)


class ContactTests(unittest.TestCase):
    def test_pickups_and_handover_do_not_snap(self):
        """A prop may move at most 20 world units (~7% of a character's height) on the frame a hand takes it."""
        from studio.script import Compiler
        from studio.render import prepare_scene
        project = Project.load(PROJECT)
        project.density = 0.2
        _, plans = Compiler(project, animatic=True).compile((ROOT / "projects/riverside_demo/script.fountain").read_text())
        contacts = [c for p in plans for c in prepare_scene(project, p, voiced=False).contacts]
        self.assertEqual(sorted(c["kind"] for c in contacts), ["hand-over", "pick-up", "pick-up"])
        for c in contacts:
            self.assertLess(c["jump_world_units"], 20, c)
