"""Tangent circular joint fillet. Preserves bone endpoints and strip widths.
The visible centerline rounds the skeletal corner; not material-length conservation.
"""
import math
import numpy as np

def fillet_grid(points,radii):
    p=np.asarray(points,dtype=float); widths=np.asarray(radii,dtype=float)
    if p.shape!=(3,2) or widths.ndim!=2 or widths.shape[1]!=2 or len(widths)<3 or not np.isfinite(p).all() or not np.isfinite(widths).all() or np.any(widths[:,0]>=widths[:,1]):raise ValueError('invalid joint')
    a,b,c=p; ab=b-a;bc=c-b;L=float(np.linalg.norm(ab));M=float(np.linalg.norm(bc))
    if min(L,M)<1e-10:raise ValueError('zero length bone')
    u=ab/L;v=bc/M; angle=math.atan2(float(u[0]*v[1]-u[1]*v[0]),float(u@v));theta=abs(angle)
    # Smooth dimensionless blend; reserve endpoints for socket overlap.
    z=min(1,theta/math.radians(135));trim=min(L,M)*(.23+.65*z*z*(3-2*z))
    # For very wide limbs, use an angle-dependent minimum radius if reachable.
    tangent=math.tan(theta/2); needed=1.15*float(np.max(np.abs(widths)))*tangent
    # Smooth max with small dimension-scaled transition; no discrete radius search.
    delta=.015*min(L,M);trim=.5*(trim+needed+math.hypot(trim-needed,delta));trim=min(trim,.95*min(L,M))
    R=trim/tangent if tangent>1e-8 else math.inf
    A=b-u*trim;B=b+v*trim;arc=R*theta if math.isfinite(R) else 2*trim
    first=L-trim;second=M-trim;mid=first+arc/2
    path=[];norm=[]
    for q in np.linspace(0,1,len(widths)):
        s=2*q*mid if q<=.5 else mid+2*(q-.5)*(arc/2+second)
        if s<=first: x=a+u*s;t=u
        elif s>=first+arc: x=B+v*(s-first-arc);t=v
        else:
            w=(s-first)/arc; phi=angle*w; co=math.cos(phi);si=math.sin(phi);n=np.array([-u[1],u[0]])
            t=u*co+n*si
            if theta<1e-8:x=A+u*(s-first)
            else:x=A+u*(R*math.sin(theta*w))+n*(math.copysign(R,angle)*2*math.sin(theta*w/2)**2)
        path.append(x);norm.append([t[1],-t[0]])
    center=np.asarray(path);norm=np.asarray(norm);left=center+norm*widths[:,0,None];right=center+norm*widths[:,1,None]
    def cross(x,y):return x[:,0]*y[:,1]-x[:,1]*y[:,0]
    areas=np.r_[cross(right[:-1]-left[:-1],left[1:]-left[:-1]),cross(right[1:]-left[1:],right[1:]-right[:-1])]
    bad=bool(theta>=math.pi-1e-7 or R<=float(np.max(np.abs(widths))) or np.min(areas)<=1e-12)
    return left,right,bad,{'trim_fraction':trim/min(L,M),'radius':None if not math.isfinite(R) else R,'min_area':float(np.min(areas))}
