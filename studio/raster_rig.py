"""Articulated rigs for approved painted (raster) character art.

A rig manifest describes, in the original art's pixel coordinates:

* ``source``: the complete approved drawing (``full.png``) and its SHA-256;
* ``parts``: layers cut from that drawing by the pack's separation masks or by polygons,
  each with draw order and skinning rules. The body underneath a removed part is
  reconstructed (``fill`` polygons are inpainted from neighbouring paint and outlined) so
  moving an arm or head never reveals a hole;
* ``bones``: a hierarchy of pivots (FK) driving mesh skinning (see ``meshwarp``);
* ``face``: eyes, pupils, lids, brows and a mouth anchor. Blinks, gaze, brow acting and
  all nine Rhubarb visemes are painted into the head texture *before* it is deformed, so
  the mouth is part of the face and moves with the jaw and beard, never a floating sprite.

Private art stays outside Git. A manifest only records coordinates and hashes. If a
derived (e.g. 4x upscaled) copy of ``full.png`` exists, it is used for resolution and its
provenance is checked against the upscale manifest.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .meshwarp import Mesh, draw_mesh, grid_mesh, segment_weights, skin
from .validation import number, ManifestError, require

# Rhubarb shapes -> mouth parameters (open, wide, round, top teeth, bottom teeth, tongue, press)
VISEMES = {
    "X": (0.00, 0.62, 0.0, 0.0, 0.0, 0.0, 0.0),
    "A": (0.00, 0.55, 0.0, 0.0, 0.0, 0.0, 1.0),
    "B": (0.16, 0.80, 0.0, 1.0, 1.0, 0.0, 0.0),
    "C": (0.38, 0.85, 0.0, 1.0, 0.0, 0.3, 0.0),
    "D": (0.66, 0.92, 0.0, 1.0, 0.0, 0.6, 0.0),
    "E": (0.40, 0.62, 0.45, 0.6, 0.0, 0.3, 0.0),
    "F": (0.20, 0.42, 0.85, 0.0, 0.0, 0.0, 0.0),
    "G": (0.14, 0.74, 0.0, 1.0, 0.0, 0.0, 0.0),
    "H": (0.36, 0.80, 0.0, 0.8, 0.0, 1.0, 0.0),
}
MOUTH_KEYS = ("open", "wide", "round", "teeth_top", "teeth_bot", "tongue", "press")


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pack_path(root: Path, rel, what: str) -> Path:
    """A path named by a manifest must be relative and stay inside its pack folder."""
    require(isinstance(rel, str) and rel and not rel.startswith(("/", "\\")) and "\\" not in rel
            and ".." not in Path(rel).parts, f"{what}: unsafe asset path {rel!r} (must be relative, inside the pack)")
    p = (Path(root) / rel).resolve()
    require(p.is_relative_to(Path(root).resolve()), f"{what}: asset path {rel!r} leaves the pack")
    return p


def derived_copy(derived: Path | None, rel: str, digest: str, shape, what: str):
    """The upscaled copy of a verified drawing, if its provenance checks out: (path, digest, scale) or None.
    A derived copy must be an exact uniform integer scale of the original."""
    if derived is None:
        return None
    up = pack_path(derived, rel, what)
    man = Path(derived) / "upscale_manifest.json"
    if not (up.is_file() and man.is_file()):
        return None
    info = json.loads(man.read_text()).get("files", {}).get(rel)
    if not info or info.get("source_sha256") != digest:
        return None
    d = sha256(up)
    if info.get("output_sha256") != d:
        return None
    with Image.open(up) as im:
        w, h = im.size
    k = w // shape[1]
    require(k >= 1 and (h, w) == (shape[0] * k, shape[1] * k),
            f"{what}: derived copy of {rel} is {w}x{h}, not a uniform integer scale of {shape[1]}x{shape[0]}")
    return up, d, k


def _smooth_alpha(a: np.ndarray, k: int) -> np.ndarray:
    """Upsample a separation mask to texture resolution with a soft, halo-free edge."""
    if k == 1:
        return a.astype(np.float32) / 255
    h, w = a.shape
    u = cv2.resize(a.astype(np.float32) / 255, (w * k, h * k), interpolation=cv2.INTER_CUBIC)
    u = np.clip((u - 0.3) / 0.5, 0, 1)
    return cv2.GaussianBlur(u * u * (3 - 2 * u), (0, 0), 0.6 * k / 4 + 0.3)


def _poly_mask(shape, polys, k: float) -> np.ndarray:
    m = np.zeros(shape, np.uint8)
    for poly in polys:
        cv2.fillPoly(m, [np.round(np.asarray(poly, np.float32) * k * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255


def _aa_fill(shape, pts, S=16) -> np.ndarray:
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [np.round(np.asarray(pts) * S).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255


def _aa_line(shape, pts, thick, closed=False, S=16) -> np.ndarray:
    m = np.zeros(shape, np.uint8)
    cv2.polylines(m, [np.round(np.asarray(pts) * S).astype(np.int32)], closed, 255, max(1, int(thick)), cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255


def _aa_ellipse(shape, c, axes, S=16) -> np.ndarray:
    m = np.zeros(shape, np.uint8)
    cv2.ellipse(m, (int(c[0] * S), int(c[1] * S)), (int(axes[0] * S), int(axes[1] * S)), 0, 0, 360, 255, -1, cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255


def rot(deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s], [s, c]], np.float32)


def affine(lin: np.ndarray, t) -> np.ndarray:
    return np.hstack([lin, np.asarray(t, np.float32).reshape(2, 1)]).astype(np.float32)


def compose(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """a ∘ b for 2x3 affines."""
    return affine(a[:, :2] @ b[:, :2], a[:, :2] @ b[:, 2] + a[:, 2])


def apply(m: np.ndarray, p) -> np.ndarray:
    p = np.asarray(p, np.float32)
    return p @ m[:, :2].T + m[:, 2]


@dataclass
class Bone:
    name: str
    parent: str | None
    pivot: np.ndarray


@dataclass
class Part:
    name: str
    z: float
    origin: np.ndarray        # crop offset in texture px
    levels: list[np.ndarray]  # premultiplied RGBA uint8 pyramid of the crop
    mesh: Mesh
    face: bool = False


@dataclass
class FaceState:
    blink: float = 0.0
    gaze: tuple[float, float] = (0.0, 0.0)
    worry: float = 0.0        # +: inner brow ends up (concern), -: knitted/stern
    raise_: float = 0.0       # both brows up (surprise / interest)
    smile: float = 0.0        # mouth corners: -1 down .. +1 up
    mouth: dict = field(default_factory=lambda: dict(zip(MOUTH_KEYS, VISEMES["X"])))
    art_mouth: bool = False   # show the approved drawing's own mouth (only when silent)
    squint: float = 0.0       # lower lids rise (cheeks pushed up by a smile, or narrowing in thought)
    expression: str | None = None   # drawn face substitution (a rig ``swaps`` entry with slot "face")

    def key(self):
        q = lambda v, s=0.05: round(v / s) * s
        m = tuple(q(self.mouth[k]) for k in MOUTH_KEYS)
        return (q(self.blink, 0.125), q(self.gaze[0], 0.1), q(self.gaze[1], 0.1), q(self.worry, 0.1), q(self.raise_, 0.1),
                q(self.smile, 0.1), m, self.art_mouth, q(self.squint, 0.1), self.expression)

    def quantized(self) -> "FaceState":
        """The state the cache key stands for. Painting from it (not from the first exact state seen)
        keeps every frame independent of render order and worker cache history."""
        b, gx, gy, w, r, sm, m, art, sq, ex = self.key()
        return FaceState(b, (gx, gy), w, r, sm, dict(zip(MOUTH_KEYS, m)), art, sq, ex)


def mouth_for(viseme: str, prev: str | None = None, u: float = 1.0) -> dict:
    """Mouth parameters for a viseme, eased in from the previous one over the cue's first frames."""
    cur = VISEMES.get(viseme, VISEMES["X"])
    if prev is None or u >= 1:
        return dict(zip(MOUTH_KEYS, cur))
    p = VISEMES.get(prev, VISEMES["X"])
    e = u * u * (3 - 2 * u)
    return dict(zip(MOUTH_KEYS, [a + (b - a) * e for a, b in zip(p, cur)]))


class RasterCharacter:
    """Mesh-skinned painted character built from a rig manifest and a private asset pack."""

    def __init__(self, manifest: dict, pack: Path, derived: Path | None = None, cache_dir: Path | None = None):
        self.m = manifest
        self.id = manifest["id"]
        self.pack = Path(pack)
        src = pack_path(self.pack, manifest["source"]["path"], self.id)
        require(src.is_file(), f"{self.id}: approved art {manifest['source']['path']} missing from the asset pack (no placeholder substitution)")
        digest = sha256(src)
        require(digest == manifest["source"]["sha256"], f"{self.id}: {src.name} does not match the approved art hash; refusing to rig a different drawing")
        base = np.array(Image.open(src).convert("RGBA"))
        self._derived = derived
        tex, k = base, 1
        texture_digest = digest
        dc = derived_copy(derived, manifest["source"]["path"], digest, base.shape, self.id)
        if dc is not None:
            tex, texture_digest, k = np.array(Image.open(dc[0]).convert("RGBA")), dc[1], dc[2]
        df = manifest.get("defringe", False)
        require(isinstance(df, bool) or (isinstance(df, dict) and set(df) <= {"protect", "note"}),
                f"{self.id}: defringe must be true, false or {{\"protect\": [polygons]}}")
        if df:
            # Opt-in for drawings known to be cut off paper: white matte and paper caught between strands read as
            # white outlines round ears, hair and face on darker plates; peel them before any layer is cut.
            # "protect" polygons (art px) mark intentional white details that must never be touched.
            from .cutout import defringe
            prot = df.get("protect", []) if isinstance(df, dict) else []
            pm = lambda shape, kk: _poly_mask(shape, prot, kk) > 0.5 if prot else None
            base, _ = defringe(base, 1, protect=pm(base.shape[:2], 1))
            tex, self.defringe_stats = defringe(tex, k, protect=pm(tex.shape[:2], k))
        gs = manifest.get("ground_shadow")
        if gs is not None:
            # Opt-in: drawings cut from a sheet can carry the sheet's soft ground shadow under the feet. Scenes draw their
            # own contact shadows, so pale, desaturated pixels below row ``below`` (art px) are dropped before layers are cut.
            require(isinstance(gs, dict) and number(gs.get("below")), f"{self.id}: ground_shadow needs {{\"below\": row}}")
            def drop(img, kk):
                img = img.copy()
                y0 = int(round(float(gs["below"]) * kk))
                reg = img[y0:, :, :3].astype(int)
                pale = (reg.min(2) > int(gs.get("min", 150))) & ((reg.max(2) - reg.min(2)) < int(gs.get("chroma", 60)))
                img[y0:, :, 3][pale] = 0
                return img
            base, tex = drop(base, 1), drop(tex, k)
        self.k = k
        self.size = np.array([base.shape[1], base.shape[0]], np.float32)
        self.bones: dict[str, Bone] = {}
        for name, b in manifest["bones"].items():
            require(b.get("parent") is None or b["parent"] in manifest["bones"], f"{self.id}: bone {name} has unknown parent")
            self.bones[name] = Bone(name, b.get("parent"), np.asarray(b["pivot"], np.float32))
        self.order = self._topo()
        self.foot = np.asarray(manifest["foot"], np.float32)
        self.height_px = float(manifest["height_px"])
        self.sockets = {n: (s["bone"], np.asarray(s["at"], np.float32), float(s.get("angle", 0))) for n, s in manifest.get("sockets", {}).items()}
        self._check_parts()
        # Every drawing the layers depend on (masks, garment overlays, substitutions) is verified *before* the cache
        # is consulted, and the exact textures selected (original or derived copy) are part of the cache key, so a
        # warm cache can never stand in for missing, changed or differently upscaled art.
        self._sources: dict[str, tuple] = {}
        deps = [self._dependency(d, w) for d, w in self._dependency_list()]
        key = hashlib.sha256((json.dumps(manifest, sort_keys=True) + digest + texture_digest + str(k) + "v18"
                              + "".join(deps)).encode()).hexdigest()[:16]
        cache = Path(cache_dir) / f"{self.id}-{key}.npz" if cache_dir else None
        layers = None
        if cache is not None and cache.is_file():
            try:
                z = np.load(cache)
                layers = {n: z[n] for n in z.files}
            except (OSError, ValueError):
                layers = None
        if layers is None:
            layers = self._separate(base, tex)
            layers.update(self._substitutions(layers, derived))
            if cache is not None:
                cache.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(cache, **layers)
        self.swaps = manifest.get("swaps", {})
        feats = manifest.get("features", [])
        require(isinstance(feats, list) and len(set(feats)) == len(feats), f"{self.id}: features must be a list of distinct swaps")
        fparts = [self.swaps[n]["part"] for n in feats if n in self.swaps]
        dup = sorted({x for x in fparts if fparts.count(x) > 1})
        require(not dup, f"{self.id}: several features target part(s) {dup}; each is fitted to the base drawing alone, "
                         f"so they would overwrite one another. Combine them into one feature drawing instead.")
        for n in feats:
            # identity features (another eye or nose drawing of the same family) are baked into the layer for good:
            # blinks, gaze and brows are then painted from the new drawing, and the scene cannot switch them mid-shot
            require(n in self.swaps and self.swaps[n]["slot"] == "feature", f"{self.id}: feature {n} must be a swap with slot 'feature'")
            layers[self.swaps[n]["part"]] = layers[f"{self.swaps[n]['part']}@{n}"]
        self.parts: list[Part] = []
        self.variants: dict[str, dict[str, list[np.ndarray]]] = {}   # part -> swap name -> texture pyramid
        for spec in manifest["parts"]:
            rgba = layers[spec["name"]]
            names = [n for n, sw in self.swaps.items() if sw["part"] == spec["name"] and sw["slot"] != "feature"]
            union = None
            for n in names:   # the mesh must cover the base drawing and every substitution drawn on it
                a_ = layers[f"{spec['name']}@{n}"][:, :, 3]
                union = a_ if union is None else np.maximum(union, a_)
            part = self._build_part(spec, rgba, union)
            self.parts.append(part)
            if names:
                y0, x0 = int(part.origin[1]), int(part.origin[0])
                h, w = part.levels[0].shape[:2]
                self.variants[spec["name"]] = {}
                for n in names:
                    lv = [self._premul(layers[f"{spec['name']}@{n}"][y0:y0 + h, x0:x0 + w])]
                    for _ in range(3):
                        lv.append(cv2.pyrDown(lv[-1]))
                    self.variants[spec["name"]][n] = lv
        self.parts.sort(key=lambda p: p.z)
        self.face_spec = manifest.get("face")
        self._face_cache: OrderedDict = OrderedDict()
        self._head_base = None
        self._faces: dict = {}
        if self.face_spec:
            self._prepare_face(layers)
            fpart = next(p for p in self.parts if p.face)
            for n, sw in self.swaps.items():
                if sw.get("slot") == "face":
                    require(sw["part"] == fpart.name, f"{self.id}: face swap {n} must target the face part")
                    spec = dict(self.face_spec)
                    spec.update(sw.get("face", {}))
                    self._prepare_face({fpart.name: layers[f"{fpart.name}@{n}"]}, spec, n)
            self._face = self._faces[None]

    def _check_parts(self):
        names = [p_["name"] for p_ in self.m["parts"]]
        dup = sorted({n for n in names if names.count(n) > 1})
        require(not dup, f"{self.id}: duplicate part names {dup}")
        for n, sw in self.m.get("swaps", {}).items():
            require(isinstance(sw, dict) and sw.get("part") in names, f"{self.id}: swap {n} targets unknown part {sw.get('part') if isinstance(sw, dict) else sw!r}")
            require(sw.get("slot") in ("face", "feature") or str(sw.get("slot", "")).startswith("hand."),
                    f"{self.id}: swap {n} has unknown slot {sw.get('slot')!r}")

    def _dependency_list(self):
        for spec in self.m["parts"]:
            if "mask" in spec:
                yield spec["mask"], f"separation mask of {spec['name']}"
            if "overlay" in spec:
                yield spec["overlay"]["source"], f"overlay {spec['name']}"
        for n, sw in self.m.get("swaps", {}).items():
            yield sw["source"], f"swap {n}"

    def _dependency(self, src: dict, what: str) -> str:
        """Verify one source drawing (present, unchanged) and pick its texture; returns a digest for the cache key."""
        require(isinstance(src, dict) and isinstance(src.get("sha256"), str), f"{self.id}: {what} needs a source path and sha256")
        rel = src.get("path")
        if rel in self._sources:
            return self._sources[rel][1]
        sp = pack_path(self.pack, rel, f"{self.id}: {what}")
        require(sp.is_file(), f"{self.id}: {what} art {rel} missing from the asset pack (no placeholder)")
        d = sha256(sp)
        require(d == src["sha256"], f"{self.id}: {what} art {sp.name} changed; refusing a different drawing")
        with Image.open(sp) as im:
            shape = (im.size[1], im.size[0])
        dc = derived_copy(self._derived, rel, d, shape, f"{self.id}: {what}")
        self._sources[rel] = (sp, d, dc)
        return d + (dc[1] + str(dc[2]) if dc else "")

    def slots(self) -> dict[str, list[str]]:
        """Substitution slots (e.g. ``hand.r``, ``face``) and the drawings each one offers."""
        out: dict[str, list[str]] = {}
        for n, sw in self.swaps.items():
            out.setdefault(sw["slot"], []).append(n)
        return out

    # ---------- preparation ----------
    def _topo(self):
        order, seen = [], set()

        def visit(n):
            if n in seen:
                return
            p = self.bones[n].parent
            if p:
                visit(p)
            seen.add(n)
            order.append(n)
        for n in self.bones:
            visit(n)
        return order

    def _separate(self, base: np.ndarray, tex: np.ndarray) -> dict:
        """Cut layers from the full drawing and rebuild what each removed part was hiding."""
        k = self.k
        H, W = tex.shape[:2]
        full_a = tex[:, :, 3].astype(np.float32) / 255
        masks = {}
        for spec in self.m["parts"]:
            if spec["name"] == "body" or "overlay" in spec:
                continue
            if "mask" in spec:
                mp = self._sources[spec["mask"]["path"]][0]   # verified before the cache lookup
                a = np.array(Image.open(mp).convert("RGBA"))[:, :, 3]
                m = _smooth_alpha(a, k)
            else:
                m = _poly_mask((H, W), spec["polygons"], k)
            if "clip" in spec:
                m = m * (1 - _poly_mask((H, W), spec["clip"], k))
            if "add" in spec:
                m = np.maximum(m, _poly_mask((H, W), spec["add"], k) * (full_a > 0.5))
            if "select" in spec:   # keep only light cloth (plus its ink outline) inside the polygon, e.g. tails over dark hair
                sel = spec["select"]
                luma = tex[:, :, :3].astype(np.float32) @ np.float32([0.299, 0.587, 0.114])
                light = (luma >= float(sel.get("min_luma", 150))).astype(np.uint8)
                g = int(2 * float(sel.get("grow", 2)) * k) | 1
                light = cv2.dilate(light, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (g, g))).astype(np.float32)
                for poly in sel.get("always", []):
                    light = np.maximum(light, _poly_mask((H, W), [poly], k))
                m = m * light
            for other in spec.get("subtract", []):   # e.g. a shawl panel tucked under a sleeve layer
                require(other in masks, f"{self.id}: part {spec['name']} subtracts {other}, which must be listed before it")
                m = m * (1 - masks[other])
            masks[spec["name"]] = np.minimum(m, full_a)
            for other in spec.get("cut_from", []):   # this layer is lifted out of an earlier layer (tails out of the head)
                require(other in masks, f"{self.id}: part {spec['name']} cuts from {other}, which must be listed before it")
                masks[other] = masks[other] * (masks[spec["name"]] < 0.5)
        out = {}
        removed = np.zeros((H, W), np.float32)
        for n, m in masks.items():
            removed = np.maximum(removed, m)
        body_spec = next(s for s in self.m["parts"] if s["name"] == "body")
        fill = _poly_mask((H, W), body_spec.get("fill", []), k)
        # Remove a little beyond each part's soft edge so no ghost contour of the part stays on the body.
        cut = cv2.dilate((removed > 0.02).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(3 * k) | 1, int(3 * k) | 1))) > 0
        body_a = np.where(cut, 0.0, full_a).astype(np.float32)
        # Fill polygons rebuild the torso under parts; thin slivers next to the remaining body are filled too.
        near_body = cv2.dilate((body_a > 0.5).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(9 * k) | 1, int(9 * k) | 1))) > 0
        core = cv2.erode(cut.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(9 * k) | 1, int(9 * k) | 1))) > 0
        inside = cv2.erode((full_a > 0.5).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        fill = np.maximum(fill, (cut & near_body & inside & ~core).astype(np.float32))
        # Opt-in per part (body "under_soft_edge"): where that part's polygon edge crosses the drawing (a head cut
        # across the neck), the body continues under the soft edge; otherwise the backdrop shows through as a
        # thin line along the cut. Not applied to limbs: a rebuilt strip there would be exposed when they move.
        for pn in body_spec.get("under_soft_edge", []):
            require(pn in masks, f"{self.id}: body under_soft_edge names unknown part {pn!r}")
            soft = (masks[pn] > 0.02) & (masks[pn] < 0.98)
            soft = cv2.dilate(soft.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            fill = np.maximum(fill, (soft & cut & inside & (removed < 0.98)).astype(np.float32))
        # Opt-in per part ("no_sliver"): a part cut off the bottom of the drawing (feet below a hem) must not get a
        # rebuilt strip of body along the cut: the hem already has its own outline.
        ns = np.zeros((H, W), np.float32)
        for spec in self.m["parts"]:
            if spec.get("no_sliver") and spec["name"] in masks:
                ns = np.maximum(ns, masks[spec["name"]])
        if ns.any():
            fill = fill * (1 - (cv2.dilate((ns > 0.02).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0))
        hole = cut & (fill > 0.5)
        body_a = np.maximum(body_a, fill * cut)
        rgb = tex[:, :, :3].copy()
        # Pixels of 'hide_source' layers (cloth that moves) must not bleed into what is rebuilt under them.
        hidden = np.zeros((H, W), bool)
        for spec in self.m["parts"]:
            if spec.get("hide_source") and spec["name"] in masks:
                hidden |= masks[spec["name"]] > 0.02
        if hole.any():
            known = (body_a > 0.9) & ~hole
            unknown = (hole & ~known) | (hidden & cut & ~known)
            if hidden.any():   # with moving cloth layers, never pull empty-background colour into rebuilt paint
                unknown |= full_a < 0.5
            inpaint_mask = unknown.astype(np.uint8) * 255
            inpaint_mask = cv2.dilate(inpaint_mask, np.ones((3, 3), np.uint8))
            # Inpaint at reduced scale for speed, then upsample the fill only.
            s = max(1, k // 2)
            small = cv2.resize(rgb, (W // s, H // s), interpolation=cv2.INTER_AREA)
            sm = cv2.resize(inpaint_mask, (W // s, H // s), interpolation=cv2.INTER_NEAREST)
            filled = cv2.inpaint(small, sm, 4, cv2.INPAINT_TELEA)
            filled = cv2.resize(filled, (W, H), interpolation=cv2.INTER_CUBIC)
            sel = (inpaint_mask > 0) & (hole | ~hidden)
            rgb[sel] = filled[sel]
            # Painted-under colour for large hidden areas (cloth over a robe): a flat shade with the
            # neighbouring paint's soft variation reads better than a long inpaint smear.
            for fc in body_spec.get("fill_color", []):
                reg = (_poly_mask((H, W), fc["polygons"], k) > 0.5) & hole & (hidden | bool(fc.get("always", False)))
                if reg.any():
                    col = np.asarray(fc["rgb"], np.float32)
                    shade = cv2.GaussianBlur(rgb.astype(np.float32).mean(2), (0, 0), 6 * k)
                    shade = (shade - shade[reg].mean()) * 0.15
                    rgb[reg] = np.clip(col[None, :] + shade[reg][:, None], 0, 255).astype(np.uint8)
            # Ink the new silhouette edge where the reconstructed body meets empty space.
            ink = np.asarray(body_spec.get("ink", [58, 34, 24]), np.uint8)
            edge = cv2.morphologyEx((body_a > 0.5).astype(np.uint8), cv2.MORPH_GRADIENT,
                                    cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2.2 * k) | 1, int(2.2 * k) | 1)))
            new_edge = (edge > 0) & cv2.dilate(hole.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ((full_a < 0.5) | cut)
            rgb[new_edge] = ink
            body_a[new_edge] = 1.0
        out["body"] = np.dstack([rgb, np.uint8(np.round(body_a * 255))])
        lifted = {}   # part -> mask of what later layers lifted out of it
        for spec in self.m["parts"]:
            for other in spec.get("cut_from", []):
                lifted[other] = np.maximum(lifted.get(other, np.zeros((H, W), np.float32)), masks[spec["name"]])
        for spec in self.m["parts"]:
            n = spec["name"]
            if n == "body":
                continue
            if "overlay" in spec:   # garment drawn elsewhere (another drawing of the same family), placed by a point fit
                wc, wa = self._warp_drawing(spec["overlay"], getattr(self, "_derived", None), H, W, f"overlay {n}")
                for other in spec.get("under", []):   # parts that must stay in front of this garment where they overlap
                    wa = wa * (1 - masks.get(other, np.zeros((H, W), np.float32)))
                out[n] = np.dstack([np.clip(wc, 0, 255).astype(np.uint8), np.uint8(np.round(np.clip(wa, 0, 1) * 255))])
                continue
            m = masks[n]
            prgb = tex[:, :, :3]
            if spec.get("fill") and n in lifted:
                # rebuild what a lifted layer was covering (hair under a headband tail) from this part's own paint
                region = (_poly_mask((H, W), spec["fill"], k) > 0.5) & (lifted[n] > 0.02)
                if region.any():
                    src_mask = (region | (lifted[n] > 0.02) | (full_a < 0.5)).astype(np.uint8) * 255
                    s = max(1, k // 2)
                    small = cv2.resize(tex[:, :, :3], (W // s, H // s), interpolation=cv2.INTER_AREA)
                    sm = cv2.resize(src_mask, (W // s, H // s), interpolation=cv2.INTER_NEAREST)
                    filled = cv2.resize(cv2.inpaint(small, sm, 4, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC)
                    prgb = prgb.copy()
                    prgb[region] = filled[region]
                    m = np.where(region, 1.0, m)
            layer = np.dstack([prgb, np.uint8(np.round(m * 255))])
            for pt in spec.get("paint", []):
                # Hidden continuation drawn behind this layer's own paint and never cut from the body: the leg
                # that runs up under a hem, so a lifted foot stays attached to the dress. Colour is sampled
                # from the drawing (``rgb_from`` [x, y] in art px) or given (``rgb``).
                pm = _poly_mask((H, W), [pt["polygon"]], k)
                if "rgb_from" in pt:
                    fx_, fy_ = (int(round(v * k)) for v in pt["rgb_from"])
                    r_ = int(2 * k)
                    col = tex[max(fy_ - r_, 0):fy_ + r_ + 1, max(fx_ - r_, 0):fx_ + r_ + 1, :3].reshape(-1, 3).mean(0)
                else:
                    col = np.asarray(pt["rgb"], np.float32)
                a0 = layer[:, :, 3].astype(np.float32) / 255
                add = pm * (1 - a0)
                layer[:, :, :3] = np.where(add[:, :, None] > 0.001, np.clip(col, 0, 255)[None, None, :], layer[:, :, :3])
                layer[:, :, 3] = np.uint8(np.round(np.clip(a0 + add, 0, 1) * 255))
            out[n] = layer
        return out

    def _warp_drawing(self, sw: dict, derived: Path | None, H: int, W: int, what: str):
        """Load a hashed drawing (approved pack or private concept art), cut ``polygons`` (source px) out of it and
        place it in this rig's texture space with a 2- or 3-point fit (``src_points`` -> ``dst_points``, art px).
        Returns float RGB and alpha at texture resolution."""
        k = self.k
        self._dependency(sw["source"], what)
        sp, _, dc = self._sources[sw["source"]["path"]]   # verified (and its derived copy chosen) before the cache
        src = np.array(Image.open(dc[0] if dc else sp).convert("RGBA"))
        ks = dc[2] if dc else 1
        from .cutout import region_alpha
        alpha = region_alpha(src, [np.asarray(p_, np.float32) * ks for p_ in sw["polygons"]],
                             key=sw.get("key", True), tol=float(sw.get("tol", 26)))
        rgb = src[:, :, :3].astype(np.float32)
        if "rebuild" in sw:   # paint hidden by something else in the source drawing, rebuilt from the garment's own paint
            hole = np.zeros(alpha.shape, np.uint8)
            for p_ in sw["rebuild"]:
                cv2.fillPoly(hole, [np.round(np.asarray(p_, np.float32) * ks).astype(np.int32)], 255)
            s2 = max(1, ks // 2)
            small = cv2.resize(rgb.astype(np.uint8), (rgb.shape[1] // s2, rgb.shape[0] // s2), interpolation=cv2.INTER_AREA)
            hm = cv2.resize(hole, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST)
            filled = cv2.resize(cv2.inpaint(small, hm, 5, cv2.INPAINT_TELEA), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_CUBIC)
            sel = hole > 0
            rgb[sel] = filled[sel]
            alpha = np.maximum(alpha, cv2.GaussianBlur((hole > 0).astype(np.float32), (0, 0), 0.7))
        if "recolor" in sw:   # match a neighbouring drawing's tone: per-channel gain
            rgb = np.clip(rgb * np.asarray(sw["recolor"], np.float32)[None, None, :], 0, 255)
        srcp = np.asarray(sw["src_points"], np.float32) * ks
        dstp = np.asarray(sw["dst_points"], np.float32) * k
        if sw.get("mirror"):
            W_ = src.shape[1]
            rgb, alpha = rgb[:, ::-1].copy(), alpha[:, ::-1].copy()
            srcp = srcp.copy()
            srcp[:, 0] = W_ - 1 - srcp[:, 0]
        sim = sw.get("fit", "points") == "similarity"
        require(sw.get("fit", "points") in ("points", "similarity"), f"{self.id}: {what} fit must be 'points' or 'similarity'")
        require(srcp.ndim == 2 and srcp.shape[1:] == (2,) and dstp.shape == srcp.shape and (2 <= len(srcp) <= 8 if sim else len(srcp) in (2, 3))
                and np.isfinite(srcp).all() and np.isfinite(dstp).all(),
                f"{self.id}: {what} needs " + ("2 to 8" if sim else "2 or 3") + " finite point pairs")
        M = fit_points(srcp, dstp, f"{self.id}: {what}", similarity=sim)
        wa = cv2.warpAffine(alpha, M, (W, H), flags=cv2.INTER_LINEAR)
        wc = cv2.warpAffine(rgb, M, (W, H), flags=cv2.INTER_CUBIC)
        if "dst_polygons" in sw:   # keep only this region of the placed drawing (art px), with a feathered edge
            dm = _poly_mask((H, W), sw["dst_polygons"], k)
            f = float(sw.get("feather", 1.5)) * k
            if f > 0:
                dm = cv2.GaussianBlur(cv2.erode(dm, np.ones((int(f) | 1, int(f) | 1), np.uint8)), (0, 0), f / 2)
            wa = wa * dm
        return wc, wa

    def _substitutions(self, layers: dict, derived: Path | None) -> dict:
        """Drawing substitutions: each ``swaps`` entry is a drawn alternative for part of a layer
        (a pointing hand, a worried face), taken from approved or private art by hash and placed with a
        point fit. The replaced region of the base layer is erased first, so the old drawing never shows
        through. The result is stored as ``<part>@<name>`` and drawn on the same mesh."""
        out = {}
        k = self.k
        for name, sw in self.manifest_swaps().items():
            require(sw.get("part") in layers, f"{self.id}: swap {name} targets unknown part {sw.get('part')!r}")
            require(isinstance(sw.get("slot"), str) and sw["slot"], f"{self.id}: swap {name} needs a slot")
            base = layers[sw["part"]]
            H, W = base.shape[:2]
            wc, wa = self._warp_drawing(sw, derived, H, W, f"swap {name}")
            keep = base[:, :, 3].astype(np.float32) / 255
            if sw.get("slot") == "face":
                # a drawn face stays inside the head's own silhouette, one art px in: the head keeps its outline,
                # and paper or anti-aliased sheet background round the substituted drawing never shows
                inner = cv2.erode((base[:, :, 3] > 250).astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8))
                wa = wa * cv2.GaussianBlur(inner.astype(np.float32), (0, 0), 0.5 * k)
            if "erase" in sw:
                er = cv2.GaussianBlur(_poly_mask((H, W), sw["erase"], k), (0, 0), 0.6 * k)
                keep = keep * (1 - er)
            a_out = wa + keep * (1 - wa)
            c_out = (wc * wa[:, :, None] + base[:, :, :3].astype(np.float32) * (keep * (1 - wa))[:, :, None]) / np.maximum(a_out, 1e-4)[:, :, None]
            out[f"{sw['part']}@{name}"] = np.dstack([np.clip(c_out, 0, 255).astype(np.uint8), np.uint8(np.round(np.clip(a_out, 0, 1) * 255))])
        return out

    def manifest_swaps(self) -> dict:
        return self.m.get("swaps", {})

    def _build_part(self, spec: dict, rgba: np.ndarray, union: np.ndarray | None = None) -> Part:
        k = self.k
        a = rgba[:, :, 3] if union is None else np.maximum(rgba[:, :, 3], union)
        ys, xs = np.nonzero(a > 2)
        require(len(xs) > 0, f"{self.id}: part {spec['name']} is empty")
        pad = 4 * k
        x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
        x1, y1 = min(rgba.shape[1], xs.max() + pad), min(rgba.shape[0], ys.max() + pad)
        crop = rgba[y0:y1, x0:x1]
        step = int(spec.get("mesh_step", 10) * k)
        verts, tris = grid_mesh(a[y0:y1, x0:x1], step)
        origin = np.array([x0, y0], np.float32)
        rest = (verts + origin) / k              # rest positions in art (x1) pixels
        skin_spec = spec["skin"]
        bones = [s["bone"] for s in skin_spec]
        segs = []
        for s in skin_spec:
            a_ = np.asarray(s["from"], np.float32)
            b_ = np.asarray(s.get("to", s["from"]), np.float32)
            segs.append((a_, b_))
        bias = np.ones((len(rest), len(bones)), np.float32)
        for i, s in enumerate(skin_spec):
            if "only" in s:      # bone may only influence vertices inside these polygons
                m = np.zeros(len(rest), bool)
                for poly in s["only"]:
                    m |= np.array([cv2.pointPolygonTest(np.asarray(poly, np.float32), (float(x), float(y)), False) >= 0 for x, y in rest])
                bias[:, i] = np.where(m, 1.0, 1e-4)
            if "pin" in s:       # full weight inside polygons
                m = np.zeros(len(rest), bool)
                for poly in s["pin"]:
                    m |= np.array([cv2.pointPolygonTest(np.asarray(poly, np.float32), (float(x), float(y)), False) >= 0 for x, y in rest])
                bias[m, :] = 1e-4
                bias[m, i] = 1.0
        w = segment_weights(rest, segs, spec.get("falloff", 14), bias)
        # Optional vertical ramps (e.g. jaw below the mouth line).
        for r in spec.get("ramps", []):
            i = bones.index(r["bone"])
            y_a, y_b = r["y"]
            u = np.clip((rest[:, 1] - y_a) / (y_b - y_a), 0, 1)
            u = u * u * (3 - 2 * u) * r.get("max", 1.0)
            if "x" in r:
                xa, xb = r["x"]
                c, hw = (xa + xb) / 2, (xb - xa) / 2
                u *= np.clip(1.5 - np.abs(rest[:, 0] - c) / hw, 0, 1)
            w = w * (1 - u[:, None])
            w[:, i] += u
        mesh = Mesh(verts.astype(np.float32), tris, w.astype(np.float32), bones)
        levels = [self._premul(crop)]
        for _ in range(3):
            levels.append(cv2.pyrDown(levels[-1]))
        return Part(spec["name"], float(spec.get("z", 0)), origin, levels, mesh, face=bool(spec.get("face")))

    @staticmethod
    def _premul(rgba: np.ndarray) -> np.ndarray:
        a = rgba[:, :, 3:4].astype(np.float32) / 255
        return np.dstack([np.round(rgba[:, :, :3] * a), rgba[:, :, 3:4]]).astype(np.uint8)

    # ---------- face ----------
    def _prepare_face(self, layers, f: dict | None = None, variant: str | None = None):
        part = next(p for p in self.parts if p.face)
        k, o = self.k, part.origin
        f = f or self.face_spec
        # straight (un-premultiplied) RGBA crop of the head layer
        x0, y0 = int(o[0]), int(o[1])
        h, w = part.levels[0].shape[:2]
        head = layers[part.name][y0:y0 + h, x0:x0 + w].copy()
        rgb = head[:, :, :3].copy()
        L = lambda p: (np.asarray(p, np.float32) * k - o)        # art px -> crop px
        self._L, self._head_alpha = L, head[:, :, 3]
        lum = rgb.astype(np.float32).mean(2)
        mx = rgb.max(2).astype(np.float32)
        mn = rgb.min(2).astype(np.float32)
        erase = np.zeros((h, w), np.uint8)
        lids_hole = np.zeros((h, w), np.uint8)
        eyes = []
        for e in f["eyes"]:
            c, rx, ry = L(e["center"]), e["r"][0] * k, e["r"][1] * k
            ell = np.zeros((h, w), np.uint8)
            cv2.ellipse(ell, (int(c[0]), int(c[1])), (int(rx), int(ry)), 0, 0, 360, 255, -1)
            white = (mn > 190) & (ell > 0)
            dark = (mx < 80) & (ell > 0)
            ball = cv2.morphologyEx((white | dark).astype(np.uint8) * 255, cv2.MORPH_CLOSE, np.ones((3 * k + 1, 3 * k + 1), np.uint8))
            cnts, _ = cv2.findContours(ball, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            hull = np.zeros((h, w), np.uint8)
            if cnts:
                cv2.drawContours(hull, [cv2.convexHull(max(cnts, key=cv2.contourArea))], -1, 255, -1)
            inner = cv2.erode(hull, np.ones((int(1.2 * k) | 1, int(1.2 * k) | 1), np.uint8))
            # the pupil is the dark paint (and its highlight) inside the drawn pupil ellipse only: the lash line and
            # the eye outline are dark too, and moving them with the pupil left grey ghost arcs in the sclera
            pin = self._inside(L(e["pupil"]), np.asarray(e["pupil_r"], np.float32) * 1.15, k, (h, w)) & (inner > 0)
            dark_p = ((mx < 110) & pin).astype(np.uint8)
            n_, lab_, st_, _ = cv2.connectedComponentsWithStats(dark_p)
            pupil = np.zeros((h, w), bool)
            if n_ > 1:
                core = (lab_ == 1 + np.argmax(st_[1:, 4])).astype(np.uint8)
                cn, _ = cv2.findContours(core, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                ph = np.zeros((h, w), np.uint8)
                cv2.drawContours(ph, [cv2.convexHull(max(cn, key=cv2.contourArea))], -1, 1, -1)
                # the pupil and the catch-light painted inside it; white paint at its rim is sclera, not highlight
                pupil = (core > 0) | ((mn > 200) & (cv2.erode(ph, np.ones((k | 1, k | 1), np.uint8)) > 0))
            core_m = pupil & (mx < 110)
            outline = (mx < 140) & (hull > 0) & ~(cv2.dilate(core_m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
            # the eyeball: sclera and pupil together (where a moved pupil may show), up to the outline
            ball_m = (((mn > 190) & (hull > 0)) | pupil).astype(np.uint8)
            cn2, _ = cv2.findContours(ball_m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            ballh = np.zeros((h, w), np.uint8)
            if cn2:
                cv2.drawContours(ballh, [cv2.convexHull(np.vstack(cn2))], -1, 1, -1)
            opening = (ballh > 0) & (hull > 0)
            pupil_soft = cv2.GaussianBlur(pupil.astype(np.float32), (0, 0), 0.5 * k / 2 + 0.3)
            white_px = (mn > 200) & opening & ~pin
            sclera = np.median(rgb[white_px], axis=0).astype(np.float32) if white_px.sum() > 20 else np.asarray(f.get("sclera", [246, 244, 238]), np.float32)
            # an empty eye: the pupil and its anti-aliased rim (one art px around it) repainted as sclera
            gone = (cv2.dilate(pupil.astype(np.uint8), np.ones((4 * k + 1, 4 * k + 1), np.uint8)) > 0) & opening
            gone_soft = cv2.GaussianBlur(gone.astype(np.float32), (0, 0), 0.3 * k)[:, :, None]
            ys, xs = np.nonzero(hull)
            # lids cover the eye and its outline only (no disc wider than the eye)
            zone = cv2.dilate(hull, np.ones((4 * k + 1, 4 * k + 1), np.uint8))
            lids_hole |= cv2.dilate(hull, np.ones((5 * k + 1, 5 * k + 1), np.uint8))
            eyes.append(dict(hull=hull, inner=inner, outline=cv2.GaussianBlur(outline.astype(np.float32), (0, 0), 0.3 * k)[:, :, None],
                             gaze=float(e.get("gaze", 1.0)), opening=cv2.GaussianBlur(opening.astype(np.float32), (0, 0), 0.3 * k),
                             lidzone=zone, zsoft=np.clip(cv2.GaussianBlur(zone.astype(np.float32) / 255, (0, 0), 0.8 * k) * 2 - 0.0, 0, 1),
                             pupil=pupil_soft, gone=gone_soft, top=ys.min(), bot=ys.max(), left=xs.min(), right=xs.max(),
                             r=(rx, ry), sclera=sclera))
        # eyelid skin: the face with both eyes inpainted away from the skin around them, so a closing lid carries
        # the face's own shading (a flat median tone read as a disc)
        s3 = max(1, k)
        # only skin feeds the lid: hair, brows, outlines and the backdrop near an eye are inpainted over too
        rgbf = rgb.astype(np.int16)
        not_skin = ~((rgbf[:, :, 0] > 150) & (rgbf[:, :, 0] - rgbf[:, :, 2] > 50)) | (head[:, :, 3] < 250)
        lids_hole = np.maximum(lids_hole, not_skin.astype(np.uint8) * 255)
        hole = cv2.dilate(cv2.resize(lids_hole, (w // s3, h // s3), interpolation=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8))
        lidskin = cv2.resize(cv2.inpaint(cv2.resize(rgb, (w // s3, h // s3), interpolation=cv2.INTER_AREA), hole, 6, cv2.INPAINT_TELEA),
                             (w, h), interpolation=cv2.INTER_CUBIC)
        lidskin = cv2.GaussianBlur(lidskin, (0, 0), 0.6 * k).astype(np.float32)
        skin = np.asarray(f["skin"], np.float32)
        brows = []
        for b in f["brows"]:
            x_a, y_a, x_b, y_b = (np.asarray(b["box"], np.float32) * k - np.r_[o, o]).astype(int)
            box = np.zeros((h, w), np.uint8)
            box[max(0, y_a):y_b, max(0, x_a):x_b] = 1
            if "clip" in b:   # a brow drawn into the hairline: only this outline (art px) is the brow
                clip = np.zeros((h, w), np.uint8)
                cv2.fillPoly(clip, [np.round(L(b["clip"])).astype(np.int32)], 1)
                box &= clip
            m = ((mx < b.get("max_lum", 95)) & (box > 0)).astype(np.uint8)
            n, lab, st, _ = cv2.connectedComponentsWithStats(m)
            if n > 1:
                m = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
            soft = cv2.GaussianBlur(cv2.dilate(m, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 0.4 * k)
            er = cv2.dilate(m, np.ones((int(2.5 * k) | 1, int(2.5 * k) | 1), np.uint8))
            if "clip" in b:
                # taper the moving brow into the hairline instead of a square cut; the drawn brow end under that
                # taper is not erased, so at rest the brow is exactly the drawing
                taper = cv2.GaussianBlur(cv2.erode(clip, np.ones((2 * k + 1, 2 * k + 1), np.uint8)).astype(np.float32), (0, 0), 1.2 * k)
                soft *= taper
                er = er & ((taper > 0.6) | (cv2.erode(clip, np.ones((6 * k + 1, 6 * k + 1), np.uint8)) > 0)).astype(np.uint8)
            erase |= er * 255
            brows.append(dict(mask=soft, rgb=rgb.copy(), pivot=L(b["pivot"]), inner=L(b["inner"]), side=b.get("side", 1)))
        mo = f["mouth"]
        mouth_erase = np.zeros((h, w), np.uint8)
        for poly in mo["erase"]:
            cv2.fillPoly(mouth_erase, [np.round(L(poly)).astype(np.int32)], 255)
        base = rgb.copy()
        s = max(1, k // 2)
        sm = cv2.resize(base, (w // s, h // s), interpolation=cv2.INTER_AREA)
        em = cv2.resize(erase, (w // s, h // s), interpolation=cv2.INTER_NEAREST)
        fill = cv2.resize(cv2.inpaint(sm, em, 3, cv2.INPAINT_TELEA), (w, h), interpolation=cv2.INTER_CUBIC)
        base[erase > 0] = fill[erase > 0]
        no_mouth = base.copy()
        mm = cv2.resize(mouth_erase, (w // s, h // s), interpolation=cv2.INTER_NEAREST)
        fill2 = cv2.resize(cv2.inpaint(cv2.resize(no_mouth, (w // s, h // s), interpolation=cv2.INTER_AREA), mm, 5, cv2.INPAINT_TELEA),
                           (w, h), interpolation=cv2.INTER_CUBIC)
        feather = cv2.GaussianBlur(mouth_erase.astype(np.float32) / 255, (0, 0), 1.2 * k)[:, :, None]
        if mo.get("fill") == "beard":
            # bearded faces: rebuild the old mouth (lips and the light chin patch below them) from the beard
            # around it. Inpainting at a coarse scale carries the beard's shading across the hole without
            # smearing the old lips; the hole is grown by one art px so no light rim of the old lips survives.
            grow = cv2.dilate(mouth_erase, np.ones((2 * k + 1, 2 * k + 1), np.uint8))
            s2 = max(1, 2 * k)
            small = cv2.resize(rgb, (w // s2, h // s2), interpolation=cv2.INTER_AREA)
            hole = cv2.dilate(cv2.resize(grow, (w // s2, h // s2), interpolation=cv2.INTER_NEAREST), np.ones((3, 3), np.uint8))
            clear = cv2.resize((head[:, :, 3] < 250).astype(np.uint8), (w // s2, h // s2), interpolation=cv2.INTER_NEAREST)
            hole = np.maximum(hole, cv2.dilate(clear, np.ones((3, 3), np.uint8)) * 255)   # never pull in the backdrop
            fill2 = cv2.resize(cv2.inpaint(small, hole, 4, cv2.INPAINT_NS), (w, h), interpolation=cv2.INTER_CUBIC)
            fill2 = cv2.GaussianBlur(fill2, (0, 0), 0.8 * k)
            mouth_erase = grow
            feather = cv2.GaussianBlur(grow.astype(np.float32) / 255, (0, 0), 0.6 * k)[:, :, None]
        elif "fill" in mo:   # flat beard colour (legacy)
            fill2 = np.broadcast_to(np.asarray(mo["fill"], np.uint8), fill2.shape).copy()
        tex = mo.get("texture")
        if tex:   # re-grain the inpainted beard so it is not a smooth smudge
            rng = np.random.default_rng(7)
            n = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 0.6 * k)
            streak = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), sigmaX=0.4 * k, sigmaY=2.5 * k)
            fill2 = np.clip(fill2.astype(np.float32) + (n * tex * 0.5 + streak * tex)[:, :, None], 0, 255).astype(np.uint8)
        no_mouth = np.round(no_mouth * (1 - feather) + fill2 * feather).astype(np.uint8)
        self._faces[variant] = dict(rgb=rgb, base=base, lidskin=lidskin, no_mouth=no_mouth, eyes=eyes, brows=brows, skin=skin,
                                    ink=np.asarray(f.get("ink", [52, 30, 22]), np.float32), mouth=mo, alpha=head[:, :, 3], part=part.name)
        self._face = self._faces[variant]

    @staticmethod
    def _inside(c, r, k, shape):
        m = np.zeros(shape, np.uint8)
        cv2.ellipse(m, (int(c[0]), int(c[1])), (int(r[0] * k), int(r[1] * k)), 0, 0, 360, 1, -1)
        return m > 0

    def _paint_face(self, st: FaceState) -> np.ndarray:
        require(st.expression in self._faces, f"{self.id}: no drawn expression {st.expression!r}")
        self._face = self._faces[st.expression]
        F, k, L = self._face, self.k, self._L
        img = (F["base"] if st.art_mouth else F["no_mouth"]).astype(np.float32)
        for b in F["brows"]:
            side = b["side"]
            ang = -st.worry * 9 * side            # positive worry lifts the inner end
            dy = -(st.raise_ * 4.5 + st.worry * 1.6) * k
            c = b["inner"] * 0.35 + b["pivot"] * 0.65
            M = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), ang, 1.0)
            M[1, 2] += dy
            hh, ww = img.shape[:2]
            m = cv2.warpAffine(b["mask"], M, (ww, hh), flags=cv2.INTER_LINEAR)[:, :, None]
            col = cv2.warpAffine(b["rgb"], M, (ww, hh), flags=cv2.INTER_LINEAR).astype(np.float32)
            img = img * (1 - m) + col * m
        for e in F["eyes"]:
            hull = e["hull"] > 0
            inner = e["inner"] > 0
            # pupil gaze
            dx, dy = st.gaze[0] * e["r"][0] * 0.32 * e["gaze"], st.gaze[1] * e["r"][1] * 0.22 * e["gaze"]
            if abs(dx) > 0.2 or abs(dy) > 0.2:
                g = e["gone"]
                img = img * (1 - g) + e["sclera"] * g
                M = np.float32([[1, 0, dx], [0, 1, dy]])
                hh, ww = img.shape[:2]
                ps = (cv2.warpAffine(e["pupil"], M, (ww, hh)) * e["opening"])[:, :, None]
                pc = cv2.warpAffine(F["rgb"].astype(np.float32), M, (ww, hh))
                img = img * (1 - ps) + pc * ps
                o_ = e["outline"]                      # the eye's own outline stays on top of the moved pupil
                img = img * (1 - o_) + F["rgb"].astype(np.float32) * o_
            # lower lid (squint): skin rises from below with a soft lid line, pupils stay visible
            if st.squint > 0.05 and st.blink < 0.9:
                top, bot = e["top"], e["bot"]
                rise = bot - (bot - top) * min(0.45, 0.45 * st.squint)
                cx = (e["left"] + e["right"]) / 2
                half = max(1.0, (e["right"] - e["left"]) / 2)
                yy = np.arange(img.shape[0])[:, None]
                xs = np.arange(img.shape[1])[None, :]
                curve = rise + (((xs - cx) / half) ** 2).clip(0, 1) * (bot - top) * 0.10
                lid = ((yy >= curve) & (e["lidzone"] > 0)).astype(np.float32)
                lid = np.minimum(cv2.GaussianBlur(lid, (0, 0), 0.5 * k / 2 + 0.3), e["zsoft"])[:, :, None]
                img = img * (1 - lid) + F["lidskin"] * lid
                pts = [(x, rise + (((x - cx) / half) ** 2) * (bot - top) * 0.10)
                       for x in range(int(e["left"] + 0.15 * half), int(e["right"] - 0.15 * half) + 1, max(1, k))]
                if len(pts) > 1:
                    lay = _aa_line(img.shape[:2], pts, 0.9 * k)[:, :, None] * 0.55
                    img = img * (1 - lay) + F["ink"] * lay
            # eyelid
            if st.blink > 0.02:
                top, bot = e["top"], e["bot"]
                edge = top + (bot - top) * min(1.0, st.blink) * 1.04
                yy = np.arange(img.shape[0])[:, None]
                xs = np.arange(img.shape[1])[None, :]
                cx = (e["left"] + e["right"]) / 2
                half = max(1.0, (e["right"] - e["left"]) / 2)
                curve = edge - (1 - ((xs - cx) / half) ** 2).clip(0, 1) * (bot - top) * 0.12 * (1 - st.blink)
                lid = ((yy <= curve) & (e["lidzone"] > 0)).astype(np.float32)
                lid = np.minimum(cv2.GaussianBlur(lid, (0, 0), 0.5 * k / 2 + 0.3), e["zsoft"])[:, :, None]
                img = img * (1 - lid) + F["lidskin"] * lid
                pts = []
                for x in range(int(e["left"] - 0.6 * k), int(e["right"] + 0.6 * k) + 1, max(1, k)):
                    u = (x - cx) / half
                    yv = edge - max(0.0, 1 - u * u) * (bot - top) * 0.12 * (1 - st.blink) + (max(0.0, 1 - u * u) * (bot - top) * 0.10 if st.blink > 0.9 else 0)
                    pts.append((x, yv))
                if len(pts) > 1:
                    lay = _aa_line(img.shape[:2], pts, (1.6 + 1.4 * min(1.0, st.blink)) * k)[:, :, None]
                    img = img * (1 - lay) + F["ink"] * lay
        if not st.art_mouth:
            img = self._paint_mouth(img, st)
        return np.clip(img, 0, 255).astype(np.uint8)

    def _paint_mouth(self, img: np.ndarray, st: FaceState) -> np.ndarray:
        F, k, L = self._face, self.k, self._L
        mo = F["mouth"]
        c = L(mo["center"])
        Wd = mo["width"] * k
        p = st.mouth
        smile = st.smile
        hw = Wd / 2 * (0.55 + 0.5 * p["wide"]) * (1 - 0.35 * p["round"])
        lift = -smile * Wd * 0.10
        oh = p["open"] * Wd * 0.50
        lc, rc = c + (-hw, lift), c + (hw, lift)

        def bez(a, ctrl, b, n=24):
            t = np.linspace(0, 1, n)[:, None]
            return (1 - t) ** 2 * a + 2 * (1 - t) * t * ctrl + t * t * b

        up_ctrl = c + (0, -oh * 0.22 - smile * Wd * 0.03 - p["round"] * oh * 0.4)
        lo_ctrl = c + (0, oh * 1.6 + p["round"] * oh * 0.4 + smile * Wd * 0.06)
        upper = bez(lc, up_ctrl, rc)
        lower = bez(rc, lo_ctrl, lc)
        h, w = img.shape[:2]
        S = 16

        def mask_of(poly):
            return _aa_fill((h, w), poly)

        lip = np.asarray(mo.get("lip", [214, 120, 104]), np.float32)
        thick = max(1, int(Wd * (0.07 if p["press"] < 0.5 else 0.09)))
        if p["open"] < 0.05:
            # closed mouth: a lip line with a soft lower-lip tint below it
            under = bez(lc + (Wd * 0.08, 0), c + (0, Wd * 0.16 + smile * Wd * 0.03), rc - (Wd * 0.08, 0))
            lay = _aa_line((h, w), under, Wd * 0.10)
            lay = cv2.GaussianBlur(lay, (0, 0), Wd * 0.03)[:, :, None] * 0.55
            img = img * (1 - lay) + lip * lay
            line = bez(lc, c + (0, smile * Wd * 0.12 + (0.02 * Wd if p["press"] > 0.5 else 0)), rc)
            lay = _aa_line((h, w), line, thick)[:, :, None]
            return img * (1 - lay) + F["ink"] * lay
        hole = np.vstack([upper, lower])
        inner = mask_of(hole)
        # lower lip below the opening
        lower_lip = np.vstack([bez(rc, lo_ctrl + (0, Wd * 0.13), lc), lower[::-1]])
        ll = cv2.GaussianBlur(mask_of(lower_lip), (0, 0), Wd * 0.015)[:, :, None] * 0.8
        img = img * (1 - ll) + lip * ll
        mouth_col = np.asarray(mo.get("inside", [92, 30, 34]), np.float32)
        img = img * (1 - inner[:, :, None]) + mouth_col * inner[:, :, None]
        if p["tongue"] > 0.05:
            tc = c + (0, oh * (0.75 if p["tongue"] < 0.9 else 0.45))
            tg = _aa_ellipse((h, w), tc, (hw * 0.62, max(1, oh * 0.38)))
            tg = (tg * inner)[:, :, None] * min(1, p["tongue"] + 0.4)
            img = img * (1 - tg) + np.asarray([196, 88, 92], np.float32) * tg
        teeth = np.asarray([250, 247, 238], np.float32)
        if p["teeth_top"] > 0.05:
            band = np.vstack([upper, (upper + (0, min(oh * 0.42, Wd * 0.11)))[::-1]])
            tb = (mask_of(band) * inner)[:, :, None] * min(1, p["teeth_top"])
            img = img * (1 - tb) + teeth * tb
        if p["teeth_bot"] > 0.05:
            low = lower[::-1]
            band = np.vstack([low, (low - (0, min(oh * 0.35, Wd * 0.08)))[::-1]])
            tb = (mask_of(band) * inner)[:, :, None] * min(1, p["teeth_bot"])
            img = img * (1 - tb) + teeth * tb
        lay = _aa_line((h, w), hole, thick, closed=True)[:, :, None]
        return img * (1 - lay) + F["ink"] * lay

    FACE_PARAMS = ("blink", "worry", "raise_", "smile", "squint")

    def speaking_face(self, st: FaceState) -> FaceState:
        """One mouth at a time. A drawn expression with its own mouth (a laugh, a gasp) is shown while the
        character is silent; when it speaks, the base face is painted instead, with the expression carried by
        the procedural face controls in the swap's ``speech`` entry (joy: smile and squint). The drawn mouth is
        never erased and painted over, so a second mouth or a smudge of the old one cannot appear."""
        sw = self.swaps.get(st.expression or "")
        if not sw or not sw.get("own_mouth") or st.art_mouth:
            return st
        out = FaceState(st.blink, st.gaze, st.worry, st.raise_, st.smile, dict(st.mouth), False, st.squint, None)
        for c, v in sw.get("speech", {}).items():
            require(c in self.FACE_PARAMS, f"{self.id}: swap {st.expression} speech control {c!r} is not one of {self.FACE_PARAMS}")
            setattr(out, c, float(np.clip(getattr(out, c) + float(v), -1.0, 1.0)))
        return out

    def face_levels(self, st: FaceState) -> list[np.ndarray]:
        st = self.speaking_face(st)
        key = st.key()
        hit = self._face_cache.get(key)
        if hit is not None:
            self._face_cache.move_to_end(key)
            return hit
        rgb = self._paint_face(st.quantized())
        lv = [self._premul(np.dstack([rgb, self._faces[st.expression]["alpha"]]))]
        for _ in range(3):
            lv.append(cv2.pyrDown(lv[-1]))
        self._face_cache[key] = lv
        if len(self._face_cache) > 160:
            self._face_cache.popitem(last=False)
        return lv

    # ---------- posing ----------
    def pose(self, ch: dict) -> dict[str, np.ndarray]:
        """Bone matrices mapping rest art px -> posed art px. ``ch``: '<bone>.rot', '.x', '.y', '.sx', '.sy'."""
        G = {}
        for n in self.order:
            b = self.bones[n]
            r = ch.get(f"{n}.rot", 0.0)
            sx, sy = ch.get(f"{n}.sx", 1.0), ch.get(f"{n}.sy", 1.0)
            t = np.array([ch.get(f"{n}.x", 0.0), ch.get(f"{n}.y", 0.0)], np.float32)
            lin = rot(r) @ np.diag([sx, sy]).astype(np.float32)
            local = affine(lin, b.pivot - lin @ b.pivot + t)
            G[n] = compose(G[b.parent], local) if b.parent else local
        return G

    def socket(self, name: str, G: dict, place: np.ndarray) -> tuple[np.ndarray, float]:
        bone, at, ang = self.sockets[name]
        M = compose(place, G[bone])
        p = apply(M, at)
        d = M[:, :2] @ np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))], np.float32)
        return p, math.degrees(math.atan2(d[1], d[0]))

    def placement(self, x: float, y: float, height: float, facing: float = 1.0) -> np.ndarray:
        """Affine art px -> world, putting ``foot`` at (x, y) with the given world height.

        ``facing`` is +1 for the drawing as approved (these drawings face screen right) and -1 for its mirror image, a
        labelled interim until a left-facing drawing exists (a scene must opt in: costume and prop sides flip). Values in
        between squash the figure about its feet (a turn). Mirrored art is never the default."""
        require(-1.0 <= float(facing) <= 1.0 and math.isfinite(float(facing)) and abs(float(facing)) > 1e-3,
                f"{self.id}: facing must be a finite value in [-1, 1] and not zero")
        s = height / self.height_px
        lin = np.diag([s * float(facing), s]).astype(np.float32)
        return affine(lin, np.array([x, y], np.float32) - lin @ self.foot)

    def draw(self, frame: np.ndarray, to_screen: np.ndarray, ch: dict, face: FaceState | None = None, tint=None,
             G: dict | None = None, swaps: dict | None = None, expression: str | None = None):
        """Render into a float32 RGB frame. ``to_screen``: art px -> screen px (placement + camera).

        ``swaps`` maps a substitution slot (``hand.r``) to a drawing name from the rig's ``swaps``."""
        G = G if G is not None else self.pose(ch)
        chosen = {}
        for slot, name in (swaps or {}).items():
            if name is None or name not in self.swaps:
                continue
            require(self.swaps[name]["slot"] == slot, f"{self.id}: drawing {name} does not fit slot {slot}")
            chosen[self.swaps[name]["part"]] = name
        if face is None and expression:
            fp = next((p for p in self.parts if p.face), None)
            if fp is not None:
                chosen[fp.name] = expression
        scale = math.sqrt(abs(np.linalg.det(to_screen[:, :2])))     # screen px per art px
        for part in self.parts:
            mats = {}
            per_tex = scale / self.k                                  # screen px per texture px
            lvl = 0
            while lvl < 3 and per_tex * (2 ** (lvl + 1)) <= 1.25:
                lvl += 1
            if part.face and face is not None and self.face_spec:
                levels = self.face_levels(face)
            elif part.name in chosen:
                levels = self.variants[part.name][chosen[part.name]]
            else:
                levels = part.levels
            sk = 1.0 / self.k
            for b in part.mesh.bones:
                # texture-crop px -> art px -> posed art px -> screen
                to_art = affine(np.eye(2, dtype=np.float32) * sk, part.origin * sk)
                mats[b] = compose(to_screen, compose(G[b], to_art))
            pts = skin(part.mesh, mats)
            src = part.mesh.verts / (2 ** lvl)
            tex = levels[lvl].astype(np.float32) * (1 / 255)
            draw_mesh(frame, tex, src, part.mesh.tris, pts, tint=tint)


def fit_points(srcp: np.ndarray, dstp: np.ndarray, what: str, similarity: bool = False) -> np.ndarray:
    """2-point similarity or 3-point affine fit, or (``similarity``) a least-squares similarity over 2 or more
    points: rotation, uniform scale and shift only, so a drawn face is never sheared or stretched (a sheared
    laugh reads as an elongated mouth). Degenerate point sets and collapsing or exploding fits are refused."""
    for pts in (srcp, dstp):
        if len(pts) == 2:
            require(np.linalg.norm(pts[1] - pts[0]) > 4, f"{what}: fit points coincide")
        else:
            u, v = pts[1] - pts[0], pts[2] - pts[0]
            a = abs(float(u[0] * v[1] - u[1] * v[0])) / 2
            require(a > 8, f"{what}: fit points are collinear (triangle area {a:.1f} px^2)")
    if similarity:
        # Umeyama: closed-form least-squares rotation + uniform scale + translation
        ms, md = srcp.mean(0), dstp.mean(0)
        a, b = srcp - ms, dstp - md
        U, S, Vt = np.linalg.svd(b.T @ a / len(srcp))
        D = np.diag([1.0, np.sign(np.linalg.det(U @ Vt))])
        R = U @ D @ Vt
        c = float(np.trace(np.diag(S) @ D) / max(1e-9, (a ** 2).sum() / len(srcp)))
        M = np.hstack([c * R, (md - c * R @ ms)[:, None]]).astype(np.float64)
    elif len(srcp) == 3:
        M = cv2.getAffineTransform(srcp, dstp)
    else:
        M, _ = cv2.estimateAffinePartial2D(srcp, dstp)
    require(M is not None and np.isfinite(M).all(), f"{what}: point fit failed")
    det = float(np.linalg.det(M[:, :2]))
    require(0.05 < abs(det) < 400, f"{what}: point fit scales area by {det:.3g}; check the fit points")
    return M


EXTENDS_KEYS = {"id", "extends", "note", "variant", "features", "bones", "sockets", "swaps", "face", "replace", "parts", "chains", "retarget"}


def resolve_extends(manifest: dict, path: Path, depth: int = 0) -> dict:
    """A costume or feature variant names its base rig with ``extends`` and lists only what it adds:
    the same drawing, bones and calibration, plus extra ``parts`` (garment overlays), ``bones``,
    ``chains``, ``swaps`` and ``face`` overrides. Base parts can be ``replace``d by name."""
    if "extends" not in manifest:
        return manifest
    require(depth < 3, f"{path}: extends chain too deep")
    unknown = sorted(set(manifest) - EXTENDS_KEYS)
    require(not unknown, f"{path}: unknown fields {unknown} in a variant rig (allowed: {sorted(EXTENDS_KEYS)})")
    require(isinstance(manifest["extends"], str) and "/" not in manifest["extends"] and "\\" not in manifest["extends"],
            f"{path}: extends must name a rig file in the same folder")
    bp = (Path(path).parent / manifest["extends"]).resolve()
    require(bp.parent == Path(path).parent.resolve(), f"{path}: extends must name a rig in the same folder")
    try:
        base = json.loads(bp.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ManifestError(f"{bp}: {e}") from e
    base = resolve_extends(base, bp, depth + 1)
    out = json.loads(json.dumps(base))
    out["id"] = manifest["id"]
    out["base"] = base["id"]
    if "features" in manifest:
        out["features"] = list(out.get("features", [])) + list(manifest["features"])
    for key in ("note", "variant"):
        if key in manifest:
            out[key] = manifest[key]
    out["bones"].update(manifest.get("bones", {}))
    out.setdefault("sockets", {}).update(manifest.get("sockets", {}))
    out.setdefault("swaps", {}).update(manifest.get("swaps", {}))
    if "face" in manifest:
        out["face"] = {**out.get("face", {}), **manifest["face"]}
    base_names = [p["name"] for p in out["parts"]]
    repl = {}
    for p in manifest.get("replace", []):
        require(isinstance(p, dict) and p.get("name") in base_names, f"{path}: replace names unknown part {p.get('name') if isinstance(p, dict) else p!r}")
        require(p["name"] not in repl, f"{path}: part {p['name']} is replaced twice")
        repl[p["name"]] = p
    added = [p["name"] for p in manifest.get("parts", [])]
    clash = sorted({n for n in added if n in base_names or added.count(n) > 1})
    require(not clash, f"{path}: added parts {clash} already exist; use replace to change a base part")
    out["parts"] = [repl.get(p["name"], p) for p in out["parts"]] + list(manifest.get("parts", []))
    out["chains"] = list(out.get("chains", [])) + list(manifest.get("chains", []))
    if "retarget" in manifest:
        out["retarget"] = manifest["retarget"]
    return out


def load_rig(path: Path, pack: Path, derived: Path | None = None, cache_dir: Path | None = None) -> RasterCharacter:
    try:
        manifest = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ManifestError(f"{path}: {e}") from e
    manifest = resolve_extends(manifest, Path(path))
    for key in ("id", "source", "parts", "bones", "foot", "height_px"):
        require(key in manifest, f"{path}: missing {key}")
    require(any(p["name"] == "body" for p in manifest["parts"]), f"{path}: a 'body' part is required")
    for p in manifest["parts"]:
        for s in p["skin"]:
            require(s["bone"] in manifest["bones"], f"{path}: part {p['name']} skins to unknown bone {s['bone']}")
    return RasterCharacter(manifest, pack, derived, cache_dir)
