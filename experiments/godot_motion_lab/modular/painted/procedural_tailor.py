"""Metric body-driven tailoring prototype; not a physical sewing simulator."""
from dataclasses import dataclass, asdict
import math
@dataclass(frozen=True)
class Body:
    height:float; torso:float; shoulder:float; chest:float; waist:float; hip:float; neck:float; arm_radius:float; leg_radius:float; hand_length:float; hand_width:float; head_height:float
    def __post_init__(self):
        if not all(math.isfinite(v) and v>0 for v in asdict(self).values()):raise ValueError('invalid measurements')
        if not self.neck<self.shoulder<self.height or self.torso+self.head_height>=self.height or self.hand_width>=self.hand_length:raise ValueError('invalid proportions')
@dataclass(frozen=True)
class Design:
    ease:float=.025; flare:float=.15; sleeve_fraction:float=.56
    def __post_init__(self):
        if not all(math.isfinite(v) and v>=0 for v in asdict(self).values()) or not .15<=self.sleeve_fraction<=.9:raise ValueError('invalid design')
def from_record(r):
    f=r.family;h=abs(r.sockets['neck'][1]);s=f.shoulder_width_m
    # Independently authored stylized body-depth presets, never inferred from garment width.
    ratio={'slender':.54,'average':.63,'athletic':.58,'stocky':.79,'fuller':.80}[f.build];w=s*ratio
    return Body(f.height_m,h,s,w*(1.06 if f.age=='school_age' else 1.13),w,w*1.06,s*.30,f.arm_radius_m,f.leg_radius_m,f.forearm_m*.62,f.forearm_m*.32,max(f.height_m*.15,f.height_m-(f.thigh_m+f.shin_m+r.gait['ankle_height'])-h))
def circumference(w,d):
    a,b=w/2,d/2;return math.pi*(3*(a+b)-math.sqrt((3*a+b)*(a+3*b)))
def draft(b,d,length):
    if not math.isfinite(length) or length<=0:raise ValueError('invalid length')
    half=(max(circumference(b.shoulder,b.chest),circumference(b.shoulder*.84,b.waist),circumference(b.shoulder*.95,b.hip))+d.ease)/4
    n=b.neck/2;sh=max(half,b.shoulder/2);a=min(b.torso*.45,2*math.pi*b.arm_radius*.62+d.ease);hem=half+d.flare/2
    panel=[(-n,0),(-sh,0),(-half,a),(-half,b.torso),(-hem,b.torso+length),(hem,b.torso+length),(half,b.torso),(half,a),(sh,0),(n,0),(0,b.neck*.38)]
    ranges={'left_shoulder':(0,1),'right_shoulder':(8,9),'left_side':(2,4),'right_side':(5,7)}
    return {'unit':'m','front':panel,'back':list(panel),'seams':{k:sum(math.dist(panel[i],panel[i+1]) for i in range(s,e)) for k,(s,e) in ranges.items()},'open_edges':['neck','armholes','hem'],'note':'flat tabard draft; no stitched sleeve or simulated drape'}
def upper(b,d):
    h=b.torso;e=d.ease/4
    return [(-h,b.neck/2,b.neck/2),(-h*.88,b.chest*.39+e,b.chest*.39+e),(-h*.69,b.chest*.48+e,b.chest*.53+e),(-h*.48,b.chest*.47+e,b.chest*.52+e),(-h*.23,b.waist*.47+e,b.waist*.48+e),(0,b.waist/2+e,b.waist/2+e)]


def fitted_record(r,b,d):
    """Fit projected garment to body plus ease; leave original registry immutable."""
    from dataclasses import replace
    import copy
    w=copy.deepcopy(r.wardrobe);g=w['geometry'];g['waist_half']=max(b.waist/2+d.ease/2, b.leg_radius*1.35+d.ease/2)
    g['hem_half']=max(g['waist_half']+d.flare/2,b.hip/2+d.ease/2)
    return replace(r,wardrobe=w)

def design_for(r):
    """Garment class controls ease and material fullness independently of identity."""
    kind=r.wardrobe['kind'];length=r.wardrobe['geometry']['length']
    return Design(ease=.025,flare=length*(.48 if kind in ('dress','robe') else .33),sleeve_fraction=.56)
