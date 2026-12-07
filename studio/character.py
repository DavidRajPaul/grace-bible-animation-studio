"""Character drawing: rig parts, attachments and a parametric animated face.

A character manifest = rig (bones, IK) + parts (vector shapes or image
layers bound to bones) + face (eyes, lids, brows, mouth) + palette + voice.
Image parts let approved painted artwork be cut into per-bone layers and
reused with the same skeleton, clips and lip sync as vector characters.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw

from .geometry import Affine, ellipse_points
from .rig import Rig
from .shapes import color, draw_shape, validate_shape
from .validation import require, number, pair, safe_id, contained_path

VISEMES = "ABCDEFGHX"
# (opening, width, roundness, teeth, tongue) per Rhubarb/Preston Blair mouth shape
VISEME_SHAPES = {
    "A": (0.00, 0.80, 0.0, 0, 0),   # M B P: lips pressed
    "B": (0.22, 0.95, 0.0, 1, 0),   # K S T EE: teeth together
    "C": (0.48, 0.95, 0.1, 1, 0),   # EH AE
    "D": (0.85, 1.00, 0.2, 1, 1),   # AA: wide open
    "E": (0.50, 0.70, 0.6, 0, 1),   # AO ER: rounded
    "F": (0.30, 0.45, 1.0, 0, 0),   # UW OW W: puckered
    "G": (0.18, 0.88, 0.0, 2, 0),   # F V: upper teeth on lower lip
    "H": (0.55, 0.92, 0.2, 1, 2),   # L: tongue raised
    "X": (0.00, 0.72, 0.0, 0, 0),   # rest
}

EXPRESSIONS = {
    "neutral": {},
    "happy": {"face.smile": 0.8, "face.brow_raise": 0.25, "face.lid": 0.12},
    "kind": {"face.smile": 0.5, "face.brow_raise": 0.1, "face.brow_knit": 0.15, "face.lid": 0.15},
    "sad": {"face.smile": -0.6, "face.brow_knit": 0.8, "face.lid": 0.3},
    "worried": {"face.smile": -0.45, "face.brow_knit": 0.9, "face.brow_raise": 0.2},
    "distressed": {"face.smile": -0.8, "face.brow_knit": 1.0, "face.brow_raise": 0.3, "face.lid": 0.1},
    "surprised": {"face.brow_raise": 1.0, "face.smile": 0.0, "face.lid": -0.15},
    "determined": {"face.brow_knit": -0.6, "face.smile": 0.1, "face.lid": 0.2},
    "relieved": {"face.smile": 0.65, "face.brow_knit": 0.35, "face.lid": 0.25},
    "thoughtful": {"face.smile": 0.0, "face.brow_knit": 0.3, "face.lid": 0.25, "face.look_y": -0.4},
}


@dataclass
class Part:
    bone: str
    z: float
    shapes: list[dict] = field(default_factory=list)
    image: Image.Image | None = None
    pivot: tuple[float, float] = (0.0, 0.0)
    image_scale: float = 1.0
    name: str = ""
    group: str = ""


@dataclass
class Character:
    id: str
    name: str
    rig: Rig
    palette: dict
    parts: list[Part]
    face: dict
    voice: dict
    manifest: dict

    @staticmethod
    def load(path: str | Path, root: Path | None = None) -> "Character":
        """Load a character manifest. Image paths are relative to ``root`` (the repository)."""
        import json
        path = Path(path)
        data = json.loads(path.read_text())
        return Character.from_dict(data, root or Path(__file__).resolve().parents[1])

    @staticmethod
    def from_dict(data: dict, base: Path) -> "Character":
        rig = Rig.from_dict(data, source=base)
        cid = rig.id
        palette = data.get("palette", {})
        require(isinstance(palette, dict), f"{cid}: palette must be an object")
        parts = []
        for i, p in enumerate(data.get("parts", [])):
            where = f"{cid}.parts[{i}]"
            require(p.get("bone") in rig.bones, f"{where}: unknown bone {p.get('bone')!r}")
            require(number(p.get("z", 0)), f"{where}: invalid z")
            part = Part(p["bone"], float(p.get("z", 0)), name=p.get("name", ""), group=p.get("group", ""))
            if "image" in p:
                img_path = contained_path(base, p["image"])
                require(img_path.is_file(), f"{where}: missing image {p['image']}")
                part.image = Image.open(img_path).convert("RGBA")
                require(pair(p.get("pivot")), f"{where}: image part needs pivot")
                part.pivot = tuple(p["pivot"])
                part.image_scale = float(p.get("scale", 1.0))
            for j, s in enumerate(p.get("shapes", [])):
                validate_shape(s, f"{where}.shapes[{j}]")
            part.shapes = p.get("shapes", [])
            require(part.shapes or part.image is not None, f"{where}: part draws nothing")
            parts.append(part)
        require(parts, f"{cid}: character has no parts")
        face = data.get("face", {})
        if face:
            require(face.get("bone") in rig.bones, f"{cid}: face bone unknown")
            require(isinstance(face.get("eyes", []), list), f"{cid}: face.eyes must be a list")
            m = face.get("mouth")
            require(m is None or (pair(m.get("at")) and number(m.get("width")) and number(m.get("height"))), f"{cid}: invalid mouth")
            if "mouth_images" in face:
                # painted mouth overlays (e.g. approved cutout art): one image per viseme, same pivot as the head layer
                imgs = face["mouth_images"]
                require(isinstance(imgs, dict) and set(imgs) == set(VISEMES) and pair(face.get("image_pivot")), f"{cid}: mouth_images needs all of {VISEMES} and image_pivot")
                face["_mouth_imgs"] = {}
                for v, rel in imgs.items():
                    pth = contained_path(base, rel)
                    require(pth.is_file(), f"{cid}: missing mouth image {rel}")
                    face["_mouth_imgs"][v] = Image.open(pth).convert("RGBA")
        voice = data.get("voice", {})
        return Character(cid, data.get("name", cid), rig, palette, parts, face, voice, data)

    # ------------------------------------------------------------------ drawing
    def draw(self, world: dict[str, Affine], channels: dict[str, float], to_screen: Affine,
             viewport: tuple[int, int], ss: int = 3, mouth: str = "X",
             attachments: list[tuple[str, float, list[dict], Affine, dict]] | None = None) -> tuple[Image.Image, tuple[int, int]] | None:
        """Render the posed character. ``to_screen`` maps character space to output pixels.

        Returns (RGBA image, (x, y) paste offset) or None when fully off-screen.
        """
        scale = to_screen.scale_factor
        pts = [to_screen.apply(world[b].origin) for b in self.rig.order]
        pad = self.rig.height * scale * 0.42
        x0 = max(int(min(p[0] for p in pts) - pad), -2)
        y0 = max(int(min(p[1] for p in pts) - pad * 1.2), -2)
        x1 = min(int(max(p[0] for p in pts) + pad) + 1, viewport[0] + 2)
        y1 = min(int(max(p[1] for p in pts) + pad * 0.5) + 1, viewport[1] + 2)
        if x1 <= x0 or y1 <= y0:
            return None
        canvas = Image.new("RGBA", ((x1 - x0) * ss, (y1 - y0) * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(canvas, "RGBA")
        local = Affine.scale(ss) @ Affine.translate(-x0, -y0) @ to_screen
        stroke = scale * ss
        items, groups = [], {}
        for i, p in enumerate(self.parts):
            if p.group and p.image is None:
                if p.group not in groups:
                    groups[p.group] = []
                    items.append((p.z, i, ("group", groups[p.group])))
                groups[p.group].append(p)
            else:
                items.append((p.z, i, p))
        if self.face:
            items.append((float(self.face.get("z", 50)), len(items), "face"))
        for j, att in enumerate(attachments or []):
            items.append((att[1], 1000 + j, att))
        for _, _, item in sorted(items, key=lambda q: (q[0], q[1])):
            if item == "face":
                self._draw_face(d, local @ world[self.face["bone"]], channels, mouth, stroke)
            elif isinstance(item, tuple) and item[0] == "group":
                for mode in ("stroke", "fill"):
                    for p in item[1]:
                        m = local @ world[p.bone]
                        for sh in p.shapes:
                            draw_shape(d, sh, m, self.palette, stroke, mode=mode)
            elif isinstance(item, tuple):
                bone, _, shapes, offset, palette = item
                m = local @ world[bone] @ offset
                for s in shapes:
                    draw_shape(d, s, m, palette, stroke)
            elif item.image is not None:
                m = local @ world[item.bone] @ Affine.translate(-item.pivot[0] * item.image_scale, -item.pivot[1] * item.image_scale) @ Affine.scale(item.image_scale)
                _paste_affine(canvas, item.image, m)
            else:
                m = local @ world[item.bone]
                for s in item.shapes:
                    draw_shape(d, s, m, self.palette, stroke)
        out = canvas.reduce(ss) if ss > 1 else canvas   # box-filter supersampling
        return out, (x0, y0)

    def _draw_face(self, d: ImageDraw.ImageDraw, m: Affine, ch: dict[str, float], mouth: str, stroke: float):
        f, pal = self.face, self.palette
        outline = color(f.get("outline", "outline"), pal)
        lid = max(-0.3, min(1.0, ch.get("face.lid", 0.0)))
        lx, ly = ch.get("face.look_x", 0.0), ch.get("face.look_y", 0.0)
        for eye in f.get("eyes", []):
            (cx, cy), (rx, ry) = eye["at"], eye["r"]
            white = ellipse_points(cx, cy, rx, ry, 0, 28)
            d.polygon(m.apply_many(white), fill=color(f.get("eye_white", "#fffaf0"), pal))
            pr = eye.get("pupil", min(rx, ry) * 0.55)
            px = cx + max(-1, min(1, lx)) * (rx - pr) * 0.75
            py = cy + max(-1, min(1, ly)) * (ry - pr) * 0.6
            d.polygon(m.apply_many(ellipse_points(px, py, pr, pr * 1.12, 0, 20)), fill=color(f.get("iris", "#3b2a20"), pal))
            hl = pr * 0.32
            d.polygon(m.apply_many(ellipse_points(px + pr * 0.35, py - pr * 0.4, hl, hl, 0, 10)), fill=(255, 255, 255, 235))
            closure = max(0.0, min(1.0, eye.get("lid", 0.18) + lid))
            cut = cy - ry + 2 * ry * closure
            lid_pts = _upper_cap(cx, cy, rx * 1.08, ry * 1.08, cut)
            if lid_pts:
                d.polygon(m.apply_many(lid_pts), fill=color(f.get("lid_color", "skin"), pal))
            w = max(1, round(1.8 * stroke))
            d.line(m.apply_many(white + [white[0]]), fill=outline, width=max(1, round(1.2 * stroke)), joint="curve")
            if lid_pts and closure > 0.02:
                y = min(cut, cy + ry)
                hx = rx * math.sqrt(max(0.0, 1 - ((y - cy) / ry) ** 2))
                d.line(m.apply_many([(cx - hx * 1.05, y), (cx, y + ry * 0.06 * (1 - closure)), (cx + hx * 1.05, y)]), fill=outline, width=w, joint="curve")
        raise_, knit = ch.get("face.brow_raise", 0.0), ch.get("face.brow_knit", 0.0)
        for b in f.get("brows", []):
            (bx, by), length, base = b["at"], b["length"], b.get("angle", 0.0)
            inner = 1 if b.get("inner", "left") == "right" else -1
            lift = -raise_ * b.get("travel", 6)
            tilt = knit * b.get("tilt", 16)  # degrees: positive lifts the inner end
            ang = math.radians(base - inner * tilt)
            dx, dy = math.cos(ang) * length / 2, math.sin(ang) * length / 2
            p0, p2 = (bx - dx, by + lift - dy), (bx + dx, by + lift + dy)
            p1 = (bx, by + lift - b.get("arch", 2.5))
            d.line(m.apply_many([p0, p1, p2]), fill=color(b.get("color", "brow"), pal) or outline,
                   width=max(1, round(b.get("width", 4) * stroke)), joint="curve")
        if "mouth" in f:
            self._draw_mouth(d, m, f["mouth"], mouth, ch.get("face.smile", 0.0), stroke, outline)
        if "_mouth_imgs" in f:
            px, py = f["image_pivot"]
            sc = float(f.get("image_scale", 1.0))
            _paste_affine(d._image, f["_mouth_imgs"].get(mouth, f["_mouth_imgs"]["X"]), m @ Affine.translate(-px * sc, -py * sc) @ Affine.scale(sc))
        for s in f.get("overlay", []):
            draw_shape(d, s, m, pal, stroke)

    def _draw_mouth(self, d, m: Affine, spec: dict, vis: str, smile: float, stroke: float, outline):
        pal = self.palette
        (mx, my), W, H = spec["at"], spec["width"], spec["height"]
        opening, width, roundness, teeth, tongue = VISEME_SHAPES.get(vis, VISEME_SHAPES["X"])
        w = W * width * (1 + 0.12 * smile if opening < 0.05 else 1)
        h = H * opening
        corner = -smile * H * 0.28
        n = 14
        xs = [-w / 2 + w * i / n for i in range(n + 1)]

        def prof(x):
            u = 1 - (2 * x / w) ** 2
            return max(0.0, u) ** (0.5 + 0.4 * (1 - roundness))

        def bow(x):  # corners lifted by smile, centre stays
            return corner * (2 * x / w) ** 2
        if h < 0.6:
            pts = [(mx + x, my + bow(x) + 0.25 * smile * H * prof(x)) for x in xs]
            d.line(m.apply_many(pts), fill=color(spec.get("line", "mouth_line"), pal) or outline,
                   width=max(1, round(spec.get("line_width", 2.6) * stroke * (1.35 if vis == "A" else 1))), joint="curve")
            return
        upper = [(mx + x, my + bow(x) - h * 0.32 * prof(x)) for x in xs]
        lower = [(mx + x, my + bow(x) + h * 0.68 * prof(x)) for x in xs]
        poly = upper + lower[::-1]
        d.polygon(m.apply_many(poly), fill=color(spec.get("inside", "mouth"), pal))
        if teeth:
            depth = (0.28 if teeth == 1 else 0.5)
            t_pts = upper + [(x, y + min(h * depth, (lo[1] - y) * 0.6)) for (x, y), lo in zip(upper[::-1], lower[::-1])]
            d.polygon(m.apply_many(t_pts), fill=color(spec.get("teeth", "#fbf7ee"), pal))
        if tongue:
            lift = 0.55 if tongue == 2 else 0.3
            g_pts = lower[2:-2] + [(x, y - (y - up[1]) * lift) for (x, y), up in zip(lower[2:-2][::-1], upper[2:-2][::-1])]
            d.polygon(m.apply_many(g_pts), fill=color(spec.get("tongue", "#d9646a"), pal))
        d.line(m.apply_many(poly + [poly[0]]), fill=outline, width=max(1, round(1.8 * stroke)), joint="curve")


def _upper_cap(cx, cy, rx, ry, cut):
    """Polygon of the ellipse region above horizontal line y=cut (an eyelid)."""
    if cut <= cy - ry:
        return []
    cut = min(cut, cy + ry)
    v = (cut - cy) / ry
    a0 = math.asin(max(-1.0, min(1.0, v)))
    # angles measured with y = cy + ry*sin(t); upper half is t in (-pi, 0)
    start, end = math.pi - a0, 2 * math.pi + a0
    n = 20
    return [(cx + rx * math.cos(start + (end - start) * i / n), cy + ry * math.sin(start + (end - start) * i / n)) for i in range(n + 1)]


def _paste_affine(canvas: Image.Image, img: Image.Image, m: Affine):
    """Composite an image layer through an affine transform (image px -> canvas px)."""
    inv = m.inverse()
    corners = m.apply_many([(0, 0), (img.width, 0), (0, img.height), (img.width, img.height)])
    x0, y0 = max(0, int(min(c[0] for c in corners))), max(0, int(min(c[1] for c in corners)))
    x1, y1 = min(canvas.width, int(max(c[0] for c in corners)) + 2), min(canvas.height, int(max(c[1] for c in corners)) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    sub = inv @ Affine.translate(x0, y0)
    layer = img.transform((x1 - x0, y1 - y0), Image.Transform.AFFINE, sub.tuple(), resample=Image.Resampling.BICUBIC)
    canvas.alpha_composite(layer, (x0, y0))
