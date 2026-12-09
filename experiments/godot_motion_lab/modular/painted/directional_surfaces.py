"""Projection of the existing tangent-fillet surface into the lateral view.
The front contour is the row envelope of the projected tube, not an independent
front animation. Front coverage is evaluated against these exact drawn polygons.
"""
import numpy as np
from fillet_joint import fillet_grid
from covered_garment import leg_profile, fit_rows, audit_rows
from family_gait import rot


def profile(kind,n=49):
    return (np.interp(np.linspace(0,1,n),[0,.18,.49,.62,.90,1],[.96,1,.76,.82,.58,.51])
            if kind=='arm' else leg_profile(n))

def tube(points,radius,kind,stations=49):
    p=np.asarray(points,float);rad=radius*profile(kind,stations)
    l,r,bad,_=fillet_grid(p[:,:2],np.stack((-rad,rad),axis=1))
    c=(l+r)/2; n=(r-l)/(2*rad[:,None]); z=p[0,2]
    if not np.allclose(p[:,2],z):raise ValueError('parallel-plane lift requires fixed lateral coordinate')
    return c,n,rad,z,bad

def envelope(rings, rows=65):
    # Every longitudinal and cross-sectional edge of the projected mesh.
    # For these parallel-plane tubes all cross-sections are symmetric around
    # one lateral coordinate. Row extrema form one continuous silhouette.
    a=np.concatenate((rings[:-1].reshape(-1,2),rings.reshape(-1,2)))
    b=np.concatenate((rings[1:].reshape(-1,2),np.roll(rings,-1,axis=1).reshape(-1,2)))
    ymin=float(rings[...,1].min());ymax=float(rings[...,1].max())
    if ymax-ymin<1e-8:raise ValueError('collapsed surface projection')
    ys=np.linspace(ymin,ymax,rows);dy=b[:,1]-a[:,1]
    u=(ys[:,None]-a[None,:,1])/np.where(abs(dy)>1e-12,dy,1)[None,:]
    valid=(u>=-1e-9)&(u<=1+1e-9)&(abs(dy)>1e-12)[None,:]
    xx=a[None,:,0]+u*(b-a)[None,:,0]
    lo=np.where(valid,xx,np.inf).min(axis=1);hi=np.where(valid,xx,-np.inf).max(axis=1)
    # Horizontal end edges are evaluated at exact endpoints.
    for k in (0,-1):
        v=rings[np.isclose(rings[...,1],ys[k],atol=1e-10)]
        if len(v):lo[k]=min(lo[k],v[:,0].min());hi[k]=max(hi[k],v[:,0].max())
    if not np.isfinite(lo).all() or not np.isfinite(hi).all():raise ValueError('open projected tube')
    return np.r_[np.column_stack((lo,ys)),np.column_stack((hi,ys))[::-1]]

def front_tube(points,radius,kind,fraction=1.,ease=1.):
    points=np.asarray(points,float); origin=points[0].copy(); angle=0.
    if kind=='arm' and not np.allclose(points[:,2],origin[2]):
        # Recover the rotated sagittal plane from the projected joint chain.
        v=points[np.argmax(abs(points[:,1]-origin[1]))]-origin
        angle=np.arctan(v[2]/v[1]); c0,s0=np.cos(angle),np.sin(angle)
        inv=np.array([[1,0,0],[0,c0,s0],[0,-s0,c0]])
        points=(points-origin)@inv.T+origin
    c,n,rad,z,bad=tube(points,radius,kind)
    k=max(2,int(len(c)*fraction));c,n,rad=c[:k],n[:k],rad[:k]*ease
    t=np.linspace(0,2*np.pi,16,endpoint=False)
    rings=np.stack((z+rad[:,None]*np.cos(t),c[:,1,None]+n[:,1,None]*rad[:,None]*np.sin(t)),axis=2)
    if angle:
        yy=rings[...,1]-origin[1];zz=rings[...,0]-origin[2];co,si=np.cos(angle),np.sin(angle)
        rings=np.stack((origin[2]+si*yy+co*zz,origin[1]+co*yy-si*zz),axis=2)
    return envelope(rings),bad

def front_foot(leg,g,body):
    # Front sole footprint uses the same sagittal heel/toe pitch and ankle.
    # Project rounded lateral cross-sections at the anatomical heel/toe.
    x,y,z=leg.points[-1];h=g['ankle_height']; heel=g['foot_heel']; toe=g['foot_toe']
    # A drawn foot footprint with actual toe-box vs ankle widths, pitch
    # controls projected Y. Contact remains from the original gait solver.
    rows=[(-heel,-h*.38,.45),(-heel,h*.8,.62),(-heel*.75,h,.78),
          (toe*.72,h,1.),(toe,h,.86),(toe,h*.73,.86),(toe*.65,h*.28,.8),(0,-h*.14,.42)]
    pts=[];width=body.leg_radius*.90
    for px,py,w in rows:
        _,yy=rot(px,py,leg.pitch);pts.extend(((z-width*w,y+yy),(z+width*w,y+yy)))
    # Convex outline of the projected 3D foot sections; no hidden independent pose.
    pts=sorted(set(pts))
    def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lo=[];hi=[]
    for p in pts:
        while len(lo)>1 and cross(lo[-2],lo[-1],p)<=0:lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi)>1 and cross(hi[-2],hi[-1],p)<=0:hi.pop()
        hi.append(p)
    return np.asarray(lo[:-1]+hi[:-1])

def front_garment(record,metric,body,design,polys,cut=None):
    w=metric.widths;g=record.wardrobe['geometry'];hip=metric.pelvis[1]
    # Waist plane is the registered pelvis/hip station, not an arbitrary
    # costume-dependent skeleton. Actual front hip width, stance and ease.
    waist=max(w.hip/2+design.ease/2,w.stance/2+body.leg_radius+g['clearance']*2)
    hem=waist+design.flare/2
    local=[p-np.array((0.,hip)) for p in polys]
    if cut is None:
        rows,flags=fit_rows(local,g['length'],waist,hem,g['clearance'],metric.phase)
    else:
        from hybrid_wardrobe import profile_rows
        rows,_=profile_rows(local,g['length'],w.hip/2+design.ease/2,waist,g['clearance'],metric.phase,cut); flags=[]
    err=audit_rows(rows,local,g['clearance'])
    if err>1e-8:flags.append('front_coverage_conflict')
    if (rows[:,2]-rows[:,1]).max()>2*max(waist,hem)*g['max_width_ratio']:flags.append('front_corrective_width')
    L=np.column_stack((rows[:,1],rows[:,0]+hip));R=np.column_stack((rows[:,2],rows[:,0]+hip))
    y=rows[-1,0]+hip;l,r=rows[-1,1:];radius=min(.018,g['length']*.04,(r-l)*.12)
    H=np.array([(l,y+radius),(l+radius,y+radius),((l+r)/2,y+radius*1.35),(r-radius,y+radius),(r,y+radius),(r,y)])
    return L,R,H,flags,{'coverage_error_m':float(err),'max_width_m':float(max(rows[:,2]-rows[:,1])),'hem_extension_m':radius*1.175}
