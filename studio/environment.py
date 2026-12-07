"""Layered, animated environments described entirely by data.

A location manifest lists back-to-front layers (gradient, vector shapes or a
painted image), each with a parallax factor and optional effects:

* ``ripple``  water displacement and moving highlights inside a polygon mask
* ``sway``    wind bending for grass, reeds and foliage, rooted at ``base_y``
* ``drift``   slow horizontal scrolling (clouds), wrapping around

Layers flagged ``front`` are composited over the actors (foreground
occlusion). The ground profile and named stage marks used by the script
compiler live in the same manifest, so nothing is hard-coded to one painting.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .geometry import Affine
from .shapes import color, draw_shape, validate_shape
from .validation import require, number, pair, safe_id, contained_path

EFFECTS = {"ripple", "sway", "drift"}


@dataclass
class Layer:
    id: str
    parallax: float
    front: bool
    rgba: np.ndarray                     # premultiplied alpha, float32 0..1, (H, W, 4)
    effects: list[dict]
    masks: list[np.ndarray | None] = field(default_factory=list)


class Location:
    def __init__(self, data: dict, root: Path, density: float | None = None, load_pixels: bool = True):
        self.data = data
        lid = data.get("id")
        require(safe_id(lid), f"Invalid location id {lid!r}")
        self.id = lid
        require(pair(data.get("size")) and min(data["size"]) > 0, f"{lid}: invalid size")
        self.width, self.height = (float(v) for v in data["size"])
        self.density = float(density or data.get("density", 2.0))
        require(0 < self.density <= 6, f"{lid}: invalid density")
        g = data.get("ground", [[0, self.height * 0.85], [self.width, self.height * 0.85]])
        require(isinstance(g, list) and len(g) >= 2 and all(pair(p) for p in g), f"{lid}: invalid ground")
        require(all(a[0] < b[0] for a, b in zip(g, g[1:])), f"{lid}: ground x must increase")
        self.ground_pts = [tuple(map(float, p)) for p in g]
        self.marks = {}
        for name, m in data.get("marks", {}).items():
            require(safe_id(name) and number(m), f"{lid}: mark {name!r} must be an x coordinate")
            self.marks[name] = float(m)
        self.objects = {}
        for name, m in data.get("objects", {}).items():
            require(safe_id(name) and pair(m), f"{lid}: object {name!r} must be [x, y]")
            self.objects[name] = (float(m[0]), float(m[1]))
        self.ambience = data.get("ambience", {})
        self.palette = data.get("palette", {})
        self.layers: list[Layer] = []
        raw = data.get("layers")
        require(isinstance(raw, list) and raw, f"{lid}: no layers")
        for i, layer in enumerate(raw):
            where = f"{lid}.layers[{i}]"
            require(safe_id(layer.get("id")), f"{where}: invalid id")
            p = layer.get("parallax", 1.0)
            require(number(p) and 0 <= p <= 3, f"{where}: invalid parallax")
            for e in layer.get("effects", []):
                require(e.get("type") in EFFECTS, f"{where}: unknown effect {e.get('type')!r}")
                if e["type"] in ("ripple", "sway"):
                    require(isinstance(e.get("mask"), list) and len(e["mask"]) >= 3 and all(pair(q) for q in e["mask"]), f"{where}: effect needs a polygon mask")
            for j, s in enumerate(layer.get("shapes", [])):
                validate_shape(s, f"{where}.shapes[{j}]")
            if "image" in layer:
                img = contained_path(root, layer["image"])
                require(not load_pixels or img.is_file(), f"{where}: missing image {layer['image']}")
            if load_pixels:
                self.layers.append(self._build(layer, root))

    @staticmethod
    def load(path: str | Path, root: Path, **kw) -> "Location":
        return Location(json.loads(Path(path).read_text()), root, **kw)

    # ------------------------------------------------------------------ build
    def _raster_size(self):
        return int(math.ceil(self.width * self.density)), int(math.ceil(self.height * self.density))

    def _build(self, spec: dict, root: Path) -> Layer:
        W, H = self._raster_size()
        ss = 2
        if "image" in spec:
            img = Image.open(contained_path(root, spec["image"])).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
        else:
            img = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
            if "gradient" in spec:
                top = np.array(color(spec["gradient"][0], self.palette), np.float32)
                bot = np.array(color(spec["gradient"][1], self.palette), np.float32)
                u = np.linspace(0, 1, H * ss, dtype=np.float32)[:, None]
                arr = np.repeat((top * (1 - u) + bot * u)[:, None, :], W * ss, axis=1).astype(np.uint8)
                img = Image.fromarray(arr, "RGBA")
            d = ImageDraw.Draw(img, "RGBA")
            m = Affine.scale(self.density * ss)
            for s in spec.get("shapes", []):
                draw_shape(d, s, m, self.palette, self.density * ss)
            img = img.resize((W, H), Image.Resampling.LANCZOS)
        rgba = np.asarray(img, dtype=np.float32) / 255.0
        rgba[:, :, :3] *= rgba[:, :, 3:4]   # premultiply: correct filtering and cheap compositing
        masks = []
        for e in spec.get("effects", []):
            if "mask" in e:
                mk = np.zeros((H, W), np.uint8)
                cv2.fillPoly(mk, [np.round(np.array(e["mask"], np.float64) * self.density).astype(np.int32)], 255)
                feather = max(1.0, e.get("feather", 6) * self.density)
                masks.append(cv2.GaussianBlur(mk, (0, 0), feather).astype(np.float32) / 255.0)
            else:
                masks.append(None)
        return Layer(spec["id"], float(spec.get("parallax", 1.0)), bool(spec.get("front", False)), rgba, spec.get("effects", []), masks)

    # ------------------------------------------------------------------ query
    def ground(self, x: float) -> float:
        pts = self.ground_pts
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return pts[-1][1]

    # ------------------------------------------------------------------ render
    def render(self, cam: tuple[float, float, float, float], size: tuple[int, int], t: float, front: bool) -> np.ndarray | None:
        """Composite this location's back (front=False) or front layers for a camera rectangle.

        Returns premultiplied float32 RGBA (H, W, 4), or None if there are no such layers.
        """
        out_w, out_h = size
        cx, cy, cw, ch = cam
        zoom = out_h / ch
        acc = None
        for layer in self.layers:
            if layer.front != front:
                continue
            # parallax about the world centre: far layers (p<1) travel less
            ox = self.width / 2 + (cx + cw / 2 - self.width / 2) * layer.parallax - cw / 2
            oy = self.height / 2 + (cy + ch / 2 - self.height / 2) * layer.parallax - ch / 2
            xs = (ox + (np.arange(out_w, dtype=np.float32) + 0.5) / zoom) * self.density - 0.5
            ys = (oy + (np.arange(out_h, dtype=np.float32) + 0.5) / zoom) * self.density - 0.5
            mx, my = np.meshgrid(xs, ys)
            shimmer = None
            border = cv2.BORDER_REPLICATE
            for e, mk in zip(layer.effects, layer.masks):
                kind = e["type"]
                if kind == "drift":
                    mx = mx + float(e.get("speed", 6.0)) * t * self.density
                    border = cv2.BORDER_WRAP
                    continue
                m = cv2.remap(mk, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                wx, wy = mx / self.density, my / self.density
                if kind == "ripple":
                    amp = float(e.get("amplitude", 2.5))
                    k = 2 * math.pi / float(e.get("wavelength", 36.0))
                    sp = float(e.get("speed", 1.0))
                    dx = amp * (np.sin(wy * k * 1.7 + t * 3.1 * sp) + 0.45 * np.sin(wx * k * 0.35 - wy * k + t * 2.2 * sp))
                    dy = amp * 0.3 * np.sin(wx * k * 0.6 + t * 2.4 * sp)
                    mx = mx + (dx * m * self.density).astype(np.float32)
                    my = my + (dy * m * self.density).astype(np.float32)
                    s = float(e.get("shimmer", 0.06))
                    hl = np.sin(wx * k * 0.5 + wy * k * 1.3 - t * 3.6 * sp) * np.sin(wx * k * 0.13 - wy * k * 0.4 + t * 1.9 * sp)
                    add = (s * np.clip(hl, 0, 1) ** 3 * m).astype(np.float32)
                    shimmer = add if shimmer is None else shimmer + add
                elif kind == "sway":
                    amp = float(e.get("amplitude", 5.0))
                    base, height = float(e.get("base_y", self.height)), float(e.get("height", 120.0))
                    sp = float(e.get("speed", 1.0))
                    bend = np.clip((base - wy) / height, 0, 1) ** 1.6
                    gust = 0.65 + 0.35 * math.sin(t * 0.7 * sp)
                    dx = amp * gust * bend * (np.sin(t * 2.1 * sp + wx * 0.031) + 0.3 * np.sin(t * 5.3 * sp + wx * 0.11))
                    mx = mx - (dx * m * self.density).astype(np.float32)
            px = cv2.remap(layer.rgba, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=border)
            if shimmer is not None:
                px[:, :, :3] = np.minimum(px[:, :, :3] + shimmer[:, :, None] * px[:, :, 3:4], px[:, :, 3:4])
            if acc is None:
                acc = px
            else:
                acc *= 1.0 - px[:, :, 3:4]
                acc += px
        return acc


def over(dst: np.ndarray, src: np.ndarray) -> np.ndarray:
    """Premultiplied 'over' compositing of float RGBA arrays (returns a new array)."""
    return src + dst * (1.0 - src[:, :, 3:4])
