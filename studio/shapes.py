"""Resolution-independent vector shapes for characters, props and sets.

Shapes are authored in a bone's (or layer's) local units and tessellated once.
They are drawn with Pillow onto a supersampled canvas, then downsampled for
anti-aliasing, so characters stay crisp at any output resolution.
"""
from __future__ import annotations

from functools import lru_cache

from PIL import ImageColor, ImageDraw

from .geometry import Affine, capsule_points, catmull_rom, ellipse_points
from .validation import require, number, pair

SHAPES = {"poly", "smooth", "ellipse", "capsule", "line"}


def color(value, palette: dict) -> tuple[int, int, int, int] | None:
    if value is None:
        return None
    if isinstance(value, str) and value in palette:
        value = palette[value]
    if isinstance(value, str):
        c = ImageColor.getrgb(value)
        return c if len(c) == 4 else (*c, 255)
    require(isinstance(value, list) and len(value) in (3, 4), f"Invalid colour {value!r}")
    return tuple(int(v) for v in value) + ((255,) if len(value) == 3 else ())


def validate_shape(s: dict, where: str):
    t = s.get("type")
    require(t in SHAPES, f"{where}: unknown shape type {t!r}")
    if t in ("poly", "smooth", "line"):
        pts = s.get("points")
        require(isinstance(pts, list) and len(pts) >= 2 and all(pair(p) for p in pts), f"{where}: invalid points")
    elif t == "ellipse":
        require(pair(s.get("center")) and pair(s.get("radii")), f"{where}: ellipse needs center and radii")
    elif t == "capsule":
        require(pair(s.get("a")) and pair(s.get("b")) and number(s.get("ra")) and number(s.get("rb", s.get("ra"))), f"{where}: invalid capsule")
    if "width" in s:
        require(number(s["width"]) and s["width"] >= 0, f"{where}: invalid stroke width")


def tessellate(s: dict) -> tuple[list[tuple[float, float]], bool]:
    """Local-space outline points and whether the outline is closed."""
    return _tess(_freeze(s))


def _freeze(o):
    if isinstance(o, dict):
        return tuple(sorted((k, _freeze(v)) for k, v in o.items()))
    if isinstance(o, list):
        return tuple(_freeze(v) for v in o)
    return o


@lru_cache(maxsize=8192)
def _tess(frozen) -> tuple[list[tuple[float, float]], bool]:
    s = {k: v for k, v in frozen}
    t = s["type"]
    if t == "poly":
        return [tuple(p) for p in s["points"]], True
    if t == "smooth":
        return catmull_rom([tuple(p) for p in s["points"]], closed=not s.get("open", False), samples=int(s.get("samples", 6))), not s.get("open", False)
    if t == "line":
        pts = [tuple(p) for p in s["points"]]
        return (catmull_rom(pts, closed=False) if s.get("curve") else pts), False
    if t == "ellipse":
        (cx, cy), (rx, ry) = s["center"], s["radii"]
        return ellipse_points(cx, cy, rx, ry, s.get("rotate", 0.0), int(s.get("samples", 36))), True
    if t == "capsule":
        return capsule_points(tuple(s["a"]), tuple(s["b"]), s["ra"], s.get("rb", s["ra"])), True
    raise ValueError(t)


def draw_shape(draw: ImageDraw.ImageDraw, s: dict, m: Affine, palette: dict, stroke_scale: float,
               override_fill=None, mode: str = "both"):
    """Draw one shape. ``mode`` 'stroke' then 'fill' over a group of shapes merges
    their outlines into one silhouette (no seams at elbows and knees)."""
    pts, closed = tessellate(s)
    screen = m.apply_many(pts)
    fill = override_fill if override_fill is not None else color(s.get("fill"), palette)
    stroke = color(s.get("stroke", "outline" if "outline" in palette and s.get("type") != "line" else None), palette)
    width = s.get("width", 2.2 if s.get("type") != "line" else 2.5)
    w = max(1, round(width * stroke_scale)) if width else 0
    if mode == "stroke":
        if closed and stroke is not None and w > 0 and fill is not None:
            draw.line(screen + [screen[0]], fill=stroke, width=2 * w, joint="curve")
            draw.polygon(screen, fill=stroke)
        return
    if closed and fill is not None and len(screen) >= 3:
        if fill[3] < 255:
            _blend_polygon(draw, screen, fill)
        else:
            draw.polygon(screen, fill=fill)
    if mode == "fill" and closed and fill is not None:
        return
    if stroke is not None and w > 0:
        line = screen + [screen[0]] if closed else screen
        draw.line(line, fill=stroke, width=w, joint="curve")
        r = w / 2
        if not closed and s.get("round_caps", True):
            for x, y in (line[0], line[-1]):
                draw.ellipse((x - r, y - r, x + r, y + r), fill=stroke)


def _blend_polygon(draw: ImageDraw.ImageDraw, pts, fill):
    """Pillow replaces RGBA pixels instead of blending, so translucent fills
    (blush, cloud shading) are drawn on a small overlay and composited."""
    from PIL import Image
    img = draw._image
    x0, y0 = max(0, int(min(p[0] for p in pts))), max(0, int(min(p[1] for p in pts)))
    x1, y1 = min(img.width, int(max(p[0] for p in pts)) + 2), min(img.height, int(max(p[1] for p in pts)) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(layer).polygon([(x - x0, y - y0) for x, y in pts], fill=fill)
    if img.mode == "RGBA":
        img.alpha_composite(layer, (x0, y0))
    else:
        img.paste(layer, (x0, y0), layer)
