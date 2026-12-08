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


def defringe(rgba: np.ndarray, k: int = 1, halo: float = 2.5, sliver: float = 10.0, thin: float = 1.5,
             protect: np.ndarray | None = None) -> tuple[np.ndarray, dict]:
    """Remove paper and white-matte remnants at a drawing cut off white paper, without eroding its ink outline.

    Opt-in per rig (manifest ``"defringe": true``): the rules below classify by colour and shape, not by where a
    pixel came from, so they are only for drawings known to have been cut off paper.

    * **Halo:** near-white, unsaturated paper connected to the transparent background *and* backed on its inner
      side mostly by darker paint (the ink outline the matte sits outside of, or the hair strands a pocket of
      paper sits between). A small pocket goes whole; for a larger white area only the band within ``halo`` art
      px of the outside is considered. White cloth, a pale veil edge or white hair drawn up to the silhouette has
      light paint behind it and is kept; a drawn white detail has its own ink outline between it and the
      outside, so it is not connected to the outside at all.
    * **Slivers:** small enclosed islands of paper colour within ``sliver`` art px of the outside that are
      thin (no point more than ``thin`` art px from the island's edge) or elongated (at least 3× the area of a
      disc of the same depth), e.g. paper caught between two hair strands. Compact islands (an earring, a bead,
      a catch-light) and islands ringed by skin paint (a bald scalp's sheen) are kept.
    * ``protect``: a boolean mask of pixels that are never removed (intentional white details).

    ``k`` is the texture scale (texture px per art px). Returns the cleaned RGBA and pixel counts."""
    out = rgba.copy()
    a = out[:, :, 3]
    rgb = out[:, :, :3].astype(np.int16)
    mn, mx = rgb.min(2), rgb.max(2)
    outside = a < 16
    keep = np.zeros(a.shape, bool) if protect is None else protect.astype(bool)
    dist = cv2.distanceTransform((~outside).astype(np.uint8), cv2.DIST_L2, 3)
    ring_k = np.ones((2 * k + 1, 2 * k + 1), np.uint8)
    darker = mx < 170
    # halo: near-white paper touching the outside with ink (not more light paint) on its inner side. A small
    # pocket of paper open to the outside (between two strands) goes whole; for a larger white area only the
    # band within ``halo`` of the outside is a candidate.
    white = (mn > 232) & (mx - mn < 30) & ~outside & ~keep          # white matte
    paperish = (mn > 205) & (mx - mn < 50) & ~outside & ~keep        # white or cream sheet paper
    n, lab, st, _ = cv2.connectedComponentsWithStats(paperish.astype(np.uint8), connectivity=8)
    touch = cv2.dilate(outside.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    touching = set(np.unique(lab[paperish & touch]).tolist()) - {0}
    halo_px = np.zeros(a.shape, bool)
    pad = 2 * k + 1
    max_area = 700 * k * k
    band = dist <= halo * k
    for i in touching:
        x, y, w, h = st[i, :4]
        x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(a.shape[1], x + w + pad), min(a.shape[0], y + h + pad)
        m = lab[y0:y1, x0:x1] == i
        if st[i, cv2.CC_STAT_AREA] > max_area:
            m &= band[y0:y1, x0:x1] & white[y0:y1, x0:x1]
        if not m.any():
            continue
        inner = (cv2.dilate(m.astype(np.uint8), ring_k) > 0) & ~m & ~outside[y0:y1, x0:x1] & ~paperish[y0:y1, x0:x1]
        if inner.any() and darker[y0:y1, x0:x1][inner].mean() >= 0.5:
            halo_px[y0:y1, x0:x1] |= m
    # slivers: small, thin paper-coloured islands close to the silhouette
    paper = (mn > 205) & (mx - mn < 50) & ~outside & ~halo_px & ~keep
    n2, lab2, st2, _ = cv2.connectedComponentsWithStats(paper.astype(np.uint8), connectivity=8)
    near = dist <= sliver * k
    skin = (rgb[:, :, 0] > 180) & (rgb[:, :, 0] - rgb[:, :, 2] > 60) & (mn < 205)
    slv = np.zeros_like(paper)
    for i in range(1, n2):
        if st2[i, cv2.CC_STAT_AREA] > max_area:
            continue
        x, y, w, h = st2[i, :4]
        x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(a.shape[1], x + w + pad), min(a.shape[0], y + h + pad)
        m = lab2[y0:y1, x0:x1] == i
        if near[y0:y1, x0:x1][m].mean() <= 0.5 or touch[y0:y1, x0:x1][m].any():
            continue   # far from the silhouette, or touching the outside (that is the halo rule's job)
        # thin: paper caught between strands; a round bead or earring is a drawn detail
        depth = float(cv2.distanceTransform(np.pad(m.astype(np.uint8), 1), cv2.DIST_L2, 3).max())
        elongation = float(m.sum()) / (np.pi * depth * depth)    # 1 for a disc, large for a gap between strands
        if depth > thin * k + 1 and elongation < 3.0:
            continue
        # a highlight painted on skin (a bald scalp's sheen) is art, not paper
        ring = (cv2.dilate(m.astype(np.uint8), ring_k) > 0) & ~m & ~outside[y0:y1, x0:x1]
        if ring.any() and skin[y0:y1, x0:x1][ring].mean() > 0.25:
            continue
        slv[y0:y1, x0:x1] |= m
    kill = halo_px | slv
    if kill.any():
        kill = cv2.dilate(kill.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        kill &= (mn > 170) & ~outside & ~keep      # grow only into light anti-aliased edge pixels, never into ink
        out[:, :, 3] = np.where(kill, 0, a)
    return out, {"halo_px": int(halo_px.sum()), "sliver_px": int(slv.sum())}
