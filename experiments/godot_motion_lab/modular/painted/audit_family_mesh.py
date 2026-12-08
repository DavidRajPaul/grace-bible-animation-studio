"""Geometry-only cross-family stress audit; no painted family acceptance."""
import json
from pathlib import Path
import numpy as np
from shared_fit import Family,chain
from adaptive_joint import smooth_grid,adaptive_grid

def audit():
    families=[Family(**p) for p in json.loads(Path(__file__).with_name('family_fixtures.json').read_text())]
    report={}
    for f in families:
        report[f.id]={}
        for kind,rad,limit in [('arm',f.arm_radius_m,f.max_elbow_deg),('leg',f.leg_radius_m,f.max_knee_deg)]:
            flags=rescued=0
            for i in range(61):
                pts=chain(f,kind,(0,0),-30,limit*i/60);radii=np.tile([-rad,rad],(127,1))
                _,_,bad,_=smooth_grid(pts,radii)
                if bad:
                    flags+=1;_,_,failed,_=adaptive_grid(pts,radii);rescued+=int(not failed)
            report[f.id][kind]={'samples':61,'flags':flags,'broader_radius_candidates':rescued,'unresolved':flags-rescued}
    return report
if __name__=='__main__':print(json.dumps(audit(),indent=2))
