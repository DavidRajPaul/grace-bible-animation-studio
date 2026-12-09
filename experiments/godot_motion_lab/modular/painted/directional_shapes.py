"""Shared wrist-to-palm curve and rounded sleeve attachment for lab views."""
import numpy as np
from directional_art import path


def point(p):return f'{p[0]:.3f},{p[1]:.3f}'

def hand_curve(wrist,u,v,hl,hw,wr,thumb_sign=1):
    """Open cubic outline from one wrist edge to the opposite one.

    u is distal forearm direction; v is the calibrated width axis. The wrist
    widths are actual limb endpoints. The thumb and relaxed finger silhouettes
    are connected; not a finger articulation or grip pose.
    """
    wrist,u,v=np.asarray(wrist),np.asarray(u),np.asarray(v)
    def p(x,y):return point(wrist+v*x*hw+u*y*hl)
    ratio=min(1.15,wr/hw)
    # Canonical palm, four clustered fingers, thumb with visible web.
    # Reverse the thumb via an explicit handed drawing substitution.
    if thumb_sign==1:
        seq=[('C',(-ratio,.08),(-1,.22),(-.94,.43)),('C',(-.98,.64),(-.81,.91),(-.57,.96)),
             ('Q',(-.36,1.04),(-.19,.94)),('Q',(.03,1.05),(.24,.92)),('Q',(.48,.99),(.61,.83)),
             ('C',(.84,.85),(.88,.67),(.75,.53)),('Q',(1.27,.48),(1.04,.28)),('Q',(.87,.14),(ratio,0))]
    else:
        seq=[('Q',(-.87,.14),(-1.04,.28)),('Q',(-1.27,.48),(-.75,.53)),('C',(-.88,.67),(-.84,.85),(-.61,.83)),
             ('Q',(-.48,.99),(-.24,.92)),('Q',(-.03,1.05),(.19,.94)),('Q',(.36,1.04),(.57,.96)),
             ('C',(.81,.91),(.98,.64),(.94,.43)),('C',(1,.22),(ratio,.08),(ratio,0))]
    curve=' '.join(op+' '+' '.join(p(*q) for q in ps) for op,*ps in seq)
    details=[]
    for f in (-.38,.0,.34):
        f*=thumb_sign;details.append('M'+p(f,.65)+' Q'+p(f+.04,.77)+' '+p(f,.89))
    details.append('M'+p(.74*thumb_sign,.47)+' Q'+p(.52*thumb_sign,.31)+' '+p(.31*thumb_sign,.38))
    return curve,' '.join(details)

def front_hand(wrist,dy,distal_scale,body,skin,fill,side,scale,dz=0.):
    u=np.array((dz,dy));u=u/max(np.linalg.norm(u),1e-9);v=np.array((u[1],-u[0])) if abs(dz)>1e-10 else np.array((1.,0.));wr=body.arm_radius*.51*scale
    hw=max(wr,body.hand_width*scale*.5);hl=body.hand_length*scale*max(.32,distal_scale)
    # Overlap the projected wrist ring (concealed, no stroke across attachment).
    w=np.asarray(wrist)-u*hl*.11
    curve,detail=hand_curve(w,u,v,hl,hw,wr,thumb_sign=-side)
    d='M'+point(w-v*wr)+' '+curve
    return path(d,fill,skin.outline,1.05)+path(detail,'none',skin.shadow,.75)

def side_hand(L,R,body,scale,skin,fill,thumb_sign):
    m=(L+R)/2;u=m[-1]-m[-2];u/=np.linalg.norm(u);v=R[-1]-L[-1];wr=np.linalg.norm(v)/2;v/=2*wr
    hw=max(wr,body.hand_width*scale*.5);hl=body.hand_length*scale
    curve,detail=hand_curve(m[-1],u,v,hl,hw,wr,thumb_sign)
    d='M'+' L'.join(map(point,L))+' '+curve+' L'+' L'.join(map(point,R[-2::-1]))+' Z'
    return path(d,fill,skin.outline,1.35)+path(detail,'none',skin.shadow,.8)

def sleeve_side(L,R,body,design,scale,cloth,ink,shadow):
    # Rounded cap follows the actual shoulder and local tangent, not a
    # rectangle or independently pasted sprite. Cuff is anchored to the arm.
    k=max(5,int(24*design.sleeve_fraction));l=L[:k].copy();r=R[:k].copy();c=(l+r)/2
    l=c+(l-c)*1.29;r=c+(r-c)*1.29
    u=c[1]-c[0];u/=np.linalg.norm(u)
    # close smoothly around shoulder cap using cubic from right to left
    cap=c[0]-u*scale*body.arm_radius*.85
    d='M'+' L'.join(map(point,l))+' Q'+point(c[-1]+u*scale*body.arm_radius*.23)+' '+point(r[-1])+' L'+' L'.join(map(point,r[-2::-1]))+' Q'+point(cap)+' '+point(l[0])+' Z'
    # Outline only on outer sleeve and cuff; no polygonal seam across upper cap.
    out=path(d,cloth,ink,1.15)
    out+=path('M'+point(l[-1])+' Q'+point(c[-1]+u*scale*body.arm_radius*.20)+' '+point(r[-1]),'none',shadow,1.3)
    return out
