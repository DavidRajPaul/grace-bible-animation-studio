import copy
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from studio.painted_catalog import PaintedCatalog, CatalogError, digest

class PaintedCatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.original=Image.new("RGBA",(4,4),(20,40,60,255))
        self.original.save(self.root/"base.png")
        layer=Image.new("RGBA",(4,4))
        layer.putpixel((1,1),(200,30,40,255))
        layer.save(self.root/"top.png")
        self.data={"version":1,"families":{"adult":{"size":[4,4],"view":"front","slots":["body","coat"],"rig_source":digest(self.root/"base.png")},
                                          "child":{"size":[4,4],"view":"front","slots":["coat"]}},
                   "items":{}}
        for name,family,slot,path in (("base","adult","body","base.png"),("coat","adult","coat","top.png"),("small","child","coat","top.png")):
            self.data["items"][name]={"family":family,"slot":slot,"view":"front","path":path,"sha256":digest(self.root/path),"provenance":"synthetic test fixture","geometry":"source_aligned"}
        self.recipe={"id":"new_actor","family":"adult","kind":"palette_only","selection":{"body":"base","coat":"coat"}}

    def tearDown(self): self.tmp.cleanup()

    def test_composition_and_determinism(self):
        lib=PaintedCatalog(self.data,self.root)
        a=lib.assemble("adult",self.recipe["selection"])
        b=lib.assemble("adult",self.recipe["selection"])
        self.assertEqual(a.tobytes(),b.tobytes())
        self.assertEqual(a.getpixel((1,1)),(200,30,40,255))
        self.assertEqual(a.getpixel((0,0)),(20,40,60,255))

    def test_incompatible_family_and_missing_slot(self):
        lib=PaintedCatalog(self.data,self.root)
        for selection in ({"body":"base","coat":"small"},{"body":"base"}):
            with self.assertRaises(CatalogError): lib.assemble("adult",selection)

    def test_changed_art_rejected(self):
        lib=PaintedCatalog(self.data,self.root)
        Image.new("RGBA",(4,4)).save(self.root/"top.png")
        with self.assertRaises(CatalogError): lib.assemble("adult",self.recipe["selection"])

    def test_path_escape_rejected(self):
        self.data["items"]["coat"]["path"]="../top.png"
        with self.assertRaises(CatalogError): PaintedCatalog(self.data,self.root)

    def test_recipe_export_records_provenance(self):
        lib=PaintedCatalog(self.data,self.root)
        out=self.root/"out.png"
        rec=lib.export(self.recipe,out)
        self.assertEqual(rec["output_sha256"],digest(out))
        self.assertEqual(rec["status"],"artwork_only_rig_not_approved")
        self.assertEqual(json.loads(out.with_suffix(".json").read_text()),rec)

    def test_palette_rig_candidate_preserves_calibration(self):
        lib=PaintedCatalog(self.data,self.root)
        rig={"id":"adult","source":{"path":"base.png","sha256":digest(self.root/"base.png")},"parts":[],"bones":{"root":{"pivot":[1,2]}}}
        out=self.root/"candidate.json"
        lib.build_palette_rig(self.recipe,rig,self.root,out)
        candidate=json.loads(out.read_text())
        self.assertEqual(candidate["id"],rig["id"])
        self.assertEqual(candidate["bones"],rig["bones"])
        self.assertEqual(candidate["variant"]["status"],"review_required")
        self.assertEqual(candidate["source"]["sha256"],digest(self.root/candidate["source"]["path"]))
        with self.assertRaises(CatalogError): lib.build_palette_rig(self.recipe,rig,self.root,out)

    def test_palette_rig_rejects_wrong_source_and_silhouette(self):
        rig={"id":"adult","source":{"path":"base.png","sha256":"0"*64},"parts":[]}
        lib=PaintedCatalog(self.data,self.root)
        with self.assertRaises(CatalogError): lib.build_palette_rig(self.recipe,rig,self.root,self.root/"bad.json")
        # Remove part of the original alpha: a different silhouette must not reuse pivots.
        Image.new("RGBA",(4,4)).save(self.root/"top.png")
        self.data["items"]["base"]["path"]="top.png"
        self.data["items"]["base"]["sha256"]=digest(self.root/"top.png")
        self.data["items"]["coat"]["sha256"]=digest(self.root/"top.png")
        rig["source"]["sha256"]=digest(self.root/"base.png")
        lib=PaintedCatalog(self.data,self.root)
        with self.assertRaises(CatalogError): lib.build_palette_rig(self.recipe,rig,self.root,self.root/"bad.json")

    def test_resource_resolution_and_tampering(self):
        self.data["resources"]={"river":{"kind":"environment","path":"base.png","sha256":digest(self.root/"base.png"),"provenance":"synthetic test fixture"}}
        lib=PaintedCatalog(self.data,self.root)
        self.assertEqual(lib.resource("river"),self.root/"base.png")
        Image.new("RGBA",(4,4)).save(self.root/"base.png")
        with self.assertRaises(CatalogError): lib.resource("river")

    def test_script_cast_request_defaults_and_overrides(self):
        self.data["families"]["adult"]["defaults"]={"body":"base","coat":"coat"}
        lib=PaintedCatalog(self.data,self.root)
        a=lib.make_recipe("adult","new_actor",{"coat":"coat"})
        self.assertEqual(a["selection"],self.recipe["selection"])
        self.assertEqual(a,lib.make_recipe("adult","new_actor"))
        with self.assertRaises(CatalogError): lib.make_recipe("adult","new_actor",{"coat":"small"})
        with self.assertRaises(CatalogError): lib.make_recipe("adult","new_actor",{"hat":"coat"})
