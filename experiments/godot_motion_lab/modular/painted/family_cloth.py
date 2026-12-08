"""Shared closed-garment solver in local cloth coordinates. Proxy checks only."""
import math
from continuous_garment import Garment,envelope
from family_gait import rot

def cloth_pose(r,p,mode):
    f=r.family;anchor=p['hip'];cfg=r.wardrobe['sway'][mode];angle=math.radians(cfg['bias_deg']+cfg['amplitude_deg']*math.sin(p['phase']-.7))
    def local(v):return rot(v[0]-anchor[0],v[1]-anchor[1],-angle)
    segments=[]
    for leg in p['legs']:
        a,k,b=map(local,leg['points']);segments.extend(((a,k,f.leg_radius_m),(k,b,f.leg_radius_m*.72)))
    rows,flags=envelope(Garment(**r.wardrobe['geometry']),(0,0),segments,p['phase'])
    def world(x,y):
        u,v=rot(x,y,angle);return anchor[0]+u,anchor[1]+v
    left=[world(l,y) for y,l,rr in rows];right=[world(rr,y) for y,l,rr in rows]
    # A concealed fabric collar is part of the same visible surface, joined to the
    # first cloth row; it follows the torso instead of rotating with the hem.
    torso=math.radians(p['lean']);half=r.wardrobe['geometry']['waist_half'];depth=half*abs(math.sin(torso-angle))+.018
    def collar(x):
        u,v=rot(x,-depth,torso);return anchor[0]+u,anchor[1]+v
    a,b=collar(-half*.80),collar(half*.80)
    def area(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    if min(area(a,b,right[0]),area(a,right[0],left[0]))<=0:flags.append('collar_inversion')
    return [a]+left,[b]+right,flags,rows,segments
