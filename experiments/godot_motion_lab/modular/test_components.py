import unittest, math
from components import *
class Tests(unittest.TestCase):
 def test_swap(self):
  a=RECIPES['worker'];x,y=parts(a),parts(dict(a,garment='wrap',face='round',hair='wavy'));self.assertEqual(set(x),set(ORDER));self.assertEqual(set(x),set(y));self.assertEqual(x['near_fore'],y['near_fore'])
  for k in ('torso','hem','near_upper','head','hair'):self.assertNotEqual(x[k]['art'],y[k]['art'])
 def test_invalid(self):
  for r in (dict(RECIPES['worker'],family='child'),dict(RECIPES['worker'],hair='missing'),dict(RECIPES['worker'],extra=1)):
   with self.assertRaises(ValueError):parts(r)
 def test_motion(self):
  for g in motion.GAITS:
   for i in range(90):
    p=frame(motion.gait_pose(g,i/30),(330,465))
    for s in ('far','near'):
     for a,b,l in [('upper','fore',51),('fore','hand',46),('thigh','shin',92),('shin','foot',90)]:self.assertAlmostEqual(math.dist(p[s+'_'+a][:2],p[s+'_'+b][:2]),l,places=4)
    self.assertEqual(p['head'],p['hair'])
if __name__=='__main__':unittest.main()
