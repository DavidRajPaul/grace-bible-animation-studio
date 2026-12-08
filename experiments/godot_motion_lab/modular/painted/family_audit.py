"""Metric fixture and illustrated-family QA, not visual approval."""
import json,math
from pathlib import Path
import numpy as np
from shared_fit import Family,chain
from family_registry import load
from family_gait import pose
from family_cloth import cloth_pose
from continuous_garment import capsule_slice
from fillet_joint import fillet_grid
from family_gait import rot

def audit(base=Path(__file__).parent):
    report={'joint':{},'gait':{}}
    for data in json.loads((base/'family_fixtures.json').read_text()):
        f=Family(**data);flags=0;max_step=0;max_width_error=0;count=0
        for kind,rad,limit in [('arm',f.arm_radius_m,f.max_elbow_deg),('leg',f.leg_radius_m,f.max_knee_deg)]:
            prev=None
            for i in range(-60,61):
                pts=chain(f,kind,(0,0),-30,limit*i/60);radii=np.tile([-rad,rad],(127,1));l,r,bad,_=fillet_grid(pts,radii);flags+=bad;count+=1
                max_width_error=max(max_width_error,float(np.max(abs(np.linalg.norm(r-l,axis=1)-2*rad))))
                both=np.r_[l,r]
                if prev is not None:max_step=max(max_step,float(np.max(np.linalg.norm(both-prev,axis=1))))
                prev=both
        report['joint'][f.id]=dict(samples=count,flags=flags,max_cross_section_error_m=max_width_error,max_vertex_step_m=max_step)
    for r in load(base/'illustrated_families.json').values():
        f=r.family;report['gait'][f.id]={}
        for mode,g in r.gaits.items():
            err=slip=penetration=0;flight=limits=flags=clearance=0
            for i in range(120):
                t=i/120*g['stride']/g['speed'];p=pose(r,t,mode);flight+=p['flight'];left,right,e,rows,segs=cloth_pose(r,p,mode);flags+=bool(e)
                for y,l,rr in rows:
                    for a,b,rad in segs:
                        hit=capsule_slice(a,b,rad+r.wardrobe['geometry']['clearance'],y)
                        if hit and (l>hit[0]+1e-8 or rr<hit[1]-1e-8):clearance+=1
                for leg in p['legs']:
                    a,k,b=leg['points'];err=max(err,abs(math.dist(a,k)-f.thigh_m),abs(math.dist(k,b)-f.shin_m));limits+=leg['limit_exceeded']
                    for x in (-g['foot_heel'],g['foot_toe']):penetration=max(penetration,b[1]+rot(x,g['ankle_height'],leg['pitch'])[1])
                    if leg['contact']:
                        dx,dy=rot(leg['pivot'],g['ankle_height'],leg['pitch']);slip=max(slip,math.dist((b[0]+dx,b[1]+dy),(leg['anchor']+leg['pivot'],0)))
                for a,b,c in p['arms']:err=max(err,abs(math.dist(a,b)-f.upper_arm_m),abs(math.dist(b,c)-f.forearm_m))
            report['gait'][f.id][mode]=dict(samples=120,bone_error_m=err,contact_error_m=slip,sole_penetration_m=penetration,flight=flight,knee_flags=limits,garment_flags=flags,clearance_row_failures=clearance)
    return report
if __name__=='__main__':print(json.dumps(audit(),indent=2))
