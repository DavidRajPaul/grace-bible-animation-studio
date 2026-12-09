"""Bake a neutral textile into a painted RGBA component in its local coordinates.

The result is meant to be passed to a rig unchanged: no per-frame bounding-box
texture fit, no modification of alpha or unmasked pixels, no private artwork here.
"""
import numpy as np
from PIL import Image


def bake_textile(art, textile, mask, *, strength=.12, tile_px=160, offset=(0, 0)):
    if not 0 <= strength <= .3 or tile_px < 8:
        raise ValueError('invalid textile strength or tile size')
    rgba = np.array(art.convert('RGBA'), dtype=np.uint8)
    w, h = art.size
    if mask.size != (w, h):
        raise ValueError('mask must use component-local coordinates')
    tex = np.asarray(textile.convert('L').resize((tile_px, tile_px), Image.Resampling.LANCZOS), dtype=np.float32)
    tex -= tex.mean()
    tex /= max(1., float(np.percentile(np.abs(tex), 95)))
    tex = np.clip(tex, -1., 1.)
    y, x = np.indices((h, w))
    grain = tex[(y+offset[1]) % tile_px, (x+offset[0]) % tile_px]
    weight = np.asarray(mask.convert('L'), dtype=np.float32)/255
    weight *= rgba[..., 3]/255
    rgb = rgba[..., :3].astype(np.float32)
    # Preserve dark ink lines and near-white painted highlights.
    luma = rgb @ np.array([.2126, .7152, .0722], dtype=np.float32)
    weight *= np.clip((luma-38)/60, 0, 1)*np.clip((255-luma)/35, 0, 1)
    factor = 1+strength*grain*weight
    rgba[..., :3] = np.clip(np.rint(rgb*factor[..., None]), 0, 255).astype(np.uint8)
    return Image.fromarray(rgba, 'RGBA')
