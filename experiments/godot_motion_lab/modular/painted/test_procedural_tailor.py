import unittest, math, json
from dataclasses import replace
from pathlib import Path
from procedural_tailor import Body,Design,draft,from_record,fitted_record,upper,design_for
from family_registry import load
from family_gait import pose
from family_cloth import cloth_pose
BASE=Path(__file__).parent
class TailorTests(unittest.TestCase):
    def setUp(self):self.records=list(load(BASE/'hybrid_families.json').values())
    def test_body_is_independent_of_clothing(self):
        import copy
        for r in self.records:
            w=copy.deepcopy(r.wardrobe);w['geometry']['waist_half']*=1.5;w['geometry']['hem_half']*=1.5
            self.assertEqual(from_record(r),from_record(replace(r,wardrobe=w)))
    def test_25_drafts(self):
        drafts=[]
        for i in range(25):
            r=self.records[i%6];b=from_record(r);f=.84+.015*i;b=replace(b,chest=b.chest*f,waist=b.waist*f,hip=b.hip*f);d=Design(.02+.001*i,.1+.005*i,.4+.01*i);p=draft(b,d,r.wardrobe['geometry']['length']);self.assertEqual(p['front'],p['back']);self.assertTrue(all(x>0 for x in p['seams'].values()));drafts.append(json.dumps(p,sort_keys=True))
        self.assertEqual(len(set(drafts)),25)
    def test_ease_and_flare(self):
        for r in self.records:
            b=from_record(r);a=fitted_record(r,b,Design(.02,.15));c=fitted_record(r,b,Design(.05,.25));self.assertGreater(c.wardrobe['geometry']['waist_half'],a.wardrobe['geometry']['waist_half']);self.assertGreater(c.wardrobe['geometry']['hem_half'],a.wardrobe['geometry']['hem_half']);self.assertEqual(r.wardrobe['geometry']['length'],c.wardrobe['geometry']['length'])
    def test_invalid(self):
        b=from_record(self.records[0]);self.assertRaises(ValueError,replace,b,hand_width=b.hand_length);self.assertRaises(ValueError,Design,-.01);self.assertRaises(ValueError,draft,b,Design(),0)
    def test_gait_fit(self):
        for r in self.records:
            b=from_record(r);rr=fitted_record(r,b,design_for(r))
            for mode in r.gaits:
                for i in range(24):self.assertFalse(cloth_pose(rr,pose(rr,i/24,mode),mode)[2],(r.family.id,mode,i))
if __name__=='__main__':unittest.main()
