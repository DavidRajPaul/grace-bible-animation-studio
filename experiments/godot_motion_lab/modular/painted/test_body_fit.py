import copy,json,math,unittest
from pathlib import Path
from body_fit import validate_profile,point
class BodyFitTests(unittest.TestCase):
 def setUp(self):self.p=json.loads(Path(__file__).with_name('body_fit.json').read_text())
 def test_valid(self):self.assertIs(validate_profile(self.p),self.p)
 def test_wrong_part(self):
  for slot in self.p['compatible_parts']:
   p=copy.deepcopy(self.p);p['compatible_parts'][slot]='child';self.assertRaises(ValueError,validate_profile,p)
 def test_age_build(self):
  for key,val in [('age_family','school_age'),('body_build','fuller'),('body_build','slender')]:
   p=copy.deepcopy(self.p);p[key]=val;self.assertRaises(ValueError,validate_profile,p)
 def test_invalid_dimensions(self):
  for val in [0,-1,float('nan'),float('inf'),True]:
   p=copy.deepcopy(self.p);p['fit']['forearm_width']=val;self.assertRaises(ValueError,validate_profile,p)
 def test_shoulder_below_neck(self):
  p=copy.deepcopy(self.p);p['fit']['shoulder_px']=[80,10];self.assertRaises(ValueError,validate_profile,p)
 def test_hem_nominal(self):
  f=self.p['fit'];self.assertGreater(f['panel_scale'][1]*self.p['wardrobe']['panel_reference_length_px']-9,245*.46)
 def test_affine_socket(self):self.assertEqual(point([2,0,10,0,3,20],(1,2)),(12,26))
if __name__=='__main__':unittest.main()
