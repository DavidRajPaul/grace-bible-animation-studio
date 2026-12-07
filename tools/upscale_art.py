"""Optional offline asset preparation: 4x upscale of approved cartoon art with Real-ESRGAN.

The approved art pack is small (characters ~480x700, environments ~700x300). Rendering it at
1080x1920 needs more source pixels than it has. This tool runs the open-source (BSD-3)
Real-ESRGAN x4plus_anime_6B network on CPU and writes *derived* assets next to a manifest
that records the SHA-256 of every source and output file. It never changes the originals.

Upscaled art is still upscaled art: reviews and QC must say so. It is not a substitute for
native-resolution artwork from the illustrator.

Requirements (optional, asset preparation only): torch (CPU build is fine) and the weights
https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth

    python tools/upscale_art.py --weights RealESRGAN_x4plus_anime_6B.pth --src PACK/assets --out PACK/derived_x4
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def _net(weights: Path):
    import torch
    from torch import nn
    import torch.nn.functional as F

    class RDB(nn.Module):
        def __init__(self, nf=64, gc=32):
            super().__init__()
            self.conv1 = nn.Conv2d(nf, gc, 3, 1, 1)
            self.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
            self.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1)
            self.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
            self.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, True)

        def forward(self, x):
            x1 = self.lrelu(self.conv1(x))
            x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
            x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
            x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
            return self.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x

    class RRDB(nn.Module):
        def __init__(self, nf=64):
            super().__init__()
            self.rdb1, self.rdb2, self.rdb3 = RDB(nf), RDB(nf), RDB(nf)

        def forward(self, x):
            return self.rdb3(self.rdb2(self.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):
        def __init__(self, nb=6, nf=64):
            super().__init__()
            self.conv_first = nn.Conv2d(3, nf, 3, 1, 1)
            self.body = nn.Sequential(*[RRDB(nf) for _ in range(nb)])
            self.conv_body = nn.Conv2d(nf, nf, 3, 1, 1)
            self.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1)
            self.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
            self.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1)
            self.conv_last = nn.Conv2d(nf, 3, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, True)

        def forward(self, x):
            f = self.conv_first(x)
            f = f + self.conv_body(self.body(f))
            f = self.lrelu(self.conv_up1(F.interpolate(f, scale_factor=2, mode="nearest")))
            f = self.lrelu(self.conv_up2(F.interpolate(f, scale_factor=2, mode="nearest")))
            return self.conv_last(self.lrelu(self.conv_hr(f)))

    net = RRDBNet()
    state = torch.load(weights, map_location="cpu", weights_only=True)
    net.load_state_dict(state.get("params_ema", state.get("params", state)))
    net.eval()

    def run(rgb: np.ndarray, tile: int = 256, pad: int = 12) -> np.ndarray:
        h, w = rgb.shape[:2]
        out = np.zeros((h * 4, w * 4, 3), np.float32)
        x = torch.from_numpy(rgb.astype(np.float32).transpose(2, 0, 1) / 255.0)[None]
        with torch.no_grad():
            for y0 in range(0, h, tile):
                for x0 in range(0, w, tile):
                    y1, x1 = min(h, y0 + tile), min(w, x0 + tile)
                    a, b = max(0, y0 - pad), max(0, x0 - pad)
                    c, d = min(h, y1 + pad), min(w, x1 + pad)
                    o = net(x[:, :, a:c, b:d])[0].clamp(0, 1).numpy().transpose(1, 2, 0)
                    out[y0 * 4:y1 * 4, x0 * 4:x1 * 4] = o[(y0 - a) * 4:(y1 - a) * 4, (x0 - b) * 4:(x1 - b) * 4]
        return np.uint8(np.round(out * 255))

    return run


def _bleed(rgba: np.ndarray) -> np.ndarray:
    """Extend edge colors into transparent pixels so upscaling does not pull in dark halos."""
    rgb = rgba[:, :, :3].astype(np.float32)
    a = (rgba[:, :, 3] > 0).astype(np.float32)
    acc, wsum = rgb * a[:, :, None], a.copy()
    for _ in range(12):
        acc = cv2.blur(acc, (5, 5)) * (1 - a[:, :, None]) + rgb * a[:, :, None]
        wsum = cv2.blur(wsum, (5, 5)) * (1 - a) + a
    filled = np.where(a[:, :, None] > 0, rgb, acc / np.maximum(wsum[:, :, None], 1e-4))
    return np.uint8(np.clip(filled, 0, 255))


def upscale_alpha(a: np.ndarray, erode: int = 3) -> np.ndarray:
    """Bicubic alpha with a contrast curve, pulled in slightly.

    Background-removed cutouts carry a light matte fringe; a network-upscaled alpha keeps
    it as a visible white halo. A smooth bicubic edge pulled in by ``erode`` px hides it."""
    h, w = a.shape
    u = cv2.resize(a.astype(np.float32) / 255, (w * 4, h * 4), interpolation=cv2.INTER_CUBIC)
    u = np.clip((u - 0.3) / 0.5, 0, 1)
    u = u * u * (3 - 2 * u)
    if erode:
        u = cv2.erode(u, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erode + 1, 2 * erode + 1)))
    return np.uint8(np.round(cv2.GaussianBlur(u, (0, 0), 0.8) * 255))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--weights", type=Path, required=True)
    ap.add_argument("--src", type=Path, required=True, help="private asset pack 'assets' folder")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", nargs="*", help="relative paths to upscale (default: characters/*/full.png, environments, props)")
    args = ap.parse_args(argv)
    run = _net(args.weights)
    files = args.only or sorted(str(p.relative_to(args.src)) for pat in ("characters/*/full.png", "environments/*.png", "props/*.png", "reference_*")
                                for p in args.src.glob(pat))
    manifest = {"tool": "Real-ESRGAN x4plus_anime_6B (BSD-3)", "weights_sha256": sha(args.weights), "files": {}}
    for rel in files:
        src = args.src / rel
        im = Image.open(src)
        rgba = np.array(im.convert("RGBA"))
        up = run(_bleed(rgba) if im.mode == "RGBA" else rgba[:, :, :3])
        if im.mode == "RGBA":
            out = np.dstack([up, upscale_alpha(rgba[:, :, 3])])
        else:
            out = up
        dst = (args.out / rel).with_suffix(".png")
        dst.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(out).save(dst)
        manifest["files"][rel] = {"source_sha256": sha(src), "output": str(dst.relative_to(args.out)), "output_sha256": sha(dst),
                                  "source_size": list(im.size), "output_size": [out.shape[1], out.shape[0]]}
        print(rel, im.size, "->", (out.shape[1], out.shape[0]))
    (args.out / "upscale_manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
