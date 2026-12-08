import math, unittest
from continuous_garment import Garment,capsule_slice,envelope,mesh

class ConnectedTests(unittest.TestCase):
    def test_capsules(self):
        self.assertEqual(capsule_slice((0,0),(0,10),2,5),(-2,2))
        self.assertEqual(capsule_slice((0,0),(10,0),2,0),(-2,12))
        self.assertIsNone(capsule_slice((0,0),(0,10),2,13))
    def test_two_silhouettes(self):
        for g in (Garment(135,48,55,3),Garment(180,48,74,3)):
            for i in range(240):
                t=i*math.tau/240; seg=[]
                for offset in (0,math.pi):
                    a=(0,12); angle=.85*math.sin(t+offset); k=(a[0]+110*math.sin(angle),a[1]+110*math.cos(angle)); b=(k[0]+105*math.sin(angle-.4),k[1]+105*math.cos(angle-.4)); seg.extend(((a,k,15),(k,b,12)))
                rows,issues=envelope(g,(0,0),seg,t)
                self.assertNotIn('waist_clearance_or_slope',issues);self.assertEqual(rows[0],(0,-48,48));self.assertAlmostEqual(rows[-1][0],g.length)
                v,uv,tri=mesh(rows)
                for a,b,c in tri:
                    p,q,r=v[a],v[b],v[c];self.assertGreater((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]),0)
                for y,l,r in rows:
                    for a,b,rad in seg:
                        hit=capsule_slice(a,b,rad+g.clearance,y)
                        if hit: self.assertLessEqual(l,hit[0]+1e-8);self.assertGreaterEqual(r,hit[1]-1e-8)
    def test_failure_not_hidden(self):
        rows,issues=envelope(Garment(100,10,20,3),(0,0),[((30,0),(30,70),8)])
        self.assertEqual(rows[0],(0,-10,10));self.assertIn('waist_clearance_or_slope',issues)
    def test_width_limit(self):
        rows,issues=envelope(Garment(100,25,25,3,max_width_ratio=1.1),(0,0),[((0,5),(60,80),10)])
        self.assertIn('corrective_art_required_width',issues)
    def test_invalid(self):
        with self.assertRaises(ValueError):Garment(-1,10,10,1)
        with self.assertRaises(ValueError):mesh([(0,0,1),(0,0,1)])
if __name__=='__main__':unittest.main()
