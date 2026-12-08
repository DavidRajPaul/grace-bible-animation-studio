"""Scene-level acting: labelled mirrored facing, reach tracks and a two-actor handoff (synthetic pack)."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from studio.raster_scene import Scene
from studio.validation import ManifestError
from tests.test_raster import make_pack, sha


def build(root, pack, **over):
    plan = {
        "fps": 10, "resolution": [90, 160], "duration": 3.0,
        "location": {"image": "environments/plate.png", "sha256": sha(pack / "environments/plate.png"),
                     "water": [[[0, 90], [360, 90], [360, 150], [0, 150]]]},
        "actors": {"a": {"rig": "fig.json", "x": 100, "y": 190, "height": 100, "voice": {"voice": "x"}},
                   "b": {"rig": "fig.json", "x": 130, "y": 190, "height": 100, "voice": {"voice": "y"}}},
        "dialogue": [], "shots": [{"start": 0, "end": 3.0, "from": [115, 120, 160]}],
        "props": {"stick": {"source": "props/stick.png", "sha256": sha(pack / "props/stick.png"), "length": 12,
                            "events": [{"t": 0, "type": "attach", "actor": "a", "socket": "palm_r"}]}},
    }
    for k, v in over.items():
        plan[k] = v
    d = Path(root) / "proj" / "scene"
    d.mkdir(parents=True, exist_ok=True)
    (d / "scene.json").write_text(json.dumps(plan))
    return Scene(d / "scene.json", pack, None, None, cache=Path(root) / "cache", root=Path(root))


class ActingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.pack, _ = make_pack(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def actors(self, **a_over):
        base = {"rig": "fig.json", "x": 100, "y": 190, "height": 100, "voice": {"voice": "x"}}
        return {"a": dict(base, **a_over), "b": dict(base, x=130, voice={"voice": "y"})}

    def test_facing_needs_an_explicit_mirror_reason(self):
        with self.assertRaises(ManifestError):
            build(self.root, self.pack, acting={"a": {"facing": [[0, "right"], [1, "left"]]}})

    def test_mirrored_actor_turns_through_a_narrow_squash(self):
        s = build(self.root, self.pack, actors=self.actors(mirror={"reason": "interim, no left-facing art"}),
                  acting={"a": {"facing": [[0, "right"], [1.0, "left"]]}})
        self.assertGreater(s.facing("a", 0.5), 0.9)
        self.assertLess(s.facing("a", 2.0), -0.9)
        self.assertEqual(s.actors["a"]["mirror"]["reason"], "interim, no left-facing art")

    def test_reach_track_rejects_bad_targets(self):
        with self.assertRaises(ManifestError):
            build(self.root, self.pack, acting={"a": {"reach.r": [[0, None], [1, [float("nan"), 3]]]}})

    def test_prop_handoff_moves_between_palms(self):
        props = {"stick": {"source": "props/stick.png", "sha256": sha(self.pack / "props/stick.png"), "length": 12,
                           "events": [{"t": 0, "type": "attach", "actor": "a", "socket": "palm_r"},
                                      {"t": 1.0, "type": "handoff", "from": {"actor": "a", "socket": "palm_r"},
                                       "to": {"actor": "b", "socket": "palm_r"}, "duration": 0.5}]}}
        s = build(self.root, self.pack, props=props)
        early = s.prop_state("stick", 0.5)
        late = s.prop_state("stick", 2.0)
        self.assertLess(np.linalg.norm(late["pos"] - s.socket_world("b", "palm_r", 2.0)[0]), 1.0)
        self.assertGreater(np.linalg.norm(early["pos"] - late["pos"]), 5)

    def test_walk_needs_a_rig_with_legs(self):
        with self.assertRaises(ManifestError):
            build(self.root, self.pack, actors=self.actors(walks=[{"t0": 0.2, "t1": 2.0, "x0": 100, "x1": 160}]))


if __name__ == "__main__":
    unittest.main()
