import unittest,math,json
from pathlib import Path
from shoulder_fit import correct_layers,load_calibration
from body_fit import point

class SocketTests(unittest.TestCase):
    def setUp(self):
        self.p=json.loads(Path(__file__).with_name('body_fit.json').read_text());self.c=load_calibration()
    def test_chain_translation(self):
        for angle in (-.3,0,.3):
            c,s=math.cos(angle),math.sin(angle);torso=[.43*c,-.49*s,300,.43*s,.49*c,220]
            ls=[dict(name='torso',asset='torso',m=torso)]+[dict(name=f'{part}{i}',asset=part,m=[.2,0,10*j,0,.2,15*j]) for j,(i,part) in enumerate((i,p) for i in range(2) for p in ('sleeve','forearm','hand'))]
            out=correct_layers(ls,self.p,self.c);d=[a-b for a,b in zip(point(torso,self.c['corrected_socket_px']),point(torso,self.c['baseline_socket_px']))]
            self.assertEqual(out[0],ls[0])
            for a,b in zip(out[1:],ls[1:]):
                self.assertEqual(a['m'][:2],b['m'][:2]);self.assertEqual(a['m'][3:5],b['m'][3:5]);self.assertAlmostEqual(a['m'][2]-b['m'][2],d[0]);self.assertAlmostEqual(a['m'][5]-b['m'][5],d[1])
            self.assertEqual(ls[1]['m'][2],0)
    def test_reject_wrong_family(self):
        self.p['asset_family']='child';self.assertRaises(ValueError,correct_layers,[],self.p,self.c)
    def test_reject_stale_socket(self):
        self.p['fit']['shoulder_px']=[1,2];self.assertRaises(ValueError,correct_layers,[],self.p,self.c)
    def test_wrist_alignment(self):
        from wrist_fit import correct_layers,calibration,prepare
        import numpy as np
        cfg=calibration()
        for name,f in cfg['hands'].items():
            ls=[dict(name='hand1',asset=name,m=[.17,-.08,20,.08,.17,30])];out=correct_layers(ls,self.p,cfg)
            np.testing.assert_allclose(point(ls[0]['m'],f['old']),point(out[0]['m'],f['new']))
        assets={k:np.ones((80,4,4),np.float32) for k in cfg['hands']};out=prepare(assets,cfg)
        for name,f in cfg['hands'].items():
            self.assertEqual(out[name+'_wrist_fit'][f['fade_start'],0,3],0);self.assertEqual(out[name+'_wrist_fit'][f['fade_end'],0,3],1);self.assertEqual(assets[name][0,0,3],1)
if __name__=='__main__':unittest.main()
