"""Adapters that bring existing artwork into the generic rig format.

``pilot`` converts the v0.2 pilot cutouts (body / head / gesture arm / mouth
overlays produced by rendering/prepare.py from the approved reference sheet)
into character manifests, so the approved characters keep their exact painted
identity while gaining the shared skeleton, acting clips, lip sync and
renderer. The painted bodies are single layers: legs cannot bend until the
artwork is separated into limb layers, so these manifests have no leg IK and
are suitable for standing dialogue only. This limitation is reported, not hidden.

    python -m studio.adapters pilot --out library/characters/pilot
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .character import VISEMES
from .validation import require

REPO = Path(__file__).resolve().parents[1]
# Foot anchors (pixels in each cutout canvas) from episodes/acceptance_v2.json.
PILOT_FOOT_ANCHORS = {"elisha": [251, 696], "woodcutter": [160, 671]}


def pilot_cutout_manifest(name: str, spec: dict, foot_anchor, asset_dir: str = "assets/characters") -> dict:
    fx, fy = foot_anchor
    hx, hy = spec["pivot"]
    ax, ay = spec["arm_pivot"]
    base = f"{asset_dir}/{name}"
    eyes = [{"at": [x - hx, y - hy], "r": [9, 11], "pupil": 0.01, "lid": 0.0} for x, y in spec.get("eyes", [])]
    return {
        "id": f"pilot_{name}", "name": name.title(),
        "description": "Approved pilot cutout artwork mapped onto the generic skeleton (standing dialogue only; legs are part of the painted body).",
        "license": "Owner-supplied artwork; redistribution rights unverified (see assets/README.md)",
        "height": float(fy), "ankle_height": 0, "stance": 0,
        "palette": {"outline": "#4e2b1a", "skin": "#e2975a"},
        "bones": [
            {"name": "root"},
            {"name": "chest", "parent": "root", "at": [0, -fy * 0.45]},
            {"name": "head", "parent": "root", "at": [hx - fx, hy - fy]},
            {"name": "upper_arm_near", "parent": "root", "at": [ax - fx, ay - fy]},
            {"name": "forearm_near", "parent": "upper_arm_near", "at": [0, 60]},
            {"name": "hand_near", "parent": "forearm_near", "at": [0, 60]},
        ],
        "ik": [],
        "parts": [
            {"name": "body", "bone": "root", "z": 0, "image": f"{base}/body.png", "pivot": [fx, fy]},
            {"name": "arm", "bone": "upper_arm_near", "z": 2, "image": f"{base}/gesture_arm.png", "pivot": [ax, ay]},
            {"name": "head", "bone": "head", "z": 4, "image": f"{base}/head.png", "pivot": [hx, hy]},
        ],
        "face": {"bone": "head", "z": 5, "eyes": [], "brows": [],
                 "image_pivot": [hx, hy], "mouth_images": {v: f"{base}/mouth_{v}.png" for v in VISEMES},
                 "notes": "Blink lids use the approved eye positions: " + json.dumps(eyes)},
        "voice": {"engine": "kokoro", "voice": {"elisha": "bm_george", "woodcutter": "am_michael"}.get(name, "am_michael"),
                  "speed": {"elisha": 0.85, "woodcutter": 0.95}.get(name, 1.0), "lang": "en-gb" if name == "elisha" else "en-us"},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m studio.adapters")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pilot")
    p.add_argument("--rigs", default="rigs/characters.json")
    p.add_argument("--out", default="library/characters/pilot")
    a = ap.parse_args(argv)
    spec = json.loads((REPO / a.rigs).read_text())
    out = REPO / a.out
    out.mkdir(parents=True, exist_ok=True)
    for name, s in spec.items():
        require(name in PILOT_FOOT_ANCHORS, f"No foot anchor recorded for {name}")
        m = pilot_cutout_manifest(name, s, PILOT_FOOT_ANCHORS[name])
        (out / f"pilot_{name}.json").write_text(json.dumps(m, indent=1) + "\n")
        print(out / f"pilot_{name}.json")


if __name__ == "__main__":
    main()
