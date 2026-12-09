import unittest
import numpy as np
from PIL import Image
from studio.painted_material import bake_textile

class TestTextile(unittest.TestCase):
    def setUp(self):
        self.art=Image.new('RGBA',(60,40),(170,125,75,255))
        self.tex=Image.fromarray(np.random.default_rng(42).integers(0,255,(32,32),dtype=np.uint8))
        self.mask=Image.new('L',(60,40),0);self.mask.paste(255,(10,10,50,30))
    def test_alpha_and_mask(self):
        a=np.array(self.art); b=np.array(bake_textile(self.art,self.tex,self.mask))
        self.assertTrue(np.array_equal(a[...,3],b[...,3])); self.assertTrue(np.array_equal(a[np.array(self.mask)==0],b[np.array(self.mask)==0])); self.assertTrue(np.any(a!=b))
    def test_zero(self):
        self.assertEqual(self.art.tobytes(),bake_textile(self.art,self.tex,self.mask,strength=0).tobytes())
    def test_deterministic(self):
        self.assertEqual(bake_textile(self.art,self.tex,self.mask).tobytes(),bake_textile(self.art,self.tex,self.mask).tobytes())
    def test_invalid(self):
        with self.assertRaises(ValueError):bake_textile(self.art,self.tex,Image.new('L',(1,1)))
    def test_flat_texture(self):
        self.assertEqual(self.art.tobytes(),bake_textile(self.art,Image.new('L',(20,20),200),self.mask).tobytes())


class RigTextileTests(unittest.TestCase):
    def test_opt_in_mesh_and_warm_cache_hash(self):
        import tempfile, copy
        from pathlib import Path
        from studio.raster_rig import RasterCharacter
        from studio.validation import ManifestError
        from tests.test_raster import make_pack, render, sha
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack, manifest = make_pack(root)
            tex = pack / "fabric.png"
            mask = pack / "cloth.png"
            Image.fromarray(np.random.default_rng(7).integers(0,255,(32,32),dtype=np.uint8)).save(tex)
            m = Image.new("L",(120,220)); m.paste(255,(40,95,75,190)); m.save(mask)
            fitted = copy.deepcopy(manifest)
            fitted["textiles"] = [{"layer":"body","texture":{"path":"fabric.png","sha256":sha(tex)},
                                   "mask":{"path":"cloth.png","sha256":sha(mask)},"tile_px":32,"strength":.2}]
            cache = root / "cache"
            original = render(RasterCharacter(manifest,pack,cache_dir=cache))
            first = render(RasterCharacter(fitted,pack,cache_dir=cache))
            second = render(RasterCharacter(fitted,pack,cache_dir=cache))
            self.assertGreater(float(np.abs(original-first).max()), .005)
            np.testing.assert_array_equal(first,second)
            np.testing.assert_array_equal(original[:85],first[:85])
            Image.new("L",(32,32),50).save(tex)
            with self.assertRaises(ManifestError):
                RasterCharacter(fitted,pack,cache_dir=cache)

if __name__ == "__main__":
    unittest.main()
