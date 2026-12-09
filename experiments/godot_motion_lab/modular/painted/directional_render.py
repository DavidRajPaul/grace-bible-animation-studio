"""Front projection for the established procedural review renderer (opt-in).
No independent locomotion. The shared side path remains the original covered
renderer, with optional directional art/hand/cap components.
"""
import math
import numpy as np
from directional_surfaces import front_tube,front_foot,front_garment
from directional_material import SkinMaterial,blend
from directional_art import head_svg,neck_svg,path,ellipse
from directional_shapes import front_hand


def xy(p):return f'{p[0]:.3f},{p[1]:.3f}'
def poly(p):return 'M'+' L'.join(map(xy,p))+' Z'

def front_actor(r,pal,b,d,metric,ox,oy,scale,appearance,accessories,cut=None,donor=""):
    w=metric.widths;g=r.gaits[metric.mode];ink=pal['ink'];cloth=pal['cloth'];trim=pal['trim'];skin=SkinMaterial.from_palette(pal)
    q=lambda v:np.asarray(v)*scale+np.array((ox,oy))
    out=[];flags=[]
    tag=r.family.id+'_front_';cg=tag+'cloth';sg=tag+'skin';fg=tag+'far'
    out.append('<defs>'+skin.gradient(sg)+skin.gradient(fg,True)+f'<linearGradient id="{cg}" gradientUnits="userSpaceOnUse" x1="{ox-b.shoulder*scale*.65}" x2="{ox+b.shoulder*scale*.65}" y1="0" y2="0"><stop stop-color="{blend(cloth,ink,.22)}"/><stop offset=".43" stop-color="{cloth}"/><stop offset="1" stop-color="{blend(cloth,ink,.15)}"/></linearGradient></defs>')
    cg='url(#'+cg+')'; texture=None
    if cut:
        from hybrid_texture import overlay
        texture=True
    sg='url(#'+sg+')';fg='url(#'+fg+')'
    def P(d,c,st=ink,sw=1.25):out.append(path(d,c,st,sw))
    def line(v,c,sw=1.2):P('M'+' L'.join(map(xy,v)),'none',c,sw)
    # Actual projected lower-leg and sandal polygons are the exact inputs to
    # the established band-coverage solver; no independent garment gait.
    polys=[];legs=[]
    for i,l in enumerate(metric.legs):
        leg,bad=front_tube(l.points,b.leg_radius,'leg');foot=front_foot(l,g,b)
        if bad:flags.append('leg_bend')
        polys.extend((leg,foot));legs.append((i,l,leg,foot))
    for idx,(i,l,leg,foot) in enumerate(sorted(legs,key=lambda item:item[1].points[-1][0])):
        color=fg if idx==0 else sg;P(poly(q(leg)),color,skin.outline,1.1);P(poly(q(foot)),color,skin.outline,1.05)
        # Sandal straps lie within the projected foot box; sole is the actual
        # footprint lower portion, rather than detached shoe sprites.
        f=q(foot);xmin,ymin=f.min(axis=0);xmax,ymax=f.max(axis=0);cx=(xmin+xmax)/2;ww=(xmax-xmin)*.39;h=ymax-ymin
        P(f'M{cx-ww},{ymax-h*.18} Q{cx},{ymax-h*.28} {cx+ww},{ymax-h*.18}','none',trim,max(1.4,scale*.012))
        P(f'M{cx-ww*.65},{ymax-h*.52} Q{cx},{ymax-h*.64} {cx+ww*.65},{ymax-h*.52}','none',trim,max(1.6,scale*.013))
    # Use signed sagittal depth for layering, with stable side tie break.
    depth=[float(np.mean([p[0] for p in chain[1:]])-chain[0][0]) for chain in metric.arms]
    def arm(i):
        chain=metric.arms[i];far=depth[i]<0;surf,bad=front_tube(chain,b.arm_radius,'arm'); sleeve,_=front_tube(chain,b.arm_radius,'arm',fraction=max(.13,d.sleeve_fraction*(.65 if cut else .50)),ease=1.29)
        if bad:flags.append('arm_bend')
        color=fg if far else sg;P(poly(q(surf)),color,skin.outline,1.1)
        wrist=q((chain[-1][2],chain[-1][1]));vec=np.asarray(chain[-1])-np.asarray(chain[-2]);distal=np.linalg.norm(vec[1:])/np.linalg.norm(vec)
        out.append(front_hand(wrist,vec[1],distal,b,skin,color,(-1,1)[i],scale,vec[2]))
        # Rounded shoulder cap bridges torso and sleeve, following the same
        # metric shoulder. Curve envelope is in the direction projection.
        s=q(sleeve);sh=q((chain[0][2],chain[0][1])); rr=scale*b.arm_radius*1.24
        xmin,ymin=s.min(axis=0);xmax,ymax=s.max(axis=0);mid=sh[0];sign=(-1,1)[i]
        cap=min(ymin,sh[1]-rr*.58);cuff=max(ymax,cap+rr*.9);outer=mid+sign*max(rr,(xmax-xmin)/2);inner=mid-sign*max(rr,(xmax-xmin)/2)
        # Smooth shoulder dome and a slightly tapered cuff, with the inner
        # shoulder seam intentionally omitted for cloth continuity.
        cap_path=f'M{inner},{sh[1]+rr*.12} Q{mid-sign*rr*.84},{cap} {mid},{cap} C{mid+sign*rr*.78},{cap} {outer},{sh[1]-rr*.2} {outer},{sh[1]+rr*.45} Q{outer},{cuff-rr*.25} {mid+sign*rr*.85},{cuff} Q{mid},{cuff+rr*.13} {mid-sign*rr*.85},{cuff} Q{inner},{cuff-rr*.22} {inner},{sh[1]+rr*.12} Z'
        P(cap_path,blend(cloth,ink,.18) if far else cg,'none')
        if texture:out.append(overlay(tag+'sleeve'+str(i),cap_path,cloth,cut.textile,donor,(xmin-rr,ymin-rr,xmax-xmin+2*rr,ymax-ymin+2*rr),.35))
        P(f'M{mid},{cap} C{mid+sign*rr*.78},{cap} {outer},{sh[1]-rr*.2} {outer},{sh[1]+rr*.45} Q{outer},{cuff-rr*.25} {mid+sign*rr*.85},{cuff} Q{mid},{cuff+rr*.13} {mid-sign*rr*.85},{cuff}','none',ink,1.1)
        P(f'M{mid-sign*rr*.77},{cuff-rr*.12} Q{mid},{cuff+rr*.03} {mid+sign*rr*.77},{cuff-rr*.12}','none',blend(cloth,ink,.29),1.05)
    for i in sorted(range(2),key=lambda i:depth[i]):
        if depth[i]<0:arm(i)
    L,R,H,e,m=front_garment(r,metric,b,d,polys,cut);flags.extend(e);L,R,H=q(L),q(R),q(H)
    n=q((metric.neck[2],metric.neck[1]));hh=b.head_height*scale;hw=w.head*scale
    out.append(head_svg(*n,hh,hw,skin,pal,'front',appearance,accessories,metric.phase,layer='back'))
    out.append(neck_svg(*n,hh,hw,skin,'front'))
    # Front neck opening and shoulder line are derived from the neck and
    # shoulder sockets. A cubic cloth path joins directly to the coverage hem.
    sh=q((0,metric.shoulder_center[1]))[1];hip=q((0,metric.pelvis[1]))[1];neck=w.neck*scale/2; sw=b.shoulder*scale/2;cw=w.chest*scale/2+d.ease*scale/4;ww=w.waist*scale/2+d.ease*scale/4;ny=n[1]+hh*.07
    shoulder_y=sh-scale*b.arm_radius*.52
    left=f'M{ox-neck},{ny} C{ox-neck*1.4},{ny+2} {ox-sw*.78},{shoulder_y-3} {ox-sw},{shoulder_y} Q{ox-sw-scale*b.arm_radius*.48},{sh+scale*b.arm_radius*.4} {ox-cw},{sh+scale*b.arm_radius*1.1} C{ox-cw},{sh+(hip-sh)*.45} {ox-ww},{hip-(hip-sh)*.20} {L[0,0]},{L[0,1]}'
    bottom=' L'+' L'.join(map(xy,L[1:]))+' Q'+xy(H[0])+' '+xy(H[1])+' Q'+xy(H[2])+' '+xy(H[3])+' Q'+xy(H[4])+' '+xy(H[5])+' L'+' L'.join(map(xy,R[-2::-1]))
    right=f' C{ox+ww},{hip-(hip-sh)*.20} {ox+cw},{sh+(hip-sh)*.45} {ox+cw},{sh+scale*b.arm_radius*1.1} Q{ox+sw+scale*b.arm_radius*.48},{sh+scale*b.arm_radius*.4} {ox+sw},{shoulder_y} C{ox+sw*.78},{shoulder_y-3} {ox+neck*1.4},{ny+2} {ox+neck},{ny} Q{ox},{ny+hh*.21} {ox-neck},{ny} Z'
    outline=left+bottom+right
    P(outline,cg)
    if texture:out.append(overlay(tag+'fabric',outline,cloth,cut.textile,donor,(ox-sw-scale*.15,ny,2*(sw+scale*.15),H[:,1].max()-ny+2)))
    if cut:
        # Large tapered illustrated shadow shapes, using the fitted rows as anchors.
        for u,sign in ((.12,1),(.82,-1)):
            a=L[0]+(R[0]-L[0])*u; mid=L[len(L)//2]+(R[len(L)//2]-L[len(L)//2])*(u+sign*.025); end=L[-1]+(R[-1]-L[-1])*(u+sign*.045)
            v=np.array((sign*max(2.,scale*.018),0.));
            P(f'M{xy(a)} Q{xy(mid+v)} {xy(end)} Q{xy(mid-v*.65)} {xy(a)} Z',blend(cloth,ink,.20),'none')
        waist_y=L[0,1]; x0=n[0]; span=sw*.83; collar=blend(cloth,ink,.36)
        if cut.detail in ('vest','overlap'):
            for sign in (-1,1):
                a=x0+sign*neck;b0=x0+sign*span;edge=x0+sign*ww*.83;inner=x0+sign*neck*.62
                P(f'M{a},{ny} Q{b0},{shoulder_y} {b0},{sh+scale*.035} Q{edge},{waist_y-18} {edge},{waist_y} L{inner},{waist_y} Q{inner},{sh+18} {a},{ny} Z',blend(cloth,ink,.25),collar,1.1)
                P(f'M{a},{ny+3} Q{inner},{sh+18} {inner},{waist_y-2}','none',trim,1.5)
        elif cut.detail=='wrap':
            P(f'M{x0-neck},{ny} Q{x0-6},{sh+26} {x0+ww*.65},{waist_y} L{x0+ww},{waist_y} Q{x0+8},{sh+24} {x0+neck},{ny} Z',blend(cloth,ink,.18),collar,1.2)
        elif cut.detail=='panel':
            P(f'M{x0-neck*.66},{ny+4} L{x0-neck*.55},{sh+42} Q{x0},{sh+48} {x0+neck*.55},{sh+42} L{x0+neck*.66},{ny+4}','none',trim,2)
        else:
            for k in (-.72,-.38,.38,.72):
                px=x0+ww*k;end=waist_y+scale*.12
                P(f'M{px},{waist_y} Q{px+ww*k*.18},{waist_y+scale*.07} {px+ww*k*.32},{end}','none',collar,1.4)
        if cut.neckline in ('v','split','wrap'):
            P(f'M{x0-neck},{ny+2} Q{x0-3},{ny+hh*.13} {x0},{ny+hh*.32} Q{x0+3},{ny+hh*.13} {x0+neck},{ny+2}','none',trim,2.1)
    
    # Body-contour and fold lines are secondary to the coverage silhouette.
    P(f'M{ox-neck},{ny+2} Q{ox},{ny+hh*.22} {ox+neck},{ny+2}','none',blend(cloth,ink,.36),1.7)
    for u in ((.12,.29,.49,.70,.87) if cut and cut.detail in ("pleat","gather") else ((.21,.70) if cut else (.17,.35,.67,.83))):
        rows=[]
        for k in range(3,len(L),5):
            z=k/(len(L)-1);a=u+.012*math.sin(metric.phase+z*5)*math.sin(math.pi*z);rows.append(L[k]+(R[k]-L[k])*a)
        line(rows,blend(cloth,ink,.24) if u in (.17,.67) else blend(cloth,'#fff3d7',.18),1.05)
    P('M'+xy(H[1])+' Q'+xy(H[2])+' '+xy(H[3]),'none',blend(cloth,ink,.30),1.45)
    belt=accessories.get('belt')
    if belt:
        a,bx=L[0],R[0];h=scale*.026*belt.size
        P(f'M{a[0]},{a[1]-h} Q{ox},{a[1]-h*.65} {bx[0]},{bx[1]-h} L{bx[0]},{bx[1]+h*.25} Q{ox},{a[1]+h*.7} {a[0]},{a[1]+h*.25} Z',belt.color,ink,1.05)
        P(f'M{a[0]+2},{a[1]-h*.55} Q{ox},{a[1]-h*.15} {bx[0]-2},{bx[1]-h*.55}','none',blend(belt.color,'#ffe5b2',.32),1.0)
    for i in sorted(range(2),key=lambda i:depth[i]):
        if depth[i]>=0:arm(i)
    out.append(head_svg(*n,hh,hw,skin,pal,'front',appearance,accessories,metric.phase,layer='front'))
    return ''.join(out),flags
