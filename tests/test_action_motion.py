import math,unittest
from studio.action_motion import *
class ActionTests(unittest.TestCase):
 def test_bones(self):
  for i in range(100):
   t=i*.04; root=(20,10); goal=(20+60*math.cos(t),10+60*math.sin(t)); a,b,c=solve_two_bone(root,goal,40,35)
   self.assertAlmostEqual(math.dist(a,b),40);self.assertAlmostEqual(math.dist(b,c),35)
 def test_unreachable(self):
  for target in ((0,0),(100,0)):
   with self.assertRaises(ValueError):solve_two_bone((0,0),target,40,35)
 def test_socket(self):
  for i in range(100):
   g=(70,50);a=i*.1;w=grip_wrist(g,(65,29),(108,149),a,.19)
   self.assertLess(math.dist(add(w,rotate((43*.19,120*.19),a)),g),1e-10)
 def test_impact(self):
  s=(20,90);e=(190,120);v=velocity_to_hit(s,e,240,.8);self.assertLess(math.dist(ballistic(s,v,240,.8),e),1e-10)
 def test_curve(self):
  k=[(0,10,20),(1,30,40)];self.assertEqual(curve(k,0),(10,20));self.assertEqual(curve(k,.5),(20,30));self.assertEqual(curve(k,1),(30,40))
if __name__=='__main__':unittest.main()
