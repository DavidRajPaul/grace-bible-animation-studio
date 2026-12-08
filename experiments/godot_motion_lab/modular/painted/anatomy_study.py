"""Opt-in painted joint ribbons; original rigid sprites remain fallback for invalid poses."""
import math
import numpy as np
import painted_study as legacy
from body_fit import point
from limb_surface import build_texture,bent_grid,render_strip

def prepare(assets):
    return {
        'leg':build_texture(assets['thigh'],assets['shin'],((85,36),(82,281)),((68,52),(61,310)),(.36,.35)),
        'arm':build_texture(assets['sleeve'],assets['forearm'],((111,66),(85,294)),((79,85),(67,302)),(.27,.24)),
    }

def apply(g,t,layers,assets,prepared):
    p=legacy.motion.gait_pose(g,t);q=lambda v:(480+legacy.S*(v[0]-p['root']),legacy.FLOOR+legacy.S*v[1]);issues=[]
    out=list(layers);outassets=dict(assets)
    for i in range(2):
        for kind,slots in (('leg',('thigh','shin')),('arm',('sleeve','forearm'))):
            pts=np.asarray([q(v) for v in p['legs' if kind=='leg' else 'arms'][i]['points']],float)
            if kind=='arm':
                torso=next(l['m'] for l in layers if l['name']=='torso');s=np.array(point(torso,legacy.PROFILE['fit']['shoulder_px']));chest=np.array(q(p['body']['points'][2]));pts+=s-chest
            tex,radii=prepared[kind];left,right,bad=bent_grid(pts,radii)
            if bad:issues.append(f'{kind}{i}_corrective_required');continue
            pix,(x,y)=render_strip(tex,left,right);names={s+str(i) for s in slots};idx=min(j for j,l in enumerate(out) if l['name'] in names);out=[l for l in out if l['name'] not in names];key=kind+str(i)+'_surface';outassets[key]=pix;out.insert(idx,dict(name=key,asset=key,m=[1.,0.,float(x),0.,1.,float(y)],far=i==0))
    return out,outassets,issues
