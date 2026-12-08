import math,unittest
import numpy as np
from adaptive_joint import smooth_grid,grid

class AdaptiveTests(unittest.TestCase):
    def test_width_and_endpoints(self):
        radii=np.tile([-9.,11.],(127,1));a=np.array([0.,0.]);b=np.array([0.,64.])
        for angle in range(-110,111,5):
            r=math.radians(angle);c=b+58*np.array([math.sin(r),math.cos(r)])
            left,right,bad,f=smooth_grid([a,b,c],radii)
            self.assertFalse(bad,angle)
            np.testing.assert_allclose(np.linalg.norm(right-left,axis=1),20,atol=1e-8)
            np.testing.assert_allclose((11*left[0]+9*right[0])/20,a,atol=1e-8)
            np.testing.assert_allclose((11*left[-1]+9*right[-1])/20,c,atol=1e-8)
    def test_reject_invalid(self):
        with self.assertRaises(ValueError):smooth_grid([[0,0],[0,0],[0,1]],np.tile([-2,2],(10,1)))
    def test_extreme_width_rejected(self):
        _,_,bad,_=smooth_grid([[0,0],[0,20],[20,20]],np.tile([-50.,50.],(127,1)))
        self.assertTrue(bad)
if __name__=='__main__':unittest.main()
