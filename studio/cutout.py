"""Cut drawings out of flat-paper reference sheets (shared by tools and drawing substitutions)."""
from __future__ import annotations

import cv2
import numpy as np


def paper_colour(lab: np.ndarray) -> np.ndarray:
    border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    return np.median(border, axis=0)


def region_alpha(img: np.ndarray, polygons, key: bool = True, tol: float = 26.0) -> np.ndarray:
    """Float alpha (0..1) for the drawing inside ``polygons`` (image px).

    With ``key`` the paper inside the polygon is removed by flood fill from the polygon border through
    paper-coloured pixels, so the ink outline bounds the drawing. An RGBA source keeps its own alpha."""
    h, w = img.shape[:2]
    poly = np.zeros((h, w), np.uint8)
    for p in polygons:
        cv2.fillPoly(poly, [np.round(np.asarray(p) * 16).astype(np.int32)], 1, cv2.LINE_8, shift=4)
    a = poly.astype(np.float32)
    if img.shape[2] == 4 and img[:, :, 3].min() < 250:
        a = a * img[:, :, 3].astype(np.float32) / 255
    if key:
        lab = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_RGB2LAB).astype(np.float32)
        ring = (cv2.dilate(poly, np.ones((3, 3), np.uint8)) > 0) & ~(cv2.erode(poly, np.ones((3, 3), np.uint8)) > 0)
        ys, xs = np.nonzero(poly)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        sub = lab[y0:y1, x0:x1]
        paper = np.median(lab[ring], axis=0) if ring.any() else paper_colour(sub)
        near = (np.linalg.norm(lab - paper, axis=2) < tol) & (poly > 0)
        n, lbl = cv2.connectedComponents(near.astype(np.uint8), connectivity=4)
        edge = ring & near
        bg = np.isin(lbl, np.unique(lbl[edge])[np.unique(lbl[edge]) > 0])
        a = a * ~bg
    return cv2.GaussianBlur(a, (0, 0), 0.7)
