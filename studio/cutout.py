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


def defringe(rgba: np.ndarray, k: int = 1, halo: float = 2.5, sliver: float = 10.0) -> tuple[np.ndarray, dict]:
    """Remove paper and white-matte remnants at a drawing's silhouette, without eroding its ink outline.

    * **Halo:** near-white, unsaturated pixels within ``halo`` art px of the transparent background and
      connected to it (white matte left from cutting a drawing off white paper). A drawing's own light
      paint is kept: only near-white pixels that touch the outside are peeled.
    * **Slivers:** small enclosed islands of paper colour within ``sliver`` art px of the outside, e.g. the
      paper between two hair strands that a flood fill from outside cannot reach. Large light areas (a cream
      veil, eye whites, teeth) are kept: an island must be small and close to the silhouette.

    ``k`` is the texture scale (texture px per art px). Returns the cleaned RGBA and pixel counts."""
    out = rgba.copy()
    a = out[:, :, 3]
    rgb = out[:, :, :3].astype(np.int16)
    mn, mx = rgb.min(2), rgb.max(2)
    outside = a < 16
    dist = cv2.distanceTransform((~outside).astype(np.uint8), cv2.DIST_L2, 3)
    # halo: near-white pixels touching the outside, peeled through connected near-white pixels in the band
    white = (mn > 232) & (mx - mn < 30) & ~outside & (dist <= halo * k)
    n, lab = cv2.connectedComponents(white.astype(np.uint8), connectivity=8)
    touch = cv2.dilate(outside.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    ids = np.unique(lab[white & touch])
    halo_px = np.isin(lab, ids[ids > 0])
    # slivers: small paper-coloured islands close to the silhouette
    paper = (mn > 205) & (mx - mn < 50) & ~outside & ~halo_px
    n2, lab2, st, _ = cv2.connectedComponentsWithStats(paper.astype(np.uint8), connectivity=8)
    near = dist <= sliver * k
    skin = (rgb[:, :, 0] > 180) & (rgb[:, :, 0] - rgb[:, :, 2] > 60) & (mn < 205)
    slv = np.zeros_like(paper)
    max_area = 700 * k * k
    for i in range(1, n2):
        if st[i, cv2.CC_STAT_AREA] <= max_area:
            m = lab2 == i
            if near[m].mean() <= 0.5:
                continue
            # a highlight painted on skin (a bald scalp's sheen) is art, not paper: skip islands whose
            # surrounding ring is mostly warm skin paint
            ring = (cv2.dilate(m.astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8)) > 0) & ~m & ~outside
            if ring.any() and skin[ring].mean() > 0.25:
                continue
            slv |= m
    kill = halo_px | slv
    if kill.any():
        kill = cv2.dilate(kill.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        kill &= (mn > 170) & ~outside      # grow only into light anti-aliased edge pixels, never into ink
        out[:, :, 3] = np.where(kill, 0, a)
    return out, {"halo_px": int(halo_px.sum()), "sliver_px": int(slv.sum())}
