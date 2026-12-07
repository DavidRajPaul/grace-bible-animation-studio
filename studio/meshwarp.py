"""Mesh deformation for painted (raster) artwork.

A part's artwork is covered by a regular triangle mesh. Each vertex is skinned to one or
more bones (linear blend skinning), exactly like Spine/Godot Polygon2D cutout rigs. To
draw, the deformed triangles are rasterized into a screen-space triangle-id buffer and
each covered pixel is mapped back to texture space with its triangle's inverse affine,
then sampled once with ``cv2.remap``. Because the source texture stays continuous,
elbows, wrists, necks and torsos bend without the seams of rigid cut pieces.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Mesh:
    verts: np.ndarray      # (N, 2) rest positions in texture pixels
    tris: np.ndarray       # (M, 3) vertex indices
    weights: np.ndarray    # (N, B) skin weights, rows sum to 1
    bones: list[str]


def grid_mesh(alpha: np.ndarray, step: int) -> tuple[np.ndarray, np.ndarray]:
    """Triangulate every grid cell that touches the (dilated) alpha mask."""
    h, w = alpha.shape
    m = (alpha > 0).astype(np.uint8)
    nx, ny = int(np.ceil(w / step)) + 1, int(np.ceil(h / step)) + 1
    # a cell is used if any mask pixel lies inside it, plus a one-cell margin for soft edges
    occ = np.zeros((ny - 1, nx - 1), bool)
    ys, xs = np.nonzero(m)
    occ[np.minimum(ys // step, ny - 2), np.minimum(xs // step, nx - 2)] = True
    occ = cv2.dilate(occ.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    idx = -np.ones((ny, nx), int)
    verts, tris = [], []

    def vid(i, j):
        if idx[j, i] < 0:
            idx[j, i] = len(verts)
            verts.append((i * step, j * step))
        return idx[j, i]

    for j, i in zip(*np.nonzero(occ)):
        a, b, c, d = vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)
        tris += [(a, b, c), (a, c, d)]
    return np.asarray(verts, np.float32), np.asarray(tris, np.int32)


def segment_weights(verts: np.ndarray, segments: list[tuple[np.ndarray, np.ndarray]], falloff: float,
                    region_bias: np.ndarray | None = None) -> np.ndarray:
    """Weights by distance to each bone segment, softened by ``falloff`` (texture px)."""
    d = []
    for a, b in segments:
        ab = b - a
        L = float(ab @ ab) or 1.0
        u = np.clip(((verts - a) @ ab) / L, 0, 1)
        p = a + u[:, None] * ab
        d.append(np.linalg.norm(verts - p, axis=1))
    d = np.stack(d, 1)
    w = np.exp(-(d - d.min(1, keepdims=True)) / max(falloff, 1e-3))
    if region_bias is not None:
        w = w * region_bias
    return (w / w.sum(1, keepdims=True)).astype(np.float32)


def skin(mesh: Mesh, mats: dict[str, np.ndarray]) -> np.ndarray:
    """Linear blend skinning: mats maps bone -> 2x3 affine (rest texture -> target space)."""
    M = np.stack([mats[b] for b in mesh.bones])                 # (B, 2, 3)
    v = np.concatenate([mesh.verts, np.ones((len(mesh.verts), 1), np.float32)], 1)   # (N, 3)
    per = np.einsum("bij,nj->nbi", M, v)                        # (N, B, 2)
    return np.einsum("nb,nbi->ni", mesh.weights, per).astype(np.float32)


def draw_mesh(dst: np.ndarray, tex: np.ndarray, mesh_src: np.ndarray, tris: np.ndarray, dst_pts: np.ndarray,
              tint: np.ndarray | None = None, opacity: float = 1.0) -> None:
    """Composite premultiplied RGBA ``tex`` (float32 0..1) onto ``dst`` (float32 RGB 0..1, in place).

    ``mesh_src`` are vertex positions in ``tex`` pixels, ``dst_pts`` the same vertices on screen.
    """
    H, W = dst.shape[:2]
    lo = np.floor(dst_pts.min(0)).astype(int) - 2
    hi = np.ceil(dst_pts.max(0)).astype(int) + 2
    x0, y0 = max(lo[0], 0), max(lo[1], 0)
    x1, y1 = min(hi[0], W), min(hi[1], H)
    if x1 <= x0 or y1 <= y0:
        return
    bw, bh = x1 - x0, y1 - y0
    ids = np.full((bh, bw), -1, np.int32)
    P = dst_pts - (x0, y0)
    # Triangles are drawn in order, so later triangles win where a bent mesh folds over itself.
    tri_pts = np.round(P[tris] * 16).astype(np.int32)
    for k, t in enumerate(tri_pts):
        cv2.fillConvexPoly(ids, t, int(k), lineType=cv2.LINE_8, shift=4)
    valid = ids >= 0
    if not valid.any():
        return
    # Per-triangle inverse affine: screen (x, y, 1) -> texture (u, v)
    S = P[tris]                                                 # (M, 3, 2)
    T = mesh_src[tris]
    A = np.concatenate([S, np.ones((len(tris), 3, 1), np.float32)], 2)   # (M, 3, 3)
    det = np.linalg.det(A)
    ok = np.abs(det) > 1e-6
    Ainv = np.zeros_like(A)
    Ainv[ok] = np.linalg.inv(A[ok])
    coef = np.einsum("mij,mjk->mik", Ainv, T)                   # (M, 3, 2): [x y 1] @ coef = (u, v)
    yy, xx = np.nonzero(valid)
    c = coef[ids[yy, xx]]
    fx, fy = xx.astype(np.float32), yy.astype(np.float32)
    u = fx * c[:, 0, 0] + fy * c[:, 1, 0] + c[:, 2, 0]
    v = fx * c[:, 0, 1] + fy * c[:, 1, 1] + c[:, 2, 1]
    mapx = np.full((bh, bw), -10, np.float32)
    mapy = np.full((bh, bw), -10, np.float32)
    mapx[yy, xx] = u
    mapy[yy, xx] = v
    src = cv2.remap(tex, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    a = src[:, :, 3:4] * opacity
    rgb = src[:, :, :3] * opacity
    if tint is not None:
        rgb = rgb * tint
    region = dst[y0:y1, x0:x1]
    region *= 1 - a
    region += rgb
