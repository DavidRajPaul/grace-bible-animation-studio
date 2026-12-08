"""Render a character scale board and an environment comparison at true physical scale.

    python -m tools.scale_board library/scale_boards/v06_cast.json --pack PACK --out scale_board.png

Every figure is cut from a hashed private drawing and scaled *uniformly* so that sole-to-crown equals
its height in metres (never stretched). Figures share one ground line and a metric ruler. The
environment panel puts an adult, a child, grass, a bush, flowers, a doorway, a tent and a tree on one
ground line at the world-scale defaults (library/world_scale.json). Diagnostic only: placing art at
the right size says nothing about whether the art is approved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio.cutout import region_alpha  # noqa: E402
from studio.raster_rig import pack_path  # noqa: E402
from studio.validation import require  # noqa: E402
from studio.world_scale import load_profile  # noqa: E402

PAPER = (247, 240, 226)
INK = (60, 40, 30)
# Two independent status axes, shown on every figure so the board is never read as approval of concept art,
# and approved art is never read as an animated rig (or the reverse)
ART = {
    "approved": ("ART: APPROVED", (46, 120, 60)),
    "concept": ("ART: CONCEPT, PENDING APPROVAL", (120, 110, 100)),
    "planned": ("ART: PLANNED (NONE YET)", (130, 70, 150)),
}
RIG = {
    "full_body": ("RIG: CALIBRATED FULL-BODY", (40, 90, 160)),
    "experimental": ("RIG: EXPERIMENTAL, NOT FULL-BODY", (190, 110, 20)),
    "none": ("RIG: NONE", (150, 140, 130)),
    "planned": ("RIG: PLANNED", (130, 70, 150)),
}
PLANNED = ART["planned"][1]


def status_tags(f):
    """The figure's (art, rig) tags; both axes are required and validated separately."""
    a, r = f.get("art"), f.get("rig")
    require(a in ART, f"{f['label']}: art must be one of {sorted(ART)}, not {a!r}")
    require(r in RIG, f"{f['label']}: rig must be one of {sorted(RIG)}, not {r!r}")
    return [ART[a], RIG[r]]


def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def load(pack: Path, src: dict) -> np.ndarray:
    p = pack_path(pack, src["path"], "scale board")
    require(p.is_file(), f"{src['path']} missing from the pack")
    require(hashlib.sha256(p.read_bytes()).hexdigest() == src["sha256"], f"{src['path']} changed; refusing a different drawing")
    return np.array(Image.open(p).convert("RGBA"))


def cut(img: np.ndarray, box, key=True) -> np.ndarray:
    x0, y0, x1, y1 = box
    poly = [np.float32([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])]
    a = region_alpha(img, poly, key=key) if key else np.zeros(img.shape[:2], np.float32)
    if not key:
        a[y0:y1, x0:x1] = 1
    out = img[y0:y1, x0:x1].copy()
    a = a[y0:y1, x0:x1]
    if key:   # keep the figure: the largest component and anything inside its bounds (labels and bubbles go)
        n, lab, st, _ = cv2.connectedComponentsWithStats((a > 0.5).astype(np.uint8))
        if n > 1:
            big = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
            bx, by, bw, bh = st[big, :4]
            keep = np.zeros(n, bool)
            for i in range(1, n):
                x, y, w, h = st[i, :4]
                keep[i] = i == big or (x >= bx and y >= by and x + w <= bx + bw and y + h <= by + bh)
            a = a * keep[lab]
    out[:, :, 3] = (np.clip(a, 0, 1) * (out[:, :, 3] / 255.0) * 255).astype(np.uint8)
    return out


def scaled(rgba: np.ndarray, s: float) -> Image.Image:
    im = Image.fromarray(rgba)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def planned_art(height_m: float, ppm: float) -> tuple[np.ndarray, float, float]:
    """A dashed stand-in outline for a planned asset: never mistaken for drawn art."""
    h = int(round(height_m * ppm))
    w = max(20, int(h * 0.3))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = PLANNED + (255,)
    head = w * 0.42
    d.ellipse([w / 2 - head / 2, 2, w / 2 + head / 2, 2 + head], outline=col, width=3)
    for y in range(int(head + 6), h - 2, 14):
        d.line([(w * 0.18, y), (w * 0.18, min(h - 2, y + 7))], fill=col, width=3)
        d.line([(w * 0.82, y), (w * 0.82, min(h - 2, y + 7))], fill=col, width=3)
    return np.array(im), float(h), float(h)


def figure_art(cfg, f, pack, sheets):
    if f.get("art") == "planned":
        return planned_art(f["height_m"], float(cfg["px_per_m"]))
    if "source" in f:
        img = load(pack, f["source"])
        art, off_y = img, 0
    else:
        x0, y0, x1, y1 = f["box"]
        art, off_y = cut(sheets[f["sheet"]], f["box"]), y0
    stature = f["sole_y"] - f["crown_y"]
    require(stature > 0, f"{f['label']}: sole must be below crown")
    return art, (f["sole_y"] - off_y), stature


def ruler(d, x, ground, ppm, top_m, fnt):
    d.line([(x, ground), (x, ground - top_m * ppm)], fill=INK, width=2)
    for cm in range(0, int(top_m * 100) + 1, 10):
        y = ground - cm / 100 * ppm
        major = cm % 50 == 0
        d.line([(x, y), (x + (18 if major else 9), y)], fill=INK, width=2 if major else 1)
        if major:
            d.text((x - 8, y), f"{cm / 100:.1f} m", fill=INK, font=fnt, anchor="rm")


def board(cfg: dict, pack: Path, root: Path) -> Image.Image:
    prof = load_profile(root)
    sheets = {k: load(pack, v) for k, v in cfg["sheets"].items()}
    ppm = float(cfg["px_per_m"])
    fl, fs = font(30), font(20)
    figs = []
    for f in cfg["figures"]:
        art, sole_in_art, stature = figure_art(cfg, f, pack, sheets)
        s = f["height_m"] * ppm / stature            # one uniform scale per figure
        figs.append((f, scaled(art, s), sole_in_art * s))
    gap, left = 26, 170
    slot = lambda f, im: max(im.width, 250)      # room for the label and status tags under narrow figures
    W = left + sum(slot(f, im) for f, im, _ in figs) + gap * (len(figs) + 1)
    top_m = 2.1
    ground = int(110 + top_m * ppm)
    H1 = ground + 150
    env = cfg["environment"]
    eppm = float(env["px_per_m"])
    tree_m = max(prof["environment"][it["kind"]]["default"] for it in env["items"] if "kind" in it)
    eground = H1 + 90 + int((tree_m + 0.6) * eppm)
    H = eground + 110
    out = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(out)
    d.text((24, 22), "Character scale board: sole to crown at true scale (metres), shared ground line", fill=INK, font=fl)
    for m in np.arange(0.5, top_m + 0.01, 0.5):
        y = ground - m * ppm
        d.line([(left - 10, y), (W - 20, y)], fill=(222, 210, 190), width=1)
    ruler(d, left - 40, ground, ppm, top_m, fs)
    x = left + gap
    for f, im, sole in figs:
        y = ground - sole
        sw = slot(f, im)
        x += (sw - im.width) / 2
        out.paste(im, (int(x), int(round(y))), im)
        crown = ground - f["height_m"] * ppm
        d.line([(x, crown), (x + im.width, crown)], fill=(170, 60, 50), width=1)
        d.text((x + im.width / 2, ground + 14), f["label"], fill=INK, font=fs, anchor="mt")
        d.text((x + im.width / 2, ground + 40), f"{f['height_m']:.2f} m", fill=(150, 50, 40), font=font(18), anchor="mt")
        d.text((x + im.width / 2, ground + 64), f["detail"], fill=(110, 90, 70), font=font(14), anchor="mt")
        for i, (name, col) in enumerate(status_tags(f)):
            ty = ground + 86 + i * 22
            tw = d.textlength(name, font=font(12)) + 10
            d.rectangle([x + im.width / 2 - tw / 2, ty, x + im.width / 2 + tw / 2, ty + 18], fill=col)
            d.text((x + im.width / 2, ty + 9), name, fill=(255, 255, 255), font=font(12), anchor="mm")
        x += im.width + (sw - im.width) / 2 + gap
    d.line([(left - 20, ground), (W - 20, ground)], fill=INK, width=3)
    # ---------- environment comparison
    d.text((24, H1 + 20), f"Environment comparison at world-scale defaults ({eppm:.0f} px per metre)", fill=INK, font=fl)
    by_label = {f["label"]: (f, im, sole) for f, im, sole in figs}
    x = left + gap
    for it in env["items"]:
        if "figure" in it:
            f, im, sole = by_label[it["figure"]]
            s = eppm / ppm
            im2 = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
            out.paste(im2, (int(x), int(eground - sole * s)), im2)
            w, label = im2.width, it["label"]
        else:
            h_m = prof["environment"][it["kind"]]["default"]
            label = f"{it['label']} {float(it.get('height_m', h_m)):g} m"
            h_m = float(it.get("height_m", h_m))
            if it.get("outline"):
                w = int(float(it.get("width_m", 0.9)) * eppm)
                col = PLANNED
                top = eground - h_m * eppm
                if it.get("roof"):   # a house: walls plus a low roof line inside the overall height
                    wall = top + h_m * eppm * 0.3
                    d.rectangle([x, wall, x + w, eground], outline=col, width=4)
                    d.line([(x - 10, wall), (x + w / 2, top), (x + w + 10, wall)], fill=col, width=4)
                    dw = 0.9 * eppm
                    d.rectangle([x + w * 0.4, eground - 1.9 * eppm, x + w * 0.4 + dw, eground], outline=col, width=2)
                else:
                    d.rectangle([x, top, x + w, eground], outline=col, width=4)
                d.text((x + w / 2, eground - h_m * eppm * 0.55), "planned\n(no art yet)", fill=col, font=font(14), anchor="mm", align="center")
            else:
                art = cut(sheets[it["sheet"]], it["box"], key=it.get("key", True))
                a = art[:, :, 3] > 128
                ys = np.where(a.any(1))[0]
                obj = float(it.get("object_px", ys[-1] - ys[0] + 1))
                base = it["base_y"] - it["box"][1] if "base_y" in it else ys[-1] + 1
                s = h_m * eppm / obj
                im2 = scaled(art, s)
                out.paste(im2, (int(x), int(eground - base * s)), im2)
                w = im2.width
        d.text((x + w / 2, eground + 14), label, fill=INK, font=font(16), anchor="mt")
        x += max(w, d.textlength(label, font=font(16))) + 40
    for m in range(0, int(tree_m) + 1):
        y = eground - m * eppm
        d.line([(left - 40, y), (left - 28, y)], fill=INK, width=2)
        d.text((left - 48, y), f"{m} m", fill=INK, font=font(16), anchor="rm")
    d.line([(left - 20, eground), (x, eground)], fill=INK, width=3)
    d.text((24, H - 40), cfg.get("status", ""), fill=(120, 90, 70), font=font(16))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("config")
    ap.add_argument("--pack", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.config).read_text())
    board(cfg, Path(a.pack), Path(__file__).resolve().parents[1]).save(a.out)
    print(a.out)


if __name__ == "__main__":
    main()
