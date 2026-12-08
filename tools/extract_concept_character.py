"""Cut one character out of a flat-background concept sheet into a private RGBA drawing.

Concept sheets (several characters on one cream background) are not rig sources by themselves.
This tool turns one column of such a sheet into a ``full.png`` that ``studio.raster_rig`` can
calibrate, and records its provenance:

* the sheet must match the expected SHA-256 (so a rig is never calibrated on different art);
* the background is removed by flood fill from the crop border through pixels close to the
  sampled paper colour; the ink outline stops the fill, so light costume paint inside the
  outline is kept even when it is close to the paper colour;
* soft ground shadows below ``--floor`` are dropped (scenes draw their own contact shadows);
* the alpha edge is softened by one pixel, and the result is written with a JSON record.

Private art stays private: write the output into the private pack, never into Git.

    python tools/extract_concept_character.py SHEET.png --sha256 HASH --box 30 0 357 941 \
        --floor 905 --out PACK/characters/young_villager/full.png
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def extract(rgb: np.ndarray, tol: float = 26.0, floor: int | None = None, pad: int = 6,
            open_below: int | None = None) -> np.ndarray:
    """Return an RGBA crop. ``rgb`` is the crop of the sheet (H, W, 3) uint8."""
    h, w = rgb.shape[:2]
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    paper = np.median(border, axis=0)
    near = np.linalg.norm(lab - paper, axis=2) < tol
    # flood fill from every border pixel that looks like paper
    seeds = np.zeros((h, w), np.uint8)
    seeds[0, :] = seeds[-1, :] = seeds[:, 0] = seeds[:, -1] = 1
    seeds &= near.astype(np.uint8)
    n, lbl = cv2.connectedComponents(near.astype(np.uint8), connectivity=4)
    bg_labels = np.unique(lbl[seeds > 0])
    bg = np.isin(lbl, bg_labels[bg_labels > 0])
    fg = ~bg
    if open_below is not None:
        # between the feet, paper and soft ground shadow can be enclosed by the hem and sandals;
        # there, any pale low-chroma pixel is background whatever its connectivity
        chroma = np.hypot(lab[:, :, 1] - 128, lab[:, :, 2] - 128)
        pale = (np.linalg.norm(lab - paper, axis=2) < tol * 2.2) | ((chroma < 34) & (lab[:, :, 0] > 110))
        band = np.zeros_like(pale)
        band[open_below:] = pale[open_below:]
        n, lbl, stats, _ = cv2.connectedComponentsWithStats(band.astype(np.uint8), connectivity=4)
        big = np.isin(lbl, [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 80])
        fg &= ~big
    if floor is not None:
        fg[floor:] = False
    # keep the largest component (the character) plus anything touching it after a small close
    fg8 = fg.astype(np.uint8)
    n, lbl, stats, _ = cv2.connectedComponentsWithStats(fg8, connectivity=8)
    if n > 1:
        keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        big = lbl == keep
        near_big = cv2.dilate(big.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        small = [i for i in range(1, n) if i != keep and stats[i, cv2.CC_STAT_AREA] >= 12
                 and near_big[lbl == i].any()]
        fg = big | np.isin(lbl, small)
    a = fg.astype(np.float32)
    a = cv2.GaussianBlur(a, (0, 0), 0.6)
    a = np.where(fg, np.maximum(a, 0.5), a * 0.6)
    alpha = np.uint8(np.clip(a, 0, 1) * 255)
    ys, xs = np.nonzero(alpha > 8)
    y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad + 1)
    out = np.dstack([rgb, alpha])[y0:y1, x0:x1]
    out[out[:, :, 3] == 0, :3] = 0
    return out, (int(x0), int(y0))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sheet", type=Path)
    ap.add_argument("--sha256", required=True, help="expected SHA-256 of the sheet")
    ap.add_argument("--box", type=int, nargs=4, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--floor", type=int, help="sheet row below which everything is ground shadow")
    ap.add_argument("--open-below", type=int, help="sheet row below which enclosed pale paper/shadow is removed")
    ap.add_argument("--tol", type=float, default=26.0)
    ap.add_argument("--margin", type=int, default=0, help="transparent margin added on every side (room for garment overlays)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    data = a.sheet.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if got != a.sha256:
        raise SystemExit(f"sheet hash mismatch: {got}")
    x0, y0, x1, y1 = a.box
    rgb = np.array(Image.open(a.sheet).convert("RGB"))[y0:y1, x0:x1]
    floor = None if a.floor is None else a.floor - y0
    rgba, (ox, oy) = extract(rgb, a.tol, floor, open_below=None if a.open_below is None else a.open_below - y0)
    if a.margin:
        rgba = np.pad(rgba, ((a.margin, a.margin), (a.margin, a.margin), (0, 0)))
        ox, oy = ox - a.margin, oy - a.margin
    a.out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba).save(a.out)
    rec = {"sheet_sha256": got, "box": a.box, "crop_origin_in_sheet": [x0 + ox, y0 + oy],
           "size": [rgba.shape[1], rgba.shape[0]], "margin": a.margin, "floor": a.floor, "open_below": a.open_below, "tol": a.tol,
           "output_sha256": hashlib.sha256(a.out.read_bytes()).hexdigest(),
           "status": "concept_cutout_review_required"}
    a.out.with_suffix(".json").write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec))


if __name__ == "__main__":
    main()
