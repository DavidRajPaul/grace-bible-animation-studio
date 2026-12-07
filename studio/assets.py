"""Minimal reusable asset manifest (see documentation/ASSET_LIBRARY.md).

``library/asset_manifest.json`` names, for each approved character, its body and head
family, costume layers (which rig parts and secondary-motion chains they are), facial
features, sockets and hand poses, plus shared cloth/hair materials.

It is deliberately small: compatibility is checked within a family, nothing is randomised,
and a pose or layer that has no approved drawing is reported as missing instead of being
faked. Hand poses can be ``art`` (the drawing as is), ``deform`` (a bone preset that keeps
the drawing readable) or ``missing`` (needs an illustrator's substitution drawing).
"""
from __future__ import annotations

import json
from pathlib import Path

from .secondary import Material, material_from
from .validation import ManifestError, require

HAND_KINDS = ("art", "deform", "missing")


class AssetLibrary:
    def __init__(self, data: dict, root: Path | None = None):
        self.d = data
        self.root = Path(root) if root else None
        require(data.get("version") == 1, "asset manifest: unsupported version")
        self.materials: dict[str, Material] = {n: material_from(n, m) for n, m in data.get("materials", {}).items()}
        fam = data.get("families", {})
        bodies, heads = fam.get("body", {}), fam.get("head", {})
        for h, spec in heads.items():
            require(spec.get("body") in bodies, f"head family {h}: unknown body family {spec.get('body')!r}")
        for cid, c in data.get("characters", {}).items():
            require(c.get("body") in bodies, f"{cid}: unknown body family {c.get('body')!r}")
            require(c.get("head") in heads, f"{cid}: unknown head family {c.get('head')!r}")
            require(heads[c["head"]]["body"] == c["body"], f"{cid}: head family {c['head']} is not compatible with body {c['body']}")
            for lid, layer in c.get("costume", {}).items():
                require(layer.get("family") in (c["body"], c["head"]),
                        f"{cid}: costume layer {lid} belongs to family {layer.get('family')!r}, not to this character's body or head")
                require(layer.get("material") in self.materials, f"{cid}: costume layer {lid} uses unknown material {layer.get('material')!r}")
            for side, poses in c.get("hands", {}).items():
                for pname, p in poses.items():
                    require(p.get("kind") in HAND_KINDS, f"{cid}: hand {side}.{pname} has unknown kind {p.get('kind')!r}")

    @classmethod
    def load(cls, path: Path) -> "AssetLibrary":
        try:
            data = json.loads(Path(path).read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise ManifestError(f"{path}: {e}") from e
        return cls(data, Path(path).parents[1])

    def character(self, cid: str) -> dict:
        c = self.d.get("characters", {}).get(cid)
        require(c is not None, f"asset manifest has no character {cid!r}")
        return c

    def check_rig(self, cid: str, rig_manifest: dict):
        """The rig must provide every part, chain and socket the manifest promises."""
        c = self.character(cid)
        parts = {p["name"] for p in rig_manifest["parts"]}
        chains = {ch["name"]: ch for ch in rig_manifest.get("chains", [])}
        for lid, layer in c.get("costume", {}).items():
            for p in layer.get("parts", []):
                require(p in parts, f"{cid}: costume layer {lid} needs rig part {p!r}")
            for ch in layer.get("chains", []):
                require(ch in chains, f"{cid}: costume layer {lid} needs chain {ch!r}")
                require(chains[ch].get("material") == layer["material"], f"{cid}: chain {ch} must use material {layer['material']}")
        for s in c.get("sockets", []):
            require(s in rig_manifest.get("sockets", {}), f"{cid}: socket {s!r} missing from the rig")
        for side, poses in c.get("hands", {}).items():
            for pname, p in poses.items():
                for chan in p.get("channels", {}):
                    require(chan.split(".")[0] in rig_manifest["bones"], f"{cid}: hand pose {side}.{pname} drives unknown bone {chan}")
                if "swap" in p:
                    sw = rig_manifest.get("swaps", {}).get(p["swap"])
                    require(sw is not None and sw.get("slot") == f"hand.{side}",
                            f"{cid}: hand pose {side}.{pname} needs drawing {p['swap']!r} in slot hand.{side} of the rig")
        for e in c.get("expressions", []):
            sw = rig_manifest.get("swaps", {}).get(e)
            require(sw is not None and sw.get("slot") == "face", f"{cid}: expression {e!r} has no drawn face in the rig")

    def hand_pose(self, cid: str, side: str, name: str) -> dict:
        """Bone channels for a hand pose. A pose without approved art raises (no silent fake)."""
        poses = self.character(cid).get("hands", {}).get(side, {})
        require(name in poses, f"{cid}: no hand pose {side}.{name}")
        p = poses[name]
        require(p["kind"] != "missing", f"{cid}: hand pose {side}.{name} needs a drawn substitution ({p.get('note', 'no art')})")
        return dict(p.get("channels", {}))


def default_library(root: Path) -> AssetLibrary | None:
    p = Path(root) / "library" / "asset_manifest.json"
    return AssetLibrary.load(p) if p.is_file() else None
