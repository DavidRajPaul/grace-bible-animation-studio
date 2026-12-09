"""Reusable, explicitly selected illustrated wardrobe cuts. No character-name logic.
Front profiles are authored silhouette stations; coverage remains conservative.
"""
from dataclasses import dataclass, replace
import numpy as np
from covered_garment import band_bounds, audit_rows

@dataclass(frozen=True)
class Cut:
    ease: float
    sleeve: float
    length: float # fraction of existing calibrated length
    profile: tuple # relative to body hip half-width at authored stations
    neckline: str
    detail: str
    textile: str

CUTS={
 'work_tunic':Cut(.018,.40,.92,(.91,1.03,1.06,1.04,1.02),'v','vest','linen'),
 'gathered_dress':Cut(.019,.66,1.0,(.83,1.04,1.13,1.20,1.15),'round','gather','linen'),
 'short_tunic':Cut(.016,.31,.84,(.90,1.03,1.04,1.03,1.03),'split','panel','linen'),
 'pleated_dress':Cut(.017,.29,.94,(.86,1.00,1.14,1.24,1.17),'round','pleat','linen'),
 'wrapped_robe':Cut(.026,.85,1.0,(.99,1.06,1.07,1.05,1.04),'wrap','wrap','wool'),
 'overrobe':Cut(.024,.76,1.0,(.93,1.06,1.11,1.12,1.09),'round','overlap','wool'),
}

def fitted(record, design, name):
    import copy
    cut=CUTS[name]; w=copy.deepcopy(record.wardrobe); w['geometry']['length']*=cut.length
    # side retains validated collision path, with a modest style-specific flare
    d=replace(design,sleeve_fraction=cut.sleeve)
    return replace(record,wardrobe=w),d,cut

def profile_rows(polys,length,hip_half,waist,clearance,phase,cut,rows=41):
    y=np.linspace(0,length,rows); z=y/length
    base=np.interp(z,np.linspace(0,1,len(cut.profile)),np.asarray(cut.profile)*hip_half)
    # Waist joins actual containment rather than a rectangular top panel.
    base=np.maximum(base,waist*np.exp(-z*8)); center=.008*length*np.sin(phase-.7)*z*z
    left=center-base;right=center+base
    for i in range(rows-1):
        for p in polys:
            b=band_bounds(p,y[i]-clearance,y[i+1]+clearance)
            if b:
                left[i:i+2]=np.minimum(left[i:i+2],b[0]-clearance)
                right[i:i+2]=np.maximum(right[i:i+2],b[1]+clearance)
    # Smooth outward, but no artificial monotonic widening to the hem.
    for _ in range(5):
        l=left.copy();r=right.copy();left[1:-1]=np.minimum(l[1:-1],(l[:-2]+2*l[1:-1]+l[2:])/4);right[1:-1]=np.maximum(r[1:-1],(r[:-2]+2*r[1:-1]+r[2:])/4)
    result=np.column_stack((y,left,right)); err=audit_rows(result,polys,clearance)
    return result,err

def rounded_hem(L,R,extra):
    # Outward-only corner rounding, bottom is a smooth shallow curve.
    l,y=L[-1];r=R[-1,0]; a=min(extra,(r-l)*.12)
    return np.array([(l,y+a),(l+a,y+a),((l+r)/2,y+a*1.15),(r-a,y+a),(r,y+a),(r,y)])
