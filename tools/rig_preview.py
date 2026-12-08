"""Calibration sheet for a painted rig: rest pose, separated layers and test poses.

Use it while placing pivots and polygons in a rig manifest. It renders, side by side on a
neutral background:

* the rest pose with bone pivots and sockets marked;
* the body layer alone (shows what was rebuilt under arms, head and cloth);
* each named test pose (``--pose name:bone.rot=deg,bone.rot=deg``), with an optional
  hand or face substitution (``hand.r=point``, ``face=concern``).

    python -m tools.rig_preview library/raster_rigs/young_villager.json --pack PACK --derived PACK_X4 \
        --pose "wave:shoulder_r.rot=-40,elbow_r.rot=-30" --out build/young_villager_sheet.png
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from studio.raster_rig import FaceState, affine, apply, load_rig


def parse_pose(s: str):
    name, _, body = s.partition(":")
    ch, subs = {}, {}
    for item in filter(None, body.split(",")):
        k, _, v = item.partition("=")
        k = k.strip()
        try:
            ch[k] = float(v)
        except ValueError:
            subs[k] = v.strip()
    return name, ch, subs


def render(rig, ch, subs, scale, face=None, only=None, marks=False):
    W, H = int(rig.size[0] * scale) + 40, int(rig.size[1] * scale) + 40
    frame = np.zeros((H, W, 3), np.float32)
    frame[:] = (0.80, 0.84, 0.78)
    to_screen = affine(np.eye(2, dtype=np.float32) * scale, np.array([20, 20], np.float32))
    G = rig.pose(ch)
    swaps = {k: v for k, v in subs.items() if k.startswith("hand.")}
    expr = subs.get("face")
    if only is not None:
        keep = rig.parts
        rig.parts = [p for p in keep if p.name == only]
        rig.draw(frame, to_screen, ch, None, G=G, swaps=swaps, expression=expr)
        rig.parts = keep
    else:
        rig.draw(frame, to_screen, ch, face, G=G, swaps=swaps, expression=expr)
    img = np.uint8(np.clip(frame, 0, 1) * 255)
    if marks:
        for n in rig.order:
            p = apply(to_screen, apply(G[n], rig.bones[n].pivot))
            cv2.circle(img, (int(p[0]), int(p[1])), 4, (220, 30, 30), -1)
            cv2.putText(img, n, (int(p[0]) + 5, int(p[1]) - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 0, 0), 1, cv2.LINE_AA)
        for n in rig.sockets:
            p, ang = rig.socket(n, G, to_screen)
            q = p + 14 * np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
            cv2.arrowedLine(img, (int(p[0]), int(p[1])), (int(q[0]), int(q[1])), (20, 20, 200), 2)
    return img


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rig", type=Path)
    ap.add_argument("--pack", type=Path, required=True)
    ap.add_argument("--derived", type=Path)
    ap.add_argument("--pose", action="append", default=[])
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--cache", type=Path, default=Path("build/raster/rigs"))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    rig = load_rig(a.rig, a.pack, a.derived, a.cache)
    tiles = [render(rig, {}, {}, a.scale, marks=True), render(rig, {}, {}, a.scale, only="body")]
    for s in a.pose:
        name, ch, subs = parse_pose(s)
        face = FaceState()
        for k, v in ch.items():
            if k.startswith("face."):
                setattr(face, {"face.raise": "raise_"}.get(k, k[5:]), v)
        ch = {k: v for k, v in ch.items() if not k.startswith("face.")}
        face.expression = subs.get("face")
        if face.expression and rig.swaps.get(face.expression, {}).get("own_mouth"):
            face.art_mouth = True
        img = render(rig, ch, subs, a.scale, face=face)
        cv2.putText(img, name, (8, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
        tiles.append(img)
    h = max(t.shape[0] for t in tiles)
    sheet = np.hstack([np.pad(t, ((0, h - t.shape[0]), (0, 0), (0, 0)), constant_values=255) for t in tiles])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(sheet).save(a.out)
    print(a.out, sheet.shape)


if __name__ == "__main__":
    main()
