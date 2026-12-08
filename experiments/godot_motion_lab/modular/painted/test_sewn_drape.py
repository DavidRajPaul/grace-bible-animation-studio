import unittest
from collections import Counter
from pathlib import Path
import numpy as np
from sewn_drape import Pattern,Sewn,simulate,from_body,proxies
from family_registry import load
from procedural_tailor import from_record,design_for
from family_gait import pose

class SewnTests(unittest.TestCase):
    def test_welded_topology(self):
        s=Sewn(Pattern(.25,.36,.48,.15,rows=6,half_cols=8));m=s.mapping
        np.testing.assert_array_equal(m[0,:,0],m[1,:,-1]);np.testing.assert_array_equal(m[0,:,-1],m[1,:,0]);edges=Counter(tuple(sorted((a,b))) for tri in s.faces for a,b in zip(tri,np.roll(tri,-1)))
        self.assertEqual(sum(v==1 for v in edges.values()),2*s.n);self.assertLessEqual(max(edges.values()),2)
    def test_family_fit_and_seams(self):
        for r in load(Path(__file__).with_name('hybrid_families.json')).values():
            p=from_body(from_record(r),design_for(r),r.wardrobe['geometry']['length']);s=Sewn(p);panel=s.panel.reshape(p.rows,p.half_cols+1,2)
            np.testing.assert_allclose(np.linalg.norm(np.diff(panel[:,0],axis=0),axis=1),np.linalg.norm(np.diff(panel[:,-1],axis=0),axis=1));self.assertAlmostEqual(panel[-1,-1,0]-panel[-1,0,0],p.width(1))
    def test_fixed_waist_determinism(self):
        p=Pattern(.25,.36,.48,.15,rows=6,half_cols=8);a,b=Sewn(p),Sewn(p)
        for s in (a,b):
            for _ in range(12):s.step(s.waist,iterations=6)
            np.testing.assert_array_equal(s.x[:s.n],s.waist);self.assertTrue(s.metrics()['finite'])
        np.testing.assert_array_equal(a.x,b.x)
    def test_invalid(self):
        with self.assertRaises(ValueError):Pattern(.25,.36,-1,.15)
    def test_collision_sample(self):
        s=Sewn(Pattern(.25,.36,.48,.15,rows=6,half_cols=8));seg=[((0,.1,.04),(0,.4,.04),.14)]
        for _ in range(4):s.step(s.waist,seg,iterations=5)
        self.assertLess(s.metrics(seg)['max_sampled_penetration_m'],1e-8)
if __name__=='__main__':unittest.main()
