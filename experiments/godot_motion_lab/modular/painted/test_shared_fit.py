import unittest,json,math
from pathlib import Path
import numpy as np
from shared_fit import Family,chain,align_socket,translate_chain,fade_attachment
from body_fit import point
from adaptive_joint import smooth_grid
FAMILIES=[Family(**p) for p in json.loads(Path(__file__).with_name('family_fixtures.json').read_text())]
class SharedTests(unittest.TestCase):
    def test_lengths(self):
        for f in FAMILIES:
            for kind,L,M,limit in [('arm',f.upper_arm_m,f.forearm_m,f.max_elbow_deg),('leg',f.thigh_m,f.shin_m,f.max_knee_deg)]:
                for i in range(61):
                    b=limit*i/60;p=chain(f,kind,(.2,-.4),-30,b)
                    self.assertAlmostEqual(math.dist(p[0],p[1]),L);self.assertAlmostEqual(math.dist(p[1],p[2]),M)
                with self.assertRaises(ValueError):chain(f,kind,(0,0),0,limit+1)
    def test_independent_dimensions(self):
        self.assertEqual(len(set(f.upper_arm_m/f.height_m for f in FAMILIES)),6)
        self.assertEqual(len(set(f.leg_radius_m/f.height_m for f in FAMILIES)),6)
    def test_socket_and_chain(self):
        for f in FAMILIES:
            m=[.3,-.2,10,.2,.3,30];old=(f.height_m*10,15);new=(f.shoulder_width_m*10,20)
            np.testing.assert_allclose(point(m,old),point(align_socket(m,old,new),new))
            layers=[{'name':'a','m':m},{'name':'b','m':m}];o=translate_chain(layers,{'a','b'},m,old,new)
            self.assertEqual(o[0]['m'],o[1]['m']);self.assertEqual(o[0]['m'][:2],m[:2])
            with self.assertRaises(ValueError):translate_chain(layers,{'c'},m,old,new)
    def test_fade(self):
        a=np.ones((80,10,4),np.float32);b=fade_attachment(a,10,25);self.assertEqual(b[10,0,3],0);self.assertEqual(b[25,0,3],1);self.assertEqual(a[0,0,3],1)
        with self.assertRaises(ValueError):fade_attachment(a,25,10)
    def test_bad_family(self):
        from dataclasses import replace
        with self.assertRaises(ValueError):replace(FAMILIES[0],height_m=.1)
        with self.assertRaises(ValueError):replace(FAMILIES[0],arm_radius_m=float('nan'))
if __name__=='__main__':unittest.main()
