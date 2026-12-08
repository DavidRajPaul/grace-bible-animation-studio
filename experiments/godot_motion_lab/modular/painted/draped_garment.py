"""Experimental rotated cloth envelope, with fixed material length and calibrated width.
A periodic angle channel reduces the running silhouette expansion. Not cloth physics.
"""
import math
from functools import lru_cache
import numpy as np
import painted_study as legacy
from continuous_garment import Garment,envelope
import painted_continuity as cloth

# Restore original, narrower hem baseline. Do not pass by inflating the width gate.
PROFILE=Garment(124,39,55,3,max_width_ratio=1.45)

def inputs(g,t):
    p=legacy.motion.gait_pose(g,t)
    q=lambda v:np.array((480+legacy.S*(v[0]-p['root']),legacy.FLOOR+legacy.S*v[1]))
    anchor=q(p['hip'])+np.array([8,-5]);seg=[]
    for leg in p['legs']:
        a,k,b=map(q,leg['points']);seg.extend(((a,k,19),(k,b,15)))
    return anchor,seg,2*math.pi*t*g.speed/g.stride

def rotation(angle):
    c,s=math.cos(angle),math.sin(angle)
    return np.array([[c,-s],[s,c]])

def local_rows(anchor,segments,phase,angle,profile=PROFILE):
    R=rotation(angle);seg=[(R.T@(a-anchor),R.T@(b-anchor),r) for a,b,r in segments]
    return envelope(profile,(0,0),seg,phase)

def width(rows):return max(r-l for _,l,r in rows)

@lru_cache(maxsize=16)
def angle_track(name):
    """Periodic angle optimization; smooth the choice rather than snapping between poses."""
    g=next(g for g in legacy.motion.GAITS if g.name==name)
    n=96;period=g.stride/g.speed;angles=np.radians(np.arange(-30,16,3));choices=[]
    for i in range(n):
        anchor,seg,phase=inputs(g,i*period/n);cost=[]
        for angle in angles:
            rows,flags=local_rows(anchor,seg,phase,angle)
            cost.append(width(rows)+abs(math.degrees(angle))*.5+1000*('waist_clearance_or_slope' in flags))
        cost=np.array(cost);w=np.exp(-(cost-cost.min())/2);choices.append(float(w@angles/w.sum()))
    choices=np.array(choices)
    for _ in range(3):choices=(np.roll(choices,1)+2*choices+np.roll(choices,-1))/4
    return choices

def pose(g,t):
    anchor,seg,phase=inputs(g,t);track=angle_track(g.name);x=(phase/(2*math.pi)%1)*len(track);i=int(x);f=x-i;angle=track[i]*(1-f)+track[(i+1)%len(track)]*f
    rows,flags=local_rows(anchor,seg,phase,angle)
    return anchor,rows,angle,flags

def layer(g,t,prepared):
    """Rasterize one locally deformed texture; rotate the connected surface as a unit."""
    anchor,rows,angle,flags=pose(g,t)
    ox,oy=220,30;shift=[(y+oy,l+ox,r+ox) for y,l,r in rows]
    pix,(x,y)=cloth.warp(prepared,shift)
    R=rotation(angle);offset=anchor+R@np.array([x-ox,y-oy]);m=[float(R[0,0]),float(R[0,1]),float(offset[0]),float(R[1,0]),float(R[1,1]),float(offset[1])]
    return dict(name='connected',asset='connected',m=m,far=False),pix,flags,{'width_px':width(rows),'angle_deg':math.degrees(angle),'length_px':PROFILE.length}
