import json,math,unittest
from pathlib import Path
import numpy as np
from family_registry import load
from directional_pose import sample
from directional_surfaces import front_tube,front_foot,front_garment
from procedural_tailor import from_record,design_for
from hybrid_wardrobe import fitted,CUTS
from hybrid_texture import tile
from covered_garment import garment

class HybridTests(unittest.TestCase):
    def test_shared_clearance_and_coverage(self):
        root=Path(__file__).parent; cuts=json.loads((root/'hybrid_cuts.json').read_text()); issues=[];count=0;clear=[]
        for r in load(root/'hybrid_families.json').values():
            b=from_record(r);rr,d,cut=fitted(r,design_for(r),cuts[r.family.id]);
            for mode,g in r.gaits.items():
                for i in range(12):
                    t=i/12*g['stride']/g['speed'];p=sample(r,t,mode,arm_clearance=True);old=sample(r,t,mode);self.assertEqual(p.legs,old.legs)
                    for chain,legacy in zip(p.arms,old.arms):
                        for j in (0,1):self.assertAlmostEqual(math.dist(chain[j],chain[j+1]),math.dist(legacy[j],legacy[j+1]),12)
                        self.assertGreaterEqual(abs(chain[-1][2])+1e-12,abs(legacy[-1][2]));front_tube(chain,b.arm_radius,'arm')
                        clear.append(abs(chain[-1][2])-abs(legacy[-1][2]))
                    polys=[]
                    for l in p.legs:polys.extend((front_tube(l.points,b.leg_radius,'leg')[0],front_foot(l,g,b)))
                    _,_,_,flags,m=front_garment(rr,p,b,d,polys,cut);self.assertLessEqual(m['coverage_error_m'],1e-8);issues.extend((r.family.id,mode,'front',x) for x in flags)
                    _,_,_,flags,m=garment(rr,dict(p.sagittal(),mode=mode),b,d);self.assertLessEqual(m['coverage_error_m'],1e-8);issues.extend((r.family.id,mode,'side',x) for x in flags);count+=1
        print('POSES',count,'FLAGS',len(issues),'EXAMPLES',issues[:10],'MEAN WRIST OUTWARD METRES',np.mean(clear))
        self.assertEqual(count,264);self.assertFalse(issues)
    def test_materials_deterministic(self):
        self.assertEqual(tile('#aa8855'),tile('#aa8855'));self.assertNotEqual(tile('#aa8855'),tile('#aa8855','wool'))
    def test_cuts(self):
        self.assertEqual(len(CUTS),6);self.assertEqual(len(set(CUTS.values())),6)
if __name__=='__main__':unittest.main()
