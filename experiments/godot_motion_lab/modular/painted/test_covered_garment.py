import unittest
from pathlib import Path
import numpy as np
from family_registry import load
from family_gait import pose
from procedural_tailor import from_record,design_for
from covered_garment import band_bounds,fit_rows,audit_rows,garment

class CoverageTests(unittest.TestCase):
    def test_band_intersection(self):
        poly=np.array([[0,0],[2,1],[0,2],[-1,1]])
        self.assertEqual(band_bounds(poly,.25,.75),(-.75,1.5))
        self.assertIsNone(band_bounds(poly,3,4))
    def test_between_row_coverage(self):
        poly=np.array([[0,.1],[.7,.49],[0,.9],[-.7,.51]])
        rows,flags=fit_rows([poly],1,.3,.4,.01,0,rows=11)
        self.assertLessEqual(audit_rows(rows,[poly],.01),1e-8)
        self.assertFalse(flags)
    def test_impossible_waist_is_reported(self):
        poly=np.array([[.5,0],[.6,0],[.7,.2],[.5,.2]])
        rows,flags=fit_rows([poly],1,.1,.3,.01,0)
        self.assertIn('waist_corrective_required',flags)
        self.assertGreater(audit_rows(rows,[poly],.01),0)
        np.testing.assert_allclose(rows[0],[0,-.1,.1])
    def test_all_registered_modes(self):
        for r in load(Path(__file__).with_name('hybrid_families.json')).values():
            b,d=from_record(r),design_for(r)
            for mode,g in r.gaits.items():
                for i in range(24):
                    p=pose(r,i/24*g['stride']/g['speed'],mode);p['mode']=mode
                    L,R,H,flags,metrics=garment(r,p,b,d)
                    self.assertFalse(flags,(r.family.id,mode,i,flags))
                    self.assertLessEqual(metrics['coverage_error_m'],1e-8)
                    self.assertGreater(metrics['hem_extension_m'],0)
                    np.testing.assert_allclose(H[-1],R[-1])
                    self.assertTrue(np.isfinite(H).all())
if __name__=='__main__':unittest.main()
