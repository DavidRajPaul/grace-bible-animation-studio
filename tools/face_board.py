"""Facial quality board for a painted rig: every facial state, close up, at native texture resolution.

    python -m tools.face_board library/raster_rigs/woodcutter.json --pack PACK --derived X4 --out woodcutter_faces.png

Tiles: neutral, smile, the rig's drawn expressions, worry, surprise, compassion, half and full blink,
gaze left/right/up, all nine Rhubarb visemes, and speech-to-expression transitions. Each tile is drawn on a
light and a dark background half (seams and white fringes show on one or the other), at 1 texture pixel per
screen pixel or larger, so the artwork is inspected at the resolution it is painted. Diagnostic only.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from studio.raster_rig import VISEMES, FaceState, affine, load_rig, mouth_for

LIGHT, DARK = (0.93, 0.90, 0.84), (0.10, 0.14, 0.12)


def states(rig) -> list[tuple[str, FaceState]]:
    s = [("neutral", FaceState()), ("smile", FaceState(smile=0.8, squint=0.3)),
         ("worry", FaceState(worry=1.0)), ("surprise (brows)", FaceState(raise_=1.0, mouth=mouth_for("D"))),
         ("compassion", FaceState(worry=0.5, smile=0.35)), ("half blink", FaceState(blink=0.5)), ("blink", FaceState(blink=1.0)),
         ("look left", FaceState(gaze=(-1.0, 0.0))), ("look right", FaceState(gaze=(1.0, 0.0))), ("look up", FaceState(gaze=(0.0, -1.0))),
         ("drawn mouth (rest)", FaceState(art_mouth=True))]
    for n, sw in rig.swaps.items():
        if sw.get("slot") == "face":
            s.append((f"{n} (drawn)", FaceState(expression=n, art_mouth=bool(sw.get("own_mouth")))))
            s.append((f"{n} speaking 'E'", FaceState(expression=n, mouth=mouth_for("E"))))
            s.append((f"{n} blink", FaceState(expression=n, art_mouth=bool(sw.get("own_mouth")), blink=1.0)))
    for v in VISEMES:
        s.append((f"viseme {v}", FaceState(mouth=mouth_for(v))))
    s.append(("smile speaking 'C'", FaceState(smile=0.8, mouth=mouth_for("C"))))
    s.append(("worry speaking 'B'", FaceState(worry=1.0, mouth=mouth_for("B"))))
    return s


def head_box(rig, pad=0.6):
    f = rig.m["face"]
    e = np.array([x["center"] for x in f["eyes"]], np.float32)
    c = np.r_[e[:, 0].mean(), (e[:, 1].mean() + f["mouth"]["center"][1]) / 2]
    span = max(np.ptp(e[:, 0]) * 2.6, (f["mouth"]["center"][1] - e[:, 1].mean()) * 2.6)
    return c, span * (1 + pad)


def tile(rig, face, size, scale):
    c, span = head_box(rig)
    out = np.zeros((size, size, 3), np.float32)
    out[:, : size // 2] = LIGHT
    out[:, size // 2:] = DARK
    M = affine(np.eye(2, dtype=np.float32) * scale, np.array([size / 2 - c[0] * scale, size / 2 - c[1] * scale], np.float32))
    rig.draw(out, M, {}, face)
    return out


def board(rig, scale=None, cols=6):
    c, span = head_box(rig)
    scale = scale or max(1.0, float(rig.k))     # one texture pixel per screen pixel at least
    size = int(span * scale)
    items = states(rig)
    rows = (len(items) + cols - 1) // cols
    lab = 26
    sheet = Image.new("RGB", (cols * size, rows * (size + lab)), (250, 246, 238))
    d = ImageDraw.Draw(sheet)
    try:
        fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except OSError:
        fnt = ImageFont.load_default()
    for i, (name, face) in enumerate(items):
        im = Image.fromarray((np.clip(tile(rig, face, size, scale), 0, 1) * 255).astype(np.uint8))
        x, y = (i % cols) * size, (i // cols) * (size + lab)
        sheet.paste(im, (x, y + lab))
        d.text((x + 6, y + 4), name, fill=(60, 40, 30), font=fnt)
    return sheet


CROP_STATES = ["neutral", "smile", "worry", "surprise (brows)", "half blink", "blink", "look left", "look right", "viseme E", "viseme D"]


def regions(rig) -> list[tuple[str, np.ndarray, float]]:
    """Close-up regions (name, centre in art px, size in art px) from the rig's face landmarks: eyes and lids,
    brows and hairline, mouth corners, beard or jaw, and the near and far cheek/ear silhouette edges."""
    f = rig.m["face"]
    e = np.array([x["center"] for x in f["eyes"]], np.float32)
    mo = np.asarray(f["mouth"]["center"], np.float32)
    w = float(f["mouth"]["width"])
    span = float(np.ptp(e[:, 0])) + 30
    brow = np.array([b["box"] for b in f["brows"]], np.float32)
    bc = np.r_[(brow[:, 0].min() + brow[:, 2].max()) / 2, brow[:, 1].min() - 6]
    eyes_c = e.mean(0)
    return [("eyes and lids", eyes_c, span), ("brows and hairline", bc, span),
            ("mouth corners", mo, w * 1.8), ("jaw / beard", mo + (0, w * 0.8), w * 2.2),
            ("near cheek / ear edge", np.r_[e[:, 0].min() - span * 0.45, (eyes_c[1] + mo[1]) / 2], span * 0.8),
            ("far cheek edge", np.r_[e[:, 0].max() + span * 0.35, (eyes_c[1] + mo[1]) / 2], span * 0.8)]


def crop_sheet(rig, zoom=None, cell=300, names=None):
    """Enlarged crops (one texture pixel = ``zoom/k`` screen px) of every region for the chosen states, each
    split light/dark so fringes show on one background or the other."""
    zoom = zoom or float(rig.k)        # at least one screen px per texture px (native)
    items = [(n, st) for n, st in states(rig) if n in (names or CROP_STATES) or n.endswith("(drawn)") or "speaking" in n]
    regs = regions(rig)
    lab, side = 26, 300
    sheet = Image.new("RGB", (side + len(regs) * cell, lab + len(items) * cell), (250, 246, 238))
    d = ImageDraw.Draw(sheet)
    try:
        fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except OSError:
        fnt = ImageFont.load_default()
    for j, (rn, _, _) in enumerate(regs):
        d.text((side + j * cell + 4, 5), rn, fill=(60, 40, 30), font=fnt)
    for i, (name, face) in enumerate(items):
        d.text((6, lab + i * cell + cell // 2 - 8), name, fill=(60, 40, 30), font=fnt)
        for j, (rn, c, size) in enumerate(regs):
            sc = max(zoom, cell / size)
            out = np.zeros((cell, cell, 3), np.float32)
            out[:, : cell // 2] = LIGHT
            out[:, cell // 2:] = DARK
            M = affine(np.eye(2, dtype=np.float32) * sc, np.array([cell / 2 - c[0] * sc, cell / 2 - c[1] * sc], np.float32))
            rig.draw(out, M, {}, face)
            sheet.paste(Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)), (side + j * cell, lab + i * cell))
    return sheet


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rig", type=Path)
    ap.add_argument("--pack", type=Path, required=True)
    ap.add_argument("--derived", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("build/raster/rigs"))
    ap.add_argument("--scale", type=float)
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--crops", type=Path, help="also write enlarged region crops (eyes, hairline, mouth, jaw, edges)")
    a = ap.parse_args(argv)
    rig = load_rig(a.rig, a.pack, a.derived, a.cache)
    board(rig, a.scale, a.cols).save(a.out)
    print(a.out)
    if a.crops:
        crop_sheet(rig).save(a.crops)
        print(a.crops)


if __name__ == "__main__":
    main()
