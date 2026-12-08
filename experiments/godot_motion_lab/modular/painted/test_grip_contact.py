import unittest,math
from grip_contact import Prop,Transform
class TestContact(unittest.TestCase):
 def test_carry_transfer_release(self):
  p=Prop(Transform(10,20), (0,5));p.attach('a',Transform(10,25));p.follow('a',Transform(100,80,math.pi/2));self.assertAlmostEqual(p.contact()[0],100);self.assertAlmostEqual(p.contact()[1],80)
  p.transfer('a','b',Transform(100,80));self.assertEqual(p.owner,'b');held=p.release('b');self.assertEqual(held,p.pose);self.assertIsNone(p.owner)
 def test_reject_remote(self):
  p=Prop(Transform(0,0),(0,0));self.assertRaises(ValueError,p.attach,'a',Transform(20,0));p.attach('a',Transform(0,0));self.assertRaises(ValueError,p.transfer,'a','b',Transform(20,0));self.assertEqual(p.owner,'a')
 def test_not_owner(self):
  p=Prop(Transform(0,0),(0,0));self.assertRaises(ValueError,p.follow,'a',Transform(0,0));self.assertRaises(ValueError,p.release,'a')
if __name__=='__main__':unittest.main()
