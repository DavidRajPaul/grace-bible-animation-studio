"""Tests for calibrated torso placement; no private artwork required."""
import unittest
from types import SimpleNamespace
import numpy as np
from PIL import Image,ImageDraw
from painted_torso_atlas import local_point,isolate,recolor,shape_torso

class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.c=dict(cell=[0,0,100,100],neck=[55,10],belt=[50,70],
                    belt_width=50,shoulder=[30,30],cut=90,
                    sample=[40,45],armhole_fill=[30,30,8,12])
        self.r=SimpleNamespace(sockets={'neck':[0,-.4]},wardrobe={'geometry':{'waist_half':.18}})
    def test_anchors(self):
        np.testing.assert_allclose(local_point(self.c,self.r,self.c['neck']),[0,-.4])
        np.testing.assert_allclose(local_point(self.c,self.r,self.c['belt']),[0,0])
        self.assertAlmostEqual(local_point(self.c,self.r,[75,70])[0],.18)
    def test_isolation(self):
        im=Image.new('RGB',(100,100),'white')
        ImageDraw.Draw(im).rounded_rectangle((20,5,80,95),radius=7,fill='#935d3b')
        a,box=isolate(im,self.c);v=np.asarray(a)
        self.assertEqual(box,(0,0,100,90))
        self.assertEqual(v[0,0,3],0)
        self.assertEqual(v[40,40,3],255)
        self.assertEqual(v[-1,40,3],0)
    def test_recolor_alpha(self):
        a=Image.new('RGBA',(12,12),(100,70,30,255));a.putpixel((0,0),(0,0,0,0))
        np.testing.assert_array_equal(np.asarray(a)[:,:,3],np.asarray(recolor(a,(40,90,100)))[:,:,3])
    def test_fill_preserves_alpha(self):
        a=Image.new('RGBA',(100,90),(60,50,40,255));b=Image.new('RGBA',(20,20),(180,130,80,255))
        out=shape_torso(a,self.c,b)
        np.testing.assert_array_equal(np.asarray(out)[:,:,3],np.asarray(a)[:,:,3])
        self.assertNotEqual(out.getpixel((30,30)),a.getpixel((30,30)))
if __name__=='__main__':unittest.main()
