"""Regression gates for shared pose and actual drawn front coverage."""
import math, unittest
from pathlib import Path
import numpy as np
from family_registry import load
from family_gait import pose,rot
from procedural_tailor import from_record,design_for,Design
from procedural_review import actor
from directional_pose import sample,project,widths_for
from directional_surfaces import front_tube,front_foot,front_garment
from directional_material import SkinMaterial
from directional_art import Appearance,Accessory,accessories_for
RECORDS=list(load(Path(__file__).with_name('hybrid_families.json')).values())
PAL={'skin':'#db9b64','shade':'#9c5939','ink':'#4a2f22','hair':'#593420','cloth':'#638a84','dark':'#345a53','light':'#ead5ad','trim':'#79553b'}
class DirectionalTests(unittest.TestCase):
    def test_original_sagittal_state_preserved(self):
        count=0
        for r in RECORDS:
            f=r.family
            for mode,g in r.gaits.items():
                for i in range(24):
                    t=i/24*g['stride']/g['speed'];p=sample(r,t,mode);orig=pose(r,t,mode)
                    self.assertEqual(p.sagittal(),orig,(f.id,mode,i))
                    for c in p.arms:
                        self.assertAlmostEqual(math.dist(c[0],c[1]),f.upper_arm_m,12)
                        self.assertAlmostEqual(math.dist(c[1],c[2]),f.forearm_m,12)
                    for l in p.legs:
                        self.assertAlmostEqual(math.dist(l.points[0],l.points[1]),f.thigh_m,12)
                        self.assertAlmostEqual(math.dist(l.points[1],l.points[2]),f.shin_m,12)
                        if l.contact:
                            a=l.points[-1];u,v=rot(l.pivot,g['ankle_height'],l.pitch)
                            self.assertAlmostEqual(a[0]+u,l.contact_point[0],12)
                            self.assertAlmostEqual(a[1]+v,0.,12)
                            self.assertAlmostEqual(a[2],l.contact_point[2],12)
                    count+=1
        self.assertEqual(count,528)
    def test_exact_drawn_front_leg_coverage_all_modes(self):
        count=0
        for r in RECORDS:
            b,d=from_record(r),design_for(r)
            for mode,g in r.gaits.items():
                for i in range(24):
                    p=sample(r,i/24*g['stride']/g['speed'],mode);polys=[]
                    for l in p.legs:
                        v,bad=front_tube(l.points,b.leg_radius,'leg');self.assertFalse(bad);polys.extend((v,front_foot(l,g,b)))
                    L,R,H,flags,m=front_garment(r,p,b,d,polys)
                    self.assertFalse(flags,(r.family.id,mode,i,flags));self.assertLessEqual(m['coverage_error_m'],1e-8)
                    np.testing.assert_allclose(H[-1],R[-1]);self.assertTrue(np.isfinite(H).all());count+=1
        self.assertEqual(count,528)
    def test_unsupported_run_fails_closed(self):
        for r in RECORDS:
            if 'run' not in r.gaits:
                with self.assertRaises(ValueError):sample(r,0,'run')
    def test_legacy_side_render_unchanged_with_adapter(self):
        for r in RECORDS:
            p=sample(r,.17);b=from_record(r);d=design_for(r)
            a=actor(r,PAL,b,d,.17,'walk',190,488,covered=True)
            self.assertEqual(a,actor(r,PAL,b,d,.17,'walk',190,488,covered=True,metric=p))
    def test_metric_scale_and_independent_wardrobe(self):
        for r in RECORDS:
            p=sample(r,0);b=from_record(r);polys=[]
            for view in ('front','side_right'):
                a=p.screen((0,0,0),view,(100,488),250);q=p.screen((0,-1,0),view,(100,488),250)
                self.assertAlmostEqual(a[1]-q[1],250)
            for l in p.legs:polys.extend((front_tube(l.points,b.leg_radius,'leg')[0],front_foot(l,r.gaits['walk'],b)))
            L,R,_,_,_=front_garment(r,p,b,Design(ease=.025,flare=.10),polys)
            L2,R2,_,_,_=front_garment(r,p,b,Design(ease=.025,flare=.22),polys)
            self.assertGreater(R2[-1,0]-L2[-1,0],R[-1,0]-L[-1,0]);self.assertEqual(p,sample(r,0));self.assertEqual(p.widths,widths_for(r))
    def test_accessories_composable_skin_shared(self):
        skin=SkinMaterial.from_palette(PAL)
        for r in RECORDS:
            p=sample(r,.21);b=from_record(r);d=design_for(r);app=Appearance(hair='braids',beard='short')
            all_opts=[Accessory('headband','#aa9988'),Accessory('veil','#ddeeff'),Accessory('belt','#334455')]
            for view in ('front','side_right'):
                for options in ([],all_opts[:1],all_opts[1:2],all_opts[2:],all_opts):
                    s,flags=actor(r,PAL,b,d,.21,'walk',190,488,covered=True,metric=p,view=view,appearance=app,accessories=accessories_for(options))
                    self.assertFalse(flags);self.assertIn(skin.base,s);self.assertIn(skin.shadow,s)
                    for a in options:self.assertIn(a.color,s)
                    for a in all_opts:
                        if a not in options:self.assertNotIn(a.color,s)
            self.assertEqual(p,sample(r,.21))
    def test_validators(self):
        with self.assertRaises(ValueError):Accessory('unknown','#123456')
        with self.assertRaises(ValueError):accessories_for([Accessory('belt','#123456'),Accessory('belt','#abcdef')])
        with self.assertRaises(ValueError):SkinMaterial('not color','#123456','#abcdef','#123456')
        self.assertEqual(Accessory('belt','#123456').socket,'waist');self.assertEqual(Accessory('veil','#123456').socket,'head')
    def test_front_fails_closed_without_shared_state(self):
        r=RECORDS[0]
        with self.assertRaises(ValueError):actor(r,PAL,from_record(r),design_for(r),0,'walk',190,488,covered=True,view='front')
if __name__=='__main__':unittest.main()
