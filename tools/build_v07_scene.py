"""Writes the v0.7 acceptance plans (landscape and vertical) from one set of actors, acting and dialogue.

Invented technical scene (not Scripture): the young villager walks along the riverbank, stops, speaks, and hands a basket to the
woodcutter, who receives it; Elisha answers. Only the camera shots and the frame size differ between the two plans.
Run from the repository root:  python tools/build_v07_scene.py
"""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
base = json.loads((root / "projects/v06_world_scale_riverbank/scene.json").read_text())
V = (258 + 0, 374)

actors = {
    "villager": {"rig": "library/raster_rigs/young_villager_shawl.json", "x": 10, "y": 374, "height_m": 1.6,
                 "voice": {"voice": "af_heart", "speed": 1.0}, "jaw_drop": 3.0, "blinks": [2.2, 6.1, 10.4], "look_reach": 24,
                 "walks": [{"t0": 0.3, "t1": 3.9, "x1": 262, "lead": "r", "step_m": 0.36, "arm_swing": 3}]},
    "woodcutter": {"rig": "library/raster_rigs/woodcutter.json", "x": 350, "y": 366, "height_m": 1.72,
                   "voice": {"voice": "am_michael", "speed": 1.0}, "jaw_drop": 4.0, "blinks": [1.4, 5.2, 9.7],
                   "mirror": {"reason": "interim: faces left toward the villager until a left-facing drawing exists"}},
    "elisha": {"rig": "library/raster_rigs/elisha.json", "x": 470, "y": 362, "height_m": 1.68,
               "voice": {"voice": "bm_george", "speed": 0.88}, "jaw_drop": 5.0, "blinks": [3.3, 8.6, 12.9],
               "mirror": {"reason": "interim: faces left toward the others until a left-facing drawing exists"}},
}
M = [306, 252]          # where the two palms meet for the handover (world px)
HOLD = [329, 236]       # the woodcutter carries the basket here, in front of his chest
acting = {
    "villager": {
        "look": [[0, [330, 190]], [3.7, "woodcutter"], [8.2, "elisha"], [9.4, "woodcutter"]],
        "reach.r": [[0, None], [6.5, M], [8.8, None]],
        "face.smile": [[0, 0.15], [3.9, 0.4], [4.4, 0.6], [8.8, 0.7], [15, 0.7]],
        "face.raise": [[0, 0.0], [4.2, 0.25], [6.0, 0.1], [15, 0.1]],
    },
    "woodcutter": {
        "facing": [[0, "right"], [4.0, "left"]],
        "look": [[0, "elisha"], [3.6, "villager"], [11.0, "elisha"]],
        "reach.r": [[0, None], [6.9, M], [8.8, HOLD], [10.6, None]],
        "face.smile": [[0, 0.1], [4.0, 0.2], [8.3, 0.65], [15, 0.7]],
        "face.raise": [[0, 0.0], [3.9, 0.3], [5.0, 0.0], [15, 0.0]],
    },
    "elisha": {
        "facing": [[0, "left"]],
        "look": [[0, "woodcutter"], [3.7, "villager"], [8.4, "woodcutter"], [11.0, "villager"]],
        "face.smile": [[0, 0.1], [10.8, 0.2], [11.8, 0.6], [15, 0.65]],
    },
}
props = {"basket": {"source": "props/basket.png", "sha256": "08966c8433afde794ef04d285a676b4b8ad927c81b8efa6a24cfc3f134f45948",
                    "length": 34, "anchor": [0.5, 0.07],
                    "events": [{"t": 0.0, "type": "attach", "actor": "villager", "socket": "palm_r", "upright": True, "angle": 0},
                               {"t": 7.7, "type": "handoff", "from": {"actor": "villager", "socket": "palm_r"},
                                "to": {"actor": "woodcutter", "socket": "palm_r"}, "duration": 0.9, "upright": True, "angle": 0}]}}
dialogue = [
    {"id": "v07_villager", "actor": "villager", "start": 4.3, "text": "Peace to you both. I brought this for the workers."},
    {"id": "v07_woodcutter", "actor": "woodcutter", "start": 8.9, "text": "Bless you. We have not eaten since dawn."},
    {"id": "v07_elisha", "actor": "elisha", "start": 11.5, "text": "The Lord sees every kind deed."},
]
land = [
    {"start": 0.0, "end": 3.9, "type": "wide, follows the villager walking in", "from": [120, 262, 250], "to": [250, 262, 250], "dof": 0.0},
    {"start": 3.9, "end": 7.4, "type": "three-shot as she arrives and speaks", "from": [330, 262, 250], "to": [336, 262, 244], "dof": 0.0},
    {"start": 7.4, "end": 11.2, "type": "medium two-shot for the handover", "from": [306, 262, 240], "to": [314, 262, 232], "dof": 0.0},
    {"start": 11.2, "end": 15.0, "type": "closing three-shot, Elisha answers", "from": [345, 262, 248], "to": [352, 262, 252], "dof": 0.0},
]
vert = [
    {"start": 0.0, "end": 3.9, "type": "vertical, follows the villager walking in", "from": [60, 262, 250], "to": [228, 262, 250], "dof": 0.0},
    {"start": 3.9, "end": 7.4, "type": "vertical two-shot, she speaks", "from": [300, 262, 250], "to": [306, 262, 244], "dof": 0.0},
    {"start": 7.4, "end": 11.2, "type": "vertical handover", "from": [308, 258, 220], "to": [314, 258, 214], "dof": 0.0},
    {"start": 11.2, "end": 15.0, "type": "vertical, woodcutter holds the basket; Elisha answers", "from": [372, 262, 262], "to": [402, 262, 262], "dof": 0.0},
]


def plan(shots, size, name):
    d = {"id": name, "title": "Grace Animation Studio v0.7: walk, turn, speak and hand over a basket",
         "note": "Invented technical acceptance scene (not Scripture, not an episode). Planted-foot walking, a labelled mirrored "
                 "turn, arm reach IK and a prop handover. Needs the private pack and its 4x copy.",
         "fps": 30, "resolution": size, "duration": 15.0, "location": base["location"], "wind": base["wind"],
         "actors": actors, "dialogue": dialogue, "shots": shots, "acting": acting, "props": props, "effects": [], "sounds": []}
    return d


for fn, shots, size, nm in (("scene.json", land, [1920, 1080], "v07_basket_handoff"),
                            ("scene_vertical.json", vert, [1080, 1920], "v07_basket_handoff_vertical")):
    (root / "projects/v07_basket_handoff" / fn).write_text(json.dumps(plan(shots, size, nm), indent=1))
print("ok")
