"""Regression tests for independent review guardrails."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from studio.plan import validate_plan
from studio.project import Project
from studio.props import validate_events
from studio.script import Compiler
from studio.validation import ManifestError
from studio.voice import VoiceEngine

ROOT = Path(__file__).resolve().parents[1]


class ReviewGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = Project.load(ROOT / "projects/riverside_demo/project.json")
        _, cls.plans = Compiler(cls.project, animatic=True).compile(
            (ROOT / "projects/riverside_demo/script.fountain").read_text()
        )
        cls.loc = cls.project.location("riverbank", load_pixels=False)

    def validate(self, plan):
        return validate_plan(plan, self.project.characters, self.project.clips,
                             self.loc, self.project.props)

    def test_negative_dialogue_start(self):
        plan = copy.deepcopy(self.plans[0])
        plan["dialogue"][0]["start"] = -0.25
        with self.assertRaises(ManifestError):
            self.validate(plan)

    def test_duplicate_dialogue_id(self):
        plan = copy.deepcopy(self.plans[0])
        plan["dialogue"][1]["id"] = plan["dialogue"][0]["id"]
        with self.assertRaises(ManifestError):
            self.validate(plan)

    def test_invalid_prop_duration(self):
        for duration in (0, -1, float("inf"), "1"):
            with self.subTest(duration=duration), self.assertRaises(ManifestError):
                validate_events("hat", [{"type": "place", "t": 0, "at": [0, 0]},
                                         {"type": "throw", "t": 1, "to": [1, 2],
                                          "duration": duration}], set())

    def test_out_of_scene_prop_event(self):
        plan = copy.deepcopy(self.plans[0])
        events = plan["props"]["hat"]["events"]
        events.append({"type": "hide", "t": plan["duration"] + 1})
        with self.assertRaises(ManifestError):
            self.validate(plan)

    def test_cache_rejects_modified_metadata(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            model, voices = d / "model.onnx", d / "voices.bin"
            model.write_bytes(b"test model")
            voices.write_bytes(b"test voices")
            engine = VoiceEngine(model, voices, rhubarb=sys.executable, cache=d / "cache")
            class Fake:
                def create(self, *args, **kwargs):
                    return np.sin(np.arange(2400) * 0.1) * 0.1, 24000
            with patch.object(engine, "_engine", return_value=Fake()) as synth:
                args = ("line", "Test line.", {"voice": "af_heart"})
                first = engine.record(*args, lipsync=False)
                engine.record(*args, lipsync=False)
                self.assertEqual(synth.call_count, 1)
                meta = first.audio.with_suffix(".json")
                raw = json.loads(meta.read_text())
                raw["transcript"] = "wrong"
                meta.write_text(json.dumps(raw))
                new = engine.record(*args, lipsync=False)
                self.assertEqual(synth.call_count, 2)
                self.assertEqual(new.metadata["transcript"], "Test line.")
