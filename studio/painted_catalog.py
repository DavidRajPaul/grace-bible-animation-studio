"""Deterministic, compatibility-checked assembly of painted 2D artwork.

The output is an RGBA character drawing, not a rig. Parts must be authored in
the same canvas, pose, view and family; rig calibration is a separate gate.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path
from PIL import Image

class CatalogError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise CatalogError(message)

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def safe_id(s):
    return isinstance(s, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", s) is not None

def resolve(root, rel):
    require(isinstance(rel, str) and not Path(rel).is_absolute(), "relative asset path required")
    root = Path(root).resolve()
    p = (root / rel).resolve()
    require(p.is_relative_to(root), "asset path escapes catalog")
    return p

class PaintedCatalog:
    """Versioned slot definitions and concrete, hashed image assets."""
    def __init__(self, data, root):
        self.data, self.root = data, Path(root)
        require(isinstance(data, dict) and data.get("version") == 1, "unsupported catalog version")
        self.families = data.get("families", {})
        self.items = data.get("items", {})
        require(isinstance(self.families, dict) and isinstance(self.items, dict), "invalid catalog tables")
        for name, f in self.families.items():
            require(safe_id(name) and isinstance(f, dict), "invalid family")
            size, slots = f.get("size"), f.get("slots")
            require(isinstance(size,list) and len(size)==2 and all(type(v) is int and 0<v<=4096 for v in size), f"{name}: invalid canvas")
            require(isinstance(slots,list) and slots and all(safe_id(v) for v in slots) and len(set(slots))==len(slots), f"{name}: invalid slots")
            require(isinstance(f.get("view"),str) and f["view"], f"{name}: missing view")
            if "defaults" in f:
                require(isinstance(f["defaults"],dict) and set(f["defaults"])==set(slots), f"{name}: defaults must cover every slot")
            if "rig_source" in f:
                require(isinstance(f["rig_source"], str) and re.fullmatch(r"[a-f0-9]{64}", f["rig_source"]), f"{name}: bad source hash")
        self.resources = data.get("resources", {})
        require(isinstance(self.resources, dict), "invalid resource table")
        for name, resource in self.resources.items():
            require(safe_id(name) and isinstance(resource,dict), "invalid resource")
            require(resource.get("kind") in ("environment","prop","texture","effect","audio","pose","motion"), f"{name}: invalid resource kind")
            require(isinstance(resource.get("sha256"),str) and re.fullmatch(r"[a-f0-9]{64}",resource["sha256"]), f"{name}: missing hash")
            require(isinstance(resource.get("provenance"),str) and resource["provenance"], f"{name}: missing provenance")
            resolve(self.root,resource.get("path"))
        for name, item in self.items.items():
            require(safe_id(name) and isinstance(item,dict), "invalid item")
            require(isinstance(item.get("family"), str), f"{name}: invalid family ID")
            f = self.families.get(item["family"])
            require(f is not None and item.get("view")==f["view"] and item.get("slot") in f["slots"], f"{name}: incompatible slot or view")
            require(isinstance(item.get("sha256"),str) and re.fullmatch(r"[a-f0-9]{64}",item["sha256"]), f"{name}: missing hash")
            require(isinstance(item.get("provenance"),str) and item["provenance"], f"{name}: missing provenance")
            resolve(self.root,item.get("path"))

        for family, spec in self.families.items():
            for slot, key in spec.get("defaults", {}).items():
                require(safe_id(key) and key in self.items and self.items[key]["family"]==family and self.items[key]["slot"]==slot,
                        f"{family}.{slot}: invalid default item")

    @classmethod
    def load(cls,path):
        path=Path(path)
        return cls(json.loads(path.read_text()),path.parent)

    def resource(self, name):
        require(safe_id(name) and name in self.resources, "unknown resource")
        entry = self.resources[name]
        path = resolve(self.root,entry["path"])
        require(path.is_file() and digest(path)==entry["sha256"],f"{name}: missing or changed resource")
        return path

    def choices(self,family):
        require(family in self.families,"unknown family")
        return {slot: sorted(k for k,v in self.items.items() if v["family"]==family and v["slot"]==slot)
                for slot in self.families[family]["slots"]}

    def make_recipe(self, family, actor_id, overrides=None):
        """Resolve a structured cast request without random choices or implicit cross-family mixing."""
        require(safe_id(family) and family in self.families and safe_id(actor_id), "invalid family or actor ID")
        f = self.families[family]
        overrides = {} if overrides is None else overrides
        require(isinstance(overrides,dict) and set(overrides)<=set(f["slots"]), "unknown slot override")
        selection = {**f.get("defaults",{}), **overrides}
        require(set(selection)==set(f["slots"]), "missing slot: provide explicit art or a family default")
        for slot,key in selection.items():
            require(safe_id(key) and key in self.items and self.items[key]["family"]==family and self.items[key]["slot"]==slot,
                    f"{slot}: incompatible item")
        return {"id":actor_id,"family":family,"selection":selection}

    def assemble(self,family,selection):
        require(family in self.families,"unknown family")
        f=self.families[family]
        require(isinstance(selection,dict) and set(selection)==set(f["slots"]),"select exactly one item per required slot")
        out=Image.new("RGBA",tuple(f["size"]))
        for slot in f["slots"]:
            key=selection[slot]
            require(safe_id(key), f"{slot}: invalid item ID")
            item=self.items.get(key)
            require(item is not None and item["family"]==family and item["slot"]==slot, f"{slot}: incompatible item {key}")
            path=resolve(self.root,item["path"])
            require(path.is_file() and digest(path)==item["sha256"],f"{key}: missing or changed art")
            with Image.open(path) as art:
                require(art.size==out.size,f"{key}: incompatible canvas")
                out.alpha_composite(art.convert("RGBA"))
        return out

    def build_palette_rig(self, recipe, base_rig, pack, rig_out):
        """Derive a same-silhouette rig candidate using an existing calibrated rig.

        This never recalibrates joints or changes an established character ID.
        It is intended for color/material studies only; review before use in a film.
        All original mask files must remain in the private pack.
        """
        require(isinstance(recipe, dict) and safe_id(recipe.get("id")), "recipe needs safe id")
        require(safe_id(recipe.get("family")), "invalid family ID")
        f = self.families.get(recipe.get("family"))
        require(f is not None, "unknown family")
        require(f.get("rig_source") and f.get("rig_source") == base_rig.get("source", {}).get("sha256"),
                "family is not bound to this calibrated source")
        require(recipe.get("kind") == "palette_only", "rig derivation accepts palette-only recipes")
        original = resolve(pack, base_rig["source"]["path"])
        require(original.is_file() and digest(original) == f["rig_source"], "base drawing hash mismatch")
        for slot, key in recipe["selection"].items():
            item = self.items.get(key, {})
            require(item.get("geometry") == "source_aligned", f"{slot}: not verified source-aligned")
        art = self.assemble(recipe["family"], recipe["selection"])
        with Image.open(original) as im:
            require(art.size == im.size and art.getchannel("A").tobytes() == im.convert("RGBA").getchannel("A").tobytes(),
                    "candidate silhouette changed; new rig calibration required")
        for part in base_rig.get("parts", []):
            if "mask" in part:
                mask = resolve(pack, part["mask"]["path"])
                require(mask.is_file() and digest(mask) == part["mask"]["sha256"], "missing or changed calibrated mask")
        rel = f"generated/{recipe['id']}/full.png"
        image_path = resolve(pack, rel)
        require(not image_path.exists() and not Path(rig_out).exists(), "candidate exists; choose a new output")
        record = self.export(recipe, image_path)
        rig = copy.deepcopy(base_rig)
        rig["source"] = {"path": rel, "sha256": record["output_sha256"]}
        rig["variant"] = {"recipe": recipe["id"], "base_source": f["rig_source"], "status": "review_required"}
        rig_out = Path(rig_out)
        rig_out.parent.mkdir(parents=True, exist_ok=True)
        rig_out.write_text(json.dumps(rig, indent=2, sort_keys=True)+"\n")
        return record

    def export(self,recipe,out):
        require(isinstance(recipe,dict) and safe_id(recipe.get("id")),"recipe needs safe id")
        image=self.assemble(recipe["family"],recipe["selection"])
        out=Path(out)
        out.parent.mkdir(parents=True,exist_ok=True)
        image.save(out)
        record={"id":recipe["id"],"family":recipe["family"],"selection":recipe["selection"],
                "source_hashes":{k:self.items[v]["sha256"] for k,v in recipe["selection"].items()},
                "output_sha256":digest(out),"status":"artwork_only_rig_not_approved"}
        out.with_suffix(".json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
        return record

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog",type=Path)
    p.add_argument("--recipe",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--choices")
    p.add_argument("--resource")
    p.add_argument("--request",type=Path,help="structured cast request: family, id, overrides")
    p.add_argument("--base-rig",type=Path)
    p.add_argument("--pack",type=Path)
    p.add_argument("--rig-out",type=Path)
    a=p.parse_args()
    lib=PaintedCatalog.load(a.catalog)
    if a.resource:
        print(lib.resource(a.resource))
    elif a.request:
        req=json.loads(a.request.read_text())
        recipe=lib.make_recipe(req["family"],req["id"],req.get("overrides"))
        if a.out:
            print(json.dumps(lib.export(recipe,a.out),indent=2))
        else:
            print(json.dumps(recipe,indent=2))
    elif a.choices:
        print(json.dumps(lib.choices(a.choices),indent=2))
    elif a.base_rig or a.pack or a.rig_out:
        if not all((a.recipe,a.base_rig,a.pack,a.rig_out)): p.error("rig candidate requires --recipe --base-rig --pack --rig-out")
        print(json.dumps(lib.build_palette_rig(json.loads(a.recipe.read_text()), json.loads(a.base_rig.read_text()), a.pack, a.rig_out), indent=2))
    else:
        if not a.recipe or not a.out: p.error("--recipe and --out required")
        print(json.dumps(lib.export(json.loads(a.recipe.read_text()),a.out),indent=2))
if __name__=="__main__":
    main()
