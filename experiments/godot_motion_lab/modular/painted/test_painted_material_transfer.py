import unittest,tempfile
from pathlib import Path
import numpy as np
from painted_material_transfer import map_material,recolor,transfer

class MaterialTests(unittest.TestCase):
    def setUp(self):
        self.source=np.zeros((32,24,4),np.uint8);self.source[3:29,3:21]=[210,145,85,255];self.source[5:25,8:12,:3]=[120,75,40]
        self.target=np.zeros((40,28,4),np.uint8);self.target[4:35,4:24]=[110,130,150,255];self.target[3,4:24,3]=127
        self.palette={'skin':'#d8a06c','cloth':'#548c91','dark':'#37696d','ink':'#4f3540'}
    def test_dimensions_and_alpha(self):
        mapped=map_material(self.source,self.target,.05,.95)
        self.assertEqual(mapped.shape,self.target.shape)
        for kind in ('garment','arm','leg','torso','foot','hand','sleeve'):
            for design in ('original_pattern','painted_vest'):
                result=recolor(mapped,self.target,kind,self.palette,design)
                np.testing.assert_array_equal(result[:,:,3],self.target[:,:,3]);self.assertEqual(result.dtype,np.uint8)
    def test_deterministic(self):
        m=map_material(self.source,self.target)
        np.testing.assert_array_equal(recolor(m,self.target,'garment',self.palette),recolor(m,self.target,'garment',self.palette))
    def test_reject_empty(self):
        with self.assertRaises(ValueError):map_material(np.zeros_like(self.source),self.target)
    def test_reject_in_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):transfer(tmp,tmp,tmp,tmp)
if __name__=='__main__':unittest.main()
