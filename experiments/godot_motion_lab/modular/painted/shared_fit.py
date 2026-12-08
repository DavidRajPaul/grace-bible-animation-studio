"""Shared attachment and metric calibration contract; no character-name dispatch."""
import math
from dataclasses import dataclass
from body_fit import AGES, BUILDS, point

def finite(x): return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x)
def positive(x): return finite(x) and x>0

def pair(v):
    if not isinstance(v,(list,tuple)) or len(v)!=2 or not all(map(finite,v)):
        raise ValueError('invalid socket')
    return tuple(v)

@dataclass(frozen=True)
class Family:
    id: str
    age: str
    build: str
    height_m: float
    upper_arm_m: float
    forearm_m: float
    thigh_m: float
    shin_m: float
    shoulder_width_m: float
    arm_radius_m: float
    leg_radius_m: float
    max_elbow_deg: float
    max_knee_deg: float
    def __post_init__(self):
        if not self.id or self.age not in AGES or self.build not in BUILDS: raise ValueError('invalid family')
        for k in ('height_m','upper_arm_m','forearm_m','thigh_m','shin_m','shoulder_width_m','arm_radius_m','leg_radius_m'):
            if not positive(getattr(self,k)): raise ValueError(k)
        if self.thigh_m+self.shin_m>=self.height_m or self.upper_arm_m+self.forearm_m>=self.height_m: raise ValueError('invalid body proportions')
        if not all(positive(a) and a<180 for a in (self.max_elbow_deg,self.max_knee_deg)): raise ValueError('joint bounds')

def chain(family,kind,root,angle,bend):
    """Retarget an authored angle pose with fixed metric lengths, not scaled adult pixels."""
    if kind not in ('arm','leg') or not all(map(finite,(angle,bend))): raise ValueError('invalid pose')
    L,M,limit=(family.upper_arm_m,family.forearm_m,family.max_elbow_deg) if kind=='arm' else (family.thigh_m,family.shin_m,family.max_knee_deg)
    if abs(bend)>limit: raise ValueError('pose exceeds calibrated limit')
    a=pair(root)
    def step(p,length,theta):
        r=math.radians(theta);return p[0]+length*math.sin(r),p[1]+length*math.cos(r)
    b=step(a,L,angle);return a,b,step(b,M,angle+bend)

def align_socket(m,old,new):
    """Keep the authored world attachment fixed while changing its local pivot."""
    if len(m)!=6 or not all(map(finite,m)): raise ValueError('invalid affine')
    a,b=point(m,pair(old)),point(m,pair(new));out=list(m);out[2]+=a[0]-b[0];out[5]+=a[1]-b[1];return out

def translate_chain(layers,names,parent,old,new):
    if len(parent)!=6 or not all(map(finite,parent)): raise ValueError('invalid parent affine')
    old,new=point(parent,pair(old)),point(parent,pair(new));dx,dy=new[0]-old[0],new[1]-old[1]
    out=[];found=set()
    for layer in layers:
        l=dict(layer,m=list(layer['m']))
        if l['name'] in names:
            if l['name'] in found: raise ValueError('duplicate attachment')
            found.add(l['name']);l['m'][2]+=dx;l['m'][5]+=dy
        out.append(l)
    if found!=set(names):raise ValueError('missing chain layers')
    return out

def fade_attachment(asset,start,end):
    """Fade only authored concealed cuff rows; preserve all distal pixels."""
    import numpy as np
    a=np.asarray(asset)
    if a.ndim!=3 or a.shape[2]!=4 or not all(map(finite,(start,end))) or not 0<=start<end<a.shape[0]:raise ValueError('invalid concealed overlap')
    y=np.arange(a.shape[0])[:,None,None];return a*np.clip((y-start)/(end-start),0,1).astype(a.dtype)
