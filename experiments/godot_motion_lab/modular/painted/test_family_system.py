import copy,json,math,tempfile,unittest
from pathlib import Path
import numpy as np
from family_registry import load,register,require,asset_paths
from family_gait import pose
from shared_fit import chain
from fillet_joint import fillet_grid
from family_audit import audit
BASE=Path(__file__).parent
DATA=json.loads((BASE/'illustrated_families.json').read_text())
class FamilySystemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.records=load(BASE/'illustrated_families.json');cls.report=audit(BASE)
    def test_registration(self):
        self.assertEqual(len(self.records),6)
        for key,r in self.records.items():
            self.assertEqual(require(self.records,*key),r)
            with self.assertRaises(ValueError):require(self.records,*key,production=True)
        with self.assertRaises(ValueError):require(self.records,'missing','side_right')
    def test_reject_cross_family(self):
        x=copy.deepcopy(DATA[0]);x['art']['hand']['family']='other'
        with self.assertRaises(ValueError):register(x)
        x=copy.deepcopy(DATA[0]);x['wardrobe']['view']='front'
        with self.assertRaises(ValueError):register(x)
        x=copy.deepcopy(DATA[0]);del x['sockets']['ankle']
        with self.assertRaises(ValueError):register(x)
    def test_asset_preflight(self):
        r=next(iter(self.records.values()))
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            with self.assertRaises(ValueError):asset_paths(r,root)
            for part in r.art.values():
                p=root/part['asset'];p.parent.mkdir(parents=True,exist_ok=True);p.write_text('<svg/>')
            self.assertEqual(len(asset_paths(r,root)),7)
            x=copy.deepcopy(DATA[0]);x['art']['head']['asset']='../outside.svg'
            with self.assertRaises(ValueError):asset_paths(register(x),root)
    def test_joint_audit(self):
        for r in self.report['joint'].values():
            self.assertEqual(r['flags'],0);self.assertLess(r['max_cross_section_error_m'],1e-9);self.assertLess(r['max_vertex_step_m'],.022)
    def test_subdegree_continuity(self):
        for r in self.records.values():
            f=r.family;rad=f.arm_radius_m;widths=np.tile([-rad,rad],(127,1))
            for angle in (0,1,25,60,f.max_elbow_deg-.01):
                a=fillet_grid(chain(f,'arm',(0,0),0,angle-1e-4),widths);b=fillet_grid(chain(f,'arm',(0,0),0,angle+1e-4),widths)
                self.assertLess(np.max(np.linalg.norm(a[0]-b[0],axis=1)),.00001)
    def test_reject_impossible_joint(self):
        _,_,bad,_=fillet_grid([[0,0],[0,.05],[.05,.05]],np.tile([-.1,.1],(65,1)));self.assertTrue(bad)
    def test_gait_and_cloth(self):
        for family in self.report['gait'].values():
            for mode,r in family.items():
                for k in ('bone_error_m','contact_error_m','sole_penetration_m'):self.assertLess(r[k],1e-8)
                for k in ('knee_flags','garment_flags','clearance_row_failures'):self.assertEqual(r[k],0)
                self.assertEqual(r['flight']>0,mode=='run')
    def test_motion_mode_not_silent(self):
        r=self.records[DATA[-1]['metric']['id'],'side_right']
        with self.assertRaises(KeyError):pose(r,0,'run')
if __name__=='__main__':unittest.main()
